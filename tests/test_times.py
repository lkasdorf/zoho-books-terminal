"""The timesheet: the grid of a week, its bookings through the gate, and the screen."""

from dataclasses import replace
from datetime import date

import pytest
from textual.coordinate import Coordinate
from textual.widgets import DataTable, Input

from test_ui import Driver, ui, writing  # noqa: F401  the fixtures
from zohoterm import i18n
from zohoterm.api import ApiError, Reply
from zohoterm.config import Settings
from zohoterm.demo.server import Fault
from zohoterm.masters import Choice
from zohoterm.times import PATH, Row, clock, load_week, parse_hours, settle, week_batch
from zohoterm.ui.app import MenuScreen, ZohoTerminal
from zohoterm.ui.dialogs import ChoiceDialog, MenuDialog, TextDialog
from zohoterm.ui.lists import ListScreen
from zohoterm.ui.week import FIRST, WeekPreview, WeekScreen
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

MONDAY = date(2026, 6, 8)  # the week before the one of the rebuilt Zoho, full of hours that are not invoiced


def week_of(session, monday=MONDAY, user=None):
    return load_week(session.client, session.masters, user or session.masters.choices("users")[0], monday)


def row_of(week, task, billable=True):
    (row,) = [row for row in week.rows if row.task == task and row.billable is billable]
    return row


def hours(week):
    return {(row.project, row.task): [clock(c.minutes) if c.minutes else "" for c in row.cells] for row in week.rows}


def batch_of(session, week):
    return week_batch(week, session.client, session.company)


def book(session, week, typed=None):
    changes, batch = batch_of(session, week)
    review = session.gate.review_all(batch)
    outcomes = session.gate.execute_all(batch, review, typed or review.word)
    settle(changes, outcomes)
    return outcomes


def entries(zoho):
    return zoho.of("muster").table("books", PATH)


# --- hours ---


@pytest.mark.parametrize(
    "typed, minutes",
    [("8", 480), ("8:30", 510), ("8,5", 510), ("8.5", 510), ("0,25", 15), (",5", 30), ("7.75", 465), ("08:05", 485)]
    + [("24", 1440), ("0", 0), ("", 0), ("0:00", 0), ("0,1", 6)],
)
def test_hours_as_people_type_them(typed, minutes):
    assert parse_hours(typed) == minutes


@pytest.mark.parametrize("typed", ["8:3", "8:60", "830", "25", "24:01", "8,", ",", ":30", "-1", "acht", "1,2,3"])
def test_what_is_no_time_is_refused(typed):
    with pytest.raises(InputError):
        parse_hours(typed)


def test_half_past_eight_with_a_dot_is_not_guessed():
    with pytest.raises(InputError, match="08:30 oder 08:18"):
        parse_hours("8.30")
    assert parse_hours("8,25") == 495 and parse_hours("8,50") == 510  # nobody means these as minutes


# --- the grid ---


def test_a_week_as_a_grid(muster, zoho):
    week = week_of(muster)
    assert hours(week) == {
        ("Bootshaus", "Wartung"): ["", "", "03:30", "02:45", "", "", ""],
        ("Leuchtturm", "Abstimmung"): ["01:00", "", "", "", "00:45", "", ""],
        ("Leuchtturm", "Umsetzung"): ["06:30", "07:15", "04:00", "05:00", "06:00", "", ""],
    }
    assert clock(week.total()) == "36:45" == clock(week.before) and clock(week.total(2)) == "07:30"
    assert week.number == 24 and week.changes() == []
    (asked,) = [s for s in zoho.seen if s.path == PATH]
    assert asked.params["from_date"] == "2026-05-11" and asked.params["to_date"] == "2026-06-14"
    assert (asked.params["user_id"], asked.params["filter_by"]) == ("U1", "Date.All")


def test_the_tasks_of_the_last_weeks_stand_ready(muster, zoho):
    week = week_of(muster, date(2026, 6, 22))
    assert [(row.project, row.task) for row in week.rows] == [
        ("Bootshaus", "Wartung"),
        ("Leuchtturm", "Abstimmung"),
        ("Leuchtturm", "Umsetzung"),
    ]
    assert week.total() == 0 and week.changes() == []
    zoho.of("muster").table("books", "projects")["PR2"]["status"] = "inactive"
    muster.masters.reload()
    assert {row.project for row in week_of(muster, date(2026, 6, 22)).rows} == {"Leuchtturm"}
    assert "Bootshaus" in {row.project for row in week_of(muster).rows}  # hours that are there are never hidden
    assert week_of(muster, date(2026, 9, 7)).rows == []


def test_two_entries_for_a_task_on_one_day(muster, zoho):
    books = zoho.of("muster")
    base = {"project_id": "PR1", "task_id": "TA2", "user_id": "U1", "log_time": "00:30"}
    for day, note in ((8, "Anruf"), (9, "Anruf")):
        books.create("books", PATH, {**base, "log_date": f"2026-06-{day:02}", "notes": note})
    books.create("books", PATH, {**base, "log_date": "2026-06-09", "notes": "", "is_billable": False})
    week = week_of(muster)
    rows = [row for row in week.rows if row.task == "Umsetzung"]
    assert [row.billable for row in rows] == [True, True, False]
    assert [clock(c.minutes) for c in rows[1].cells[:3]] == ["00:30", "00:30", "00:00"]  # the note keeps them together
    assert week.billable == week.total() - 30


def test_hours_of_others_never_come_in(muster, monkeypatch):
    """Even if Zoho ignored what it is asked for."""
    pages = muster.client.pages

    def careless(path, key, params=None, product="books"):
        rows = list(pages(path, key, None if path == PATH else params, product))
        return iter([{**r, "user_id": "U9"} if r.get("log_date") == "2026-06-08" else r for r in rows])

    monkeypatch.setattr(muster.client, "pages", careless)
    week = week_of(muster)
    assert week.total(0) == 0 and clock(week.total()) == "29:15"


# --- booking ---


def test_new_changed_and_deleted_hours_go_out_together(writer, zoho):
    week = week_of(writer)
    work, talk = row_of(week, "Umsetzung"), row_of(week, "Abstimmung")
    work.cells[5].minutes, work.cells[5].notes = 90, "Nachtrag"
    work.cells[0].minutes = 7 * 60
    talk.cells[0].minutes = 0
    talk.cells[4].notes = "Rückblick und Plan"
    assert [(c.row.task, c.day, c.kind) for c in week.changes()] == [
        ("Umsetzung", 0, "geändert"),
        ("Abstimmung", 4, "geändert"),
        ("Umsetzung", 5, "neu"),
        ("Abstimmung", 0, "gelöscht"),
    ]
    _, batch = batch_of(writer, week)
    assert dict(batch.preview)["Einträge"] == "1 neu, 2 geändert, 1 gelöscht"
    assert dict(batch.preview)["Stunden der Woche"] == "37:45, bisher 36:45"
    assert batch.table[1][:5] == ("Mo 08.06.2026", "Leuchtturm", "Umsetzung", "06:30", "07:00")
    assert [line[-1] for line in batch.table[1:]] == ["geändert: Stunden", "geändert: Notiz", "neu", "gelöscht"]
    assert any("nicht zurücknehmen" in note for note in batch.notes)
    review = writer.gate.review_all(batch)
    assert review.word == "MUSTER LÖSCHEN" and not zoho.writes()

    outcomes = book(writer, week)
    assert [o.status for o in outcomes] == [BOOKED] * 4 and not any(o.differences for o in outcomes)
    assert [(s.method, s.path) for s in zoho.writes()] == [
        ("PUT", f"{PATH}/{outcomes[0].record_id}"),
        ("PUT", f"{PATH}/{outcomes[1].record_id}"),
        ("POST", PATH),
        ("DELETE", f"{PATH}/{outcomes[3].record_id}"),
    ]
    assert zoho.writes()[2].body == {
        "project_id": "PR1",
        "task_id": "TA2",
        "user_id": "U1",
        "log_date": "2026-06-13",
        "log_time": "01:30",
        "is_billable": True,
        "notes": "Nachtrag",
    }
    assert week.changes() == [] and hours(week) == hours(week_of(writer))
    steps = [e["schritt"] for e in writer.gate.log.entries()]
    assert steps == ["gesendet", "ergebnis", "zurückgelesen"] * 4
    assert writer.gate.log.entries()[0]["vorher"]["log_time"] == "06:30"


def test_the_token_is_tested_once_for_the_whole_week(writer, zoho):
    week = week_of(writer)
    for day in (0, 1, 2):
        row_of(week, "Wartung").cells[day].minutes += 60
    zoho.seen.clear()
    assert len(book(writer, week)) == 3
    assert [s.path for s in zoho.seen].count("organizations") == 1


def test_an_unchanged_week_books_nothing(writer):
    week = week_of(writer)
    row = row_of(week, "Umsetzung")
    row.cells[6].notes = "ohne Stunden"
    row.cells[0].minutes, row.cells[0].minutes = 60, row.cells[0].minutes  # there and back
    with pytest.raises(InputError, match="nichts zu buchen"):
        batch_of(writer, week)


def test_one_confirmation_is_good_for_one_time_and_one_week(writer, zoho):
    week = week_of(writer)
    row = row_of(week, "Umsetzung")
    row.cells[5].minutes = 60
    _, batch = batch_of(writer, week)
    review = writer.gate.review_all(batch)
    with pytest.raises(GateError, match="MUSTER"):
        writer.gate.execute_all(batch, review, "ja")
    row.cells[6].minutes = 60
    _, other = batch_of(writer, week)
    with pytest.raises(GateError, match="geändert"):
        writer.gate.execute_all(other, review, "MUSTER")
    assert not zoho.writes()
    assert len(writer.gate.execute_all(batch, review, "muster")) == 1
    with pytest.raises(GateError, match="verbraucht"):
        writer.gate.execute_all(batch, review, "MUSTER")
    writer.gate.switch_off()
    with pytest.raises(GateError, match="Lesemodus"):
        writer.gate.execute_all(other, writer.gate.review_all(other), "MUSTER")
    assert len(zoho.writes()) == 1


def test_the_first_refusal_ends_it(writer, zoho):
    week = week_of(writer)
    row = row_of(week, "Umsetzung")
    for day in (4, 5, 6):
        row.cells[day].minutes = 120
    zoho.faults.append(Fault("http_400", "POST", PATH))
    outcomes = book(writer, week)
    assert [o.status for o in outcomes] == [BOOKED, REFUSED] and outcomes[1].check == "nichts gebucht"
    assert [(c.day, c.kind) for c in week.changes()] == [(5, "neu"), (6, "neu")]  # still there to be booked
    assert [o.status for o in book(writer, week)] == [BOOKED, BOOKED]


def test_an_answer_that_got_lost(writer, zoho):
    week = week_of(writer)
    row = row_of(week, "Umsetzung")
    row.cells[5].minutes, row.cells[6].minutes = 60, 90
    zoho.faults.append(Fault("lost", "POST", PATH))
    (outcome,) = book(writer, week)
    assert outcome.status == UNCLEAR and "in Zoho gefunden: 13.06.2026 Leuchtturm, Umsetzung, 01:00" in outcome.check
    assert row.cells[5].lost and "nicht geklärt" in row.cells[5].locked
    assert [c.day for c in week.changes()] == [6]  # never sent a second time from here
    assert [o.status for o in book(writer, week)] == [BOOKED]
    assert clock(week_of(writer).total(5)) == "01:00" and len(zoho.writes()) == 2


def test_an_own_booking_does_not_pass_for_a_lost_one(writer, monkeypatch):
    """Two rows with the same task and day: the first is booked, the second gets lost on the way."""
    week = week_of(writer)
    first = row_of(week, "Umsetzung")
    second = replace(first, cells=[type(c)() for c in first.cells])
    week.rows.append(second)
    first.cells[5].minutes, second.cells[5].minutes = 60, 90
    _, batch = batch_of(writer, week)
    review, send, sent = writer.gate.review_all(batch), writer.client.transmit, []

    def second_is_lost(permit, token):
        sent.append(permit)
        return send(permit, token) if len(sent) == 1 else Reply(True, error="ReadTimeout")

    monkeypatch.setattr(writer.client, "transmit", second_is_lost)
    outcomes = writer.gate.execute_all(batch, review, review.word)
    assert [o.status for o in outcomes] == [BOOKED, UNCLEAR] and "nicht gefunden" in outcomes[1].check


def test_a_crash_halfway_keeps_what_is_known(writer, monkeypatch):
    week = week_of(writer)
    row = row_of(week, "Umsetzung")
    for day in (4, 5, 6):
        row.cells[day].minutes = 60
    calls, number = [], writer.gate._next_number

    def broken(digest):
        calls.append(digest)
        if len(calls) == 2:
            raise PermissionError("Protokoll gesperrt")
        return number(digest)

    monkeypatch.setattr(writer.gate, "_next_number", broken)
    outcomes = book(writer, week)
    assert [o.status for o in outcomes] == [BOOKED, UNCLEAR] and outcomes[1].message == "Protokoll gesperrt"
    assert row.cells[5].lost and [c.day for c in week.changes()] == [6]


def test_somebody_else_has_entered_the_same_day(writer, zoho):
    week = week_of(writer)
    row_of(week, "Umsetzung").cells[5].minutes = 60
    body = {"project_id": "PR1", "task_id": "TA2", "user_id": "U1", "log_date": "2026-06-13", "log_time": "02:00"}
    zoho.of("muster").create("books", PATH, body)
    _, batch = batch_of(writer, week)
    review = writer.gate.review_all(batch)
    assert review.duplicates == ["13.06.2026 Leuchtturm, Umsetzung, 02:00"] and review.word == "MUSTER DOPPELT"


@pytest.mark.parametrize("change", [{"notes": "anders"}, {"log_time": "01:00"}, {"billed_status": "invoiced"}])
def test_hours_that_were_changed_meanwhile(writer, zoho, change):
    week = week_of(writer)
    cell = row_of(week, "Umsetzung").cells[0]
    cell.minutes = 60 * 7
    record = entries(zoho)[cell.entry["time_entry_id"]]
    changes, batch = batch_of(writer, week)
    review = writer.gate.review_all(batch)
    record.update(change)
    (outcome,) = writer.gate.execute_all(batch, review, review.word)  # changed behind the preview
    assert outcome.status == REFUSED and "inzwischen geändert" in outcome.message and not zoho.writes()
    settle(changes, [outcome])
    with pytest.raises(InputError, match="08.06.2026 wurde in Zoho inzwischen geändert"):  # and before the next one
        batch_of(writer, week)


def test_begin_and_end(writer, zoho):
    cell = row_of(week_of(writer), "Umsetzung").cells[0]
    entries(zoho)[cell.entry["time_entry_id"]].update(begin_time="08:00", end_time="14:30", cost_rate=40.0)
    week = week_of(writer)
    cell = row_of(week, "Umsetzung").cells[0]
    cell.notes = "Nur der Text"
    _, batch = batch_of(writer, week)
    assert not batch.notes
    (outcome,) = book(writer, week)
    body = zoho.writes()[0].body
    assert (body["begin_time"], body["end_time"], body["cost_rate"]) == ("08:00", "14:30", 40.0)
    assert "log_time" not in body and not outcome.differences and outcome.record["log_time"] == "06:30"
    row_of(week, "Umsetzung").cells[0].minutes = 60
    _, batch = batch_of(writer, week)
    assert batch.notes == ("Mo 08.06.2026: Beginn 08:00 und Ende 14:30 fallen weg, weil sich die Stunden ändern",)
    book(writer, week)
    assert zoho.writes()[1].body["log_time"] == "01:00" and "begin_time" not in zoho.writes()[1].body


def test_a_deviation_stops_too(writer, zoho, monkeypatch):
    week = week_of(writer)
    row = row_of(week, "Umsetzung")
    row.cells[5].minutes, row.cells[6].minutes = 60, 60
    books, keep = zoho.of("muster"), type(zoho.of("muster"))._hours
    monkeypatch.setattr(type(books), "_hours", lambda *a: {**keep(*a), "log_time": "01:15"})
    (outcome,) = book(writer, week)
    assert outcome.differences == ["Stunden: 01:00 erwartet, 01:15 gefunden"] and row.cells[5].lost


def test_a_row_can_be_made_not_billable(writer, zoho):
    week = week_of(writer)
    row_of(week, "Wartung").billable = False
    outcomes = book(writer, week)
    assert len(outcomes) == 2 and not any(o.differences for o in outcomes)
    assert [s.body["is_billable"] for s in zoho.writes()] == [False, False]
    assert clock(week_of(writer).billable) == "30:30"


def test_more_than_a_day_is_pointed_out(writer):
    week = week_of(writer)
    row_of(week, "Umsetzung").cells[0].minutes = 24 * 60
    assert "Mo 08.06.2026 hat zusammen 25:00 Stunden" in batch_of(writer, week)[1].notes


def test_invoiced_hours_are_locked(muster):
    week = week_of(muster, date(2026, 5, 18))
    assert week.rows and all(cell.locked for cell in week.cells() if cell.entry)
    timer = Row.of({"project_id": "1", "task_id": "2"})
    assert timer.billable and not timer.cells[0].locked


# --- the screen ---


@pytest.fixture
async def week(ui):  # noqa: F811
    await ui.go("5.4 10.06.2026")
    assert isinstance(ui.screen, WeekScreen)
    return ui


def cells(ui, row):  # noqa: F811
    return ui.rows("#week")[row][FIRST:]


async def test_the_week_on_the_screen(week, zoho):
    assert "Zeiterfassung KW 24" in week.top()
    assert "KW 24, 08.06.2026 bis 14.06.2026, Benutzer Demo Nutzer" in week.shown("#week-head")
    heads = [str(c.label) for c in week.screen.query_one("#week", DataTable).columns.values()]
    assert heads[FIRST:] == ["Mo 08", "Di 09", "Mi 10", "Do 11", "Fr 12", "Sa 13", "So 14", "Summe"]
    assert week.rows("#week")[0] == ["Bootshaus", "Wartung", "ja", "·", "·", "03:30", "02:45", "·", "·", "·", "06:15"]
    sums = week.shown("#week-sums").split("\n")
    assert sums[0].split() == ["Summe", "07:30", "07:15", "07:30", "07:45", "06:45", "36:45"]
    assert "davon abrechenbar 36:45" in sums[1]
    # the cursor starts on the day that was asked for
    about = week.shown("#week-cell")
    assert "Uferwind AG, Bootshaus, Wartung, abrechenbar" in about and "Umzug auf den neuen Rechner" in about
    await week.keys("down", "left")
    assert "Abstimmung" in week.shown("#week-cell") and "Di 09.06.2026" in week.shown("#week-cell")
    assert not zoho.writes()


async def test_the_sums_stand_below_their_days(week):
    table = week.screen.query_one("#week", DataTable)
    line = week.shown("#week-sums").split("\n")[0]
    edge = sum(column.width + 2 for column in list(table.columns.values())[: FIRST + 1])
    assert line[:edge].endswith("07:30 ") and len(line) == sum(column.width + 2 for column in table.columns.values())


async def test_the_cursor_stays_in_the_days(week):
    table = week.screen.query_one("#week", DataTable)
    await week.keys("home", "left")
    assert table.cursor_coordinate == Coordinate(0, FIRST)
    await week.keys("end", "right", "up")
    assert table.cursor_coordinate == Coordinate(0, FIRST + 6)
    await week.keys("tab")
    assert table.cursor_coordinate == Coordinate(1, FIRST)
    await week.keys("shift+tab", "down", "down", "down", "tab")
    assert table.cursor_coordinate == Coordinate(2, FIRST + 6)


async def test_typing_hours_and_booking_them(ui, zoho):  # noqa: F811
    await ui.go("8.2")
    await ui.go("5.4 08.06.2026")
    await ui.type("8")
    assert cells(ui, 0)[0] == "8_" and ui.screen.unsaved
    await ui.keys("enter")
    await ui.type("7:3")
    await ui.keys("enter")
    assert "Keine gültige Zeit" in ui.message() and cells(ui, 0)[1] == "7:3_"  # still there to be corrected
    await ui.keys("backspace")
    await ui.type("45", "f4")
    assert isinstance(ui.screen, TextDialog) and "Di 09.06.2026, Wartung" in ui.screen.title_text
    await ui.type("Kabel ziehen", "enter", "down", "down", "delete")
    assert cells(ui, 0)[:3] == ["08:00", "07:45", "03:30"] and "Kabel ziehen" not in ui.shown("#week-cell")
    assert "in Zoho 07:15" in ui.shown("#week-cell") and "3 noch nicht gebucht" in ui.shown("#week-sums")
    await ui.keys("f2")
    assert isinstance(ui.screen, WeekPreview) and not zoho.writes()
    assert [row[-1] for row in ui.rows("#plan-lines")] == ["neu", "neu", "gelöscht"]
    await ui.keys("f11")
    assert f"POST books/{PATH}" in ui.shown("#technical") and "DELETE" in ui.shown("#technical")
    await ui.type("muster", "enter")
    assert "MUSTER LÖSCHEN" in ui.message() and not zoho.writes()
    ui.screen.query_one("#word", Input).value = ""
    await ui.type("muster loeschen", "enter")
    assert [row[0] for row in ui.rows("#plan-lines")] == ["gebucht"] * 3
    assert "3 von 3 Einträgen gebucht" in ui.shown("#warnings") and len(zoho.writes()) == 3
    await ui.keys("f12")
    assert isinstance(ui.screen, WeekScreen) and not ui.screen.unsaved and "3 von 3" in ui.message()
    assert cells(ui, 0)[:3] == ["08:00", "07:45", "03:30"] and cells(ui, 2)[1] == "·"
    await ui.keys("up", "up")
    assert "Kabel ziehen" in ui.shown("#week-cell")
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen)


async def test_a_stop_halfway_on_the_screen(ui, zoho):  # noqa: F811
    await ui.go("8.2")
    await ui.go("5.4 08.06.2026")
    await ui.type("8", "enter")
    await ui.type("8", "enter")
    zoho.faults.append(Fault("http_400", "POST", PATH))
    await ui.keys("f2")
    await ui.type("muster", "enter")
    assert [row[0] for row in ui.rows("#plan-lines")] == ["abgelehnt", "nicht gesendet"]
    shown = ui.shown("#warnings")
    assert "0 von 2 Einträgen gebucht" in shown and "Der Rest ist nicht gesendet" in shown
    assert "Mo 08.06.2026, Bootshaus, Wartung" in shown and "Fault for the test" in shown
    await ui.keys("f12")
    assert "0 von 2" in ui.message() and "2 noch nicht gebucht" in ui.shown("#week-sums")
    zoho.faults.append(Fault("lost", "POST", PATH))
    await ui.keys("f2")
    await ui.type("muster", "enter")
    assert "nicht noch einmal buchen" in ui.shown("#warnings")
    await ui.keys("f12", "home")
    await ui.type("5")
    assert "nicht geklärt" in ui.message() and "1 noch nicht gebucht" in ui.shown("#week-sums")
    await ui.keys("f5")
    assert "nicht gebucht" in ui.message()
    await ui.keys("f5")
    assert cells(ui, 0)[:2] == ["08:00", "·"] and not ui.screen.unsaved


async def test_read_mode_shows_the_preview_only(week, zoho):
    await week.type("1", "f2")
    assert isinstance(week.screen, WeekPreview) and "Lesemodus" in str(week.screen.query_one("#ask").content)
    await week.keys("f12")
    assert week.screen.unsaved and not zoho.writes()


async def test_unsaved_hours_are_not_thrown_away_by_mistake(week):
    await week.type("9", "enter")
    for name in ("f7", "f8", "f5", "f12"):
        await week.keys(name)
        assert "KW 24" in week.top() and "nicht gebucht" in week.message(), name
    await week.keys("f3")
    assert isinstance(week.screen, WeekScreen) and "Mit F12 verlassen" in week.message()
    await week.type("1", "escape")  # only what is being typed
    assert "KW 24" in week.top() and cells(week, 0)[3] == "02:45"
    await week.keys("f8", "f8")
    assert "KW 25" in week.top() and cells(week, 0)[:2] == ["·", "·"]
    await week.keys("f7")
    assert "KW 24" in week.top() and cells(week, 0)[2] == "03:30"
    await week.keys("f3")
    assert isinstance(week.screen, MenuScreen)


async def test_a_new_row(week):
    await week.keys("f6")
    assert isinstance(week.screen, ChoiceDialog) and [c.label for c in week.screen.choices] == [
        "Bootshaus, Uferwind AG",
        "Leuchtturm, Nordlicht Beratung GmbH",
    ]
    await week.keys("enter")
    assert "Aufgabe in Bootshaus" in week.screen.title_text
    await week.type("Reise", "enter")
    assert week.rows("#week")[3][:3] == ["Bootshaus", "Reisezeit", "nein"]
    await week.type("1,5", "enter")
    assert cells(week, 3)[2] == "01:30" and "davon abrechenbar 36:45" in week.shown("#week-sums")
    await week.keys("f6", "enter")
    await week.type("Reise", "enter")
    assert len(week.rows("#week")) == 5  # the first is in use
    await week.keys("f6", "enter")
    await week.type("Reise", "enter")
    assert len(week.rows("#week")) == 5


async def test_more_for_a_row(week):
    await week.keys("f9")
    assert isinstance(week.screen, MenuDialog)
    await week.keys("2")
    assert week.rows("#week")[0][2] == "nein" and "2 noch nicht gebucht" in week.shown("#week-sums")
    await week.keys("f9", "3")
    week.screen.query_one(Input).value = "x" * 501
    await week.keys("enter")
    assert isinstance(week.screen, TextDialog)
    week.screen.query_one(Input).value = "Umzug"
    await week.keys("enter")
    assert [c.notes for c in week.screen.week.rows[0].cells if c.minutes] == ["Umzug", "Umzug"]
    await week.keys("f9", "1")
    assert isinstance(week.screen, WeekScreen) and "nicht gebucht" in week.message()
    await week.keys("f9", "1")
    await week.type("21.05.2026-", "enter")  # the day before, which is invoiced
    assert "KW 21" in week.top()
    await week.type("3")
    assert "schon abgerechnet" in week.message() and cells(week, 0)[2] == "03:30"
    await week.keys("f9", "2")
    assert "nicht mehr ändern" in week.message() and week.rows("#week")[0][2] == "ja"


async def test_another_user(week, zoho):
    zoho.of("muster").table("books", "users")["U3"]["status"] = "active"
    await week.keys("f5", "f9")
    assert week.screen.actions[-1][0] == "user"
    await week.keys("4")
    await week.type("Max", "enter")
    assert "Benutzer Max Muster" in week.shown("#week-head") and week.rows("#week") == []
    assert "F6" in week.message()
    for name in ("1", "enter", "f4", "delete", "tab", "down", "backspace"):  # nothing to work on
        await week.keys(name)
    await week.keys("f2")
    assert "nichts zu buchen" in week.message()


async def test_nobody_is_marked_as_the_owner_of_the_login(ui, zoho):  # noqa: F811
    users = zoho.of("muster").table("books", "users")
    users["U1"]["is_current_user"], users["U3"]["status"] = False, "active"
    await ui.go("5.4")
    assert isinstance(ui.screen, ChoiceDialog)
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen)


async def test_a_click_takes_what_was_typed(week):
    await week.type("6")
    await week.pilot.click("#week", offset=(40, 3))
    await week.settle()
    assert cells(week, 0)[2] == "06:00" and week.screen.table.cursor_coordinate.row == 2


async def test_a_small_window(world):
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(100, 24)) as pilot:
        ui = Driver(pilot)  # noqa: F811
        await ui.settle()
        await ui.go("5.4 10.06.2026")
        table = ui.screen.query_one("#week", DataTable)
        assert table.virtual_size.width <= table.size.width
        await ui.type("5", "enter")
        await pilot.resize_terminal(80, 24)
        await ui.settle()
        assert cells(ui, 0)[2] == "05:00" and table.cursor_coordinate.column == FIRST + 3


async def test_a_wrong_day_and_no_right(ui, zoho):  # noqa: F811
    await ui.go("5.4 99.99.")
    assert isinstance(ui.screen, MenuScreen) and "Kein gültiges Datum" in ui.message()
    ui.screen.query_one("#command", Input).value = ""
    zoho.faults.append(Fault("http_400", "GET", PATH))
    await ui.go("5.4")
    assert ui.screen.query_one("#message").has_class("error")
    await ui.keys("f2", "f4", "f6", "f9", "1", "f5")
    assert not ui.screen.query_one("#message").has_class("error") and ui.screen.week
    await ui.keys("f3")
    assert isinstance(ui.screen, MenuScreen)


async def test_the_words_for_the_menu(ui):  # noqa: F811
    await ui.go("zeiterf")
    assert isinstance(ui.screen, WeekScreen) and date.today().isocalendar().week == ui.screen.week.number
    await ui.keys("f12")
    await ui.go("5.3")
    assert isinstance(ui.screen, ListScreen)


def test_tasks_that_are_closed_are_not_offered(muster, zoho):
    zoho.of("muster").table("books", "projects")["PR1"]["tasks"][0]["status"] = "closed"
    assert [c.label for c in muster.masters.tasks("PR1")] == ["Umsetzung", "Abstimmung"]
    with pytest.raises(ApiError):
        muster.masters.tasks("PR9")
    assert isinstance(muster.masters.tasks("PR2")[0], Choice)


def test_the_log_is_the_same_in_both_languages(writer, zoho):
    week = week_of(writer)
    row_of(week, "Umsetzung").cells[5].minutes = 60
    _, german = batch_of(writer, week)
    i18n.use("en")
    _, english = batch_of(writer, week)
    assert german.digest == english.digest and english.table[1][0] == "Sa 2026-06-13"
