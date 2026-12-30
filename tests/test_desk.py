"""What is waiting, and the main menu of a large window that shows it."""

import asyncio
from collections import Counter
from datetime import date
from decimal import Decimal
from itertools import combinations

import pytest
from textual.widgets import DataTable, Static

from test_i18n import left_over
from test_ui import Driver, cash, loaded
from test_writes import bill, book
from zohoterm import i18n
from zohoterm.config import OVERVIEW, ROOMY, VIEWS, ConfigError, Settings, load_settings, save_settings, save_view
from zohoterm.demo.server import FakeZoho, Fault
from zohoterm.modules import LISTS, menu_for
from zohoterm.session import DemoWorld, Query, load_rest
from zohoterm.ui import app as screens
from zohoterm.ui.app import CompanyScreen, MenuScreen, ZohoTerminal
from zohoterm.ui.desk import CHART, lay_out
from zohoterm.ui.lists import ListScreen
from zohoterm.values import days_until, show_amount
from zohoterm.work import PARTS, SOON, TASKS, load_work

LARGE, SMALL = (292, 84), (140, 40)
WORK = 8  # requests of the work of the first invented company
TASK = {task.key: task for task in TASKS}


@pytest.fixture
def world(tmp_path):
    """Books of today: what is overdue counts from the real date."""
    demo = DemoWorld(FakeZoho(date.today()).start(), tmp_path / "demo")
    yield demo
    demo.close()


# --- what is waiting ---


def test_the_work_is_what_the_lists_show(muster):
    work = load_work(muster)
    assert not work.problems and set(work.rows) == set(PARTS)
    assert all(work.of(task) for task in TASKS if task.urgency != "soon")  # that one depends on the day
    bills = next(n for n, (_, params) in enumerate(LISTS["due"].filters) if params.get("part") == "bills")
    open_bills = load_rest(muster, LISTS["due"], Query(filter_index=bills)).rows
    late = [r for r in open_bills if days_until(r["due_date"]) < 0]
    soon = [r for r in open_bills if 0 <= days_until(r["due_date"]) <= SOON]
    for key, rows in (("late_bills", late), ("soon_bills", soon)):
        assert sorted(r["bill_id"] for r in work.of(TASK[key])) == sorted(r["bill_id"] for r in rows)
    assert work.sums(TASK["late_bills"]) == {"TZS": sum(Decimal(str(r["balance"])) for r in late)}
    assert work.oldest(TASK["late_bills"]) == min(r["due_date"] for r in late)
    assert set(work.sums(TASK["late_invoices"])) == {"TZS", "USD"}  # never one sum of two currencies
    assert len(work.of(TASK["bank"])) == len(load_rest(muster, LISTS["banklines"], Query()).rows)


@pytest.mark.parametrize("key", ["late_invoices", "late_bills", "soon_bills"])
def test_every_task_names_a_filter_that_exists(key):
    task = TASK[key]
    assert any(params.get(task.choice[0]) == task.choice[1] for _, params in LISTS[task.opens].filters)


def test_one_list_that_fails_hides_no_other(muster, zoho):
    zoho.faults.append(Fault("http_500", "GET", "bankaccounts", times=99))
    work = load_work(muster)
    assert set(work.problems) == {"banklines"} and "500" in work.problems["banklines"]
    assert work.of(TASK["late_bills"]) and work.of(TASK["receipts"]) and work.of(TASK["bank"]) == []


# --- which part goes where ---


def groups(products=("books", "expense")):
    return [entries for _, entries in menu_for(products)]


@pytest.mark.parametrize("language", ["de", "en"])
@pytest.mark.parametrize("products", [("books",), ("books", "expense")])
@pytest.mark.parametrize("view", VIEWS)
def test_no_part_covers_another_in_any_window(language, products, view):
    i18n.use(language)
    entries, seen = groups(products), Counter()
    for width in range(100, 420, 7):
        for height in range(30, 130, 3):
            for rows in (0, 12, 300):
                for logo in ((0, 0), (40, 20), (48, 24), (90, 60)):
                    layout = lay_out(view, width, height, entries, dict.fromkeys(PARTS, rows), logo)
                    if layout is None:
                        continue
                    seen[layout.view] += 1
                    right, places = width - layout.menu - 2, layout.places
                    assert {"due", "cash"} < set(places) and places["cash"][3] >= CHART
                    assert ("todo" in places) is (layout.view == ROOMY)
                    assert "logo" not in places or logo[1] and places["logo"][3] >= logo[1]
                    for x, y, wide, high in places.values():
                        assert x >= 0 and y >= 0 and wide > 20 and high > 5 and x + wide <= right and y + high <= height
                    for (x, y, wide, high), (a, b, w, h) in combinations(places.values(), 2):
                        assert x + wide <= a or a + w <= x or y + high <= b or b + h <= y
    assert seen[view] and (view == ROOMY or seen[ROOMY])  # the roomy one steps in where the other has no room


@pytest.mark.parametrize("language", ["de", "en"])
def test_the_view_follows_the_window(language):
    i18n.use(language)

    def view(chosen, width, height):
        layout = lay_out(chosen, width, height, groups(), dict.fromkeys(PARTS, 10), (0, 0))
        return layout and (layout.view, layout.air)

    assert view(ROOMY, 290, 80) == (ROOMY, True) and view(OVERVIEW, 290, 80) == (OVERVIEW, False)
    assert view(ROOMY, 188, 52) == view(OVERVIEW, 188, 52) == (ROOMY, False)  # the same window with larger letters
    assert view(ROOMY, 138, 56) is view(OVERVIEW, 138, 56) is view(OVERVIEW, 290, 36) is None


# --- the setting ---


def test_saving_the_view_changes_nothing_else(companies):
    save_settings(Settings(companies=companies, access={"muster": "lesen"}, language="de"))
    before = load_settings()
    save_view(OVERVIEW)
    after = load_settings()
    assert (before.view, after.view) == ("", OVERVIEW)
    after.view = ""
    assert after == before


def test_an_unknown_view_is_explained(companies):
    path = save_view(ROOMY)
    path.write_text(path.read_text(encoding="utf-8").replace('"menue"', '"klein"'), encoding="utf-8")
    with pytest.raises(ConfigError, match="menue, uebersicht"):
        load_settings()


# --- the screen ---


async def ready(ui):
    """The menu once chart and work have finished loading."""
    await ui.settle()  # both begin once the connection stands
    for _ in range(3000):
        if not ui.screen.looking:
            break
        await asyncio.sleep(0.01)
    await cash(ui)
    return ui


async def until(ui, check):
    """Wait for the layout after a change, on a slow machine it comes late."""
    for _ in range(3000):
        if check():
            break
        await asyncio.sleep(0.01)
    await ui.settle()
    assert check()


def texts(ui) -> dict[str, str]:
    """What stands in each part that is shown."""
    parts = [w for w in ui.screen.query("#start > *") if w.display]
    return {w.id: "\n".join(str(s.content) for s in w.query(Static)) or str(getattr(w, "content", "")) for w in parts}


def frames(ui) -> list[str]:
    shown = [w for w in ui.screen.query(".group, .panel, #cash") if w.display]
    return [text for w in shown for text in (w.border_title, w.border_subtitle) if text]


def terminal(world, size=LARGE, company="muster", **settings):
    return ZohoTerminal(Settings(**settings), world, company).run_test(size=size)


async def test_the_roomy_view(world, zoho):
    async with terminal(world) as pilot:
        ui = await ready(Driver(pilot))
        shown = texts(ui)
        assert set(shown) == {"todo", "logo", "due", "banklines", "cash"} and ui.screen.layout_.air
        assert len(zoho.seen) == 14 + WORK
        work = load_work(ui.app.session)
        for task in TASKS:
            line = next(x for x in shown["todo"].split("\n") if x.startswith(task.number + " "))
            assert task.title in line and f" {len(work.of(task))} " in line
            assert all(show_amount(value) in line for value in work.sums(task).values() if value)
        assert "Nordlicht Beratung GmbH" in shown["due"] and "Kontoführung" in shown["banklines"]
        assert "Veränderung" in shown["cash"] and "Cashflow" in frames(ui) and "Zu erledigen" in frames(ui)
        menu = ui.screen.query_one("#menu")
        assert menu.max_scroll_y == 0 and "8.7" in str(ui.screen.query(".group").last(Static).content)
        assert ui.screen.query_one("#command").region.bottom <= LARGE[1] - 2


async def test_the_overview(world, zoho):
    async with terminal(world, view=OVERVIEW) as pilot:
        ui = await ready(Driver(pilot))
        shown = texts(ui)
        assert set(shown) == {*TASK, *PARTS, "logo", "cash"} and len(zoho.seen) == 14 + WORK
        work = load_work(ui.app.session)
        assert shown["late_invoices"].count("\n") <= 1 and "USD" in shown["late_invoices"]
        assert ui.screen.query_one("#late_bills").has_class("late")
        assert not ui.screen.query_one("#soon_bills").has_class("late")
        assert all(len(shown[p].split("\n")) >= len(work.rows[p]) for p in PARTS)
        assert ui.screen.query_one("#menu").max_scroll_y == 0


@pytest.mark.parametrize("way", ["f4", "8.7"])
async def test_the_view_is_switched_and_kept(world, zoho, companies, way):
    async with terminal(world) as pilot:
        ui = await ready(Driver(pilot))
        asked, press = len(zoho.seen), lambda: ui.keys("f4") if way == "f4" else ui.go("8.7")
        await press()
        assert ui.screen.layout_.view == OVERVIEW == load_settings().view and "late_bills" in texts(ui)
        assert "█" in texts(ui)["cash"]
        await until(ui, lambda: 60 < ui.screen.query_one("#cash").region.bottom <= LARGE[1] - 3)
        await press()
        assert ui.screen.layout_.view == ROOMY == load_settings().view and "todo" in texts(ui)
        assert len(zoho.seen) == asked  # painted again, not fetched again


async def test_a_view_that_cannot_be_saved_still_counts(world, monkeypatch):
    def broken(view):
        raise OSError("voll")

    monkeypatch.setattr(screens, "save_view", broken)
    async with terminal(world) as pilot:
        ui = await ready(Driver(pilot))
        await ui.keys("f4")
        assert ui.screen.layout_.view == OVERVIEW and "nur für diesen Lauf" in ui.message()


async def test_a_window_too_small_for_the_other_view_says_so(world, companies):
    async with terminal(world, (190, 56), view=OVERVIEW) as pilot:
        ui = await ready(Driver(pilot))
        assert ui.screen.layout_.view == ROOMY and set(texts(ui)) == {"todo", "due", "cash"}
        await ui.keys("f4")
        assert "Übersicht" in ui.message() and "zu klein" in ui.message()
        assert ui.app.settings.view == OVERVIEW and load_settings().view == ""  # the choice stays for a larger one
        await pilot.resize_terminal(*LARGE)
        await until(ui, lambda: ui.screen.layout_.view == OVERVIEW)
        await pilot.resize_terminal(*SMALL)
        await until(ui, lambda: not ui.screen.layout_)
        await ui.go("8.7")
        assert "zu klein" in ui.message() and ui.screen.layout_ is None


async def test_the_menu_changes_with_the_window(world, zoho):
    async with terminal(world, SMALL) as pilot:
        ui = await ready(Driver(pilot))
        places = [g.region for g in ui.screen.query(".group")]
        assert set(texts(ui)) == {"cash"} and len(zoho.seen) == 14 and frames(ui) == []
        await pilot.resize_terminal(*LARGE)
        await until(ui, lambda: ui.screen.layout_)
        await ready(ui)
        assert {"todo", "due"} < set(texts(ui)) and len(zoho.seen) == 14 + WORK
        await pilot.resize_terminal(*SMALL)
        await until(ui, lambda: [g.region for g in ui.screen.query(".group")] == places)
        assert set(texts(ui)) == {"cash"}
        assert "█" in await cash(ui) and frames(ui) == []
        assert "[b]" not in str(ui.screen.query(".group").first(Static).render())


@pytest.mark.parametrize("size", [(80, 60), (111, 70), (112, 50), (140, 40), (292, 40)])
@pytest.mark.parametrize("company", ["muster", "beispiel"])
async def test_the_counted_height_of_the_small_menu_is_the_real_one(world, size, company):
    async with terminal(world, size, company) as pilot:
        ui = Driver(pilot)
        await until(ui, lambda: ui.screen.query(".group").last().region.height)
        assert not ui.screen.layout_
        assert ui.screen.lines() == max(group.virtual_region.bottom for group in ui.screen.query(".group"))


async def test_the_company_choice_loads_the_work_of_a_large_window(world, zoho):
    async with terminal(world, company="") as pilot:
        ui = Driver(pilot)
        await loaded(ui)
        assert isinstance(ui.screen, CompanyScreen)
        asked = len(zoho.seen)
        assert asked > 28 + WORK
        await ui.keys("1")
        await ready(ui)
        assert "Überfällige Rechnungen" in texts(ui)["todo"] and len(zoho.seen) == asked
        await ui.keys("f5")
        await ready(ui)
        assert len(zoho.seen) == asked + 14 + WORK
        await ui.keys("f12", "2")
        await ready(ui)
        assert not ui.screen.trouble and len(zoho.seen) == asked + 14 + WORK
        assert not any("7 Expense" in text for text in frames(ui))


async def test_a_click_opens_the_rows_behind_a_line(world):
    async with terminal(world) as pilot:
        ui = await ready(Driver(pilot))
        for task in TASKS:
            count = len(ui.screen.work.of(task))
            y = next(y for y, found in ui.screen.query_one("#todo").tasks.items() if found is task)
            await pilot.click("#todo", offset=(12, y + 1))
            await ui.settle()
            assert isinstance(ui.screen, ListScreen) and ui.screen.module.key == (task.opens or task.part)
            shown = ui.screen.query_one(DataTable).row_count
            assert shown >= count if task.key == "soon_bills" else shown == count
            await ui.keys("f12")
        await pilot.click("#banklines", offset=(12, 5))
        await ui.settle()
        assert ui.screen.module.key == "banklines"
        await ui.keys("f12", "f4")
        await until(ui, lambda: ui.screen.query_one("#late_bills").region.width)
        await pilot.click("#late_bills", offset=(5, 3))
        await ui.settle()
        assert ui.screen.module.key == "bills" and ui.rows()


async def test_a_booking_makes_the_figures_old(world, zoho):
    async with terminal(world) as pilot:
        ui = await ready(Driver(pilot))
        await ui.go("2.1")
        await ui.keys("f12")
        await ready(ui)
        asked = sum(s.path == "bills" for s in zoho.seen)
        await ui.go("2.1")
        ui.app.session.gate.switch_on()
        assert book(ui.app.session, bill(ui.app.session)).status == "gebucht"
        before = sum(s.path == "bills" for s in zoho.seen)
        await ui.keys("f12")
        await ready(ui)
        assert isinstance(ui.screen, MenuScreen) and sum(s.path == "bills" for s in zoho.seen) == before + 2 > asked


async def test_a_list_that_fails_says_so_in_its_place(world, zoho):
    async with terminal(world) as pilot:
        ui = await ready(Driver(pilot))
        zoho.faults.append(Fault("http_500", "GET", "bankaccounts", times=99))
        await ui.keys("f5")
        await ready(ui)
        shown = texts(ui)
        assert "nicht geladen" in shown["banklines"] and "500" in shown["todo"]
        assert "Überfällige Rechnungen" in shown["todo"] and "Nordlicht" in shown["due"]
        await ui.keys("f4")
        assert "nicht geladen" in texts(ui)["bank"]


async def test_no_connection_stands_in_every_frame(world, zoho, monkeypatch):
    async with terminal(world) as pilot:
        ui = await ready(Driver(pilot))
        zoho.faults.append(Fault("http_500", "GET", "organizations", times=99))
        await ui.keys("f5")
        await ready(ui)
        shown = texts(ui)
        assert all("keine Verbindung" in shown[part] for part in ("todo", "due", "banklines", "cash"))
        zoho.faults.clear()
        await ui.keys("f5")
        await ready(ui)
        assert not any("keine Verbindung" in text for text in texts(ui).values())


async def test_more_rows_than_room_are_counted(world):
    async with terminal(world, (190, 46)) as pilot:
        ui = await ready(Driver(pilot))
        due = ui.screen.query_one("#due")
        ui.screen.work.rows["due"] *= 9
        due.paint()
        lines = str(due.content).split("\n")
        rows = len(ui.screen.work.rows["due"])
        assert len(lines) == due.size.height and lines[-1] == f"und {rows - len(lines) + 2} weitere, alle mit 3.4"


async def test_what_has_no_room_is_named(world):
    async with terminal(world, (185, 50)) as pilot:
        ui = await ready(Driver(pilot))
        row = next(r for r in ui.screen.work.rows["due"] if "invoice_id" in r)
        for code in ("CHF", "DKK", "GBP", "KES", "NOK", "SEK", "ZAR"):
            ui.screen.work.rows["due"].append({**row, "currency_code": code, "balance": 12345678.9})
        todo = ui.screen.query_one("#todo")
        todo.paint()
        head = str(todo.content).split("\n")[0]
        assert todo.border_subtitle.startswith("ohne Platz: ") and "TZS" in head
        assert all((code in head) != (code in todo.border_subtitle) for code in ("CHF", "KES", "ZAR"))


@pytest.mark.parametrize("view", VIEWS)
async def test_both_views_in_english(world, view):
    i18n.use("en")
    async with terminal(world, view=view) as pilot:
        ui = await ready(Driver(pilot))
        german = {text for text, english in i18n.ENGLISH.items() if text != english} - set(i18n.ENGLISH.values())
        invented = {str(value) for rows in ui.screen.work.rows.values() for row in rows for value in row.values()}
        assert ui.screen.layout_.view == view and set(left_over(ui.screen)) <= invented
        assert not german & {text.strip() for text in frames(ui)} and "Due dates" in frames(ui)
        await ui.keys("f2")
        assert "Fälligkeiten" in frames(ui) and "Whg" in texts(ui)["due"]
