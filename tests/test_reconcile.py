"""Reconciling an account with its statement, against the rebuilt Zoho."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

from test_forms import book, plan
from test_statements import load_open
from zohoterm import reconcile
from zohoterm.bank import match_plan, release_plan, suggestions
from zohoterm.demo.server import Fault
from zohoterm.reconcile import (
    closing_of,
    load,
    numbers_of,
    propose,
    reconcile_plan,
    reconciliations,
    undo_plan,
    usual_end,
)
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

MAY = date(2026, 5, 31)


def run(session, plan):
    review = session.gate.review(plan)
    return session.gate.execute(plan, review, review.word)


def may(session, account="A1001", end=MAY):
    """Everything the statement of May needs: the books, its closing balance and the bookings that lead to it."""
    books = load(session.client, account)
    closing = books.balance(end)
    rows, fits = propose(books, books.start, end, closing)
    assert fits
    return books, closing, rows


def plan_for(session, account="A1001", end=MAY):
    books, closing, rows = may(session, account, end)
    return reconcile_plan(books, books.start, end, closing, rows, session.client, session.company)


# --- what there is ---


def test_the_next_period_follows_the_last_one(muster):
    books = load(muster.client, "A1001")
    assert books.last["end_date"] == "2026-04-30" and books.start == date(2026, 5, 1)
    assert books.opening == Decimal("35154500.0") == closing_of(books.last)
    assert usual_end(books.start) == MAY and usual_end(date.today()) == date.today()
    # what is reconciled is not offered again
    assert all(row["date"] > "2026-04-30" for row in books.waiting(date(2026, 6, 15)))
    assert books.balance(date(2026, 6, 15)) == Decimal(str(books.account["balance"]))


def test_the_first_period_begins_with_the_first_booking(muster):
    books = load(muster.client, "A1002")
    assert books.last is None and books.opening == 0 and books.start == date(2025, 6, 20)
    assert reconciliations(muster.client, "A1002") == []


def test_on_a_credit_card_the_balance_is_what_is_owed(muster):
    books = load(muster.client, "A1004")
    end = date(2025, 12, 31)
    assert books.is_card and books.balance(end) == Decimal("51750")
    rows, fits = propose(books, books.start, end, Decimal("51750"))
    assert fits and books.moved(rows) == Decimal("51750") and len(rows) == 2


def test_lines_of_the_bank_come_before_days_in_the_suggestion(writer):
    """A booking of April that the bank reported in May belongs to May, one of May without a line does not."""
    books = load(writer.client, "A1001")
    row = {"transaction_type": "expense", "status": "matched", "debit_or_credit": "credit"}
    late = {**row, "transaction_id": "1", "date": "2026-04-29", "amount": 10.0}
    fine = {**row, "transaction_id": "2", "date": "2026-05-10", "amount": 5.0}
    open_ = {**fine, "transaction_id": "3", "status": "manually_added"}
    books = replace(books, rows=[open_, fine, late])
    rows, fits = propose(books, books.start, MAY, books.opening - 15)
    assert fits and rows == [late, fine]
    rows, fits = propose(books, books.start, MAY, books.opening - 10)  # without the lines: all of the period
    assert fits and rows == [fine, open_]
    rows, fits = propose(books, books.start, MAY, books.opening - 20)
    assert fits and rows == [late, fine, open_]
    rows, fits = propose(books, books.start, MAY, books.opening)
    assert not fits and rows == [late, fine]


def test_answers_in_another_shape_are_read_too(muster, monkeypatch):
    row = {"reconciliation_id": "1", "end_date": "2026-04-30", "closing_balance": "1,5"}
    monkeypatch.setattr(muster.client, "get", lambda path, params=None: {"reconciliations": row})
    assert reconciliations(muster.client, "A1001") == [row]
    with pytest.raises(InputError, match="nennt den Endsaldo"):
        closing_of(row)
    assert closing_of({"closing_balance": "12.50"}) == Decimal("12.50")


# --- the numbers of the bookings ---


def test_a_payment_goes_in_with_the_number_of_its_only_document(muster, monkeypatch):
    records = {
        "customerpayments/1": {"payment": {"invoices": [{"invoice_payment_id": "E1"}]}},
        "customerpayments/2": {"payment": {"invoices": [{"invoice_payment_id": "E2"}, {"invoice_payment_id": "E3"}]}},
        "customerpayments/3": {"payment": {"invoices": []}},
        "vendorpayments/4": {
            "vendorpayment": {"offset_account_id": "PAY", "bills": [{"bill_payment_id": "E4"}]},
        },
        # an advance that was set off later stays booked against its own account
        "vendorpayments/5": {
            "vendorpayment": {"offset_account_id": "PRE", "bills": [{"bill_payment_id": "E5"}]},
        },
        "chartofaccounts/PAY": {"chart_of_account": {"account_type": "accounts_payable"}},
        "chartofaccounts/PRE": {"chart_of_account": {"account_type": "other_current_asset"}},
    }
    monkeypatch.setattr(muster.client, "get", lambda path: records[path])
    rows = [{"transaction_id": n, "transaction_type": "customer_payment"} for n in "123"]
    rows += [{"transaction_id": n, "transaction_type": "vendor_payment"} for n in "45"]
    rows += [{"transaction_id": "6", "transaction_type": "expense"}]
    assert numbers_of(muster.client, rows) == ["E1", "2", "3", "E4", "5", "6"]


# --- reconcile ---


def test_a_period_is_reconciled_and_read_back(writer, zoho):
    made = plan_for(writer)
    outcome = run(writer, made)
    assert (outcome.status, outcome.differences) == (BOOKED, [])
    assert outcome.check == "Abstimmung steht in Zoho, zurückgelesen, stimmt überein" and outcome.record_id == "7002"
    sent = zoho.writes()[-1]
    assert sent.path == "bankaccounts/A1001/reconciliations" and sent.body["save_option"] == "reconcile"
    assert sent.body["start_date"] == "2026-05-01" and sent.body["end_date"] == "2026-05-31"
    # nothing but the numbers, the real one takes no objects
    assert all(isinstance(number, str) for number in sent.body["transactions_to_be_reconciled"])
    books = load(writer.client, "A1001")
    assert books.start == date(2026, 6, 1) and float(books.opening) == made.request.body["closing_balance"]
    assert books.waiting(MAY) == []


def test_payments_and_fees_go_in_with_everything_else(writer):
    """The month with payments in it: other numbers for them, and one for a payment with a fee."""
    values = {"customer": "Kilima", "account": "1001", "date": "10.05.2026", "amount": "1000"}
    values |= {"bank_charges": "50", "payment_mode": "Bank Transfer"}
    assert book(writer, plan(writer, "customerpayment", values)).status == BOOKED
    books, closing, rows = may(writer)
    pair = [r for r in rows if r["transaction_type"] == "customer_payment"]
    assert len(pair) == 2 and pair[0]["transaction_id"] == pair[1]["transaction_id"]
    made = reconcile_plan(books, books.start, MAY, closing, rows, writer.client, writer.company)
    assert len(made.request.body["transactions_to_be_reconciled"]) == len(rows) - 1
    assert run(writer, made).status == BOOKED
    end = date(2026, 6, 15)
    june = plan_for(writer, end=end)
    assert run(writer, june).status == BOOKED


def test_a_credit_card_is_reconciled(writer):
    made = plan_for(writer, "A1004", date(2025, 12, 31))
    assert any("erste Abstimmung" in note for note in made.notes)
    assert made.request.body["closing_balance"] == 51750.0 and run(writer, made).status == BOOKED


def test_what_does_not_add_up_never_goes_out(muster):
    books, closing, rows = may(muster)
    args = (muster.client, muster.company)
    with pytest.raises(InputError, match="Es fehlen noch 1,00 TZS"):
        reconcile_plan(books, books.start, MAY, closing + 1, rows, *args)
    with pytest.raises(InputError, match="keine Buchung markiert"):
        reconcile_plan(books, books.start, MAY, closing, [], *args)
    with pytest.raises(InputError, match="muss am 01.05.2026 beginnen"):
        reconcile_plan(books, date(2026, 5, 2), MAY, closing, rows, *args)
    with pytest.raises(InputError, match="Bis liegt vor Von"):
        reconcile_plan(books, books.start, date(2026, 4, 1), closing, rows, *args)
    with pytest.raises(InputError, match="Zukunft"):
        reconcile_plan(books, books.start, date.today() + timedelta(days=1), closing, rows, *args)


def test_what_is_left_out_is_said(muster):
    books, closing, rows = may(muster)
    left, taken = rows[0], rows[1:]
    out = closing - books.moved([left])
    notes = reconcile_plan(books, books.start, MAY, out, taken, muster.client, muster.company).notes
    assert any(note.startswith("Buchungen bis 31.05.2026, die offen bleiben: 1, zusammen") for note in notes)
    assert any("Bis 31.05.2026 noch nicht verbuchte Bankumsätze: 1." in note for note in notes)
    assert not any("Saldo am" in note for note in notes)  # the bookings left out explain the balance in Zoho
    # a reconciliation can add up and the account be wrong all the same
    wrong = replace(books, account={**books.account, "balance": float(books.account["balance"]) + 7})
    notes = reconcile_plan(wrong, books.start, MAY, out, taken, muster.client, muster.company).notes
    assert any("Saldo am 31.05.2026" in note for note in notes)
    draft = replace(books, done=[{"reconciliation_id": "9", "status": "draft"}, *books.done])
    notes = reconcile_plan(draft, books.start, MAY, out, taken, muster.client, muster.company).notes
    assert any("Entwurf" in note for note in notes)


def test_changes_since_the_preview_stop_it(writer, zoho):
    first, second = plan_for(writer), plan_for(writer)
    row = next(r for r in may(writer)[2] if r["transaction_type"] == "expense")
    expense = zoho.of("muster").table("books", "expenses")[row["transaction_id"]]
    day, expense["date"] = expense["date"], "2026-05-12"
    with pytest.raises(GateError, match="hat sich in Zoho geändert: "):
        run(writer, first)
    expense["date"] = day
    assert run(writer, plan_for(writer)).status == BOOKED
    with pytest.raises(GateError, match="Abstimmungen dieses Kontos haben sich"):
        run(writer, second)
    assert len(zoho.writes()) == 1


def test_a_lost_answer_is_looked_up(writer, zoho):
    zoho.faults.append(Fault("lost", "POST", "bankaccounts/A1001/reconciliations"))
    outcome = run(writer, plan_for(writer))
    assert outcome.status == UNCLEAR and "Abstimmung steht in Zoho" in outcome.check and outcome.record_id
    zoho.faults.append(Fault("drop", "POST", "bankaccounts/A1001/reconciliations"))
    outcome = run(writer, plan_for(writer, end=date(2026, 6, 15)))
    assert outcome.status == UNCLEAR and outcome.check == "Die Abstimmung steht nicht in Zoho"


def test_a_refusal_that_leaves_something_behind_is_not_called_one(writer, zoho, monkeypatch):
    made = plan_for(writer)
    books = zoho.of("muster")
    real = books.reconcile

    def refuse(account_id, body, keep=False):
        if keep:
            real(account_id, body)
        books._must({}, "closing_balance")

    monkeypatch.setattr(books, "reconcile", refuse)
    outcome = run(writer, made)
    assert outcome.status == REFUSED and outcome.check == "nichts gebucht"
    monkeypatch.setattr(books, "reconcile", lambda account_id, body: refuse(account_id, body, True))
    outcome = run(writer, plan_for(writer))
    assert outcome.status == UNCLEAR and outcome.check == "abgelehnt, und trotzdem: Abstimmung steht in Zoho"


def test_zoho_leaves_a_booking_out(writer, zoho, monkeypatch):
    books = zoho.of("muster")
    real = books.reconciliation

    def shorter(account_id, number):
        found = real(account_id, number)
        found["transactions"] = found["transactions"][1:]
        return found

    monkeypatch.setattr(books, "reconciliation", shorter)
    outcome = run(writer, plan_for(writer))
    assert outcome.status == BOOKED and outcome.differences == ["Buchungen: 1 von 2 fehlen"]


# --- take back ---


def test_the_last_one_is_taken_back(writer, zoho):
    before = load(writer.client, "A1001")
    run(writer, plan_for(writer))
    account = before.account
    old = undo_plan(account, writer.client, writer.company)
    assert ("Zeitraum", "01.05.2026 bis 31.05.2026") in old.preview and old.deletes
    outcome = run(writer, old)
    assert (outcome.status, outcome.check) == (BOOKED, "Abstimmung ist zurückgenommen")
    after = load(writer.client, "A1001")
    assert after.start == before.start and len(after.waiting(MAY)) == len(before.waiting(MAY))
    assert zoho.writes()[-1].method == "DELETE"


def test_only_the_last_one_from_the_preview_is_taken_back(writer, zoho):
    made = undo_plan(load(writer.client, "A1001").account, writer.client, writer.company)
    run(writer, plan_for(writer))
    with pytest.raises(GateError, match="haben sich in Zoho geändert"):
        run(writer, made)
    assert [s.method for s in zoho.writes()] == ["POST"]
    with pytest.raises(InputError, match="noch nie abgestimmt"):
        undo_plan({"account_id": "A1003", "account_name": "Kasse"}, writer.client, writer.company)


def test_reconciled_bookings_are_warned_about_when_a_line_is_released(writer):
    """bank.py warns if a booking with a line behind it stands in a reconciliation."""
    line = next(r for r in load_open(writer) if r["transaction_id"] == "9002")
    rows = [r for r in suggestions(writer.client, line) if r["reference_number"] in ("Q-9022", "Q-9025")]
    run(writer, match_plan(line, rows, writer.company))
    run(writer, plan_for(writer))
    row = next(r for r in load(writer.client, "A1001").rows if r.get("imported_transaction_id") == "9002")
    made = release_plan(row, {}, writer.client, writer.company)
    assert any("schon mit dem Kontoauszug abgestimmt" in note for note in made.notes)


def test_how_far_back_bookings_are_read(muster, monkeypatch):
    monkeypatch.setattr(reconcile, "BACK", timedelta(days=30))
    first = min(row["date"] for row in load(muster.client, "A1001").rows)
    assert date(2026, 4, 30) - timedelta(days=30) <= date.fromisoformat(first)
    assert load(muster.client, "A1002").rows  # never reconciled: everything counts
