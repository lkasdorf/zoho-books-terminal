"""The lines of the bank: matched, booked, excluded and taken back, against the rebuilt Zoho."""

from dataclasses import replace
from decimal import Decimal
from functools import partial

import pytest
from textual.widgets import DataTable, Input

from test_forms import book, change, fill
from test_ui import Driver
from zohoterm.api import ApiError
from zohoterm.bank import (
    IN,
    OUT,
    booking_plan,
    bookings_of,
    describe,
    exclude_plan,
    match_plan,
    release_batch,
    release_plan,
    restore_plan,
    start,
    start_payment,
    suggestions,
    ways,
)
from zohoterm.config import Settings
from zohoterm.demo.server import Fault
from zohoterm.forms import delete_plan
from zohoterm.modules import LISTS, MODULES
from zohoterm.session import Query, bank_lines, load_next, load_record
from zohoterm.ui.app import ZohoTerminal
from zohoterm.ui.bank import BankFormScreen, MatchScreen
from zohoterm.ui.booking import BatchPreview, LineDialog, PreviewScreen
from zohoterm.ui.dialogs import ChoiceDialog, MenuDialog
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError, Traced

OPEN = "Status.Uncategorized"
WAYS = {way.form.key: way for way in OUT} | {f"{way.form.key}_in": way for way in IN}


def waiting(session, number="", status=OPEN):
    """All open lines, or the one with this number."""
    rows = bank_lines(session.client, status).rows
    return next(r for r in rows if r["transaction_id"] == number) if number else rows


def from_line(session, number, way, values=(), lines=None):
    """The plan of a new booking, with what the line says and what a person adds."""
    line, masters = waiting(session, number), session.masters
    head, rows = start(way, line, masters)
    typed, typed_rows = fill(session, way.form.key, dict(values), lines or ())
    rows = [{**(rows[i] if i < len(rows) else {}), **row} for i, row in enumerate(typed_rows)] or rows
    return booking_plan(way, line, {**head, **typed}, rows, masters, session.company)


def add(zoho, number, **about):
    """One more line in the books of the first company."""
    usual = {"account_id": "A1001", "date": "2026-06-10", "payee": "", "description": "Probe", "reference_number": ""}
    zoho.of("muster")._add_line(number, {**usual, **about})


def behind(session, line):
    return bookings_of(session.client, line["account_id"], line["transaction_id"], line["date"])


# --- the list ---


def test_the_list_has_the_open_lines_of_every_account(muster, zoho):
    zoho.seen.clear()
    listing = load_next(muster, LISTS["banklines"], Query())
    assert {r["account_name"] for r in listing.rows} == {"1001_Hausbank", "1002_Dollarbank", "1004_Firmenkarte"}
    assert len(listing.rows) == 9 and not listing.more and listing.dropped == 0
    days = [r["date"] for r in listing.rows]
    assert days == sorted(days) and all(("in" in r) != ("out" in r) for r in listing.rows)
    asked = {s.params.get("account_id") for s in zoho.seen if s.path == "banktransactions"}
    assert asked == {"A1001", "A1002", "A1004"}  # the cash box has nothing open
    assert [r["transaction_id"] for r in load_next(muster, LISTS["banklines"], Query(text="taxi")).rows] == ["9009"]
    assert [r["transaction_id"] for r in load_next(muster, LISTS["banklines"], Query(filter_index=1)).rows] == ["9010"]


def test_what_zoho_sends_too_much_is_left_out(muster, monkeypatch):
    pages = muster.client.pages

    def careless(path, key, params=None, product="books"):
        if path == "banktransactions":  # as if the filter did nothing
            params = {**params, "filter_by": "Status.All"}
        yield from pages(path, key, params, product)

    monkeypatch.setattr(muster.client, "pages", careless)
    listing = bank_lines(muster.client, OPEN)
    assert listing.rows == [] and listing.dropped > 0


def test_an_excluded_line_is_told_by_the_list_of_the_open_ones(muster, monkeypatch):
    pages = muster.client.pages

    def careless(path, key, params=None, product="books"):
        if path == "banktransactions" and params["filter_by"] == "Status.Excluded":  # sends open and booked ones too
            for status in ("Status.Excluded", "Status.Uncategorized", "Status.All"):
                yield from pages(path, key, {**params, "filter_by": status}, product)
        else:
            yield from pages(path, key, params, product)

    assert [r["status"] for r in waiting(muster, status="Status.Excluded")] == ["excluded"]
    monkeypatch.setattr(muster.client, "pages", careless)
    listing = bank_lines(muster.client, "Status.Excluded")
    assert [r["transaction_id"] for r in listing.rows] == ["9010"] and listing.dropped > 0
    assert {r["status"] for r in listing.rows} == {"excluded"}


def test_a_line_in_words(muster):
    assert describe(waiting(muster, "9001")) == (
        "02.06.2026, 1001_Hausbank, Ausgang 52.000,00 TZS, Savanne Bürobedarf Ltd, Kartenzahlung Toner, POS 5501"
    )
    assert "Eingang 3.400,00 TZS" in describe(waiting(muster, "9006"))


# --- matching ---


def test_a_suggestion_is_matched_and_read_back(writer, zoho):
    line = waiting(writer, "9001")
    best = [r for r in suggestions(writer.client, line) if r["is_best_match"]]
    assert len(best) == 1
    plan = match_plan(line, best, writer.company)
    assert plan.request.path == "banktransactions/uncategorized/9001/match"
    assert plan.request.params == {"account_id": "A1001"} and plan.request.body == {
        "transactions_to_be_matched": [{"transaction_id": best[0]["transaction_id"], "transaction_type": "expense"}]
    }
    outcome = book(writer, plan)
    assert (outcome.status, outcome.differences, outcome.check) == (BOOKED, [], "Bankumsatz ist zugeordnet")
    assert outcome.gone and len(zoho.writes()) == 1 and len(waiting(writer)) == 8
    assert [r["status"] for r in behind(writer, line)] == ["matched"]
    with pytest.raises(GateError, match="nicht mehr offen"):  # somebody was faster
        book(writer, plan)
    assert len(zoho.writes()) == 1


@pytest.mark.parametrize("late, found", [(1, True), (2, True), (3, False)])
def test_the_lists_of_zoho_may_be_a_moment_behind(writer, zoho, late, found):
    line = waiting(writer, "9001")
    plan = match_plan(line, [r for r in suggestions(writer.client, line) if r["is_best_match"]], writer.company)
    asked = []

    def look(client):
        asked.append(client)
        return Traced(False, "fehlt noch") if len(asked) <= late else plan.trace.look(client)

    outcome = book(writer, replace(plan, trace=replace(plan.trace, look=look)))
    assert outcome.status == BOOKED and outcome.differences == ([] if found else ["fehlt noch"])
    assert len(asked) == min(late + 1, 3) and len(zoho.writes()) == 1  # read again, never sent again


def test_several_bookings_for_one_line(writer):
    line = waiting(writer, "9002")
    rows = [r for r in suggestions(writer.client, line) if r["reference_number"] in ("Q-9022", "Q-9025")]
    with pytest.raises(InputError, match=r"61.750,00 TZS. Es muss aufgehen"):
        match_plan(line, rows[:1], writer.company)
    assert book(writer, match_plan(line, rows, writer.company)).check == "Bankumsatz ist zugeordnet"
    assert len(behind(writer, line)) == 2


def test_what_cannot_be_matched(muster):
    line = waiting(muster, "9003")
    invoices = [r for r in suggestions(muster.client, line) if r["transaction_type"] == "bill"]
    credit = {**invoices[0], "transaction_type": "vendor_credit"}
    for rows, text in (([], "keine Buchung"), (invoices, "erst ihre Zahlung"), ([credit], "Gutschrift")):
        with pytest.raises(InputError, match=text):
            match_plan(line, rows, muster.company)


def test_f8_asks_for_all_bookings(muster):
    line = waiting(muster, "9007")
    few, many = suggestions(muster.client, line), suggestions(muster.client, line, True)
    assert len(many) > len(few) and {r["debit_or_credit"] for r in many} == {"debit", "credit"}


def test_a_changed_line_stops_the_booking(writer, zoho):
    line = waiting(writer, "9001")
    plan = match_plan(line, [r for r in suggestions(writer.client, line) if r["is_best_match"]], writer.company)
    zoho.of("muster").lines["9001"]["amount"] = 53000.0
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, plan)
    assert zoho.writes() == []


def test_a_lost_answer_is_unclear_but_looked_up(writer, zoho):
    line = waiting(writer, "9001")
    plan = match_plan(line, [r for r in suggestions(writer.client, line) if r["is_best_match"]], writer.company)
    zoho.faults.append(Fault("lost", "POST", "match"))
    outcome = book(writer, plan)
    assert outcome.status == UNCLEAR and outcome.check == "Bankumsatz ist zugeordnet"
    zoho.faults.append(Fault("drop", "POST", "exclude"))
    outcome = book(writer, exclude_plan(waiting(writer, "9007"), writer.company))
    assert outcome.status == UNCLEAR and "nicht gewechselt" in outcome.check and not outcome.gone
    assert len(zoho.writes()) == 2


def test_a_refusal_leaves_the_line_open(writer, zoho):
    line = waiting(writer, "9001")
    best = [r for r in suggestions(writer.client, line) if r["is_best_match"]]
    plan = match_plan(line, [{**best[0], "transaction_type": "journal"}], writer.company)
    outcome = book(writer, plan)
    assert outcome.status == REFUSED and outcome.check == "nichts gebucht" and waiting(writer, "9001")


def test_zoho_says_yes_but_nothing_has_happened(writer, zoho, monkeypatch):
    monkeypatch.setattr(type(zoho.of("muster")), "match", lambda *_: None)
    line = waiting(writer, "9001")
    best = [r for r in suggestions(writer.client, line) if r["is_best_match"]]
    outcome = book(writer, match_plan(line, best, writer.company))
    assert (outcome.status, outcome.check, outcome.gone) == (BOOKED, "weicht ab", False)
    assert outcome.differences == ["Der Bankumsatz ist in Zoho noch offen"]


# --- a new booking ---

BOOKINGS = {
    "expense": ("9007", {}, [{"account": "2090"}], {"account_id": "A2090", "amount": 12500}),
    "vendorpayment": (
        "9003",
        {"vendor": "Hafenblick", "payment_mode": "Bank Transfer"},
        [{"bill": "HI/4111"}],
        {"amount": 600000, "paid_through_account_id": "A1001"},
    ),
    "transfer": (
        "9005",
        {"to_account": "1003"},
        None,
        {"transaction_type": "transfer_fund", "from_account_id": "A1001", "to_account_id": "A1003"},
    ),
    "drawing": ("9005", {"to_account": "3500"}, None, {"transaction_type": "owner_drawings", "amount": 150000}),
    "customerpayment_in": (
        "9004",
        {"customer": "Kilima", "payment_mode": "Bank Transfer"},
        [{"invoice": "RE-2026-011"}],
        {"amount": 2860000, "account_id": "A1001"},
    ),
    "transfer_in": ("9006", {"from_account": "1003"}, None, {"to_account_id": "A1001", "from_account_id": "A1003"}),
    "moneyin_in": (
        "9006",
        {"kind": "Zinsen", "from_account": "4000", "payment_mode": "Bank Transfer"},
        None,
        {"transaction_type": "interest_income", "to_account_id": "A1001", "payment_mode": "Bank Transfer"},
    ),
}


@pytest.mark.parametrize("key", BOOKINGS)
def test_every_way_books_what_the_bank_has_moved(writer, zoho, key):
    number, values, lines, wanted = BOOKINGS[key]
    way, line = WAYS[key], waiting(writer, number)
    assert set(BOOKINGS) == set(WAYS) and way in ways(line)
    plan = from_line(writer, number, way, values, lines)
    assert plan.request.path == f"banktransactions/uncategorized/{number}/categorize{way.path}"
    assert plan.request.params == {"account_id": "A1001"} and set(plan.request.body) <= set(way.keys)
    assert wanted.items() <= plan.request.body.items()
    assert plan.preview[0] == ("Bankumsatz", describe(line)) and plan.action.endswith("zum Bankumsatz anlegen")
    outcome = book(writer, plan)
    assert outcome.status == BOOKED and outcome.differences == [], (outcome.message, outcome.differences)
    assert outcome.check == "Bankumsatz ist verbucht, zurückgelesen, stimmt überein" and outcome.record
    assert len(zoho.writes()) == 1 and [r["status"] for r in behind(writer, line)] == ["categorized"]


def test_the_form_hides_what_the_line_decides():
    assert {way.bank for way in (*OUT, *IN)} & {f.key for way in (*OUT, *IN) for f in way.form.fields} == {
        "from_account",  # the other side of money that comes in
        "to_account",
    }
    for way in (*OUT, *IN):
        assert way.bank not in [f.key for f in way.form.fields], way.form.key


def test_a_split_expense_with_tax(writer):
    values = {"tax_mode": "brutto", "vendor": "Savanne", "description": "Karte"}
    lines = [
        {"account": "2010", "amount": "11.800", "tax": "VAT", "description": "Papier"},
        {"account": "2090", "amount": "700"},
    ]
    plan = from_line(writer, "9007", WAYS["expense"], values, [{**ln, "amount": ln["amount"] + ",00"} for ln in lines])
    body = plan.request.body
    assert body["amount"] == 12500 and [row["item_order"] for row in body["line_items"]] == [1, 2]
    assert body["is_inclusive_tax"] is True and "tax_id" not in body["line_items"][1]
    outcome = book(writer, plan)
    assert outcome.differences == [] and outcome.record["tax_amount"] == 1800


def test_an_expense_of_one_line_goes_without_lines(writer):
    values, lines = {"tax_mode": "brutto"}, [{"account": "2010", "tax": "VAT", "description": "Papier"}]
    body = from_line(writer, "9007", WAYS["expense"], {**values, "description": ""}, lines).request.body
    assert "line_items" not in body and body["tax_id"] and body["description"] == "Papier"
    net = {"tax_mode": "netto"}
    with pytest.raises(InputError, match="ergibt 14.750,00, der Bankumsatz ist 12.500,00 TZS"):
        from_line(writer, "9007", WAYS["expense"], net, lines)


def test_the_bank_has_kept_its_charges(writer):
    values = {"customer": "Nordlicht", "payment_mode": "Bank Transfer", "bank_charges": "25"}
    plan = from_line(writer, "9008", WAYS["customerpayment_in"], values, [{"invoice": "RE-2026-010"}])
    assert plan.request.body["amount"] == 2195 and plan.request.body["bank_charges"] == 25
    outcome = book(writer, plan)
    assert outcome.differences == [] and outcome.status == BOOKED
    record = load_record(writer, MODULES["invoices"], {"invoice_id": plan.request.body["invoices"][0]["invoice_id"]})
    assert record["status"] == "paid"


def test_more_applied_than_came_in(writer):
    line, way = {**waiting(writer, "9004"), "amount": 100.0}, WAYS["customerpayment_in"]
    values = {"customer": "Kilima", "date": "h", "account": "1001", "payment_mode": "Bank Transfer"}
    values, lines = fill(writer, "customerpayment", values, [{"invoice": "RE-2026-011"}])
    with pytest.raises(InputError, match="gezahlt nur 100,00"):
        booking_plan(way, line, values, lines, writer.masters, writer.company)


def test_the_bank_decides_the_rate_of_another_currency(writer, zoho):
    add(zoho, "9101", debit_or_credit="debit", amount=5_641_150.0)
    values = {"customer": "Nordlicht", "payment_mode": "Bank Transfer"}
    plan = from_line(writer, "9101", WAYS["customerpayment_in"], values, [{"invoice": "RE-2026-010"}])
    assert plan.request.body["amount"] == 2195 and plan.request.body["exchange_rate"] == 2570
    assert any("Kurs 2.570,00" in note for note in plan.notes) and len(plan.notes) == 1
    assert book(writer, plan).differences == []
    add(zoho, "9102", debit_or_credit="credit", amount=1_300_000.0)
    out = {"to_account": "1002", "currency": "USD", "amount": "100"}
    plan = from_line(writer, "9102", WAYS["transfer"], out)
    assert plan.request.body["exchange_rate"] == 13000 and "Stimmt der Betrag?" in plan.notes[-1]
    with pytest.raises(InputError, match="läuft in USD"):
        from_line(writer, "9102", WAYS["transfer"], {"to_account": "1002"})
    with pytest.raises(InputError, match="Betrag in USD angeben"):
        from_line(writer, "9102", WAYS["transfer"], {"to_account": "1002", "currency": "USD"})


def test_an_account_in_another_currency_takes_only_its_own(writer):
    values = {"customer": "Kilima", "payment_mode": "Bank Transfer"}
    with pytest.raises(InputError, match="nur in Zoho selbst"):
        from_line(writer, "9008", WAYS["customerpayment_in"], values, [{"invoice": "RE-2026-011"}])


def test_the_contact_decides_the_currency_of_a_payment(muster):
    values = {"customer": "Nordlicht", "currency": "TZS", "payment_mode": "Bank Transfer"}
    with pytest.raises(InputError, match="wird in USD geführt"):
        from_line(muster, "9004", WAYS["customerpayment_in"], values)


def test_an_amount_that_does_not_fit_is_refused(muster):
    values = {"to_account": "1003", "amount": "140000"}
    with pytest.raises(InputError, match="ergibt 140.000,00, der Bankumsatz ist 150.000,00 TZS"):
        from_line(muster, "9005", WAYS["transfer"], values)


def test_an_open_invoice_brings_its_payment(writer):
    line = waiting(writer, "9004")
    row = next(r for r in suggestions(writer.client, line) if r["transaction_type"] == "invoice")
    way, values, lines = start_payment(row, line, writer.client, writer.masters)
    assert way is WAYS["customerpayment_in"] and values["customer"].label.startswith("Kilima")
    assert lines[0]["amount_applied"] == Decimal(2860000) and values["reference_number"] == "TT 7011"
    values["payment_mode"] = "Bank Transfer"
    outcome = book(writer, booking_plan(way, line, values, lines, writer.masters, writer.company))
    assert outcome.differences == [] and outcome.status == BOOKED


def test_a_booking_that_is_already_there_is_named(writer):
    best = next(r for r in suggestions(writer.client, waiting(writer, "9001")) if r["is_best_match"])
    day = "{2}.{1}.{0}".format(*best["date"].split("-"))
    plan = from_line(writer, "9001", WAYS["expense"], {"date": day}, [{"account": "2010"}])
    found = writer.gate.review(plan).duplicates
    assert found and all(text.endswith("(dann besser zuordnen)") for text in found)
    assert "passende Buchung" in plan.notes[-1] and "Q-9028" in plan.notes[-1]
    assert from_line(writer, "9007", WAYS["expense"], {}, [{"account": "2090"}]).notes == ()


# --- exclude, restore, take back ---


def test_exclude_and_open_again(writer, zoho):
    line = waiting(writer, "9007")
    outcome = book(writer, exclude_plan(line, writer.company))
    assert (outcome.status, outcome.check, outcome.gone) == (BOOKED, "Bankumsatz ist ausgeschlossen", True)
    assert "9007" not in [r["transaction_id"] for r in waiting(writer)]
    outcome = book(writer, restore_plan(waiting(writer, "9007", "Status.Excluded"), writer.company))
    assert outcome.check == "Bankumsatz ist wieder offen" and waiting(writer, "9007")
    assert [s.path.rsplit("/", 1)[1] for s in zoho.writes()] == ["exclude", "restore"]


def test_unmatch_keeps_the_bookings(writer, zoho):
    line = waiting(writer, "9002")
    rows = [r for r in suggestions(writer.client, line) if r["reference_number"] in ("Q-9022", "Q-9025")]
    book(writer, match_plan(line, rows, writer.company))
    row = behind(writer, line)[0]
    plan = release_plan(row, load_record(writer, MODULES["banktransactions"], row), writer.client, writer.company)
    assert plan.request.path == "banktransactions/9002/unmatch" and not plan.deletes and len(plan.table) == 3
    assert "bleiben stehen" in plan.notes[0] and writer.gate.review(plan).word == "MUSTER"
    assert book(writer, plan).check == "Bankumsatz ist wieder offen" and waiting(writer, "9002")
    left = [r["reference_number"] for r in suggestions(writer.client, line)]
    assert "Q-9022" in left and "Q-9025" in left


def release_both(session, *numbers):
    """A booking made from a line, and one that was there before: the rows of 3.2 behind them, released together."""
    made = [waiting(session, number) for number in numbers]
    book(session, from_line(session, numbers[0], WAYS["expense"], {}, [{"account": "2090"}]))
    rows = [r for r in suggestions(session.client, made[1]) if r["is_best_match"]]
    book(session, match_plan(made[1], rows, session.company))
    both = [behind(session, line)[0] for line in made]
    read = partial(load_record, session, MODULES["banktransactions"])
    return release_batch(both, read, session.client, session.company)


def test_several_are_released_with_one_confirmation(writer, zoho):
    batch = release_both(writer, "9007", "9001")
    assert [plan.request.path.rsplit("/", 1)[1] for plan in batch.plans] == ["uncategorize", "unmatch"]
    assert [row[-1] for row in batch.table] == ["Buchung", "wird gelöscht", "bleibt stehen"]
    assert "ohne Weg zurück: 1." in batch.notes[0] and len(batch.notes) == 1
    review = writer.gate.review_all(batch)
    assert review.word == "MUSTER LÖSCHEN"
    outcomes = writer.gate.execute_all(batch, review, review.word)
    assert [o.check for o in outcomes] == ["Bankumsatz ist wieder offen"] * 2
    assert waiting(writer, "9007") and waiting(writer, "9001")


def test_the_first_that_fails_keeps_the_rest_back(writer, zoho):
    batch = release_both(writer, "9007", "9001")
    zoho.faults.append(Fault("drop", "POST", "uncategorize"))
    review = writer.gate.review_all(batch)
    outcomes = writer.gate.execute_all(batch, review, review.word)
    assert len(outcomes) == 1 and outcomes[0].status == UNCLEAR
    assert not any(line["transaction_id"] == "9001" for line in waiting(writer))


def test_two_rows_of_one_line_are_not_released_twice(writer, zoho):
    line = waiting(writer, "9002")
    rows = [r for r in suggestions(writer.client, line) if r["reference_number"] in ("Q-9022", "Q-9025")]
    book(writer, match_plan(line, rows, writer.company))
    with pytest.raises(InputError, match="gehören zusammen"):
        release_batch(behind(writer, line), lambda row: row, writer.client, writer.company)


def test_uncategorize_deletes_the_booking(writer, zoho):
    line = waiting(writer, "9007")
    made = book(writer, from_line(writer, "9007", WAYS["expense"], {}, [{"account": "2090"}])).record_id
    row = behind(writer, line)[0]
    plan = release_plan(row, load_record(writer, MODULES["banktransactions"], row), writer.client, writer.company)
    assert plan.request.path == "banktransactions/9007/uncategorize" and plan.deletes and "löscht" in plan.notes[0]
    review = writer.gate.review(plan)
    assert review.word == "MUSTER LÖSCHEN"
    outcome = writer.gate.execute(plan, review, review.word)
    assert outcome.status == BOOKED and outcome.check == "Bankumsatz ist wieder offen"
    assert made not in zoho.of("muster").table("books", "expenses") and waiting(writer, "9007")


def test_a_payment_from_a_line_is_unknown_among_the_bank_bookings(writer, zoho):
    """Zoho lists it there and yet denies it by its number, unlike a transfer that is really gone."""
    module, rows = MODULES["banktransactions"], zoho.of("muster").bank_rows()
    for kind, code in (("customer_payment", "1002"), ("vendor_payment", "1002"), ("expense", "1045")):
        row = next(r for r in rows if r["transaction_type"] == kind)
        with pytest.raises(ApiError) as refused:
            writer.client.get(module.record_path().format(id=row["transaction_id"]))
        assert str(refused.value.code) == code and load_record(writer, module, row) == row
    gone = {**next(r for r in rows if r["transaction_type"] == "transfer_fund"), "transaction_id": "404"}
    with pytest.raises(ApiError):
        load_record(writer, module, gone)


def test_a_reconciled_booking_is_warned_about(writer, monkeypatch):
    line = waiting(writer, "9001")
    best = [r for r in suggestions(writer.client, line) if r["is_best_match"]]
    book(writer, match_plan(line, best, writer.company))
    row = behind(writer, line)[0]
    pages = writer.client.pages
    monkeypatch.setattr(
        writer.client, "pages", lambda *a, **k: ({**r, "reconcile_status": "reconciled"} for r in pages(*a, **k))
    )
    plan = release_plan(row, {}, writer.client, writer.company)
    assert "abgestimmt" in plan.notes[-1]


def test_a_transfer_with_a_line_behind_it_is_released_first(writer, zoho):
    line, module = waiting(writer, "9005"), MODULES["banktransactions"]
    book(writer, from_line(writer, "9005", WAYS["transfer"], {"to_account": "1003"}))
    row = behind(writer, line)[0]
    record = load_record(writer, module, row)
    assert not any("Bankumsatz" in n for n in change(writer, "transfer", record, description="Neu").notes)
    assert "Bankabgleich nachsehen" in change(writer, "transfer", record, amount="140000").notes[-1]
    reconciled = change(writer, "transfer", {**record, "reconcile_status": "reconciled"}, description="Neu")
    assert "schon mit dem Kontoauszug abgestimmt" in reconciled.notes[-1]
    with pytest.raises(InputError, match="zuerst mit F9"):
        delete_plan(module, record, writer.company)
    book(writer, release_plan(row, record, writer.client, writer.company))
    assert record["transaction_id"] not in zoho.of("muster").table("books", "banktransactions")


def test_a_payment_with_a_line_behind_it_is_warned_about(writer):
    values = {"vendor": "Hafen", "payment_mode": "Bank Transfer"}
    outcome = book(writer, from_line(writer, "9003", WAYS["vendorpayment"], values, [{"bill": "HI/4111"}]))
    record = load_record(writer, MODULES["vendorpayments"], {"payment_id": outcome.record_id})
    assert record["imported_transactions"][0]["imported_transaction_id"] == "9003"
    assert not any("Bankumsatz" in n for n in change(writer, "vendorpayment", record, description="Neu").notes)
    assert "Bankabgleich" in change(writer, "vendorpayment", record, paid_through="1003").notes[-1]
    assert "Bankabgleich" in delete_plan(MODULES["vendorpayments"], record, writer.company).notes[-1]


def test_a_booking_without_a_line_has_nothing_to_undo(muster):
    row = next(iter(muster.client.pages("banktransactions", "banktransactions", {"account_id": "A1001"})))
    with pytest.raises(InputError, match="kein Bankumsatz"):
        release_plan(row, load_record(muster, MODULES["banktransactions"], row), muster.client, muster.company)


# --- on the screen ---


@pytest.fixture
async def ui(world):
    """The menu of the first company in write mode."""
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(140, 40)) as pilot:
        driver = Driver(pilot)
        await driver.settle()
        await driver.go("8.2")
        yield driver


async def open_line(ui, word, *keys):
    await ui.go(f"3.6 {word}")
    assert isinstance(ui.screen, ListScreen) and len(ui.rows()) == 1, ui.rows()
    await ui.keys(*(keys or ("enter",)))


async def test_enter_matches_the_suggestion(ui, zoho):
    await open_line(ui, "Toner")
    assert isinstance(ui.screen, MatchScreen) and "Vorschlag gefunden" in ui.message()
    assert "Ausgang 52.000,00 TZS" in ui.shown("#facts")
    await ui.keys("enter")
    assert isinstance(ui.screen, PreviewScreen) and "Bankumsatz zuordnen" in ui.top()
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "Bankumsatz ist zugeordnet" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and ui.rows() == [] and len(zoho.writes()) == 1


async def test_marked_bookings_have_to_add_up(ui, zoho):
    await open_line(ui, "Sammelbuchung")
    assert "F8 zeigt alle" in ui.message()
    await ui.keys("s", "5")  # by reference: the marks have to go with their rows
    rows = ui.rows()
    first, second = (next(i for i, r in enumerate(rows) if ref in r) for ref in ("Q-9022", "Q-9025"))
    table = ui.screen.query_one("#table", DataTable)
    table.move_cursor(row=first)
    await ui.keys("x")
    assert "Differenz" in ui.shown("#sums") and ui.rows()[first][0] == "X"
    await ui.keys("f2")
    assert isinstance(ui.screen, MatchScreen) and "Es muss aufgehen" in ui.message()
    table.move_cursor(row=second)
    await ui.keys("x")
    assert "geht auf" in ui.shown("#sums")
    await ui.keys("s", "1")
    assert all((r[0] == "X") == ("Q-9022" in r or "Q-9025" in r) for r in ui.rows())
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen)
    await ui.type("muster", "enter")
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and len(zoho.writes()[0].body["transactions_to_be_matched"]) == 2


async def test_an_invoice_among_the_suggestions_gets_its_payment(ui, zoho):
    await open_line(ui, "7011")
    row = next(i for i, r in enumerate(ui.rows()) if "RE-2026-011" in r)
    ui.screen.query_one("#table", DataTable).move_cursor(row=row)
    await ui.keys("x")
    assert isinstance(ui.screen, MatchScreen) and "erst ihre Zahlung" in ui.message()
    await ui.keys("enter")
    assert isinstance(ui.screen, BankFormScreen) and "Eingang 2.860.000,00 TZS" in ui.shown("#facts")
    assert not ui.screen.query("#f-account") and ui.screen.query_one("#f-reference_number", Input).value == "TT 7011"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and ui.rows() == []  # form and suggestions are closed as well


async def test_f6_books_an_expense(ui, zoho):
    await open_line(ui, "Kontof", "f6")
    assert isinstance(ui.screen, MenuDialog) and [text for _, text in ui.screen.actions] == [
        "Ausgabe",
        "Zahlungsausgang",
        "Umbuchung",
        "Privatentnahme",
    ]
    await ui.keys("1")
    assert isinstance(ui.screen, LineDialog) and ui.screen.focused.id == "f-account"
    assert ui.screen.query_one("#f-amount", Input).value == "12.500,00"
    await ui.type("2090", "f2")
    assert isinstance(ui.screen, BankFormScreen) and not ui.screen.query("#f-paid_through")
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    await ui.type("muster", "enter")
    assert "Bankumsatz ist verbucht" in ui.shown("#warnings") and "F10 Beleg anhängen" in ui.shown("#ask")
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and ui.rows() == [] and len(zoho.writes()) == 1


async def test_money_in_starts_at_the_first_empty_field(ui):
    await open_line(ui, "Habenzinsen", "enter", "f6")
    assert [text for _, text in ui.screen.actions] == ["Zahlungseingang", "Umbuchung", "Andere Einnahme"]
    await ui.keys("3")
    assert isinstance(ui.screen, BankFormScreen) and ui.screen.focused.id == "f-kind"
    await ui.type("zinsen", "tab", "f4")  # the choice follows the kind just typed
    assert isinstance(ui.screen, ChoiceDialog) and {c.data["account_type"] for c in ui.screen.choices} == {"income"}
    await ui.keys("f12", "f12", "f12")  # the choice, a word about what was typed, the form
    assert isinstance(ui.screen, MatchScreen)


async def test_exclude_and_open_again_on_the_screen(ui, zoho):
    await open_line(ui, "Kontof", "enter", "f9")
    assert isinstance(ui.screen, PreviewScreen) and "ausschließen" in ui.top()
    await ui.type("muster", "enter")
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and ui.rows() == []
    ui.screen.query_ = Query(filter_index=1, text="Kontof")
    await ui.keys("f5")
    assert len(ui.rows()) == 1
    await ui.keys("z", "enter")
    assert "nur offene Bankumsätze" in ui.message()
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen)
    await ui.keys("f12", "f9")
    assert ("restore", "Wieder öffnen") in ui.screen.actions and "exclude" not in dict(ui.screen.actions)
    await ui.keys(str([code for code, _ in ui.screen.actions].index("restore") + 1))
    await ui.type("muster", "enter")
    assert "wieder offen" in ui.shown("#warnings")
    await ui.keys("f12")
    assert ui.rows() == [] and ui.message().startswith("0 Zeilen") and "nichts offen" not in ui.message()


async def test_a_match_is_undone_from_the_bank_bookings(ui, zoho):
    session = ui.app.session
    line = waiting(session, "9001")
    book(
        session, match_plan(line, [r for r in suggestions(session.client, line) if r["is_best_match"]], session.company)
    )
    await ui.go("3.2 Q-9028")
    assert len(ui.rows()) == 1 and "zugeordnet" in " ".join(ui.rows()[0])
    await ui.keys("f9")
    codes = [code for code, _ in ui.screen.actions]
    await ui.keys(str(codes.index("release") + 1))
    assert isinstance(ui.screen, PreviewScreen) and "lösen" in ui.top()
    await ui.type("muster", "enter")
    assert "wieder offen" in ui.shown("#warnings")
    await ui.keys("f12", "f9")
    assert "release" not in dict(ui.screen.actions)


async def test_marked_bookings_are_released_together(ui, zoho):
    release_both(ui.app.session, "9007", "9001")
    before = len(zoho.writes())
    await ui.go("3.2")
    linked = [i for i, row in enumerate(ui.screen.rows) if row.get("imported_transaction_id") in ("9007", "9001")]
    table = ui.screen.query_one("#table", DataTable)
    for i in linked:
        table.move_cursor(row=i)
        await ui.keys("x")
    await ui.keys("f9")
    assert isinstance(ui.screen, MenuDialog) and ui.screen.title_text == "2 markierte Zeilen"
    assert [code for code, _ in ui.screen.actions] == ["release"]
    await ui.keys("1")
    assert isinstance(ui.screen, BatchPreview) and len(ui.screen.plan.table) == 3
    await ui.keys("f11")
    assert ui.shown("#technical").count("POST books/banktransactions/") == 2
    await ui.type("muster löschen", "enter")
    assert "2 von 2 Einträgen gebucht" in ui.shown("#warnings") and len(zoho.writes()) == before + 2
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and not any(row[0] == "X" for row in ui.rows())
    assert not any(row.get("imported_transaction_id") in ("9007", "9001") for row in ui.screen.rows)


async def test_marked_lines_are_excluded_together(ui, zoho):
    await ui.go("3.6")
    shown = len(ui.rows())
    await ui.keys("x", "x", "f9", "1")
    assert isinstance(ui.screen, BatchPreview) and "nicht mehr als offen" in ui.shown("#warnings")
    await ui.type("muster", "enter")
    await ui.keys("f12")
    assert len(ui.rows()) == shown - 2 and [s.path.rsplit("/", 1)[1] for s in zoho.writes()] == ["exclude"] * 2


async def test_an_account_leads_to_its_open_lines(ui):
    await ui.go("3.1")
    row = next(i for i, r in enumerate(ui.rows()) if "1004_Firmenkarte" in r)
    ui.screen.query_one("#table", DataTable).move_cursor(row=row)
    await ui.keys("f9")
    codes = [code for code, _ in ui.screen.actions]
    await ui.keys(str(codes.index("lines") + 1))
    assert isinstance(ui.screen, ListScreen) and [r[2] for r in ui.rows()] == ["1004_Firmenkarte"]


async def test_several_lines_one_after_the_other(ui):
    await ui.go("3.6")
    assert len(ui.rows()) == 9 and "Z Zuordnen" in ui.shown("#codes")
    assert "Eingang: " in ui.shown("#sums") and "USD" in ui.shown("#sums")
    await ui.keys("z", "z", "enter")
    assert isinstance(ui.screen, MatchScreen)
    first = ui.shown("#facts")
    await ui.keys("f12")
    assert isinstance(ui.screen, MatchScreen) and ui.shown("#facts") != first
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen)
