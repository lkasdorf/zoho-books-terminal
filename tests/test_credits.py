"""Credit notes for customers and credits from vendors: entered, set off against documents, taken back and mailed."""

from datetime import date
from decimal import Decimal

import pytest

from test_forms import plan
from test_writes import book, record_of
from zohoterm.api import ApiError
from zohoterm.demo.server import Fault
from zohoterm.forms import (
    CREDIT_FORMS,
    FORMS,
    OFFSETS,
    build,
    credit_for,
    delete_plan,
    load,
    set_off_plan,
    set_off_rows,
    spread,
    status_plan,
    undo_plan,
)
from zohoterm.mail import CREDIT_MAIL, HISTORY, draft_in, fetch_draft, letter_plan, start
from zohoterm.masters import Choice
from zohoterm.modules import MODULES
from zohoterm.reports import run
from zohoterm.session import Query, load_page, load_record
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

NOTES, TAKEN = MODULES["creditnotes"], MODULES["vendorcredits"]
GIVEN = {"customer": "Kilima", "date": "12.6.26", "tax_mode": "netto"}
HOURS = {"item": "Beratung", "quantity": "2", "rate": "1000", "account": "4000"}
WORD = {"notes": "Neu"}  # a change, as the same once more is not booked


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


def credit(session, module=NOTES, **wanted):
    """The credit as the screens load it, by the row of its list."""
    rows = load_page(session, module, Query()).rows
    return load_record(session, module, next(r for r in rows if all(r[k] == v for k, v in wanted.items())))


def document(session, path, number):
    module = MODULES[path]
    return record_of(session, path, **{module.name_field: number})


def lines_for(session, module, *lines, party):
    """Lines of the box that sets a credit off, as typed."""
    offset, out = OFFSETS[module.key], []
    for number, amount in lines:
        found = session.masters.find(offset.form.lines[0].lookup, number, {offset.party: Choice(party, "")})
        out.append({offset.doc: found, "amount_applied": Decimal(amount) if amount else None})
    return out


def set_off(session, record, *lines, module=NOTES):
    party = str(record[f"{OFFSETS[module.key].party}_id"])
    return set_off_plan(module, record, lines_for(session, module, *lines, party=party), session.company)


# --- entering ---


def test_a_credit_note_starts_as_a_draft_and_counts_once_opened(writer, zoho):
    made = plan(writer, "creditnote", GIVEN, [HOURS])
    assert made.request.body["is_draft"] is True and any("als Entwurf" in n for n in made.notes)
    outcome = book(writer, made)
    assert outcome.differences == [] and outcome.record["status"] == "draft" and outcome.next_plan is None

    before = zoho.of("muster")._balances("", "9")["A1200"]
    (opening,) = [a for a in NOTES.actions if a.fits(outcome.record)]
    opened = book(writer, status_plan(NOTES, opening, outcome.record, writer.company))
    assert opened.differences == [] and opened.record["status"] == "open"
    assert zoho.of("muster")._balances("", "9")["A1200"] == before - 2000


def test_a_vendor_credit_is_booked_at_once(writer, zoho):
    head = {"vendor": "Baobab", "date": "1.6.26", "tax_mode": "brutto"}
    made = plan(
        writer, "vendorcredit", head, [{"account": "2030", "description": "Ausfall", "rate": "11800", "tax": "VAT"}]
    )
    assert "is_draft" not in made.request.body and any("sofort gebucht" in n for n in made.notes)
    before = zoho.of("muster")._balances("", "9")
    outcome = book(writer, made)
    after = zoho.of("muster")._balances("", "9")
    assert outcome.differences == [] and outcome.record["status"] == "open"
    changed = {k: after[k] - before[k] for k in after if after[k] != before[k]}
    assert changed == {"A3000": 11800, "A2030": -10000, "A3020": -1800}


@pytest.mark.parametrize("key, name", [("creditnote", "creditnote_number"), ("vendorcredit", "vendor_credit_number")])
def test_a_number_of_ones_own_is_announced(writer, key, name):
    head = GIVEN if key == "creditnote" else {"vendor": "Baobab", "date": "1.6.26"}
    line = HOURS if key == "creditnote" else {"account": "2030", "description": "Ausfall", "rate": "500"}
    assert plan(writer, key, head, [line]).request.params == {}
    own = plan(writer, key, {**head, name: "G 77"}, [line])
    assert own.request.params == {"ignore_auto_number_generation": "true"}
    outcome = book(writer, own)
    assert outcome.differences == [] and outcome.record[name] == "G 77"
    # the same number of the same contact, or the same sum on the same day, is found
    again = plan(writer, key, {**head, name: "g77"}, [line])
    assert len(writer.gate.review(again).duplicates) == 1
    other = plan(writer, key, {**head, "date": "2.6.26"}, [line])
    assert writer.gate.review(other).duplicates == []


def test_only_credits_of_the_same_vendor_are_duplicates(writer):
    """The list of vendor credits takes no vendor, so those of all vendors come back."""
    head = {"vendor": "Baobab", "date": "1.6.26"}
    line = {"account": "2030", "description": "Ausfall", "rate": "500"}
    book(writer, plan(writer, "vendorcredit", head, [line]))
    assert writer.gate.review(plan(writer, "vendorcredit", {**head, "vendor": "Savanne"}, [line])).duplicates == []
    assert len(writer.gate.review(plan(writer, "vendorcredit", head, [line])).duplicates) == 1


def test_what_cannot_be_a_credit(writer):
    with pytest.raises(InputError, match="größer als null"):
        plan(writer, "creditnote", GIVEN, [{**HOURS, "rate": "0"}])
    with pytest.raises(InputError, match="brutto oder netto"):
        plan(writer, "creditnote", {**GIVEN, "tax_mode": ""}, [{**HOURS, "tax": "VAT"}])
    taken = {"vendor": "Baobab", "date": "1.6.26"}
    with pytest.raises(InputError, match="größer als null"):
        plan(writer, "vendorcredit", taken, [{"account": "2030", "description": "Ausfall", "rate": "-5"}])
    with pytest.raises(InputError, match="braucht einen Text"):  # the real Zoho refuses it (code 12020)
        plan(writer, "vendorcredit", taken, [{"account": "2030", "rate": "5"}])


def test_the_total_may_differ_by_the_rounding_of_the_lines_only(writer, zoho):
    lines = [{**HOURS, "rate": "3,33", "quantity": "1", "tax": "VAT"}] * 3
    made = plan(writer, "creditnote", GIVEN, lines)
    total = made.expect["total"]
    assert total(11.79) == "" and total(11.77) == "" and total("") and "gefunden" in total(11.70)
    assert book(writer, made).differences == []


# --- changing and copying ---


def test_a_change_keeps_what_the_form_does_not_show(writer, zoho):
    record = credit(writer, status="draft")
    assert "is_inclusive_tax" not in record and record["is_emailed"] is False
    values, lines = load(FORMS["creditnote"], record, writer.masters)
    values["notes"] = "Neue Notiz"
    body = (made := build(FORMS["creditnote"], values, lines, writer.masters, writer.company, record)).request.body
    assert body["template_id"] == "V3" and body["is_draft"] is True and made.request.params == {}
    (line,) = body["line_items"]
    assert line["tags"] and line["project_id"] == "PR1" and line["unit"] == "h" and line["line_item_id"]
    outcome = book(writer, made)
    assert outcome.differences == [] and outcome.record["notes"] == "Neue Notiz" and outcome.record["status"] == "draft"


def test_an_open_credit_stays_open_when_it_is_changed(writer):
    record = credit(writer, creditnote_number="GS-2026-003")
    values, lines = load(FORMS["creditnote"], record, writer.masters)
    made = build(FORMS["creditnote"], {**values, **WORD}, lines, writer.masters, writer.company, record)
    assert "is_draft" not in made.request.body
    assert book(writer, made).record["status"] == "open"


def test_with_tax_the_kind_of_prices_is_asked_as_zoho_does_not_name_it(writer):
    book(writer, plan(writer, "creditnote", {**GIVEN, "tax_mode": "brutto"}, [{**HOURS, "tax": "VAT"}]))
    record = credit(writer, NOTES, creditnote_number="GS-AUTO-006")
    values, lines = load(FORMS["creditnote"], record, writer.masters)
    with pytest.raises(InputError, match="brutto oder netto"):
        build(FORMS["creditnote"], values, lines, writer.masters, writer.company, record)


@pytest.mark.parametrize("module", [NOTES, TAKEN])
def test_a_copy_has_no_number_and_no_reference(writer, module):
    record = credit(writer, module, status="closed")
    values, lines = load(FORMS[module.form], record, writer.masters, copy=True)
    made = build(FORMS[module.form], values, lines, writer.masters, writer.company)
    body = made.request.body
    assert module.name_field not in body and body["reference_number"] == "" and "line_item_id" not in str(body)
    assert book(writer, made).record["balance"] == record["total"]


@pytest.mark.parametrize("stamp", ["updated_time", "last_modified_time"])
def test_a_credit_changed_by_somebody_else_is_not_overwritten(writer, zoho, stamp):
    module, number = (NOTES, "creditnotes") if stamp == "updated_time" else (TAKEN, "vendorcredits")
    record = credit(writer, module, status="open")
    values, lines = load(FORMS[module.form], record, writer.masters)
    made = build(FORMS[module.form], {**values, **WORD}, lines, writer.masters, writer.company, record)
    books = zoho.of("muster")
    books.table("books", number)[record[module.id_field]]["last_modified_time"] = books._stamp()
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, made)
    assert zoho.writes() == []


# --- a credit for an invoice or a bill ---


def test_a_credit_for_an_open_invoice_is_set_off_right_after(writer, zoho):
    invoice = document(writer, "invoices", "RE-2026-013")
    values, lines = credit_for(MODULES["invoices"], invoice, writer.masters)
    lines = lines[:1]
    lines[0]["quantity"] = Decimal(4)
    made = build(FORMS["creditnote"], values, lines, writer.masters, writer.company)
    body = made.request.body
    assert "is_draft" not in body and body["reference_number"] == "RE-2026-013" and body["exchange_rate"] == 2500
    assert body["line_items"][0]["tags"] and "line_item_id" not in body["line_items"][0]
    assert body["notes"] == "" and any("zweiter Schritt" in n for n in made.notes)
    outcome = book(writer, made)
    assert outcome.differences == [] and outcome.record["status"] == "open"

    second = made.then(outcome.record)
    assert second.request.path == f"creditnotes/{outcome.record_id}/invoices"
    assert second.request.body == {"invoices": [{"invoice_id": invoice["invoice_id"], "amount_applied": 480}]}
    applied = book(writer, second)
    assert applied.status == BOOKED and applied.differences == [] and applied.record["status"] == "closed"
    now = document(writer, "invoices", "RE-2026-013")
    assert now["balance"] == invoice["balance"] - 480 and now["status"] == "partially_paid"


def test_a_credit_for_a_paid_document_stays_as_a_credit(writer):
    bill = document(writer, "bills", "BN/4101")
    values, lines = credit_for(MODULES["bills"], bill, writer.masters)
    made = build(FORMS["vendorcredit"], values, lines, writer.masters, writer.company)
    assert made.then is None and any("schon bezahlt" in n for n in made.notes)
    outcome = book(writer, made)
    assert outcome.differences == [] and outcome.record["total"] == bill["total"] == outcome.record["balance"]


def test_a_credit_stays_with_the_contact_and_the_currency(writer):
    masters = writer.masters
    invoice = document(writer, "invoices", "RE-2026-013")
    values, lines = credit_for(MODULES["invoices"], invoice, masters)
    form = FORMS[CREDIT_FORMS["invoices"]]
    with pytest.raises(InputError, match="Kontakt muss bleiben"):
        build(form, {**values, "customer": masters.find("customers", "Kilima")}, lines, masters, writer.company)
    with pytest.raises(InputError, match="Währung muss bleiben"):
        build(form, {**values, "currency": masters.find("currencies", "EUR")}, lines, masters, writer.company)
    lines[0]["quantity"] = Decimal(500)
    assert any("höher als" in n for n in build(form, values, lines, masters, writer.company).notes)
    with pytest.raises(InputError, match="ist nicht gültig"):
        credit_for(MODULES["invoices"], document(writer, "invoices", "RE-2026-014"), masters)


def test_what_a_credit_leaves_out_of_an_invoice_is_named(writer, zoho):
    books = zoho.of("muster").table("books", "invoices")
    next(r for r in books.values() if r["invoice_number"] == "RE-2026-013").update(discount=5.0, shipping_charge=12.0)
    values, lines = credit_for(MODULES["invoices"], document(writer, "invoices", "RE-2026-013"), writer.masters)
    made = build(FORMS["creditnote"], values, lines, writer.masters, writer.company)
    assert "discount" not in made.request.body
    assert any(n.startswith("Nicht übernommen: Rabatt, Versandkosten") for n in made.notes), made.notes


# --- setting off ---


def test_a_credit_goes_to_two_invoices(writer, zoho):
    books = zoho.of("muster")
    record = credit(writer, creditnote_number="GS-2026-004")
    made = set_off(writer, record, ("RE-2026-010", "30"), ("RE-2026-013", None))
    assert [row[2] for row in made.table[1:]] == ["30,00", "60,00"] and ("Bleibt offen", "0,00 USD") in made.preview
    unused = books.owed(books.table("books", "contacts")["K001"])["unused_credits_receivable_amount"]
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.differences == [] and outcome.record["status"] == "closed"
    assert [r["amount"] for r in outcome.record["invoices"]] == [30, 60]
    assert books.owed(books.table("books", "contacts")["K001"])["unused_credits_receivable_amount"] == unused - 90


def test_a_vendor_credit_pays_part_of_a_bill(writer):
    record = credit(writer, TAKEN, vendor_credit_number="LG-2026-003")
    before = document(writer, "bills", "HI/4111")
    outcome = book(writer, set_off(writer, record, ("HI/4111", "50000"), module=TAKEN))
    assert outcome.differences == [] and (outcome.record["status"], outcome.record["balance"]) == ("open", 40000)
    after = document(writer, "bills", "HI/4111")
    assert after["balance"] == before["balance"] - 50000 and after["status"] == "partially_paid"
    # the second part is told apart from the first
    again = book(writer, set_off(writer, outcome.record, ("HI/4111", ""), module=TAKEN))
    assert again.differences == [] and again.record["status"] == "closed"


def test_what_cannot_be_set_off(writer):
    record = credit(writer, creditnote_number="GS-2026-004")
    for lines, problem in (
        ([], "Mindestens eine Rechnung"),
        ([("RE-2026-010", "91")], "offen sind nur 90,00"),
        ([("RE-2026-010", "99999")], "ist mehr als offen"),
        ([("RE-2026-010", "5"), ("RE-2026-010", "6")], "doppelt"),
        ([("RE-2026-010", "90"), ("RE-2026-013", "")], "schon aufgebraucht"),
    ):
        with pytest.raises(InputError, match=problem):
            set_off(writer, record, *lines)
    line = lines_for(writer, NOTES, ("RE-2026-011", ""), party="K002")
    with pytest.raises(InputError, match="Rechnung in TZS, Gutschrift in USD"):
        set_off_plan(NOTES, record, line, writer.company)
    for status, problem in (("draft", "Zuerst mit F9 öffnen"), ("closed", "nichts mehr"), ("void", "nichts mehr")):
        with pytest.raises(InputError, match=problem):
            set_off(writer, credit(writer, status=status))


def test_amounts_left_out_are_filled_from_the_top():
    def line(balance, amount=None):
        return {"bill": Choice("1", "", {"balance": balance}), "amount_applied": amount and Decimal(amount)}

    def amounts(free, *lines):
        return [ln["amount_applied"] for ln in spread(list(lines), "bill", Decimal(free))]

    assert amounts(100, line(30), line(80), line(5)) == [30, 70, None]
    assert amounts(100, line(30), line(80, "90")) == [10, 90]
    assert amounts(10, line(30, "50"), line(5)) == [50, None]
    assert spread([{"bill": None}], "bill", Decimal(5)) == [{"bill": None}]


def test_an_amount_that_did_not_arrive_is_noticed(writer, zoho, monkeypatch):
    books = zoho.of("muster")
    record = credit(writer, creditnote_number="GS-2026-004")
    made = set_off(writer, record, ("RE-2026-010", "30"))
    monkeypatch.setattr(books, "set_off", lambda *_: None)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.check == "weicht ab"
    assert "Offen: 60,00 erwartet, 90,00 gefunden" in outcome.differences
    assert any("nicht wie gewünscht verrechnet: RE-2026-010" in d for d in outcome.differences)


def test_a_lost_answer_is_not_repeated(writer, zoho):
    made = set_off(writer, credit(writer, creditnote_number="GS-2026-004"), ("RE-2026-010", "30"))
    zoho.faults.append(Fault("lost", "POST", "creditnotes"))
    outcome = book(writer, made)
    assert outcome.status == UNCLEAR and outcome.differences == [] and "stimmt überein" in outcome.check
    assert len(zoho.writes()) == 1


def test_zoho_refuses_more_than_there_is(writer, zoho):
    """Somebody else has used the credit since the form was opened, and the time of the change is not named."""
    record = credit(writer, creditnote_number="GS-2026-004")
    made = set_off(writer, {**record, "updated_time": ""}, ("RE-2026-010", "90"))
    books = zoho.of("muster")
    books.table("books", "creditnotes")[record["creditnote_id"]]["balance"] = 20.0
    outcome = book(writer, made)
    assert outcome.status == REFUSED and "more than the credits available" in outcome.message


# --- undoing ---


@pytest.mark.parametrize("module, doc, number", [(NOTES, "invoices", "RE-2026-006"), (TAKEN, "bills", "SB/4106")])
def test_undo_opens_both_sides_again(writer, zoho, module, doc, number):
    record = credit(writer, module, status="closed")
    (row,) = set_off_rows(module, record, writer.masters)
    made = undo_plan(module, record, row, writer.company)
    assert made.request.method == "DELETE" and number in str(made.preview)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and outcome.differences == [] and outcome.record["status"] == "open"
    assert outcome.record["balance"] == record["total"] == document(writer, doc, number)["balance"]
    assert set_off_rows(module, outcome.record, writer.masters) == []


def test_an_entry_without_its_id_is_left_to_zoho(writer):
    record = credit(writer, status="closed")
    with pytest.raises(InputError, match="bitte dort lösen"):
        undo_plan(NOTES, record, {"amount": 5}, writer.company)


@pytest.mark.parametrize("module, doc", [(NOTES, "invoices"), (TAKEN, "bills")])
def test_deleting_or_voiding_names_what_was_set_off(writer, module, doc):
    used, unused = credit(writer, module, status="closed"), credit(writer, module, status="open")
    void = next(a for a in module.actions if a.key == "void")
    for made in (delete_plan(module, used, writer.company), status_plan(module, void, used, writer.company)):
        assert any("schon verrechnet" in n for n in made.notes)
    for made in (delete_plan(module, unused, writer.company), status_plan(module, void, unused, writer.company)):
        assert not any("schon verrechnet" in n for n in made.notes)
    outcome = book(writer, delete_plan(module, used, writer.company))
    assert outcome.gone and outcome.status == BOOKED


def test_a_void_credit_note_becomes_a_draft_again(writer):
    record = credit(writer, status="void")
    (back,) = [a for a in NOTES.actions if a.fits(record)]
    assert book(writer, status_plan(NOTES, back, record, writer.company)).record["status"] == "draft"
    assert [a.key for a in TAKEN.actions if a.fits({"status": "void"})] == []  # not documented for these


# --- mail ---


def letter(session, change=None, **wanted):
    record = credit(session, **wanted)
    draft = fetch_draft(session.client, NOTES, record["creditnote_id"], CREDIT_MAIL)
    return letter_plan(CREDIT_MAIL, NOTES, record, draft, {**start(record, draft), **(change or {})}, session.company)


def test_the_mail_of_a_credit_note_comes_as_a_list():
    assert draft_in({"code": 0, "data": [{"subject": "x"}]}) == {"subject": "x"}
    assert draft_in({"data": {"subject": "y"}}) == {"subject": "y"} and draft_in({"subject": "z"}) == {"subject": "z"}


def test_a_mail_is_proven_by_the_list_of_those_sent(writer, zoho):
    made = letter(writer, creditnote_number="GS-2026-004")
    assert set(made.request.body) == {"to_mail_ids", "cc_mail_ids", "subject", "body"} and made.request.params == {}
    review = writer.gate.review(made)
    assert review.word.endswith("SENDEN") and made.notes == ()
    outcome = writer.gate.execute(made, review, review.word)
    assert outcome.status == BOOKED and outcome.check.startswith("in Zoho gefunden: Mail vom 15.06.2026 an rechnung@")
    assert [m["creditnote_number"] for m in zoho.of("muster").mails] == ["GS-2026-004"]
    # the next one knows about it, and still tells its own mail from the first
    again = letter(writer, {"subject": "Noch einmal"}, creditnote_number="GS-2026-004")
    assert any("schon einmal per Mail" in n for n in again.notes)
    assert "Noch einmal" in book(writer, again).check


def test_a_mail_that_zoho_does_not_list_is_said(writer, zoho, monkeypatch):
    monkeypatch.setattr(zoho.of("muster"), "send_credit", lambda *_: None)
    outcome = book(writer, letter(writer, creditnote_number="GS-2026-004"))
    assert outcome.status == BOOKED and "noch nicht verzeichnet" in outcome.check


def test_without_the_list_a_mail_still_goes_out(writer, zoho):
    zoho.faults.append(Fault("http_500", "GET", "emailhistory", times=9))
    made = letter(writer, creditnote_number="GS-2026-004")
    assert made.search is None and any("zeigt danach nur Zoho selbst" in n for n in made.notes)
    assert "nicht prüfbar" in book(writer, made).check


def test_which_credit_notes_are_mailed(writer):
    assert any("noch ein Entwurf" in n for n in letter(writer, status="draft").notes)
    with pytest.raises(InputError, match="stornierte Gutschrift"):
        letter(writer, status="void")
    record = credit(writer, status="open")
    with pytest.raises(InputError, match="keinen Mailtext"):
        letter_plan(CREDIT_MAIL, NOTES, record, {HISTORY: []}, {}, writer.company)
    with pytest.raises(ApiError):
        writer.client.get(f"vendorcredits/{credit(writer, TAKEN, status='open')['vendor_credit_id']}/email")


# --- what else sees them ---


@pytest.mark.parametrize(
    "report, contact, number",
    [("customeraccount", "K002", "GS-2026-003"), ("customeraccount", "K003", "GS-2026-001")]
    + [("vendoraccount", "K012", "LG-2026-004"), ("vendoraccount", "K011", "LG-2026-001")],
)
def test_the_account_overview_counts_the_credits(muster, report, contact, number):
    table = run(muster.client, report, date(2025, 1, 1), date(2026, 6, 15), contact, "Kontakt")
    assert any(number in map(str, row) for row in table.rows) and "stimmt" in table.checked, table.notes
