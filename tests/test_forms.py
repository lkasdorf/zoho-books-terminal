"""Every form: from typed text to the body Zoho gets, and back from a record."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from zohoterm.forms import (
    FORMS,
    build,
    delete_plan,
    follow_up,
    for_month,
    form_for,
    from_estimate,
    load,
    read_field,
    template,
    write_field,
)
from zohoterm.masters import own_name
from zohoterm.modules import MODULES
from zohoterm.months import Month
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, GateError


def fill(session, key, values, lines=()):
    """Values as a person types them, with the fields a choice fills in."""
    form, masters = FORMS[key], session.masters
    fields, line_fields = {f.key: f for f in form.fields}, {f.key: f for f in form.lines}
    out = {}
    for name, text in values.items():
        out[name] = read_field(fields[name], text, masters, out)
        out.update(follow_up(form, name, out, masters))
    rows = []
    for line in lines:
        row = {f.key: read_field(f, f.default, masters) for f in form.lines if f.default}
        for name, text in line.items():
            row[name] = read_field(line_fields[name], text, masters, out)
            row.update(follow_up(form, name, row, masters))
        rows.append(row)
    return out, rows


def plan(session, key, values, lines=(), old=None):
    out, rows = fill(session, key, values, lines)
    return build(FORMS[key], out, rows, session.masters, session.company, old)


def book(session, made):
    review = session.gate.review(made)
    return session.gate.execute(made, review, review.word)


EXPENSE = {
    "date": "10.06.2026",
    "paid_through": "1003",
    "currency": "TZS",
    "reference_number": "Q-1",
    "tax_mode": "brutto",
}
JOURNAL = {"date": "30.06.2026", "reference_number": "ABG 1", "currency": "TZS", "notes": "Abgrenzung"}

CASES = {
    "customer": (
        {"contact_name": "Seestern GmbH", "currency": "EUR", "email": "a@seestern.example", "city": "Kiel"}
        | {"tin": "300-200-100", "vrn": "40 654321 b", "tax_number": "XX 900 100 200"},
        (),
    ),
    "vendor": (
        {"contact_name": "Palmöl Mwanza Ltd", "currency": "TZS", "tin": "100-200-300", "vrn": "40-123456-a"}
        | {"payment_terms": "14"},
        (),
    ),
    "expense": (
        EXPENSE,
        (
            {"account": "2010", "amount": "11.800,00", "tax": "VAT", "description": "Papier"},
            {"account": "2020", "amount": "5000"},
        ),
    ),
    "bill": (
        {"vendor": "Baobab", "bill_number": "BN 9", "date": "1.6.26", "tax_mode": "netto"},
        ({"account": "2030", "rate": "100000", "quantity": "1,5", "tax": "VAT"},),
    ),
    "vendorpayment": (
        {"vendor": "Savanne", "date": "12.6.26", "paid_through": "1001", "payment_mode": "Bank Transfer"},
        ({"bill": "SB/4109"}, {"bill": "SB/4112", "amount_applied": "20000"}),
    ),
    "invoice": (
        {"customer": "Nordlicht", "date": "1.6.26", "due_date": "+30"},
        ({"item": "Schulungstag", "quantity": "2"}, {"description": "Reise", "rate": "120,50", "account": "4000"}),
    ),
    "estimate": (
        {"customer": "Nordlicht", "date": "1.6.26", "expiry_date": "30.6.26", "project": "Leuchtturm"}
        | {"subject_content": "Umbau", "tax_mode": "netto", "terms": "Festpreis"},
        ({"item": "Schulungstag", "quantity": "2"}, {"name": "Reise", "rate": "120,50", "tax": "VAT"}),
    ),
    "salesorder": (
        {
            "customer": "Nordlicht",
            "date": "1.6.26",
            "shipment_date": "30.6.26",
            "tax_mode": "netto",
            "terms": "Festpreis",
        },
        (
            {"item": "Schulungstag", "quantity": "2", "project": "Leuchtturm"},
            {"name": "Reise", "rate": "120,50", "tax": "VAT"},
        ),
    ),
    "purchaseorder": (
        {"vendor": "Baobab", "date": "1.6.26", "delivery_date": "30.6.26", "tax_mode": "netto", "terms": "Frei Haus"},
        (
            {"item": "Handscanner", "quantity": "5", "rate": "200000"},
            {"name": "Kabel", "rate": "10000", "account": "2030", "tax": "VAT"},
        ),
    ),
    "creditnote": (
        {"customer": "Kilima", "date": "1.6.26", "tax_mode": "netto", "reference_number": "RE 11", "terms": "Kulanz"},
        (
            {"item": "Schulungstag", "quantity": "2", "rate": "100", "tax": "VAT"},
            {"name": "Reise", "rate": "120,50", "account": "4000"},
        ),
    ),
    "vendorcredit": (
        {"vendor": "Baobab", "date": "1.6.26", "tax_mode": "netto", "notes": "Leitung gestört"},
        ({"account": "2030", "description": "Ausfall", "rate": "1000", "quantity": "1,5", "tax": "VAT"},),
    ),
    "recurringinvoice": (
        {"recurrence_name": "Hotline", "customer": "Nordlicht", "start_date": "1.7.26", "end_date": "30.6.27"}
        | {"repeat_every": "3", "recurrence_frequency": "Monate", "payment_terms": "30"}
        | {"tax_mode": "netto", "reference_number": "BE-9", "notes": "Danke", "terms": "Festpreis"},
        ({"item": "Schulungstag", "quantity": "2", "tax": "VAT"}, {"name": "Reise", "rate": "120,50"}),
    ),
    "recurringbill": (
        {"recurrence_name": "Reinigung", "vendor": "Savanne", "repeat_every": "2", "recurrence_frequency": "Wochen"}
        | {"start_date": "1.7.26", "payment_terms": "14", "tax_mode": "brutto", "notes": "Dienstags"},
        ({"account": "2050", "rate": "35400", "tax": "VAT"},),
    ),
    "recurringexpense": (
        {"recurrence_name": "Parkplatz", "start_date": "1.7.26", "account": "2020", "amount": "11.800,00"}
        | {"repeat_every": "1", "recurrence_frequency": "Jahre", "tax": "VAT"}
        | {"tax_mode": "brutto", "paid_through": "1003", "vendor": "Hafenblick", "description": "Stellplatz 4"},
        (),
    ),
    "customerpayment": (
        {"customer": "Kilima", "date": "12.6.26", "account": "1001", "payment_mode": "Bank Transfer"},
        ({"invoice": f"RE-{date.today().year}-011"},),
    ),
    "journal": (
        JOURNAL,
        ({"account": "2050", "side": "Soll", "amount": "300"}, {"account": "3010", "side": "h", "amount": "300"}),
    ),
    "transfer": (
        {"date": "h", "from_account": "1002", "to_account": "1001", "amount": "500", "exchange_rate": "2600"},
        (),
    ),
    "moneyin": (
        {
            "date": "h",
            "kind": "Zinsen",
            "from_account": "4000",
            "to_account": "1001",
            "amount": "340",
            "currency": "TZS",
        },
        (),
    ),
    "drawing": ({"date": "h", "from_account": "1003", "to_account": "3500", "amount": "7000"}, ()),
    "ze_expense": (
        {
            "date": "h",
            "report": "ER-00002",
            "merchant": "Taxi",
            "payment_mode": "M-Pesa",
            "reimbursable": "ja",
            "reference_number": "T-1",
            "control_number": "4711",
        },
        ({"category": "2020", "amount": "15000"},),
    ),
    "ze_report": (
        {"report_name": "Fahrt nach Mwanza", "start_date": "2.6.26", "end_date": "5.6.26", "description": "Messe"},
        ({"expense": "B-9"}, {"expense": "B-10"}),
    ),
    "ze_report_head": ({"report_name": "Fahrt nach Kigoma", "start_date": "6.6.26", "end_date": "9.6.26"}, ()),
    "ze_advance": (
        {"date": "12.06.2026", "employee": "Max", "amount": "60000", "currency": "TZS", "paid_through": "1003"}
        | {"trip": "TRIP-00003", "reference_number": "VOR-9", "notes": "Fähre und Hotel"},
        (),
    ),
    "ze_trip": (
        {"trip_name": "Besuch in Mombasa", "travel_type": "ausland", "country": "ke", "visa": "ja"}
        | {"business_purpose": "Neue Kunden", "budget_amount": "900000", "currency": "TZS"},
        (
            {"mode": "flug", "origin": "dar", "destination": "MBA", "from_day": "1.7.26"},
            {"mode": "hotel", "place": "Mombasa", "from_day": "1.7.26", "to_day": "3.7.26", "description": "Am Hafen"},
            {"mode": "auto", "origin": "Mombasa", "destination": "Diani", "from_day": "2.7.26", "to_day": "2.7.26"},
            {"mode": "fähre", "origin": "Mombasa", "destination": "Tanga", "from_day": "3.7.26"},
        ),
    ),
    "item": (
        {"name": "Etikettendrucker", "product_type": "ware", "item_type": "verkauf und einkauf", "unit": "Stück"}
        | {"sku": "ED-1", "rate": "310,50", "account": "4010", "description": "Mit Netzteil"}
        | {"purchase_rate": "200", "purchase_account": "2010", "purchase_description": "ED-1", "vendor": "Baobab"}
        | {"tax": "VAT"},
        (),
    ),
    "project": (
        {"project_name": "Seebrücke", "customer": "Nordlicht", "billing_type": "stundensatz je aufgabe"}
        | {"budget_type": "stunden je aufgabe", "user": "Demo", "description": "Neue Anzeige"},
        (
            {"task_name": "Entwurf", "rate": "130", "budget_hours": "20", "description": "Zwei Fassungen"},
            {"task_name": "Reise", "rate": "0", "billable": "nein"},
        ),
    ),
    "account": (
        {"account_name": "1210_Kaution", "account_type": "kasse", "account_code": "1210"}
        | {"parent": "1003", "currency": "USD", "description": "Lager"},
        (),
    ),
    "tax": ({"tax_name": "VAT reduced", "tax_percentage": "7,5", "tax_type": "einfach"}, ()),
    "fixedasset": (
        {"asset_name": "Gabelstapler", "type": "Fahrzeuge", "asset_account": "1500", "asset_purchase_date": "1.3.26"}
        | {"asset_cost": "36.000,00", "salvage_value": "3600", "serial_no": "GS 17", "warranty_expiry_date": "28.2.28"}
        | {"description": "Zwei Tonnen", "notes": "Gebraucht"},
        (),
    ),
}


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    """The invented books end on 15 June 2026."""
    from zohoterm import forms, values

    class Day(date):
        @classmethod
        def today(cls):
            return cls(2026, 6, 15)

    monkeypatch.setattr(values, "date", Day)
    monkeypatch.setattr(forms, "date", Day)


CASES["customerpayment"][1][0]["invoice"] = "RE-2026-011"


@pytest.mark.parametrize("key", CASES)
def test_every_form_books_and_reads_back(writer, zoho, key):
    values, lines = CASES[key]
    made = plan(writer, key, values, lines)
    outcome = book(writer, made)
    assert outcome.status == BOOKED, outcome.message
    assert outcome.differences == [] and outcome.record, outcome.check
    assert len(zoho.writes()) == 1 and made.preview
    # two only change what is there, of the third there is no record to read, see test_projects, test_taxes, test_assets
    assert set(CASES) == set(FORMS) - {"project_head", "tax_change", "assettype"}


# --- traps of the real Zoho ---


def test_vendor_payment_sends_amount_applied_and_paid_through(writer):
    body = plan(writer, "vendorpayment", *CASES["vendorpayment"]).request.body
    assert body["paid_through_account_id"] == "A1001" and "account_id" not in body and body["amount"] == 140000
    assert [sorted(b) for b in body["bills"]] == [["amount_applied", "bill_id"]] * 2


def test_transfer_names_its_currency(writer):
    body = plan(writer, "transfer", *CASES["transfer"]).request.body
    assert (
        body["currency_id"] == "C-USD" and body["exchange_rate"] == 2600 and body["transaction_type"] == "transfer_fund"
    )


def test_gross_or_net_must_be_said_when_there_is_tax(writer):
    line = {"account": "2030", "rate": "100", "tax": "VAT"}
    with pytest.raises(InputError, match="brutto oder netto"):
        plan(writer, "bill", {"vendor": "Baobab", "bill_number": "1", "date": "h"}, [line])
    for mode, wanted in (("brutto", True), ("netto", False)):
        body = plan(
            writer, "bill", {"vendor": "Baobab", "bill_number": "1", "date": "h", "tax_mode": mode}, [line]
        ).request.body
        assert body["is_inclusive_tax"] is wanted


def test_a_tax_of_zero_percent_does_not_ask_for_gross_or_net(writer):
    values, (line,) = CASES["ze_expense"]
    outcome = book(writer, plan(writer, "ze_expense", values, [{**line, "tax": "Zero Rate"}]))
    assert (outcome.status, outcome.differences) == (BOOKED, [])
    with pytest.raises(InputError, match="brutto oder netto"):
        plan(writer, "ze_expense", values, [{**line, "tax": "Zero Rate"}, {**line, "tax": "VAT"}])


def test_a_tax_without_a_known_rate_still_asks(writer):
    values = {"vendor": "Baobab", "bill_number": "1", "date": "h"}
    head, lines = fill(writer, "bill", values, [{"account": "2030", "rate": "100", "tax": "Zero Rate"}])
    lines[0]["tax"] = replace(lines[0]["tax"], data={})
    with pytest.raises(InputError, match="brutto oder netto"):
        build(FORMS["bill"], head, lines, writer.masters, writer.company)


def test_expense_product_is_reimbursable_and_never_submitted(writer, zoho):
    made = plan(writer, "ze_expense", *CASES["ze_expense"])
    assert made.request.body["is_reimbursable"] is True and made.request.body["report_id"] == "R2"
    assert made.request.body["custom_fields"] == [{"customfield_id": "CF1", "value": "4711"}]
    assert "paid_through_account_id" not in made.request.body  # Zoho knows the account for reimbursements itself
    book(writer, made)
    assert not any("submit" in s.path or "expensereports" in s.path for s in zoho.writes())


def test_an_expense_paid_by_the_company_names_the_account(writer):
    values, lines = CASES["ze_expense"]
    with pytest.raises(InputError, match="Bezahlt über fehlt"):
        plan(writer, "ze_expense", {**values, "reimbursable": "nein"}, lines)
    before = first(writer, "ze_reports", report_id="R2")
    made = plan(writer, "ze_expense", {**values, "reimbursable": "nein", "paid_through": "1003"}, lines)
    assert made.request.body["is_reimbursable"] is False and made.request.body["paid_through_account_id"] == "A1003"
    assert dict(made.preview)["Bezahlt über"].startswith("1003") and "von der Firma bezahlt" in made.notes[0]
    outcome = book(writer, made)
    assert (outcome.status, outcome.differences) == (BOOKED, [])
    after = first(writer, "ze_reports", report_id="R2")
    assert after["total"] == before["total"] + 15000 and after["reimbursable_total"] == before["reimbursable_total"]


def test_an_account_that_zoho_did_not_take_is_named(writer, zoho):
    values, lines = CASES["ze_expense"]
    made = plan(writer, "ze_expense", {**values, "reimbursable": "nein", "paid_through": "1003"}, lines)
    review = writer.gate.review(made)
    books, make = zoho.of("muster"), zoho.of("muster")._ze_expense
    books._ze_expense = lambda body, old: make({**body, "paid_through_account_id": "A3010"}, old)
    outcome = writer.gate.execute(made, review, review.word)
    assert outcome.status == BOOKED and any("A3010" in text for text in outcome.differences)


def test_an_account_typed_before_reimbursable_was_chosen_stays_out(writer):
    values, lines = CASES["ze_expense"]
    made = plan(writer, "ze_expense", {**values, "paid_through": "1003"}, lines)
    assert "paid_through_account_id" not in made.request.body and "Bezahlt über" not in dict(made.preview)


def test_an_expense_changes_who_paid_it(writer):
    old = first(writer, "ze_expenses", reference_number="B-7")
    made = change(writer, "ze_expense", old, reimbursable="nein", paid_through="1003")
    assert dict(made.preview)["Erstattungsfähig bisher"] == "ja" and "nicht unter" in " ".join(made.notes)
    assert "Bezahlt über bisher" not in dict(made.preview)  # the form did not know it, so it was not empty either
    outcome = book(writer, made)
    assert not outcome.differences and outcome.record["paid_through_account_id"] == "A1003"

    # the way back needs the account for reimbursements, or that of the company would stay
    made = change(writer, "ze_expense", outcome.record, reimbursable="ja")
    assert made.request.body["is_reimbursable"] is True and made.request.body["paid_through_account_id"] == "A3010"
    assert dict(made.preview)["Bezahlt über"] == "3010_Auslagen Mitarbeiter"
    assert dict(made.preview)["Bezahlt über bisher"].startswith("1003")
    outcome = book(writer, made)
    assert not outcome.differences and outcome.record["paid_through_account_id"] == "A3010"


def test_without_a_known_account_for_reimbursements_nothing_is_guessed(writer, zoho):
    for row in zoho.of("muster").table("expense", "expenses").values():
        row |= {"is_reimbursable": False, "paid_through_account_id": "A1003"}
    old = first(writer, "ze_expenses", reference_number="B-7")
    with pytest.raises(InputError, match="Konto für Erstattungen"):
        change(writer, "ze_expense", old, reimbursable="ja")


def test_a_copy_of_an_expense_keeps_who_paid_it(writer, zoho):
    row = next(r for r in zoho.of("muster").table("expense", "expenses").values() if r["reference_number"] == "B-7")
    row |= {"is_reimbursable": False, "paid_through_account_id": "A1003"}
    old = first(writer, "ze_expenses", reference_number="B-7")
    values, _ = load(FORMS["ze_expense"], old, writer.masters, copy=True)
    assert values["reimbursable"] == "no" and values["paid_through"].id == "A1003"


def test_only_draft_reports_and_only_their_days(writer):
    assert [c.id for c in writer.masters.choices("draft_reports")] == ["R2"]
    values, lines = CASES["ze_expense"]
    with pytest.raises(InputError, match="liegt nicht im Bericht"):
        plan(writer, "ze_expense", {**values, "date": "31.05.2026"}, lines)


# --- what a form refuses ---


@pytest.mark.parametrize(
    "key, values, lines, message",
    [
        (
            "journal",
            JOURNAL,
            [
                {"account": "2050", "side": "Soll", "amount": "300"},
                {"account": "3010", "side": "Haben", "amount": "299,99"},
            ],
            "gehen nicht auf",
        ),
        ("journal", JOURNAL, [{"account": "2050", "side": "Soll", "amount": "300"}], "mindestens zwei"),
        ("journal", {k: v for k, v in JOURNAL.items() if k != "notes"}, [], "Notiz fehlt"),
        ("expense", EXPENSE, [], "Mindestens eine Position"),
        ("expense", EXPENSE, [{"account": "1003", "amount": "5"}], "dasselbe Konto"),
        ("expense", EXPENSE, [{"account": "2010", "amount": "-5"}], "größer als null"),
        ("expense", EXPENSE, [{"amount": "5"}], "Zeile 1: Konto fehlt"),
        (
            "bill",
            {"vendor": "Baobab", "bill_number": "1", "date": "h", "due_date": "-3"},
            [{"account": "2030", "rate": "1"}],
            "vor dem Datum",
        ),
        ("transfer", {"date": "h", "from_account": "1001", "to_account": "1001", "amount": "5"}, [], "sind gleich"),
        (
            "vendorpayment",
            CASES["vendorpayment"][0],
            [{"bill": "SB/4109", "amount_applied": "999999999"}],
            "mehr als offen",
        ),
        ("vendorpayment", CASES["vendorpayment"][0], [{"bill": "SB/4109"}, {"bill": "SB/4109"}], "doppelt"),
        ("vendorpayment", {**CASES["vendorpayment"][0], "amount": "5"}, [{"bill": "SB/4109"}], "gezahlt nur"),
        (
            "estimate",
            {**CASES["estimate"][0], "expiry_date": "31.5.26"},
            CASES["estimate"][1],
            "Gültig bis liegt vor dem Datum",
        ),
        ("estimate", CASES["estimate"][0], [{"rate": "5"}], "braucht Artikel, Bezeichnung oder Text"),
    ],
)
def test_refusals(writer, key, values, lines, message):
    with pytest.raises(InputError, match=message):
        plan(writer, key, values, lines)


def test_foreign_currency_needs_a_rate(writer):
    values, lines = fill(writer, "expense", {**EXPENSE, "currency": "EUR"}, [{"account": "2020", "amount": "10"}])
    assert values["exchange_rate"] == 2750
    values["exchange_rate"] = None
    with pytest.raises(InputError, match="Kurs für EUR fehlt"):
        build(FORMS["expense"], values, lines, writer.masters, writer.company)


def test_payment_without_a_bill_says_so(writer):
    made = plan(writer, "vendorpayment", {**CASES["vendorpayment"][0], "amount": "150000"}, [{"bill": "SB/4109"}])
    assert any("30.000,00 TZS sind keiner Rechnung zugeordnet" in n for n in made.notes)


# --- lookups ---


def test_lookup_by_code_name_and_part(writer):
    find = writer.masters.find
    assert (
        find("accounts", "2010").id == find("accounts", "büromaterial").id == find("accounts", "BUROMAT").id == "A2010"
    )
    with pytest.raises(InputError, match="nicht eindeutig"):
        find("accounts", "20")
    with pytest.raises(InputError, match="nicht gefunden"):
        find("accounts", "9999")
    with pytest.raises(InputError):
        find("accounts", "2095")  # closed account
    assert all(c.data["account_type"] not in ("expense", "income") for c in writer.masters.choices("money"))


def test_sales_start_with_the_income_accounts(writer):
    income, every = ["A4000", "A4010"], [c.id for c in writer.masters.choices("accounts")]
    others = [i for i in every if i not in income]  # in their usual order, none is missing
    assert [c.id for c in writer.masters.choices("sales_accounts")] == income + others
    for form in ("invoice", "creditnote"):
        assert "sales_accounts" in [f.lookup for f in FORMS[form].lines]


def test_other_money_in_offers_the_accounts_of_its_type(writer):
    masters = writer.masters

    def offered(**values) -> list[str]:
        return [c.id for c in masters.choices("source_accounts", values)]

    every = [c.id for c in masters.choices("sales_accounts")]
    assert offered(kind="interest_income") == offered(kind="other_income") == ["A4000", "A4010"]
    assert offered(kind="owner_contribution") == ["A3500"]
    assert {c.data["account_type"] for c in masters.choices("source_accounts", {"kind": "expense_refund"})} == {
        "expense"
    }
    assert offered(kind="deposit") == offered() == every
    # what is typed may be another account, and the short list decides first
    assert masters.find("source_accounts", "3010", {"kind": "interest_income"}).id == "A3010"
    assert masters.find("source_accounts", "beratung", {"kind": "interest_income"}).id == "A4000"
    with pytest.raises(InputError, match="nicht gefunden"):
        masters.find("source_accounts", "9999", {"kind": "interest_income"})


def test_a_template_leaves_out_what_belongs_to_the_old_bill(writer):
    vendor = writer.masters.find("vendors", "Savanne").id
    (last,) = writer.masters.last("bill", vendor)
    assert last["vendor_id"] == vendor and last["line_items"]
    values, lines = template(FORMS["bill"], [last], writer.masters)
    assert set(values) == {"currency", "tax_mode"}
    assert lines[0]["account"].id == last["line_items"][0]["account_id"] and lines[0]["quantity"] == 1
    assert lines[0]["description"] and "rate" not in lines[0] and "_line" not in lines[0]


def test_the_last_bill_is_the_newest_that_counts(writer, zoho):
    bills = sorted(
        (b for b in zoho.of("muster").table("books", "bills").values() if b["vendor_id"] == "K011"),
        key=lambda b: b["date"],
    )
    bills[-1]["status"] = "void"
    assert writer.masters.last("bill", "K011")[0]["bill_id"] == bills[-2]["bill_id"]
    assert writer.masters.last("bill", "K999") == []


def new_invoice(session, records, **change):
    """An invoice for the customer of these records, as the form would hold it after the prices were typed."""
    form, masters = FORMS["invoice"], session.masters
    head, lines = template(form, records, masters)
    customer = masters.by_id("customers", records[0]["customer_id"])
    rate = {} if customer.data["currency_code"] == "TZS" else {"exchange_rate": Decimal(2500)}
    values = {"customer": customer, "date": date(2026, 6, 15), **rate, **head, **change}
    return build(form, values, [{**line, "rate": Decimal(100)} for line in lines], masters, session.company)


def test_an_invoice_takes_over_what_every_invoice_of_the_customer_has(writer):
    last, before = writer.masters.last("invoice", "K001", 2)
    assert (last["invoice_number"], before["invoice_number"]) == ("RE-2026-013", "RE-2026-010")
    values, lines = template(FORMS["invoice"], [last, before], writer.masters)
    assert values["subject_content"] == "Beratung Monat 13" and values["notes"] == last["notes"]
    assert not {"invoice_number", "reference_number", "exchange_rate", "date", "due_date"} & set(values)
    assert lines[0]["project"].label == "Leuchtturm" and lines[0]["quantity"] == 21
    assert all("rate" not in line and "line_item_id" not in line.get("_line", {}) for line in lines)

    made = new_invoice(writer, [last, before], subject_content="Beratung Monat 14")
    shown = dict(made.preview)
    assert shown["Bestellnummer"] == "BE-4711" and shown["Bedingungen"] == last["terms"]
    assert shown["PDF-Vorlage"] == "Standard" and "Prüfnummer" not in shown
    assert made.table[0][-1] == "Tags" and made.table[1][-1] == "Bereich: Beratung" and "Leuchtturm" in made.table[1]
    assert any(n == "Nicht übernommen, weil es sich zuletzt geändert hat: Prüfnummer" for n in made.notes)
    same = "Steht noch wie in RE-2026-013, war dort aber neu: Bedingungen, Text in Zeile 1, Menge in Zeile 1"
    assert same in made.notes

    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences
    new = outcome.record
    assert [(f["label"], f["value"]) for f in new["custom_fields"]] == [("Bestellnummer", "BE-4711")]
    assert new["terms"] == last["terms"] and new["template_id"] == "V1"
    assert new["line_items"][0]["project_id"] == "PR1" and new["line_items"][0]["tags"] == last["line_items"][0]["tags"]


def test_one_invoice_alone_says_nothing_about_the_next(writer):
    (last,) = writer.masters.last("invoice", "K001")
    made = new_invoice(writer, [last])
    assert "custom_fields" not in made.request.body and made.request.body["template_id"] == "V1"
    (note,) = [n for n in made.notes if "nur eine Rechnung" in n]
    assert note.endswith(": Bestellnummer, Prüfnummer")
    same = "Betreff, Notiz, Bedingungen, Text in Zeile 1, Menge in Zeile 1"
    assert f"Steht noch wie in RE-2026-013: {same}" in made.notes


def test_what_repeats_anyway_needs_no_look(writer):
    last, before = writer.masters.last("invoice", "K001", 2)
    made = new_invoice(writer, [last, {**last, "invoice_number": "RE-0"}])
    assert not [n for n in made.notes if "RE-2026-013" in n or "Nicht übernommen" in n]
    assert "Prüfnummer" in dict(made.preview)  # twice the same, so it may stay


def test_a_field_zoho_did_not_keep_is_reported(writer, zoho, monkeypatch):
    made = new_invoice(writer, writer.masters.last("invoice", "K001", 2))
    monkeypatch.setattr(type(zoho.of("muster")), "_own_fields", lambda *_: [])
    outcome = book(writer, made)
    assert outcome.differences == ["Zusatzfelder: Bestellnummer BE-4711 erwartet, leer gefunden"]


def test_recorded_hours_stay_with_the_old_invoice(writer):
    last, before = writer.masters.last("invoice", "K001", 2)
    last["line_items"][0]["time_entry_ids"] = ["Z1"]
    made = new_invoice(writer, [last, before])
    assert "time_entry_ids" not in made.request.body["line_items"][0]
    assert any("erfasste Zeiten" in n for n in made.notes)


def test_projects_are_those_of_the_customer(writer):
    masters = writer.masters
    for customer, names in (("Nordlicht", ["Leuchtturm"]), ("Kilima", [])):
        who = masters.find("customers", customer)
        assert [c.label for c in masters.choices("projects", {"customer": who})] == names
    assert len(masters.choices("projects")) == 2


def test_a_project_can_be_taken_off_a_line(writer):
    old = first(writer, "invoices", invoice_number="RE-2026-013")
    values, lines = load(FORMS["invoice"], old, writer.masters)
    lines[0]["project"] = None
    made = build(FORMS["invoice"], values, lines, writer.masters, writer.company, old)
    assert made.request.body["line_items"][0]["project_id"] == ""
    assert made.request.body["custom_fields"] == [
        {"customfield_id": "RF1", "value": "BE-4711"},
        {"customfield_id": "RF2", "value": "PN-8091"},
    ]


@pytest.mark.parametrize(
    ("terms", "due"), [(0, "2026-06-10"), (30, "2026-07-10"), (-2, "2026-06-30"), (-3, None), (None, None)]
)
def test_the_due_date_follows_the_terms(writer, terms, due):
    vendor = writer.masters.find("vendors", "Savanne")
    vendor.data["payment_terms"] = terms
    values = {"vendor": vendor, "date": date(2026, 6, 10)}
    found = follow_up(FORMS["bill"], "date", values, writer.masters).get("due_date")
    assert (found and found.isoformat()) == due
    lines = fill(writer, "bill", *CASES["bill"])[1]
    head = {"bill_number": "N 1", "currency": writer.masters.base_currency(), "tax_mode": "net"}
    made = build(FORMS["bill"], {**values, **head}, lines, writer.masters, writer.company)
    assert any("gilt als sofort" in n for n in made.notes) == bool(terms)
    typed = {**values, "due_date": date(2026, 6, 20)}
    assert "due_date" not in follow_up(FORMS["bill"], "vendor", typed, writer.masters)


def test_a_receipt_goes_with_the_booking(writer, zoho, tmp_path):
    file = tmp_path / "beleg.pdf"
    file.write_bytes(b"%PDF-1.4")
    values, lines = CASES["bill"]
    made = plan(writer, "bill", {**values, "receipt": str(file)}, lines)
    assert "beleg.pdf" in made.preview[-1][1] and "receipt" not in made.request.body
    outcome = book(writer, made)
    assert outcome.receipt.status == BOOKED and outcome.receipt.differences == []
    old = writer.client.get(f"bills/{outcome.record_id}")["bill"]
    values, lines = load(FORMS["bill"], old, writer.masters)
    only = build(FORMS["bill"], {**values, "receipt": str(file)}, lines, writer.masters, writer.company, old)
    assert only.request.upload  # nothing else changed, so the bill itself is left alone
    lines[0]["description"] = "Neu"
    both = build(FORMS["bill"], {**values, "receipt": str(file)}, lines, writer.masters, writer.company, old)
    assert both.request.method == "PUT" and both.receipt and "schon dran" in both.notes[-1]
    with pytest.raises(InputError, match="nicht gefunden"):
        plan(writer, "bill", {**CASES["bill"][0], "receipt": str(tmp_path / "fehlt.pdf")}, CASES["bill"][1])
    file.write_bytes(b"")
    with pytest.raises(InputError, match="leer"):
        plan(writer, "bill", {**CASES["bill"][0], "receipt": str(file)}, CASES["bill"][1])


def test_open_bills_are_fresh_and_belong_to_the_vendor(writer):
    vendor = writer.masters.find("vendors", "Savanne")
    before = writer.masters.choices("open_bills", {"vendor": vendor})
    assert [c.label[:7] for c in before] == ["SB/4109", "SB/4112"]
    book(writer, plan(writer, "vendorpayment", CASES["vendorpayment"][0], [{"bill": "SB/4109"}]))
    assert len(writer.masters.choices("open_bills", {"vendor": vendor})) == 1
    with pytest.raises(InputError, match="Zuerst den Lieferanten"):
        writer.masters.choices("open_bills", {})


# --- change and copy ---


def first(session, key, **wanted):
    module = MODULES[key]
    for row in session.client.pages(module.path, module.list_key, module.params, module.product):
        if all(row.get(k) == v for k, v in wanted.items()):
            record = session.client.get(f"{module.path}/{row[module.id_field]}", product=module.product)
            return record[module.wrapper]
    raise AssertionError(wanted)


def change(session, key, old, lines=None, **typed):
    """The plan for a change: the form as it opens, then what a person types over it."""
    form, masters = FORMS[key], session.masters
    values, rows = load(form, old, masters)
    fields = {f.key: f for f in form.fields}
    for name, text in typed.items():
        values[name] = read_field(fields[name], text, masters, values)
    if lines:
        rows = lines(rows, values)
    return build(form, values, rows, masters, session.company, old)


@pytest.mark.parametrize(
    "key, module, wanted, field, value",
    [
        ("bill", "bills", {"bill_number": "HI/4114"}, "notes", "Neu"),
        ("invoice", "invoices", {"status": "draft"}, "notes", "Neu"),
        ("estimate", "estimates", {"estimate_number": "AN-2026-006"}, "notes", "Neu"),
        ("expense", "expenses", {"reference_number": "Q-9004"}, "description", "Neu"),
        ("journal", "journals", {"reference_number": "Abgrenzung 02"}, "notes", "Neu"),
        ("customer", "customers", {"contact_name": "Uferwind AG"}, "city", "Neu"),
        ("vendorpayment", "vendorpayments", {"reference_number": "AUSG-2"}, "description", "Neu"),
        ("customerpayment", "customerpayments", {"reference_number": "EING-2"}, "description", "Neu"),
        ("transfer", "banktransactions", {"reference_number": "BAR-1"}, "description", "Neu"),
        ("ze_expense", "ze_expenses", {"reference_number": "B-7"}, "payment_mode", "Bank Transfer"),
    ],
)
def test_a_change_keeps_everything_else(writer, zoho, key, module, wanted, field, value):
    old = first(writer, module, **wanted)
    values, lines = load(FORMS[key], old, writer.masters)
    values[field] = value
    made = build(FORMS[key], values, lines, writer.masters, writer.company, old)
    assert made.request.method == "PUT" and any(label.endswith("bisher") for label, _ in made.preview)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences, outcome
    new, moving = outcome.record, {"last_modified_time", field}
    if key == "customer":
        assert new["billing_address"] == {**old["billing_address"], "city": "Neu"}
        moving |= {"billing_address", "contact_persons", "payment_terms_label"}
    lost = {
        k: (v, new.get(k))
        for k, v in old.items()
        if k not in moving and v not in ("", None, [], {}) and new.get(k) != v
    }
    for before, after in zip(lost.pop("line_items", ([], []))[0], new.get("line_items", []), strict=False):
        assert {k: (v, after.get(k)) for k, v in before.items() if v not in ("", None, []) and after.get(k) != v} == {}
    assert not lost
    assert len(zoho.writes()) == 1


def test_a_payment_moves_from_one_bill_to_another(writer, zoho):
    books = zoho.of("muster")
    made = plan(writer, "vendorpayment", CASES["vendorpayment"][0], [{"bill": "SB/4109", "amount_applied": "20000"}])
    old = book(writer, made).record
    assert [b["amount_applied"] for b in old["bills"]] == [20000]
    paid = old["bills"][0]
    before = books.record("books", "bills", paid["bill_id"])["balance"]

    def swap(rows, values):
        assert rows[0]["bill"].data["balance"] == before + 20000  # its own share counts as open again
        other = read_field(FORMS["vendorpayment"].lines[0], "SB/4112", writer.masters, values)
        return [{**rows[0], "bill": other, "amount_applied": Decimal(5000)}]

    made = change(writer, "vendorpayment", old, swap, amount="9000", reference_number="NEU")
    shown = dict(made.preview)
    assert shown["Betrag bisher"] == "20.000,00" and made.table[0][-1] == "Bisher" and made.table[1][-1] == "0,00"
    assert any("SB/4109 (20.000,00)" in note and "wieder offen" in note for note in made.notes)
    assert any(note.startswith("4.000,00 TZS") for note in made.notes)
    assert "bill_payment_id" not in made.request.body["bills"][0]  # that was the share of the other bill
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences and outcome.record["amount"] == 9000
    assert outcome.record["payment_number"] == old["payment_number"] and len(zoho.writes()) == 2
    assert books.record("books", "bills", paid["bill_id"])["balance"] == before + 20000
    now = books.record("books", "bills", outcome.record["bills"][0]["bill_id"])
    assert [p["amount"] for p in now["payments"]] == [5000]


def test_a_change_may_use_what_the_payment_has_paid_so_far(writer):
    old = first(writer, "vendorpayments", reference_number="AUSG-2")  # its bill is paid in full
    whole = old["bills"][0]["amount_applied"]
    less = change(writer, "vendorpayment", old, lambda rows, _: [{**rows[0], "amount_applied": Decimal(100)}])
    assert less.request.body["bills"] == [
        {
            "bill_payment_id": old["bills"][0]["bill_payment_id"],
            "bill_id": old["bills"][0]["bill_id"],
            "amount_applied": 100,
        }
    ]
    assert less.table[1][-1] == write_field(FORMS["vendorpayment"].lines[1], Decimal(str(whole)))
    with pytest.raises(InputError, match="mehr als offen"):
        change(
            writer,
            "vendorpayment",
            old,
            lambda rows, _: [{**rows[0], "amount_applied": Decimal(str(whole)) + 1}],
            amount=str(int(whole) + 1),
        )


def test_a_bill_taken_out_and_entered_again_is_the_same_entry(writer):
    """Without its number the real Zoho takes it for a second payment of a paid bill (code 28011)."""
    old = first(writer, "vendorpayments", reference_number="AUSG-2")

    def again(rows, _values):
        return [{"bill": rows[0]["bill"], "amount_applied": Decimal(100)}]

    made = change(writer, "vendorpayment", old, again)
    assert made.request.body["bills"][0]["bill_payment_id"] == old["bills"][0]["bill_payment_id"]
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences


@pytest.mark.parametrize("entered_again", [False, True])
def test_a_payment_received_names_what_it_has_paid_so_far(writer, zoho, entered_again):
    """Without that number the real Zoho counts the line on top of the old one and refuses (code 24015)."""
    values, lines = CASES["customerpayment"]
    line = {**lines[0], "amount_applied": "100"}
    old = book(writer, plan(writer, "customerpayment", values, [line])).record
    entry = old["invoices"][0]

    def more(rows, _values):
        return [{**({} if entered_again else rows[0]), "invoice": rows[0]["invoice"], "amount_applied": Decimal(120)}]

    made = change(writer, "customerpayment", old, more, amount="120")
    assert made.request.body["invoices"][0]["invoice_payment_id"] == entry["invoice_payment_id"]
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences
    invoice = zoho.of("muster").record("books", "invoices", entry["invoice_id"])
    assert invoice["balance"] == entry["balance"] - 20


def test_a_payment_received_that_does_not_name_it_is_refused(writer):
    values, lines = CASES["customerpayment"]
    old = book(writer, plan(writer, "customerpayment", values, [{**lines[0], "amount_applied": "100"}])).record
    made = change(writer, "customerpayment", old, reference_number="NEU")
    del made.request.body["invoices"][0]["invoice_payment_id"]
    outcome = book(writer, made)
    assert outcome.status == REFUSED and "24015" in outcome.message


def test_a_payment_without_its_invoices_is_a_credit(writer, zoho):
    old = first(writer, "customerpayments", reference_number="EING-2")
    made = change(writer, "customerpayment", old, lambda *_: [])
    assert made.request.body["invoices"] == [] and any("als Guthaben" in note for note in made.notes)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences and outcome.record["invoices"] == []
    invoice = zoho.of("muster").record("books", "invoices", old["invoices"][0]["invoice_id"])
    assert invoice["balance"] == invoice["total"] and invoice["payments"] == []


def test_bank_charges_can_be_taken_out(writer):
    values, lines = CASES["customerpayment"]
    old = book(writer, plan(writer, "customerpayment", {**values, "bank_charges": "10"}, lines)).record
    assert old["bank_charges"] == 10
    made = change(writer, "customerpayment", old, bank_charges="")
    assert made.request.body["bank_charges"] == 0 and dict(made.preview)["Bankgebühr bisher"] == "10,00"
    outcome = book(writer, made)
    assert not outcome.differences and outcome.record["bank_charges"] == 0


def test_what_the_form_of_a_payment_does_not_show_goes_back(writer):
    old = first(writer, "vendorpayments", reference_number="AUSG-2")
    old |= {
        "location_id": "L1",
        "tags": [{"tag_id": "T1", "tag_option_id": "O1", "tag_name": "Region", "tag_option_name": "Küste"}],
        "custom_fields": [
            {"customfield_id": "CF7", "label": "Freigabe", "value": "ja"},
            {"index": 2, "label": "Akte", "value": "A-1"},
            {"customfield_id": "CF9", "label": "Leer", "value": ""},
        ],
    }
    old["bills"][0]["tax_amount_withheld"] = 12.5
    made = change(writer, "vendorpayment", old, description="Neu")
    body = made.request.body
    assert body["location_id"] == "L1" and body["tags"] == [{"tag_id": "T1", "tag_option_id": "O1"}]
    assert body["custom_fields"] == [
        {"customfield_id": "CF7", "value": "ja"},
        {"index": 2, "label": "Akte", "value": "A-1"},
    ]
    assert body["bills"][0]["tax_amount_withheld"] == 12.5
    kept = made.expect["custom_fields"]
    assert kept(old["custom_fields"]) == "" and "A-1 erwartet, leer gefunden" in kept(old["custom_fields"][:1])


def test_a_payment_stays_with_its_contact_and_its_currency(writer):
    old = first(writer, "vendorpayments", reference_number="AUSG-2")
    with pytest.raises(InputError, match="bei ihrem Kontakt"):
        change(writer, "vendorpayment", old, lambda *_: [], vendor="Savanne")
    with pytest.raises(InputError, match="in ihrer Währung"):
        change(writer, "vendorpayment", old, lambda *_: [], currency="USD", exchange_rate="2500")


def test_a_payment_keeps_what_has_been_paid_back(writer):
    old = first(writer, "customerpayments", reference_number="EING-2") | {"amount_refunded": 50.0}
    with pytest.raises(InputError, match="50,00 .* schon zurückgezahlt"):
        change(writer, "customerpayment", old)
    made = change(writer, "customerpayment", old, lambda *_: [])
    left = Decimal(str(old["amount"])) - 50
    assert any(note.startswith(write_field(FORMS["customerpayment"].fields[4], left)) for note in made.notes)
    paid = first(writer, "vendorpayments", reference_number="AUSG-2")
    paid["vendorpayment_refunds"] = [{"amount_fcy": 30.0}, {"amount_fcy": 20.0}]
    with pytest.raises(InputError, match="50,00 TZS schon zurückgezahlt"):
        change(writer, "vendorpayment", paid)


def test_a_payment_in_a_foreign_currency_without_an_id_of_it(writer):
    """Payments received are documented with the code of the currency only."""
    old = first(writer, "customerpayments", reference_number="EING-1")
    del old["currency_id"]
    values, _ = load(FORMS["customerpayment"], old, writer.masters)
    assert values["currency"].label == "USD" and values["exchange_rate"] == Decimal(str(old["exchange_rate"]))
    del old["exchange_rate"]
    with pytest.raises(InputError, match="Kurs für USD fehlt"):
        change(writer, "customerpayment", old)


def test_a_wrong_split_of_a_changed_payment_is_noticed(writer, zoho, monkeypatch):
    old = first(writer, "vendorpayments", reference_number="AUSG-2")
    books = zoho.of("muster")
    honest = books.change

    def careless(product, path, record_id, body):  # as if Zoho left the bills alone
        return honest(product, path, record_id, {**body, "bills": old["bills"]})

    monkeypatch.setattr(books, "change", careless)
    made = change(writer, "vendorpayment", old, lambda rows, _: [{**rows[0], "amount_applied": Decimal(100)}])
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.check == "weicht ab"
    assert len(outcome.differences) == 1 and "100,00 erwartet" in outcome.differences[0]


def test_a_copy_of_a_payment_received_knows_its_account(writer):
    old = first(writer, "customerpayments", reference_number="EING-2")
    values, lines = load(FORMS["customerpayment"], old, writer.masters, copy=True)
    assert values["account"].id == old["account_id"] and lines == [] and "_paid" not in values


# --- bookings between two accounts ---


def test_a_transfer_is_changed_and_deleted(writer, zoho):
    old = first(writer, "banktransactions", reference_number="BAR-1")
    assert "last_modified_time" not in old
    made = change(writer, "transfer", old, amount="750000", to_account="1002", currency="TZS")
    assert dict(made.preview)["Nach Konto bisher"].startswith("1003")
    assert made.request.method == "PUT" and made.request.body["transaction_type"] == "transfer_fund"
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences
    assert (outcome.record["amount"], outcome.record["to_account_id"]) == (750000, "A1002")
    gone = delete_plan(MODULES["banktransactions"], outcome.record, writer.company)
    assert dict(gone.preview)["Nach Konto"].startswith("1002") and writer.gate.review(gone).word == "MUSTER LÖSCHEN"
    outcome = book(writer, gone)
    assert outcome.status == BOOKED and outcome.gone and len(zoho.writes()) == 2
    assert old["transaction_id"] not in zoho.of("muster").table("books", "banktransactions")


@pytest.mark.parametrize("act", ["change", "delete"])
def test_a_transfer_changed_by_somebody_else_stays(writer, zoho, act):
    """Its record has no time of the last change, so its fields are compared."""
    old = first(writer, "banktransactions", reference_number="BAR-1")
    made = (
        change(writer, "transfer", old, description="Neu")
        if act == "change"
        else delete_plan(MODULES["banktransactions"], old, writer.company)
    )
    zoho.of("muster").record("books", "banktransactions", old["transaction_id"])["amount"] += 1
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, made)
    assert zoho.writes() == []


@pytest.mark.parametrize(
    "kind, form",
    [
        ("card_payment", "transfer"),
        ("owner_drawings", "drawing"),
        ("interest_income", "moneyin"),
        ("owner_contribution", "moneyin"),
    ],
)
def test_the_kind_of_a_booking_decides_about_its_form(writer, zoho, kind, form):
    stored = next(iter(zoho.of("muster").table("books", "banktransactions").values()))
    stored |= {"transaction_type": kind, "customer_id": "K001", "tax_id": "S18", "is_inclusive_tax": False}
    stored["from_account_tags"] = [{"tag_id": "T1", "tag_option_id": "O1", "tag_name": "Region"}]
    old = writer.client.get(f"banktransactions/{stored['transaction_id']}")["banktransaction"]
    assert form_for(MODULES["banktransactions"], old).key == form
    made = change(writer, form, old, description="Neu")
    body = made.request.body
    assert body["transaction_type"] == kind and body["customer_id"] == "K001" and body["is_inclusive_tax"] is False
    assert body["from_account_tags"] == [{"tag_id": "T1", "tag_option_id": "O1"}] and "payment_mode" not in body
    assert not book(writer, made).differences


@pytest.mark.parametrize(
    "record, message",
    [
        ({"transaction_type": "expense"}, "Ausgabe bitte in der Liste Ausgaben öffnen"),
        ({"transaction_type": "customer_payment"}, "in der Liste Zahlungseingänge"),
        ({"transaction_type": "sales_return"}, "Rückgabe bitte in Zoho selbst"),
        ({}, "Diese Buchung bitte in Zoho selbst"),
        ({"transaction_type": "transfer_fund", "status": "uncategorized"}, "noch keine Buchung"),
        ({"transaction_type": "deposit", "line_items": [{}, {}]}, "mehrere Zeilen"),
    ],
)
def test_bookings_without_a_form_say_where_to_go(muster, record, message):
    module, record = MODULES["banktransactions"], {"transaction_id": "1", **record}
    with pytest.raises(InputError, match=message):
        form_for(module, record)
    with pytest.raises(InputError, match=message):
        delete_plan(module, record, muster.company)
    with pytest.raises(InputError, match=message):
        build(FORMS["transfer"], {}, [], muster.masters, muster.company, record)


# --- expenses in Zoho Expense ---


def test_an_expense_keeps_what_its_form_does_not_show(writer, zoho):
    books = zoho.of("muster")
    stored = next(r for r in books.table("expense", "expenses").values() if r["reference_number"] == "B-7")
    stored |= {"is_reimbursable": False, "is_billable": True, "customer_id": "K001", "project_id": "PR1"}
    stored |= {"paid_through_account_id": "A1003", "attendees": [{"attendee_id": "AT1", "name": "Erika Beispiel"}]}
    stored["custom_fields"].append({"customfield_id": "CF2", "label": "Fahrzeug", "value": "Bus"})
    stored["line_items"][0]["tags"] = [{"tag_id": "T1", "tag_option_id": "O1"}]
    old = first(writer, "ze_expenses", reference_number="B-7")

    def more(rows, _):
        return [rows[0], {**rows[0], "_line": {}, "amount": Decimal(500), "description": "Nachtrag"}]

    made = change(writer, "ze_expense", old, more, control_number="4712")
    body = made.request.body
    assert (body["is_reimbursable"], body["is_billable"], body["paid_through_account_id"]) == (False, True, "A1003")
    assert body["attendees"] == [{"attendee_id": "AT1"}] and "reference_number" not in body
    assert {f["customfield_id"]: f["value"] for f in body["custom_fields"]} == {"CF1": "4712", "CF2": "Bus"}
    assert body["line_items"][0]["line_item_id"] == old["line_items"][0]["line_item_id"]
    assert body["line_items"][0]["tags"] and "line_item_id" not in body["line_items"][1]
    assert dict(made.preview)["Kontrollnummer bisher"] == "996" and not any("ganzen" in n for n in made.notes)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences, outcome.differences
    assert outcome.record["total"] == old["total"] + 500 and outcome.record["customer_id"] == "K001"
    assert len(zoho.writes()) == 1


def test_a_new_reference_of_an_expense_is_sent_and_checked(writer):
    old = first(writer, "ze_expenses", reference_number="B-7")
    made = change(writer, "ze_expense", old, reference_number="T-9", control_number="")
    assert made.request.body["reference_number"] == "T-9"
    outcome = book(writer, made)
    assert not outcome.differences and outcome.record["reference_number"] == "T-9"
    assert [f["value"] for f in outcome.record["custom_fields"]] == [""]


def test_a_submitted_expense_is_left_alone(writer, zoho):
    old = first(writer, "ze_expenses", reference_number="B-1")
    with pytest.raises(InputError, match="Die Auslage ist erstattet"):
        form_for(MODULES["ze_expenses"], old)
    with pytest.raises(InputError, match="Die Auslage ist erstattet"):
        change(writer, "ze_expense", old)
    assert form_for(MODULES["ze_expenses"], old, copy=True).key == "ze_expense"
    with pytest.raises(InputError, match="Kilometern"):
        form_for(MODULES["ze_expenses"], {"mileage_type": "odometer"}, copy=True)


def test_an_expense_without_a_report_can_stay_there(writer, zoho):
    stored = next(r for r in zoho.of("muster").table("expense", "expenses").values() if r["reference_number"] == "B-7")
    stored |= {"report_id": "", "report_name": "", "status": "unreported"}
    old = first(writer, "ze_expenses", reference_number="B-7")
    made = change(writer, "ze_expense", old, date="01.02.2026")
    assert "report_id" not in made.request.body
    assert not book(writer, made).differences
    with pytest.raises(InputError, match="liegt nicht im Bericht"):
        change(writer, "ze_expense", old, report="ER-00002", date="01.02.2026")
    assert "ER-00002" in dict(change(writer, "ze_expense", old, report="ER-00002").preview)["Bericht (Entwurf)"]


def test_a_copy_is_a_new_record_with_todays_date(writer):
    old = first(writer, "bills", bill_number="HI/4111")
    values, lines = load(FORMS["bill"], old, writer.masters, copy=True)
    assert "bill_number" not in values and values["date"].isoformat() == "2026-06-15" and "_line" not in lines[0]
    values["bill_number"] = "HI/neu"
    made = build(FORMS["bill"], values, lines, writer.masters, writer.company)
    assert made.request.method == "POST" and "line_item_id" not in made.request.body["line_items"][0]


# --- quotes ---


def quote(session, zoho, number="AN-2026-003", **changes) -> dict:
    """A quote as Zoho sends it, after these changes on its side."""
    found = next(r for r in zoho.of("muster").table("books", "estimates").values() if r["estimate_number"] == number)
    found.update(changes)
    return first(session, "estimates", estimate_number=number)


def test_a_quote_is_a_draft_counted_by_zoho(writer, zoho):
    made = plan(writer, "estimate", *CASES["estimate"])
    assert "Das Angebot wird als Entwurf angelegt und nicht verschickt." in made.notes
    assert made.request.params == {} and "estimate_number" not in made.request.body
    assert dict(made.preview)["Gesamt"] == "1.942,19 USD" and dict(made.preview)["Projekt"] == "Leuchtturm"
    new = book(writer, made).record
    assert new["estimate_number"].startswith("AN-AUTO") and new["status"] == "draft"
    assert new["project"]["project_id"] == "PR1" and new["expiry_date"] == "2026-06-30"


@pytest.mark.parametrize("form, key", [("estimate", "estimate_number"), ("invoice", "invoice_number")])
def test_a_number_of_ones_own_is_announced(writer, zoho, form, key):
    values, lines = CASES[form]
    assert plan(writer, form, values, lines).request.params == {}
    made = plan(writer, form, {**values, key: "KV 7"}, lines)
    assert made.request.params == {"ignore_auto_number_generation": "true"}
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.record[key] == "KV 7" and not outcome.differences
    # the same number once more is noticed, for a customer with the same number written another way as well
    again = plan(writer, form, {**values, key: "kv-7", "date": "2.6.26"}, lines)
    assert ["KV 7" in text for text in writer.gate.review(again).duplicates] == [True]
    # a change that leaves the number alone announces nothing
    head, rows = load(FORMS[form], outcome.record, writer.masters)
    head["notes"] = "Neu"
    assert build(FORMS[form], head, rows, writer.masters, writer.company, outcome.record).request.params == {}


def test_a_line_without_an_account_goes_to_the_sales(writer, zoho):
    values, lines = CASES["invoice"]
    outcome = book(writer, plan(writer, "invoice", values, [{**line, "account": ""} for line in lines]))
    assert outcome.status == BOOKED and not outcome.differences
    assert {line["account_id"] for line in outcome.record["line_items"]} == {"A4000"}


def test_terms_left_empty_are_the_default_of_zoho(writer, zoho):
    values, lines = CASES["estimate"]
    assert dict(plan(writer, "estimate", values, lines).preview)["Bedingungen"] == "Festpreis"
    made = plan(writer, "estimate", {k: v for k, v in values.items() if k != "terms"}, lines)
    assert "terms" not in made.request.body and "setzt seine Vorgabe ein" in dict(made.preview)["Bedingungen"]
    # a change that empties them sends them empty
    values, lines = load(FORMS["estimate"], quote(writer, zoho), writer.masters)
    made = build(FORMS["estimate"], {**values, "terms": ""}, lines, writer.masters, writer.company, quote(writer, zoho))
    assert made.request.body["terms"] == "" and "Vorgabe" not in str(made.preview)


def test_a_quote_without_an_end(writer, zoho):
    values, lines = CASES["estimate"]
    made = plan(writer, "estimate", {k: v for k, v in values.items() if k != "expiry_date"}, lines)
    assert "expiry_date" not in made.request.body and book(writer, made).record["expiry_date"] == ""
    old = quote(writer, zoho, "AN-2026-006")
    values, lines = load(FORMS["estimate"], old, writer.masters)
    del values["expiry_date"], values["project"]
    made = build(FORMS["estimate"], values, lines, writer.masters, writer.company, old)
    assert (made.request.body["expiry_date"], made.request.body["project_id"]) == ("", "")
    outcome = book(writer, made)
    assert not outcome.differences and outcome.record["expiry_date"] == "" and outcome.record["project"] == {}


def test_a_change_of_a_quote_the_customer_has(writer, zoho):
    for number, known in (
        ("AN-2026-006", ["Der Kunde kennt vielleicht den bisherigen Stand: versendet"]),
        ("AN-2026-007", []),
    ):
        old = quote(writer, zoho, number)
        values, lines = load(FORMS["estimate"], old, writer.masters)
        values["notes"] = "Neu"
        made = build(FORMS["estimate"], values, lines, writer.masters, writer.company, old)
        assert [n for n in made.notes if "Kunde kennt" in n] == known
        assert made.request.params == {}  # the number stays, so nothing is announced


def test_a_discount_stays_and_leaves_the_total_to_zoho(writer, zoho):
    old = quote(writer, zoho, discount="10.00%", is_discount_before_tax=True, shipping_charge=0, adjustment=25.0)
    old["line_items"][0]["discount"] = "5.00%"
    values, lines = load(FORMS["estimate"], old, writer.masters)
    values["notes"] = "Neu"
    made = build(FORMS["estimate"], values, lines, writer.masters, writer.company, old)
    shown = dict(made.preview)
    assert (shown["Rabatt"], shown["Anpassung"], shown["Rabatt in Zeile 1"]) == ("10.00%", "25,00", "5.00%")
    assert shown["Summe der Zeilen"] == "3.230,00 USD" and "Gesamt" not in shown and "Versandkosten" not in shown
    assert "Die Endsumme rechnet Zoho, hier fehlt noch: Rabatt, Anpassung, Rabatt in Zeile 1" in made.notes
    assert made.request.body["discount"] == "10.00%" and "total" not in made.expect
    assert made.request.body["line_items"][0]["discount"] == "5.00%"


def test_a_copy_of_a_quote(writer, zoho):
    values, lines = load(FORMS["estimate"], quote(writer, zoho), writer.masters, copy=True)
    assert not {"estimate_number", "expiry_date", "reference_number"} & set(values)
    assert values["date"].isoformat() == "2026-06-15" and values["project"].label == "Leuchtturm"
    outcome = book(writer, build(FORMS["estimate"], values, lines, writer.masters, writer.company))
    assert outcome.status == BOOKED and outcome.record["status"] == "draft"
    assert outcome.record["line_items"][0]["tags"][0]["tag_name"] == "Bereich"


# --- a quote becomes an invoice ---


def as_invoice(session, record):
    """The filled form, and what makes a plan of it."""
    earlier = session.masters.last("invoice", record["customer_id"], 2)
    values, lines = from_estimate(record, earlier, session.masters)
    return values, lines, lambda: build(FORMS["invoice"], values, lines, session.masters, session.company)


def test_an_invoice_from_a_quote(writer, zoho):
    old = quote(writer, zoho)
    last = writer.masters.last("invoice", "K001")[0]
    values, lines, make = as_invoice(writer, old)
    assert values["date"].isoformat() == "2026-06-15" and values["exchange_rate"] == 2500
    assert values["reference_number"] == "Anfrage 303" and values["subject_content"] == "Umbau der Lagerverwaltung"
    assert (values["notes"], values["terms"]) == (last["notes"], last["terms"])  # those of an invoice
    assert not {"invoice_number", "due_date"} & set(values) and lines[1]["project"].label == "Leuchtturm"

    made = make()
    body = made.request.body
    assert made.request.path == "invoices" and body["invoiced_estimate_id"] == old["estimate_id"]
    assert "estimate_id" not in body and all("line_item_id" not in line for line in body["line_items"])
    assert body["template_id"] == "V1"  # that of the invoices, not that of the quote
    shown = dict(made.preview)
    assert shown["Angebot"] == "AN-2026-003, 3.230,00 USD, angenommen" and shown["Bestellnummer"] == "BE-4711"
    assert not [n for n in made.notes if "AN-2026-003" in n]
    assert not [n for n in made.notes if n.startswith("Steht noch") and ("Betreff" in n or "Zeile" in n)]

    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences and "stimmt überein" in outcome.check
    assert outcome.record["total"] == old["total"] and outcome.record["status"] == "draft"
    assert outcome.record["line_items"][0]["tags"][0]["tag_name"] == "Bereich"
    assert quote(writer, zoho)["status"] == "invoiced" and len(zoho.writes()) == 1
    with pytest.raises(InputError, match="AN-2026-003 ist schon abgerechnet"):
        as_invoice(writer, quote(writer, zoho))


def test_a_first_invoice_takes_the_texts_of_the_quote(writer, zoho):
    old = quote(writer, zoho, "AN-2026-005", reference_number="")
    values, lines = from_estimate(old, [], writer.masters)
    assert values["terms"] == old["terms"] and values["reference_number"] == "AN-2026-005"
    made = build(FORMS["invoice"], values, lines, writer.masters, writer.company)
    assert "Steht noch wie in AN-2026-005: Notiz, Bedingungen" in made.notes
    values["notes"] = "Danke"
    made = build(FORMS["invoice"], values, lines, writer.masters, writer.company)
    assert "Steht noch wie in AN-2026-005: Bedingungen" in made.notes
    outcome = book(writer, made)
    assert not outcome.differences and outcome.record["tax_total"] == old["tax_total"] > 0


def test_what_differs_from_the_quote_is_named(writer, zoho):
    fields = [{"customfield_id": "EF1", "label": "Gewerk", "value": "Lager"}]
    old = quote(writer, zoho, status="sent", custom_fields=fields)
    values, lines, make = as_invoice(writer, old)
    assert "Angebot AN-2026-003 ist nicht als angenommen markiert, sein Status: versendet" in make().notes
    assert "Nicht übernommen: Gewerk" in make().notes
    lines[0]["quantity"] = Decimal(12)
    changed = "Die Positionen weichen von Angebot AN-2026-003 über 3.230,00 USD ab"
    made = make()
    assert changed in made.notes and made.expect["total"] == 1790
    outcome = book(writer, made)  # part of a quote still settles the whole quote
    assert outcome.status == BOOKED and not outcome.differences
    values["customer"] = writer.masters.find("customers", "Kilima")
    with pytest.raises(InputError, match="gehört zu Nordlicht Beratung GmbH, der Kunde muss bleiben"):
        make()


def test_a_discount_of_the_quote_reaches_the_invoice(writer, zoho):
    old = quote(writer, zoho, discount=130.0, discount_type="entity_level", shipping_charge=40.0, total=3140.0)
    values, lines, make = as_invoice(writer, old)
    made = make()
    assert (made.request.body["discount"], made.request.body["shipping_charge"]) == (130.0, 40.0)
    assert made.expect["total"] == 3140  # the lines are as offered, so the total has to be too
    outcome = book(writer, made)
    assert not outcome.differences and outcome.record["total"] == 3140
    # with other lines nobody but Zoho knows the total
    old = quote(writer, zoho, status="accepted")
    values, lines, make = as_invoice(writer, old)
    lines.pop()
    assert "total" not in make().expect


def test_an_invoice_made_from_a_quote_keeps_its_link(writer, zoho):
    values, lines, make = as_invoice(writer, quote(writer, zoho))
    new = book(writer, make()).record
    values, lines = load(FORMS["invoice"], new, writer.masters)
    values["notes"] = "Neu"
    made = build(FORMS["invoice"], values, lines, writer.masters, writer.company, new)
    assert made.request.body["invoiced_estimate_id"] == new["invoiced_estimate_id"] and made.source is None
    assert not book(writer, made).differences


# --- a journal for the next month ---


def next_month(session, record, month=6):
    values, lines = for_month(record, Month(2026, month), session.masters, "de")
    return values, lines, lambda: build(FORMS["journal"], values, lines, session.masters, session.company)


def test_a_journal_for_the_next_month(writer, zoho):
    old = first(writer, "journals", reference_number="Löhne Mai 26")
    values, lines, make = next_month(writer, old)
    made = make()
    body = made.request.body
    assert made.request.method == "POST" and body["journal_date"] == "2026-06-30"  # both are the last of the month
    assert (body["reference_number"], body["notes"]) == ("Löhne Juni 26", "Löhne 06/2026")
    assert "Alle Beträge wie in Journal 8 vom 31.05.2026" in made.notes
    assert made.table[0][-1] == "Tags" and made.table[1][-1] == "Bereich: Beratung"
    assert body["line_items"][0]["tags"] == [{"tag_id": "T1", "tag_option_id": "T1A"}]
    assert all("line_id" not in line for line in body["line_items"])
    assert not writer.gate.review(made).duplicates
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences and "stimmt überein" in outcome.check
    assert outcome.record_id != old["journal_id"] and len(zoho.writes()) == 1
    # the same once more is noticed
    assert ["Löhne Juni 26" in text for text in writer.gate.review(next_month(writer, old)[2]()).duplicates] == [True]


def test_the_preview_names_what_to_check(writer):
    old = first(writer, "journals", reference_number="Löhne Mai 26")
    values, lines, make = next_month(writer, old)
    lines[0]["amount"] += 100
    lines[2]["amount"] += 100
    assert "Beträge wie in Journal 8 vom 31.05.2026: Zeile 2" in make().notes
    lines[1]["amount"] += 50
    lines[2]["amount"] += 50
    assert not [note for note in make().notes if "Beträge" in note]
    values["reference_number"] = old["reference_number"]
    assert "Referenz wie in Journal 8 vom 31.05.2026" in make().notes

    old = first(writer, "journals", reference_number="AfA 2026-05")
    values, lines, make = next_month(writer, old, month=7)
    assert values["reference_number"] == "AfA 2026-07" and lines[0]["description"] == "AfA Juli"
    assert values["notes"] == "Abschreibung Juli 2026, Anlagenliste vom 2026-05-12"
    notes = make().notes
    assert "Nennt noch einen anderen Monat: Notiz" in notes and "Juli 2026 hat noch nicht begonnen" in notes
    lines[1]["description"] = "AfA Mai 26"
    assert "Nennt noch einen anderen Monat: Notiz, Text in Zeile 2" in make().notes


def test_what_a_journal_leaves_behind(writer):
    old = first(writer, "journals", reference_number="Löhne Mai 26")
    usd = writer.masters.find("currencies", "USD")
    old |= {
        "currency_id": usd.id,
        "currency_code": "USD",
        "exchange_rate": 2000,
        "custom_fields": [{"customfield_id": "JF1", "label": "Prüfnummer", "value": "77"}],
    }
    old["line_items"][1] |= {"tax_id": "T18", "customer_id": "K011", "customer_name": "Savanne Bürobedarf Ltd"}
    values, lines, make = next_month(writer, old)
    made = make()
    assert values["exchange_rate"] == Decimal(2500)  # not that of last month
    assert "Nicht übernommen: Prüfnummer, Steuer in Zeile 2" in made.notes
    assert "custom_fields" not in made.request.body and "tax_id" not in made.request.body["line_items"][1]
    assert made.table[0][-1] == "Kontakt" and [row[-1] for row in made.table[1:]] == ["", "Savanne Bürobedarf Ltd", ""]
    assert [line.get("customer_id") for line in made.request.body["line_items"]] == [None, "K011", None]
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences


def test_shown_values_read_back_the_same(writer):
    for key, (values, lines) in CASES.items():
        out, rows = fill(writer, key, values, lines)
        for spec in FORMS[key].fields:
            if out.get(spec.key) is not None:
                again = read_field(spec, write_field(spec, out[spec.key]), writer.masters, out)
                assert again == out[spec.key], (key, spec.key)


# --- customers: tax numbers ---


def test_a_customer_gets_tax_numbers_in_its_own_fields(writer, zoho):
    made = plan(writer, "customer", *CASES["customer"])
    assert made.request.body["custom_fields"] == [
        {"customfield_id": "KF1", "value": "300200100"},
        {"customfield_id": "KF2", "value": "40654321B"},
        {"customfield_id": "KF3", "value": "XX 900 100 200"},
    ]
    assert not {"payment_terms", "bank_accounts"} & set(made.request.body)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences
    assert {f["label"]: f["value"] for f in outcome.record["custom_fields"]} == {
        "TIN No": "300200100",
        "VRN": "40654321B",
        "Tax Number": "XX 900 100 200",
    }


def test_a_change_of_a_customer_keeps_its_other_numbers_and_terms(writer):
    """Zoho replaces the custom fields, so all of them go back, also a VRN from abroad as it stands."""
    old = first(writer, "customers", contact_name="Uferwind AG")
    foreign = [("KF1", "TIN No", "0"), ("KF2", "VRN", "XX 123 456 789"), ("KF3", "Tax Number", "XX 99 ")]
    old["custom_fields"] = [{"customfield_id": i, "label": label, "value": value} for i, label, value in foreign]
    old |= {"payment_terms": 45, "payment_terms_label": "Net 45"}
    values, lines = load(FORMS["customer"], old, writer.masters)
    assert (values["tin"], values["vrn"], values["tax_number"]) == ("0", "XX 123 456 789", "XX 99 ")
    body = build(FORMS["customer"], values | {"city": "Neu"}, lines, writer.masters, writer.company, old).request.body
    assert {f["customfield_id"]: f["value"] for f in body["custom_fields"]} == {i: value for i, _, value in foreign}
    assert (body["payment_terms"], body["payment_terms_label"]) == (45, "Net 45")
    body = build(
        FORMS["customer"], values | {"tin": "300200100", "vrn": None}, lines, writer.masters, writer.company, old
    ).request.body
    assert {f["customfield_id"]: f["value"] for f in body["custom_fields"]} == {
        "KF1": "300200100",
        "KF2": "",
        "KF3": "XX 99 ",
    }


def test_missing_customer_fields_are_named_as_such(writer, zoho):
    for row in zoho.books[writer.company.org_id].table("books", "settings/fields").values():
        row["is_active"] = row["entity"] == "vendor"
    with pytest.raises(InputError, match="TIN gibt es bei dieser Firma in Zoho nicht .Kunden"):
        plan(writer, "customer", *CASES["customer"])
    plan(writer, "vendor", *CASES["vendor"])
    plan(writer, "customer", {"contact_name": "Ohne Nummern", "currency": "TZS"})


def test_a_company_with_only_a_tax_number_field(writer, zoho):
    for row in zoho.books[writer.company.org_id].table("books", "settings/fields").values():
        row["is_active"] = row["label"] == "Tax Number"
    for key, field_id in (("customer", "KF3"), ("vendor", "VF3")):
        typed = {"contact_name": "Neu", "currency": "TZS", "tax_number": "100-200-300"}
        assert plan(writer, key, typed).request.body["custom_fields"] == [
            {"customfield_id": field_id, "value": "100-200-300"}
        ]


@pytest.mark.parametrize(
    "label, name",
    [
        ("TIN No", "tin"),
        ("VRN", "vrn"),
        ("Tax Number", "tax_number"),
        ("Tax Number (TIN)", "tin"),
        ("Tax", None),
        ("Lieferanten Nr", None),
        ("Meeting", None),
    ],
)
def test_a_custom_field_is_known_by_the_words_of_its_label(label, name):
    assert own_name(label) == name


# --- vendors: tax numbers and payment terms ---


def test_a_vendor_gets_tax_numbers_and_payment_terms(writer):
    body = plan(writer, "vendor", *CASES["vendor"]).request.body
    assert body["custom_fields"] == [
        {"customfield_id": "VF1", "value": "100200300"},
        {"customfield_id": "VF2", "value": "40123456A"},
    ]
    assert (body["payment_terms"], body["payment_terms_label"]) == (14, "Net 14")
    assert dict(plan(writer, "vendor", *CASES["vendor"]).preview)["Zahlungsziel"] == "14"
    due = plan(writer, "vendor", {"contact_name": "Neu", "currency": "TZS", "payment_terms": "0"}).request.body
    assert (due["payment_terms"], due["payment_terms_label"]) == (0, "Due on Receipt")
    bare = plan(writer, "vendor", {"contact_name": "Neu", "currency": "TZS"}).request.body
    assert not {"payment_terms", "payment_terms_label", "custom_fields"} & set(bare)


@pytest.mark.parametrize(
    "field, text, message",
    [
        ("tin", "12345678", "9 Ziffern"),
        ("tin", "10020030A", "9 Ziffern"),
        ("vrn", "4012345", "8 Ziffern"),
        ("payment_terms", "-3", "ganze Tage"),
        ("payment_terms", "1,5", "ganze Tage"),
    ],
)
def test_wrong_vendor_input_is_refused(writer, field, text, message):
    with pytest.raises(InputError, match=message):
        plan(writer, "vendor", {"contact_name": "Neu", "currency": "TZS", field: text})


def test_a_company_without_the_field_says_so(writer, zoho):
    for row in zoho.books[writer.company.org_id].table("books", "settings/fields").values():
        row["is_active"] = False
    with pytest.raises(InputError, match="TIN gibt es"):
        plan(writer, "vendor", *CASES["vendor"])


def test_a_change_of_the_tin_keeps_the_other_fields(writer):
    made = book(writer, plan(writer, "vendor", *CASES["vendor"])).record
    made["custom_fields"].append({"customfield_id": "VF9", "label": "Lieferanten Nr", "value": "L-7"})
    values, lines = load(FORMS["vendor"], made, writer.masters)
    assert (values["tin"], values["vrn"], values["payment_terms"]) == ("100200300", "40123456A", 14)
    values["tin"], values["vrn"] = "100200301", None
    body = build(FORMS["vendor"], values, lines, writer.masters, writer.company, made).request.body
    assert {f["customfield_id"]: f["value"] for f in body["custom_fields"]} == {
        "VF1": "100200301",
        "VF2": "",
        "VF9": "L-7",
    }
    assert body["payment_terms_label"] == "Net 14"
    values["payment_terms"] = None
    body = build(FORMS["vendor"], values, lines, writer.masters, writer.company, made).request.body
    assert (body["payment_terms"], body["payment_terms_label"]) == (0, "Due on Receipt")


def test_a_change_that_changes_nothing_is_not_booked(writer):
    for module in ("vendors", "invoices", "journals"):
        old = first(writer, module)
        form = form_for(MODULES[module], old)
        with pytest.raises(InputError, match="nichts geändert"):
            build(form, *load(form, old, writer.masters), writer.masters, writer.company, old)


def test_payment_terms_the_form_cannot_show_stay(writer):
    old = first(writer, "vendors", contact_name="Savanne Bürobedarf Ltd")
    old |= {"payment_terms": -2, "payment_terms_label": "Due end of the month"}
    values, lines = load(FORMS["vendor"], old, writer.masters)
    assert "payment_terms" not in values
    values["notes"] = "Neu"
    body = build(FORMS["vendor"], values, lines, writer.masters, writer.company, old).request.body
    assert (body["payment_terms"], body["payment_terms_label"]) == (-2, "Due end of the month")


def test_a_wrong_tax_number_on_read_back_is_noticed(writer):
    made = plan(writer, "vendor", *CASES["vendor"])
    found = [{"customfield_id": "VF1", "value": "999999999"}, {"customfield_id": "VF2", "value": "40123456A"}]
    assert "100200300 erwartet" in made.expect["custom_fields"](found)
    assert "leer" in made.expect["custom_fields"]([])


def test_bank_details_are_left_to_zoho(writer):
    old = first(writer, "vendors", contact_name="Savanne Bürobedarf Ltd")
    old["bank_accounts"] = [{"bank_account_id": "B1", "bank_name": "Musterbank", "account_number": "XXXX5678"}]
    values, lines = load(FORMS["vendor"], old, writer.masters)
    made = build(FORMS["vendor"], values | {"city": "Mwanza"}, lines, writer.masters, writer.company, old)
    assert made.request.path == f"contacts/{old['contact_id']}" and made.then is None
    assert "Musterbank" not in str((made.request.body, made.preview))


def test_a_copied_vendor_has_no_numbers_of_the_old_one(writer):
    record = book(writer, plan(writer, "vendor", *CASES["vendor"])).record
    values, _ = load(FORMS["vendor"], record, writer.masters, copy=True)
    assert not {"tin", "vrn"} & set(values)
