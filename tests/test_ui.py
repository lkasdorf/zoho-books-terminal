"""The screens, driven by keys against the rebuilt Zoho."""

import asyncio
import re
import threading
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest
from openpyxl import load_workbook
from textual.widgets import Checkbox, DataTable, Input, OptionList, Select, Static, TextArea

from zohoterm import __version__, ahead, modules, session, values
from zohoterm.api import ApiError, ZohoClient
from zohoterm.cashflow import MONTHS
from zohoterm.config import READ, Settings
from zohoterm.demo.server import Fault
from zohoterm.masters import fold
from zohoterm.modules import MENU, MODULES
from zohoterm.secrets import SecretsError
from zohoterm.ui import booking, cashchart
from zohoterm.ui.app import CompanyScreen, LogScreen, MenuScreen, ReportScreen, ZohoTerminal
from zohoterm.ui.base import key as bound
from zohoterm.ui.booking import FormScreen, LineDialog, MailScreen, PreviewScreen, RefundScreen, SetOffScreen
from zohoterm.ui.dialogs import ChoiceDialog, MenuDialog, PeriodDialog, QueryDialog, TextDialog, TextView
from zohoterm.ui.lists import ListScreen, ReceiptScreen, RecordScreen, SearchScreen

NAMES = {".": "full_stop", "+": "plus", " ": "space", "/": "slash", "-": "minus", ",": "comma", "*": "asterisk"}


class Driver:
    """Types like a person and waits until the screen has finished its work."""

    def __init__(self, pilot):
        self.pilot, self.app = pilot, pilot.app

    @property
    def screen(self):
        return self.app.screen

    def busy(self) -> bool:
        return any(getattr(s, "working", False) for s in self.app.screen_stack)

    async def settle(self):
        await self.pilot.pause()
        for _ in range(3000):  # a slow machine gets half a minute
            if not self.busy():
                await self.pilot.pause()
                if not self.busy():  # a screen that has just been opened starts its work only when it is mounted
                    break
            await asyncio.sleep(0.01)

    async def keys(self, *keys):
        for name in keys:
            await self.pilot.press(name)
            await self.settle()

    async def type(self, text, *then):
        await self.pilot.press(*[NAMES.get(ch, ch) for ch in text])
        await self.keys(*then)

    async def go(self, command):
        await self.type(command, "enter")

    def message(self):
        return str(self.screen.query_one("#message", Static).content)

    def shown(self, selector):
        return str(self.screen.query_one(selector, Static).content)

    def top(self):
        return self.shown("#top")

    def rows(self, selector="#table"):
        table = self.screen.query_one(selector, DataTable)
        return [[str(cell) for cell in table.get_row_at(i)] for i in range(table.row_count)]


def fetched(zoho) -> int:
    """How many requests, without the one for the name in the head line, which comes when it comes."""
    return sum(s.path != "users" for s in zoho.seen)


@pytest.fixture
async def ui(world):
    app = ZohoTerminal(Settings(), world, "muster")
    async with app.run_test(size=(140, 40)) as pilot:
        driver = Driver(pilot)
        await driver.settle()
        assert isinstance(app.screen, MenuScreen)
        yield driver


@pytest.fixture
async def writing(ui):
    await ui.go("8.2")
    assert "SCHREIBEN" in ui.top() and ui.screen.query_one("#top").has_class("writing")
    return ui


# --- start, menu and moving around ---


async def test_company_choice_and_back(world):
    async with ZohoTerminal(Settings(), world).run_test(size=(140, 40)) as pilot:
        ui = Driver(pilot)
        assert isinstance(ui.screen, CompanyScreen)
        await ui.keys("2")
        assert "Beispiel" in ui.top() and "7.1" not in ui.screen.entries
        await ui.go("8.2")
        first = ui.app.session
        assert first.gate.write_mode
        await ui.keys("f12")
        assert isinstance(ui.screen, CompanyScreen) and ui.app.session is None and not first.gate.write_mode
        await ui.keys("1")
        assert "Muster" in ui.top() and "LESEN" in ui.top()


async def named(ui):
    """The head line once the name has come."""
    for _ in range(3000):
        if ui.screen.user:
            break
        await asyncio.sleep(0.01)
    return ui.top()


async def test_the_menu_names_version_and_user(ui, zoho):
    top = await named(ui)
    assert top.startswith(f" ZOHO TERMINAL {__version__}  Muster ") and " Demo Nutzer  LESEN  " in top
    assert len(top) == 140 and "Hauptmenü" in top
    await ui.keys("f5")
    assert sum(s.path == "users" for s in zoho.seen) == 1  # asked once for each company
    await ui.go("2.1")
    assert __version__ not in ui.top() and "Demo Nutzer" not in ui.top()


@pytest.mark.parametrize(
    "width, version, user", [(120, True, True), (90, True, False), (80, True, False), (70, False, False)]
)
async def test_a_narrow_window_leaves_out_the_user_first(world, width, version, user):
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(width, 40)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        top = await named(ui)
        assert (__version__ in top, "Demo Nutzer" in top) == (version, user)
        assert ("Hauptmenü" in top) is (width >= 90) and "LESEN" in top and len(top) == width


async def test_a_login_that_may_not_read_the_users_has_no_name(world, zoho):
    zoho.faults.append(Fault("http_500", "GET", "users", times=99))
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(140, 40)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        for _ in range(3000):
            if sum(s.path == "users" for s in zoho.seen) == 4:
                break
            await asyncio.sleep(0.01)
        await ui.settle()
        assert __version__ in ui.top() and ui.screen.user == "" and "Lesemodus" in ui.message()


async def test_without_a_company_the_way_is_shown():
    async with ZohoTerminal(Settings()).run_test() as pilot:
        ui = Driver(pilot)
        await ui.keys("1", "enter")
        assert isinstance(ui.screen, CompanyScreen) and "einrichten" in str(ui.screen.query_one("#codes").render())


@pytest.mark.parametrize(
    "access, hint", [({"muster": "lesen"}, True), ({"muster": "lesen", "beispiel": "lesen"}, False)]
)
async def test_the_release_hint_only_shows_while_a_company_is_locked(companies, access, hint):
    async with ZohoTerminal(Settings(access, companies=companies)).run_test() as pilot:
        assert ("freigabe" in Driver(pilot).shown("#codes")) is hint


def test_a_windows_path_works_inside_wsl(monkeypatch):
    monkeypatch.setattr(values, "WINDOWS", False)
    assert Path(values.clean_path('"C:\\Belege\\Rechnung 1.pdf"')) == Path("/mnt/c/Belege/Rechnung 1.pdf")
    assert Path(values.clean_path("/home/muster/a.pdf")) == Path("/home/muster/a.pdf")


def logo(ui):
    """The logo on the screen as plain text, empty while it is hidden."""
    widget = ui.screen.query_one("#logo", Static)
    return str(widget.content) if widget.display else ""


async def test_the_start_shows_the_logo_of_the_chosen_company(world):
    app = ZohoTerminal(Settings(), world)
    async with app.run_test(size=(140, 60)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        first, box = logo(ui), ui.screen.query_one("#companies").region
        assert abs(box.x - (140 - box.right)) <= 1
        await ui.keys("down")
        assert "█" in first and "█" in logo(ui) and logo(ui) != first
        await ui.keys("enter")
        assert isinstance(ui.screen, MenuScreen) and "█" in logo(ui) and logo(ui) != first
        assert ui.screen.query_one("#command").region.bottom <= 58
        await pilot.resize_terminal(140, 24)
        await ui.settle()
        assert logo(ui) == ""
        await ui.keys("f12")
        assert logo(ui) == "" and ui.screen.query_one("#companies").region.bottom < 22
        await pilot.resize_terminal(140, 60)
        await ui.settle()
        assert "█" in logo(ui)


async def cash(ui):
    """The chart in the menu once it has finished loading."""
    chart = ui.screen.chart
    for _ in range(3000):
        if not chart.busy:
            break
        await asyncio.sleep(0.01)
    await ui.settle()
    return str(chart.content)


async def test_the_menu_shows_the_cash_flow(ui, zoho):
    text = await cash(ui)
    lines = text.split("\n")
    assert ui.screen.chart.display and "TZS" in lines[0] and "█" in text and "Achtung" not in text
    today = date.today()
    assert f"{today:%d.%m.%Y}: " in lines[-1] and "Veränderung: " in lines[-1] and MONTHS[today.month - 1] in lines[-2]
    zoho.seen.clear()
    await ui.keys("f5")
    assert await cash(ui) == text and sum(s.path == "reports/cashflow" for s in zoho.seen) == 13
    await ui.go("2.1")
    ui.app.session.client.written += 1  # a booking: the chart asks for nothing, but says that it is older
    zoho.seen.clear()
    await ui.keys("f12")
    assert "vor der letzten Buchung" in await cash(ui) and not any("cashflow" in s.path for s in zoho.seen)
    await ui.keys("f5")
    assert await cash(ui) == text


async def test_a_small_window_asks_for_no_cash_flow(world, zoho):
    def flows():
        return [s for s in zoho.seen if s.path == "reports/cashflow"]

    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(100, 24)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        assert not ui.screen.chart.display and not flows()
        await ui.keys("f5")
        assert not flows()
        await pilot.resize_terminal(140, 60)
        await ui.settle()
        assert "█" in await cash(ui) and ui.screen.query_one("#command").region.bottom <= 58


async def test_the_menu_works_without_the_cash_flow(ui, monkeypatch):
    await cash(ui)
    get, held = ui.app.session.client.get, threading.Event()

    def slow(path, *args, **kwargs):
        if path == "reports/cashflow":
            held.wait(20)
            raise ApiError("Zoho meldet HTTP 500")
        return get(path, *args, **kwargs)

    monkeypatch.setattr(ui.app.session.client, "get", slow)
    await ui.keys("f5")
    assert "wird geladen" in str(ui.screen.chart.content)
    await ui.go("2.1")
    assert isinstance(ui.screen, ListScreen) and ui.rows()
    held.set()
    await ui.keys("f12")
    assert "HTTP 500" in await cash(ui) and "F5" in str(ui.screen.chart.content)
    assert not ui.screen.query_one("#message").has_class("error")


async def test_leaving_the_company_while_the_cash_flow_loads(world, monkeypatch):
    held, history = threading.Event(), cashchart.cash_history
    monkeypatch.setattr(ahead, "cash_history", lambda *a: held.wait(20) and history(*a))
    async with ZohoTerminal(Settings(), world).run_test(size=(140, 40)) as pilot:
        ui = Driver(pilot)
        await ui.keys("1")
        assert ui.screen.chart.busy
        await ui.keys("f12")
        held.set()
        await asyncio.sleep(0.3)
        await ui.settle()
        assert isinstance(ui.screen, CompanyScreen)
        await ui.keys("2")
        assert "USD" in await cash(ui)


@pytest.mark.parametrize("content", [None, b"\xff\xfe\x00", b""])
async def test_a_broken_logo_stops_nothing(companies, tmp_path, content):
    path = tmp_path / "logo.ans"
    if content is not None:
        path.write_bytes(content)
    broken = {"muster": replace(companies["muster"], logo=str(path))}
    async with ZohoTerminal(Settings(companies=broken)).run_test(size=(140, 60)) as pilot:
        assert logo(Driver(pilot)) == ""


async def test_the_menu_does_not_wait_for_the_connection(companies, monkeypatch):
    held, asked = threading.Event(), []

    def slow(company):
        asked.append(company.key)
        held.wait(20)
        raise SecretsError("pass-cli konnte 'Secret' nicht lesen")

    monkeypatch.setattr(session, "read_credentials", slow)
    released = Settings({"muster": "schreiben"}, companies=companies)
    async with ZohoTerminal(released, None, "muster").run_test(size=(140, 50)) as pilot:
        ui = Driver(pilot)
        for _ in range(500):
            if isinstance(ui.screen, MenuScreen) and asked:
                break
            await asyncio.sleep(0.01)
        assert isinstance(ui.screen, MenuScreen) and "aufgebaut" in ui.message()
        await pilot.press("8", "full_stop", "2", "enter")
        await pilot.pause()
        assert "SCHREIBEN" in ui.top()
        held.set()
        await ui.settle()
        assert "nicht lesen" in ui.message() and ui.screen.query_one("#message").has_class("error")
        # the chart did not ask four more times
        assert asked == ["muster"] and "keine Verbindung" in await cash(ui)
        monkeypatch.setattr(ui.app.session.client, "get", lambda *a, **k: {})
        await ui.keys("f5")  # after signing in
        assert "Schreibmodus" in ui.message() and "keine Verbindung" not in await cash(ui)


async def loaded(ui):
    """Wait until everything is fetched that the company choice fetches ahead."""
    for _ in range(3000):
        if not any(a.busy for a in ui.app.loads):
            break
        await asyncio.sleep(0.01)
    await ui.settle()


async def test_the_choice_of_the_company_already_loads(world, zoho):
    async with ZohoTerminal(Settings(), world).run_test(size=(140, 50)) as pilot:
        ui = Driver(pilot)
        await loaded(ui)
        assert isinstance(ui.screen, CompanyScreen) and "sind geladen" in ui.message()
        paths = [s.path for s in zoho.seen]
        assert paths.count("organizations") == 2 and paths.count("reports/cashflow") == 26 and len(paths) == 28
        await ui.keys("1")
        assert "Muster" in ui.top() and "█" in await cash(ui) and "Lesemodus" in ui.message()
        assert fetched(zoho) == 28
        await ui.keys("f5")  # fetches again
        assert "█" in await cash(ui) and fetched(zoho) == 28 + 14
        await ui.keys("f12", "2")
        assert "Beispiel" in ui.top() and "█" in await cash(ui) and fetched(zoho) == 28 + 14
        await ui.keys("f12", "2")  # good for one time only
        assert "█" in await cash(ui) and fetched(zoho) == 28 + 28


async def test_an_early_choice_joins_the_running_load(world, zoho, monkeypatch):
    held, get = threading.Event(), ZohoClient.get
    monkeypatch.setattr(ZohoClient, "get", lambda *a, **k: held.wait(20) and get(*a, **k))
    async with ZohoTerminal(Settings(), world).run_test(size=(140, 50)) as pilot:
        ui = Driver(pilot)
        assert "schon geladen" in ui.message()
        await pilot.press("1")
        for _ in range(500):
            if isinstance(ui.screen, MenuScreen):
                break
            await asyncio.sleep(0.01)
        assert isinstance(ui.screen, MenuScreen) and "aufgebaut" in ui.message()
        held.set()
        await ui.settle()
        assert "█" in await cash(ui)
        await loaded(ui)
        assert fetched(zoho) == 28


async def test_a_small_window_loads_no_chart_ahead(world, zoho):
    async with ZohoTerminal(Settings(), world).run_test(size=(100, 24)) as pilot:
        await loaded(Driver(pilot))
        assert [s.path for s in zoho.seen] == ["organizations"] * 2


async def test_nothing_is_asked_for_a_locked_company(companies, monkeypatch):
    asked = []

    def refuse(company):
        asked.append(company.key)
        raise SecretsError("nicht angemeldet")

    monkeypatch.setattr(session, "read_credentials", refuse)
    async with ZohoTerminal(Settings({"muster": "lesen"}, companies=companies)).run_test(size=(140, 50)) as pilot:
        ui = Driver(pilot)
        await loaded(ui)
        assert asked == ["muster"] and "nicht angemeldet" in ui.message()
        await ui.keys("1")  # tries again
        assert isinstance(ui.screen, MenuScreen) and asked == ["muster"] * 2
        assert "F5 versucht es noch einmal" in ui.message()


async def test_old_figures_are_fetched_again(world, zoho, monkeypatch):
    async with ZohoTerminal(Settings(), world).run_test(size=(140, 50)) as pilot:
        ui = Driver(pilot)
        await loaded(ui)
        monkeypatch.setattr(ahead, "FRESH", -1)
        await ui.keys("1")
        assert "█" in await cash(ui) and fetched(zoho) == 28 + 14


async def test_a_locked_company_stays_shut(companies, zoho):
    async with ZohoTerminal(Settings(companies=companies)).run_test() as pilot:
        ui = Driver(pilot)
        await ui.keys("1")
        assert isinstance(ui.screen, CompanyScreen) and "gesperrt" in ui.message() and "freigabe muster" in ui.message()
        assert zoho.seen == [] and zoho.token_requests == 0


LISTS = [(e.number, e.what) for _, group in MENU for e in group if e.what.startswith(("list:", "report:"))]


@pytest.mark.parametrize("group", range(1, 8))
async def test_every_menu_entry_opens(june, ui, group):
    for number, what in [x for x in LISTS if x[0].startswith(f"{group}.")]:
        await ui.go(number)
        kind, name = what.split(":")
        if name in ("account", "statement"):
            assert isinstance(ui.screen, ChoiceDialog)
            await ui.type("Hausbank", "enter")
        elif name in ("vendoraccount", "customeraccount"):
            assert isinstance(ui.screen, ChoiceDialog)
            await ui.keys("enter")
        assert isinstance(ui.screen, ListScreen if kind == "list" else ReportScreen), number
        assert ui.rows() or "Zoho hat nichts geliefert" in ui.message(), number
        assert not ui.screen.query_one("#message").has_class("error"), ui.message()
        await ui.keys("f3")
        assert isinstance(ui.screen, MenuScreen)


async def test_command_line(ui):
    await ui.go("2.1 Hafen")
    assert isinstance(ui.screen, ListScreen) and '"Hafen"' in ui.top() and len(ui.rows()) == 5
    await ui.keys("f12")
    await ui.go("kontenplan")
    assert ui.screen.module.key == "chartofaccounts"
    await ui.keys("f12")
    await ui.go("9.9")
    assert isinstance(ui.screen, MenuScreen) and "gibt es nicht" in ui.message()


async def test_a_name_that_two_menu_entries_have(ui):
    await ui.go("kontoübersicht")
    assert isinstance(ui.screen, MenuScreen) and "1.7, 2.11" in ui.message()


async def test_menu_and_chart_fit_into_the_smallest_window_with_a_chart(world):
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(120, 40)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        menu = ui.screen.query_one("#menu")
        assert ui.screen.query_one("#cash").display and menu.max_scroll_y == 0


async def test_menu_fits_a_small_window(world):
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(80, 24)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        assert ui.screen.query_one("#command").region.bottom <= 24
        await ui.go("2.1")
        assert ui.rows() and ui.screen.query_one("#message").region.bottom <= 24


async def test_ctrl_keys_work_inside_an_input(ui):
    """F-keys may be taken by the terminal; Ctrl+F must open the filter and not move the cursor."""
    await ui.go("1.1")
    await ui.keys("ctrl+f")
    assert isinstance(ui.screen, QueryDialog)
    await ui.type("Nordlicht", "ctrl+s")
    assert isinstance(ui.screen, ListScreen) and "Nordlicht" in ui.top()


# --- dates ---


async def test_plus_and_minus_move_the_day_in_a_form(ui):
    today = date.today()

    def day(days, start=today):
        return f"{start + timedelta(days=days):%d.%m.%Y}"

    await ui.go("2.1+")
    field = ui.screen.query_one("#f-date", Input)
    field.focus()
    await ui.settle()
    assert field.value == day(0)
    for typed, shown in (
        ("-", day(-1)),
        ("++", day(1)),
        ("7", "7"),  # after several steps a digit begins a new day
        ("-", day(0, today.replace(day=6))),
        ("m", "m"),
        ("-", day(-1, today.replace(day=1))),
        ("2012-12-25", "2012-12-25"),  # a hyphen in a date is no step
        ("+", "26.12.2012"),
    ):
        await ui.type(typed)
        assert field.value == shown, typed
    await ui.keys("enter")
    assert field.value == "26.12.2012" and not field.has_focus
    # with a digit counted from today, without one from the day in the field
    for typed, days in (("+7", 7), ("-3", -3), ("-25", -25), ("-", -26)):
        field.focus()
        await ui.settle()
        await ui.type(typed, "enter")
        assert field.value == day(days), typed
    field.focus()
    await ui.settle()
    await ui.type("-", "enter")
    field.focus()
    await ui.settle()
    await ui.type("5")  # the sign from before is forgotten
    assert field.value == "5"
    await ui.keys("delete", "backspace")
    await ui.type("+", "enter")
    assert field.value == day(1)
    other = ui.screen.query_one("#f-bill_number", Input)
    other.focus()
    await ui.settle()
    await ui.type("2512+")
    assert other.value == "2512+"  # only dates move


async def test_plus_and_minus_move_the_day_in_boxes(ui):
    await ui.go("2.1")
    await ui.keys("f7")
    start = ui.screen.query_one("#start", Input)
    start.focus()
    await ui.type("1.6.26-")
    assert start.value == "31.05.2026"
    await ui.keys("f2")
    assert isinstance(ui.screen, ListScreen) and "31.05.2026" in ui.top()
    await ui.keys("f12")
    await ui.go("6.1")
    await ui.keys("f7")
    end = ui.screen.query_one("#end", Input)
    end.value = "28.02.2028"
    end.focus()
    await ui.type("+")
    assert end.value == "29.02.2028"


# --- lists ---


async def test_filter_status_and_period(june, ui):
    await ui.go("2.1")
    everything = len(ui.rows())
    await ui.keys("f7")
    ui.screen.query_one("#start", Input).value = "0104"
    ui.screen.query_one("#end", Input).value = "quatsch"
    await ui.keys("f2")
    assert isinstance(ui.screen, QueryDialog) and "quatsch" in str(ui.screen.query_one(".hint", Static).content)
    ui.screen.query_one("#end", Input).value = "31.05.2026"
    await ui.keys("f2")
    assert "bis 31.05.2026" in ui.top() and 0 < len(ui.rows()) < everything


async def test_a_search_that_fails_leaves_no_rows_of_the_one_before(ui, zoho):
    await ui.go("2.1")
    everything = len(ui.rows())
    zoho.faults.append(Fault("http_500", "GET", "bills", 9))
    await ui.keys("f5")  # the same list again: what is there still fits
    assert ui.screen.query_one("#message").has_class("error") and len(ui.rows()) == everything
    await ui.keys("f7")
    ui.screen.query_one("#text", Input).value = "Savanne"
    await ui.keys("f2")
    assert "Savanne" in ui.top() and ui.rows() == [] and ui.screen.query_one("#message").has_class("error")
    zoho.faults.clear()
    await ui.keys("f5")
    assert 0 < len(ui.rows()) < everything


@pytest.mark.parametrize("number, key", [("1.3", "customerpayments"), ("2.3", "vendorpayments")])
async def test_payments_show_their_currency(ui, zoho, number, key):
    """Zoho leaves the currency out of these lists."""
    await ui.go(number)
    books = zoho.of("muster")
    sent = ui.app.session.client.page(key, key)[0]
    assert sent and not any("currency_code" in row for row in sent)
    party = MODULES[key].party
    expected = [books.record("books", "contacts", row[party])["currency_code"] for row in ui.screen.rows]
    assert [row["currency_code"] for row in ui.screen.rows] == expected and all(expected)
    assert all(code in row for code, row in zip(expected, ui.rows(), strict=True))


def small_pages(monkeypatch, size):
    page = ZohoClient.page
    monkeypatch.setattr(ZohoClient, "page", lambda *a, **k: page(*a, **k, size=size))


async def test_more_rows(ui, monkeypatch):
    small_pages(monkeypatch, 5)
    await ui.go("2.1")
    assert len(ui.rows()) == 5 and "weitere mit F8" in ui.message()
    await ui.keys("f8")
    assert len(ui.rows()) == 10
    await ui.keys("f8", "f8")
    assert len(ui.rows()) == 14 and "schon alle" in ui.message()


def headings(ui):
    return [str(c.label) for c in ui.screen.query_one("#table", DataTable).ordered_columns]


async def sort_by(ui, title):
    await ui.keys("s")
    assert isinstance(ui.screen, MenuDialog)
    titles = [text.rstrip(" ▲▼") for _, text in ui.screen.actions]
    await ui.keys(*["down"] * titles.index(title), "enter")


async def test_sort_a_list_that_is_loaded(ui, monkeypatch):
    await ui.go("2.1")
    first = ui.rows()
    await ui.keys("x")
    asked = []
    monkeypatch.setattr(ui.app.session.client, "page", lambda *a, **k: asked.append(a))
    await sort_by(ui, "Lieferant")
    names = [r[3] for r in ui.rows()]
    assert "Lieferant ▲" in headings(ui) and names == sorted(names, key=str.casefold) and not asked
    assert "Sortiert nach Lieferant" in ui.message() and "1 markiert" in ui.shown("#sums")
    marked = [r for r in ui.rows() if r[0] == "X"]
    assert len(marked) == 1 and marked[0][1:] == first[0][1:]  # the mark has moved with its row
    await sort_by(ui, "Lieferant")
    assert [r[3] for r in ui.rows()] == sorted(names, key=str.casefold, reverse=True)
    assert "Lieferant ▼" in headings(ui) and "absteigend" in ui.message()
    monkeypatch.undo()
    await ui.keys("f5")
    assert "Lieferant ▼" in headings(ui)  # loading again keeps the order


async def test_sort_a_list_with_missing_rows(ui, zoho, monkeypatch):
    small_pages(monkeypatch, 5)
    await ui.go("2.1")
    await sort_by(ui, "Lieferant")
    assert "Lieferant ▲" in headings(ui) and ui.screen.query_.sort == "vendor_name" and len(ui.rows()) == 5
    await ui.keys("f8", "f8")
    vendors = [r[3] for r in ui.rows()]
    assert len(vendors) == 14 and vendors == sorted(vendors)
    await ui.keys("f5", "x")
    marked = ui.rows()[0]
    await sort_by(ui, "Status")  # Zoho cannot, so the others are loaded
    states = [r[headings(ui).index("Status ▲")] for r in ui.rows()]
    assert len(states) == 14 and states == sorted(states, key=str.casefold) and "Sortiert nach Status" in ui.message()
    assert [r for r in ui.rows() if r[0] == "X"] == [marked]
    await sort_by(ui, "Lieferant")  # nothing is missing any more
    assert [r for r in ui.rows() if r[0] == "X"] == [marked]
    await ui.keys("f5")
    assert len(ui.rows()) == 14 and "Lieferant ▲" in headings(ui)


def void_the_largest(zoho, path):
    """An unpaid record with more open than any other is void now. Zoho still names its whole amount."""
    records = list(zoho.of("muster").table("books", path).values())
    record = max((r for r in records if r["balance"] == r["total"]), key=lambda r: r["total"])
    record["balance"] = record["total"] = 1000 + max(r["total"] for r in records)
    record["status"] = "void"
    return record, records


@pytest.mark.parametrize("number, path, name", [("1.1", "invoices", "invoice_number"), ("2.1", "bills", "bill_number")])
async def test_a_void_record_is_not_open(ui, zoho, number, path, name):
    record, records = void_the_largest(zoho, path)
    await ui.go(number)
    assert ui.screen.module.key == path and len(ui.rows()) == len(records)
    row = next(r for r in ui.rows() if record[name] in r)
    assert "storniert" in row and row[-2:] == [values.show_amount(record["total"]), "0,00"]
    parts = []
    for key, title in (("total", "Gesamt"), ("balance", "Offen")):
        found = {}
        for r in records:
            if r is not record:
                found[r["currency_code"]] = found.get(r["currency_code"], 0) + values.to_decimal(r[key])
        shown = "  ".join(f"{values.show_amount(v)} {k}" for k, v in sorted(found.items()) if v)
        parts += [f"{title}: {shown}"] if shown else []
    assert ui.shown("#sums") == "   ".join(parts)
    await ui.keys("home", *["down"] * ui.rows().index(row), "x")
    assert ui.shown("#sums").strip() == "1 markiert."
    await ui.keys("ctrl+e", "enter")
    sheet = load_workbook(next(ui.app.session.settings.export_path.glob("*.xlsx"))).active
    assert [c.value for c in sheet[sheet.max_row]][-2:] == [record["total"], 0]


async def test_a_void_invoice_owes_nothing_on_its_own_screen(ui, zoho):
    record, _ = void_the_largest(zoho, "invoices")
    await ui.go("1.1")
    at = next(i for i, r in enumerate(ui.rows()) if record["invoice_number"] in r)
    await ui.keys("home", *["down"] * at, "enter")
    assert isinstance(ui.screen, RecordScreen) and record["invoice_number"] in ui.top()
    head = ui.shown("#head")
    assert head.count(values.show_amount(record["total"])) == 1 and re.search(r"Offen\.+\S* 0,00", head)
    await ui.keys("f11")
    assert f"[dim]balance[/] {record['balance']}" in ui.shown("#all-fields")  # what Zoho says


@pytest.mark.parametrize("window, shown", [("", "f11"), ("f00d", "ctrl+w")])
def test_the_footer_names_the_key_that_arrives(monkeypatch, window, shown):
    """Windows Terminal keeps F11 for full screen."""
    monkeypatch.setenv("WT_SESSION", window)
    both = bound("f11", "all", "Alle Felder", "ctrl+w")
    assert [one.key for one in both] == ["f11", "ctrl+w"] and [one.key for one in both if one.show] == [shown]
    assert [one.key for one in bound("f9", "actions", "Aktionen", "ctrl+a") if one.show] == ["f9"]


@pytest.mark.parametrize("dialog", [True, False])
async def test_void_ones_are_sorted_by_what_is_open(ui, zoho, monkeypatch, dialog):
    """Zoho would put the void invoice on top."""
    record, records = void_the_largest(zoho, "invoices")
    small_pages(monkeypatch, 5)
    await ui.go("1.1")
    if dialog:
        await ui.keys("f7")
        ui.screen.query_one("#sort", Select).value = "balance"
        ui.screen.query_one("#descending", Checkbox).value = True
        await ui.keys("f2")
    else:
        await sort_by(ui, "Offen")
    rows = ui.rows()
    amounts = [values.to_decimal(r[-1].replace(".", "").replace(",", ".")) for r in rows]
    assert "Offen ▼" in headings(ui) and len(rows) == len(records)
    assert amounts == sorted(amounts, reverse=True) and amounts[0] > 0
    assert next(r for r in rows if record["invoice_number"] in r)[-1] == "0,00"


async def test_click_on_a_heading(june, ui):
    await ui.go("6.6")
    table = ui.screen.query_one("#table", DataTable)
    wide = [c.get_render_width(table) for c in table.ordered_columns]
    for arrow in ("▼", "▲"):
        await ui.pilot.click("#table", offset=(wide[0] + wide[1] + 3, 0))
        await ui.settle()
        assert headings(ui)[2] == f"Umsatz netto {arrow}", headings(ui)
        amounts = [values.to_decimal(r[2]) for r in ui.screen.table_.rows]
        assert amounts[:-1] == sorted(amounts[:-1], reverse=arrow == "▼") and ui.rows()[-1][0] == "Summe"
    await ui.keys("f5")
    assert headings(ui)[2] == "Umsatz netto ▲"


@pytest.mark.parametrize("number", ["6.1", "6.2", "6.3", "6.4", "6.8"])
async def test_sections_stay_and_their_accounts_are_sorted(ui, number):
    await ui.go(number)
    before, table = ui.rows(), ui.screen.table_
    await sort_by(ui, table.columns[0].title)
    after = ui.screen.table_
    assert "Die Abschnitte bleiben stehen" in ui.message() or table.notes
    assert sorted(map(str, after.rows)) == sorted(map(str, table.rows))
    fixed = [i for i, group in enumerate(table.groups) if not group]
    assert fixed and [after.rows[i] for i in fixed] == [table.rows[i] for i in fixed]
    for group in set(table.groups) - {0}:
        names = [str(r[0]) for r, g in zip(after.rows, table.groups, strict=True) if g == group]
        assert names == sorted(names, key=fold)
    await sort_by(ui, "Ursprüngliche Reihenfolge")
    assert ui.rows() == before


async def test_f6_shows_the_accounts_without_a_balance(ui):
    await ui.go("6.3")
    before = ui.rows()
    assert ui.screen.active_bindings["f6"].binding.description == "Alle Konten"
    await ui.keys("f6")
    assert len(ui.rows()) > len(before) and "ohne Saldo" in ui.message()
    assert ui.screen.active_bindings["f6"].binding.description == "Nur mit Saldo"
    await ui.keys("f6")
    assert ui.rows() == before
    await ui.keys("f12")
    await ui.go("6.2")
    assert "f6" not in ui.screen.active_bindings


async def test_a_statement_can_be_sorted_and_put_back(ui, zoho):
    zoho.of("muster").lines.clear()  # or the message would be about them
    await ui.go("3.5")
    await ui.type("Hausbank", "enter", "f7")
    ui.screen.query_one("#start", Input).value = "01.01.2026"
    ui.screen.query_one("#end", Input).value = "31.05.2026"
    await ui.keys("f2")
    before = ui.rows()
    assert len(before) > 4
    await sort_by(ui, "Ausgang")
    rows, at = ui.rows(), headings(ui).index("Ausgang ▼")
    assert (rows[0], rows[-1]) == (before[0], before[-1]) and "Stand nach der jeweiligen Buchung" in ui.message()
    amounts = [values.to_decimal(r[at].replace(".", "").replace(",", ".")) or 0 for r in rows[1:-1]]
    assert amounts == sorted(amounts, reverse=True) and rows != before
    await ui.keys("down", "enter")
    assert isinstance(ui.screen, RecordScreen)
    await ui.keys("f12")
    await sort_by(ui, "Datum")
    await sort_by(ui, "Datum")
    assert ui.rows() == before  # also within one day


async def test_sort_the_search_and_open_a_hit(ui):
    await ui.go("Hafen")
    await sort_by(ui, "Betrag")
    amounts = [r[-1] for r in ui.screen.table_.rows if r[-1] not in (None, "")]
    assert len(amounts) > 1 and amounts == sorted(amounts, key=values.to_decimal, reverse=True)
    name = ui.rows()[1][2]
    await ui.keys("down", "enter")
    assert isinstance(ui.screen, RecordScreen) and name in ui.top()


async def test_enter_after_sorting_opens_the_right_record(ui):
    await ui.go("1.8")
    await ui.keys("s", "1")
    names = [r[0] for r in ui.rows()]
    assert names == sorted(names)
    await ui.keys("enter")
    assert f"Zahlungsverhalten {names[0]}" in ui.top()


def money_out(zoho):
    return [r for part in ("expenses", "vendorpayments") for r in zoho.of("muster").table("books", part).values()]


async def test_payments_and_expenses_in_one_list(ui, zoho):
    await ui.go("2.9")
    rows, everything = ui.rows(), money_out(zoho)
    assert "Geldausgänge" in ui.top() and len(rows) == len(everything)
    assert {r[2] for r in rows} == {"Ausgabe", "Zahlungsausgang"}
    for code in {r["currency_code"] for r in everything}:
        total = sum(values.to_decimal(r.get("total") or r["amount"]) for r in everything if r["currency_code"] == code)
        assert f"{values.show_amount(total)} {code}" in ui.shown("#sums")
    for kind, name in (("Ausgabe", "expenses"), ("Zahlungsausgang", "vendorpayments")):
        await ui.keys("home", *["down"] * next(i for i, r in enumerate(ui.rows()) if r[2] == kind), "enter")
        assert isinstance(ui.screen, RecordScreen) and ui.screen.module.key == name and kind in ui.top()
        await ui.keys("f12", "f9")
        assert isinstance(ui.screen, MenuDialog) and kind in ui.screen.title_text
        await ui.keys("f12", "8", "enter")
        assert isinstance(ui.screen, ReceiptScreen) and ui.screen.module.key == name
        await ui.keys("f12")


async def test_money_out_is_exported_completely(ui, zoho, monkeypatch):
    small_pages(monkeypatch, 4)
    await ui.go("2.9")
    shown = len(ui.rows())
    assert 0 < shown < len(money_out(zoho)) and "weitere mit F8" in ui.message()
    for _ in range(2):  # the export leaves the list as it is
        await ui.keys("ctrl+e", "1")
        assert "Gespeichert" in ui.message(), ui.message()
        path = Path(ui.message().split("Gespeichert: ")[1].strip())
        days = [
            r[0].value for r in load_workbook(path).active.iter_rows() if r[1].value in ("Ausgabe", "Zahlungsausgang")
        ]
        assert len(days) == len(money_out(zoho)) and days == sorted(days, reverse=True)
    await ui.keys("f8")
    assert shown < len(ui.rows())


async def test_what_is_due(ui, zoho):
    unpaid = [r for r in zoho.of("muster").table("books", "bills").values() if r["balance"] > 0]
    for row, days in zip(unpaid, (0, 7, 8, -1), strict=False):
        row["due_date"] = (date.today() + timedelta(days)).isoformat()
    await ui.go("3.4")
    rows, shown = ui.rows(), ui.shown("#sums")
    assert "Fälligkeiten" in ui.top() and {r[3] for r in rows} == {"Zu zahlen", "Zu erhalten"}
    assert {"seit 1 Tag", "heute", "in 7 Tagen", "in 8 Tagen"} <= {r[2] for r in rows}
    for name, some in (("nächste 7 Tage", unpaid[:2]), ("später", unpaid[2:3])):
        assert f"{name} {values.show_amount(sum(r['balance'] for r in some))} TZS" in shown
    for label in ("Zu zahlen", "Zu erhalten"):
        line = next(part for part in shown.split("Zu ") if part.startswith(label[3:]))
        for code in {r["currency_code"] for r in ui.screen.rows}:
            late = [
                values.to_decimal(r["balance"])
                for r, text in zip(ui.screen.rows, rows, strict=True)
                if text[3] == label and r["currency_code"] == code and text[2].startswith("seit")
            ]
            assert not late or f"{values.show_amount(sum(late))} {code}" in line.split("|")[0]
    await ui.keys("f7")
    ui.screen.query_one("#status").value = 2
    await ui.keys("f2")
    assert {r[3] for r in ui.rows()} == {"Zu erhalten"} and "Zu erhalten" in ui.top()
    await ui.keys("f7")
    ui.screen.query_one("#text", Input).value = "gibt es nicht"
    await ui.keys("f2")
    assert ui.rows() == [] and ui.shown("#sums") == ""


@pytest.mark.parametrize("label, form", [("Zu zahlen", "vendorpayment"), ("Zu erhalten", "customerpayment")])
async def test_pay_from_the_due_list(writing, zoho, label, form):
    ui = writing
    await ui.go("3.4")
    before = len(ui.rows())
    row = next(i for i, r in enumerate(ui.rows()) if r[3] == label)
    owed = ui.screen.rows[row]["balance"]
    await ui.keys(*["down"] * row, "f9")
    codes = [code for code, _ in ui.screen.actions]
    await ui.keys(str(codes.index("pay") + 1))
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == form and len(ui.screen.lines) == 1
    account = "#f-paid_through" if form == "vendorpayment" else "#f-account"
    ui.screen.query_one(account, Input).value = "1001"
    ui.screen.query_one("#f-payment_mode", Input).value = "Bank Transfer"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings"), ui.shown("#warnings")
    assert [w.method for w in zoho.writes()] == ["POST"] and values.to_decimal(owed) > 0
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and len(ui.rows()) == before - 1


async def test_new_money_out_asks_for_its_kind(ui):
    await ui.go("2.9")
    for number, form in (("1", "expense"), ("2", "vendorpayment")):
        await ui.keys("f6", number)
        assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == form
        await ui.keys("f12")
        assert isinstance(ui.screen, ListScreen)


async def test_an_expense_is_deleted_from_the_joined_list(writing, zoho):
    ui = writing
    await ui.go("2.9")
    row = next(i for i, r in enumerate(ui.rows()) if r[2] == "Ausgabe")
    number, gone = len(ui.rows()), ui.screen.rows[row]["expense_id"]
    await ui.keys(*["down"] * row, "4", "enter")
    assert isinstance(ui.screen, PreviewScreen)
    ui.screen.query_one("#word", Input).value = "MUSTER LÖSCHEN"
    await ui.keys("enter")
    assert [(w.method, w.path) for w in zoho.writes()] == [("DELETE", f"expenses/{gone}")]
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and len(ui.rows()) == number - 1


async def test_codes_run_from_the_top(ui):
    await ui.go("2.1")
    first, second = ui.rows()[0][2], ui.rows()[1][2]
    await ui.keys("5", "5")
    assert [r[0] for r in ui.rows()[:3]] == ["5", "5", " "]
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and first in ui.top()
    await ui.keys("f12")
    assert isinstance(ui.screen, RecordScreen) and second in ui.top()
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and all(r[0] == " " for r in ui.rows())


async def test_marked_rows_are_summed_and_exported(ui, tmp_path):
    await ui.go("2.1")
    await ui.keys("x", "x")
    assert ui.shown("#sums").startswith("2 markiert.")
    await ui.keys("ctrl+e", "1")
    assert "Gespeichert" in ui.message(), ui.message()
    (path,) = (tmp_path / "demo" / "export").iterdir()
    rows = list(load_workbook(path).active.iter_rows(values_only=True))
    assert rows[-3][1] == "Nummer" and [r[1] for r in rows[-2:]] == [r[2] for r in ui.rows()[:2]]


async def test_actions_are_for_the_marked_row(ui):
    await ui.go("2.1")
    number = ui.rows()[0][2]
    await ui.keys("x", "down", "f9")  # marking moves the bar on, to a bill that nobody chose
    assert isinstance(ui.screen, MenuDialog) and number in ui.screen.title_text
    await ui.keys("f12", "down", "x", "f9")
    assert isinstance(ui.screen, ListScreen) and "zusammen gibt es keine Aktion" in ui.message()


async def test_export_takes_all_rows(ui, tmp_path):
    await ui.go("2.1")
    await ui.keys("ctrl+e", "2")
    (path,) = (tmp_path / "demo" / "export").iterdir()
    assert len(path.read_text(encoding="utf-8-sig").splitlines()) == 1 + 14


async def test_zoho_away_is_a_message_not_a_crash(ui, zoho):
    zoho.faults.append(Fault("http_500", "GET", "bills", times=9))
    await ui.go("2.1")
    assert isinstance(ui.screen, ListScreen) and ui.screen.query_one("#message").has_class("error")
    zoho.faults.clear()
    await ui.keys("f5")
    assert len(ui.rows()) == 14


async def test_an_empty_list_survives_every_key(ui):
    await ui.go("2.1 gibtesnicht")
    assert ui.rows() == []
    await ui.keys("x", "enter", "f9", "f10", "f8", "down")
    assert isinstance(ui.screen, ListScreen)


# --- one record ---


async def test_record_with_all_fields(ui):
    await ui.go("1.1")
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and "Kunde" in ui.shown("#head") and ui.rows("#section-0")
    await ui.keys("f11")
    assert "line_items[1].item_id" in ui.shown("#all-fields") and not ui.screen.query_one("#head").display
    await ui.keys("ctrl+w")
    assert ui.screen.query_one("#head").display


async def test_invoice_pdf(ui, tmp_path):
    await ui.go("1.1")
    await ui.keys("f9")
    assert isinstance(ui.screen, MenuDialog)
    index = [text for _, text in ui.screen.actions].index("PDF speichern")
    await ui.keys(str(index + 1))
    assert "Gespeichert" in ui.message()
    (path,) = (tmp_path / "demo" / "export").iterdir()
    assert path.suffix == ".pdf" and path.read_bytes().startswith(b"%PDF")


async def test_global_search(ui):
    await ui.keys("ctrl+g")
    assert isinstance(ui.screen, TextDialog)
    await ui.type("hafen", "enter")
    assert isinstance(ui.screen, SearchScreen)
    assert {r[0] for r in ui.rows()} == {"Eingangsrechnungen", "Lieferanten", "Zahlungsausgänge"}
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen)


# --- booking ---


async def fill_bill(ui, number="SB99", mode="brutto"):
    await ui.go("2.1+")
    assert isinstance(ui.screen, FormScreen)
    await ui.type("Savanne", "enter")
    await ui.type(number, "enter")
    ui.screen.query_one("#f-tax_mode", Input).value = mode
    ui.screen.query_one("#lines").focus()
    await ui.keys("f8", "f6")  # without the line taken from the last bill
    assert isinstance(ui.screen, LineDialog)
    await ui.type("2010", "enter")
    await ui.type("Papier", "enter", "enter")
    await ui.type("700*2", "enter", "f4", "enter", "enter")
    assert isinstance(ui.screen, FormScreen)


async def test_book_a_bill_with_receipt(writing, zoho, tmp_path):
    ui = writing
    await fill_bill(ui)
    assert "1.400,00" in ui.shown("#sums") and ui.rows("#lines")[0][0] == "2010_Büromaterial"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen) and "1.400,00 TZS" in ui.shown("#fields-view")
    await ui.type("beispiel", "enter")
    assert zoho.writes() == [] and "eintippen" in ui.message()
    ui.screen.query_one("#word", Input).value = ""
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "stimmt überein" in ui.shown("#warnings")
    await ui.keys("enter")
    assert len(zoho.writes()) == 1

    file = tmp_path / "beleg.pdf"
    file.write_bytes(b"%PDF-1.4")
    await ui.keys("f10")
    ui.screen.query_one(Input).value = f'"{file}"'
    await ui.keys("enter")
    assert isinstance(ui.screen, PreviewScreen) and "beleg.pdf" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and len(zoho.writes()) == 2
    await ui.keys("f12", "f12")
    assert isinstance(ui.screen, MenuScreen)
    await ui.go("8.3")
    assert isinstance(ui.screen, LogScreen) and len(ui.rows()) == 2
    for title in ("Zeit", "Ursprüngliche Reihenfolge"):
        await sort_by(ui, title)
        what = ui.rows()[0][2]
        await ui.keys("enter")
        assert isinstance(ui.screen, TextView) and ("beleg.pdf" in ui.screen.text) == ("eleg" in what), what
        await ui.keys("f10")
        assert ui.app.clipboard == ui.screen.text and "kopiert" in ui.shown(".hint")
        await ui.keys("f12")
    assert ui.rows()[0][2] == what


async def test_a_bill_starts_from_the_last_one_of_the_vendor(writing, zoho, tmp_path):
    ui, file = writing, tmp_path / "beleg.pdf"
    file.write_bytes(b"%PDF-1.4")
    await ui.go("2.1+")
    await ui.type("Savanne", "enter")
    last = max(
        (b for b in zoho.of("muster").table("books", "bills").values() if b["vendor_id"] == "K011"),
        key=lambda b: b["date"],
    )
    assert last["bill_number"] in ui.shown("#line-title") and "Preis" in ui.shown("#line-title")
    assert ui.rows("#lines")[0][0] == "2010_Büromaterial" and "fehlt" in ui.rows("#lines")[0][3]
    due = ui.screen.query_one("#f-due_date", Input)
    await ui.type("SB99", "enter")
    await ui.type("1.6.26", "enter")
    assert due.value == "15.06.2026"
    ui.screen.query_one("#f-receipt", Input).value = f'"{file}"'
    ui.screen.query_one("#f-receipt", Input).focus()
    await ui.keys("enter")
    assert isinstance(ui.screen, LineDialog) and ui.app.focused.id == "f-description"
    await ui.type("Papier", "enter", "enter")
    await ui.type("5900", "enter", "enter")
    assert isinstance(ui.screen, FormScreen) and "5.900,00" in ui.shown("#sums")
    assert "Preis" not in ui.shown("#line-title")
    await ui.keys("f2")
    assert "beleg.pdf" in ui.shown("#fields-view") and "8 Bytes" in ui.shown("#fields-view")
    await ui.type("muster", "enter")  # one word for both
    told, ask = ui.shown("#warnings"), str(ui.screen.query_one("#ask").content)
    assert "GEBUCHT" in told and "Beleg beleg.pdf angehängt" in told and told.count("stimmt überein") == 2
    assert "weiter zu" not in ask and [w.method for w in zoho.writes()] == ["POST", "POST"]
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen)


async def test_a_line_is_shown_in_full_after_it_was_edited(writing):
    ui = writing
    await ui.go("2.1+")
    await ui.type("Savanne", "enter")
    table = ui.screen.query_one("#lines", DataTable)
    table.focus()
    await ui.keys("enter", "enter", "enter")
    assert ui.app.focused.id == "f-rate"
    await ui.type("85000*2", "enter", "enter")
    assert isinstance(ui.screen, FormScreen)
    drawn = "".join(part.text for part in table.render_line(1))
    assert "2010_Büromaterial" in drawn and "170.000,00" in drawn


async def test_a_line_taken_over_without_a_price_can_be_removed(writing):
    ui = writing
    await ui.go("2.1+")
    await ui.type("Savanne", "enter")
    had = len(ui.rows("#lines"))
    await ui.keys("f2")
    table = ui.screen.query_one("#lines", DataTable)
    assert isinstance(ui.screen, FormScreen) and table.has_focus and table.cursor_row == 0
    assert "Zeile 1" in ui.message() and "F8 entfernt sie" in ui.message()
    await ui.keys("f8")
    assert len(ui.rows("#lines")) == had - 1


async def test_another_vendor_brings_another_template(ui):
    await ui.go("2.1+")
    await ui.type("Savanne", "enter")
    vendor = ui.screen.query_one("#f-vendor", Input)
    vendor.focus()
    vendor.value = "Baobab"
    await ui.keys("enter")
    assert [r[0][:4] for r in ui.rows("#lines")] == ["2030"] and "BN/" in ui.shown("#line-title")
    ui.screen.query_one("#lines").focus()
    await ui.keys("enter")
    ui.screen.query_one("#f-rate", Input).value = "100"
    await ui.keys("f2")
    vendor.focus()
    vendor.value = "Savanne"
    await ui.keys("enter")
    assert "100,00" in ui.rows("#lines")[0][3]  # what the person entered stays


async def test_the_first_bill_of_a_vendor_starts_empty(ui, zoho):
    for bill in zoho.of("muster").table("books", "bills").values():
        if bill["vendor_id"] == "K011":
            bill["status"] = "void"
    await ui.go("2.1+")
    await ui.type("Savanne", "enter")
    assert ui.rows("#lines") == [] and "noch keine" in ui.shown("#line-title")


async def test_an_invoice_starts_from_the_last_one_of_the_customer(writing, zoho):
    ui = writing
    await ui.go("1.1+")
    await ui.type("Nordlicht", "enter")
    assert (
        "RE-2" in ui.shown("#line-title") and "-013" in ui.shown("#line-title") and "Preis" in ui.shown("#line-title")
    )
    rows = ui.rows("#lines")
    assert len(rows) == 2 and "Leuchtturm" in rows[0] and "fehlt" in rows[0][4]
    subject = ui.screen.query_one("#f-subject_content", Input)
    assert subject.value == "Beratung Monat 13" and ui.screen.query_one("#f-currency", Input).value == "USD"
    ui.screen.query_one("#f-date", Input).value = "1.6.26"
    ui.screen.query_one("#f-receipt", Input).focus()
    assert ui.screen.query_one("#f-due_date", Input).value
    await ui.keys("enter")
    assert isinstance(ui.screen, LineDialog) and ui.app.focused.id == "f-description"
    ui.app.focused.value = "Neuer Monat"
    await ui.keys("enter", "enter")
    await ui.type("150", "f2")
    assert isinstance(ui.screen, LineDialog)  # the second line waits for its price
    ui.screen.query_one("#f-rate", Input).value = "35"
    await ui.keys("f2", "f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    assert "BE-4711" in ui.shown("#fields-view") and "Prüfnummer" in ui.shown("#warnings")
    assert "15.06.2026" in ui.shown("#fields-view")  # 14 days, as last time
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "stimmt überein" in ui.shown("#warnings")
    (write,) = zoho.writes()
    assert write.body["terms"] == "Zahlbar ohne Abzug.\nPreisliste Stand 13"
    assert "_terms" not in write.body and write.body["line_items"][0]["description"] == "Neuer Monat"


async def test_a_text_of_several_lines(ui):
    await ui.go("1.1+")
    await ui.type("Nordlicht", "enter")
    terms = ui.screen.query_one("#f-terms", Input)
    assert terms.value == "Zahlbar ohne Abzug.↵Preisliste Stand 13"
    terms.focus()
    await ui.keys("x")  # nothing is selected, so the text stays
    assert "Zahlbar ohne Abzug.↵Preisliste Stand 13" == terms.value.replace("x", "")
    await ui.keys("f4")
    box = ui.screen.query_one(TextArea)
    assert box.text.splitlines()[0].startswith("Zahlbar") and len(box.text.splitlines()) == 2
    box.text = "Zahlbar ohne Abzug.\nPreisliste Stand 14\n"
    await ui.keys("f2")
    assert terms.value == "Zahlbar ohne Abzug.↵Preisliste Stand 14"
    assert ui.screen.set_.values["terms"] == "Zahlbar ohne Abzug.\nPreisliste Stand 14"
    await ui.keys("f4")
    ui.screen.query_one(TextArea).text = "weg"
    await ui.keys("f12")
    assert terms.value.endswith("Stand 14")


async def test_another_customer_brings_texts_of_its_own(ui, zoho):
    for invoice in zoho.of("muster").table("books", "invoices").values():
        if invoice["customer_id"] == "K002":
            invoice["status"] = "void"
    await ui.go("1.1+")
    await ui.type("Nordlicht", "enter")
    customer, subject = ui.screen.query_one("#f-customer", Input), ui.screen.query_one("#f-subject_content", Input)
    for name, text in (("Kilima", ""), ("Uferwind", "Beratung Monat 12"), ("Nordlicht", "Beratung Monat 13")):
        customer.focus()
        customer.value = name
        await ui.keys("enter")
        assert subject.value == text
        assert ("noch keine Rechnung dieses Kunden" in ui.shown("#line-title")) is (name == "Kilima")
    subject.focus()
    subject.value = "Eigener Betreff"
    await ui.keys("tab")
    customer.focus()
    customer.value = "Kilima"
    await ui.keys("enter")
    assert subject.value == "Eigener Betreff" and ui.rows("#lines") == []


async def test_nothing_of_the_old_customer_goes_along_with_own_lines(ui):
    await ui.go("1.1+")
    await ui.type("Nordlicht", "enter")
    ui.screen.query_one("#lines").focus()
    await ui.keys("enter")
    ui.screen.query_one("#f-rate", Input).value = "100"
    await ui.keys("f2", "f12")
    customer = ui.screen.query_one("#f-customer", Input)
    customer.focus()
    customer.value = "Kilima"
    await ui.keys("enter")
    assert "100,00" in ui.rows("#lines")[0][4]
    assert "_standing" not in ui.screen.set_.values and not ui.screen.query_one("#f-subject_content", Input).value


async def test_a_form_stays_usable_when_the_template_fails(ui, zoho):
    await ui.go("2.1+")
    zoho.faults.append(Fault("http_500", "GET", "bills", 9))
    await ui.type("Savanne", "enter")
    assert ui.screen.query_one("#message").has_class("error") and ui.rows("#lines") == []
    zoho.faults.clear()
    await ui.keys("f6")
    assert isinstance(ui.screen, LineDialog)


@pytest.mark.parametrize(("code", "name", "key"), [("2.1+", "Savanne", "bill"), ("1.1+", "Nordlicht", "invoice")])
async def test_the_due_date_follows_a_date_that_was_just_typed(ui, code, name, key):
    await ui.go(code)
    await ui.type(name, "enter")
    due, day = ui.screen.query_one("#f-due_date", Input), ui.screen.query_one("#f-date", Input)
    before = due.value
    day.focus()
    day.value = "1.6.26"
    await ui.keys("f2")  # straight on, without leaving the field
    assert due.value and due.value != before and due.value.endswith("06.2026")


async def test_a_due_date_typed_by_hand_stays(ui):
    await ui.go("2.1+")
    await ui.type("Savanne", "enter")
    due, day = ui.screen.query_one("#f-due_date", Input), ui.screen.query_one("#f-date", Input)
    due.focus()
    due.value = "30.12.27"
    day.focus()
    day.value = "1.6.26"
    await ui.keys("enter")
    assert due.value == "30.12.2027"


async def test_a_receipt_is_sent_as_the_preview_showed_it(writing, zoho, tmp_path):
    ui, file = writing, tmp_path / "beleg.pdf"
    file.write_bytes(b"%PDF-1.4")
    await fill_bill(ui)
    ui.screen.query_one("#f-receipt", Input).value = str(file)
    await ui.keys("f2")
    file.unlink()
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "beleg.pdf angehängt" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen) and len(zoho.writes()) == 2


@pytest.mark.parametrize("fault, told, again", [("http_429", "F10 hängt ihn an", True), ("lost", "nachsehen", False)])
async def test_a_booking_stands_even_if_its_receipt_does_not(writing, zoho, tmp_path, fault, told, again):
    ui, file = writing, tmp_path / "beleg.pdf"
    file.write_bytes(b"%PDF-1.4")
    zoho.faults.append(Fault(fault, "POST", "attachment"))
    await fill_bill(ui)
    ui.screen.query_one("#f-receipt", Input).value = str(file)
    await ui.keys("f2")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and told in ui.shown("#warnings")
    assert len(zoho.writes()) == 2 and ("F10" in ui.shown("#ask")) == again
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen)


async def test_read_mode_shows_the_preview_but_no_word(ui, zoho):
    await fill_bill(ui)
    await ui.keys("f2")
    assert ui.screen.query_one("#word").disabled and "Lesemodus" in str(ui.screen.query_one("#ask").content)
    await ui.type("muster", "enter")
    assert zoho.writes() == []


async def test_machine_released_for_reading_only(zoho, world, monkeypatch):
    open_ = world.open
    monkeypatch.setattr(world, "open", lambda key: open_(key, READ))
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(140, 40)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        await ui.go("8.2")
        assert "LESEN" in ui.top() and "freigabe muster schreiben" in ui.message()


async def test_a_refusal_keeps_the_form(writing, zoho):
    ui = writing
    await fill_bill(ui, "SB/4109")
    await ui.keys("f2")
    assert "Gibt es schon in Zoho" in ui.shown("#warnings")
    await ui.type("muster doppelt", "enter")
    assert "ABGELEHNT" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, FormScreen) and ui.screen.query_one("#f-bill_number", Input).value == "SB/4109"


async def test_unclear_says_do_not_repeat(writing, zoho):
    ui = writing
    await fill_bill(ui)
    zoho.faults.append(Fault("lost", "POST", "bills"))
    await ui.keys("f2")
    await ui.type("muster", "enter")
    assert "UNKLAR" in ui.shown("#warnings") and "nicht noch einmal buchen" in ui.shown("#warnings")
    await ui.keys("enter", "f12")
    assert isinstance(ui.screen, MenuScreen) and len(zoho.writes()) == 1


async def test_a_form_waits_for_its_fields(ui, monkeypatch):
    """On a slow machine the fields appear later than the form. It must not stop there, nor lose what is typed."""

    class Slow(booking.Horizontal):
        async def _compose(self):
            await asyncio.sleep(0.3)
            await super()._compose()

    monkeypatch.setattr(booking, "Horizontal", Slow)
    await ui.go("2.1+")
    await ui.type("Savanne", "enter")
    assert ui.screen.query_one("#f-vendor", Input).value.startswith("Savanne")
    await ui.keys("escape", "escape")
    await ui.pilot.press(*"2", "full_stop", "1", "plus", "enter")
    await ui.keys("escape")  # left before the fields are there
    await asyncio.sleep(0.5)
    await ui.settle()
    assert isinstance(ui.screen, MenuScreen)


async def test_leaving_a_form_asks_first(ui):
    await fill_bill(ui)
    await ui.keys("f3")
    assert isinstance(ui.screen, FormScreen) and "offen" in ui.message()
    await ui.keys("escape")
    assert isinstance(ui.screen, FormScreen) and "verwirft" in ui.message()
    await ui.keys("escape")
    assert isinstance(ui.screen, MenuScreen)
    await ui.go("2.1+")
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen)


async def test_wrong_input_is_marked(ui):
    await ui.go("2.1+")
    await ui.type("gibtesnicht", "tab")
    field = ui.screen.query_one("#f-vendor", Input)
    assert field.has_class("wrong") and "nicht gefunden" in ui.message()
    await ui.keys("f2")
    assert isinstance(ui.screen, FormScreen) and field.has_focus
    field.value = ""  # as it was at the start: the mistake is gone, and so is the message
    await ui.keys("tab")
    assert not field.has_class("wrong") and "nicht gefunden" not in ui.message()


async def test_lookup_narrows_while_typing(ui):
    await ui.go("2.1+")
    await ui.type("bao", "f4")
    assert isinstance(ui.screen, ChoiceDialog) and ui.screen.query_one("#choices", OptionList).option_count == 1
    await ui.keys("enter")
    assert ui.screen.query_one("#f-vendor", Input).value == "Baobab Netz Ltd"


async def test_change_from_the_list(writing, zoho):
    ui = writing
    await ui.go("2.1")
    number = ui.rows()[0][2]
    await ui.keys("2", "enter")
    assert isinstance(ui.screen, FormScreen) and "ändern" in ui.top()
    ui.screen.query_one("#f-notes", Input).value = "Nachtrag"
    await ui.keys("f2")
    assert "Notiz, bisher" in ui.shown("#fields-view") or "bisher" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings"), ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and ui.rows()[0][2] == number and zoho.writes()[0].method == "PUT"


async def test_two_deletes_each_with_its_own_confirmation(writing, zoho):
    ui = writing
    await ui.go("2.2")
    before = len(ui.rows())
    await ui.keys("4", "4", "enter")
    for count in (1, 2):
        assert isinstance(ui.screen, PreviewScreen)
        await ui.type("muster", "enter")
        assert len(zoho.writes()) == count - 1
        ui.screen.query_one("#word", Input).value = "MUSTER LÖSCHEN"
        await ui.keys("enter")
        assert len(zoho.writes()) == count
        await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and len(ui.rows()) == before - 2


async def test_a_journal_as_t_accounts(writing):
    ui = writing
    await ui.go("4.1+")
    assert not ui.screen.query_one("#accounts").display
    for field, value in (("reference_number", "ABG 12"), ("notes", "Abgrenzung")):
        ui.screen.query_one(f"#f-{field}", Input).value = value
    for account, side, amount in (("2030", "s", "1200"), ("2050", "s", "300,50"), ("3010", "h", "1500,50")):
        await ui.keys("f6")
        for field, value in (("account", account), ("side", side), ("amount", amount)):
            ui.screen.query_one(f"#f-{field}", Input).value = value
        await ui.keys("f2")
        assert "Enter öffnet eine" in ui.message()
    accounts = ui.shown("#accounts")
    assert accounts.count("Soll") == 3 and "1.200,00" in accounts and "1.500,50" in accounts
    ui.screen.query_one("#lines", DataTable).move_cursor(row=1)
    await ui.keys("f8")
    assert ui.shown("#accounts").count("Soll") == 2
    await ui.keys("f6")
    for field, value in (("account", "2050"), ("side", "s"), ("amount", "300,50")):
        ui.screen.query_one(f"#f-{field}", Input).value = value
    await ui.keys("f2", "f2")
    assert ui.shown("#plan-accounts").count("Soll") == 3
    await ui.type("muster", "enter", "f12")
    await ui.go("4.1")
    row = [row[3] for row in ui.rows()].index("ABG 12")
    ui.screen.query_one("#table", DataTable).move_cursor(row=row)
    await ui.keys("enter")
    assert "2050_Miete" in ui.shown("#record-accounts") and "300,50" in ui.shown("#record-accounts")
    await ui.keys("f11")
    assert not ui.screen.query_one("#record-accounts").display


async def test_only_journals_have_t_accounts(writing):
    await writing.go("2.2+")
    assert not writing.screen.query("#accounts")


async def test_journals_for_the_next_month(writing, zoho):
    ui = writing
    await ui.go("4.1")
    before = len(ui.rows())
    names = [row[3] for row in ui.rows()]
    assert "N Nächster Monat" in ui.shown("#codes")
    places = [names.index("Löhne Mai 26"), names.index("AfA 2026-05"), names.index("AfA 2026-04")]
    for place in places:
        ui.screen.query_one("#table", DataTable).move_cursor(row=place)
        await ui.keys("n")
    await ui.keys("enter")
    assert isinstance(ui.screen, MenuDialog) and ui.screen.actions[0][1] == "Juni 2026"
    await ui.keys("f12")  # not yet
    assert [row[0] for row in ui.rows()].count("N") == 3 and isinstance(ui.screen, ListScreen)
    await ui.keys("enter", "enter")

    assert isinstance(ui.screen, FormScreen) and "Journal erfassen, 1 von 3" in ui.top()
    assert "nach 8 vom 31.05.2026" in ui.shown("#line-title") and "geht auf" in ui.shown("#sums")
    assert [field.value for field in ui.screen.inputs()][:2] == ["30.06.2026", "Löhne Juni 26"]
    await ui.keys("f2")
    assert "Alle Beträge wie in Journal 8 vom 31.05.2026" in ui.shown("#warnings")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and len(zoho.writes()) == 1

    await ui.keys("f12")
    assert "2 von 3" in ui.top() and ui.screen.query_one("#f-reference_number", Input).value == "AfA 2026-06"
    await ui.keys("f12")  # this one is left out
    assert "3 von 3" in ui.top() and ui.screen.query_one("#f-notes", Input).value.startswith("Abschreibung Juni 2026")
    await ui.keys("f2")
    assert "2026-04" not in ui.shown("#fields-view").split("vom")[0]
    await ui.type("muster", "enter", "f12")
    assert isinstance(ui.screen, ListScreen) and len(ui.rows()) == before + 2 and len(zoho.writes()) == 2
    assert {"Löhne Juni 26", "AfA 2026-06"} <= {row[3] for row in ui.rows()}


async def test_one_journal_from_its_record(ui):
    await ui.go("4.1")
    names = [row[3] for row in ui.rows()]
    ui.screen.query_one("#table", DataTable).move_cursor(row=names.index("Löhne April 26"))
    await ui.keys("5", "enter", "f9")
    assert isinstance(ui.screen, MenuDialog)
    number = [text for _, text in ui.screen.actions].index("Für den nächsten Monat anlegen") + 1
    await ui.keys(str(number), "2")
    assert isinstance(ui.screen, FormScreen) and "von" not in ui.top()
    assert ui.screen.query_one("#f-reference_number", Input).value == "Löhne Juni 26"


async def test_the_other_journals_tell_the_language(world, zoho):
    """April is the same word in both languages, March and February are not."""
    journals = zoho.of("muster").table("books", "journals")
    names = {"Löhne Mai": "Payroll April", "Löhne März": "Payroll March", "Löhne Februar": "Payroll February"}
    for record in journals.values():
        for german, english in names.items():
            record["reference_number"] = record["reference_number"].replace(german, english)
        record["notes"] = ""
    app = ZohoTerminal(Settings(), world, "muster")
    async with app.run_test(size=(140, 40)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        await ui.go("4.1")
        row = next(r for r in ui.screen.rows if r["reference_number"] == "Payroll April 26")
        row["journal_date"] = journals[row["journal_id"]]["journal_date"] = "2026-04-30"
        ui.screen.query_one("#table", DataTable).move_cursor(row=ui.screen.rows.index(row))
        await ui.keys("n", "enter", "enter")
        assert ui.screen.query_one("#f-reference_number", Input).value == "Payroll May 26"


async def test_only_journals_go_to_the_next_month(ui):
    await ui.go("2.2")
    assert "Nächster Monat" not in ui.shown("#codes")
    await ui.keys("n", "enter")
    assert isinstance(ui.screen, ListScreen) and "nur Journale" in ui.message()


async def test_pay_a_bill_from_its_record(writing, zoho):
    ui = writing
    await ui.go("2.1")
    await ui.keys("enter", "f9")
    codes = [code for code, _ in ui.screen.actions]
    await ui.keys(str(codes.index("pay") + 1))
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == "vendorpayment"
    assert len(ui.screen.lines) == 1
    ui.screen.query_one("#f-paid_through", Input).value = "1001"
    ui.screen.query_one("#f-payment_mode", Input).value = "Bank Transfer"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings"), ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, RecordScreen) and "bezahlt" in ui.shown("#head")


async def test_activate_a_user(writing, zoho):
    ui = writing
    await ui.go("5.3")
    row = next(i for i, r in enumerate(ui.screen.rows) if r["status"] == "inactive")
    await ui.keys(*["down"] * row, "f9")
    titles = [text for _, text in ui.screen.actions]
    assert "Aktivieren" in titles and "Deaktivieren" not in titles
    await ui.keys(str(titles.index("Aktivieren") + 1))
    assert isinstance(ui.screen, PreviewScreen) and "anmelden" in ui.shown("#warnings")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and zoho.writes()[-1].path == "users/U2/active"
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and ui.screen.rows[row]["status"] == "active"


async def test_open_bills_in_a_payment_line(ui):
    await ui.go("2.3+")
    await ui.keys("f6")
    assert isinstance(ui.screen, FormScreen) and "Lieferanten" in ui.message()
    await ui.type("Savanne", "f6")
    assert isinstance(ui.screen, LineDialog)
    await ui.keys("f4")
    assert ui.screen.query_one("#choices", OptionList).option_count == 2
    await ui.keys("enter")
    assert ui.screen.query_one("#f-amount_applied", Input).value == "120.000,00"


async def test_timers_leave_threads_for_the_requests(ui):
    release, loop = threading.Event(), asyncio.get_running_loop()
    waiting = [loop.run_in_executor(None, release.wait, 30) for _ in range(40)]
    await ui.go("2.1")
    try:
        assert isinstance(ui.screen, ListScreen) and ui.rows()
    finally:
        release.set()
        await asyncio.gather(*waiting)


async def test_no_way_out_while_booking(writing, zoho, monkeypatch):
    ui = writing
    await fill_bill(ui)
    await ui.keys("f2")
    gate = ui.app.session.gate
    execute, may_go = gate.execute, threading.Event()

    def slow(*args):
        assert may_go.wait(30)
        return execute(*args)

    monkeypatch.setattr(gate, "execute", slow)
    await ui.type("muster")
    await ui.pilot.press("enter")
    await ui.pilot.press("enter", "f12", "f3", "ctrl+g", "ctrl+q", "f1")
    assert isinstance(ui.screen, PreviewScreen) and ui.app.booking and "läuft" in ui.message()
    may_go.set()
    await ui.settle()
    assert "GEBUCHT" in ui.shown("#warnings") and len(zoho.writes()) == 1 and not ui.app.booking


async def test_every_form_opens_and_closes(ui):
    sales, purchases = (
        ("1.1+", "1.2+", "1.3+", "1.4+", "1.5+", "1.6+"),
        ("2.2+", "2.3+", "2.4+", "2.5+", "2.6+", "2.7+", "2.8+"),
    )
    for number in (*sales, *purchases, "3.3", "4.1+", "4.4+", "7.1+"):
        await ui.go(number)
        assert isinstance(ui.screen, FormScreen) and ui.screen.inputs(), number
        assert not ui.screen.query_one("#message").has_class("error"), ui.message()
        await ui.keys("f12")
        assert isinstance(ui.screen, MenuScreen), number
    await ui.go("5.3+")
    assert "nicht erfassen" in ui.message()


@pytest.mark.parametrize(
    "number, name, other",
    [
        ("1.5", "Wartung Kilima", "Betreuung Nordlicht"),
        ("2.7", "Internet Büro", "Miete Büro"),
        ("2.8", "Mobilfunk", "Kontoführung"),
    ],
)
async def test_recurring_ones_from_the_list(writing, zoho, number, name, other):
    """Stopped, resumed, changed and deleted, each from its row."""
    ui = writing

    def row(name=name):
        return next(r for r in ui.rows() if r[1] == name)

    async def act(name, *keys, word="MUSTER"):
        ui.screen.query_one("#table", DataTable).move_cursor(row=ui.rows().index(row(name)))
        await ui.keys(*keys)
        assert isinstance(ui.screen, PreviewScreen), ui.message()
        ui.screen.query_one("#word", Input).value = word
        await ui.keys("enter")
        assert "stimmt überein" in ui.shown("#warnings") or "gelöscht" in ui.shown("#warnings")
        await ui.keys("f12")
        assert isinstance(ui.screen, ListScreen)

    await ui.go(number)
    many = len(ui.rows())
    assert "aktiv" in row() and "Monate" in row()
    for title, after in (("Anhalten", "angehalten"), ("Fortsetzen", "aktiv")):
        ui.screen.query_one("#table", DataTable).move_cursor(row=ui.rows().index(row()))
        await ui.keys("f9")
        offered = [text for _, text in ui.screen.actions]
        assert title in offered and not {"Anhalten", "Fortsetzen"} - {title} & set(offered)
        await ui.keys("f12")
        await act(name, "f9", str(offered.index(title) + 1))
        assert after in row()
    ui.screen.query_one("#table", DataTable).move_cursor(row=ui.rows().index(row()))
    await ui.keys("2", "enter")
    assert isinstance(ui.screen, FormScreen)
    ui.screen.query_one("#f-repeat_every", Input).value = "6"
    ui.screen.query_one("#f-tax_mode", Input).value = "netto"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen) and "alle 6 Monate ab" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings")
    await ui.keys("f12")
    if isinstance(ui.screen, FormScreen):
        await ui.keys("f12")
    assert "6" in row()
    await act(other, "4", "enter", word="MUSTER LÖSCHEN")
    assert len(ui.rows()) == many - 1
    assert [w.method for w in zoho.writes()] == ["POST", "POST", "PUT", "DELETE"]


@pytest.mark.parametrize(
    "number, first, second", [("1.5+", "Nordlicht", "Uferwind"), ("2.7+", "Savanne", "Hafenblick")]
)
async def test_the_payment_terms_follow_the_contact(ui, zoho, number, first, second):
    for contact in zoho.of("muster").table("books", "contacts").values():
        for name, days in ((first, 21), (second, 45)):
            if name in contact["contact_name"]:
                contact["payment_terms"] = days
    await ui.go(number)
    name, party, terms = ui.screen.inputs()[0], ui.screen.inputs()[1], ui.screen.query_one("#f-payment_terms", Input)
    name.value = "Neu"
    for who, days in ((first, "21"), (second, "45")):
        party.focus()
        party.value = ""
        await ui.type(who, "enter")
        assert terms.value == days
    terms.focus()
    terms.value = "7"
    party.focus()
    party.value = ""
    await ui.type(first, "enter")
    assert terms.value == "7"  # typed by hand it stays


async def test_receipts_are_saved(writing, tmp_path):
    ui = writing
    file = tmp_path / "quittung.pdf"
    file.write_bytes(b"%PDF-1.4 Quittung")
    await ui.go("2.2")
    await ui.keys("f10")
    assert isinstance(ui.screen, ReceiptScreen) and "0 Belege" in ui.message()
    await ui.keys("f6")
    ui.screen.query_one(Input).value = str(file)
    await ui.keys("enter")
    await ui.type("muster", "enter")
    await ui.keys("f12")
    assert isinstance(ui.screen, ReceiptScreen) and "1 Beleg" in ui.message()
    await ui.keys("enter")
    assert "Gespeichert" in ui.message()
    assert next((tmp_path / "demo" / "export").iterdir()).read_bytes() == b"%PDF-1.4 Quittung"


async def test_sorted_receipts_are_the_right_ones(ui, zoho, tmp_path):
    books = zoho.of("muster")
    record = max(books.table("books", "invoices").values(), key=lambda r: r["date"])
    store = [("b.pdf", b"B" * 9), ("a.pdf", b"A" * 2000)]
    books.files[("invoices", record["invoice_id"])] = store
    record["documents"] = [
        {"document_id": f"D{i}", "file_name": name, "file_size_formatted": size}
        for i, (name, size) in enumerate((("b.pdf", "9 B"), ("a.pdf", "2 KB")), 1)
    ]
    await ui.go("1.1")
    await ui.keys("f10")
    assert [r[0] for r in ui.rows()] == ["b.pdf", "a.pdf"]
    await sort_by(ui, "Größe")
    assert [r[0] for r in ui.rows()] == ["a.pdf", "b.pdf"]
    await ui.keys("enter")
    assert "a.pdf" in ui.message() and next((tmp_path / "demo" / "export").iterdir()).read_bytes() == store[1][1]


async def test_missing_receipts_are_attached_from_their_list(writing, zoho, tmp_path):
    ui, books = writing, zoho.of("muster")
    file = tmp_path / "quittung.pdf"
    file.write_bytes(b"%PDF-1.4 Quittung")

    async def attach_here() -> None:
        assert isinstance(ui.screen, TextDialog)
        ui.screen.query_one(Input).value = str(file)
        await ui.keys("enter")
        assert isinstance(ui.screen, PreviewScreen)
        await ui.type("muster", "enter")
        await ui.keys("f12")

    await ui.go("2.10")
    before = list(ui.screen.rows)
    today = date.today()
    assert "Fehlende Belege" in ui.top() and ui.screen.query_.end == today.isoformat()
    assert ui.screen.query_.start == date(today.year - (today.month < 12), today.month % 12 + 1, 1).isoformat()
    assert {r[2] for r in ui.rows()} == {"Ausgabe", "Eingangsrechnung"} and "8 Beleg anhängen" in ui.shown("#codes")
    assert "TZS" in ui.shown("#sums")

    await ui.keys("f10", "escape")  # changed one's mind
    assert isinstance(ui.screen, ListScreen) and ui.screen.rows == before and not zoho.writes()

    bill = next(i for i, r in enumerate(before) if "bill_id" in r)
    ui.screen.query_one("#table").move_cursor(row=0)
    await ui.keys("8")
    ui.screen.query_one("#table").move_cursor(row=bill)
    await ui.keys("8", "enter")
    await attach_here()
    await attach_here()
    assert isinstance(ui.screen, ListScreen)
    assert ui.screen.rows == [r for i, r in enumerate(before) if i not in (0, bill)]
    assert [w.path.split("/")[0] for w in zoho.writes()] == ["expenses", "bills"]

    # one that came in from elsewhere since the list was loaded is shown, not replaced
    row = ui.screen.rows[0]
    kind = "bills" if "bill_id" in row else "expenses"
    books.table("books", kind)[row[f"{kind[:-1]}_id"]]["documents"] = [{"document_id": "D1", "file_name": "da.pdf"}]
    ui.screen.query_one("#table").move_cursor(row=0)
    await ui.keys("f10")
    assert isinstance(ui.screen, ReceiptScreen) and "1 Beleg" in ui.message()
    await ui.keys("f12")
    assert row not in ui.screen.rows and len(zoho.writes()) == 2


async def test_no_receipt_is_missing(ui, zoho):
    for path in ("bills", "expenses"):
        for record in zoho.of("muster").table("books", path).values():
            record["documents"] = [{"document_id": "D1", "file_name": "da.pdf"}]
    await ui.go("2.10")
    assert ui.rows() == [] and "Es fehlt kein Beleg" in ui.message()


# --- reports, help ---


async def test_report_period_and_account_sheet(ui):
    await ui.go("6.1")
    await ui.keys("f7")
    assert isinstance(ui.screen, PeriodDialog)
    ui.screen.query_one("#start", Input).value = "01.01.2026"
    ui.screen.query_one("#end", Input).value = "31.05.2026"
    await ui.keys("f2")
    assert "01.01.2026 bis 31.05.2026" in ui.top()
    codes = [r[1].strip() for r in ui.rows()]
    ui.screen.query_one("#table", DataTable).move_cursor(row=codes.index("2010"))
    await ui.keys("enter")
    assert isinstance(ui.screen, ReportScreen) and "2010_Büromaterial" in ui.top() and ui.rows()


@pytest.mark.parametrize("number", ["6.2", "6.3", "6.8"])  # the trial balance of the demo names no id
async def test_an_account_without_a_number_has_a_sheet_too(ui, zoho, number):
    accounts = zoho.of("muster").table("books", "chartofaccounts")
    account = accounts["A4000" if number == "6.8" else "A1001"]
    account["account_code"] = ""
    await ui.go(number)
    names = [str(r[0]) for r in ui.screen.table_.rows]
    table = ui.screen.query_one("#table", DataTable)
    table.move_cursor(row=0)
    await ui.keys("enter")
    assert isinstance(ui.screen, ReportScreen) and "Kontoblatt" in ui.message()
    table.move_cursor(row=names.index(account["account_name"]))
    await ui.keys("enter")
    assert f"Kontoblatt {account['account_name']}" in ui.top()


async def test_a_name_that_two_accounts_have_opens_neither(ui, zoho):
    accounts = zoho.of("muster").table("books", "chartofaccounts")
    accounts["A1001"]["account_code"] = ""
    accounts["A2010"]["account_name"] = name = accounts["A1001"]["account_name"]
    with pytest.raises(values.InputError, match="kein Kontoblatt"):
        ui.screen.session.masters.account_of("", "", name)
    assert ui.screen.session.masters.account_of("", "2010", name).id == "A2010"


def month_columns(ui):
    """The months in view, between the name and the total."""
    widget = ui.screen.query_one("#table", DataTable)
    name, *months, total = [str(c.label) for c in widget.columns.values()]
    assert (name, total) == ("Bezeichnung", "Gesamt")
    room = widget.size.width
    assert sum(c.get_render_width(widget) for c in widget.columns.values()) <= room  # nothing is cut
    return months


async def test_profit_and_loss_by_month(world, zoho):
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(100, 40)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        await ui.go("6.8")
        today = date.today()
        assert (ui.screen.start.month, ui.screen.start.day, ui.screen.end) == (today.month % 12 + 1, 1, today)
        every = [c.title for c in ui.screen.table_.columns[2:-1]]
        latest = month_columns(ui)
        assert len(every) == 12 and 2 < len(latest) < 12 and latest == every[-len(latest) :]
        assert f"{latest[0]} bis {latest[-1]}, {len(latest)} von 12 Monaten" in ui.shown("#sums")
        assert "stimmt" in ui.message() and "," not in "".join(r[-1] for r in ui.rows())
        calls = fetched(zoho)
        await ui.keys("right")
        assert month_columns(ui) == latest
        await ui.keys("down", "left")
        assert month_columns(ui)[-1] == every[-2] and ui.screen.query_one(DataTable).cursor_row == 1
        await ui.keys(*["left"] * 12)
        assert month_columns(ui)[0] == every[0]
        await ui.keys("right")
        assert month_columns(ui)[-1] != every[-1] and fetched(zoho) == calls

        await pilot.resize_terminal(250, 40)
        await ui.settle()
        assert month_columns(ui) == every and ui.shown("#sums") == ""
        codes = [str(r[1] or "") for r in ui.screen.table_.rows]
        ui.screen.query_one(DataTable).move_cursor(row=codes.index("2010"))
        await ui.keys("enter")
        assert "Kontoblatt 2010_Büromaterial" in ui.top() and ui.screen.start.day == 1


async def test_from_the_payers_to_an_invoice(ui):
    await ui.go("1.8")
    today = date.today()
    assert "Zahlungsverhalten | " in ui.top() and ui.screen.end == today and ui.screen.start.day == 1
    assert "im Schnitt" in ui.shown("#sums") and "Verzug ab Fälligkeit" in ui.shown("#codes")
    name = ui.rows()[0][0]
    await ui.keys("enter")
    assert isinstance(ui.screen, ReportScreen) and f"Zahlungsverhalten {name}" in ui.top()
    table = ui.screen.query_one("#table", DataTable)
    assert table.cursor_row == len(ui.rows()) - 1
    number = ui.rows()[-1][0]
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and number in ui.top()
    await ui.keys("f12", "f4")
    assert isinstance(ui.screen, ChoiceDialog)
    await ui.type("Uferwind", "enter")
    assert "Zahlungsverhalten Uferwind AG" in ui.top()
    await ui.keys("f12")
    assert ui.screen.report.key == "payers" and ui.rows()[0][0] == name


async def test_the_account_of_a_vendor(ui):
    await ui.go("2.4")
    assert "6 Kontoübersicht" in ui.shown("#codes")
    names = [r[1] for r in ui.rows()]
    await ui.keys(*["down"] * names.index("Hafenblick Immobilien"), "6", "enter")
    assert isinstance(ui.screen, ReportScreen) and "Kontoübersicht Hafenblick Immobilien" in ui.top()
    assert "Offen " in ui.shown("#sums") and "stimmt" in ui.message()
    today = date.today()
    assert (ui.screen.start.month, ui.screen.start.day, ui.screen.end) == (today.month % 12 + 1, 1, today)
    kinds = [r[1] for r in ui.rows()]
    assert kinds[0] == "Anfangsbestand" and kinds[-1] == "Endbestand" and "Zahlungsausgang" in kinds
    ui.screen.query_one("#table", DataTable).move_cursor(row=kinds.index("Eingangsrechnung"))
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and ui.screen.module.key == "bills"
    await ui.keys("f12", "f4")
    assert isinstance(ui.screen, ChoiceDialog)
    await ui.type("Savanne", "enter")
    assert "Kontoübersicht Savanne" in ui.top() and ui.rows()
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen)


async def test_accounts_one_after_the_other(ui):
    """Two codes: closing the first account opens the second one."""
    await ui.go("1.6")
    names = [r[1] for r in ui.rows()]
    await ui.keys("6", "6", "enter")
    assert f"Kontoübersicht {names[0]}" in ui.top()
    await ui.keys("f12")
    assert f"Kontoübersicht {names[1]}" in ui.top()
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen)
    await ui.keys("enter", "f9")  # from the record as well
    await ui.keys("2")
    assert isinstance(ui.screen, ReportScreen) and "Kontoübersicht" in ui.top()


async def test_a_change_out_of_an_account_reloads_the_list(ui, zoho):
    """The list shows what is open, so it must not keep the old amount."""
    await ui.go("2.4")
    place = [r[1] for r in ui.rows()].index("Hafenblick Immobilien")
    before = ui.rows()[place]
    await ui.keys(*["down"] * place, "6", "enter")
    kinds = [r[1] for r in ui.rows()]
    ui.screen.query_one("#table", DataTable).move_cursor(row=kinds.index("Eingangsrechnung"))
    await ui.keys("enter")
    for bill in zoho.of("muster").table("books", "bills").values():
        bill["balance"] = 0.0
    ui.screen.dismiss(True)  # as after a payment
    await ui.settle()
    assert isinstance(ui.screen, ReportScreen)
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and ui.rows()[place] != before


async def test_only_contacts_have_an_account(ui):
    await ui.go("2.1")
    assert "Kontoübersicht" not in ui.shown("#codes")
    await ui.keys("6", "enter")
    assert isinstance(ui.screen, ListScreen) and "nur bei Lieferanten und Kunden" in ui.message()


async def test_a_bank_account_opens_its_statement(ui, zoho):
    zoho.of("muster").lines.clear()  # or the message would be about them
    await ui.go("3.1")
    row = next(i for i, r in enumerate(ui.rows()) if "1001_Hausbank" in r)
    await ui.keys(*["down"] * row, "enter")
    assert isinstance(ui.screen, ReportScreen) and "Kontoauszug 1001_Hausbank" in ui.top()
    today = date.today()
    assert ui.screen.start == (today.replace(day=1) - timedelta(days=1)).replace(day=1) and ui.screen.end == today
    await ui.keys("f7")
    ui.screen.query_one("#start", Input).value = "01.01.2026"
    ui.screen.query_one("#end", Input).value = "31.05.2026"
    await ui.keys("f2")
    assert "stimmt mit der Bilanz" in ui.message() and "Endbestand" in ui.shown("#sums")
    table = ui.screen.query_one("#table", DataTable)
    assert table.cursor_row == table.row_count - 1  # the latest
    await ui.keys("enter")  # nothing behind the closing balance
    assert isinstance(ui.screen, ReportScreen)
    kinds = [r[1] for r in ui.rows()]
    for kind, module in (
        ("Ausgabe", "expenses"),
        ("Zahlungseingang", "customerpayments"),
        ("Umbuchung", "banktransactions"),
    ):
        table.move_cursor(row=kinds.index(kind))
        await ui.keys("enter")
        assert isinstance(ui.screen, RecordScreen) and ui.screen.module.key == module
        assert not ui.screen.query_one("#message").has_class("error"), ui.message()
        await ui.keys("f12")
        assert isinstance(ui.screen, ReportScreen)
    await ui.keys("f4")
    await ui.type("Firmenkarte", "enter")
    assert "1004_Firmenkarte" in ui.top() and "Minus heißt Schulden" in ui.shown("#sums")
    table = ui.screen.query_one("#table", DataTable)
    assert sum(c.get_render_width(table) for c in table.ordered_columns[:6]) <= 120  # up to the balance
    await ui.keys("f12", "f9")
    assert isinstance(ui.screen, MenuDialog)
    await ui.keys("enter")
    assert isinstance(ui.screen, ReportScreen) and zoho.writes() == []


async def test_help_and_connection_check(ui):
    await ui.keys("f1")
    assert isinstance(ui.screen, TextView)
    await ui.keys("f12")
    await ui.go("8.4")
    assert "Verbindung steht: Muster" in ui.message()


async def test_connection_check_names_the_open_company(ui, zoho, muster):
    """One login can belong to several companies, and Zoho then names them all."""
    other = {"organization_id": "4711", "name": "Andere Firma"}
    zoho.organizations = [other, {"organization_id": muster.company.org_id, "name": "Muster in Zoho"}]
    await ui.go("8.4")
    assert "Verbindung steht: Muster in Zoho" in ui.message()
    zoho.organizations = [other]
    await ui.go("8.4")
    assert "kennt die Organisation" in ui.message() and "Andere Firma" not in ui.message()


def test_every_module_is_reachable():
    reached = {e.what.split(":")[1] for _, group in MENU for e in group if e.what.startswith("list:")}
    assert reached == set(modules.LISTS)


@pytest.mark.parametrize("group", range(1, 8))
async def test_every_record_opens_with_its_actions(ui, group):
    for number, _ in [x for x in LISTS if x[0].startswith(f"{group}.") and x[1].startswith("list:")]:
        await ui.go(number)
        if ui.rows():
            # there Enter alone opens the statement of the account, or what fits the line
            await ui.keys(*(["5"] if number in ("3.1", "3.6") else []), "enter")
            assert isinstance(ui.screen, RecordScreen), number
            assert not ui.screen.query_one("#message").has_class("error"), (number, ui.message())
            await ui.keys("f11", "f9")
            assert isinstance(ui.screen, MenuDialog), number
            await ui.keys("f12", "f10")
            assert isinstance(ui.screen, ReceiptScreen), number
        await ui.keys("f3")


async def test_a_booking_of_the_bank_opens_in_the_form_of_its_kind(ui, zoho):
    await ui.go("3.2 BAR")
    await ui.keys("3", "enter")
    assert isinstance(ui.screen, FormScreen) and ui.screen.query_one("#f-amount", Input).value
    await ui.keys("f12")
    for row in zoho.of("muster").table("books", "banktransactions").values():
        row["transaction_type"] = "deposit"
    await ui.keys("2", "enter")
    assert "Andere Einnahme ändern" in ui.top() and ui.screen.query_one("#f-kind", Input).value == "Einzahlung"
    assert ui.screen.query_one("#f-payment_mode", Input).value == ""  # the default is for new ones
    await ui.keys("f12", "f12")
    await ui.go("3.2 AUSG-1")
    for code in "234":
        await ui.keys(code, "enter")
        assert isinstance(ui.screen, ListScreen) and "in der Liste Zahlungsausgänge öffnen" in ui.message()
    await ui.keys("f9")
    assert not {"2", "3", "4"} & set(dict(ui.screen.actions))


async def test_a_transfer_is_changed_and_then_deleted(writing, zoho):
    ui = writing
    await ui.go("3.2 BAR-1")
    await ui.keys("2", "enter")
    assert "Umbuchung ändern" in ui.top()
    ui.screen.query_one("#f-description", Input).value = "Kasse Büro"
    await ui.keys("f2")
    assert "Kasse aufgefüllt" in ui.shown("#fields-view") and "PUT" not in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings")
    await ui.keys("f12")
    assert "Kasse Büro" in " ".join(ui.rows()[0])
    await ui.keys("4", "enter")
    assert "Bankbuchung löschen" in ui.top() and "1003_Handkasse" in ui.shown("#fields-view")
    await ui.type("muster löschen", "enter")
    assert "nicht mehr vorhanden" in ui.shown("#warnings")
    await ui.keys("f12")
    assert ui.rows() == [] and [s.method for s in zoho.writes()] == ["PUT", "DELETE"]


async def test_a_payment_gets_another_bill_on_the_screen(writing, zoho):
    ui = writing
    await ui.go("2.3 AUSG-2")
    await ui.keys("2", "enter")
    assert "Zahlungsausgang ändern" in ui.top() and len(ui.rows("#lines")) == 1
    ui.screen.query_one("#lines", DataTable).focus()
    await ui.keys("enter")
    paid = ui.screen.query_one("#f-bill", Input).value
    await ui.keys("f4")  # the bill it has paid is among the open ones, as if it was still to be paid
    assert isinstance(ui.screen, ChoiceDialog) and paid in [c.label for c in ui.screen.choices]
    await ui.keys("f12")
    ui.screen.query_one("#f-amount_applied", Input).value = "1000"
    await ui.keys("f2", "f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    assert [r[-1] for r in ui.rows("#plan-lines")] != ["0,00"] and "als Guthaben" in ui.shown("#warnings")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings") and [s.method for s in zoho.writes()] == ["PUT"]


async def test_an_employee_expense_is_changed_until_it_is_submitted(writing, zoho):
    ui = writing
    await ui.go("7.1")
    ui.screen.query_one("#table", DataTable).move_cursor(row=next(i for i, r in enumerate(ui.rows()) if "B-7" in r))
    await ui.keys("2", "enter")
    assert "Auslage ändern" in ui.top() and ui.screen.query_one("#f-control_number", Input).value == "996"
    assert ui.screen.query_one("#f-report", Input).value.startswith("ER-00002")
    ui.screen.query_one("#f-payment_mode", Input).value = "Cheque"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings")
    await ui.keys("f12")
    ui.screen.query_one("#table", DataTable).move_cursor(row=next(i for i, r in enumerate(ui.rows()) if "B-1" in r))
    await ui.keys("2", "enter")
    assert isinstance(ui.screen, ListScreen) and "Die Auslage ist erstattet" in ui.message()
    await ui.keys("f9")
    assert "2" not in dict(ui.screen.actions) and "3" in dict(ui.screen.actions)
    assert len(zoho.writes()) == 1


async def test_tax_numbers_of_a_customer(writing, zoho):
    ui = writing
    customer = next(r for r in zoho.of("muster").table("books", "contacts").values() if "Kilima" in r["contact_name"])
    customer["custom_fields"][1]["value"] = "XX 123 456 789"  # from abroad, stays as it is
    await ui.go("1.6")
    row = next(i for i, r in enumerate(ui.rows()) if "Kilima Handels Ltd" in r)
    await ui.keys(*["down"] * row, "2", "enter")
    assert isinstance(ui.screen, FormScreen) and ui.screen.query_one("#f-vrn", Input).value == "XX 123 456 789"
    ui.screen.query_one("#f-tin", Input).value = "12"
    await ui.keys("f2")
    assert isinstance(ui.screen, FormScreen) and "9 Ziffern" in ui.message()
    ui.screen.query_one("#f-tin", Input).value = "300-100-201"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    assert "300100201" in ui.shown("#fields-view") and "300100200" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings") and len(zoho.writes()) == 1
    stored = zoho.of("muster").record("books", "contacts", customer["contact_id"])
    assert [f["value"] for f in stored["custom_fields"]] == ["300100201", "XX 123 456 789"]


async def test_a_tax_number_stays_as_it_is_until_somebody_changes_it(writing, zoho):
    ui = writing
    customer = next(
        r for r in zoho.of("muster").table("books", "contacts").values() if "Nordlicht" in r["contact_name"]
    )
    customer["custom_fields"][0]["value"] = "XX 100 200 300 "  # Zoho keeps such a blank
    await ui.go("1.6")
    row = next(i for i, r in enumerate(ui.rows()) if "Nordlicht Beratung GmbH" in r)
    await ui.keys(*["down"] * row, "2", "enter")
    assert ui.screen.query_one("#f-tax_number", Input).value == "XX 100 200 300 "
    ui.screen.query_one("#f-city", Input).value = "Kiel"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen) and "Tax Number bisher" not in ui.shown("#fields-view"), ui.message()
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings") and len(zoho.writes()) == 1
    stored = zoho.of("muster").record("books", "contacts", customer["contact_id"])
    assert [f["value"] for f in stored["custom_fields"]] == ["XX 100 200 300 "]


async def fill_vendor(ui, **more):
    await ui.go("2.4+")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == "vendor"
    for name, text in (
        {"contact_name": "Palmöl Mwanza Ltd", "tin": "100-200-300", "payment_terms": "14"} | more
    ).items():
        ui.screen.query_one(f"#f-{name}", Input).value = text
    await ui.keys("f2")


async def test_a_new_vendor_and_its_bank_details(writing, zoho):
    ui = writing
    await fill_vendor(ui)
    assert "100200300" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "stimmt überein" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen) and len(zoho.writes()) == 1
    # the form has no fields for them, but what was entered in Zoho itself is shown
    contacts = zoho.of("muster").table("books", "contacts").values()
    vendor = next(r for r in contacts if r["contact_name"] == "Palmöl Mwanza Ltd")
    vendor["bank_accounts"] = [{"bank_name": "Musterbank", "account_number": "01501234"}]
    await ui.go("2.4")
    row = next(i for i, r in enumerate(ui.rows()) if "Palmöl Mwanza Ltd" in r)
    await ui.keys(*["down"] * row, "5", "enter")
    assert ["TIN No", "100200300"] in [list(map(str, r)) for r in ui.rows("#section-1")]
    assert "01501234" in [str(c) for r in ui.rows("#section-2") for c in r]


async def test_no_second_step_after_an_unclear_booking(writing, zoho, tmp_path):
    ui = writing
    file = tmp_path / "beleg.pdf"
    file.write_bytes(b"%PDF-1.4")
    zoho.faults.append(Fault("lost", "POST", "bills"))
    await fill_bill(ui)
    ui.screen.query_one("#f-receipt", Input).value = str(file)
    await ui.keys("f2")
    assert "beleg.pdf" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "UNKLAR" in ui.shown("#warnings") and "angehängt" not in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen) and len(zoho.writes()) == 1


async def test_a_wrong_tin_is_marked(writing, zoho):
    ui = writing
    await fill_vendor(ui, tin="123")
    assert isinstance(ui.screen, FormScreen) and ui.screen.query_one("#f-tin", Input).has_class("wrong")
    assert "9 Ziffern" in ui.message() and zoho.writes() == []


# --- invoices by mail ---


async def test_from_the_list_to_the_mail(writing, zoho):
    ui = writing
    await ui.go("1.1")
    row = next(i for i, r in enumerate(ui.rows()) if any("Nordlicht" in cell for cell in r))
    await ui.keys(*["down"] * row, "7", "enter")
    assert isinstance(ui.screen, MailScreen) and "per Mail senden" in ui.top()
    assert "Dear Nele Nord" in ui.shown("#mail-text")
    assert not ui.screen.query("#f-files")  # nothing hangs on this invoice, so there is nothing to choose
    await ui.keys("f4")
    await ui.type("ole", "enter")
    field = ui.screen.query_one("#f-to", Input)
    assert field.value == "rechnung@nordlicht.example, ole@nordlicht.example"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen) and "ole@nordlicht.example" in ui.shown("#fields-view")
    assert "Dear Nele Nord" in ui.shown("#plan-text") and "nicht zurückholen" in ui.message()
    await ui.type("MUSTER SENDEN", "enter")
    assert "GESENDET" in ui.shown("#warnings") and "F10" not in str(ui.screen.query_one("#ask").content)
    assert zoho.of("muster").mails[0]["to_mail_ids"][1] == "ole@nordlicht.example"


async def test_receipts_are_only_asked_about_if_there_are_any(writing, zoho):
    ui = writing
    for record in zoho.of("muster").table("books", "invoices").values():
        record["documents"] = [{"document_id": "D1", "file_name": "Plan.pdf", "can_send_in_mail": True}]
    await ui.go("1.1")
    await ui.keys("7", "enter")
    assert isinstance(ui.screen, MailScreen) and ui.screen.query("#f-files")


async def test_a_wrong_address_stays_in_the_form(ui):
    await ui.go("1.1")
    await ui.keys("7", "enter")
    ui.screen.query_one("#f-to", Input).value = "falsch"
    await ui.keys("f2")
    assert isinstance(ui.screen, MailScreen) and "Mailadresse: falsch" in ui.message()
    ui.screen.query_one("#f-to", Input).value = "richtig@b.example"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen) and ui.message() == "Vorschau ohne Buchung"


async def test_what_goes_by_mail(ui):
    await ui.go("2.1")
    assert "Mail senden" not in ui.shown("#codes")
    await ui.keys("7", "enter")
    assert "nur Rechnungen, Angebote, Aufträge, Gutschriften und Bestellungen" in ui.message()
    for number in ("1.1", "1.2", "1.4", "1.9", "2.6"):
        await ui.keys("f12")
        await ui.go(number)
        assert "7 Mail senden" in ui.shown("#codes")


# --- quotes ---


async def on_quote(ui, status):
    """The cursor on the first quote with this status."""
    await ui.go("1.2")
    row = next(i for i, r in enumerate(ui.screen.rows) if r["status"] == status)
    await ui.keys(*["down"] * row)
    return ui.screen.rows[row]


async def test_enter_a_quote(writing, zoho):
    ui = writing
    await ui.go("1.2+")
    await ui.type("Nordlicht", "enter")
    assert ui.rows("#lines") == []  # nothing comes from an earlier one
    ui.screen.query_one("#f-expiry_date", Input).value = "31.12.2099"
    ui.screen.query_one("#f-project", Input).value = "Leuchtturm"
    await ui.keys("f6")
    assert isinstance(ui.screen, LineDialog) and not ui.screen.query("#f-account")
    await ui.type("Schulungstag", "enter")
    assert ui.screen.query_one("#f-rate", Input).value == "900,00"
    await ui.keys("f2", "f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    assert "Leuchtturm" in ui.shown("#fields-view") and "als Entwurf" in ui.shown("#warnings")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "stimmt überein" in ui.shown("#warnings")
    (write,) = zoho.writes()
    assert write.path == "estimates" and write.body["project_id"] == "PR1"


async def test_a_project_goes_with_its_customer(ui):
    await ui.go("1.2+")
    await ui.type("Nordlicht", "enter")
    project = ui.screen.query_one("#f-project", Input)
    project.focus()
    await ui.type("Leucht", "enter")
    assert project.value == "Leuchtturm"
    customer = ui.screen.query_one("#f-customer", Input)
    customer.focus()
    customer.value = ""
    await ui.type("Kilima", "enter")
    assert customer.value == "Kilima Handels Ltd" and project.value == ""


async def test_a_quote_becomes_an_invoice(writing, zoho):
    ui = writing
    quote = await on_quote(ui, "accepted")
    assert quote["customer_name"] == "Kilima Handels Ltd" and "R In Rechnung umwandeln" in ui.shown("#codes")
    await ui.keys("r", "enter")
    assert isinstance(ui.screen, FormScreen) and "Rechnung" in ui.top()
    assert quote["estimate_number"] in ui.shown("#line-title"), ui.shown("#line-title")
    assert len(ui.rows("#lines")) == 2 and ui.screen.query_one("#f-terms", Input).value == "Zahlbar ohne Abzug."
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    assert f"{quote['estimate_number']}, " in ui.shown("#fields-view") and "als Entwurf" in ui.shown("#warnings")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "stimmt überein" in ui.shown("#warnings")
    assert zoho.writes()[0].body["invoiced_estimate_id"] == quote["estimate_id"]
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen)
    assert next(r["status"] for r in ui.screen.rows if r["estimate_id"] == quote["estimate_id"]) == "invoiced"


async def test_what_cannot_become_an_invoice(ui):
    quote = await on_quote(ui, "invoiced")
    await ui.keys("r", "enter")
    assert isinstance(ui.screen, ListScreen) and f"{quote['estimate_number']} ist schon" in ui.message()
    await ui.keys("f9")
    texts = [text for _, text in ui.screen.actions]
    assert "In Rechnung umwandeln" not in texts and "Zahlungserinnerung senden" not in texts
    await ui.keys("f12", "f12")
    await ui.go("1.1")
    assert "umwandeln" not in ui.shown("#codes")
    await ui.keys("r", "enter")
    assert isinstance(ui.screen, ListScreen) and "nur Angebote" in ui.message()


async def test_convert_and_mail_from_the_record_of_a_quote(writing, zoho):
    ui = writing
    quote = await on_quote(ui, "draft")
    await ui.keys("5", "enter", "f9")
    assert {"Mail senden", "In Rechnung umwandeln"} <= {text for _, text in ui.screen.actions}
    await ui.keys("f12", "f12")
    await ui.keys("7", "enter")
    assert isinstance(ui.screen, MailScreen) and f"{quote['estimate_number']} per Mail senden" in ui.top()
    assert "is valid until" in ui.shown("#mail-text")
    await ui.keys("f2")
    await ui.type("MUSTER SENDEN", "enter")
    assert "GESENDET" in ui.shown("#warnings") and zoho.of("muster").mails[0]["estimate_number"]
    await ui.keys("f12")
    assert next(r["status"] for r in ui.screen.rows if r["estimate_id"] == quote["estimate_id"]) == "sent"


# --- credits ---


async def on_credit(ui, menu, number):
    """The cursor on this credit, in the list of customers (1.4) or of vendors (2.5)."""
    await ui.go(menu)
    name = ui.screen.module.name_field
    row = next(i for i, r in enumerate(ui.screen.rows) if r[name] == number)
    await ui.keys("ctrl+home", *["down"] * row)
    return ui.screen.rows[row]


async def test_enter_and_open_a_credit_note(writing, zoho):
    ui = writing
    await ui.go("1.4")
    await ui.keys("f6")
    await ui.type("Nordlicht", "enter")
    assert ui.rows("#lines") == []  # nothing comes from an earlier one
    await ui.keys("f6")
    await ui.type("Beratung", "enter")
    await ui.keys("f2", "f2")
    assert isinstance(ui.screen, PreviewScreen) and "Entwurf" in ui.shown("#warnings"), ui.message()
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")
    await ui.keys("f12")
    row = next(i for i, r in enumerate(ui.screen.rows) if r["creditnote_number"] == "GS-AUTO-006")
    await ui.keys("ctrl+home", *["down"] * row, "f9")
    titles = [text for _, text in ui.screen.actions]
    assert "Öffnen (zählt in den Büchern)" in titles and "Verrechnen" not in titles and "Stornieren" not in titles
    await ui.keys(*["down"] * titles.index("Öffnen (zählt in den Büchern)"), "enter")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings") and zoho.writes()[-1].path.endswith("/status/open")


async def test_a_credit_is_set_off_and_taken_back(writing, zoho):
    """The invoice that the credit note names is already in the box."""
    ui = writing
    credit = await on_credit(ui, "1.4", number := next(r for r in credits_of(zoho) if "-003" in r))
    invoice = credit["reference_number"]
    assert "V Verrechnen" in ui.shown("#codes")
    await ui.keys("v", "enter")
    assert isinstance(ui.screen, SetOffScreen) and f"{number} verrechnen" in ui.top()
    assert "davon offen 300.000,00" in ui.shown("#facts") and "Bleibt offen 0,00" in ui.shown("#sums")
    (row,) = ui.rows("#lines")
    assert row[0].startswith(invoice) and row[1] == "300.000,00"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen) and f"creditnotes/{credit['creditnote_id']}" not in ui.message()
    assert ui.rows("#plan-lines")[0][2] == "300.000,00"
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and "stimmt überein" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen)
    assert next(r["status"] for r in ui.screen.rows if r["creditnote_number"] == number) == "closed"

    await ui.keys("f12")
    await on_credit(ui, "1.4", number)
    await ui.keys("5", "enter")
    assert "Verrechnet mit" in "".join(str(w.render()) for w in ui.screen.query(".section"))
    await ui.keys("f9")
    titles = [text for _, text in ui.screen.actions]
    assert "Verrechnen" not in titles
    await ui.keys(*["down"] * titles.index("Verrechnung lösen"), "enter")
    assert isinstance(ui.screen, PreviewScreen) and invoice in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings")
    assert [w.method for w in zoho.writes()] == ["POST", "DELETE"]


def credits_of(zoho):
    return [r["creditnote_number"] for r in zoho.of("muster").table("books", "creditnotes").values()]


async def test_several_open_bills_are_chosen_from(writing, zoho):
    ui = writing
    vendor_credits = zoho.of("muster").table("books", "vendorcredits").values()
    await on_credit(ui, "2.5", next(r["vendor_credit_number"] for r in vendor_credits if "-004" in str(r)))
    await ui.keys("v", "enter")
    assert isinstance(ui.screen, LineDialog)  # nothing says which bill, so it is asked at once
    await ui.keys("f4")
    assert isinstance(ui.screen, ChoiceDialog)
    await ui.keys("enter", "f2")
    assert isinstance(ui.screen, SetOffScreen) and ui.rows("#lines")[0][1] == "15.000,00"
    # a lower amount leaves something for the next line
    await ui.keys("enter")
    ui.screen.query_one("#f-amount_applied", Input).value = "5000"
    await ui.keys("f2")
    assert "Verrechnet 5.000,00   Bleibt offen 10.000,00" in ui.shown("#sums")
    await ui.keys("f12")
    assert "nicht gebucht" in ui.message()
    await ui.keys("f2")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")


async def test_what_cannot_be_set_off(ui, zoho):
    number = next(r for r in credits_of(zoho) if "-005" in r)
    await on_credit(ui, "1.4", number)
    await ui.keys("v", "enter")
    assert isinstance(ui.screen, ListScreen) and "nur offene Gutschriften" in ui.message()
    await ui.keys("f12")
    await on_credit(ui, "1.4", next(r for r in credits_of(zoho) if "-002" in r))  # void, nothing left to do
    await ui.keys("f9")
    assert not {"Verrechnen", "Verrechnung lösen", "Mail senden"} & {text for _, text in ui.screen.actions}
    await ui.keys("f12")
    await ui.keys("f12")
    await ui.go("1.1")
    assert "Verrechnen" not in ui.shown("#codes")
    await ui.keys("v", "enter")
    assert "nur offene Gutschriften" in ui.message()
    for invoice in zoho.of("muster").table("books", "invoices").values():
        invoice["balance"] = 0
    await ui.keys("f12")
    await on_credit(ui, "1.4", next(r for r in credits_of(zoho) if "-004" in r))
    await ui.keys("v", "enter")
    assert isinstance(ui.screen, ListScreen) and "keine offene Rechnung in USD" in ui.message()


async def test_a_credit_for_an_invoice_in_two_steps(writing, zoho):
    ui = writing
    await ui.go("1.1")
    row = next(i for i, r in enumerate(ui.screen.rows) if r["invoice_number"].endswith("-013"))
    invoice = ui.screen.rows[row]
    await ui.keys("ctrl+home", *["down"] * row, "f9")
    titles = [text for _, text in ui.screen.actions]
    await ui.keys(*["down"] * titles.index("Gutschrift dazu erfassen"), "enter")
    assert isinstance(ui.screen, FormScreen) and "Gutschrift erfassen" in ui.top()
    assert invoice["invoice_number"] in ui.shown("#line-title") and len(ui.rows("#lines")) == 2
    assert "Enter öffnet eine" in ui.message()
    lines, fields = ui.screen.query_one("#lines", DataTable), ui.screen.inputs()
    pale = lines.get_component_styles("datatable--cursor").background
    await ui.keys(*["tab"] * len(fields))
    assert ui.screen.focused is lines and lines.get_component_styles("datatable--cursor").background != pale
    await ui.keys("tab")
    assert ui.screen.focused is fields[0]  # no stop in between where nothing is to be seen
    lines.focus()
    await ui.keys("ctrl+home", "f8", "f2")  # only the fee is given back
    assert isinstance(ui.screen, PreviewScreen) and "zweiter Schritt" in ui.shown("#warnings"), ui.message()
    await ui.type("muster", "enter")
    assert "Zweiter Schritt offen" in ui.shown("#ask") and "Gutschrift verrechnen" in ui.shown("#ask")
    assert ui.screen.active_bindings["f12"].binding.description == "Weiter"
    await ui.keys("f12")
    assert isinstance(ui.screen, PreviewScreen) and ui.rows("#plan-lines")[0][0] == invoice["invoice_number"]
    assert ui.screen.active_bindings["f12"].binding.description == "Zurück"
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")
    assert ui.screen.active_bindings["f12"].binding.description == "Zurück"
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen)
    now = next(r for r in ui.screen.rows if r["invoice_id"] == invoice["invoice_id"])
    assert now["balance"] == invoice["balance"] - 35


async def test_several_entries_are_undone_one_by_one(writing, zoho):
    ui, books = writing, zoho.of("muster")
    credit = next(r for r in books.table("books", "creditnotes").values() if "-004" in r["creditnote_number"])
    invoices = [r for r in books.table("books", "invoices").values() if r["customer_id"] == "K001" and r["balance"] > 0]
    parts = [{"invoice_id": r["invoice_id"], "amount_applied": 20} for r in invoices if r["status"] != "draft"]
    books.set_off("creditnotes", credit, {"invoices": parts}, "2026-06-15")
    await on_credit(ui, "1.4", credit["creditnote_number"])
    await ui.keys("f9")
    titles = [text for _, text in ui.screen.actions]
    await ui.keys(*["down"] * titles.index("Verrechnung lösen"), "enter")
    assert isinstance(ui.screen, MenuDialog) and len(ui.screen.actions) == len(parts) == 2
    await ui.keys("down", "enter")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")
    assert [r["invoice_id"] for r in credit["invoices"]] == [parts[0]["invoice_id"]]


async def pick(ui, title):
    """Choose this from the box behind F9."""
    await ui.keys("f9")
    titles = [text for _, text in ui.screen.actions]
    await ui.keys(*["down"] * titles.index(title), "enter")


async def test_a_credit_note_is_refunded_changed_and_opened_again(writing, zoho):
    ui = writing
    number = next(r for r in credits_of(zoho) if "-004" in r)
    await on_credit(ui, "1.4", number)
    assert "E Erstatten" in ui.shown("#codes")
    await ui.keys("e", "enter")
    assert isinstance(ui.screen, RefundScreen) and f"{number} erstatten" in ui.top()
    assert "davon offen 90,00" in ui.shown("#facts") and ui.screen.query_one("#f-amount", Input).value == "90,00"
    await ui.keys("f2")
    assert "Bezahlt über fehlt" in ui.message()
    ui.screen.query_one("#f-account", Input).value = "1002"
    ui.screen.query_one("#f-amount", Input).value = "30"
    await ui.keys("f2")
    assert isinstance(ui.screen, PreviewScreen) and "60,00 USD" in ui.shown("#fields-view"), ui.message()
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")
    assert "F10" not in ui.shown("#ask")  # a file belongs to the credit note, not to its refund
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen)
    assert next(r["balance"] for r in ui.screen.rows if r["creditnote_number"] == number) == 60

    await ui.keys("f12")
    await on_credit(ui, "1.4", number)
    await ui.keys("5", "enter")
    assert isinstance(ui.screen, RecordScreen)
    place = [s.key for s in ui.screen.module.sections].index("creditnote_refunds")
    (row,) = ui.rows(f"#section-{place}")
    assert row[1:] == ["Bank Transfer", "30,00"]
    await ui.keys("f9")
    assert "Verrechnung lösen" not in [text for _, text in ui.screen.actions]  # only money has gone out
    await ui.keys("f12")
    await pick(ui, "Erstattung ändern")
    assert isinstance(ui.screen, RefundScreen) and "Erstattung ändern" in ui.top()
    assert ui.screen.query_one("#f-account", Input).value == ""  # Zoho does not name it
    ui.screen.query_one("#f-account", Input).value = "1002"
    ui.screen.query_one("#f-amount", Input).value = "50"
    await ui.keys("f2")
    await ui.type("muster", "enter")
    assert "stimmt überein" in ui.shown("#warnings"), ui.shown("#warnings")
    await ui.keys("f12")
    assert ui.rows(f"#section-{place}")[0][-1] == "50,00"

    await pick(ui, "Erstattung löschen")
    assert isinstance(ui.screen, PreviewScreen) and "Danach offen" in ui.shown("#fields-view")
    await ui.type("muster löschen", "enter")
    assert "nicht mehr vorhanden" in ui.shown("#warnings"), ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, RecordScreen)  # the credit note itself is still there
    assert not ui.screen.query_one(f"#section-{place}").display
    assert ui.screen.record["balance"] == 90
    await ui.keys("f9")
    assert "Erstattung löschen" not in [text for _, text in ui.screen.actions]
    assert [w.method for w in zoho.writes()] == ["POST", "PUT", "DELETE"]


async def test_one_of_several_refunds_is_chosen(writing, zoho):
    ui, books = writing, zoho.of("muster")
    credit = next(r for r in books.table("books", "vendorcredits").values() if "-004" in r["vendor_credit_number"])
    for amount in (4000, 1000):
        body = {"date": "2026-06-12", "amount": amount, "account_id": "A1001", "refund_mode": "Cash"}
        books.refund("vendorcredits", credit, body)
    await on_credit(ui, "2.5", credit["vendor_credit_number"])
    await pick(ui, "Erstattung löschen")
    assert isinstance(ui.screen, MenuDialog) and len(ui.screen.actions) == 2
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen)
    await pick(ui, "Erstattung ändern")
    chosen = next(i for i, (_, text) in enumerate(ui.screen.actions) if "1.000,00" in text)
    await ui.keys(*["down"] * chosen, "enter")
    assert ui.screen.query_one("#f-amount", Input).value == "1.000,00"
    assert ui.screen.query_one("#f-account", Input).value == "1001_Hausbank"


async def test_what_cannot_be_refunded(ui, zoho):
    await on_credit(ui, "1.4", next(r for r in credits_of(zoho) if "-005" in r))  # a draft
    await ui.keys("e", "enter")
    assert isinstance(ui.screen, ListScreen) and "nur offene Gutschriften" in ui.message()
    await ui.keys("f12")
    await on_credit(ui, "1.4", next(r for r in credits_of(zoho) if "-001" in r))  # used up by an invoice
    await pick(ui, "Erstattung löschen")  # the row of the list cannot tell yet
    assert isinstance(ui.screen, ListScreen) and "nichts erstattet" in ui.message()
    await ui.keys("5", "enter", "f9")
    assert not {"Erstattung erfassen", "Erstattung ändern", "Erstattung löschen"} & {t for _, t in ui.screen.actions}


async def test_a_credit_note_opens_without_the_list_of_its_refunds(ui, zoho):
    books = zoho.of("muster")
    credit = next(r for r in books.table("books", "creditnotes").values() if "-004" in r["creditnote_number"])
    books.refund("creditnotes", credit, {"date": "2026-06-12", "amount": 30, "from_account_id": "A1002"})
    zoho.faults.append(Fault("http_500", "GET", "refunds", times=9))
    await on_credit(ui, "1.4", credit["creditnote_number"])
    await ui.keys("5", "enter")
    assert "60,00" in ui.shown("#head") and "Erstattungen ließen sich nicht laden" in ui.message()


async def test_a_credit_note_by_mail(writing, zoho):
    ui = writing
    number = next(r for r in credits_of(zoho) if "-004" in r)
    await on_credit(ui, "1.4", number)
    await ui.keys("7", "enter")
    assert isinstance(ui.screen, MailScreen) and f"{number} per Mail senden" in ui.top()
    assert "Credit note" in ui.shown("#mail-text") and not ui.screen.query("#f-files")
    await ui.keys("f2")
    await ui.type("MUSTER SENDEN", "enter")
    assert "GESENDET" in ui.shown("#warnings") and "in Zoho gefunden" in ui.shown("#warnings")


async def test_a_long_mail_does_not_hide_warnings_and_result(writing, zoho, monkeypatch):
    ui, books = writing, zoho.of("muster")
    short = books.mail_draft
    monkeypatch.setattr(books, "mail_draft", lambda r: {**short(r), "body": "<p>Zeile</p>" * 100})

    def visible() -> bool:
        return ui.screen.query_one("#plan").region.contains_region(ui.screen.query_one("#warnings").region)

    await ui.go("1.1")
    await ui.keys("7", "enter", "f2")  # the newest invoice is a draft
    assert "Entwurf" in ui.shown("#warnings") and visible()
    await ui.type("MUSTER SENDEN", "enter")
    assert "GESENDET" in ui.shown("#warnings") and visible()


async def test_remind_from_the_due_list(writing, zoho):
    ui = writing
    await ui.go("3.4")
    row = next(i for i, r in enumerate(ui.rows()) if r[3] == "Zu erhalten")
    number = ui.screen.rows[row]["invoice_number"]
    assert "9 Erinnern" in ui.shown("#codes")
    await ui.keys(*["down"] * row, "9", "enter")
    assert isinstance(ui.screen, MailScreen) and f"Zahlungserinnerung zu {number}" in ui.top()
    assert "missed the payment date" in ui.shown("#mail-text") and not ui.screen.query("#f-files")
    await ui.keys("f2")
    assert "Bisher erinnert" in ui.shown("#fields-view"), ui.message()
    await ui.type("MUSTER SENDEN", "enter")
    assert "GESENDET" in ui.shown("#warnings") and "stimmt überein" in ui.shown("#warnings")
    assert [(m["invoice_number"], m["reminder"]) for m in zoho.of("muster").mails] == [(number, True)]
    await ui.keys("f12")
    today = values.show_date(date.today().isoformat())
    assert isinstance(ui.screen, ListScreen) and next(r for r in ui.rows() if number in r)[-1] == today


async def test_the_bar_stays_on_its_record(ui, zoho):
    """A new one above must not put another record under the next key."""
    await ui.go("1.1")
    await ui.keys("down", "down")
    table, invoices = ui.screen.query_one("#table", DataTable), zoho.of("muster").table("books", "invoices")
    numbers = [row[2] for row in ui.rows()]
    newest = next(r for r in invoices.values() if r["invoice_number"] == numbers[0])
    invoices["NEU"] = {**newest, "invoice_id": "NEU", "invoice_number": "RE-NEU", "date": "2099-01-01"}
    await ui.keys("f5")
    assert ui.rows()[0][2] == "RE-NEU" and ui.rows()[table.cursor_row][2] == numbers[2]


async def test_the_bar_goes_to_the_record_that_was_booked(writing):
    ui = writing
    await ui.go("1.6")
    await ui.keys("f6")
    ui.screen.query_one("#f-contact_name", Input).value = "Zebra Handel"
    await ui.keys("f2")
    await ui.type("muster", "enter", "f12")
    table = ui.screen.query_one("#table", DataTable)
    assert table.cursor_row > 0 and "Zebra Handel" in ui.rows()[table.cursor_row]


async def test_nothing_to_remind_of(ui, zoho):
    await ui.go("3.4")
    row = next(i for i, r in enumerate(ui.rows()) if r[3] == "Zu zahlen")
    await ui.keys(*["down"] * row, "9", "enter")
    assert isinstance(ui.screen, ListScreen) and "nur an offene Rechnungen" in ui.message()
    await ui.keys("f12")
    await ui.go("1.1")
    await ui.keys("9", "enter")  # the newest invoice is a draft
    assert isinstance(ui.screen, ListScreen) and "noch ein Entwurf" in ui.message()
    await ui.keys("f9")
    assert "Zahlungserinnerung senden" not in [text for _, text in ui.screen.actions]
