"""Trips of Zoho Expense: entered with their parts, handed in, decided, closed and called off."""

import json
from dataclasses import replace

import pytest
from textual.widgets import Input

from test_expense_reports import at, choose, confirm, done
from test_forms import CASES, book, fixed_day, plan  # noqa: F401, the day of the invented books
from test_ui import ui, writing  # noqa: F401
from zohoterm import trips
from zohoterm.demo.server import Refusal
from zohoterm.forms import FORMS, build, delete_plan, form_for, load, read_field, status_plan
from zohoterm.modules import MODULES
from zohoterm.session import Query, load_page, load_record
from zohoterm.ui.booking import FormScreen, LineDialog, StepScreen
from zohoterm.ui.lists import RecordScreen
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, UNCLEAR, complaints

TRIPS = MODULES["ze_trips"]
AGREED, DRAFT, WAITING = "TR1", "TR2", "TR3"


def trip(session, number=DRAFT):
    return load_record(session, TRIPS, {"trip_id": number})


def stored(zoho, number=DRAFT):
    return zoho.of("muster").table("expense", "trips")[number]


def submit(session, number=DRAFT, **words):
    fields = {f.key: f for f in trips.SUBMIT.fields}
    values = {key: read_field(fields[key], text, session.masters) for key, text in words.items()}
    return trips.submit_plan(trip(session, number), values, session.company)


def act(session, key, number):
    action = next(a for a in TRIPS.actions if a.key == key)
    return status_plan(TRIPS, action, trip(session, number), session.company)


def change(session, number=DRAFT, **typed):
    old = trip(session, number)
    values, lines = load(FORMS["ze_trip"], old, session.masters)
    return values | typed, lines, old


# --- the trip itself ---


def test_every_way_to_travel_has_its_own_words(writer):
    made = plan(writer, "ze_trip", *CASES["ze_trip"])
    body = made.request.body
    assert (body["destination_country_code"], body["is_visa_required"]) == ("KE", True)
    assert body["budget"] == {"amount": 900000, "currency_id": "C-TZS"}
    flight, hotel, car, ferry = body["itineraries"]
    assert flight["flight"] == {
        "departure_airport_code": "DAR",
        "arrival_airport_code": "MBA",
        "departure_date": "2026-07-01",
    }
    assert hotel["hotel"] == {"city": "Mombasa", "check_in_date": "2026-07-01", "check_out_date": "2026-07-03"}
    assert car["car"] == {
        "pick_up_location": "Mombasa",
        "drop_off_location": "Diani",
        "pick_up_date": "2026-07-02",
        "drop_off_date": "2026-07-02",
    }
    assert ferry["travel_mode"] == "ferry" and ferry["ferry"]["departure_city"] == "Mombasa"
    assert hotel["description"] == "Am Hafen"
    record = done(writer, made)
    assert (record["start_date"], record["end_date"], record["status"]) == ("2026-07-01", "2026-07-03", "draft")


def test_a_trip_at_home_asks_for_neither_country_nor_visa(writer):
    made = plan(writer, "ze_trip", {"trip_name": "Besuch in Tanga", "travel_type": "inland"})
    assert made.request.body == {"trip_name": "Besuch in Tanga", "travel_type": "domestic"}
    assert "Währung" not in dict(made.preview)
    done(writer, made)


@pytest.mark.parametrize(
    ("head", "line", "message"),
    [
        ({"country": "Kenia"}, {}, "zwei Buchstaben"),
        ({"budget_amount": "-5"}, {}, "Budget darf nicht negativ sein"),
        ({}, {"origin": "Dar es Salaam"}, "Zeile 1: 'Dar es Salaam' ist kein Flughafen"),
        ({}, {"mode": "hotel", "place": "Mombasa", "to_day": "30.6.26"}, "Zeile 1: Das Ende liegt vor dem Beginn"),
        ({}, {"mode": "hotel", "to_day": "30.7.26"}, "Ort"),
    ],
)
def test_what_a_trip_refuses(writer, head, line, message):
    values, lines = CASES["ze_trip"]
    with pytest.raises(InputError, match=message):
        plan(writer, "ze_trip", {**values, **head}, ({**lines[0], **line},))


def test_parts_that_zoho_did_not_take_are_named(writer, monkeypatch):
    from zohoterm.demo.server import Books

    real = Books._trip
    monkeypatch.setattr(Books, "_trip", lambda self, body, old: real(self, {**body, "itineraries": []}, old))
    outcome = book(writer, plan(writer, "ze_trip", *CASES["ze_trip"]))
    told = " ".join(outcome.differences)
    assert outcome.status == BOOKED and "es fehlt Flug DAR, MBA" in told and "mit Ändern" in told


def test_a_trip_with_the_same_name_is_noticed(writer, zoho):
    values = {"trip_name": "messe in  Nairobi", "travel_type": "inland"}
    review = writer.gate.review(plan(writer, "ze_trip", values))
    assert len(review.duplicates) == 1 and "Entwurf" in review.duplicates[0]
    stored(zoho)["status"] = "cancelled"
    assert not writer.gate.review(plan(writer, "ze_trip", values)).duplicates


def test_a_change_sends_every_part_back(writer, zoho):
    stored(zoho)["itineraries"][0]["flight"].update(meal_type="vegetarian", seat_type="window")
    values, lines, old = change(writer, trip_name="Messe in Kenia")
    lines.append(
        {"mode": "hotel", "place": "Nairobi", "from_day": lines[0]["from_day"], "to_day": lines[0]["from_day"]}
    )
    made = build(FORMS["ze_trip"], values, lines, writer.masters, writer.company, old)
    first, second = made.request.body["itineraries"]
    assert first["itinerary_id"] == "TR2-1" and first["flight"]["meal_type"] == "vegetarian"
    assert "itinerary_id" not in second
    record = done(writer, made)
    assert record["trip_name"] == "Messe in Kenia" and len(record["itineraries"]) == 2
    assert record["itineraries"][0]["itinerary_id"] == "TR2-1"
    values, lines, old = change(writer, budget_amount=None)
    made = build(FORMS["ze_trip"], values, lines[1:], writer.masters, writer.company, old)
    assert any("Zoho löscht diese Abschnitte: Flug DAR, NBO" in n for n in made.notes)
    record = done(writer, made)
    assert record["budget"]["amount"] == 0 and [r["travel_mode"] for r in record["itineraries"]] == ["hotel"]


def test_the_old_words_of_zoho_for_hotel_and_car_are_understood(writer, zoho):
    row = stored(zoho, WAITING)
    row["status"] = "draft"
    row["itineraries"][0]["travel_mode"] = "by_road"
    values, lines, old = change(writer, WAITING)
    assert lines[0]["mode"] == "car" and lines[0]["origin"] == "Dodoma"
    values["trip_name"] = "Dodoma"
    made = build(FORMS["ze_trip"], values, lines, writer.masters, writer.company, old)
    assert made.request.body["itineraries"][0]["travel_mode"] == "by_road"
    row["itineraries"][0]["travel_mode"] = "rocket"
    with pytest.raises(InputError, match="von der Art 'rocket'"):
        load(FORMS["ze_trip"], trip(writer, WAITING), writer.masters)


def test_a_copy_has_no_days_yet(writer):
    _, lines = load(FORMS["ze_trip"], trip(writer, AGREED), writer.masters, copy=True)
    assert [line["mode"] for line in lines] == ["bus", "hotel"] and not any("from_day" in line for line in lines)


def test_only_a_trip_in_hand_is_changed_or_deleted(writer, zoho):
    for step in (lambda r: form_for(TRIPS, r), lambda r: delete_plan(TRIPS, r, writer.company)):
        with pytest.raises(InputError, match="Die Reise ist genehmigt"):
            step(trip(writer, AGREED))
    assert book(writer, delete_plan(TRIPS, trip(writer), writer.company)).status == BOOKED
    assert DRAFT not in zoho.of("muster").table("expense", "trips")


def test_the_list_of_trips_can_be_filtered(writer):
    def found(name):
        query = Query(filter_index=next(i for i, (title, _) in enumerate(TRIPS.filters) if title == name))
        return sorted(r["trip_id"] for r in load_page(writer, TRIPS, query).rows)

    assert found("Alle") == [AGREED, DRAFT, WAITING] and found("Genehmigt") == [AGREED]


# --- handed in, decided, over ---


def test_a_trip_is_submitted_and_taken_back(writer, zoho):
    made = submit(writer, approver="Frieda", cc="a@terminal.example, b@terminal.example")
    assert (made.request.path, made.request.form) == ("trips/TR2/submit", True)
    told = {"cc_mail_ids": ["a@terminal.example", "b@terminal.example"], "approver_id": "U4"}
    assert json.loads(made.request.body["JSONString"]) == told
    assert any("beschreibt diesen Schritt nicht" in n for n in made.notes) and len(made.table) == 2
    assert done(writer, made)["approver_name"] == "Frieda Freigabe"
    assert done(writer, act(writer, "recall", DRAFT))["status"] == "recalled"
    assert json.loads(submit(writer).request.body["JSONString"]) == {"cc_mail_ids": []}


def test_a_trip_without_parts_gets_a_word_before_it_goes_out(writer, zoho):
    word = "ohne Abschnitte nicht einreichen"
    assert not any(word in n for n in submit(writer).notes)
    stored(zoho)["itineraries"] = []
    assert any(word in n for n in submit(writer).notes)
    stored(zoho)["is_visa_required"] = True
    assert not any(word in n for n in submit(writer).notes)


def test_a_trip_of_a_colleague_is_rejected_approved_and_closed(writer, zoho):
    made = trips.reject_plan(trip(writer, WAITING), {"comments": "Zu teuer"}, writer.masters, writer.company)
    assert (made.request.form, made.request.body) == (True, {"comments": "Zu teuer"})
    assert done(writer, made)["status"] == "rejected" and zoho.of("muster").mails[-1]["comments"] == "Zu teuer"
    made = trips.approve_plan(trip(writer, WAITING), writer.masters, writer.company)
    assert made.notes == ("Zoho benachrichtigt die Person, die die Reise eingereicht hat.",)
    assert done(writer, made)["status"] == "approved"
    assert done(writer, act(writer, "close", WAITING))["status"] == "closed"
    assert done(writer, act(writer, "reopen", WAITING))["status"] == "approved"


def test_a_trip_is_called_off_with_a_reason(writer):
    with pytest.raises(InputError, match="Stornieren lässt sich nur eine, die schon eingereicht war"):
        trips.cancel_plan(trip(writer), {"comments": "x"}, writer.company)
    with pytest.raises(InputError, match="Grund"):
        trips.cancel_plan(trip(writer, AGREED), {"comments": ""}, writer.company)
    made = trips.cancel_plan(trip(writer, AGREED), {"comments": "Kunde hat abgesagt"}, writer.company)
    assert any("Vorschüsse zu dieser Reise bleiben stehen" in n for n in made.notes)
    assert ("Vorschüsse, nicht zurückgezahlt", "1") in made.preview
    gone = done(writer, made)
    assert gone["status"] == "cancelled" and gone["start_date"] == gone["end_date"] != made.before["start_date"]
    assert "itineraries" not in gone and len(gone["cancelled_itineraries"]) == len(made.before["itineraries"]) > 0
    _, lines = load(FORMS["ze_trip"], trip(writer, AGREED), writer.masters, copy=True)
    assert len(lines) == len(made.before["itineraries"])  # to plan it anew
    made = trips.cancel_plan(trip(writer, WAITING), {"comments": "x"}, writer.company)  # a trip without an advance
    assert not any("Vorschüss" in text for text in (*made.notes, *(name for name, _ in made.preview)))
    with pytest.raises(InputError, match="Die Reise ist storniert"):
        trips.approve_plan(trip(writer, AGREED), writer.masters, writer.company)


def test_an_error_inside_a_success_is_unclear(writer, zoho, monkeypatch):
    """Zoho's web page reads what is wrong with a trip from a list beside the success."""
    made = submit(writer)
    real = writer.client.transmit

    def transmit(*args):
        reply = real(*args)
        return replace(reply, body={**reply.body, "data": {"error_summary": [{"message": "Please add an itinerary."}]}})

    monkeypatch.setattr(writer.client, "transmit", transmit)
    outcome = book(writer, made)
    assert outcome.status == UNCLEAR and "Please add an itinerary." in outcome.message


@pytest.mark.parametrize(
    ("data", "told"),
    [
        (None, []),
        ("", []),
        ([], []),
        (["1", "2"], []),
        ([{"id": "1"}], []),
        ([{"id": "1", "message": " Not  allowed "}], ["Not allowed"]),
        ({"error_summary": "Add an itinerary"}, ["Add an itinerary"]),
        ({"error_summary": ["One", {"message": "Two"}]}, ["One", "Two"]),
        ({"trip_id": "1"}, []),
    ],
)
def test_only_words_count_as_a_complaint(data, told):
    assert complaints({"code": 0, "data": data}) == told


def test_the_demo_keeps_to_the_rules(zoho):
    books = zoho.of("muster")
    with pytest.raises(Refusal, match="itineraries"):
        books.change("expense", "trips", DRAFT, {"trip_name": "Ohne Abschnitte"})
    with pytest.raises(Refusal, match="cannot be deleted"):
        books.delete("expense", "trips", AGREED)
    with pytest.raises(Refusal, match="destination_country_code"):
        books.create("expense", "trips", {"trip_name": "X", "travel_type": "international"})


# --- on the screen ---


async def test_a_trip_is_entered_part_by_part(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.6+")
    assert isinstance(ui.screen, FormScreen), ui.message()

    def shown(key):
        return ui.screen.query_one(f"#f-{key}", Input)

    shown("trip_name").value = "Besuch in Nairobi"
    shown("travel_type").value = "Ausland"
    await ui.settle()
    shown("country").value = "KE"
    ui.screen.query_one("#lines").focus()
    await ui.keys("f6")
    assert isinstance(ui.screen, LineDialog)
    shown("mode").value = "Hotel"
    await ui.settle()
    for key, text in {"place": "Nairobi", "from_day": "1.7.26", "to_day": "3.7.26"}.items():
        shown(key).value = text
    await ui.keys("f2", "f6")
    shown("mode").value = "Flug"
    await ui.settle()
    for key, text in {"origin": "DAR", "destination": "NBO", "from_day": "1.7.26"}.items():
        shown(key).value = text
    await ui.keys("f2")
    assert [r[0] for r in ui.rows("#lines")] == ["Hotel", "Flug"]
    await ui.keys("f2")
    await confirm(ui)
    (sent,) = june.writes()
    assert [leg["travel_mode"] for leg in sent.body["itineraries"]] == ["hotel", "flight"]


async def test_a_trip_goes_its_way_with_f9(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.6")
    at(ui, "Messe in Nairobi")
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and "1.200.000,00" in ui.shown("#head")
    assert any("DAR" in cells and "NBO" in cells for cells in ui.rows("#section-0"))
    await ui.keys("f9")
    await choose(ui, "Einreichen")
    assert isinstance(ui.screen, StepScreen), ui.message()
    await ui.keys("f2")
    await confirm(ui)
    await ui.keys("f9")
    await choose(ui, "Zurückholen")
    await confirm(ui)
    await ui.keys("f9")
    await choose(ui, "Vorschuss dazu erfassen")
    assert isinstance(ui.screen, FormScreen) and "TRIP-00002" in ui.screen.query_one("#f-trip", Input).value
    ui.screen.query_one("#f-amount", Input).value = "50000"
    await ui.keys("f2")
    await confirm(ui)
    assert [s.path.rpartition("/")[2] for s in june.writes()] == ["submit", "recall", "advancepayments"]


async def test_an_agreed_trip_is_called_off(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.6")
    at(ui, "Kundenbesuch")
    await ui.keys("enter", "f9")
    await choose(ui, "stornieren")
    ui.screen.query_one("#f-comments", Input).value = "Kunde hat abgesagt"
    await ui.keys("f2")
    await confirm(ui)
    assert "storniert" in ui.shown("#head") and len(june.writes()) == 1
    assert not ui.screen.query_one("#title-0").display and ui.rows("#section-1")  # Zoho moves the parts
