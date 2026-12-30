"""What Zoho creates by itself: entered, changed, stopped, resumed and deleted."""

from datetime import date
from decimal import Decimal

import pytest

from test_credits import fixed_day  # noqa: F401, the day of the invented books
from test_forms import CASES, change, plan
from test_writes import book
from zohoterm.demo.server import Fault
from zohoterm.forms import FORMS, build, delete_plan, form_for, load, status_plan
from zohoterm.modules import MODULES
from zohoterm.session import Query, load_page, load_record
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

INVOICES, BILLS, EXPENSES = (MODULES[key] for key in ("recurringinvoices", "recurringbills", "recurringexpenses"))
KINDS = [
    (INVOICES, "Betreuung Nordlicht", "Schulung Uferwind"),
    (BILLS, "Miete Büro", "Kopierer"),
    (EXPENSES, "Mobilfunk", "Fachzeitschrift"),
]  # the list, one that runs and one that is stopped


def rows(session, module, status=0):
    return load_page(session, module, Query(status)).rows


def profile(session, module, name):
    """The record as the screens load it, by the row of its list."""
    return load_record(session, module, next(r for r in rows(session, module) if r["recurrence_name"] == name))


def typed(key, **other):
    """What a person types into an empty form, with something else in one field or without it."""
    values, lines = CASES[key]
    return {k: v for k, v in {**values, **other}.items() if v is not None}, lines


def act(session, module, record, key):
    return status_plan(module, next(a for a in module.actions if a.key == key), record, session.company)


# --- entering ---


def test_an_invoice_for_every_quarter(writer, zoho):
    made = plan(writer, "recurringinvoice", *CASES["recurringinvoice"])
    assert (made.request.method, made.request.path) == ("POST", "recurringinvoices")
    body = dict(made.request.body)
    first, second = body.pop("line_items")
    assert body == {
        "recurrence_name": "Hotline",
        "customer_id": "K001",
        "repeat_every": 3,
        "recurrence_frequency": "months",
        "start_date": "2026-07-01",
        "end_date": "2027-06-30",
        "currency_id": "C-USD",
        "is_inclusive_tax": False,
        "payment_terms": 30,
        "payment_terms_label": "Net 30",
        "reference_number": "BE-9",
        "notes": "Danke",
        "terms": "Festpreis",
    }
    assert first["quantity"] == 2 and first["tax_id"] == "T18" and second["rate"] == 120.5
    shown = dict(made.preview)
    assert shown["Wiederholung"] == "alle 3 Monate ab 01.07.2026 bis 30.06.2027" and shown["Gesamt"] == "2.244,50 USD"
    assert "Den Kurs für USD setzt Zoho selbst." in made.notes and any("Entwürfe bleiben" in n for n in made.notes)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.differences == [] and len(zoho.writes()) == 1
    row = next(r for r in rows(writer, INVOICES) if r["recurrence_name"] == "Hotline")
    assert (row["status"], row["next_invoice_date"]) == ("active", "2026-07-01")


def test_a_bill_every_other_week(writer):
    made = plan(writer, "recurringbill", *CASES["recurringbill"])
    body = made.request.body
    assert (body["repeat_every"], body["recurrence_frequency"], body["vendor_id"]) == (2, "weeks", "K011")
    assert "end_date" not in body and "exchange_rate" not in body
    assert dict(made.preview)["Wiederholung"] == "alle 2 Wochen ab 01.07.2026, ohne Ende"
    assert made.notes == ("Zoho legt die Belege an jedem Termin selbst an, ohne noch einmal zu fragen.",)


def test_an_expense_has_its_account_in_the_head(writer):
    made = plan(writer, "recurringexpense", *CASES["recurringexpense"])
    body = made.request.body
    assert "line_items" not in body and (body["account_id"], body["amount"]) == ("A2020", 11800)
    assert body["paid_through_account_id"] == "A1003" and body["tax_id"] == "T18" and body["is_inclusive_tax"] is True
    shown = dict(made.preview)
    assert shown["Wiederholung"] == "jedes Jahr ab 01.07.2026, ohne Ende"
    assert "Gesamt" in shown and not made.table


@pytest.mark.parametrize(
    "key, other, problem",
    [
        ("recurringinvoice", {"recurrence_name": None}, "Name fehlt"),
        ("recurringinvoice", {"recurrence_name": "x" * 101}, "höchstens 100 Zeichen"),
        ("recurringinvoice", {"start_date": None}, "Beginn fehlt"),
        ("recurringinvoice", {"end_date": "30.6.26"}, "Ende liegt vor dem Beginn"),
        ("recurringinvoice", {"repeat_every": "0"}, "ganze Zahl ab 1"),
        ("recurringbill", {"repeat_every": "1,5"}, "ganze Zahl ab 1"),
        ("recurringbill", {"recurrence_frequency": "Quartal"}, "möglich sind Tage, Wochen, Monate, Jahre"),
        ("recurringbill", {"tax_mode": None}, "brutto oder netto"),
        ("recurringexpense", {"amount": "0"}, "größer als null"),
        ("recurringexpense", {"paid_through": None}, "Bezahlt über fehlt"),
        ("recurringexpense", {"account": "1003"}, "dasselbe Konto"),
    ],
)
def test_what_is_refused(writer, key, other, problem):
    with pytest.raises(InputError, match=problem):
        plan(writer, key, *typed(key, **other))


@pytest.mark.parametrize("key", ["recurringinvoice", "recurringbill"])
def test_nothing_without_a_line(writer, key):
    with pytest.raises(InputError, match="Mindestens eine Position"):
        plan(writer, key, CASES[key][0], [])


def test_what_the_dates_mean_is_said(writer):
    def notes(**other):
        return " ".join(plan(writer, "recurringbill", *typed("recurringbill", **other)).notes)

    assert "nicht in der Zukunft" not in notes(start_date="16.6.26")
    assert "nicht in der Zukunft" in notes(start_date="15.6.26")
    assert "Ende ist schon vorbei" in notes(start_date="1.5.26", end_date="1.6.26")


@pytest.mark.parametrize("module, name, _", KINDS)
def test_a_second_one_of_the_same_name_is_found(writer, zoho, module, name, _):
    key = module.form
    made = plan(writer, key, *typed(key, recurrence_name=f" {name.upper()} "))
    review = writer.gate.review(made)
    assert (
        len(review.duplicates) == 1 and review.duplicates[0].startswith(f"{name} (") and review.word.endswith("DOPPELT")
    )
    outcome = writer.gate.execute(made, review, review.word)
    assert outcome.status == REFUSED and "already been used" in outcome.message and len(zoho.writes()) == 1


def test_a_lost_answer_is_looked_up_and_not_repeated(writer, zoho):
    zoho.faults.append(Fault("lost", "POST", "recurringexpenses"))
    outcome = book(writer, plan(writer, "recurringexpense", *CASES["recurringexpense"]))
    assert outcome.status == UNCLEAR and "Parkplatz" in outcome.check and "in Zoho gefunden" in outcome.check
    assert len(zoho.writes()) == 1


# --- changing ---


def kept(before, after):
    """What a change has lost, apart from what moves by itself."""
    moving = {"last_modified_time", "line_items", "line_item", "repeat_every"}
    moving |= {key for key in before if key.startswith("next_")}
    return {k: (v, after.get(k)) for k, v in before.items() if k not in moving and v != after.get(k)}


@pytest.mark.parametrize("module, name, _", KINDS)
def test_a_change_keeps_everything_else(writer, zoho, module, name, _):
    old = profile(writer, module, name)
    more = {"tax_mode": "netto"} if module is INVOICES else {}  # not documented in its record
    made = change(writer, module.form, old, repeat_every="5", **more)
    assert (made.request.method, made.request.path) == ("PUT", f"{module.path}/{old[module.id_field]}")
    assert ("Abstand bisher", str(old["repeat_every"])) in made.preview
    assert any("gilt für künftige Belege" in note for note in made.notes)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.differences == [], outcome.differences
    new = profile(writer, module, name)
    assert new["repeat_every"] == 5 and kept(old, new) == {}
    for before, after in zip(old.get("line_items", []), new.get("line_items", []), strict=True):
        assert {k: v for k, v in before.items() if after.get(k) != v} == {}
    assert len(zoho.writes()) == 1


def test_tags_rate_and_terms_go_back_with_a_change(writer):
    old = profile(writer, INVOICES, "Betreuung Nordlicht")
    body = change(writer, "recurringinvoice", old, notes="Neu").request.body
    (line,) = body["line_items"]
    assert line["line_item_id"] == old["line_items"][0]["line_item_id"] and line["project_id"] == "PR1"
    assert line["tags"] == [{"tag_id": "T1", "tag_option_id": "T1A"}]
    assert body["exchange_rate"] == old["exchange_rate"] and body["payment_terms_label"] == "Net 30"


def test_another_currency_leaves_the_rate_to_zoho(writer):
    old = profile(writer, INVOICES, "Betreuung Nordlicht")
    made = change(writer, "recurringinvoice", old, currency="EUR")
    assert "exchange_rate" not in made.request.body and "Den Kurs für EUR setzt Zoho selbst." in made.notes


def test_prices_of_an_invoice_with_tax_are_asked_for(writer):
    """Zoho does not say whether they include it, and a guess would change what the customer pays."""
    old = profile(writer, INVOICES, "Wartung Kilima")
    assert "is_inclusive_tax" not in old and "tax_mode" not in load(FORMS["recurringinvoice"], old, writer.masters)[0]
    with pytest.raises(InputError, match="brutto oder netto"):
        change(writer, "recurringinvoice", old, repeat_every="2")


def test_terms_zoho_does_not_name_are_pointed_out(writer):
    old = profile(writer, INVOICES, "Betreuung Nordlicht")
    assert not any("Zahlungsziel" in n for n in change(writer, "recurringinvoice", old, notes="Neu").notes)
    silent = {k: v for k, v in old.items() if not k.startswith("payment_terms")}
    made = change(writer, "recurringinvoice", silent, notes="Neu")
    assert "payment_terms" not in made.request.body and any("Zahlungsziel dieser Vorlage" in n for n in made.notes)


def test_an_end_is_set_and_taken_out_again(writer):
    for text, stored in (("31.12.2026", "2026-12-31"), ("", "")):
        old = profile(writer, EXPENSES, "Mobilfunk")
        made = change(writer, "recurringexpense", old, end_date=text)
        assert made.request.body["end_date"] == stored
        assert book(writer, made).differences == []
        assert profile(writer, EXPENSES, "Mobilfunk")["end_date"].strip()[:10] == stored


def test_an_end_zoho_did_not_take_is_reported(writer, zoho, monkeypatch):
    books = zoho.of("muster")
    real = books._recurring
    monkeypatch.setattr(books, "_recurring", lambda path, body, old: real(path, {**body, "end_date": ""}, old))
    made = change(writer, "recurringbill", profile(writer, BILLS, "Miete Büro"), end_date="31.12.2026")
    outcome = book(writer, made)
    assert outcome.differences == ["Endet am: 31.12.2026 erwartet, leer gefunden"]


@pytest.mark.parametrize("module, _, name", KINDS)
def test_a_stopped_one_stays_stopped(writer, zoho, module, _, name):
    old = profile(writer, module, name)
    made = change(writer, module.form, old, repeat_every="4")
    assert any(note.startswith("Angehalten bleibt angehalten") for note in made.notes)
    outcome = book(writer, made)
    assert outcome.differences == [] and outcome.record["status"] == "stopped"


def test_one_that_starts_again_by_itself_is_reported(writer, zoho, monkeypatch):
    books = zoho.of("muster")
    real = books._recurring
    monkeypatch.setattr(books, "_recurring", lambda *args: {**real(*args), "status": "active"})
    made = change(writer, "recurringbill", profile(writer, BILLS, "Kopierer"), repeat_every="4")
    assert book(writer, made).differences == ["Status: angehalten erwartet, aktiv gefunden"]


def test_an_expense_reads_days_with_a_time_and_blanks(writer):
    old = profile(writer, EXPENSES, "Mobilfunk")
    assert old["start_date"].endswith("T00:00:00.000Z") and old["end_date"] == " " and "line_item" in old
    values, lines = load(FORMS["recurringexpense"], old, writer.masters)
    assert values["start_date"] == date(2026, 4, 12) and "end_date" not in values and lines == []
    assert values["account"].id == "A2030" and values["tax"].id == "T18" and values["amount"] == Decimal(30000)


def test_the_account_of_an_expense_may_stand_in_its_line_only(writer):
    old = profile(writer, EXPENSES, "Mobilfunk")
    bare = {k: v for k, v in old.items() if k not in ("account_id", "account_name", "tax_id", "tax_name")}
    values, _ = load(FORMS["recurringexpense"], bare, writer.masters)
    assert values["account"].id == "A2030" and values["tax"].id == "T18"


def test_an_expense_with_several_lines_is_left_to_zoho(writer):
    old = profile(writer, EXPENSES, "Mobilfunk")
    with pytest.raises(InputError, match="mehrere Zeilen"):
        form_for(EXPENSES, {**old, "line_items": [{}, {}]})


@pytest.mark.parametrize("module, name, _", KINDS)
def test_changed_by_somebody_else_in_the_meantime(writer, zoho, module, name, _):
    """An expense has no time of its last change, so what is about to be replaced counts."""
    old = profile(writer, module, name)
    made = change(writer, module.form, old, repeat_every="5", **({"tax_mode": "netto"} if module is INVOICES else {}))
    record = zoho.of("muster").record("books", module.path, old[module.id_field])
    record.update(repeat_every=9, last_modified_time="2026-06-15T12:00:00+0300")
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, made)
    assert zoho.writes() == []


@pytest.mark.parametrize("module, name, _", KINDS)
def test_a_copy_wants_a_name_and_a_start_of_its_own(writer, module, name, _):
    form = FORMS[module.form]
    values, lines = load(form, profile(writer, module, name), writer.masters, copy=True)
    assert not {"recurrence_name", "start_date", "end_date"} & set(values)
    assert values["recurrence_frequency"] and values["repeat_every"]
    with pytest.raises(InputError, match="Name fehlt"):
        build(form, values, lines, writer.masters, writer.company)
    values |= {"recurrence_name": "Zwei", "start_date": date(2026, 7, 1)}
    made = build(form, values, lines, writer.masters, writer.company)
    assert made.request.method == "POST" and book(writer, made).differences == []


# --- stopping, resuming and deleting ---


@pytest.mark.parametrize("module, running, stopped", KINDS)
def test_stop_and_resume(writer, zoho, module, running, stopped):
    made = act(writer, module, profile(writer, module, running), "stop")
    assert made.request.path.endswith("/status/stop") and made.request.body is None
    assert any("legt danach nichts mehr an" in note for note in made.notes)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.differences == [] and outcome.record["status"] == "stopped"
    names = {r["recurrence_name"] for r in rows(writer, module, 2)}
    assert names == {running, stopped}
    outcome = book(writer, act(writer, module, profile(writer, module, stopped), "resume"))
    assert outcome.differences == [] and outcome.record["status"] == "active"
    assert [s.path.split("/")[-1] for s in zoho.writes()] == ["stop", "resume"]


def test_what_fits_the_status_is_offered():
    for module, _, _ in KINDS:
        offered = {status: [a.key for a in module.actions if status in a.when] for status in ("active", "stopped")}
        assert offered == {"active": ["stop"], "stopped": ["resume"]}
        assert not any("expired" in a.when for a in module.actions)


def test_stopped_twice_is_refused(writer, zoho):
    record = profile(writer, BILLS, "Miete Büro")
    zoho.of("muster").set_status("recurringbills", record["recurring_bill_id"], "stop")
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, act(writer, BILLS, record, "stop"))
    assert zoho.writes() == []


@pytest.mark.parametrize("module, name, _", KINDS)
def test_only_the_template_is_deleted(writer, zoho, module, name, _):
    made = delete_plan(module, profile(writer, module, name), writer.company)
    assert any("nur die Vorlage" in note for note in made.notes) and ("Name", name) in made.preview
    assert all(text for _, text in made.preview)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.check == "gelöscht, in Zoho nicht mehr vorhanden"
    assert name not in {r["recurrence_name"] for r in rows(writer, module)}


# --- the lists ---


@pytest.mark.parametrize("module, running, stopped", KINDS)
def test_the_lists_know_their_status(muster, module, running, stopped):
    assert [name for name, _ in module.filters] == ["Alle", "Aktiv", "Angehalten", "Abgelaufen"]
    found = [{r["recurrence_name"] for r in rows(muster, module, n)} for n in range(4)]
    assert running in found[1] and found[2] == {stopped} and found[0] == found[1] | found[2] | found[3]


def test_bills_are_filtered_here_when_zoho_does_not(muster, zoho, monkeypatch):
    """The documentation names the status for them, but not what Zoho does with it."""
    real = muster.client.page
    monkeypatch.setattr(
        muster.client,
        "page",
        lambda path, key, params=None, *args, **kw: real(
            path, key, {k: v for k, v in (params or {}).items() if k != "status"}, *args, **kw
        ),
    )
    assert [r["recurrence_name"] for r in rows(muster, BILLS, 2)] == ["Kopierer"]


def test_a_list_key_in_one_word_is_understood(muster, monkeypatch):
    monkeypatch.setattr(muster.client, "get", lambda *args, **kw: {"recurringbills": [{"recurring_bill_id": "1"}]})
    assert muster.client.page("recurringbills", "recurring_bills")[0] == [{"recurring_bill_id": "1"}]
