"""Fixed assets: entered as a draft, written down by Zoho, sold, written off or cancelled. And their types."""

from datetime import date
from decimal import Decimal

import pytest
from textual.widgets import Input

from test_expense_reports import at, choose, confirm
from test_forms import CASES, book, fill, fixed_day, plan  # noqa: F401, the day of the invented books
from test_projects import changed, done
from test_ui import ui, writing  # noqa: F401
from zohoterm import assets
from zohoterm.api import ApiError
from zohoterm.assets import by_year, sale_plan, sold_lines, sold_title, with_course, write_off_plan
from zohoterm.demo.server import Fault
from zohoterm.forms import FORMS, build, delete_plan, form_for, load, own_fields, read_field, status_plan
from zohoterm.modules import MODULES
from zohoterm.session import load_record
from zohoterm.ui.assets import SaleScreen, WriteOffScreen
from zohoterm.ui.booking import FormScreen, PreviewScreen
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.values import InputError, show
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

ASSETS, TYPES = MODULES["fixedassets"], MODULES["assettypes"]
LIFT = CASES["fixedasset"][0]


@pytest.fixture(autouse=True)
def same_day(monkeypatch, fixed_day):  # noqa: F811
    class Day(date):
        @classmethod
        def today(cls):
            return cls(2026, 6, 15)

    monkeypatch.setattr(assets, "date", Day)


def asset(session, number="F1"):
    return load_record(session, ASSETS, {"fixed_asset_id": number})


def kept(zoho, number="F1"):
    return zoho.of("muster").table("books", "fixedassets")[number]


def moved(session, number, wanted):
    """The plan for another status."""
    action = next(a for a in ASSETS.actions if a.path == f"status/{wanted}")
    return status_plan(ASSETS, action, asset(session, number), session.company)


def typed(session, form, **texts):
    return {f.key: read_field(f, texts[f.key], session.masters) for f in form.fields if f.key in texts}


def gone(session, number="F1", day="31.5.26", account="2070", reason="Unfall"):
    values = typed(session, assets.WRITE_OFF, date=day, account=account, reason=reason)
    return write_off_plan(asset(session, number), values, session.company)


def invoice(session, rate="2000", day="10.6.26", account="1500", sent=True):
    """An invoice for a van, in dollars like all of this customer."""
    module, head = MODULES["invoices"], {"customer": "Nordlicht", "date": day, "due_date": "30.6.26"}
    line = {"description": "Lieferwagen", "account": account, "rate": rate, "quantity": "1"}
    number = book(session, plan(session, "invoice", head, [line])).record_id
    if sent:
        action = next(a for a in module.actions if a.path == "status/sent")
        record = load_record(session, module, {"invoice_id": number})
        assert book(session, status_plan(module, action, record, session.company)).status == BOOKED
    return number


def sale(session, number="F1", account="4010", reason="Zu klein"):
    one = asset(session, number)
    lines = sold_lines(one, session.client)
    values = {"line": str(lines[0]["line"]["line_item_id"])}
    values |= typed(session, assets.SALE, account=account, reason=reason)
    return sale_plan(one, lines, values, session.company)


def booked(zoho, number="F1"):
    """What the ledger has of an asset, by account."""
    sums: dict[str, float] = {}
    for row in zoho.of("muster").postings():
        if row["transaction_id"] == number:
            sums[row["account_id"]] = round(
                sums.get(row["account_id"], 0) + row["debit_amount"] - row["credit_amount"], 2
            )
    return sums


# --- a new one ---


def test_a_new_asset_is_a_draft(writer, zoho):
    made = plan(writer, "fixedasset", LIFT)
    assert (made.request.method, made.request.path) == ("POST", "fixedassets")
    assert made.request.body == {
        "asset_name": "Gabelstapler",
        "fixed_asset_type_id": "AT1",
        "asset_account_id": "A1500",
        "asset_cost": 36000,
        "asset_purchase_date": "2026-03-01",
        "depreciation_method": "straight_line",
        "depreciation_frequency": "monthly",
        "computation_type": "prorata_basis",
        "total_life": 72,
        "expense_account_id": "A2070",
        "depreciation_account_id": "A1510",
        "depreciation_start_date": "2026-03-01",
        "dep_start_value": 36000,
        "salvage_value": 3600,
        "serial_no": "GS 17",
        "warranty_expiry_date": "2028-02-28",
        "description": "Zwei Tonnen",
        "notes": "Gebraucht",
    }  # the type has said how it is written down
    shown = dict(made.preview)
    assert shown["Abschreibung im Monat, etwa"] == "450,00" and shown["Währung"] == "TZS"
    assert "Zoho bucht noch nichts" in made.notes[0] and "schon einen Entwurf angelegt" in made.notes[1]
    record = done(writer, made).record
    assert record["status"] == "draft" and not booked(zoho, record["fixed_asset_id"])


def test_what_is_typed_counts_more_than_the_type(writer):
    texts = {"asset_name": "Regal", "total_life": "36", "type": "Büroausstattung", "asset_account": "1500"}
    made = plan(writer, "fixedasset", {**texts, "asset_purchase_date": "1.6.26", "asset_cost": "900"})
    body = made.request.body
    assert body["depreciation_method"] == "declining_method" and body["depreciation_percentage"] == 30
    assert body["total_life"] == 36 and "Abschreibung im Monat, etwa" not in dict(made.preview)
    done(writer, made)


def test_an_old_asset_starts_with_what_it_is_still_worth(writer, zoho):
    texts = {"asset_purchase_date": "1.3.23", "depreciation_start_date": "1.1.26", "dep_start_value": "20000"}
    made = plan(writer, "fixedasset", {**LIFT, **texts})
    assert made.request.body["dep_start_value"] == 20000
    number = done(writer, made).record_id
    done(writer, moved(writer, number, "active"))
    assert [row["valuation_date"] for row in kept(zoho, number)["history"][:2]] == ["2023-03-01", "2026-01-31"]


@pytest.mark.parametrize(
    "typed, problem",
    [
        ({"asset_cost": "0"}, "größer als null"),
        ({"asset_cost": "-5"}, "Anschaffungskosten"),
        ({"dep_start_value": "36000,01"}, r"höchstens die Anschaffungskosten betragen \(36.000,00\)"),
        ({"salvage_value": "36000"}, "Restwert muss kleiner sein"),
        ({"depreciation_start_date": "28.2.26"}, "nicht vor dem Kauf"),
        ({"asset_account": ""}, "Anlagekonto fehlt"),
        ({"depreciation_method": "degressiv"}, "Satz in Prozent fehlt"),
        ({"depreciation_method": "degressiv", "depreciation_percentage": "101"}, "höchstens 100 Prozent"),
    ],
)
def test_what_an_asset_needs(writer, typed, problem):
    with pytest.raises(InputError, match=problem):
        plan(writer, "fixedasset", {**LIFT, **typed})


def test_written_down_evenly_it_needs_a_time(writer):
    values, _ = fill(writer, "fixedasset", LIFT)
    with pytest.raises(InputError, match="Nutzungsdauer fehlt"):
        build(FORMS["fixedasset"], {**values, "total_life": None}, [], writer.masters, writer.company)


def test_the_same_asset_twice_is_found(writer):
    done(writer, plan(writer, "fixedasset", LIFT))
    other_name = plan(writer, "fixedasset", {**LIFT, "asset_name": "Stapler"})
    assert "Gabelstapler" in str(writer.gate.review(other_name).duplicates)
    another = plan(writer, "fixedasset", {**LIFT, "asset_name": "Hubwagen", "asset_cost": "800", "salvage_value": "0"})
    assert not writer.gate.review(another).duplicates


# --- custom fields ---


def test_the_form_has_the_custom_fields_of_the_company(writer, zoho):
    form = own_fields(FORMS["fixedasset"], writer.masters)
    place, plate = form.fields[-2:]
    assert (place.label, place.kind, dict(place.choices)) == ("Standort", "choice", {"Büro": "Büro", "Lager": "Lager"})
    assert (plate.label, plate.kind) == ("Kennzeichen", "text")
    values, _ = fill(writer, "fixedasset", LIFT)
    values |= {place.key: read_field(place, "büro", writer.masters), plate.key: "T 123"}
    made = build(form, values, [], writer.masters, writer.company)
    wanted = [{"customfield_id": "AF1", "value": "Büro"}, {"customfield_id": "AF2", "value": "T 123"}]
    assert made.request.body["custom_fields"] == wanted and dict(made.preview)["Standort"] == "Büro"
    number = done(writer, made).record_id

    # one is taken away, the other stays
    old = asset(writer, number)
    values, _ = load(form, old, writer.masters)
    assert values[place.key] == "Büro"
    del values[plate.key]
    made = build(form, values, [], writer.masters, writer.company, old)
    assert made.request.body["custom_fields"] == [
        {"customfield_id": "AF1", "value": "Büro"},
        {"customfield_id": "AF2", "value": ""},
    ]
    assert book(writer, made).status == BOOKED


def test_custom_fields_that_the_form_does_not_show_go_back(writer, zoho):
    kept(zoho, "F2")["custom_fields"] = [{"customfield_id": "AF1", "label": "Standort", "value": "Lager"}]
    made = changed(writer, ASSETS, asset(writer, "F2"), notes="Neu lackiert")
    assert made.request.body["custom_fields"] == [{"customfield_id": "AF1", "value": "Lager"}]
    done(writer, made)


def test_without_a_list_of_custom_fields_the_form_still_opens(writer, monkeypatch):
    def refuse(entity):
        raise ApiError("Invalid value passed for entity", 400, 4)

    monkeypatch.setattr(writer.masters, "_own_fields", refuse)
    assert own_fields(FORMS["fixedasset"], writer.masters).fields == FORMS["fixedasset"].fields


# --- changed, copied, deleted ---


def test_only_a_draft_can_be_changed(writer, zoho):
    made = changed(writer, ASSETS, asset(writer, "F2"), asset_cost="550000", salvage_value="50000")
    assert (made.request.method, made.request.path) == ("PUT", "fixedassets/F2")
    assert dict(made.preview)["Anschaffungskosten bisher"] == "600.000,00"
    record = done(writer, made).record
    assert (record["asset_cost"], record["status"], record["asset_number"]) == (550000, "draft", "AN-2")
    with pytest.raises(InputError, match="Die Anlage ist aktiv. Zoho ändert nur Entwürfe"):
        form_for(ASSETS, asset(writer))
    done(writer, moved(writer, "F1", "cancel"))
    with pytest.raises(InputError, match="Die Anlage ist storniert. Ändern geht erst"):
        form_for(ASSETS, asset(writer))


def test_what_is_written_off_follows_the_cost(writer, zoho):
    values, _ = load(FORMS["fixedasset"], asset(writer, "F2"), writer.masters)
    assert "dep_start_value" not in values  # as much as the asset has cost, so it is left empty
    kept(zoho, "F2")["dep_start_value"] = 200000
    values, _ = load(FORMS["fixedasset"], asset(writer, "F2"), writer.masters)
    assert values["dep_start_value"] == 200000


def test_a_copy_has_days_and_numbers_of_its_own(writer):
    old = {**asset(writer), "serial_no": "X 1", "warranty_expiry_date": "2027-01-31"}
    values, _ = load(form_for(ASSETS, old, copy=True), old, writer.masters, copy=True)
    assert values["asset_name"] == "Lieferwagen" and values["total_life"] == 72 and values["type"].id == "AT1"
    left_out = {"serial_no", "asset_purchase_date", "depreciation_start_date", "warranty_expiry_date"}
    assert not (left_out | {"dep_start_value"}) & set(values)


def test_somebody_else_has_done_something_with_the_asset(writer, zoho):
    """Zoho does not say when an asset was changed, but its status and its value tell."""
    made = gone(writer)
    review = writer.gate.review(made)
    kept(zoho)["current_asset_value"] -= 1000
    with pytest.raises(GateError, match="inzwischen geändert"):
        writer.gate.execute(made, review, review.word)
    assert not zoho.writes()


def test_an_asset_in_use_is_not_deleted(writer, zoho):
    with pytest.raises(InputError, match="Die Anlage ist aktiv. Zoho löscht nur Entwürfe und stornierte"):
        delete_plan(ASSETS, asset(writer), writer.company)
    made = delete_plan(ASSETS, asset(writer, "F2"), writer.company)
    assert "Der Kauf bleibt gebucht" in " ".join(made.notes)
    assert book(writer, made).status == BOOKED and "F2" not in zoho.of("muster").table("books", "fixedassets")


# --- written down by Zoho ---


def test_the_start_books_everything_since_the_first_day(writer, zoho):
    number = done(writer, plan(writer, "fixedasset", LIFT)).record_id
    made = moved(writer, number, "active")
    assert made.request.path == f"fixedassets/{number}/status/active"
    assert "sofort alle Abschreibungen ab dem 01.03.2026 bis heute" in made.notes[0]
    assert "löscht Zoho alle ihre Abschreibungen" in made.notes[1]
    record = done(writer, made).record
    assert record["status"] == "active" and record["current_asset_value"] == 34650  # March to May
    assert booked(zoho, number) == {"A2070": 1350, "A1510": -1350}
    course, problem = with_course(record, writer.client)
    assert not problem and [r["type"] for r in course["asset_history"]] == ["depreciation"] * 3 + ["acquisition"]
    assert [(r["year"], r["depreciated_value"]) for r in course["asset_forecast"]][:2] == [
        ("2026", Decimal(3150)),
        ("2027", Decimal(5400)),
    ]


def test_one_that_is_old_enough_is_written_down_completely(writer):
    done(
        writer,
        changed(
            writer,
            ASSETS,
            asset(writer, "F2"),
            asset_purchase_date="1.1.15",
            total_life="24",
            **{"depreciation_start_date": "1.1.15"},
        ),
    )
    record = done(writer, moved(writer, "F2", "active")).record
    assert record["status"] == "fully_depreciated" and record["current_asset_value"] == 0


def test_one_that_starts_later(writer):
    done(writer, changed(writer, ASSETS, asset(writer, "F2"), depreciation_start_date="1.7.26"))
    made = moved(writer, "F2", "active")
    assert made.notes[0] == "Zoho schreibt die Anlage ab dem 01.07.2026 von selbst ab."
    assert done(writer, made).record["current_asset_value"] == 600000


def test_a_forecast_by_year():
    rows = [
        {"valuation_date": "2027-01-31", "depreciated_value": 10, "current_value": 70},
        {"valuation_date": "2026-11-30", "depreciated_value": 10.5, "current_value": 90},
        {"valuation_date": "2026-12-31", "depreciated_value": 10, "current_value": 80},
    ]
    assert by_year(rows) == [
        {"year": "2026", "depreciated_value": Decimal("20.5"), "current_value": 80},
        {"year": "2027", "depreciated_value": Decimal(10), "current_value": 70},
    ]


def test_an_asset_is_shown_without_its_course_if_need_be(writer):
    class Broken:
        def pages(self, *_):
            raise ApiError("Zoho antwortet nicht", 500)

    one = asset(writer)
    shown, problem = with_course(one, Broken())
    assert shown == one and problem == "Der Verlauf ließ sich nicht laden: Zoho antwortet nicht"


# --- written off ---


def test_a_write_off_takes_the_book_value(writer, zoho):
    made = gone(writer)
    assert made.request.path == "fixedassets/F1/writeoff"
    assert made.request.body == {"date": "2026-05-31", "expense_account_id": "A2070", "reason": "Unfall"}
    assert "Die Abschreibungen bis zum 31.05.2026 bleiben" in made.notes[0]
    assert "nur über Stornieren" in made.notes[-1] and len(made.notes) == 2
    record = done(writer, made).record
    assert record["status"] == "write_off" and record["current_asset_value"] == 0
    with pytest.raises(InputError, match="Die Anlage ist ausgebucht, sie steht nicht mehr in den Büchern"):
        gone(writer)


def test_a_write_off_in_the_past_takes_depreciation_back(writer, zoho):
    last = asset(writer)["last_depreciation_date"]
    assert last == "2026-05-31"
    made = gone(writer, day="31.3.26")
    assert "Die Abschreibungen nach diesem Tag, zuletzt am 31.05.2026, löscht Zoho." in made.notes
    done(writer, made)
    days = [row["valuation_date"] for row in kept(zoho)["history"] if row["type"] == "depreciation"]
    assert max(days) == "2026-03-31"


@pytest.mark.parametrize(
    "number, typed, problem",
    [
        ("F2", {}, "noch ein Entwurf"),
        ("F1", {"reason": ""}, "Grund fehlt"),
        ("F1", {"day": "1.1.20"}, "vor dem Kauf"),
    ],
)
def test_what_a_write_off_needs(writer, number, typed, problem):
    with pytest.raises(InputError, match=problem):
        gone(writer, number, **typed)


def test_a_write_off_ahead_gets_a_word(writer):
    assert "Was Zoho dann tut, ist nicht dokumentiert" in " ".join(gone(writer, day="1.7.26").notes)


# --- sold ---


def test_a_sale_goes_with_an_invoice(writer, zoho):
    with pytest.raises(InputError, match="braucht eine Rechnung mit einer Position auf 1500_Fahrzeuge"):
        sale(writer)
    invoice(writer, sent=False)  # a draft books nothing, so the ledger does not know it
    with pytest.raises(InputError, match="braucht eine Rechnung"):
        sale(writer)
    invoice(writer, account="4010")
    with pytest.raises(InputError, match="braucht eine Rechnung"):
        sale(writer)
    number = invoice(writer)
    before = asset(writer)["current_asset_value"]
    made = sale(writer)
    assert made.request.path == "fixedassets/F1/sell"
    assert set(made.request.body) == {"expense_account_id", "invoice_id", "line_item_id", "reason"}
    assert made.request.body["invoice_id"] == number
    shown, worth = dict(made.preview), 2000 * 2500
    assert shown["Erlös"] == "5.000.000,00" and "10.06.2026, Nordlicht" in shown["Position"]
    assert Decimal(shown["Gewinn, etwa"].replace(".", "").replace(",", ".")) == Decimal(str(round(worth - before, 2)))
    assert "nimmt Zoho das Datum der Rechnung, 10.06.2026" in made.notes[0] and "nicht mehr ändern" in made.notes[1]
    record = done(writer, made).record
    assert record["status"] == "sold" and record["last_depreciation_date"] == "2026-06-10"
    went = record["associated_transactions"][0]  # Zoho names what left the books here, not the invoice's amount
    assert 0 < went["amount"] <= before and went["amount"] != worth
    columns = MODULES["fixedassets"].sections[0].columns
    assert [show(went[c.key], c.kind) for c in columns if c.title == "Vorgang"] == ["Anlagenverkauf"]
    assert next(c.key for c in columns if c.title == "Wert der Anlage") == "amount"

    # the invoice is bound to it now
    row = load_record(writer, MODULES["invoices"], {"invoice_id": number})
    outcome = book(writer, delete_plan(MODULES["invoices"], row, writer.company))
    assert outcome.status == REFUSED and "fixed asset" in outcome.message


def test_a_sale_below_the_book_value_is_a_loss(writer):
    invoice(writer, rate="100")
    assert "Verlust, etwa" in dict(sale(writer).preview)


def test_the_newest_invoice_comes_first(writer):
    invoice(writer, rate="1000", day="2.6.26"), invoice(writer, rate="1500", day="10.6.26")
    titles = [sold_title(one) for one in sold_lines(asset(writer), writer.client)]
    assert [title.split(", ")[1] for title in titles] == ["10.06.2026", "02.06.2026"]
    assert titles[0].endswith("Lieferwagen, 1.500,00 USD")


def test_an_asset_of_several_pieces_gets_a_word(writer, zoho):
    invoice(writer)
    kept(zoho)["current_quantity"] = 3
    assert "Die Anlage steht für 3 Stück" in " ".join(sale(writer).notes)


def test_a_lost_answer_is_looked_up_and_never_sent_again(writer, zoho):
    made = gone(writer)
    review = writer.gate.review(made)
    zoho.faults.append(Fault("lost", "POST", "fixedassets/F1/writeoff"))
    outcome = writer.gate.execute(made, review, review.word)
    assert outcome.status in (BOOKED, UNCLEAR) and kept(zoho)["status"] == "write_off"
    assert len(zoho.writes()) == 1


# --- cancelled ---


def test_cancelled_it_was_never_written_down(writer, zoho):
    number = done(writer, plan(writer, "fixedasset", LIFT)).record_id
    done(writer, moved(writer, number, "active"))
    assert booked(zoho, number)
    made = moved(writer, number, "cancel")
    assert "auch die aus früheren Jahren" in made.notes[0] and len(made.notes) == 1
    assert done(writer, made).record["status"] == "cancelled" and not booked(zoho, number)
    assert done(writer, moved(writer, number, "draft")).record["status"] == "draft"
    done(writer, changed(writer, ASSETS, asset(writer, number), total_life="48"))


def test_cancelled_after_it_was_written_off(writer, zoho):
    done(writer, gone(writer))
    made = moved(writer, "F1", "cancel")
    assert made.notes[1] == "Auch die Buchung der Ausbuchung löscht Zoho."
    assert done(writer, made).record["status"] == "cancelled" and not booked(zoho)


def test_cancelled_after_it_was_sold(writer, zoho):
    number = invoice(writer)
    done(writer, sale(writer))
    made = moved(writer, "F1", "cancel")
    assert "Auch die Buchung des Verkaufs löscht Zoho. Die Rechnung bleibt" in made.notes[1]
    assert done(writer, made).record["status"] == "cancelled" and not booked(zoho)
    assert booked(zoho, number)


# --- types ---


def types(session):
    return list(session.client.pages(TYPES.path, TYPES.list_key))


def one_type(session, name="Büroausstattung"):
    """As the program opens it: the row of the list and what Zoho tells its web page."""
    return load_record(session, TYPES, next(r for r in types(session) if r["fixed_asset_type_name"] == name))


def kept_type(zoho, number):
    return zoho.of("muster").table("books", "fixedassettypes")[number]


def without_details(monkeypatch, writer):
    """Zoho refuses the request of its web page, which is not documented."""
    get = writer.client.get

    def refusing(path, *more, **named):
        if path.startswith("fixedassettypes/"):
            raise ApiError("Invalid URL Passed", 404, 5)
        return get(path, *more, **named)

    monkeypatch.setattr(writer.client, "get", refusing)


def test_a_type_is_entered_changed_and_deleted(writer, zoho):
    made = plan(writer, "assettype", {"fixed_asset_type_name": "Werkzeug", "depreciation_method": "linear"})
    assert made.request.body == {"fixed_asset_type_name": "Werkzeug", "depreciation_method": "straight_line"}
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences and "stimmt überein" in outcome.check
    writer.masters.reload()
    old = next(row for row in types(writer) if row["fixed_asset_type_name"] == "Werkzeug")
    made = changed(writer, TYPES, old, total_life="24", expense_account="2070")
    assert made.request.path == f"fixedassettypes/{old['fixed_asset_type_id']}" and made.request.method == "PUT"
    assert made.request.body["total_life"] == 24 and "behalten ihre eigenen Angaben" in " ".join(made.notes)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences
    row = next(row for row in types(writer) if row["fixed_asset_type_name"] == "Werkzeug")
    assert row["expense_account_id"] == "A2070"
    outcome = book(writer, delete_plan(TYPES, row, writer.company))
    assert outcome.status == BOOKED and "nicht mehr vorhanden" in outcome.check and len(types(writer)) == 2


def test_a_type_somebody_else_has_changed(writer, zoho):
    old = one_type(writer)
    made = changed(writer, TYPES, old, depreciation_frequency="jährlich")
    review = writer.gate.review(made)
    kept_type(zoho, old["fixed_asset_type_id"])["total_life"] = 12
    with pytest.raises(GateError, match="inzwischen geändert"):
        writer.gate.execute(made, review, review.word)
    assert not zoho.writes()


def test_a_type_in_use_stays(writer, zoho):
    row = next(row for row in types(writer) if row["fixed_asset_type_name"] == "Fahrzeuge")
    made = delete_plan(TYPES, row, writer.company)
    assert "lehnt Zoho das Löschen ab" in " ".join(made.notes)
    assert book(writer, made).status == REFUSED and len(types(writer)) == 2


def test_a_type_that_zoho_keeps_otherwise_is_noticed(writer, zoho, monkeypatch):
    books = zoho.of("muster")
    make = books._asset_type
    monkeypatch.setattr(books, "_asset_type", lambda body, old: make({**body, "total_life": 12}, old))
    made = plan(writer, "assettype", {"fixed_asset_type_name": "Werkzeug", "total_life": "36"})
    outcome = book(writer, made)
    assert outcome.status == BOOKED and "Nutzungsdauer" in str(outcome.differences)


def test_the_form_of_a_type_shows_what_the_list_leaves_out(writer):
    assert not {"total_life", "depreciation_frequency", "computation_type"} & set(types(writer)[0])
    values, _ = load(FORMS["assettype"], one_type(writer, "Fahrzeuge"), writer.masters)
    assert (values["total_life"], values["depreciation_frequency"], values["computation_type"]) == (
        72,
        "monthly",
        "prorata_basis",
    )
    made = changed(writer, TYPES, one_type(writer, "Fahrzeuge"), total_life="60")
    assert dict(made.preview)["Nutzungsdauer bisher"] == "72"
    outcome = book(writer, made)
    assert outcome.check == "zurückgelesen, stimmt überein" and outcome.record_id == "AT1"


def test_what_zoho_does_not_name_of_a_type_is_not_called_checked(writer, zoho, monkeypatch):
    without_details(monkeypatch, writer)
    made = plan(writer, "assettype", {"fixed_asset_type_name": "Werkzeug", "total_life": "36"})
    outcome = book(writer, made)
    assert outcome.status == BOOKED and not outcome.differences
    assert outcome.check.endswith("nicht geprüft: Nutzungsdauer")
    made = changed(writer, TYPES, one_type(writer, "Werkzeug"), depreciation_method="linear")
    assert "total_life" not in made.request.body and "bleibt, wie es ist" in " ".join(made.notes)
    assert book(writer, made).status == BOOKED and kept_type(zoho, outcome.record_id)["total_life"] == 36


def test_a_zoho_that_does_not_answer_is_no_type_without_details(writer, monkeypatch):
    row = types(writer)[0]

    def busy(path, *more, **named):
        raise ApiError("too many requests", 429)

    monkeypatch.setattr(writer.client, "get", busy)
    with pytest.raises(ApiError):
        load_record(writer, TYPES, row)


def test_a_life_in_days_is_not_taken_for_months(writer, zoho, monkeypatch):
    kept_type(zoho, "AT1").update(total_life=730, total_life_basis="days")
    with pytest.raises(InputError, match="in Tagen"):
        form_for(TYPES, one_type(writer, "Fahrzeuge"))
    with pytest.raises(InputError, match="Nutzungsdauer fehlt"):
        plan(writer, "fixedasset", LIFT)  # the type fills in all but this
    made = plan(writer, "fixedasset", {**LIFT, "total_life": "24"})
    monkeypatch.setattr(zoho.of("muster"), "_worth", lambda asset, steps: asset.update(total_life_basis="days"))
    assert "gezählt in" in str(book(writer, made).differences)


def test_a_type_without_depreciation_belongs_to_zoho(writer, zoho):
    kept_type(zoho, "AT1")["depreciation_method"] = "non_depreciable"
    with pytest.raises(InputError, match="'non_depreciable' ist hier unbekannt"):
        form_for(TYPES, one_type(writer, "Fahrzeuge"))


# --- on the screen ---


async def test_an_asset_from_the_first_entry_to_its_write_off(writing, june):  # noqa: F811
    ui, zoho = writing, june  # noqa: F811
    await ui.go("4.3+")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == "fixedasset", ui.message()
    field = {f.spec.key: f for f in ui.screen.query(Input) if hasattr(f, "spec")}
    assert field["own_AF1"].spec.label == "Standort"
    await ui.type("Gabelstapler", "tab")
    await ui.type("Fahrzeuge", "tab")
    assert field["depreciation_method"].value == "linear" and not field["depreciation_percentage"].parent.display
    await ui.type("1500", "tab")
    await ui.type("1.3.26", "tab")
    assert field["depreciation_start_date"].value == "01.03.2026"
    await ui.type("36000", "tab")
    field["own_AF1"].focus()
    await ui.type("Lager", "f2")
    assert "Zoho bucht noch nichts" in ui.shown("#warnings"), ui.message()
    await confirm(ui)
    await ui.go("4.3")
    at(ui, "Gabelstapler")
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and "Entwurf" in ui.shown("#head"), ui.message()
    await ui.keys("f9")
    assert not [title for _, title in ui.screen.actions if title in ("Verkaufen", "Ausbuchen")]
    await choose(ui, "Abschreibung starten")
    await confirm(ui)
    assert "aktiv" in ui.shown("#head") and "34.500,00" in ui.shown("#head")
    courses = [ui.rows(f"#section-{i}") for i in range(len(ui.screen.query("DataTable")))]
    assert ["Abschreibung", "Anschaffung"] == sorted(
        {cell for rows in courses for row in rows for cell in row if cell in ("Abschreibung", "Anschaffung")}
    )
    await ui.keys("f2")
    assert isinstance(ui.screen, RecordScreen) and "Zoho ändert nur Entwürfe" in ui.message()
    await ui.keys("f9")
    assert not [title for _, title in ui.screen.actions if "schen" in title]
    await choose(ui, "Ausbuchen")
    assert isinstance(ui.screen, WriteOffScreen) and "Buchwert 34.500,00" in ui.shown("#facts")
    await ui.type("31.5.26", "tab")
    await ui.type("2070", "tab")
    await ui.type("Unfall", "f2")
    await confirm(ui)
    assert isinstance(ui.screen, RecordScreen) and "ausgebucht" in ui.shown("#head")
    assert [s.path.split("/")[-1] for s in zoho.writes()] == ["fixedassets", "active", "writeoff"]


async def test_an_asset_is_sold_from_the_list(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("4.3")
    at(ui, "Lieferwagen")
    await ui.keys("f9")
    await choose(ui, "Verkaufen")
    assert isinstance(ui.screen, ListScreen) and "braucht eine Rechnung" in ui.message()
    number = invoice(ui.app.session)
    await ui.keys("f9")
    await choose(ui, "Verkaufen")
    assert isinstance(ui.screen, SaleScreen), ui.message()
    line, account, _ = ui.screen.query(Input)
    assert "Nordlicht" in line.value
    account.focus()
    await ui.type("4010", "tab")
    await ui.type("Zu klein", "f2")
    assert isinstance(ui.screen, PreviewScreen) and "nicht mehr ändern" in ui.shown("#warnings")
    await confirm(ui)
    assert june.writes()[-1].body["invoice_id"] == number


async def test_types_of_assets(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("4.6")
    assert len(ui.rows()) == 2, ui.message()
    at(ui, "Büroausstattung")
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and "monatlich" in ui.shown("#head"), ui.message()
    await ui.keys("escape")
    at(ui, "Büroausstattung")
    await ui.keys("f9")
    await choose(ui, "Ändern")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == "assettype", ui.message()
    ui.screen.query_one("#f-total_life", Input).focus()
    await ui.type("48", "f2")
    await confirm(ui)
    assert isinstance(ui.screen, ListScreen)
    at(ui, "Büroausstattung")
    await ui.keys("f9")
    await choose(ui, "Löschen")
    assert isinstance(ui.screen, PreviewScreen)
    await ui.type("muster löschen", "enter")
    assert "nicht mehr vorhanden" in ui.shown("#warnings")
    await ui.keys("f12")
    assert len(ui.rows()) == 1
