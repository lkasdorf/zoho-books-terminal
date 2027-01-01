"""An invoice for the hours of the timesheet: which are open, their lines, the booking and the way there."""

from datetime import date
from decimal import Decimal

import pytest
from textual.widgets import Checkbox, Input, Select

from test_forms import new_invoice
from test_ui import ui, writing  # noqa: F401  the fixtures
from test_writes import book, record_of
from zohoterm.demo.server import Fault
from zohoterm.forms import FORMS, build, delete_plan, load, status_plan
from zohoterm.hours import ENTRY, PERSON, PROJECT, TASK, basis, from_hours, lines_of, open_hours, total
from zohoterm.masters import Choice
from zohoterm.modules import MODULES
from zohoterm.times import PATH
from zohoterm.ui.app import MenuScreen
from zohoterm.ui.booking import FormScreen, PreviewScreen
from zohoterm.ui.dialogs import ChoiceDialog
from zohoterm.ui.hours import HoursDialog
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

JUNE = date(2026, 6, 1)


def entries(zoho):
    return zoho.of("muster").table("books", PATH)


def base_of(session, customer="Nordlicht", first=JUNE, last=None):
    (one,) = [one for one in open_hours(session.client) if one.customer.label.startswith(customer)]
    return basis(one.within(first, last), session.client, session.masters)


def filled(session, base, way=TASK, notes=False, **changed):
    values, lines = from_hours(base, list(base.open.entries), way, notes, session.masters)
    return values | changed, lines


def plan_of(session, values, lines):
    return build(FORMS["invoice"], values, lines, session.masters, session.company)


def seen(lines):
    return [(ln["name"], ln["description"], str(ln["quantity"]), str(ln.get("rate", ""))) for ln in lines]


# --- what is open ---


def test_open_hours_by_customer(muster, zoho):
    first, second = open_hours(muster.client)
    assert (first.customer.label, second.customer.label) == ("Nordlicht Beratung GmbH", "Uferwind AG")
    assert {e["project_name"] for e in first.entries} == {"Leuchtturm"}
    assert first.entries[0]["log_date"] == "2026-06-01" and first.entries[-1]["log_date"] == "2026-06-15"
    (asked,) = [s for s in zoho.seen if s.path == PATH]
    assert asked.params["filter_by"] == "Status.Unbilled"
    assert [one.customer.id for one in open_hours(muster.client, "PR2")] == ["K003"]


def test_the_rows_are_checked_whatever_zoho_makes_of_the_filter(muster, zoho, monkeypatch):
    rows = [dict(e) for e in entries(zoho).values() if e["log_date"] >= "2026-06-08" and e["project_id"] == "PR2"]
    rows += [
        {**rows[0], "time_entry_id": "a", "is_billable": False},
        {**rows[0], "time_entry_id": "b", "billed_status": "invoiced"},
        {**rows[0], "time_entry_id": "c", "invoice_id": "77"},
        {**rows[0], "time_entry_id": "d", "timer_started_at": "2026-06-15 09:00"},
        {**rows[0], "time_entry_id": "e", "log_time": "00:00"},
        {**rows[0], "time_entry_id": "f", "customer_id": ""},
    ]
    monkeypatch.setattr(muster.client, "pages", lambda *_: iter(rows))
    (one,) = open_hours(muster.client)
    assert [e["log_date"] for e in one.entries] == ["2026-06-10", "2026-06-11"]


# --- the lines ---


def test_a_line_for_each_task_with_its_own_rate(muster):
    lines = lines_of(base_of(muster), base_of(muster, last=date(2026, 6, 7)).open.entries)
    assert seen(lines) == [
        ("Leuchtturm: Abstimmung", "01.06.2026 bis 05.06.2026", "1.75", "95.0"),
        ("Leuchtturm: Umsetzung", "01.06.2026 bis 05.06.2026", "28.75", "120.0"),
    ]
    assert total(lines) == Decimal("3616.25")
    assert [len(ln["_line"]["time_entry_ids"]) for ln in lines] == [2, 5]


def test_other_ways_to_split(muster, zoho):
    for number, entry in enumerate(entries(zoho).values()):
        if number % 2:
            entry.update(user_id="U2", user_name="Erika Beispiel")
    base = base_of(muster, "Uferwind")
    assert seen(lines_of(base, base.open.entries, PROJECT)) == [
        ("Bootshaus", "03.06.2026 bis 11.06.2026", "12.50", "110.0")
    ]
    people = lines_of(base, base.open.entries, PERSON)
    assert [ln["name"] for ln in people] == ["Bootshaus: Demo Nutzer", "Bootshaus: Erika Beispiel"]
    assert sum(ln["quantity"] for ln in people) == Decimal("12.50")
    single = lines_of(base, base.open.entries, ENTRY)
    assert [ln["description"] for ln in single] == ["03.06.2026", "04.06.2026", "10.06.2026", "11.06.2026"]
    assert {ln["name"] for ln in single} == {"Bootshaus: Wartung"}


def test_different_rates_never_share_a_line(muster):
    base = base_of(muster, last=date(2026, 6, 7))
    lines = lines_of(base, base.open.entries, PROJECT)
    assert [(ln["name"], ln["rate"]) for ln in lines] == [("Leuchtturm", 95), ("Leuchtturm", 120)]


def test_rates_by_person(muster, zoho):
    project = zoho.of("muster").table("books", "projects")["PR2"]
    project.update(billing_type="based_on_staff_hours", rate=0, users=[{"user_id": "U1", "rate": 87.5}])
    base = base_of(muster, "Uferwind")
    assert [ln["rate"] for ln in lines_of(base, base.open.entries)] == [Decimal("87.5")]


@pytest.mark.parametrize("kind, rate", [("based_on_project_hours", 0), ("something_new", 110)])
def test_a_price_zoho_does_not_name_stays_open(muster, zoho, kind, rate):
    zoho.of("muster").table("books", "projects")["PR2"].update(billing_type=kind, rate=rate)
    values, lines = filled(muster, base_of(muster, "Uferwind"))
    assert "rate" not in lines[0] and lines[0]["quantity"] == Decimal("12.50") and total(lines) is None
    with pytest.raises(InputError, match="Preis fehlt"):
        plan_of(muster, values, lines)


def test_a_fixed_price_is_one_line_without_a_price(muster, zoho):
    project = zoho.of("muster").table("books", "projects")["PR1"]
    project.update(billing_type="fixed_cost_for_project", rate=9000)
    values, lines = filled(muster, base_of(muster), ENTRY)
    assert [(ln["name"], ln["quantity"], "rate" in ln) for ln in lines] == [("Leuchtturm", 1, False)]
    made = plan_of(muster, values, [{**lines[0], "rate": Decimal(4500)}])
    assert any("Leuchtturm hat einen Festpreis über 9.000,00 USD" in note for note in made.notes)
    assert not any("die Menge ist" in note for note in made.notes)


def test_notes_only_if_they_are_wanted(muster, zoho):
    base = base_of(muster, "Uferwind")
    (line,) = lines_of(base, base.open.entries, TASK, notes=True)
    assert line["description"].splitlines() == [
        "03.06.2026 bis 11.06.2026",
        "Umzug auf den neuen Rechner",
        "Sicherung geprüft",
    ]
    for number, entry in enumerate(base.open.entries):
        entry["notes"] = f"{number}" * 500
    lines_of(base, base.open.entries, ENTRY, notes=True)
    with pytest.raises(InputError, match="Bootshaus: Wartung .* 2000 Zeichen"):
        lines_of(base, base.open.entries, TASK, notes=True)


# --- the form ---


def test_the_form_takes_the_rest_from_the_last_invoice(muster):
    values, lines = filled(muster, base_of(muster))
    assert values["customer"].label == "Nordlicht Beratung GmbH" and values["date"] == date.today()
    assert values["currency"].label == "USD" and values["terms"].startswith("Zahlbar ohne Abzug.")
    assert {ln["account"].id for ln in lines} == {"A4000"} and {ln["project"].id for ln in lines} == {"PR1"}
    assert all(ln["_line"]["tags"] for ln in lines) and not any(ln.get("tax") for ln in lines)


def test_a_customer_without_an_invoice(muster, zoho):
    for number, invoice in list(zoho.of("muster").table("books", "invoices").items()):
        if invoice["customer_id"] == "K003":
            del zoho.of("muster").table("books", "invoices")[number]
    values, lines = filled(muster, base_of(muster, "Uferwind"))
    assert values["currency"].label == "USD" and "account" not in lines[0]
    assert plan_of(muster, values, lines).request.body["currency_id"] == "C-USD"


def test_the_plan_names_the_hours(muster):
    values, lines = filled(muster, base_of(muster, "Uferwind"))
    made = plan_of(muster, values, lines)
    (sent,) = made.request.body["line_items"]
    assert len(sent["time_entry_ids"]) == 4 and sent["project_id"] == "PR2" and "clock" not in sent
    assert dict(made.preview)["Erfasste Zeiten"] == "12:30 Stunden in 4 Einträgen, 03.06.2026 bis 11.06.2026"
    assert made.table[0][-1] == "Stunden" and made.table[1][-1] == "12:30"
    assert not any("erfasste Zeiten" in note for note in made.notes)


def test_what_the_person_changes_is_pointed_out(muster):
    values, lines = filled(muster, base_of(muster))
    first, second = lines
    made = plan_of(muster, values, [{**second, "quantity": Decimal(20)}])
    texts = " ".join(made.notes)
    assert f"Zeile 1 rechnet {second['_line']['clock']} Stunden ab, die Menge ist 20,00" in texts
    assert f"Nicht mehr dabei und weiter offen: {first['_line']['clock']} Stunden" in texts
    assert made.request.body["line_items"][0]["time_entry_ids"] == second["_line"]["time_entry_ids"]
    euro = muster.masters.find("currencies", "EUR")
    made = plan_of(muster, values | {"currency": euro, "exchange_rate": Decimal(2)}, lines)
    assert "Die Stundensätze der Projekte sind in USD" in made.notes
    made = plan_of(muster, values, [{"name": "Pauschale", "quantity": Decimal(1), "rate": Decimal(5)}])
    assert made.taken is None and "Erfasste Zeiten" not in dict(made.preview)


def test_a_missing_tax_is_pointed_out(muster, zoho):
    last = max(
        (r for r in zoho.of("muster").table("books", "invoices").values() if r["customer_id"] == "K003"),
        key=lambda r: r["date"],
    )
    last["line_items"][0]["tax_id"] = "T18"
    values, lines = filled(muster, base_of(muster, "Uferwind"))
    assert not lines[0].get("tax")  # the lines of that invoice do not agree
    made = plan_of(muster, values, lines)
    assert f"Zeile 1 hat keine Steuer, {last['invoice_number']} hatte eine" in made.notes


def test_customer_and_project_have_to_stay(muster):
    values, lines = filled(muster, base_of(muster))
    other = muster.masters.find("customers", "Uferwind")
    with pytest.raises(InputError, match="Die Stunden gehören zu Nordlicht"):
        plan_of(muster, values | {"customer": other}, lines)
    for project in (None, Choice("PR2", "Bootshaus")):
        with pytest.raises(InputError, match="Zeile 1: Die Stunden gehören zu Leuchtturm"):
            plan_of(muster, values, [{**lines[0], "project": project}, lines[1]])


# --- the booking ---


def test_the_hours_are_billed_once(writer, zoho):
    values, lines = filled(writer, base_of(writer, "Uferwind"))
    made = plan_of(writer, values, lines)
    outcome = book(writer, made)
    assert (outcome.status, outcome.differences, outcome.check) == (BOOKED, [], "zurückgelesen, stimmt überein")
    billed = [e for e in entries(zoho).values() if e["invoice_id"] == outcome.record_id]
    assert len(billed) == 4 and {e["billed_status"] for e in billed} == {"invoiced"}
    assert [one.customer.id for one in open_hours(writer.client)] == ["K001"]
    # the same plan once more, now under another number: the hours are gone
    with pytest.raises(GateError, match="In Zoho inzwischen .* und 3 weitere"):
        book(writer, made)
    assert len(zoho.writes()) == 1


@pytest.mark.parametrize("change", [{"log_time": "01:00"}, {"notes": "anders"}, {"billed_status": "invoiced"}, None])
def test_hours_that_changed_meanwhile_stop_the_booking(writer, zoho, change):
    values, lines = filled(writer, base_of(writer, "Uferwind"))
    made = plan_of(writer, values, lines)
    review = writer.gate.review(made)
    number = lines[0]["_line"]["time_entry_ids"][0]
    if change:
        entries(zoho)[number].update(change)
    else:
        del entries(zoho)[number]
    with pytest.raises(GateError, match=r"abgerechnet: .*03\.06\.2026.* Bitte die Stunden neu laden"):
        writer.gate.execute(made, review, review.word)
    assert not zoho.writes()


def test_hours_that_stay_open_are_reported(writer, zoho, monkeypatch):
    monkeypatch.setattr(type(zoho.of("muster")), "_bill_hours", lambda *_: None)
    outcome = book(writer, plan_of(writer, *filled(writer, base_of(writer, "Uferwind"))))
    assert outcome.status == BOOKED and outcome.check == "weicht ab"
    (problem,) = outcome.differences
    assert problem.startswith("In Zoho nicht als abgerechnet verzeichnet: ") and problem.endswith(" und 3 weitere")


def test_a_line_that_lost_its_hours_is_reported(writer, zoho, monkeypatch):
    ready = type(zoho.of("muster"))._document

    def forgetful(self, path, body, old):
        made = ready(self, path, body, old)
        for line in made["line_items"]:
            line["time_entry_ids"] = line.get("time_entry_ids", [])[:1]
        return made

    monkeypatch.setattr(type(zoho.of("muster")), "_document", forgetful)
    outcome = book(writer, plan_of(writer, *filled(writer, base_of(writer, "Uferwind"))))
    assert outcome.differences == ["Zeilen 1 Erfasste Zeiten: 4 erwartet, 1 gefunden"]


@pytest.mark.parametrize("fault, word", [("lost", "Die erfassten Zeiten zeigen die Buchung"), ("drop", "nicht als")])
def test_after_a_lost_answer_the_hours_are_a_hint(writer, zoho, fault, word):
    made = plan_of(writer, *filled(writer, base_of(writer, "Uferwind")))
    review = writer.gate.review(made)
    zoho.faults.append(Fault(fault, "POST", "invoices"))
    outcome = writer.gate.execute(made, review, review.word)
    assert outcome.status == UNCLEAR and word in outcome.check


def test_zoho_refuses_hours_of_somebody_else(writer, zoho):
    values, lines = filled(writer, base_of(writer, "Uferwind"))
    strange = [n for n, e in entries(zoho).items() if e["customer_id"] == "K001" and e["billed_status"] == "unbilled"]
    lines[0]["_line"]["time_entry_ids"] = strange[:1]
    made = plan_of(writer, {k: v for k, v in values.items() if k != "_hours"}, lines)
    assert book(writer, made).status == REFUSED


# --- an invoice that has hours ---


def test_changing_an_invoice_keeps_its_hours(writer, zoho):
    first = book(writer, plan_of(writer, *filled(writer, base_of(writer, "Uferwind"))))
    old = writer.client.get(f"invoices/{first.record_id}")["invoice"]
    values, lines = load(FORMS["invoice"], old, writer.masters)
    made = build(FORMS["invoice"], values | {"notes": "Danke"}, lines, writer.masters, writer.company, old)
    outcome = book(writer, made)
    assert (outcome.status, outcome.differences) == (BOOKED, [])
    assert sum(e["invoice_id"] == first.record_id for e in entries(zoho).values()) == 4


def test_deleting_and_voiding_say_what_becomes_of_the_hours(writer, zoho):
    first = book(writer, plan_of(writer, *filled(writer, base_of(writer, "Uferwind"))))
    module, record = MODULES["invoices"], writer.client.get(f"invoices/{first.record_id}")["invoice"]
    (void,) = [a for a in module.actions if a.result["status"] == "void"]
    made, voided = delete_plan(module, record, writer.company), status_plan(module, void, record, writer.company)
    assert any("Ob Zoho sie danach wieder als offen führt" in note for note in made.notes)
    assert any("auch nach dem Stornieren als abgerechnet" in note for note in voided.notes)
    plain = record_of(writer, "invoices", invoice_number="RE-2026-014")
    assert not any("erfasste Zeiten" in note for note in delete_plan(module, plain, writer.company).notes)
    assert book(writer, voided).status == BOOKED
    assert any(e["invoice_id"] == first.record_id for e in entries(zoho).values())  # as seen with the real Zoho
    gone = delete_plan(module, writer.client.get(f"invoices/{first.record_id}")["invoice"], writer.company)
    assert book(writer, gone).status == BOOKED
    assert not any(e["invoice_id"] == first.record_id for e in entries(zoho).values())


def test_a_copy_points_to_the_menu(writer):
    last, before = writer.masters.last("invoice", "K001", 2)
    last["line_items"][0]["time_entry_ids"] = ["Z1"]
    assert any("5.5 im Menü" in note for note in new_invoice(writer, [last, before]).notes)


# --- the screens ---


async def test_from_the_menu_to_the_booking(ui, writing, zoho):  # noqa: F811
    await ui.go("5.5")
    assert isinstance(ui.screen, ChoiceDialog)
    assert [c.label.split(",")[0] for c in ui.screen.choices] == ["Nordlicht Beratung GmbH", "Uferwind AG"]
    await ui.type("ufer", "enter")
    assert isinstance(ui.screen, HoursDialog)
    assert ui.shown("#worth") == "12:30 Stunden, 4 Einträge, 1 Rechnungszeile, 1.375,00 USD"
    assert ui.screen.query_one("#start", Input).value == "03.06.2026"
    ui.screen.query_one("#start", Input).value = "8.6.26"
    ui.screen.query_one("#way", Select).value = ENTRY
    ui.screen.query_one("#notes", Checkbox).value = True
    await ui.settle()
    assert ui.shown("#worth") == "06:15 Stunden, 2 Einträge, 2 Rechnungszeilen, 687,50 USD"
    await ui.keys("f2")
    assert isinstance(ui.screen, FormScreen)
    assert "aus 06:15 erfassten Stunden, 10.06.2026 bis 11.06.2026" in ui.shown("#line-title")
    assert len(ui.rows("#lines")) == 2 and "Umzug" in ui.rows("#lines")[0][2]
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen) and "06:15 Stunden in 2 Einträgen" in ui.shown("#fields-view")
    await ui.type("MUSTER", "enter")
    assert len(zoho.writes()) == 1 and len(zoho.writes()[0].body["line_items"]) == 2
    assert sum(e["billed_status"] == "invoiced" and bool(e["invoice_id"]) for e in entries(zoho).values()) == 2


async def test_a_period_without_hours(ui):  # noqa: F811
    await ui.go("5.5")
    await ui.type("ufer", "enter")
    for start, end, said in (
        ("1.1.26", "2.1.26", "keine Stunden offen"),
        ("8.6.26", "7.6.26", "Bis liegt vor Von"),
        ("abc", "", "abc"),
    ):
        ui.screen.query_one("#start", Input).value, ui.screen.query_one("#end", Input).value = start, end
        await ui.keys("f2")
        assert isinstance(ui.screen, HoursDialog) and said in ui.shown("#worth")
    ui.screen.query_one("#start", Input).value = ui.screen.query_one("#end", Input).value = ""
    await ui.settle()
    assert ui.shown("#worth").startswith("12:30 Stunden")
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen)


async def test_nothing_is_open(ui, zoho):  # noqa: F811
    for entry in entries(zoho).values():
        entry["billed_status"] = "invoiced"
    await ui.go("5.5")
    assert isinstance(ui.screen, MenuScreen) and "keine Stunden offen" in ui.message()


@pytest.mark.parametrize("command, word", [("1.6", "Uferwind"), ("5.1", "Bootshaus")])
async def test_from_a_customer_and_from_a_project(ui, command, word):  # noqa: F811
    await ui.go(command)
    row = next(i for i, cells in enumerate(ui.rows()) if any(word in cell for cell in cells))
    ui.screen.query_one("#table").move_cursor(row=row)
    await ui.keys("f9")
    actions = [code for code, _ in ui.screen.actions]
    await ui.keys(str(actions.index("hours") + 1))
    assert isinstance(ui.screen, HoursDialog) and ui.shown("#worth").startswith("12:30 Stunden")
