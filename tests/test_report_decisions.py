"""Reports of Zoho Expense, the other side: approved, sent back, paid back, and that taken back."""

from datetime import date

import pytest
from textual.widgets import Input

from test_expense_reports import REPORTS, at, choose, confirm, done, report  # noqa: F401
from test_forms import book, fixed_day, plan  # noqa: F401, the day of the invented books
from test_ui import ui, writing  # noqa: F401
from zohoterm import expense_reports as reports
from zohoterm.demo.server import Fault
from zohoterm.forms import read_field
from zohoterm.session import Query, load_page
from zohoterm.ui.booking import CancelScreen, FormScreen, PreviewScreen, ReimburseScreen, RejectScreen
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.values import InputError, owed
from zohoterm.writes import REFUSED, UNCLEAR

WAITING, UNPAID = "R3", "R4"
PAID = {"date": "10.6.26", "account": "1003"}


def stored(zoho, number):
    return zoho.of("muster").table("expense", "expensereports")[number]


def approve(session, number=WAITING):
    return reports.approve_plan(report(session, number), session.masters, session.company)


def reject(session, number=WAITING, reason="Der Beleg M-2 fehlt"):
    return reports.reject_plan(report(session, number), {"comments": reason}, session.masters, session.company)


def pay(session, number=UNPAID, **typed):
    record, fields = report(session, number), {f.key: f for f in reports.REIMBURSE.fields}
    values = reports.reimburse_values(record, session.masters)
    values |= {key: read_field(fields[key], text, session.masters) for key, text in {**PAID, **typed}.items()}
    return reports.reimburse_plan(record, values, session.masters, session.company)


def undo(session, number=UNPAID, reason="Falsches Konto"):
    return reports.cancel_plan(report(session, number), {"comments": reason}, session.company)


def on_account(session, account="A1003"):
    """What Books shows of reimbursements on this account."""
    rows = session.client.pages("banktransactions", "banktransactions", {"account_id": account})
    return [r for r in rows if r["transaction_type"] == "employee_reimbursement"]


# --- yes or no ---


def test_a_report_is_approved(writer, zoho):
    made = approve(writer)
    sent = made.request
    assert (sent.method, sent.path, sent.product) == ("POST", "expensereports/R3/approve", "expense")
    shown = dict(made.preview)
    assert shown["Von wem"] == "Max Muster" and shown["Auslagen"] == "2, zusammen 63.000,00 TZS"
    assert shown["Erstattungsfähig"] == "63.000,00 TZS" and len(made.table) == 3
    (receipt,) = [n for n in made.notes if "Ohne Beleg" in n]
    assert "M-2" in receipt and "M-1" not in receipt
    assert not any("ablehnen" in n or "eigener" in n for n in made.notes)
    assert done(writer, made)["status"] == "approved"
    assert [s.path for s in zoho.writes()] == ["expensereports/R3/approve"]


def test_what_speaks_against_it_stands_in_the_preview(writer, zoho):
    stored(zoho, WAITING).update(policy_violated=True, end_date="2026-05-13", approver_id="U4", approver_name="Frieda")
    text = "\n".join(approve(writer).notes)
    assert "gegen die Richtlinie der Firma" in text and "Nicht im Zeitraum des Berichts" in text
    assert "Vorgesehen ist Frieda, angemeldet ist Demo Nutzer" in text
    outcome = book(writer, approve(writer))
    assert outcome.status == REFUSED and stored(zoho, WAITING)["status"] == "submitted"


@pytest.mark.parametrize(
    "mine", [{"submitted_by": "U1"}, {"submitted_by": "", "submitter_email": "Demo@Terminal.example"}]
)
def test_ones_own_report_is_named_as_such(writer, zoho, mine):
    stored(zoho, WAITING).update(mine)
    assert any("eigener Bericht" in n for n in approve(writer).notes)


def test_who_may_not_see_the_users_can_still_approve(writer, zoho):
    zoho.faults.append(Fault("http_403", "GET", "users"))
    made = approve(writer)
    assert not any("angemeldet" in n for n in made.notes) and done(writer, made)["status"] == "approved"


def test_a_second_person_has_to_approve_it_too(writer, zoho):
    stored(zoho, WAITING).update(next_approver_id="U4", next_approver_name="Frieda Freigabe")
    made = approve(writer)
    assert "Danach geht der Bericht weiter an Frieda Freigabe." in made.notes
    record = done(writer, made)
    assert (record["status"], record["approver_name"]) == ("submitted", "Frieda Freigabe")


def test_a_report_is_sent_back_with_a_reason(writer, zoho):
    made = reject(writer)
    assert (made.request.path, made.request.body) == ("expensereports/R3/reject", {"comments": "Der Beleg M-2 fehlt"})
    assert dict(made.preview)["Grund"] == "Der Beleg M-2 fehlt"
    assert done(writer, made)["status"] == "rejected"
    sent = zoho.of("muster").mails[-1]
    assert (sent["to"], sent["comments"]) == ("max@terminal.example", "Der Beleg M-2 fehlt")
    with pytest.raises(InputError, match="Grund fehlt"):
        reports.reject_plan({**report(writer), "status": "submitted"}, {}, writer.masters, writer.company)


def test_a_decision_can_be_turned_round(writer):
    for make, status in ((approve, "approved"), (reject, "rejected"), (approve, "approved")):
        made = make(writer)
        assert not any("Zoho kann ablehnen" in note for note in made.notes)
        assert done(writer, made)["status"] == status


def test_nothing_to_decide(writer):
    for make in (approve, reject):
        with pytest.raises(InputError, match="Der Bericht ist Entwurf. Das geht nur, solange er eingereicht ist"):
            make(writer, "R2")
    with pytest.raises(InputError, match="Der Bericht ist genehmigt"):
        approve(writer, UNPAID)


def test_the_list_of_what_waits_for_me(writer, zoho):
    names = [name for name, _ in REPORTS.filters]
    query = Query(filter_index=names.index("Von mir zu genehmigen"))
    assert [r["report_id"] for r in load_page(writer, REPORTS, query).rows] == [WAITING]
    stored(zoho, WAITING)["approver_id"] = "U4"
    assert load_page(writer, REPORTS, query).rows == []


# --- the money ---


def test_a_report_is_reimbursed_and_books_knows_it(writer, zoho):
    made = pay(writer, reference_number="UE-77", notes="Juni")
    assert (made.request.path, made.request.product) == ("expensereports/R4/reimburse", "expense")
    assert made.request.body == {
        "date": "2026-06-10",
        "account_id": "A1003",
        "amount": 117500.0,
        "currency_id": "C-TZS",
        "reference_number": "UE-77",
        "notes": "Juni",
    }
    shown = dict(made.preview)
    assert shown["Von wem"] == "Frieda Freigabe" and shown["Betrag"] == "117.500,00 TZS" and "Kurs" not in shown
    assert any("überweist nichts" in n for n in made.notes) and any("in 3.6 zuordnen" in n for n in made.notes)
    record = done(writer, made)
    (row,) = record["reimbursements"]
    assert (record["status"], row["date"], row["amount"]) == ("reimbursed", "2026-06-10", 117500.0)
    (line,) = on_account(writer)
    assert (line["amount"], line["debit_or_credit"], line["payee"]) == (117500.0, "credit", "Frieda Freigabe")
    assert len(zoho.writes()) == 1


def test_only_what_is_reimbursable_is_paid(writer, zoho):
    rows = zoho.of("muster").table("expense", "expenses").values()
    next(r for r in rows if r["reference_number"] == "F-2")["is_reimbursable"] = False
    made = pay(writer)
    assert made.request.body["amount"] == 95000.0 and len(made.table) == 2
    assert done(writer, made)["status"] == "reimbursed"
    for row in rows:
        row["is_reimbursable"] = False
    stored(zoho, UNPAID).update(status="approved", reimbursements=[])
    with pytest.raises(InputError, match="nichts zu erstatten"):
        pay(writer)


def test_the_same_money_already_left_the_account(writer):
    assert not writer.gate.review(pay(writer)).duplicates
    typed = {"date": "8.6.26", "from_account": "1003", "to_account": "3010", "currency": "TZS", "amount": "117500"}
    done(writer, plan(writer, "transfer", typed))  # somebody has booked it in Books by hand
    review = writer.gate.review(pay(writer))
    assert len(review.duplicates) == 1 and "DOPPELT" in review.word
    assert not writer.gate.review(pay(writer, date="20.6.26")).duplicates
    assert not writer.gate.review(pay(writer, account="1001")).duplicates


def test_the_money_can_be_booked_only_once(writer, zoho):
    assert owed(report(writer, UNPAID))["amount_to_be_reimbursed"] == 117500
    done(writer, pay(writer))
    assert report(writer, UNPAID)["amount_to_be_reimbursed"] == 117500  # Zoho goes on naming it
    assert owed(report(writer, UNPAID))["amount_to_be_reimbursed"] == 0
    with pytest.raises(InputError, match="Der Bericht ist erstattet. Erstatten lässt sich nur ein genehmigter"):
        pay(writer)
    with pytest.raises(InputError, match="Der Bericht ist eingereicht"):
        pay(writer, WAITING)


def test_what_zoho_does_not_document_is_left_to_zoho(writer, zoho):
    row = stored(zoho, UNPAID)
    record = {**report(writer, UNPAID), "advance_payments": [{"advance_payment_id": "V1", "amount": 1000.0}]}
    del record["amount_to_be_reimbursed"]
    with pytest.raises(InputError, match="ein Vorschuss verrechnet, aber Zoho nennt den Rest nicht"):
        reports.to_pay(record)
    row.update(reimbursements=[{"date": "2026-06-01", "amount": 5.0}])
    with pytest.raises(InputError, match="steht schon eine Erstattung"):
        pay(writer)
    row["reimbursements"] = []
    with pytest.raises(InputError, match="Das Konto läuft in USD, der Bericht in TZS"):
        pay(writer, account=usd(writer))
    record = {**report(writer, UNPAID), "amount_to_be_reimbursed": 100000}
    account = read_field(reports.REIMBURSE.fields[1], "1003", writer.masters)
    values = {"date": date(2026, 6, 10), "account": account}
    made = reports.reimburse_plan(record, values, writer.masters, writer.company)
    assert any("noch zu erstatten 100.000,00 TZS" in n for n in made.notes)


def usd(session):
    return next(c.id for c in session.masters.choices("money") if c.data.get("currency_code") == "USD")


def test_a_report_in_a_foreign_currency_needs_a_rate(writer, zoho):
    stored(zoho, UNPAID).update(currency_id="C-USD", currency_code="USD")
    values = reports.reimburse_values(report(writer, UNPAID), writer.masters)
    assert values["foreign"] and values["exchange_rate"]
    made = pay(writer, account=usd(writer), exchange_rate="2500")
    assert made.request.body["exchange_rate"] == 2500 and made.request.body["currency_id"] == "C-USD"
    assert dict(made.preview)["Entspricht"] == "293.750.000,00 TZS zum Kurs 2.500,00"
    assert done(writer, made)["reimbursements"][0]["bcy_amount"] == 293750000.0
    stored(zoho, UNPAID).update(status="approved", reimbursements=[])
    with pytest.raises(InputError, match="Kurs für USD fehlt"):
        pay(writer, account=usd(writer), exchange_rate="0")


def test_a_lost_answer_is_looked_up_and_never_paid_twice(writer, zoho):
    made = pay(writer)
    zoho.faults.append(Fault("lost", "POST", "expensereports/R4/reimburse"))
    outcome = book(writer, made)
    assert outcome.status == UNCLEAR and "stimmt überein" in outcome.check and len(zoho.writes()) == 1


def test_a_payment_with_another_sum_is_noticed(writer, zoho):
    made = pay(writer)
    check = made.expect["reimbursements"]
    assert check([{"date": "2026-06-10", "amount": 117500}]) == ""
    assert check([{"date": "2026-06-10", "amount": 5}]) == "10.06.2026, 117.500,00 erwartet, 10.06.2026, 5,00 gefunden"
    assert check(None).endswith("leer gefunden")


def test_a_reimbursement_is_taken_back(writer, zoho):
    done(writer, pay(writer))
    made = undo(writer)
    assert made.request.path == "expensereports/R4/reimburse/cancel"
    assert made.request.body == {"comments": "Falsches Konto"}  # the real Zoho refuses without a reason
    assert made.request.form  # and does not see it in JSON
    assert dict(made.preview)["Erstattet"] == "10.06.2026, 117.500,00 TZS"
    assert dict(made.preview)["Grund"] == "Falsches Konto"
    with pytest.raises(InputError, match="Grund fehlt"):
        undo(writer, reason="")
    assert any("kommt dadurch nicht zurück" in n for n in made.notes)
    record = done(writer, made)
    assert record["status"] == "approved" and record["reimbursements"] == [] and on_account(writer) == []
    with pytest.raises(InputError, match="Der Bericht ist genehmigt, nicht erstattet"):
        undo(writer)


# --- on the screen ---


async def test_a_report_is_approved_paid_and_reopened(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.2")
    assert "E Auslagen erstatten" in ui.shown("#codes")
    at(ui, "ER-00003")
    await ui.keys("e", "enter")
    assert isinstance(ui.screen, ListScreen) and "genehmigte Expense-Berichte" in ui.message()
    await ui.keys("space")
    at(ui, "ER-00003")
    await ui.keys("enter", "f9")
    await choose(ui, "Genehmigen")
    assert isinstance(ui.screen, PreviewScreen) and "Ohne Beleg" in ui.shown("#warnings")
    await confirm(ui)
    assert isinstance(ui.screen, RecordScreen) and "genehmigt" in ui.shown("#head")
    await ui.keys("f9")
    assert "approve" not in {key for key, _ in ui.screen.actions}
    await choose(ui, "Auslagen erstatten")
    assert isinstance(ui.screen, ReimburseScreen) and "63.000,00 TZS" in ui.shown("#facts")
    assert ui.screen.query_one("#f-date", Input).value == "15.06.2026"
    assert not ui.screen.query_one("#f-exchange_rate", Input).parent.display
    ui.screen.query_one("#f-account", Input).focus()
    await ui.type("1003", "f2")
    await confirm(ui)
    assert "erstattet" in ui.shown("#head")
    assert [r[0] for r in ui.rows("#section-1")] == ["15.06.2026"]
    await ui.keys("f9")
    await choose(ui, "Erstattung zurücknehmen")
    assert isinstance(ui.screen, CancelScreen) and "erstattet" in ui.shown("#facts")
    await ui.keys("f2")
    assert isinstance(ui.screen, CancelScreen) and "Grund fehlt" in ui.message()
    await ui.type("Falsches Konto", "f2")
    await confirm(ui)
    assert "genehmigt" in ui.shown("#head")
    ends = [s.path.partition("/")[2].partition("/")[2] for s in june.writes()]
    assert ends == ["approve", "reimburse", "reimburse/cancel"]
    assert june.writes()[-1].body == {"comments": "Falsches Konto"}


async def test_a_report_goes_back_from_the_list(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.2")
    at(ui, "ER-00003")
    await ui.keys("f9")
    await choose(ui, "Zurückweisen")
    assert isinstance(ui.screen, RejectScreen) and "Kundenbesuche" in ui.screen.headline()
    await ui.keys("f2")
    assert isinstance(ui.screen, FormScreen) and "Grund fehlt" in ui.message()
    await ui.type("Beleg fehlt", "f2")
    await confirm(ui)
    (sent,) = june.writes()
    assert sent.body == {"comments": "Beleg fehlt"} and isinstance(ui.screen, ListScreen)


async def test_code_e_pays_a_report_and_says_why_not(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    stored(june, UNPAID)["reimbursements"] = [{"date": "2026-06-01", "amount": 5.0}]
    await ui.go("7.2")
    at(ui, "ER-00004")
    await ui.keys("e", "enter")
    assert isinstance(ui.screen, ListScreen) and "schon eine Erstattung" in ui.message()
    stored(june, UNPAID)["reimbursements"] = []
    at(ui, "ER-00004")
    await ui.keys("space", "e", "enter")
    assert isinstance(ui.screen, ReimburseScreen), ui.message()
