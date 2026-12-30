"""What is left of a credit: paid out to the customer or received from the vendor, changed and deleted."""

from datetime import date

import pytest

from test_bank import add
from test_credits import NOTES, TAKEN, credit, fixed_day, set_off  # noqa: F401, the day of the invented books
from test_writes import book
from zohoterm.api import ApiError
from zohoterm.bank import match_plan, release_plan
from zohoterm.demo.server import Fault
from zohoterm.forms import (
    REFUNDS,
    delete_plan,
    form_for,
    read_field,
    refund_plan,
    refund_record,
    refund_text,
    refund_undo_plan,
    refund_values,
    refunded,
    refunds_of,
    status_plan,
)
from zohoterm.modules import MODULES
from zohoterm.reports import run
from zohoterm.session import Query, bank_lines, load_page, load_record
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

DOLLARS, HOUSE = "A1002", "A1001"
OUT = {"date": "15.6.26", "account": "1002", "reference_number": "E-1", "description": "Rest zurück"}
IN = {"date": "14.6.26", "account": "1001"}


def refund(session, module, record, typed, old=None):
    """The plan of a refund, with what stands in the form at first and what a person types over it."""
    fields = {f.key: f for f in REFUNDS[module.key].form.fields}
    values = refund_values(module, record, session.masters, old)
    if not old:
        values |= {k: read_field(f, f.default, session.masters) for k, f in fields.items() if f.default}
    values |= {k: read_field(fields[k], text, session.masters) for k, text in typed.items()}
    return refund_plan(module, record, values, session.masters, session.company, old)


def paid_out(session, module=NOTES, **typed):
    """A credit with one refund, and that refund as the screens load it."""
    record = credit(session, module, status="open")
    outcome = book(session, refund(session, module, record, {**(OUT if module is NOTES else IN), **typed}))
    assert outcome.status == BOOKED and outcome.differences == [], outcome.differences
    record = credit(session, module, **{module.id_field: record[module.id_field]})
    (row,) = refunds_of(module, record, session.masters)
    return record, refund_record(module, record, row, session.masters)


def changes(books, before):
    after = books._balances("", "9")
    return {k: round(after[k] - before.get(k, 0), 2) for k in after if abs(after[k] - before.get(k, 0)) > 0.004}


# --- entering ---


def test_a_part_of_a_credit_note_goes_out(writer, zoho):
    books = zoho.of("muster")
    record, before = credit(writer, creditnote_number="GS-2026-004"), books._balances("", "9")
    made = refund(writer, NOTES, record, {**OUT, "amount": "30"})
    assert (made.request.method, made.request.path) == ("POST", f"creditnotes/{record['creditnote_id']}/refunds")
    assert made.request.body == {
        "date": "2026-06-15",
        "refund_mode": "Bank Transfer",
        "amount": 30,
        "exchange_rate": record["exchange_rate"],
        "from_account_id": DOLLARS,
        "reference_number": "E-1",
        "description": "Rest zurück",
    }
    shown = dict(made.preview)
    assert shown["Offen bisher"] == "90,00 USD" and shown["Bleibt offen"] == "60,00 USD" and "Entspricht" in shown
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.differences == [] and outcome.check.endswith("stimmt überein")
    assert outcome.record_id == outcome.record["creditnote_refund_id"] and len(zoho.writes()) == 1
    now = credit(writer, creditnote_number="GS-2026-004")
    assert (now["balance"], now["status"], refunded(NOTES, now)) == (60, "open", 30)
    base = round(30 * record["exchange_rate"], 2)
    assert changes(books, before) == {"A1200": base, DOLLARS: -base}


def test_what_a_vendor_pays_back_comes_in(writer, zoho):
    """Without an amount it is all that is open, and the credit is closed."""
    books = zoho.of("muster")
    record, before = credit(writer, TAKEN, status="open"), books._balances("", "9")
    made = refund(writer, TAKEN, record, {**IN, "amount": ""})
    assert made.request.path == f"vendorcredits/{record['vendor_credit_id']}/refunds"
    assert made.request.body["account_id"] == HOUSE and made.request.body["amount"] == record["balance"]
    assert "Eingang auf" in dict(made.preview)
    outcome = book(writer, made)
    assert outcome.differences == [] and outcome.record["account_name"] == "1001_Hausbank"
    now = credit(writer, TAKEN, vendor_credit_id=record["vendor_credit_id"])
    assert (now["balance"], now["status"]) == (0, "closed")
    assert changes(books, before) == {"A3000": -record["balance"], HOUSE: record["balance"]}


@pytest.mark.parametrize(
    "typed, problem",
    [
        ({"amount": "90,01"}, "offen sind nur 90,00"),
        ({"amount": "0"}, "größer als null"),
        ({"amount": "-5"}, "größer als null"),
        ({"account": ""}, "Bezahlt über fehlt"),
        ({"exchange_rate": ""}, "Kurs für USD fehlt"),
        ({"date": ""}, "Datum fehlt"),
    ],
)
def test_what_cannot_be_refunded(writer, zoho, typed, problem):
    with pytest.raises(InputError, match=problem):
        refund(writer, NOTES, credit(writer, creditnote_number="GS-2026-004"), {**OUT, **typed})


@pytest.mark.parametrize("status, problem", [("draft", "Zuerst mit F9"), ("closed", "nichts mehr"), ("void", "nichts")])
def test_only_open_credits_are_refunded(writer, status, problem):
    with pytest.raises(InputError, match=problem):
        refund(writer, NOTES, credit(writer, status=status), {**OUT, "amount": "1"})


def test_the_same_refund_twice_is_found(writer):
    record = credit(writer, creditnote_number="GS-2026-004")
    book(writer, refund(writer, NOTES, record, {**OUT, "amount": "30"}))
    record = credit(writer, creditnote_number="GS-2026-004")
    again = writer.gate.review(refund(writer, NOTES, record, {**OUT, "date": "12.6.26", "amount": "30"}))
    assert again.duplicates == ["Erstattung vom 15.06.2026 über 30,00 E-1"] and again.word.endswith("DOPPELT")
    for other in ({"amount": "20"}, {"amount": "30", "date": "1.6.26"}):
        assert writer.gate.review(refund(writer, NOTES, record, {**OUT, **other})).duplicates == []


def test_a_lost_answer_is_looked_up_and_not_repeated(writer, zoho):
    made = refund(writer, NOTES, credit(writer, creditnote_number="GS-2026-004"), {**OUT, "amount": "30"})
    zoho.faults.append(Fault("lost", "POST", "creditnotes"))
    outcome = book(writer, made)
    assert outcome.status == UNCLEAR and "Erstattung vom 15.06.2026 über 30,00 E-1" in outcome.check
    assert "Gutschrift GS-2026-004 zeigt die Buchung" in outcome.check and len(zoho.writes()) == 1


@pytest.mark.parametrize("module", [NOTES, TAKEN])
@pytest.mark.parametrize("stamped", [True, False])
def test_a_credit_that_was_used_meanwhile_stops_the_refund(writer, zoho, module, stamped):
    """The time of the last change says so, and without it the open amount."""
    record = credit(writer, module, status="open")
    if not stamped:
        record = {k: v for k, v in record.items() if k not in ("last_modified_time", "updated_time")}
    made = refund(writer, module, record, {**(OUT if module is NOTES else IN), "amount": "10"})
    books = zoho.of("muster")
    books._use(module.path, books.table("books", module.path)[record[module.id_field]], 5)
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, made)
    assert zoho.writes() == []


def test_a_refund_that_leaves_the_credit_open_is_noticed(writer, zoho, monkeypatch):
    made = refund(writer, NOTES, credit(writer, creditnote_number="GS-2026-004"), {**OUT, "amount": "30"})
    monkeypatch.setattr(zoho.of("muster"), "_use", lambda *_: None)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.check == "weicht ab"
    assert outcome.differences == ["Gutschrift GS-2026-004 Offen: 60,00 erwartet, 90,00 gefunden"]


# --- changing ---


def test_the_refund_of_a_credit_note_is_changed(writer, zoho):
    """Zoho names neither its account nor its rate. The rate follows from the two amounts in the list."""
    record, old = paid_out(writer, amount="30", exchange_rate="2600")
    assert not {"account_id", "exchange_rate"} & set(old) and old["amount_bcy"] == 78000
    values = refund_values(NOTES, record, writer.masters, old)
    assert values["exchange_rate"] == 2600 and values["amount"] == 30 and "account" not in values
    with pytest.raises(InputError, match="Bezahlt über fehlt"):
        refund(writer, NOTES, record, {"amount": "50"}, old)
    with pytest.raises(InputError, match="offen sind nur 90,00"):
        refund(writer, NOTES, record, {"amount": "91", "account": "1002"}, old)
    made = refund(writer, NOTES, record, {"amount": "50", "account": "1002", "description": ""}, old)
    assert made.request.method == "PUT" and made.request.path.endswith(f"/refunds/{old['creditnote_refund_id']}")
    shown = dict(made.preview)
    assert shown["Betrag bisher"] == "30,00" and shown["Beschreibung bisher"] == "Rest zurück"
    assert "Bezahlt über bisher" not in shown and any("nennt das bisherige Konto" in n for n in made.notes)
    assert shown["Offen ohne diese Erstattung"] == "90,00 USD" and shown["Bleibt offen"] == "40,00 USD"
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.differences == [] and outcome.record["description"] == ""
    assert credit(writer, creditnote_number="GS-2026-004")["balance"] == 40
    assert len(refunds_of(NOTES, record, writer.masters)) == 1


def test_the_refund_of_a_vendor_is_changed(writer, zoho):
    record, old = paid_out(writer, TAKEN)
    made = refund(writer, TAKEN, record, {"account": "1003", "payment_mode": "Cash", "date": "13.6.26"}, old)
    shown = dict(made.preview)
    assert shown["Eingang auf bisher"] == "1001_Hausbank" and shown["Zahlart bisher"] == "Bank Transfer"
    assert made.notes == () and made.request.body["amount"] == record["total"]
    outcome = book(writer, made)
    assert outcome.differences == [] and outcome.record["account_id"] == "A1003"
    assert credit(writer, TAKEN, vendor_credit_id=record["vendor_credit_id"])["balance"] == 0


def test_a_refund_that_somebody_else_changed_stays(writer, zoho):
    record, old = paid_out(writer, amount="30")
    made = refund(writer, NOTES, record, {"amount": "50", "account": "1002"}, old)
    (stored,) = zoho.of("muster").refunds("creditnotes")
    stored["reference_number"] = "E-2"
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, made)


# --- deleting ---


@pytest.mark.parametrize("module", [NOTES, TAKEN])
def test_a_deleted_refund_opens_the_credit_again(writer, zoho, module):
    before = zoho.of("muster")._balances("", "9")
    record, old = paid_out(writer, module, amount="30")
    made = refund_undo_plan(module, record, old, writer.company)
    shown = dict(made.preview)
    assert shown["Danach offen"].startswith(f"{record['total']:,.2f}".translate(str.maketrans(",.", ".,")))
    assert writer.gate.review(made).word.endswith("LÖSCHEN") and any("kommt dadurch nicht" in n for n in made.notes)
    outcome = book(writer, made)
    assert outcome.gone and outcome.status == BOOKED and outcome.differences == []
    now = credit(writer, module, **{module.id_field: record[module.id_field]})
    assert now["balance"] == record["total"] and now["status"] == "open" and refunded(module, now) == 0
    assert refunds_of(module, now, writer.masters) == [] and changes(zoho.of("muster"), before) == {}


@pytest.mark.parametrize("module", [NOTES, TAKEN])
def test_a_credit_with_a_refund_can_neither_be_deleted_nor_voided(writer, module):
    record, _ = paid_out(writer, module, amount="30")
    void = next(a for a in module.actions if a.key == "void")
    for made in (delete_plan(module, record, writer.company), status_plan(module, void, record, writer.company)):
        assert any("Bitte zuerst mit F9 die Erstattung löschen" in n for n in made.notes)
        outcome = book(writer, made)
        assert outcome.status == REFUSED and "Delete them first" in outcome.message


def test_set_off_and_refunded_are_told_apart(writer):
    record, _ = paid_out(writer, amount="30")
    assert book(writer, set_off(writer, record, ("RE-2026-010", "20"))).differences == []
    now = credit(writer, creditnote_number="GS-2026-004")
    assert now["balance"] == 40 and refunded(NOTES, now) == 30
    for status in ("void", "draft"):
        assert refunded(NOTES, credit(writer, status=status)) == 0
    assert refunded(MODULES["invoices"], {"total": 5, "balance": 1}) == 0
    closed = credit(writer, status="closed")
    assert refunded(NOTES, closed) == 0 and refunded(NOTES, {k: closed[k] for k in ("total", "balance")}) > 0


# --- what else sees them ---


@pytest.mark.parametrize("module, account, way", [(NOTES, DOLLARS, "credit"), (TAKEN, HOUSE, "debit")])
def test_a_line_of_the_bank_belongs_to_a_refund(writer, zoho, module, account, way):
    record, old = paid_out(writer, module, amount="30")
    add(zoho, "9990", account_id=account, date="2026-06-15", amount=30.0, debit_or_credit=way)
    client = writer.client
    line = next(r for r in bank_lines(client, "Status.Uncategorized").rows if r["transaction_id"] == "9990")
    rows = client.get("banktransactions/uncategorized/9990/match", {"account_id": account})["matching_transactions"]
    (row,) = [r for r in rows if r["transaction_type"] == REFUNDS[module.key].wrapper]
    assert book(writer, match_plan(line, [row], writer.company)).check.startswith("Bankumsatz ist zugeordnet")

    old = refund_record(module, record, old, writer.masters)
    made = refund_undo_plan(module, record, old, writer.company)
    assert any("Bankumsatz" in n for n in made.notes) is (module is TAKEN)  # for a credit note Zoho does not say it
    movement = next(r for r in bookings(writer, account) if r["transaction_id"] == row["transaction_id"])
    full = load_record(writer, MODULES["banktransactions"], movement)
    assert book(writer, release_plan(movement, full, client, writer.company)).status == BOOKED
    with pytest.raises(InputError, match=f"Erstattung bitte in der Liste {module.title} öffnen"):
        form_for(MODULES["banktransactions"], full)


def bookings(session, account):
    params = {"account_id": account, "filter_by": "Status.All"}
    return list(session.client.pages("banktransactions", "banktransactions", params))


@pytest.mark.parametrize("kind, title", [("creditnote", "Gutschriften"), ("vendor_credit", "Lieferantengutschriften")])
def test_a_line_of_the_bank_is_not_matched_with_an_open_credit(writer, zoho, kind, title):
    add(zoho, "9991", amount=5.0, debit_or_credit="debit")
    line = next(r for r in bank_lines(writer.client, "Status.Uncategorized").rows if r["transaction_id"] == "9991")
    row = {"transaction_id": "1", "transaction_type": kind, "amount": 5, "date": "2026-06-10"}
    with pytest.raises(InputError, match=f"in der Liste {title} mit Code E"):
        match_plan(line, [row], writer.company)


@pytest.mark.parametrize(
    "module, report, party", [(NOTES, "customeraccount", "customer"), (TAKEN, "vendoraccount", "vendor")]
)
def test_the_account_overview_names_the_refunds(writer, zoho, module, report, party):
    record, _ = paid_out(writer, module, amount="30")
    who = record[f"{party}_id"], record[f"{party}_name"]

    def overview():
        return run(writer.client, report, date(2025, 1, 1), date(2026, 6, 15), *who)

    table = overview()
    (row,) = [r for r in table.rows if r[1] == REFUNDS[module.key].wrapper]
    assert row[0] == ("2026-06-15" if module is NOTES else "2026-06-14")
    assert row[2] == record[module.name_field] and row[4] == -30
    assert table.refs[table.rows.index(row)] == (module.key, record[module.id_field])
    assert "stimmt" in table.checked and table.notes == [] and "Erstattungen 30,00" in table.summary
    # without that list the rest is named as a whole, as before
    zoho.faults.append(Fault("http_500", "GET", f"{module.path}/refunds", times=9))
    table = overview()
    assert "stimmt" not in table.checked and "30,00" in table.notes[0]


def test_a_refund_in_one_line(writer):
    assert refund_text({"date": "2026-06-01", "amount_bcy": 500}) == "Erstattung vom 01.06.2026 über 500,00"
    assert refund_text({"date": "2026-06-01", "amount_bcy": 500, "amount_fcy": 2}).endswith("über 2,00")


def test_only_the_record_of_a_vendor_credit_names_its_refunds(writer):
    for module in (NOTES, TAKEN):
        record, _ = paid_out(writer, module, amount="30")
        assert (REFUNDS[module.key].shown in record) is (module is TAKEN)
        rows = load_page(writer, module, Query()).rows
        assert not any(REFUNDS[module.key].shown in r for r in rows)
    with pytest.raises(ApiError):
        writer.client.get(f"creditnotes/{credit(writer, status='open')['creditnote_id']}/refunds/1")
