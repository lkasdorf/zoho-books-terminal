"""Tax rates: entered, changed, copied and deleted, and what documents do with one that Zoho has put by."""

from decimal import Decimal

import pytest
from textual.widgets import Input

from test_expense_reports import at, choose, confirm
from test_forms import CASES, book, fixed_day, plan  # noqa: F401, the day of the invented books
from test_projects import _fresh, changed, done
from test_ui import ui, writing  # noqa: F401
from zohoterm.demo.server import Fault
from zohoterm.forms import FORMS, TAX_MOVED, build, delete_plan, form_for, load
from zohoterm.modules import MODULES
from zohoterm.session import load_record
from zohoterm.ui.booking import FormScreen
from zohoterm.ui.dialogs import MenuDialog
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.values import InputError, show_percent
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

TAXES = MODULES["taxes"]
REDUCED = {"tax_name": "VAT reduced", "tax_percentage": "7,5", "tax_type": "einfach"}
GROUP = {"tax_id": "TG1", "tax_name": "VAT + Levy", "tax_percentage": 21.0, "tax_type": "tax_group", "status": "Active"}


def rate(session, number="T18"):
    return load_record(session, TAXES, {"tax_id": number})


def rates(zoho):
    return zoho.of("muster").table("books", "settings/taxes")


def draft_invoice(session):
    values = {"customer": "Kilima", "date": "h", "currency": "TZS", "tax_mode": "netto"}
    made = plan(session, "invoice", values, [{"description": "Wartung", "quantity": "1", "rate": "100", "tax": "VAT"}])
    return done(session, made).record


# --- a new one ---


@pytest.mark.parametrize(
    "value, text", [(18.0, "18"), ("7.5", "7,5"), (0, "0"), (Decimal("2.250"), "2,25"), (100, "100")]
)
def test_a_percentage_is_shown_as_it_is(value, text):
    assert show_percent(value) == text


def test_a_new_tax_rate(writer, zoho):
    made = plan(writer, "tax", {**REDUCED, "tax_name": " VAT  reduced "})
    assert (made.request.method, made.request.path) == ("POST", "settings/taxes")
    assert made.request.body == {"tax_name": "VAT reduced", "tax_percentage": 7.5, "tax_type": "tax"}
    assert dict(made.preview) == {"Name": "VAT  reduced", "Prozent": "7,50", "Art": "einfach"}
    done(writer, made)
    assert len(zoho.writes()) == 1
    # the whole percentage is offered on documents, not a rounded one
    assert "VAT reduced (7,5 %)" in [c.label for c in _fresh(writer).choices("taxes")]


def test_a_compound_tax(writer):
    made = plan(writer, "tax", {"tax_name": "Levy", "tax_percentage": "3", "tax_type": "zusammengesetzt"})
    assert made.request.body["tax_type"] == "compound_tax"
    done(writer, made)


@pytest.mark.parametrize(
    "typed, problem",
    [
        ({"tax_name": ""}, "Name fehlt"),
        ({"tax_percentage": ""}, "Prozent fehlt"),
        ({"tax_percentage": "-1"}, "Prozent darf nicht negativ sein"),
        ({"tax_percentage": "180"}, "über 100 % ist sicher ein Tippfehler: 180"),
        ({"tax_type": ""}, "Art fehlt"),
    ],
)
def test_what_a_tax_rate_needs(writer, typed, problem):
    with pytest.raises(InputError, match=problem):
        plan(writer, "tax", {**REDUCED, **typed})


def test_a_rate_of_zero_is_a_rate(writer):
    done(writer, plan(writer, "tax", {**REDUCED, "tax_name": "Exempt", "tax_percentage": "0"}))


def test_a_name_that_is_there_already_is_shown(writer):
    review = writer.gate.review(plan(writer, "tax", {**REDUCED, "tax_name": "vat"}))
    assert review.duplicates == ["VAT (18 %, aktiv)"] and review.word.endswith("DOPPELT")


def test_a_lost_answer_is_looked_up(writer, zoho):
    zoho.faults.append(Fault("lost", "POST", "settings/taxes"))
    outcome = book(writer, plan(writer, "tax", REDUCED))
    assert outcome.status == UNCLEAR and "VAT reduced (7,5 %, aktiv)" in outcome.check
    assert len(zoho.writes()) == 1


def test_a_copy_needs_a_name_of_its_own(writer):
    old = rate(writer)
    form = form_for(TAXES, old, copy=True)
    values, lines = load(form, old, writer.masters, copy=True)
    assert form.key == "tax" and "tax_name" not in values and values["tax_percentage"] == 18
    with pytest.raises(InputError, match="Name fehlt"):
        build(form, values, lines, writer.masters, writer.company)


# --- a change ---


def test_a_new_name_stays_the_same_tax_rate(writer, zoho):
    made = changed(writer, TAXES, rate(writer), tax_name="VAT standard")
    assert (made.request.method, made.request.path) == ("PUT", "settings/taxes/T18")
    names = {"tax_name": "VAT standard", "tax_percentage": 18, "tax_type": "tax"}
    assert made.request.body == {**names, **dict.fromkeys(TAX_MOVED, False)}
    assert ("Name bisher", "VAT") in made.preview and "Prozent bisher" not in dict(made.preview)
    outcome = done(writer, made)
    assert (
        outcome.check.startswith("Steuersatz ist geändert, zurückgelesen")
        and not outcome.gone
        and len(zoho.writes()) == 1
    )
    assert rates(zoho)["T18"]["tax_name"] == "VAT standard" and len(rates(zoho)) == 2


def test_another_percentage_may_make_a_new_one(writer, zoho):
    invoice = draft_invoice(writer)
    made = changed(writer, TAXES, rate(writer), tax_percentage="19")
    assert any("stilllegen und dafür einen neuen anlegen" in note for note in made.notes)
    assert any("behalten den bisherigen Steuersatz" in note for note in made.notes)
    outcome = done(writer, made)
    assert outcome.check.startswith(
        "Zoho hat dafür einen neuen Steuersatz angelegt, der bisherige ist nicht mehr in der Liste"
    )
    assert outcome.gone  # the page of the one before closes, the list names only the new one
    (new,) = set(rates(zoho)) - {"T18", "T0"}
    assert outcome.record_id == new and rates(zoho)["T18"]["status"] == "Inactive"
    kept = zoho.of("muster").table("books", "invoices")[invoice["invoice_id"]]
    assert [line["tax_id"] for line in kept["line_items"]] == ["T18"]
    assert [c.label for c in _fresh(writer).choices("taxes")] == ["Zero Rate (0 %)", "VAT (19 %)"]


def test_an_unused_rate_is_changed_in_its_place(writer, zoho):
    outcome = done(writer, changed(writer, TAXES, rate(writer, "T0"), tax_percentage="2"))
    assert outcome.record_id == "T0" and "Steuersatz ist geändert" in outcome.check and not outcome.gone
    assert len(rates(zoho)) == 2


def test_a_document_still_counts_with_a_rate_that_was_replaced(writer):
    invoices = MODULES["invoices"]
    number = draft_invoice(writer)["invoice_id"]
    done(writer, changed(writer, TAXES, rate(writer), tax_percentage="19"))
    _fresh(writer)
    record = load_record(writer, invoices, {"invoice_id": number})
    made = changed(writer, invoices, record, notes="geprüft")
    assert made.request.body["line_items"][0]["tax_id"] == "T18"
    assert any("118,00" in value for _, value in made.preview)  # 0 % for the rate nobody lists would be 100


def test_drafts_and_recurring_ones_move_when_asked_to(writer, zoho):
    invoice = draft_invoice(writer)
    made = changed(writer, TAXES, rate(writer), tax_percentage="19", moves="entwürfe und wiederkehrendes")
    assert all(made.request.body[key] is True for key in TAX_MOVED)
    assert any(note.startswith("Umgestellt werden Entwürfe") for note in made.notes)
    new = done(writer, made).record_id
    table = zoho.of("muster").table
    assert [line["tax_id"] for line in table("books", "invoices")[invoice["invoice_id"]]["line_items"]] == [new]
    used = {line.get("tax_id") for row in table("books", "recurringinvoices").values() for line in row["line_items"]}
    assert new in used and "T18" not in used
    assert {line["tax_id"] for row in table("books", "bills").values() for line in row["line_items"]} == {"T18"}


def test_what_only_zoho_shows_is_sent_back(writer, zoho):
    more = {"tax_authority_id": "TA9", "tax_authority_name": "Revenue Authority", "is_value_added": True}
    rates(zoho)["T18"].update(more)
    made = changed(writer, TAXES, rate(writer), tax_name="VAT standard")
    assert {key: made.request.body[key] for key in more} == more


def test_a_rate_zoho_calls_fixed_says_so_first(writer):
    made = changed(writer, TAXES, {**rate(writer), "is_editable": False}, tax_name="VAT standard")
    assert made.notes[1].startswith("Zoho nennt diesen Steuersatz nicht änderbar")


def test_a_rate_that_arrives_rounded_is_reported(writer, zoho, monkeypatch):
    books = type(zoho.of("muster"))
    maker = books._tax
    monkeypatch.setattr(books, "_tax", lambda self, body, old: maker(self, {**body, "tax_percentage": 8}, old))
    outcome = book(writer, changed(writer, TAXES, rate(writer), tax_percentage="7,5"))
    assert outcome.status == BOOKED and outcome.check == "weicht ab"
    assert "VAT (8 %, aktiv)" in outcome.differences[0] and not outcome.gone


def test_a_lost_answer_to_a_change_is_looked_up(writer, zoho):
    zoho.faults.append(Fault("lost", "PUT", "settings/taxes"))
    outcome = book(writer, changed(writer, TAXES, rate(writer), tax_percentage="19"))
    assert outcome.status == UNCLEAR and "neuen Steuersatz angelegt" in outcome.check
    assert len(zoho.writes()) == 1


def test_a_change_by_somebody_else_stops_the_own_one(writer, zoho):
    made = changed(writer, TAXES, rate(writer), tax_percentage="19")
    rates(zoho)["T18"].update(tax_percentage=17.0)
    with pytest.raises(GateError):
        book(writer, made)
    assert not zoho.writes()


# --- groups and deleting ---


def test_groups_are_left_to_zoho(writer):
    for refused in (lambda: form_for(TAXES, GROUP), lambda: delete_plan(TAXES, GROUP, writer.company)):
        with pytest.raises(InputError, match="Steuergruppen bitte in Zoho selbst"):
            refused()


def test_only_an_unused_tax_rate_can_be_deleted(writer, zoho):
    outcome = book(writer, delete_plan(TAXES, rate(writer), writer.company))
    assert outcome.status == REFUSED and "has been used in transactions" in outcome.message
    made = delete_plan(TAXES, rate(writer, "T0"), writer.company)
    assert any("lehnt Zoho das Löschen ab" in note for note in made.notes)
    assert book(writer, made).gone and "T0" not in rates(zoho)


# --- documents and a rate that was put by ---


def test_an_old_document_keeps_its_rate_and_a_new_one_cannot_take_it(writer, zoho):
    bills = MODULES["bills"]
    number = next(iter(zoho.of("muster").table("books", "bills")))
    rates(zoho)["T18"]["status"] = "Inactive"
    old = load_record(writer, bills, {"bill_id": number})
    form = form_for(bills, old)
    values, lines = load(form, old, writer.masters)
    assert lines[0]["tax"].label == "VAT (18 %)"  # so the tax in the sums stays right
    assert build(form, {**values, "notes": "geprüft"}, lines, writer.masters, writer.company, old).request.body
    values, lines = load(form, old, writer.masters, copy=True)
    with pytest.raises(InputError, match=r"Zeile 1: Der Steuersatz VAT \(18 %\) ist in Zoho nicht mehr aktiv"):
        build(form, {**values, "bill_number": "N-1"}, lines, writer.masters, writer.company)


def test_a_rate_that_was_put_by_is_not_offered(writer, zoho):
    rates(zoho)["T18"]["status"] = "Inactive"
    with pytest.raises(InputError):
        plan(writer, "item", CASES["item"][0])
    assert "VAT (18 %)" not in [c.label for c in writer.masters.choices("ze_taxes")]


# --- on the screen ---


async def test_entered_changed_and_deleted_from_the_list(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("4.4")
    assert isinstance(ui.screen, ListScreen)
    await ui.keys("f6")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form is FORMS["tax"], ui.message()
    ui.screen.query_one("#f-tax_name", Input).focus()
    await ui.type("VAT reduced", "tab")
    await ui.type("7,5", "f2")
    await confirm(ui)
    at(ui, "VAT reduced")
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and "VAT reduced" in ui.shown("#head"), ui.message()
    await ui.keys("f2")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form is FORMS["tax_change"], ui.message()
    ui.screen.query_one("#f-tax_percentage", Input).focus()
    await ui.type("8", "f2")
    await confirm(ui)
    assert isinstance(ui.screen, RecordScreen), ui.message()  # on no document, so it is still the same one
    await ui.keys("f12")
    (shown,) = [row for row in ui.rows() if any("VAT reduced" in cell for cell in row)]
    assert "8,00" in shown
    at(ui, "Zero Rate")
    await ui.keys("f9")
    await choose(ui, "Löschen")
    await ui.type("muster löschen", "enter")
    assert "nicht mehr vorhanden" in ui.shown("#warnings")
    await ui.keys("f12")
    assert not any("Zero Rate" in cell for row in ui.rows() for cell in row), ui.message()
    assert [s.method for s in zoho.writes()] == ["POST", "PUT", "DELETE"]


async def test_a_group_offers_no_change(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    rates(zoho)["TG1"] = dict(GROUP)
    await ui.go("4.4")
    at(ui, "VAT + Levy")
    assert any("Steuergruppe" in cell for row in ui.rows() for cell in row)
    await ui.keys("f9")
    titles = [title for _, title in ui.screen.actions] if isinstance(ui.screen, MenuDialog) else []
    assert not any("Löschen" in title or "Ändern" in title for title in titles)
