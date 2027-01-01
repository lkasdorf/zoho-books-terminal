"""Orders from customers: entered, sent by mail, made from a quote, and turned into an invoice in one go or in parts."""

from decimal import Decimal

import pytest
from textual.widgets import Input

from test_expense_reports import choose
from test_forms import CASES, book, first, fixed_day, plan  # noqa: F401, the day of the invented books
from test_ui import ui, writing  # noqa: F401
from zohoterm.demo.server import Fault
from zohoterm.forms import (
    FORMS,
    build,
    delete_plan,
    from_estimate,
    from_salesorder,
    load,
    order_from_estimate,
    status_plan,
)
from zohoterm.mail import draft_in, mail_plan, start
from zohoterm.modules import MENU, MODULES
from zohoterm.session import Query, load_page
from zohoterm.ui.booking import FormScreen, MailScreen, PreviewScreen
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.values import InputError, totals
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

ORDERS, INVOICES = MODULES["salesorders"], MODULES["invoices"]
FORM = FORMS["salesorder"]
OPEN, PARTLY = "AU-2026-005", "AU-2026-003"


def order(session, zoho, number=OPEN, **changes) -> dict:
    """An order as Zoho sends it, after these changes on its side."""
    rows = zoho.of("muster").table("books", "salesorders").values()
    next(r for r in rows if r["salesorder_number"] == number).update(changes)
    return first(session, "salesorders", salesorder_number=number)


def quote(session, zoho, number="AN-2026-005", **changes) -> dict:
    rows = zoho.of("muster").table("books", "estimates").values()
    next(r for r in rows if r["estimate_number"] == number).update(changes)
    return first(session, "estimates", estimate_number=number)


def changed(session, old, **new):
    values, lines = load(FORM, old, session.masters)
    return build(FORM, {**values, **new}, lines, session.masters, session.company, old)


def as_invoice(session, record):
    """The filled form of the invoice, and what makes a plan of it."""
    before = session.masters.last("invoice", record["customer_id"], 2)
    values, lines = from_salesorder(record, before, session.masters)
    return values, lines, lambda: build(FORMS["invoice"], values, lines, session.masters, session.company)


def as_order(session, record):
    """The filled form of the order for a quote, and what makes a plan of it."""
    before = session.masters.last("salesorder", record["customer_id"])
    values, lines = order_from_estimate(record, before, session.masters)
    return values, lines, lambda: build(FORM, values, lines, session.masters, session.company)


def marked(session, record, key):
    """The plan for one of the actions of F9."""
    return status_plan(ORDERS, next(a for a in ORDERS.actions if a.key == key), record, session.company)


def letter(session, record, change=None):
    draft = draft_in(session.client.get(f"salesorders/{record['salesorder_id']}/email"))
    return mail_plan(ORDERS, record, draft, {**start(record, draft), **(change or {})}, session.company)


def done(session, made):
    outcome = book(session, made)
    assert (outcome.status, outcome.differences) == (BOOKED, []), (outcome.message, outcome.differences, outcome.check)
    return outcome.record


# --- entering and changing ---


def test_the_menu_numbers_people_know_stay(muster):
    sales = {entry.what: entry.number for entry in MENU[0][1]}
    assert sales["list:salesorders"] == "1.9" and sales["list:customerpayments"] == "1.3"


def test_an_order_is_a_draft_counted_by_zoho(writer):
    made = plan(writer, "salesorder", *CASES["salesorder"])
    assert made.request.path == "salesorders" and made.request.params == {}
    assert not {"salesorder_number", "estimate_id"} & set(made.request.body)
    assert made.notes == ("Der Auftrag wird als Entwurf angelegt und nicht verschickt.",)
    assert dict(made.preview)["Gesamt"] == "1.942,19 USD" and dict(made.preview)["Liefertermin"] == "30.06.2026"
    new = book(writer, made).record
    assert new["salesorder_number"].startswith("AU-AUTO") and new["status"] == "draft"
    assert new["shipment_date"] == "2026-06-30" and new["line_items"][0]["project_id"] == "PR1"


@pytest.mark.parametrize(
    "head, line, text",
    [
        ({"shipment_date": "31.5.26"}, {}, "Der Liefertermin liegt vor dem Datum"),
        ({}, {"name": "", "description": ""}, "braucht Artikel, Bezeichnung oder Text"),
        ({}, {"rate": ""}, "Zeile 1: Preis fehlt"),
    ],
)
def test_what_an_order_needs(writer, head, line, text):
    values, lines = {"customer": "Kilima", "date": "1.6.26", **head}, [{"name": "Kabel", "rate": "5", **line}]
    with pytest.raises(InputError, match=text):
        plan(writer, "salesorder", values, lines)


def test_a_number_of_ones_own_and_the_same_order_twice(writer):
    values, lines = CASES["salesorder"]
    made = plan(writer, "salesorder", {**values, "salesorder_number": "KA 7"}, lines)
    assert made.request.params == {"ignore_auto_number_generation": "true"}
    new = done(writer, made)
    assert new["salesorder_number"] == "KA 7"
    again = plan(writer, "salesorder", {**values, "notes": "Eilt"}, lines)  # the same customer, day and sum
    assert ["KA 7" in text for text in writer.gate.review(again).duplicates] == [True]
    # one that was voided may be entered once more
    done(writer, marked(writer, done(writer, marked(writer, new, "open")), "void"))
    assert writer.gate.review(again).duplicates == []


def test_a_change_keeps_what_the_form_does_not_show(writer, zoho):
    more = {"delivery_method": "Kurier", "salesperson_id": "S1", "shipping_address_id": "AD1", "location_id": "O1"}
    old = order(writer, zoho, PARTLY, **more, contact_persons_associated=[{"contact_person_id": "P001", "x": 1}])
    made = changed(writer, old, notes="Neu")
    body = made.request.body
    assert made.request.method == "PUT" and {k: body[k] for k in more} == more and body["template_id"] == "V4"
    assert body["contact_persons_associated"] == [{"contact_person_id": "P001"}]
    assert [line["line_item_id"] for line in body["line_items"]] == [r["line_item_id"] for r in old["line_items"]]
    assert body["line_items"][0]["tags"] == [{"tag_id": "T1", "tag_option_id": "T1A"}]
    assert body["line_items"][0]["project_id"] == "PR1"
    assert "Der Kunde kennt vielleicht den bisherigen Stand: teils abgerechnet" in made.notes
    assert "Zu diesem Auftrag gibt es schon eine Rechnung. Sie ändert sich nicht mit." in made.notes
    new = done(writer, made)
    assert new["notes"] == "Neu" and new["status"] == "partially_invoiced" and new["total"] == old["total"]
    # a day that is taken out goes along empty
    assert changed(writer, new, shipment_date=None).request.body["shipment_date"] == ""


def test_a_discount_leaves_the_total_to_zoho(writer, zoho):
    made = changed(writer, order(writer, zoho, discount="10.00%", is_discount_before_tax=True), notes="Neu")
    assert "Die Endsumme rechnet Zoho, hier fehlt noch: Rabatt" in made.notes and "total" not in made.expect
    assert made.request.body["discount"] == "10.00%"


def test_a_copy_of_an_order(writer, zoho):
    values, lines = load(FORM, order(writer, zoho, PARTLY), writer.masters, copy=True)
    assert not {"salesorder_number", "shipment_date", "reference_number"} & set(values)
    assert values["date"].isoformat() == "2026-06-15"
    new = done(writer, build(FORM, values, lines, writer.masters, writer.company))
    assert new["status"] == "draft" and new["line_items"][0]["tags"][0]["tag_name"] == "Bereich"
    assert new["line_items"][0]["quantity_invoiced"] == 0


# --- the states of an order ---


def test_opened_and_voided_by_hand(writer, zoho):
    made = marked(writer, order(writer, zoho, "AU-2026-006"), "open")
    assert made.request.path.endswith("/status/open") and "geht damit nicht hinaus" in made.notes[0]
    void = marked(writer, done(writer, made), "void")
    assert "ist nicht dokumentiert" in void.notes[0] and void.request.body is None
    assert done(writer, void)["status"] == "void"


@pytest.mark.parametrize(
    "number, offered",
    [
        ("AU-2026-001", set()),
        ("AU-2026-002", set()),
        (PARTLY, set()),
        ("AU-2026-004", {"void"}),
        (OPEN, {"void"}),
        ("AU-2026-006", {"open"}),
    ],
)
def test_what_is_offered_for_which_state(muster, zoho, number, offered):
    record = order(muster, zoho, number)
    assert {a.key for a in ORDERS.actions if a.fits(record)} == offered


def test_the_list_knows_every_state(muster):
    rows = load_page(muster, ORDERS, Query()).rows
    states = {"draft", "open", "overdue", "partially_invoiced", "invoiced", "void"}
    assert {r["status"] for r in rows} == states
    alive = sum(Decimal(str(r["total"])) for r in rows if r["currency_code"] == "USD" and r["status"] != "void")
    assert totals(rows, "total")["USD"] == alive
    partly = [name for name, _ in ORDERS.filters].index("Teils abgerechnet")
    assert [r["salesorder_number"] for r in load_page(muster, ORDERS, Query(partly)).rows] == [PARTLY]


def test_deleting_an_order(writer, zoho):
    made = delete_plan(ORDERS, order(writer, zoho, PARTLY), writer.company)
    assert "Abgerechnete Aufträge löscht Zoho nicht" in made.notes[-1]
    assert book(writer, made).status == REFUSED
    assert book(writer, delete_plan(ORDERS, order(writer, zoho, "AU-2026-006"), writer.company)).gone


# --- the mail ---


def test_an_order_goes_out_and_is_open(writer, zoho):
    made = letter(writer, order(writer, zoho, "AU-2026-006"))
    shown = dict(made.preview)
    assert made.notes == ("Der Auftrag ist noch ein Entwurf. Mit dem Versand ist er offen.",)
    assert shown["Auftrag"] == "AU-2026-006, Nordlicht Beratung GmbH" and shown["Liefertermin"] == "30.07.2026"
    review = writer.gate.review(made)
    assert review.word == "MUSTER SENDEN"
    outcome = writer.gate.execute(made, review, review.word)
    assert (outcome.status, outcome.check) == (BOOKED, "zurückgelesen, stimmt überein")
    assert outcome.record["status"] == "open" and outcome.record["is_emailed"] is True
    assert zoho.of("muster").mails[0]["salesorder_number"] == "AU-2026-006"


def test_the_files_of_an_order_and_mails_that_make_little_sense(writer, zoho):
    made = letter(writer, order(writer, zoho), {"files": "true"})
    assert dict(made.preview)["Anhänge"] == "AU-2026-005.pdf, auftrag-kilima.pdf"
    assert made.notes == ("Auftrag AU-2026-005 ging schon einmal per Mail hinaus.",)
    assert "Zu diesem Auftrag gibt es schon eine Rechnung." in letter(writer, order(writer, zoho, PARTLY)).notes
    with pytest.raises(InputError, match="stornierter Auftrag wird nicht versendet"):
        letter(writer, order(writer, zoho, "AU-2026-002"))


# --- a quote becomes an order ---


def test_an_order_from_a_quote(writer, zoho):
    old = quote(writer, zoho)
    values, lines, make = as_order(writer, old)
    assert values["date"].isoformat() == "2026-06-15" and values["reference_number"] == "Anfrage 305"
    assert not {"salesorder_number", "shipment_date"} & set(values)
    assert values["notes"] == "Wir bestätigen Ihren Auftrag wie folgt."  # of the last order, not of the quote
    made = make()
    body = made.request.body
    assert made.request.path == "salesorders" and body["estimate_id"] == old["estimate_id"]
    assert all("line_item_id" not in row for row in body["line_items"])
    assert dict(made.preview)["Angebot"].startswith("AN-2026-005, ") and "angenommen" in dict(made.preview)["Angebot"]
    assert "Steht noch wie in AU-2026-005: Notiz, Bedingungen" in made.notes
    assert not [n for n in made.notes if "weichen" in n or "nicht als angenommen" in n]
    new = done(writer, made)
    assert new["total"] == old["total"] and new["estimate_id"] == old["estimate_id"] and len(zoho.writes()) == 1
    assert quote(writer, zoho)["status"] == "accepted"
    # Zoho refuses a change that names the quote, and the link stays without it
    made = changed(writer, new, notes="Neu")
    assert "estimate_id" not in made.request.body and made.expect["estimate_id"] == old["estimate_id"]
    assert done(writer, made)["estimate_id"] == old["estimate_id"]


def test_a_customer_without_an_order_gets_the_texts_of_the_quote(writer, zoho):
    for row in zoho.of("muster").table("books", "salesorders").values():
        row["status"] = "void"
    zoho.of("muster").set_status("estimates", quote(writer, zoho, "AN-2026-006")["estimate_id"], "accepted")
    values, lines, make = as_order(writer, quote(writer, zoho, "AN-2026-006"))
    assert values["notes"] == "Wir freuen uns auf Ihren Auftrag."
    assert [line["project"].label for line in lines] == ["Leuchtturm"]  # a quote has one for all of its lines
    assert lines[0]["_line"]["unit"] == "h"
    lines[0]["quantity"] = Decimal(10)
    notes = make().notes
    assert "Steht noch wie in AN-2026-006: Notiz, Bedingungen" in notes
    assert "Die Positionen weichen von Angebot AN-2026-006 über 1.920,00 USD ab" in notes


def test_a_quote_that_was_made_an_order_before_is_noticed(writer, zoho):
    old = quote(writer, zoho)
    made = as_order(writer, old)[2]()
    new = done(writer, made)
    for row in zoho.of("muster").table("books", "salesorders").values():
        if row["salesorder_id"] == new["salesorder_id"]:
            row["date"] = "2026-06-10"
    again = writer.gate.review(as_order(writer, quote(writer, zoho))[2]())
    assert [new["salesorder_number"] in text for text in again.duplicates] == [True] and "DOPPELT" in again.word


def test_quotes_that_cannot_become_an_order(writer, zoho):
    with pytest.raises(InputError, match="Angebot AN-2026-001 ist schon abgerechnet"):
        as_order(writer, quote(writer, zoho, "AN-2026-001"))
    with pytest.raises(InputError, match="AN-2026-006 ist versendet. F9 ändert es"):
        as_order(writer, quote(writer, zoho, "AN-2026-006"))
    values, _, make = as_order(writer, quote(writer, zoho))
    values["customer"] = writer.masters.find("customers", "Uferwind")
    with pytest.raises(InputError, match="gehört zu Kilima Handels Ltd, der Kunde muss bleiben"):
        make()


def test_an_order_without_its_quote_is_reported(writer, zoho, monkeypatch):
    made, books = as_order(writer, quote(writer, zoho))[2](), type(zoho.of("muster"))
    create = books._sales_order
    monkeypatch.setattr(books, "_sales_order", lambda self, *a: {**create(self, *a), "estimate_id": ""})
    outcome = book(writer, made)
    assert (outcome.status, outcome.check) == (BOOKED, "weicht ab") and "Angebot" in outcome.differences[0]


def test_a_quote_changed_meanwhile_makes_no_order(writer, zoho):
    old = quote(writer, zoho)
    made = as_order(writer, old)[2]()
    review = writer.gate.review(made)
    zoho.of("muster").set_status("estimates", old["estimate_id"], "declined")
    with pytest.raises(GateError, match="Angebot AN-2026-005 wurde in Zoho inzwischen geändert"):
        writer.gate.execute(made, review, review.word)
    assert zoho.writes() == []


# --- an order becomes an invoice ---


def test_an_invoice_from_an_order(writer, zoho):
    old = order(writer, zoho)
    values, lines, make = as_invoice(writer, old)
    assert values["date"].isoformat() == "2026-06-15" and values["reference_number"] == "Abruf 205"
    assert values["notes"] == "Vielen Dank für den Auftrag."  # of the last invoice, not of the order
    made = make()
    body = made.request.body
    assert made.request.path == "invoices"
    assert [r["salesorder_item_id"] for r in body["line_items"]] == [r["line_item_id"] for r in old["line_items"]]
    assert all("line_item_id" not in row for row in body["line_items"])
    assert dict(made.preview)["Auftrag"] == "AU-2026-005, 3.256.800,00 TZS, offen"
    assert not [n for n in made.notes if "AU-2026-005" in n] and made.expect["total"] == Decimal("3256800.0")
    new = done(writer, made)
    assert new["total"] == old["total"] and new["salesorders"][0]["salesorder_number"] == OPEN
    after = order(writer, zoho)
    assert after["status"] == "invoiced" and after["invoices"][0]["invoice_number"] == new["invoice_number"]
    with pytest.raises(InputError, match="ist schon abgerechnet"):
        as_invoice(writer, after)


def test_part_of_an_order_and_then_the_rest(writer, zoho):
    values, lines, make = as_invoice(writer, order(writer, zoho))
    lines[0]["quantity"] = Decimal(5)
    lines.pop()
    made = make()
    assert "Der Rest von Auftrag AU-2026-005 bleibt offen." in made.notes
    assert "Die Positionen weichen von Auftrag AU-2026-005 über 3.256.800,00 TZS ab" in made.notes
    new = done(writer, made)
    assert (rest := order(writer, zoho))["status"] == "partially_invoiced"

    values, lines, make = as_invoice(writer, rest)
    assert [line["quantity"] for line in lines] == [7, 2]
    made = make()
    assert "Auftrag AU-2026-005 ist schon teilweise abgerechnet, hier steht der Rest laut Zoho." in made.notes
    assert f"Zu Auftrag AU-2026-005 gibt es schon: {new['invoice_number']} (Entwurf)" in made.notes
    assert not [n for n in made.notes if "bleibt offen" in n or "weichen" in n] and "total" not in made.expect
    done(writer, made)
    assert order(writer, zoho)["status"] == "invoiced"


def test_zoho_may_only_say_which_lines_are_invoiced(muster, zoho):
    """How much of a line is invoiced is documented for the inventory alone."""
    record = order(muster, zoho, PARTLY)
    lines = [{k: v for k, v in line.items() if k != "quantity_invoiced"} for line in record["line_items"]]
    _, rows, make = as_invoice(muster, {**record, "line_items": lines, "invoices": None})
    assert [row["name"] for row in rows] == ["Handbuch"]  # of the other one nobody knows how much is left
    note = "Auftrag AU-2026-003 ist schon teilweise abgerechnet, und Zoho nennt die Mengen nicht. Bitte jede prüfen."
    assert note in make().notes
    for line in lines:
        line["is_invoiced"] = True
    with pytest.raises(InputError, match="Zoho nennt zu Auftrag AU-2026-003 keine offenen Positionen"):
        as_invoice(muster, {**record, "line_items": lines})


def test_an_amount_is_charged_once_and_a_percentage_every_time(muster, zoho):
    fields = [{"customfield_id": "X1", "label": "Kostenstelle", "value": "Lager"}]
    charges = {"discount": "5.00%", "shipping_charge": 40.0, "custom_fields": fields}
    whole = as_invoice(muster, order(muster, zoho, **charges))[2]()
    assert whole.request.body["shipping_charge"] == 40 and "Nicht übernommen: Kostenstelle" in whole.notes
    rest = as_invoice(muster, order(muster, zoho, PARTLY, **charges))[2]()
    assert "shipping_charge" not in rest.request.body and rest.request.body["discount"] == "5.00%"
    assert "Nicht übernommen, weil vielleicht schon abgerechnet: Versandkosten" in rest.notes


def test_an_order_in_a_foreign_currency_takes_the_rate_of_today(writer, zoho):
    values, _, make = as_invoice(writer, order(writer, zoho, "AU-2026-004", exchange_rate=2400.0))
    assert values["exchange_rate"] == 2500 and values["currency"].label == "USD"
    assert done(writer, make())["total"] == 2700


def test_a_customer_without_an_invoice_gets_the_texts_of_the_order(writer, zoho):
    values, lines = from_salesorder(order(writer, zoho), [], writer.masters)
    made = build(FORMS["invoice"], values, lines, writer.masters, writer.company)
    assert values["notes"].startswith("Wir bestätigen")
    assert "Steht noch wie in AU-2026-005: Notiz, Bedingungen" in made.notes


def test_more_than_ordered(writer, zoho):
    _, lines, make = as_invoice(writer, order(writer, zoho))
    lines[1]["quantity"] = Decimal(3)
    made = make()
    assert "Zeile 2: mehr, als an Auftrag AU-2026-005 noch offen ist. Zoho kann das ablehnen" in made.notes
    outcome = book(writer, made)
    assert outcome.status == REFUSED and "more than quantity ordered" in outcome.message
    assert order(writer, zoho)["status"] == "open"


def test_the_invoice_must_belong_to_the_order(writer, zoho):
    values, lines, make = as_invoice(writer, order(writer, zoho))
    kept, lines[:] = lines[:], [{k: v for k, v in line.items() if k != "_line"} for line in lines]
    with pytest.raises(InputError, match="Keine Position stammt noch aus Auftrag AU-2026-005"):
        make()
    lines[:] = [*kept, {"quantity": Decimal(1), "rate": Decimal(900), "name": "Fracht"}]
    made = make()
    assert "salesorder_item_id" not in made.request.body["line_items"][2]
    values["customer"] = writer.masters.find("customers", "Uferwind")
    with pytest.raises(InputError, match="gehört zu Kilima Handels Ltd, der Kunde muss bleiben"):
        make()
    done(writer, made)
    assert order(writer, zoho)["status"] == "invoiced"


@pytest.mark.parametrize(
    "number, text",
    [
        ("AU-2026-001", "ist schon abgerechnet"),
        ("AU-2026-002", "gibt es keine Rechnung, sein Status: storniert"),
        ("AU-2026-006", "ist noch ein Entwurf"),
    ],
)
def test_orders_that_cannot_be_invoiced(muster, zoho, number, text):
    with pytest.raises(InputError, match=f"{number} {text}"):
        from_salesorder(order(muster, zoho, number), [], muster.masters)


def test_an_order_changed_meanwhile_is_not_invoiced(writer, zoho):
    old = order(writer, zoho)
    made = as_invoice(writer, old)[2]()
    review = writer.gate.review(made)
    zoho.of("muster").set_status("salesorders", old["salesorder_id"], "void")
    with pytest.raises(GateError, match="Auftrag AU-2026-005 wurde in Zoho inzwischen geändert"):
        writer.gate.execute(made, review, review.word)
    assert zoho.writes() == []


def test_an_invoice_without_its_order_is_reported(writer, zoho, monkeypatch):
    made, books = as_invoice(writer, order(writer, zoho))[2](), type(zoho.of("muster"))

    def forget(_self, body, *_):
        for line in body["line_items"]:
            line.pop("salesorder_item_id", None)

    monkeypatch.setattr(books, "_check_sold", forget)
    outcome = book(writer, made)
    assert (outcome.status, outcome.check) == (BOOKED, "weicht ab")
    assert "Zeile des Auftrags" in outcome.differences[0]


def test_an_order_that_stays_open_is_no_sign_of_anything(writer, zoho, monkeypatch):
    """When an order counts as invoiced is not documented for a draft, so it must not be read as a booking or none."""
    monkeypatch.setattr(type(zoho.of("muster")), "_settle_orders", lambda *_: None)
    made = as_invoice(writer, order(writer, zoho))[2]()
    new = done(writer, made)
    zoho.of("muster").table("books", "invoices")[new["invoice_id"]]["date"] = "2026-06-10"
    # the order still looks open, and the invoice that is there already is found by its sum
    again = writer.gate.review(made)
    assert [new["invoice_number"] in text for text in again.duplicates] == [True] and "DOPPELT" in again.word


@pytest.mark.parametrize("kind", ["drop", "lost"])
def test_a_lost_answer_is_looked_up_and_not_sent_again(writer, zoho, kind):
    made = as_invoice(writer, order(writer, zoho))[2]()
    zoho.faults.append(Fault(kind, "POST", "invoices"))
    outcome = book(writer, made)
    assert outcome.status == UNCLEAR and len(zoho.writes()) == 1 and "zeigt" not in outcome.check
    assert ("in Zoho gefunden" in outcome.check) is (kind == "lost")


def test_the_invoice_keeps_its_order_when_it_changes_and_frees_it_when_it_goes(writer, zoho):
    new = done(writer, as_invoice(writer, order(writer, zoho))[2]())
    values, lines = load(FORMS["invoice"], new, writer.masters)
    made = build(FORMS["invoice"], {**values, "notes": "Neu"}, lines, writer.masters, writer.company, new)
    assert made.request.body["line_items"][0]["salesorder_item_id"] and made.source is None
    again = done(writer, made)
    assert again["salesorders"] == new["salesorders"] and order(writer, zoho)["status"] == "invoiced"
    void = next(a for a in INVOICES.actions if a.key == "void")
    away = status_plan(INVOICES, void, again, writer.company)
    assert "auch nach dem Stornieren als abgerechnet" in away.notes[-1]
    # a voided invoice still counts on the order, as at the real Zoho
    again = done(writer, away)
    assert order(writer, zoho)["status"] == "invoiced"
    away = delete_plan(INVOICES, again, writer.company)
    assert "danach wieder offen" in away.notes[-1]
    assert book(writer, away).gone and order(writer, zoho)["status"] == "open"


def test_a_copy_of_the_invoice_leaves_the_order_alone(writer, zoho):
    new = done(writer, as_invoice(writer, order(writer, zoho))[2]())
    values, lines = load(FORMS["invoice"], new, writer.masters, copy=True)
    body = build(FORMS["invoice"], values, lines, writer.masters, writer.company).request.body
    assert not [row for row in body["line_items"] if "salesorder_item_id" in row]


def test_from_the_quote_by_the_order_to_the_invoice(writer, zoho):
    sold = done(writer, as_order(writer, quote(writer, zoho))[2]())
    ready = done(writer, marked(writer, sold, "open"))
    bill = done(writer, as_invoice(writer, ready)[2]())
    assert bill["total"] == quote(writer, zoho)["total"] and bill["salesorder_number"] == sold["salesorder_number"]
    assert bill["reference_number"] == "Anfrage 305" and len(zoho.writes()) == 3


def test_a_quote_still_becomes_an_invoice_directly(writer, zoho):
    old = quote(writer, zoho)
    before = writer.masters.last("invoice", old["customer_id"], 2)
    made = build(FORMS["invoice"], *from_estimate(old, before, writer.masters), writer.masters, writer.company)
    assert made.request.body["invoiced_estimate_id"] == old["estimate_id"] and "estimate_id" not in made.request.body
    done(writer, made)
    assert quote(writer, zoho)["status"] == "invoiced"


# --- on the screen ---


async def on_row(ui, number, status):  # noqa: F811
    """The cursor on the first row with this status."""
    await ui.go(number)
    row = next(i for i, r in enumerate(ui.screen.rows) if r["status"] == status)
    await ui.keys(*["down"] * row)
    return ui.screen.rows[row]


async def test_enter_an_order(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("1.9+")
    await ui.type("Nordlicht", "enter")
    assert isinstance(ui.screen, FormScreen) and ui.rows("#lines") == []  # nothing comes from an earlier one
    ui.screen.query_one("#f-shipment_date", Input).value = "31.12.2099"
    await ui.keys("f6")
    await ui.type("Schul", "enter")
    assert ui.screen.query_one("#f-name", Input).value == "Schulungstag"
    await ui.keys("f2", "f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    assert "als Entwurf" in ui.shown("#warnings") and "Liefertermin" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "stimmt überein" in ui.shown("#warnings")
    assert zoho.writes()[0].path.endswith("salesorders")


async def test_a_quote_becomes_an_order(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    chosen = await on_row(ui, "1.2", "accepted")
    assert "A In Auftrag umwandeln" in ui.shown("#codes") and "R In Rechnung umwandeln" in ui.shown("#codes")
    await ui.keys("a", "enter")
    assert isinstance(ui.screen, FormScreen) and "Auftrag" in ui.top(), ui.message()
    assert chosen["estimate_number"] in ui.shown("#line-title") and len(ui.rows("#lines")) == 2
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")
    assert zoho.writes()[0].body["estimate_id"] == chosen["estimate_id"]


async def test_an_order_becomes_an_invoice(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    chosen = await on_row(ui, "1.9", "open")
    number = chosen["salesorder_number"]
    assert "R In Rechnung umwandeln" in ui.shown("#codes") and "A In Auftrag" not in ui.shown("#codes")
    await ui.keys("r", "enter")
    assert isinstance(ui.screen, FormScreen) and "Rechnung" in ui.top(), ui.message()
    assert number in ui.shown("#line-title") and len(ui.rows("#lines")) == 2
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    assert f"{number}, " in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")
    await ui.keys("f12")
    row = next(r for r in ui.screen.rows if r["salesorder_id"] == chosen["salesorder_id"])
    assert isinstance(ui.screen, ListScreen) and row["status"] == "invoiced"
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and "RE-AUTO" in str(ui.rows("#section-1"))


async def test_what_cannot_become_an_invoice_or_an_order(ui):  # noqa: F811
    await on_row(ui, "1.9", "draft")
    await ui.keys("r", "enter")
    assert isinstance(ui.screen, ListScreen) and "ist noch ein Entwurf" in ui.message()
    await ui.keys("a", "enter")
    assert "In einen Auftrag umwandeln lassen sich nur Angebote" in ui.message()
    await ui.keys("f9")
    texts = [text for _, text in ui.screen.actions]
    assert "In Rechnung umwandeln" not in texts and {"Öffnen (ohne Mail)", "Mail senden"} <= set(texts)
    await ui.keys("f12", "f12")
    await on_row(ui, "1.2", "invoiced")
    await ui.keys("a", "enter")
    assert isinstance(ui.screen, ListScreen) and "ist schon abgerechnet" in ui.message()
    await ui.keys("f12")
    await on_row(ui, "1.2", "sent")
    await ui.keys("a", "enter")
    assert isinstance(ui.screen, ListScreen) and "Nur ein angenommenes Angebot" in ui.message()


async def test_send_an_order_from_its_record(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    chosen = await on_row(ui, "1.9", "draft")
    await ui.keys("5", "enter", "f9")
    await choose(ui, "Mail senden")
    assert isinstance(ui.screen, MailScreen) and f"{chosen['salesorder_number']} per Mail senden" in ui.top()
    await ui.keys("f2")
    await ui.type("MUSTER SENDEN", "enter")
    assert "GESENDET" in ui.shown("#warnings") and zoho.of("muster").mails[0]["salesorder_number"]
    await ui.keys("f12", "f9")
    assert "In Rechnung umwandeln" in [text for _, text in ui.screen.actions]
