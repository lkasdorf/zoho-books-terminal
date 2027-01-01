"""The app: company, menu, reports, log and help."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, timedelta

from rich.markup import escape
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Center, Container, Grid, Horizontal, Vertical
from textual.message import Message
from textual.theme import Theme
from textual.widgets import DataTable, Footer, Input, Label, OptionList, Static
from textual.widgets.option_list import Option

from .. import __version__
from ..ahead import Ahead
from ..api import ApiError
from ..cashflow import spans
from ..config import LOCKED, OVERVIEW, ROOMY, WRITE, ConfigError, Settings, save_language, save_view
from ..i18n import language, other, t, use
from ..masters import Choice, fold
from ..modules import LISTS, MODULES, Column, Entry, menu_for
from ..reports import REPORTS, SIDES, Side, run
from ..session import DemoWorld, Query, Session, open_company
from ..tables import Table
from ..values import InputError, parse_date, show_date
from ..work import PARTS
from ..writes import GateError
from .bank import MatchScreen, choose_way
from .base import EXPECTED, BaseScreen, count, fill_table, key, width_of
from .booking import form_screen
from .cashchart import HEIGHT, WIDTH, CashChart
from .desk import Desk, Layout, lay_out
from .dialogs import ChoiceDialog, PeriodDialog, TextDialog, TextView
from .help import HELP
from .hours import bill_hours
from .lists import SORT, ListScreen, RecordScreen, SearchScreen, Sortable, export
from .logo import Logo
from .rates import enter_rate
from .settings import SettingsScreen
from .statement import TASKS, choose_account
from .week import WeekScreen

THREADS = 64  # threads start only when needed
ROOM = (120, 40)  # a window of this size has room for the chart in the menu
TALL = 4  # head, message, keys and command line, the rest of the window is free for the menu

NOTHING = dict.fromkeys(PARTS, 0)  # rows before Zoho has answered

GREEN = Theme(
    name="gruen",
    primary="#39d353",
    secondary="#2ea043",
    accent="#e3b341",
    foreground="#b8f5c0",
    background="#04120a",
    surface="#07190e",
    panel="#0c2416",
    success="#39d353",
    warning="#e3b341",
    error="#ff6b5e",
    dark=True,
)


class CompanyScreen(BaseScreen):
    """The first screen: which books."""

    TITLE = "Firma wählen"
    BINDINGS = [
        Binding("f12", "back", "Zurück", show=False, priority=True),
        *key("f2", "app.language", "English"),
    ]

    class Loaded(Message):
        """One company has fetched all it can fetch now."""

    def lines(self) -> list[str]:
        """One line per company."""
        out = []
        for number, company in enumerate(self.app.companies.values(), 1):
            level = WRITE if self.app.world else self.app.settings.level(company.key)
            what = t("Books und Expense") if "expense" in company.products else "Books"
            out.append(escape(f"{number}  {company.name:<28} {what:<20} {t(level)}"))
        return out

    def notice(self) -> str:
        settings = self.app.settings
        if self.app.world:
            return t("Vorführung mit erfundenen Daten, ohne Verbindung zu Zoho.")
        if not self.app.companies:
            return t("Noch keine Firma eingerichtet: zoho-terminal einrichten, zum Ansehen zoho-terminal --demo")
        if any(settings.level(name) == LOCKED for name in self.app.companies):
            return t("gesperrt: Freigabe in einer Konsole mit zoho-terminal freigabe <firma> lesen")
        return t("Nummer oder Enter öffnet die Firma.")

    def body(self) -> list:
        return [
            Logo(),
            Static(f"zoho-terminal {__version__}", id="welcome"),
            Center(OptionList(*map(Option, self.lines()), id="companies")),
            Static(escape(self.notice()), id="codes"),
        ]

    def relabel(self) -> None:
        for index, line in enumerate(self.lines()):
            self.query_one("#companies", OptionList).replace_option_prompt_at_index(index, line)
        self.query_one("#codes", Static).update(escape(self.notice()))
        self.say("")
        self.on_company_screen_loaded()

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#companies").focus()
        if self.app.first:
            first, self.app.first = self.app.first, ""
            self.open(first)
        else:
            self.prepare()

    def prepare(self) -> None:
        """Fetch for every released company while the person chooses. Nothing is asked for a locked one."""
        app, (width, height) = self.app, self.app.size
        room = width >= ROOM[0] and height >= ROOM[1]
        for name in app.companies:
            if app.world or app.settings.level(name) != LOCKED:
                groups = [entries for _, entries in menu_for(app.companies[name].products)]
                large = bool(lay_out(ROOMY, width - 2, height - TALL, groups, NOTHING, (0, 0)))
                ahead = Ahead(app.open_session(name), room, large, lambda: self.post_message(self.Loaded()))
                app.ahead[name] = ahead
                app.loads.append(ahead.start())
        self.on_company_screen_loaded()

    def on_company_screen_loaded(self) -> None:
        if self.working or self.app.session:
            return
        failed = [a for a in self.app.loads if a.problem]
        if failed:
            self.say(f"{failed[0].session.company.name}: {failed[0].problem}", "error")
        elif any(a.busy for a in self.app.loads):
            self.say(t("Die Daten werden schon geladen ..."), "busy")
        elif self.app.loads:
            self.say(t("Die Daten sind geladen"))

    def on_resize(self) -> None:
        self.call_after_refresh(self.fit)

    def fit(self) -> None:
        logo = self.query_one(Logo)
        logo.fit(sum(w.virtual_region_with_margin.height for w in logo.siblings))

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        self.query_one(Logo).show(list(self.app.companies.values())[event.option_index].logo)
        self.call_after_refresh(self.fit)

    def on_key(self, event) -> None:
        keys = list(self.app.companies)
        if event.character and event.character.isdigit() and 1 <= int(event.character) <= len(keys):
            event.stop()
            self.open(keys[int(event.character) - 1])

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.open(list(self.app.companies)[event.option_index])

    def open(self, name: str) -> None:
        self.query_one("#companies", OptionList).highlighted = list(self.app.companies).index(name)

        def ready(session: Session) -> None:
            self.app.session = session
            self.app.push_screen(MenuScreen())

        ahead = self.app.ahead.pop(name, None)

        def work() -> Session:
            return ahead.session if ahead and ahead.fresh and not ahead.problem else self.app.open_session(name)

        self.job(work, ready, t("{} wird geöffnet ...", self.app.companies[name].name))

    def action_back(self) -> None:
        self.app.action_quit_safely()


class MenuScreen(Desk, BaseScreen):
    """All menu entries with their numbers and the command line. What a large window adds is in desk.py."""

    TITLE = "Hauptmenü"
    connected = False
    user = ""  # whose login this is
    BINDINGS = [
        *key("f12", "back", "Firma", "escape"),
        *key("f2", "app.language", "English"),
        *key("f4", "view", "Ansicht"),
        *key("f5", "reload", "Neu laden", "ctrl+r"),
    ]

    def menu(self) -> tuple[tuple[str, tuple[Entry, ...]], ...]:
        return menu_for(self.app.session.company.products)

    def write_groups(self) -> None:
        """Every block of the menu in the language and the view of the moment."""
        for group, (title, entries) in zip(self.query(".group").results(Static), self.menu(), strict=True):
            group.border_title = title if self.layout_ else ""
            if self.layout_:
                group.update(self.group_text(entries))
                continue
            lines = [f"[@click=screen.open('{e.number}')]{e.number:<4} {escape(e.title)}[/]" for e in entries]
            group.update("\n".join([f"[b]{escape(title)}[/b]", *lines]))

    def body(self) -> list:
        self.entries: dict[str, Entry] = {e.number: e for _, entries in self.menu() for e in entries}
        return [
            Container(
                Grid(*[Static(classes="group") for _ in self.menu()], id="menu"),
                Container(CashChart(), Logo(self.app.session.company.logo), *self.parts(), id="start"),
                id="main",
            ),
            Horizontal(Label(self.prompt(), id="prompt"), Input(id="command", compact=True), id="command-line"),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.write_groups()
        self.query_one("#command").focus()
        self.connect()

    def extras(self) -> tuple[str, str]:
        return __version__, self.user

    def ask_user(self) -> None:
        """Whose login this is. It needs no answer: some logins may not read the users."""
        masters = self.session.masters

        def found(name: str) -> None:
            self.user = name
            self.refresh_top()

        def run() -> None:
            try:
                name = masters.owner()
            except EXPECTED:
                return
            if self.is_attached and self.app.is_running:  # the company may have been left meanwhile
                self.app.call_from_thread(found, name)

        self.run_worker(run, thread=True)

    def prompt(self) -> str:
        return t("Auswahl oder Suchwort ===>")

    def relabel(self) -> None:
        self.entries = {e.number: e for _, entries in self.menu() for e in entries}
        self.write_groups()
        self.fit()  # the titles of the other language have another length
        self.paint_parts()
        self.query_one("#prompt", Label).update(self.prompt())
        self.query_one("#command", Input).value = ""
        self.chart.paint()
        if not self.working:
            self.greet()

    def on_resize(self) -> None:
        self.call_after_refresh(self.fit)

    def fit(self) -> None:
        """A large window has frames. In others chart and logo take the room below the entries.

        They stand side by side, one above the other, or the chart alone.
        """
        before, logo = self.layout_, self.query_one(Logo)
        self.layout_ = self.wanted((logo.wide, logo.high))
        if self.layout_ != before:
            self.place_parts()
            self.write_groups()
            self.chart.framed = self.layout_ is not None
        if self.layout_:
            self.chart.appear(True, self.connected)
            if self.connected and not self.work and not self.trouble:
                self.look()
            return
        body, start, chart = self.query_one("#body").size, self.query_one("#start"), self.chart
        high, wide = (
            body.height - self.lines() - 3,
            body.width,
        )  # a free line above and below them, and the command line
        chart.appear(HEIGHT <= high and WIDTH <= wide, self.connected)
        beside = 0 < logo.high <= high and logo.wide + 4 + WIDTH <= wide
        below = 0 < logo.high <= high - HEIGHT - 1 and logo.wide <= wide
        alone = not chart.display and 0 < logo.high <= high and logo.wide <= wide
        logo.display = beside or below or alone
        start.set_class(not beside, "stacked")

    def lines(self) -> int:
        """Height of the menu without frames. Measured it would be wrong until the entries stand in their places."""
        columns, sizes = 2 if self.has_class("-narrow") else 4, [len(entries) + 1 for _, entries in self.menu()]
        rows = [max(sizes[n : n + columns]) for n in range(0, len(sizes), columns)]
        return sum(rows) + len(rows) - 1

    def wanted(self, logo: tuple[int, int] = (0, 0), view: str = "") -> Layout | None:
        """How the parts would stand in this window."""
        width, height = self.query_one("#body").size
        groups = [entries for _, entries in self.menu()]
        rows = {part: len(self.work.rows.get(part, [])) for part in PARTS} if self.work else NOTHING
        return lay_out(view or self.app.settings.view or ROOMY, width, height - 1, groups, rows, logo)

    @property
    def chart(self) -> CashChart:
        return self.query_one(CashChart)

    def connect(self) -> None:
        """Read the login and ask Zoho, then load the chart. The menu works meanwhile."""
        ahead, client = self.session.ahead, self.session.client
        work = ahead.connected.result if ahead and not self.connected else lambda: client.get("organizations")

        def ready(_) -> None:
            self.connected, self.trouble = True, ""
            self.greet()
            if not self.user:
                self.ask_user()
            if self.chart.display:
                self.chart.load()
            if self.layout_:
                self.look()

        def failed(error: BaseException) -> None:
            # the chart asks several times at once, and Zoho counts every failed login
            self.session.ahead = None
            self.say(t("{}. F5 versucht es noch einmal", error), "error")
            self.chart.fail(t("keine Verbindung zu Zoho"))
            if not self.looking:
                self.looked(None, t("keine Verbindung zu Zoho"))

        self.job(work, ready, t("Verbindung zu Zoho wird aufgebaut ..."), failed)

    def action_reload(self) -> None:
        self.connect()

    def on_screen_resume(self) -> None:
        super().on_screen_resume()
        command = self.query_one("#command", Input)
        command.value = ""
        command.focus()
        self.look_again()
        self.chart.paint()

    def greet(self) -> None:
        session = self.session
        left = session.client.remaining
        text = t("Vorführung mit erfundenen Daten. ") if session.demo else ""
        self.say(
            text
            + (t("Schreibmodus") if session.gate.write_mode else t("Lesemodus"))
            + t(", 8.2 schaltet um. F1 Hilfe")
            + (t(". Noch {} Zoho-Abrufe heute", left) if left is not None else "")
        )

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text:
            return
        number, _, rest = text.partition(" ")
        new = number.endswith("+")
        if entry := self.entries.get(number.rstrip("+").rstrip(".")):
            self.start(entry, rest.strip(), new)
            return
        if (
            number[0].isdigit()
            and not rest
            and number.replace(".", "").isdigit()
            and len(number) <= 4
            and "." in number
        ):
            self.say(t("Menüpunkt {} gibt es nicht", number), "error")
            return
        hits = [e for e in self.entries.values() if fold(e.title).startswith(fold(text))]
        exact = [e for e in hits if fold(e.title) == fold(text)]
        if len(exact or hits) == 1:
            self.start((exact or hits)[0])
        elif exact:
            numbers = ", ".join(n for n, e in self.entries.items() if e in exact)
            self.say(t("Mehrere Menüpunkte heißen so: {}", numbers), "warn")
        else:
            self.app.push_screen(SearchScreen(text))

    def action_open(self, number: str) -> None:
        self.start(self.entries[number])

    def start(self, entry: Entry, text: str = "", new: bool = False) -> None:
        kind, _, name = entry.what.partition(":")
        if kind == "list":
            module = LISTS[name]
            if new and name == "currencies":  # they come from Zoho, what is entered here is their rate
                enter_rate(self)
            elif new and not module.form:
                self.say(t("{} lassen sich hier nicht erfassen", module.title), "error")
            elif new:
                self.app.push_screen(form_screen(module.form))
            else:
                self.app.push_screen(ListScreen(module, Query(text=text)))
        elif kind == "form":
            self.app.push_screen(form_screen(name))
        elif kind == "report":
            self.app.push_screen(ReportScreen(name))
        else:
            {
                "company": self.action_back,
                "mode": self.switch_mode,
                "log": lambda: self.app.push_screen(LogScreen()),
                "check": self.check,
                "help": self.app.action_help,
                "language": self.app.action_language,
                "view": self.action_view,
                "settings": lambda: self.app.push_screen(SettingsScreen()),
                "times": lambda: self.times(text),
                "bill": lambda: bill_hours(self),
                "import": lambda: choose_account(self, "import"),
                "reconcile": lambda: choose_account(self, "reconcile"),
            }[name]()

    def times(self, text: str) -> None:
        """The timesheet of this week, or of the one with the day that was typed after the number."""
        try:
            day = parse_date(text) if text else date.today()
        except InputError as exc:
            self.say(str(exc), "error")
            return
        self.app.push_screen(WeekScreen(day))

    def action_view(self) -> None:
        """The other view of a large window, from now on and for the next start."""
        self.query_one("#command", Input).value = ""
        if not self.layout_:
            self.say(t("Für eine andere Ansicht ist das Fenster zu klein"), "warn")
            return
        other = ROOMY if self.layout_.view == OVERVIEW else OVERVIEW
        if self.wanted(view=other).view != other:
            self.say(t("Für die Übersicht ist das Fenster zu klein. Eine kleinere Schrift schafft Platz"), "warn")
            return
        self.greet()
        self.app.set_view(other)

    def switch_mode(self) -> None:
        gate = self.session.gate
        self.query_one("#command", Input).value = ""
        if gate.write_mode:
            gate.switch_off()
            self.say(t("Lesemodus"), "good")
        else:
            try:
                gate.switch_on()
            except GateError as exc:
                self.say(t("{} Freigabe: zoho-terminal freigabe {} schreiben", exc, self.session.company.key), "error")
                return
            self.say(
                t("Schreibmodus für {}. Jede Buchung braucht noch Vorschau und Bestätigung", self.session.company.name),
                "warn",
            )
        self.refresh_top()

    def check(self) -> None:
        session = self.session
        self.query_one("#command", Input).value = ""

        def look() -> str:
            # Zoho names every company this login belongs to, whichever one was asked for
            known = session.client.get("organizations", essential=True)["organizations"]
            company = session.company
            name = next((o.get("name") for o in known if str(o.get("organization_id")) == company.org_id), None)
            if name is None:
                raise ApiError(t("Dieser Zugang kennt die Organisation {} ({}) nicht", company.org_id, company.name))
            state = session.client.tokens.state()
            return t(
                "Verbindung steht: {}. Token noch {} Minuten gültig, {} Token-Anfragen in zehn "
                "Minuten, noch {} Abrufe heute. Protokoll: {}",
                name,
                state["minutes"],
                state["requests"],
                session.client.remaining,
                session.gate.log.folder,
            )

        self.job(look, lambda text: self.say(text, "good"))

    def action_back(self) -> None:
        if self.session:
            self.session.gate.switch_off()
        self.app.session = None
        self.app.pop_screen()


def last_month(day: date) -> date:
    """The first day of the month before."""
    return (day.replace(day=1) - timedelta(days=1)).replace(day=1)


class MonthTable(DataTable):
    """Left and right turn to other months. Scrolling would cut amounts, and a cut amount looks like another one."""

    BINDINGS = [
        Binding("left", "screen.turn(1)", show=False),
        Binding("right", "screen.turn(-1)", show=False),
    ]


YEARLY = ("months", "party", "payers", "payer")  # these begin with the last 12 months


class ReportScreen(Sortable, BaseScreen):
    """One report for a period."""

    BINDINGS = [
        *key("f5", "reload", "Neu laden", "ctrl+r"),
        *key("f7", "period", "Zeitraum", "ctrl+f"),
        *SORT,
        *key("f4", "account", "Konto"),
        *key("f6", "whole", "Alle Konten"),
        *key("ctrl+e", "export", "Export"),
    ]

    def __init__(self, report: str, start: date | None = None, end: date | None = None, account: Choice | None = None):
        super().__init__()
        self.report = REPORTS[report]
        self.end = end or date.today()
        begins = {"statement": last_month(self.end), **dict.fromkeys(YEARLY, spans(self.end, 11)[0][0])}
        self.start = start or begins.get(self.report.shape, self.end.replace(month=1, day=1))
        self.account = account
        self.later = 0  # so many of the latest months are out of view
        self.whole = False  # the trial balance also with the accounts that have no balance
        self.changed = False  # a record opened from here

    @property
    def needs_account(self) -> bool:
        return self.report.shape in ("account", "statement", "party", "payer")

    def check_action(self, action: str, parameters: tuple) -> bool | None:
        return action != "whole" or self.report.shape == "balance"

    @property
    def active_bindings(self) -> dict:
        """F6 says what it does next."""
        keys = super().active_bindings
        if self.whole and "f6" in keys:
            keys["f6"] = keys["f6"]._replace(binding=replace(keys["f6"].binding, description=t("Nur mit Saldo")))
        return keys

    def action_whole(self) -> None:
        self.whole = not self.whole
        self.refresh_bindings()
        self.action_reload()

    @property
    def side(self) -> Side | None:
        return SIDES.get("customeraccount" if self.report.shape == "payer" else self.report.key)

    def headline(self) -> str:
        name = f"{self.report.title} {self.account.label}" if self.account else self.report.title
        if self.side and self.account:
            return name  # names are long, and the period stands in the first and the last line
        span = t("{} bis {}", show_date(self.start), show_date(self.end))
        return f"{name} | " + (t("Stand {}", show_date(self.end)) if self.report.as_of else span)

    def body(self) -> list:
        return [
            (MonthTable if self.report.shape == "months" else DataTable)(id="table", cursor_type="row"),
            Static("", id="sums"),
            Static(
                {
                    "tree": t("Enter auf einem Konto öffnet das Kontoblatt"),
                    "balance": t("Enter auf einem Konto öffnet das Kontoblatt, F6 zeigt auch Konten ohne Saldo"),
                    "months": t("Enter auf einem Konto öffnet das Kontoblatt. Cent und Kontonummern stehen im Export"),
                    "statement": t("Enter öffnet die Buchung, F7 ändert den Zeitraum, F4 das Konto"),
                    "party": t("Enter öffnet die Buchung, F7 ändert den Zeitraum, F4 wählt einen anderen Kontakt"),
                    "payers": t(
                        "Dauer in Tagen ab Rechnungsdatum, Verzug ab Fälligkeit, Minus heißt früher. "
                        "Enter zeigt die Rechnungen des Kunden"
                    ),
                    "payer": t(
                        "Dauer in Tagen ab Rechnungsdatum, Verzug ab Fälligkeit, bei offenen bis heute. "
                        "Enter öffnet die Rechnung"
                    ),
                }.get(self.report.shape, ""),
                id="codes",
            ),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#table").focus()
        if self.needs_account and not self.account:
            self.action_account()
        else:
            self.action_reload()

    def action_reload(self) -> None:
        account, session, whole = self.account, self.session, self.whole
        if self.needs_account and not account:
            self.say(t("F4 wählt den Kontakt") if self.side else t("F4 wählt das Konto"), "warn")
            return

        def shown(table: Table) -> None:
            self.later = 0
            self.query_one("#sums", Static).update(escape(table.summary))
            self.put(table)
            if self.report.shape in ("statement", "party", "payer") and not self.order:  # the latest is looked for
                self.query_one("#table", DataTable).move_cursor(row=len(table.rows) - 1)
            self.refresh_top()
            told = " ".join(table.notes) or table.checked or count(len(table.rows), "Zeile", "Zeilen")
            self.say(told, "warn" if table.notes else "")

        self.job(
            lambda: run(
                session.client,
                self.report.key,
                self.start,
                self.end,
                account.id if account else "",
                account.label if account else "",
                whole,
            ),
            shown,
        )

    @property
    def remark(self) -> str:
        if self.report.shape in ("tree", "months", "balance"):
            return t(". Die Abschnitte bleiben stehen")
        if self.report.shape in ("statement", "party"):
            return t(". Der Saldo ist immer der Stand nach der jeweiligen Buchung")
        return ""

    def draw(self) -> None:
        self.show_months() if self.report.shape == "months" else super().draw()

    def show_months(self) -> None:
        """The names, as many whole months as there is room for, and the total."""
        table, widget = self.table_, self.query_one("#table", DataTable)
        text, row, last = table.text(), widget.cursor_row, len(table.columns) - 1
        wide = [width_of(table, text, i) + 2 * widget.cell_padding for i in range(last + 1)]
        room = widget.size.width - widget.styles.scrollbar_size_vertical - wide[0] - wide[last]
        months = range(2, last)
        # turned back as far as it goes, the first month is in view
        first_end = max([2, *(i for i in months if sum(wide[2 : i + 1]) <= room)])
        self.later = max(0, min(self.later, last - 1 - first_end))
        end = last - 1 - self.later
        first = min([end, *(i for i in months if i < end and sum(wide[i : end + 1]) <= room)])
        fill_table(widget, table, only=[0, *range(first, end + 1), last])
        widget.move_cursor(row=row)
        shown, names = end - first + 1, [table.columns[i].title for i in (first, end)]
        part = t("{} bis {}, {} von {} Monaten. Links und Rechts blättern", *names, shown, len(months))
        self.query_one("#sums", Static).update(part if shown < len(months) else "")

    def on_resize(self) -> None:
        if self.table_ and self.report.shape == "months":
            self.call_after_refresh(self.show_months)

    def action_turn(self, by: int) -> None:
        if self.table_:
            self.later += by
            self.show_months()

    def action_period(self) -> None:
        def chosen(span: tuple[date, date] | None) -> None:
            if span:
                self.start, self.end = span
                self.action_reload()

        self.app.push_screen(PeriodDialog(self.report.title, self.start.isoformat(), self.end.isoformat()), chosen)

    def action_account(self) -> None:
        if not self.needs_account:
            self.say(t("Dieser Bericht gilt für alle Konten"), "warn")
            return

        def chosen(choice: Choice | None) -> None:
            if choice:
                self.account = choice
            if choice or not self.account:
                self.action_reload()

        kind = self.side.masters if self.side else "banks" if self.report.shape == "statement" else "accounts"
        title = MODULES[kind].single if self.side else t("Konto")
        self.job(
            lambda: self.session.masters.choices(kind),
            lambda rows: self.app.push_screen(ChoiceDialog(title, rows), chosen),
            t("Kontakte werden geladen ...") if self.side else t("Kontenplan wird geladen ..."),
        )

    def action_back(self) -> None:
        self.dismiss(self.changed)  # whoever opened it goes on with the next code

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if not self.table_ or not self.table_.refs:
            return
        ref = self.table_.refs[event.cursor_row]
        if self.report.shape not in ("tree", "months", "balance"):
            if ref and self.report.shape == "payers":
                who = Choice(ref[1], str(self.table_.rows[event.cursor_row][0]))
                self.app.push_screen(ReportScreen("payer", self.start, self.end, who), self.after_record)
            elif ref:
                module = MODULES[ref[0]]
                self.app.push_screen(RecordScreen(module, {module.id_field: ref[1]}), self.after_record)
            return
        if not ref:
            self.say(t("Ein Kontoblatt gibt es nur zu einem Konto"), "warn")
            return
        name, code = (str(value or "") for value in self.table_.rows[event.cursor_row][:2])
        start = self.start if not self.report.as_of else self.end.replace(month=1, day=1)
        self.job(
            lambda: self.session.masters.account_of(ref[1], code, name),
            lambda account: self.app.push_screen(ReportScreen("account", start, self.end, account)),
        )

    def after_record(self, changed: bool | None) -> None:
        if changed:
            self.changed = True
            self.action_reload()

    def action_export(self) -> None:
        table = self.table_
        if table:
            export(self, lambda: table)
        else:
            self.say(t("Es ist noch kein Bericht geladen"), "warn")


class LogScreen(Sortable, BaseScreen):
    """The bookings of this machine."""

    TITLE = "Buchungsprotokoll dieses Rechners"
    BINDINGS = [*key("f5", "reload", "Neu laden", "ctrl+r"), *SORT, *key("ctrl+e", "export", "Export")]
    COLUMNS = (
        Column("zeit", "Zeit", 19),
        Column("firma", "Firma", 8),
        Column("aktion", "Aktion", 34),
        Column("ergebnis", "Ergebnis", 10),
        Column("kontrolle", "Kontrolle", 44),
        Column("benutzer", "Benutzer", 16),
        Column("id", "Zoho-ID", 20),
        Column("meldung", "Meldung", 50),
    )

    def body(self) -> list:
        return [
            DataTable(id="table", cursor_type="row", zebra_stripes=True),
            Static(t("Enter zeigt alle Schritte"), id="codes"),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#table").focus()
        self.action_reload()

    def action_reload(self) -> None:
        def shown(rows: list[dict]) -> None:
            self.rows = rows
            table = Table(
                t("Buchungsprotokoll"),
                self.COLUMNS,
                [
                    [
                        str(r["zeit"])[:19].replace("T", " "),
                        *[t(r[c.key]) if c.key == "ergebnis" else r.get(c.key) for c in self.COLUMNS[1:]],
                    ]
                    for r in rows
                ],
            )
            self.put(table)
            self.say(t("{} in {}", count(len(rows), "Buchung", "Buchungen"), self.session.gate.log.folder))

        self.job(self.session.gate.log.bookings, shown, t("Protokoll wird gelesen ..."))

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if self.rows:
            text = json.dumps(self.rows[self.places[event.cursor_row]]["schritte"], indent=1, ensure_ascii=False)
            self.app.push_screen(TextView(t("Schritte dieser Buchung"), text))

    def action_export(self) -> None:
        export(self, lambda: self.table_)


class ZohoTerminal(App):
    TITLE = "zoho-terminal"
    ENABLE_COMMAND_PALETTE = False
    CSS_PATH = "terminal.tcss"
    HORIZONTAL_BREAKPOINTS = [(0, "-narrow"), (112, "-wide")]
    BINDINGS = [
        Binding("f1", "help", "Hilfe", priority=True),
        Binding("f3", "menu", "Menü", priority=True),
        Binding("ctrl+g", "search", "Suche", priority=True),
        Binding("ctrl+q", "quit_safely", "Ende", priority=True),
    ]

    def __init__(self, settings: Settings, world: DemoWorld | None = None, first: str = ""):
        super().__init__()
        self.settings, self.world, self.first = settings, world, first
        self.session: Session | None = None
        self.booking = False  # a request to book is on its way
        self.companies = world.companies if world else settings.companies
        self.ahead: dict[str, Ahead] = {}  # not opened yet
        self.loads: list[Ahead] = []

    def open_session(self, name: str) -> Session:
        return self.world.open(name) if self.world else open_company(name, self.settings)

    def on_unmount(self) -> None:
        for ahead in self.loads:
            ahead.stop()

    def on_mount(self) -> None:
        # On Windows every running timer of Textual holds a thread of this pool. The usual size,
        # cores + 4, leaves none for the requests to Zoho on a small machine.
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(THREADS))
        self.register_theme(GREEN)
        self.theme = "gruen"
        self.push_screen(CompanyScreen())

    def compose(self) -> ComposeResult:
        yield Vertical()

    def get_key_display(self, binding: Binding) -> str:
        return t("Strg+{}", binding.key[-1].upper()) if binding.key.startswith("ctrl+") else binding.key.upper()

    def check_action(self, action: str, parameters: tuple) -> bool | None:
        return self.session is not None or action not in ("menu", "search")

    def _dialog_open(self) -> bool:
        return self.booking or self.screen.is_modal

    def open_statement(self, account: Choice, report: str = "statement", after: Callable | None = None) -> None:
        self.push_screen(ReportScreen(report, account=account), after)

    def open_account(self, task: str, account: dict, after: Callable) -> None:
        """What the statement of a bank account is needed for: import it, take that back, or reconcile."""
        TASKS[task](self.screen, account, after)

    def open_line(self, line: dict, after: Callable, new: bool = False) -> None:
        """A line of the bank: what could belong to it, or right away the form for a new booking."""
        if new:
            choose_way(self.screen, line, after)
        else:
            self.push_screen(MatchScreen(line), after)

    def action_language(self) -> None:
        """The other language, from now on and for the next start."""
        if self._dialog_open():
            return
        use(other())
        self.settings.language = language()
        if self.session:
            self.session.masters.reload("draft_reports")  # the only kept list with words of ours
        for screen in self.screen_stack:
            if isinstance(screen, (CompanyScreen, MenuScreen, SettingsScreen)):
                screen.relabel()
                screen.refresh_top()
                screen.query_one(Footer).refresh(recompose=True)
        try:
            save_language(language())
        except (ConfigError, OSError) as exc:
            self.screen.say(t("Die Sprache gilt nur für diesen Lauf, sie ließ sich nicht speichern: {}", exc), "warn")

    def set_view(self, view: str) -> bool:
        """This view of the main menu, from now on and for the next start. False if the window is too small for it."""
        self.settings.view = view
        menu = next(screen for screen in self.screen_stack if isinstance(screen, MenuScreen))
        menu.fit()
        menu.paint_parts()
        try:
            save_view(view)
        except (ConfigError, OSError) as exc:
            self.screen.say(t("Die Ansicht gilt nur für diesen Lauf, sie ließ sich nicht speichern: {}", exc), "warn")
        return menu.layout_ is not None and menu.layout_.view == view

    def action_help(self) -> None:
        if not self._dialog_open():
            self.push_screen(TextView(t("Hilfe"), HELP[language()], markup=True))

    def action_menu(self) -> None:
        """Back to the menu. An open form asks to be left on purpose."""
        if self._dialog_open() or not self.session:
            return
        if any(getattr(s, "unsaved", False) for s in self.screen_stack):
            self.screen.say(t("Eine Erfassung ist offen. Mit F12 verlassen, dann F3"), "warn")
            return
        while not isinstance(self.screen, MenuScreen):
            self.pop_screen()

    def action_search(self) -> None:
        if self._dialog_open() or not self.session:
            return

        def go(text: str | None) -> None:
            if text:
                self.push_screen(SearchScreen(text))

        self.push_screen(TextDialog(t("Suche in allen Bereichen")), go)

    def action_quit_safely(self) -> None:
        if self.booking:
            self.screen.say(t("Die Buchung läuft, bitte warten"), "warn")
        else:
            self.exit()
