"""Orders to vendors: entered, changed, sent by mail, and turned into a bill once the goods are there."""

from decimal import Decimal

import pytest
from textual.widgets import Input

from test_expense_reports import choose
from test_forms import CASES, book, fill, first, fixed_day, plan  # noqa: F401, the day of the invented books
from test_ui import ui, writing  # noqa: F401
from zohoterm.api import ApiError
from zohoterm.demo.server import Fault
from zohoterm.forms import FORMS, build, delete_plan, from_order, load, status_plan
from zohoterm.mail import draft_in, mail_plan, start
from zohoterm.modules import MODULES
from zohoterm.session import Query, load_page
from zohoterm.ui.booking import FormScreen, MailScreen, PreviewScreen
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.values import InputError, totals
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

ORDERS, BILLS = MODULES["purchaseorders"], MODULES["bills"]
FORM = FORMS["purchaseorder"]


def order(session, zoho, number="BE-2026-005", **changes) -> dict:
    """An order as Zoho sends it, after these changes on its side."""
    rows = zoho.of("muster").table("books", "purchaseorders").values()
    next(r for r in rows if r["purchaseorder_number"] == number).update(changes)
    return first(session, "purchaseorders", purchaseorder_number=number)


def changed(session, old, **new):
    values, lines = load(FORM, old, session.masters)
    return build(FORM, {**values, **new}, lines, session.masters, session.company, old)


def as_bill(session, record, number="SB/5000"):
    """The filled form of the bill, and what makes a plan of it."""
    proposal = session.masters.bill_from_order(record["purchaseorder_id"])
    form, values, lines = from_order(record, proposal, session.masters)
    values["bill_number"] = number
    return values, lines, lambda: build(form, values, lines, session.masters, session.company)


def marked(session, record, key):
    """The plan for one of the actions of F9."""
    return status_plan(ORDERS, next(a for a in ORDERS.actions if a.key == key), record, session.company)


def letter(session, record, change=None):
    draft = draft_in(session.client.get(f"purchaseorders/{record['purchaseorder_id']}/email"))
    return mail_plan(ORDERS, record, draft, {**start(record, draft), **(change or {})}, session.company)


def done(session, made):
    outcome = book(session, made)
    assert (outcome.status, outcome.differences) == (BOOKED, []), (outcome.message, outcome.differences, outcome.check)
    return outcome.record


# --- entering and changing ---


def test_an_order_is_a_draft_counted_by_zoho(writer):
    made = plan(writer, "purchaseorder", *CASES["purchaseorder"])
    assert made.request.path == "purchaseorders" and made.request.params == {}
    assert "purchaseorder_number" not in made.request.body
    assert "Die Bestellung wird als Entwurf angelegt und nicht verschickt." in made.notes
    assert dict(made.preview)["Gesamt"] == "1.011.800,00 TZS" and dict(made.preview)["Liefertermin"] == "30.06.2026"
    new = book(writer, made).record
    assert new["purchaseorder_number"].startswith("BE-AUTO") and new["status"] == "draft"
    assert new["delivery_date"] == "2026-06-30" and new["line_items"][0]["item_id"] == "I3"


def test_an_item_is_ordered_for_what_it_costs(writer):
    """Its selling price must never end up in an order."""
    _, lines = fill(writer, "purchaseorder", {}, [{"item": "Handscanner"}])
    (line,) = lines
    assert (line["rate"], line["description"], line["account"].id) == (180, "Scanner HS-20", "A2010")
    scanner = next(c for c in writer.masters.choices("items") if c.id == "I3")
    for key in ("purchase_rate", "purchase_account_id", "purchase_description"):  # not documented for the list
        del scanner.data[key]
    _, (line,) = fill(writer, "purchaseorder", {}, [{"item": "Handscanner"}])
    assert line["name"] == "Handscanner" and not {"rate", "description", "account"} & set(line)


def test_only_what_is_bought_can_be_ordered(muster):
    assert [c.label for c in muster.masters.choices("bought_items")] == ["Handscanner"]


@pytest.mark.parametrize(
    "head, line, text",
    [
        ({"delivery_date": "31.5.26"}, {}, "Der Liefertermin liegt vor dem Datum"),
        ({}, {"name": "", "description": ""}, "braucht Artikel, Bezeichnung oder Text"),
        ({}, {"account": ""}, "Zeile 1: Konto fehlt"),
        ({}, {"rate": ""}, "Zeile 1: Preis fehlt"),
    ],
)
def test_what_an_order_needs(writer, head, line, text):
    values = {"vendor": "Baobab", "date": "1.6.26", **head}
    with pytest.raises(InputError, match=text):
        plan(writer, "purchaseorder", values, [{"name": "Kabel", "account": "2030", "rate": "5", **line}])


def test_a_number_of_ones_own_and_the_same_order_twice(writer):
    values, lines = CASES["purchaseorder"]
    made = plan(writer, "purchaseorder", {**values, "purchaseorder_number": "KV 7"}, lines)
    assert made.request.params == {"ignore_auto_number_generation": "true"}
    new = done(writer, made)
    assert new["purchaseorder_number"] == "KV 7"
    again = plan(writer, "purchaseorder", {**values, "notes": "Eilt"}, lines)  # the same vendor, day and sum
    assert ["KV 7" in text for text in writer.gate.review(again).duplicates] == [True]
    # one that was cancelled may be ordered once more
    done(writer, marked(writer, done(writer, marked(writer, new, "open")), "cancelled"))
    assert writer.gate.review(again).duplicates == []


def test_a_change_keeps_what_the_form_does_not_show(writer, zoho):
    more = {"ship_via": "Kurier", "attention": "Lager", "delivery_customer_id": "K002", "location_id": "O1"}
    old = order(writer, zoho, **more, contact_persons_associated=[{"contact_person_id": "P011", "x": 1}])
    made = changed(writer, old, notes="Neu")
    body = made.request.body
    assert made.request.method == "PUT" and {k: body[k] for k in more} == more and body["template_id"] == "V3"
    assert body["contact_persons_associated"] == [{"contact_person_id": "P011"}]
    assert [line["line_item_id"] for line in body["line_items"]] == [r["line_item_id"] for r in old["line_items"]]
    assert body["line_items"][0]["tags"] == [{"tag_id": "T1", "tag_option_id": "T1A"}]
    assert "Der Lieferant kennt vielleicht den bisherigen Stand: offen" in made.notes
    new = done(writer, made)
    assert new["notes"] == "Neu" and new["status"] == "open" and new["total"] == old["total"]
    # a day that is taken out goes along empty
    assert changed(writer, new, delivery_date=None).request.body["delivery_date"] == ""


def test_a_billed_order_says_that_its_bill_stays(muster, zoho):
    note = "Zu dieser Bestellung gibt es schon eine Eingangsrechnung. Sie ändert sich nicht mit."
    for number, said in (("BE-2026-001", True), ("BE-2026-003", True), ("BE-2026-005", False)):
        assert (note in changed(muster, order(muster, zoho, number), notes="Neu").notes) is said


def test_a_discount_leaves_the_total_to_zoho(writer, zoho):
    old = order(writer, zoho, discount="10.00%", discount_account_id="A2010", is_discount_before_tax=True)
    made = changed(writer, old, notes="Neu")
    assert "Die Endsumme rechnet Zoho, hier fehlt noch: Rabatt" in made.notes and "total" not in made.expect
    assert (made.request.body["discount"], made.request.body["discount_account_id"]) == ("10.00%", "A2010")


def test_a_copy_of_an_order(writer, zoho):
    values, lines = load(FORM, order(writer, zoho), writer.masters, copy=True)
    assert not {"purchaseorder_number", "delivery_date", "reference_number"} & set(values)
    assert values["date"].isoformat() == "2026-06-15"
    new = done(writer, build(FORM, values, lines, writer.masters, writer.company))
    assert new["status"] == "draft" and new["line_items"][0]["tags"][0]["tag_name"] == "Bereich"


# --- the states of an order ---


def test_opened_and_cancelled_by_hand(writer, zoho):
    draft = order(writer, zoho, "BE-2026-006")
    made = marked(writer, draft, "open")
    assert made.request.path.endswith("/status/open") and "geht damit nicht hinaus" in made.notes[0]
    cancel = marked(writer, done(writer, made), "cancelled")
    assert "nicht wieder öffnen" in cancel.notes[0]
    assert done(writer, cancel)["status"] == "cancelled"


@pytest.mark.parametrize("key, word", [("open", "issued"), ("billed", "closed")])
def test_the_words_of_the_inventory_count_too(writer, zoho, key, word):
    made = marked(writer, order(writer, zoho, "BE-2026-006" if key == "open" else "BE-2026-005"), key)
    assert made.expect["status"](word) == "" and made.expect["status"]("draft")


@pytest.mark.parametrize(
    "number, offered",
    [
        ("BE-2026-001", set()),
        ("BE-2026-002", set()),
        ("BE-2026-003", {"billed"}),
        ("BE-2026-004", {"billed", "cancelled"}),
        ("BE-2026-006", {"open"}),
    ],
)
def test_what_is_offered_for_which_state(muster, zoho, number, offered):
    record = order(muster, zoho, number)
    assert {a.key for a in ORDERS.actions if a.fits(record)} == offered


def test_a_cancelled_order_is_not_in_the_sums(muster):
    rows = load_page(muster, ORDERS, Query()).rows
    assert {r["status"] for r in rows} == {"draft", "open", "partially_billed", "billed", "cancelled"}
    alive = sum(Decimal(str(r["total"])) for r in rows if r["currency_code"] == "TZS" and r["status"] != "cancelled")
    assert totals(rows, "total")["TZS"] == alive


def test_deleting_an_order(writer, zoho):
    made = delete_plan(ORDERS, order(writer, zoho, "BE-2026-003"), writer.company)
    assert "Zoho kann das Löschen ablehnen" in made.notes[-1]
    assert book(writer, made).status == REFUSED
    assert book(writer, delete_plan(ORDERS, order(writer, zoho, "BE-2026-006"), writer.company)).gone


# --- the mail ---


def test_an_order_goes_out_and_is_open(writer, zoho):
    made = letter(writer, order(writer, zoho, "BE-2026-006"), {"cc": ("e@f.example",)})
    shown = dict(made.preview)
    assert made.notes == ("Die Bestellung ist noch ein Entwurf. Mit dem Versand ist sie offen.",)
    assert shown["An"] == "billing@baobab.example" and shown["Bestellung"] == "BE-2026-006, Baobab Netz Ltd"
    assert shown["Liefertermin"] == "28.06.2026" and "Fällig" not in shown and "Dear Bea Baum" in made.text
    review = writer.gate.review(made)
    assert review.word == "MUSTER SENDEN"
    outcome = writer.gate.execute(made, review, review.word)
    assert (outcome.status, outcome.check) == (BOOKED, "zurückgelesen, stimmt überein")
    assert outcome.record["status"] == "open" and outcome.record["is_emailed"] is True
    (sent,) = zoho.writes()
    assert sent.path.endswith("/email") and sent.params["send_attachment"] == "false"
    assert zoho.of("muster").mails[0]["purchaseorder_number"] == "BE-2026-006"


def test_the_files_of_an_order_and_a_second_mail(writer, zoho):
    made = letter(writer, order(writer, zoho), {"files": "true"})
    assert dict(made.preview)["Anhänge"] == "BE-2026-005.pdf, angebot-505.pdf"
    assert made.notes == ("Bestellung BE-2026-005 ging schon einmal per Mail hinaus.",)
    assert book(writer, made).check == "nicht prüfbar, bitte in Zoho nachsehen"
    assert zoho.of("muster").mails[0]["files"] == ["angebot-505.pdf"]


def test_mails_that_make_little_sense(muster, zoho):
    billed = letter(muster, order(muster, zoho, "BE-2026-001"))
    assert "Zu dieser Bestellung gibt es schon eine Eingangsrechnung." in billed.notes
    with pytest.raises(InputError, match="stornierte Bestellung wird nicht versendet"):
        letter(muster, order(muster, zoho, "BE-2026-002"))


@pytest.mark.parametrize("kind", ["drop", "lost"])
def test_a_lost_order_is_looked_up_and_not_sent_again(writer, zoho, kind):
    made = letter(writer, order(writer, zoho, "BE-2026-006"))
    zoho.faults.append(Fault(kind, "POST", "email"))
    outcome = book(writer, made)
    assert outcome.status == UNCLEAR and bool(outcome.differences) is (kind == "drop") and len(zoho.writes()) == 1


# --- an order becomes a bill ---


def test_a_bill_from_an_order(writer, zoho):
    old = order(writer, zoho)
    values, lines, make = as_bill(writer, old)
    assert values["date"].isoformat() == "2026-06-15" and values["reference_number"] == "BE-2026-005"
    assert not {"due_date", "notes", "terms"} & set(values) and [line["name"] for line in lines] == [
        "Kopierpapier",
        "Toner",
    ]
    made = make()
    body = made.request.body
    assert made.request.path == "bills" and body["purchaseorder_ids"] == [old["purchaseorder_id"]]
    assert [r["purchaseorder_item_id"] for r in body["line_items"]] == [r["line_item_id"] for r in old["line_items"]]
    assert all("line_item_id" not in row for row in body["line_items"])
    assert (body["line_items"][0]["name"], body["line_items"][0]["description"]) == ("Kopierpapier", "A4, 80 g, Karton")
    assert body["line_items"][0]["tags"] == [{"tag_id": "T1", "tag_option_id": "T1A"}] and "Tags" in made.table[0]
    assert dict(made.preview)["Bestellung"] == "BE-2026-005, 660.000,00 TZS, offen"
    assert not [n for n in made.notes if "BE-2026-005" in n]
    new = done(writer, made)
    assert new["total"] == old["total"] and new["purchaseorders"][0]["purchaseorder_number"] == "BE-2026-005"
    assert order(writer, zoho)["status"] == "billed" and len(zoho.writes()) == 1
    with pytest.raises(ApiError, match="is billed"):  # nor does Zoho offer anything for it now
        as_bill(writer, order(writer, zoho))


def test_part_of_an_order_and_then_the_rest(writer, zoho):
    values, lines, make = as_bill(writer, order(writer, zoho))
    lines[0]["quantity"] = Decimal(5)
    lines.pop()
    made = make()
    assert "Der Rest von Bestellung BE-2026-005 bleibt offen." in made.notes
    assert "Die Positionen weichen von Bestellung BE-2026-005 über 660.000,00 TZS ab" in made.notes
    done(writer, made)
    assert (rest := order(writer, zoho))["status"] == "partially_billed"

    values, lines, make = as_bill(writer, rest, "SB/5001")
    assert [line["quantity"] for line in lines] == [7, 4]
    made = make()
    assert "Bestellung BE-2026-005 ist schon teilweise berechnet, hier steht der Rest laut Zoho." in made.notes
    assert not [n for n in made.notes if "bleibt offen" in n or "weichen" in n]
    done(writer, made)
    assert order(writer, zoho)["status"] == "billed"


def test_what_the_api_may_call_an_order_billed_in_part(writer, zoho):
    """Only the web version is documented with a word for it, so an order that is still open counts as well."""
    values, lines, make = as_bill(writer, order(writer, zoho))
    whole = make().source.expect["status"]
    assert whole("billed") == "" and whole("closed") == "" and whole("open")
    lines.pop()
    part = make().source.expect["status"]
    assert part("partially_billed") == "" and part("open") == "" and part("billed")


def test_an_order_in_a_foreign_currency_takes_the_rate_of_today(writer, zoho):
    values, lines, make = as_bill(writer, order(writer, zoho, "BE-2026-004", exchange_rate=2400.0), "WW-1")
    assert values["exchange_rate"] == 2500 and values["currency"].label == "USD"
    new = done(writer, make())
    assert new["total"] == 1025 and new["line_items"][0]["item_id"] == "I3"


def test_more_than_ordered(writer, zoho):
    _, lines, make = as_bill(writer, order(writer, zoho))
    lines[1]["quantity"] = Decimal(5)
    made = make()
    assert "Zeile 2: mehr, als an Bestellung BE-2026-005 noch offen ist. Zoho kann das ablehnen" in made.notes
    outcome = book(writer, made)
    assert outcome.status == REFUSED and "more than quantity ordered" in outcome.message
    assert order(writer, zoho)["status"] == "open"


def test_the_bill_must_belong_to_the_order(writer, zoho):
    values, lines, make = as_bill(writer, order(writer, zoho))
    kept, lines[:] = lines[:], [{k: v for k, v in line.items() if k != "_line"} for line in lines]
    with pytest.raises(InputError, match="Keine Position stammt noch aus Bestellung BE-2026-005"):
        make()
    # another line may stand next to those of the order, freight for one
    lines[:] = [*kept, {"account": kept[0]["account"], "quantity": Decimal(1), "rate": Decimal(900), "name": "Fracht"}]
    made = make()
    assert "purchaseorder_item_id" not in made.request.body["line_items"][2]
    values["vendor"] = writer.masters.find("vendors", "Baobab")
    with pytest.raises(InputError, match="gehört zu Savanne Bürobedarf Ltd, der Lieferant muss bleiben"):
        make()
    done(writer, made)
    assert order(writer, zoho)["status"] == "billed"


def test_what_does_not_come_along_is_named(muster, zoho):
    fields = [{"customfield_id": "X1", "label": "Kostenstelle", "value": "Lager"}]
    _, _, make = as_bill(muster, order(muster, zoho, discount=500.0, custom_fields=fields))
    assert "Nicht übernommen: Rabatt, Kostenstelle" in make().notes


def test_a_proposal_that_leaves_something_out(muster, zoho):
    old = order(muster, zoho)
    proposal = muster.masters.bill_from_order(old["purchaseorder_id"])
    proposal["bill"]["line_items"].pop()
    form, values, lines = from_order(old, proposal, muster.masters)
    made = build(form, {**values, "bill_number": "1"}, lines, muster.masters, muster.company)
    assert "Zoho nennt nicht alle Positionen von Bestellung BE-2026-005 als offen, bitte vergleichen" in made.notes
    for nothing in ({}, {"bill": {"line_items": [{**proposal["bill"]["line_items"][0], "quantity": 0}]}}):
        with pytest.raises(InputError, match="keine offenen Positionen"):
            from_order(old, nothing, muster.masters)


@pytest.mark.parametrize(
    "number, text",
    [
        ("BE-2026-001", "ist schon berechnet"),
        ("BE-2026-002", "gibt es keine Rechnung, ihr Status: storniert"),
        ("BE-2026-006", "ist noch ein Entwurf"),
    ],
)
def test_orders_that_cannot_be_billed(muster, zoho, number, text):
    with pytest.raises(InputError, match=f"{number} {text}"):
        from_order(order(muster, zoho, number), {}, muster.masters)


def test_an_order_changed_meanwhile_is_not_billed(writer, zoho):
    old = order(writer, zoho)
    _, _, make = as_bill(writer, old)
    made = make()
    review = writer.gate.review(made)
    zoho.of("muster").set_status("purchaseorders", old["purchaseorder_id"], "cancelled")
    with pytest.raises(GateError, match="Bestellung BE-2026-005 wurde in Zoho inzwischen geändert"):
        writer.gate.execute(made, review, review.word)
    assert zoho.writes() == []


def test_a_bill_without_its_order_is_reported(writer, zoho, monkeypatch):
    _, _, make = as_bill(writer, order(writer, zoho))
    made, books = make(), type(zoho.of("muster"))
    monkeypatch.setattr(books, "_check_orders", lambda _self, body, *_: body.update(purchaseorder_ids=[]))
    outcome = book(writer, made)
    assert (outcome.status, outcome.check) == (BOOKED, "weicht ab")
    assert outcome.differences == [
        "Bestellungen: BE-2026-005 fehlt",
        "Bestellung BE-2026-005 Status: berechnet erwartet, offen gefunden",
    ]


@pytest.mark.parametrize("kind, end", [("drop", "zeigt keine Buchung"), ("lost", "zeigt die Buchung")])
def test_the_order_tells_about_a_lost_answer(writer, zoho, kind, end):
    _, _, make = as_bill(writer, order(writer, zoho))
    zoho.faults.append(Fault(kind, "POST", "bills"))
    outcome = book(writer, make())
    assert outcome.status == UNCLEAR and outcome.check.endswith(f"Bestellung BE-2026-005 {end}")
    assert len(zoho.writes()) == 1


def test_the_bill_keeps_its_order_when_it_changes_and_frees_it_when_it_goes(writer, zoho):
    _, _, make = as_bill(writer, order(writer, zoho))
    new = done(writer, make())
    values, lines = load(FORMS["bill"], new, writer.masters)
    made = build(FORMS["bill"], {**values, "notes": "Neu"}, lines, writer.masters, writer.company, new)
    assert made.request.body["purchaseorder_ids"] == new["purchaseorder_ids"] and made.source is None
    again = done(writer, made)
    assert again["purchaseorder_ids"] == new["purchaseorder_ids"] and order(writer, zoho)["status"] == "billed"
    away = delete_plan(BILLS, again, writer.company)
    assert "Diese Rechnung gehört zu einer Bestellung." in away.notes[-1] and "wieder als offen" in away.notes[-1]
    assert book(writer, away).gone and order(writer, zoho)["status"] == "open"


# --- on the screen ---


async def on_order(ui, status):  # noqa: F811
    """The cursor on the first order with this status."""
    await ui.go("2.6")
    row = next(i for i, r in enumerate(ui.screen.rows) if r["status"] == status)
    await ui.keys(*["down"] * row)
    return ui.screen.rows[row]


async def test_enter_an_order(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("2.6+")
    await ui.type("Savanne", "enter")
    assert isinstance(ui.screen, FormScreen) and ui.rows("#lines") == []  # nothing comes from an earlier one
    ui.screen.query_one("#f-delivery_date", Input).value = "31.12.2099"
    ui.screen.query_one("#f-tax_mode", Input).value = "netto"
    await ui.keys("f6")
    await ui.type("Hands", "enter")
    shown = {name: ui.screen.query_one(f"#f-{name}", Input).value for name in ("name", "account", "rate")}
    assert shown == {"name": "Handscanner", "account": "2010_Büromaterial", "rate": "180,00"}
    await ui.keys("f2", "f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    assert "als Entwurf" in ui.shown("#warnings") and "Liefertermin" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "stimmt überein" in ui.shown("#warnings")
    assert zoho.writes()[0].body["line_items"][0]["item_id"] == "I3"


async def test_an_order_becomes_a_bill(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    chosen = await on_order(ui, "open")
    number = chosen["purchaseorder_number"]
    assert "R In Eingangsrechnung umwandeln" in ui.shown("#codes") and "7 Mail senden" in ui.shown("#codes")
    await ui.keys("r", "enter")
    assert isinstance(ui.screen, FormScreen) and "Eingangsrechnung" in ui.top(), ui.message()
    assert number in ui.shown("#line-title") and len(ui.rows("#lines")) == 2
    assert ui.screen.query_one("#f-reference_number", Input).value == number
    assert ui.screen.query_one("#f-due_date", Input).value  # by the terms of the vendor
    await ui.keys("f2")
    assert "Nummer fehlt" in ui.message()
    ui.screen.query_one("#f-bill_number", Input).value = "SB/5000"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    assert f"{number}, " in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")
    assert zoho.writes()[0].body["purchaseorder_ids"] == [chosen["purchaseorder_id"]]
    await ui.keys("f12")
    row = next(r for r in ui.screen.rows if r["purchaseorder_id"] == chosen["purchaseorder_id"])
    assert isinstance(ui.screen, ListScreen) and row["status"] == "billed"
    await ui.keys("f12")
    await ui.go("2.1")
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and number in str(ui.rows("#section-2"))


async def test_what_cannot_become_a_bill(ui):  # noqa: F811
    await on_order(ui, "draft")
    await ui.keys("r", "enter")
    assert isinstance(ui.screen, ListScreen) and "ist noch ein Entwurf" in ui.message()
    await ui.keys("f9")
    texts = [text for _, text in ui.screen.actions]
    assert "In Eingangsrechnung umwandeln" not in texts and {"Öffnen (ohne Mail)", "Mail senden"} <= set(texts)
    await ui.keys("f12", "f12")
    await on_order(ui, "cancelled")
    await ui.keys("f9")
    texts = [text for _, text in ui.screen.actions]
    assert not {"In Eingangsrechnung umwandeln", "Mail senden", "Endgültig stornieren"} & set(texts)


async def test_send_an_order_from_its_record(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    chosen = await on_order(ui, "draft")
    await ui.keys("5", "enter", "f9")
    await choose(ui, "Mail senden")
    assert isinstance(ui.screen, MailScreen) and f"{chosen['purchaseorder_number']} per Mail senden" in ui.top()
    await ui.keys("f2")
    await ui.type("MUSTER SENDEN", "enter")
    assert "GESENDET" in ui.shown("#warnings") and zoho.of("muster").mails[0]["purchaseorder_number"]
    await ui.keys("f12", "f9")
    assert "In Eingangsrechnung umwandeln" in [text for _, text in ui.screen.actions]
