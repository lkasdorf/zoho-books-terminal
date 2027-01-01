"""Reports of Zoho Expense: entered, filled with expenses, handed in and taken back."""

from datetime import date

import pytest
from textual.widgets import DataTable, Input

from test_forms import CASES, book, fixed_day, plan  # noqa: F401, the day of the invented books
from test_ui import Driver, ui, writing  # noqa: F401
from zohoterm import expense_reports as reports
from zohoterm.demo.server import Fault, Refusal
from zohoterm.forms import FORMS, build, delete_plan, form_for, load, read_field, status_plan
from zohoterm.modules import MODULES
from zohoterm.session import Query, load_page, load_record
from zohoterm.ui.booking import (
    AddExpensesScreen,
    ExpenseReportScreen,
    FormScreen,
    LineDialog,
    PreviewScreen,
    SubmitScreen,
)
from zohoterm.ui.dialogs import MenuDialog
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError, differences

REPORTS, EXPENSES = MODULES["ze_reports"], MODULES["ze_expenses"]
NEW = {"report_name": "Fahrt nach Mwanza", "start_date": "2.6.26", "end_date": "5.6.26"}


def report(session, number="R2"):
    return load_record(session, REPORTS, {"report_id": number})


def free(session, *references):
    """Lines with the expenses that are in no report yet."""
    found = session.masters.choices("open_expenses")
    return [{"expense": c} for r in references for c in found if c.data["reference_number"] == r]


def inside(record):
    return [row["reference_number"] for row in record["expenses"]]


def submit(session, record, client=None, **typed):
    fields = {f.key: f for f in reports.SUBMIT.fields}
    values = reports.submit_values(record, session.masters)
    values |= {key: read_field(fields[key], text, session.masters) for key, text in typed.items()}
    return reports.submit_plan(record, values, client or session.client, session.company)


def done(session, made):
    outcome = book(session, made)
    assert (outcome.status, outcome.differences) == (BOOKED, []), (outcome.message, outcome.differences)
    assert "stimmt überein" in outcome.check
    return outcome.record


# --- a new report ---


def test_a_new_report_takes_its_expenses_along_in_one_booking(writer, zoho):
    made = plan(writer, "ze_report", *CASES["ze_report"])
    ids = [line["expense"].id for line in free(writer, "B-9", "B-10")]
    assert (made.request.method, made.request.path, made.request.product) == ("POST", "expensereports", "expense")
    assert made.request.body == {
        "report_name": "Fahrt nach Mwanza",
        "start_date": "2026-06-02",
        "end_date": "2026-06-05",
        "description": "Messe",
        "expenses": [{"expense_id": number, "order": i} for i, number in enumerate(ids, 1)],
    }
    assert dict(made.preview)["Auslagen"] == "2, zusammen 49.500,00 TZS"
    record = done(writer, made)
    assert record["status"] == "draft" and record["report_number"] == "ER-00005" and inside(record) == ["B-9", "B-10"]
    assert [s.path for s in zoho.writes()] == ["expensereports"] and writer.masters.choices("open_expenses") == []


def test_a_report_without_expenses_names_none(writer):
    made = plan(writer, "ze_report", NEW)
    assert "expenses" not in made.request.body and "description" not in made.request.body
    assert dict(made.preview)["Auslagen"] == "keine" and done(writer, made)["expenses"] == []


def test_a_name_that_zoho_gives_itself_is_explained(writer):
    """Zoho Expense can be set to name the reports, and then it passes over the name that was sent."""
    expect = {"report_name": plan(writer, "ze_report", NEW).expect["report_name"]}
    assert differences(expect, {"report_name": NEW["report_name"]}) == []
    (told,) = differences(expect, {"report_name": "Erika Muster June 2026"})
    assert told.startswith("Name: Zoho hat den Bericht 'Erika Muster June 2026' genannt") and "automatisch" in told


@pytest.mark.parametrize(
    "typed, found",
    [
        ({"report_name": "auslagen 06/2026"}, True),
        ({"start_date": "1.6.26", "end_date": "30.6.26"}, True),
        ({}, False),
    ],
)
def test_a_second_report_for_the_same_is_noticed(writer, typed, found):
    review = writer.gate.review(plan(writer, "ze_report", {**NEW, **typed}))
    assert bool(review.duplicates) is found and ("DOPPELT" in review.word) is found


def test_what_a_report_refuses(writer):
    with pytest.raises(InputError, match="Ende liegt vor dem Beginn"):
        plan(writer, "ze_report", {**NEW, "end_date": "1.6.26"})
    with pytest.raises(InputError, match="Zeile 2: Diese Auslage steht schon in Zeile 1"):
        plan(writer, "ze_report", NEW, [{"expense": "B-9"}, {"expense": "B-9"}])
    with pytest.raises(InputError, match="Name fehlt"):
        plan(writer, "ze_report", {k: v for k, v in NEW.items() if k != "report_name"})
    with pytest.raises(InputError, match="nicht gefunden"):  # it is in a report already
        plan(writer, "ze_report", NEW, [{"expense": "B-7"}])


def test_expenses_from_other_days_are_named_but_not_refused(writer):
    made = plan(writer, "ze_report", {**NEW, "end_date": "3.6.26"}, [{"expense": "B-9"}, {"expense": "B-10"}])
    (note,) = [n for n in made.notes if "Zeitraum" in n]
    assert "B-10" in note and "B-9" not in note
    done(writer, made)


def test_expenses_of_several_people_say_whose_they_are(writer, zoho):
    rows = [r for r in zoho.of("muster").table("expense", "expenses").values() if not r["report_id"]]
    assert "Erika" not in writer.masters.choices("open_expenses")[0].label
    rows[0]["created_by_name"], rows[1]["created_by_name"] = "Erika Beispiel", "Demo Nutzer"
    assert [c.label.split(", ")[-1] for c in writer.masters.choices("open_expenses")] == [
        "Erika Beispiel",
        "Demo Nutzer",
    ]
    found = writer.masters.choices("open_expenses")
    assert reports.mine(writer.masters) == [found[1]] and reports.own(found, "Erika Beispiel") == [found[0]]
    assert reports.own(found, "") == found and reports.own(found, "Max Muster") == []


# --- a changed one ---


def test_a_change_sends_everything_back_that_the_form_does_not_show(writer, zoho):
    stored = zoho.of("muster").table("expense", "expensereports")["R2"]
    stored["custom_fields"] = [{"customfield_id": "77", "label": "Kostenstelle", "value": "Lager"}]
    stored |= {"project_id": "P1", "tags": [{"tag_id": "9", "tag_option_id": "91", "tag_name": "Region"}]}
    old = report(writer)
    form = form_for(REPORTS, old)
    values, lines = load(form, old, writer.masters)
    assert form is FORMS["ze_report_head"] and lines == []
    made = build(
        form, {**values, "report_name": "Juni", "description": "Büro"}, [], writer.masters, writer.company, old
    )
    body = made.request.body
    assert (made.request.method, made.request.path) == ("PUT", "expensereports/R2")
    assert body["project_id"] == "P1" and body["tags"] == [{"tag_id": "9", "tag_option_id": "91"}]
    assert body["custom_fields"] == [{"customfield_id": "77", "value": "Lager"}]
    assert [part["expense_id"] for part in body["expenses"]] == [row["expense_id"] for row in old["expenses"]]
    assert dict(made.preview)["Name bisher"] == "Auslagen 06/2026"
    record = done(writer, made)
    assert record["report_name"] == "Juni" and inside(record) == ["B-7", "B-8"]
    assert {e["report_name"] for e in record["expenses"]} == {"Juni"}


def test_a_report_that_has_left_the_hand_is_only_copied(writer):
    old = report(writer, "R1")
    with pytest.raises(InputError, match="Der Bericht ist erstattet"):
        form_for(REPORTS, old)
    with pytest.raises(InputError, match="Der Bericht ist erstattet"):
        delete_plan(REPORTS, old, writer.company)
    form = form_for(REPORTS, old, copy=True)
    assert form.key == "ze_report" and load(form, old, writer.masters, copy=True) == (
        {"report_name": "Auslagen 05/2026"},
        [],
    )


def test_a_rejected_report_may_be_refused_and_says_so(writer, zoho):
    zoho.of("muster").table("expense", "expensereports")["R2"]["status"] = "rejected"
    made = reports.add_plan(report(writer), free(writer, "B-9"), writer.company)
    assert "Dokumentiert ist dieser Schritt nur für: Entwurf, zurückgeholt" in made.notes[0]
    outcome = book(writer, made)
    assert outcome.status == REFUSED and "nichts gebucht" in outcome.check


def test_a_deleted_report_leaves_its_expenses(writer, zoho):
    made = delete_plan(REPORTS, report(writer), writer.company)
    assert made.request.path == "expensereports/R2" and "Die Auslagen bleiben in Zoho" in made.notes[-1]
    outcome = book(writer, made)
    assert outcome.gone and outcome.status == BOOKED
    rows = [c.data["reference_number"] for c in writer.masters.choices("open_expenses")]
    assert sorted(rows) == ["B-10", "B-7", "B-8", "B-9"]


# --- expenses in and out ---


def test_expenses_go_into_a_report_and_out_again(writer, zoho):
    ids = [line["expense"].id for line in free(writer, "B-9", "B-10")]
    made = reports.add_plan(report(writer), free(writer, "B-9", "B-10"), writer.company)
    assert (made.request.path, made.request.body) == ("expensereports/R2/addexpenses", None)
    assert made.request.params == {"expense_ids": ",".join(ids)}
    shown = dict(made.preview)
    assert shown["Bisher im Bericht"].startswith("2,") and shown["Danach im Bericht"].startswith("4,")
    record = done(writer, made)
    assert inside(record) == ["B-7", "B-8", "B-9", "B-10"]
    row = next(r for r in record["expenses"] if r["reference_number"] == "B-7")
    made = reports.remove_plan(record, row, writer.company)
    assert made.request.path == "expensereports/R2/removeexpenses" and made.request.params == {
        "expense_ids": row["expense_id"]
    }
    assert inside(done(writer, made)) == ["B-8", "B-9", "B-10"]


def test_what_did_not_get_into_the_report_is_told(writer):
    made = reports.add_plan(report(writer), free(writer, "B-9"), writer.company)
    held = made.expect["expenses"]
    assert held(report(writer)["expenses"]) == "1 von 3 fehlen im Bericht"
    assert held(None) == "3 von 3 fehlen im Bericht"
    row = report(writer)["expenses"][0]
    held = reports.remove_plan(report(writer), row, writer.company).expect["expenses"]
    assert held(report(writer)["expenses"]) == "1 noch im Bericht"


def test_nothing_goes_into_a_report_that_somebody_has_changed(writer, zoho):
    made = reports.add_plan(report(writer), free(writer, "B-9"), writer.company)
    zoho.of("muster").table("expense", "expensereports")["R2"]["last_modified_time"] = "2026-06-15T10:00:00+0300"
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, made)
    assert zoho.writes() == []


def test_no_expense_no_booking(writer):
    with pytest.raises(InputError, match="Mindestens eine Auslage"):
        reports.add_plan(report(writer), [], writer.company)
    with pytest.raises(InputError, match="höchstens 200"):
        line = free(writer, "B-9")[0]["expense"]
        many = [{"expense": type(line)(str(n), "", line.data)} for n in range(201)]
        reports.add_plan(report(writer), many, writer.company)


# --- handing in and taking back ---


def test_a_report_goes_to_its_usual_approver(writer, zoho):
    made = submit(writer, report(writer), cc="buero@muster.example, chef@muster.example")
    assert (made.request.method, made.request.path) == ("POST", "expensereports/R2/submit")
    assert made.request.body == {"approver_id": "U4", "cc_mail_ids": ["buero@muster.example", "chef@muster.example"]}
    shown = dict(made.preview)
    assert shown["Genehmigt von"] == "Frieda Freigabe" and "chef@muster.example" in shown["Kopie an"]
    assert not any("Richtlinie" in note for note in made.notes) and "gesperrt" in made.notes[-1]
    assert done(writer, made)["status"] == "submitted"
    row = next(r for r in load_page(writer, EXPENSES, Query()).rows if r["reference_number"] == "B-7")
    with pytest.raises(InputError, match="Die Auslage ist eingereicht"):
        form_for(EXPENSES, row)


def test_what_is_against_the_policy_stands_in_the_preview(writer):
    record = done(writer, reports.add_plan(report(writer), free(writer, "B-9"), writer.company))
    (note,) = [n for n in submit(writer, record).notes if "Richtlinie" in n]
    assert "A receipt is required" in note and "B-9" in note


def test_a_check_that_fails_is_told_and_does_not_stop_it(writer, zoho):
    record = report(writer)
    zoho.faults.append(Fault("http_403", "GET", "expensereports/R2/validate"))
    assert any("nicht vorab geprüft" in note for note in submit(writer, record).notes)


def test_without_an_approver_zoho_decides(writer, zoho):
    made = reports.submit_plan(report(writer), {}, writer.client, writer.company)
    assert made.request.body == {} and any("bestimmt Zoho" in note for note in made.notes)
    assert done(writer, made)["approver_name"] == "Frieda Freigabe"


def test_who_may_not_see_the_users_can_still_submit(writer, zoho):
    zoho.faults.append(Fault("http_403", "GET", "users"))
    assert reports.submit_values(report(writer), writer.masters) == {}


def test_only_those_who_may_approve_are_offered(writer):
    assert [c.label for c in writer.masters.choices("approvers")] == ["Demo Nutzer", "Frieda Freigabe"]


def test_an_empty_report_is_not_handed_in(writer):
    record = done(writer, plan(writer, "ze_report", NEW))
    with pytest.raises(InputError, match="keine Auslagen"):
        submit(writer, record)


def test_a_submitted_report_comes_back_and_goes_out_again(writer, zoho):
    record = done(writer, submit(writer, report(writer)))
    with pytest.raises(InputError, match="Der Bericht ist eingereicht"):
        reports.add_plan(record, free(writer, "B-9"), writer.company)
    (action,) = [a for a in REPORTS.actions if a.fits(record)]
    made = status_plan(REPORTS, action, record, writer.company)
    assert made.request.path == "expensereports/R2/takeback" and made.request.body is None
    record = done(writer, made)
    assert record["status"] == "recalled" and [c.id for c in writer.masters.choices("draft_reports")] == ["R2"]
    assert writer.masters.choices("draft_reports")[0].label.endswith("zurückgeholt")
    found = load_page(writer, REPORTS, Query(filter_index=3)).rows
    assert REPORTS.filters[3][0] == "Zurückgeholt" and [r["report_id"] for r in found] == ["R2"]
    # the same request once more is meant this time, so it has to be confirmed as a second one
    made = submit(writer, record)
    assert "DOPPELT" in writer.gate.review(made).word and done(writer, made)["status"] == "submitted"


def test_a_lost_answer_is_looked_up_and_never_sent_again(writer, zoho):
    made = submit(writer, report(writer))
    zoho.faults.append(Fault("lost", "POST", "expensereports/R2/submit"))
    outcome = book(writer, made)
    assert outcome.status == UNCLEAR and "stimmt überein" in outcome.check and len(zoho.writes()) == 1


def test_the_first_expense_of_a_new_report_finds_the_control_number(writer):
    done(writer, plan(writer, "ze_report", NEW))
    writer.masters.reload()
    values, lines = CASES["ze_expense"]
    made = plan(writer, "ze_expense", {**values, "report": "ER-00005", "date": "3.6.26"}, lines)
    assert made.request.body["custom_fields"] == [{"customfield_id": "CF1", "value": "4711"}]


# --- on the screen ---


def at(ui, text):  # noqa: F811
    """Move to the row with this text."""
    row = next(i for i, cells in enumerate(ui.rows()) if any(text in cell for cell in cells))
    ui.screen.query_one("#table", DataTable).move_cursor(row=row)


async def choose(ui, text):  # noqa: F811
    assert isinstance(ui.screen, MenuDialog), ui.message()
    actions = [title for _, title in ui.screen.actions]
    await ui.keys(str(next(i for i, title in enumerate(actions, 1) if text in title)))


async def confirm(ui, word="muster"):  # noqa: F811
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    await ui.type(word, "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")
    await ui.keys("f12")


@pytest.fixture
def june(monkeypatch, zoho):
    """The screens stand in the middle of June 2026 too."""
    from zohoterm import values

    class Day(date):
        @classmethod
        def today(cls):
            return cls(2026, 6, 15)

    monkeypatch.setattr(values, "date", Day)
    return zoho


async def test_a_new_report_proposes_the_expenses_of_its_days(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.2+")
    assert isinstance(ui.screen, ExpenseReportScreen), ui.message()
    fields = {key: ui.screen.query_one(f"#f-{key}", Input) for key in ("start_date", "end_date", "report_name")}
    assert (fields["start_date"].value, fields["end_date"].value) == ("01.06.2026", "30.06.2026")
    assert [r[0].split(", ")[-1] for r in ui.rows("#lines")] == ["B-9", "B-10"]
    assert "2, zusammen 49.500,00 TZS" in ui.shown("#sums")
    fields["start_date"].focus()
    fields["start_date"].value = "4.6.26"
    await ui.keys("tab")
    assert [r[0].split(", ")[-1] for r in ui.rows("#lines")] == ["B-10"] and fields["end_date"].value == "30.06.2026"
    fields["start_date"].focus()
    fields["start_date"].value = "4.7.26"
    await ui.keys("tab")
    assert ui.rows("#lines") == [] and fields["end_date"].value == "31.07.2026"
    fields["start_date"].focus()
    fields["start_date"].value = "2.6.26"
    await ui.keys("tab")
    ui.screen.query_one("#lines").focus()
    await ui.keys("f8")  # the first one stays out, and from now on the lines are those of the person
    fields["report_name"].value = "Fahrt nach Mwanza"
    fields["end_date"].value = "29.6.26"
    await ui.keys("f2")
    assert [r[-1] for r in ui.rows("#plan-lines")] != [] and len(ui.rows("#plan-lines")) == 1
    await confirm(ui)
    assert [s.path for s in june.writes()] == ["expensereports"]


async def test_marked_expenses_go_into_a_report_with_one_booking(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.1")
    for reference in ("B-9", "B-10", "B-8"):
        at(ui, reference)
        await ui.keys("b")
    await ui.keys("enter")
    assert isinstance(ui.screen, ListScreen) and "Schon in einem Bericht" in ui.message() and "B-8" in ui.message()
    assert sorted(ui.screen.codes.values()) == ["B", "B", "B"]
    at(ui, "B-8")
    await ui.keys("space", "enter")
    await choose(ui, "ER-00002")
    await confirm(ui)
    (sent,) = june.writes()
    assert sent.path == "expensereports/R2/addexpenses" and sent.params["expense_ids"].count(",") == 1
    assert isinstance(ui.screen, ListScreen) and all("ohne Bericht" not in cells for cells in ui.rows())


async def test_marked_expenses_can_begin_a_new_report(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.1")
    at(ui, "B-9")
    await ui.keys("b", "enter")
    await choose(ui, "Neuer Bericht")
    assert isinstance(ui.screen, ExpenseReportScreen) and len(ui.rows("#lines")) == 1
    assert ui.screen.query_one("#f-end_date", Input).value == "30.06.2026"
    await ui.type("Ein Zettel", "f2")
    await confirm(ui, "muster doppelt")  # the draft in the books is about the same days
    record = june.of("muster").table("expense", "expensereports")
    assert [r["report_name"] for r in record.values()][-1] == "Ein Zettel"


async def test_a_report_is_filled_submitted_and_taken_back(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.2")
    at(ui, "ER-00002")
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen)
    await ui.keys("f9")
    await choose(ui, "Auslagen hinzufügen")
    assert isinstance(ui.screen, AddExpensesScreen) and len(ui.rows("#lines")) == 2
    assert "im Bericht: 2, zusammen 43.500,00 TZS" in ui.shown("#facts")
    await ui.keys("f6")
    assert isinstance(ui.screen, LineDialog)
    await ui.keys("f12", "f8", "f2")
    await confirm(ui)
    assert isinstance(ui.screen, RecordScreen) and len(ui.rows("#section-0")) == 3
    await ui.keys("f9")
    await choose(ui, "Auslage herausnehmen")
    await choose(ui, "B-7")
    await confirm(ui)
    assert len(ui.rows("#section-0")) == 2
    await ui.keys("f9")
    await choose(ui, "Einreichen")
    assert isinstance(ui.screen, SubmitScreen) and ui.screen.query_one("#f-approver", Input).value == "Frieda Freigabe"
    await ui.keys("f2")
    assert "Verstoß gegen die Richtlinie" in ui.shown("#warnings")
    await confirm(ui)
    assert "eingereicht" in ui.shown("#head") and "Frieda Freigabe" in ui.shown("#head")
    await ui.keys("f9")
    assert not {"add", "remove", "submit", "2", "4"} & {key for key, _ in ui.screen.actions}
    await choose(ui, "Zurückholen")
    await confirm(ui)
    assert "zurückgeholt" in ui.shown("#head")
    assert [s.path.rpartition("/")[2] for s in june.writes()] == ["addexpenses", "removeexpenses", "submit", "takeback"]


async def test_f6_in_a_report_enters_an_expense_for_it(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.2")
    at(ui, "ER-00002")
    await ui.keys("enter", "f6")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == "ze_expense", ui.message()
    fields = {
        key: ui.screen.query_one(f"#f-{key}", Input) for key in ("date", "report", "reimbursable", "paid_through")
    }
    assert fields["date"].value == "15.06.2026" and fields["report"].value.startswith("ER-00002")
    assert fields["reimbursable"].value == "ja" and not fields["paid_through"].parent.display
    await ui.keys("tab", "tab")
    await ui.type("Taxi", "tab")
    await ui.type("M-Pesa", "tab")
    assert ui.app.focused is fields["reimbursable"]
    await ui.type("nein", "tab")
    assert ui.app.focused is fields["paid_through"]  # it is there as soon as it is needed
    await ui.type("1003", "enter")
    assert fields["paid_through"].value.startswith("1003") and ui.app.focused.id == "f-tax_mode"
    await ui.keys("f6")
    assert isinstance(ui.screen, LineDialog)
    await ui.type("2020", "tab")
    await ui.type("3000", "f2")
    await ui.keys("f2")
    await confirm(ui)
    (sent,) = june.writes()
    assert sent.body["report_id"] == "R2" and sent.body["paid_through_account_id"] == "A1003"
    assert isinstance(ui.screen, RecordScreen) and [r[-2:] for r in ui.rows("#section-0")][-1] == ["nein", "3.000,00"]
    assert "46.500,00" in ui.shown("#head") and "43.500,00" in ui.shown("#head")  # the whole and what is paid back


async def test_the_account_goes_away_again_with_reimbursable(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.1+")
    who, account = (ui.screen.query_one(f"#f-{key}", Input) for key in ("reimbursable", "paid_through"))
    who.focus()
    await ui.type("nein", "enter")
    assert ui.app.focused is account
    await ui.type("gibt es nicht", "shift+tab")
    assert account.has_class("wrong") and ui.app.focused is who
    await ui.type("ja", "enter")
    assert not account.parent.display and ui.app.focused.id == "f-tax_mode"
    ui.screen.query_one("#f-date", Input).focus()
    await ui.keys("f2")
    assert "Bericht (Entwurf) fehlt" in ui.message()  # and not a word about the hidden account


async def test_f6_leaves_the_day_open_if_today_is_not_in_the_report(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    june.of("muster").table("expense", "expensereports")["R2"]["end_date"] = "2026-06-10"
    await ui.go("7.2")
    at(ui, "ER-00002")
    await ui.keys("f9")
    await choose(ui, "Neue Auslage")
    assert isinstance(ui.screen, FormScreen) and ui.screen.query_one("#f-date", Input).value == ""


async def test_f6_belongs_to_reports_that_still_take_expenses(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.2")
    at(ui, "ER-00001")
    await ui.keys("enter", "f6")
    assert isinstance(ui.screen, RecordScreen) and "nimmt keine Auslagen mehr auf" in ui.message()
    await ui.keys("f9")
    assert "new" not in {key for key, _ in ui.screen.actions}
    await ui.keys("f12", "f12", "f3")
    await ui.go("7.1")
    await ui.keys("enter", "f6")
    assert isinstance(ui.screen, RecordScreen) and "Neue Auslage" not in str(ui.screen.active_bindings)


async def test_the_list_of_expenses_shows_text_and_the_whole_name_of_the_report(writing, june):  # noqa: F811
    ui, name = writing, "Demo Nutzer Juni 2026 und Anfang Juli"  # noqa: F811
    books = june.of("muster")
    books.table("expense", "expensereports")["R2"]["report_name"] = name
    for row in books.in_report("R2"):
        row["report_name"] = name
    await ui.go("7.1")
    row = next(cells for cells in ui.rows() if "B-7" in cells)
    assert "Auslage" in row and name in row
    wide = {c.label.plain: c.width for c in ui.screen.query_one("#table", DataTable).ordered_columns}
    assert wide["Bericht"] >= len(name)


def test_the_simulated_zoho_does_not_look_for_the_expenses_in_the_content(june):
    """The real one refused them there, although its documentation shows them so."""
    books = june.of("muster")
    with pytest.raises(Refusal, match="Invalid value passed for expense_ids"):
        report = books.record("expense", "expensereports", "R2")
        books.handle_report(report, "removeexpenses", {}, {"expense_ids": "X1"})


async def test_an_expense_leaves_its_report_from_its_own_list(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    rows = june.of("muster").in_report("R2")
    expense_id = next(row["expense_id"] for row in rows if row["reference_number"] == "B-7")
    await ui.go("7.1")
    at(ui, "B-7")
    await ui.keys("f9")
    await choose(ui, "Aus dem Bericht nehmen")
    await ui.keys("f11")
    assert ui.shown("#technical") == f"POST expense/expensereports/R2/removeexpenses?expense_ids={expense_id}"
    await confirm(ui)
    at(ui, "B-7")
    await ui.keys("f9")
    assert "In Bericht legen" in [title for _, title in ui.screen.actions]
    await ui.keys("f12")
    at(ui, "B-1")
    await ui.keys("f9")
    assert not {"B", "remove"} & {key for key, _ in ui.screen.actions}


async def test_an_empty_report_can_neither_give_nor_go(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    for row in june.of("muster").table("expense", "expenses").values():
        row["report_id"] = "R1"
    await ui.go("7.2")
    for action, said in (
        ("Einreichen", "Der Bericht hat keine Auslagen"),
        ("Auslage herausnehmen", "Der Bericht hat keine Auslagen"),
        ("Auslagen hinzufügen", "Es gibt keine Auslage ohne Bericht"),
    ):
        at(ui, "ER-00002")
        await ui.keys("f9")
        await choose(ui, action)
        assert isinstance(ui.screen, ListScreen) and said in ui.message()


assert Driver
