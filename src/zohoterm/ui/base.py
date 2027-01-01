"""What every screen has: head line, message line, keys at the bottom, work in the background."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

import requests
from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen, Screen
from textual.widgets import DataTable, Footer, Input, Static
from textual.widgets.input import Selection

from .. import i18n
from ..api import ApiError
from ..config import ConfigError
from ..i18n import t
from ..journal import LogError
from ..masters import Choice, fold
from ..secrets import SecretsError
from ..tables import Table
from ..taccounts import Entry, draw
from ..token import TokenError
from ..values import NUMBERS, InputError, next_day, show_date
from ..writes import GateError

EXPECTED = (
    ApiError,
    TokenError,
    SecretsError,
    ConfigError,
    LogError,
    InputError,
    GateError,
    OSError,
    requests.RequestException,
    subprocess.SubprocessError,
)


def key(name: str, action: str, text: str, other: str = "") -> list[Binding]:
    """A function key, and a Ctrl key for terminals that keep the function key to themselves."""
    # Windows Terminal goes to full screen with F11, so the footer names the key that arrives here
    shown = other if name == "f11" and os.environ.get("WT_SESSION") else name
    return [Binding(each, action, text, show=each == shown, priority=True) for each in (name, other) if each]


class DateInput(Input):
    """An input for a day. As in QuickBooks, + and - move the day that stands there by one."""

    dated = True
    so_far = ""  # the characters typed since the cursor came here

    def on_key(self, event) -> None:
        typed = event.character or ""
        if not self.dated or not typed:
            return
        before, self.so_far = self.so_far, self.so_far + typed
        whole = set(self.selection) == {0, len(self.value)}
        if typed in "+-" and (whole or self.selection.is_empty) and (text := next_day(self.value, typed)):
            self.value, self.selection = text, Selection(0, len(text))
        elif typed.isdecimal() and whole and before in ("+", "-"):
            self.value = before + typed  # the sign was the beginning of +7, which counts from today
            self.cursor_position = len(self.value)
        else:
            return
        event.stop()
        event.prevent_default()

    def on_blur(self) -> None:
        self.so_far = ""


class TAccounts(Static):
    """The lines of a journal as T accounts, as many side by side as the width allows."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.entries: tuple[Entry, ...] = ()
        self.drawn_for = 0

    def show(self, entries: tuple[Entry, ...]) -> None:
        self.entries, self.display = entries, bool(entries)
        self._draw_accounts(self.size.width or self.app.size.width - 4)

    def on_resize(self) -> None:
        if self.size.width != self.drawn_for:  # its height changes with every account
            self._draw_accounts(self.size.width)

    def _draw_accounts(self, width: int) -> None:
        self.drawn_for = width
        self.update(draw(self.entries, width))


class Jobs:
    """Work in the background, for screens and boxes. What goes on is told with say()."""

    working = False

    def job(
        self,
        work: Callable,
        done: Callable | None = None,
        busy: str = "",
        failed: Callable | None = None,
    ) -> bool:
        """Run work() in a thread, then done(result) here. One at a time per screen."""
        if self.working:
            self.say(t("Bitte warten, es läuft noch eine Abfrage"), "warn")
            return False
        self.working = True
        self.say(busy or t("Zoho wird gefragt ..."), "busy")

        def finish(result=None, error: BaseException | None = None) -> None:
            self.working = False
            if not self.is_attached:
                return
            if error is not None:
                self.say(str(error), "error")
                if failed:
                    failed(error)
                return
            self.say("")
            if done:
                done(result)

        def run() -> None:
            try:
                result = work()
            except EXPECTED as exc:
                back(None, exc)
                return
            back(result)

        def back(*args) -> None:
            if self.app.is_running:  # the person may have quit meanwhile
                self.app.call_from_thread(finish, *args)

        self.run_worker(run, thread=True)
        return True


class BaseScreen(Jobs, Screen):
    """Head, body, message line and keys. Subclasses fill body()."""

    TITLE = ""
    BINDINGS = [*key("f12", "back", "Zurück", "escape")]

    def compose(self) -> ComposeResult:
        yield Static(id="top")
        yield Vertical(*self.body(), id="body")
        yield Static(id="message")
        yield Footer(show_command_palette=False)

    def body(self) -> list:
        return []

    def on_mount(self) -> None:
        self.refresh_top()
        self.set_interval(20, self.refresh_top)

    def on_screen_resume(self) -> None:
        self.refresh_top()

    @property
    def session(self):
        return self.app.session

    @property
    def unsaved(self) -> bool:
        """Whether something was typed here that F3 must not throw away."""
        return False

    def headline(self) -> str:
        return t(self.TITLE)

    def extras(self) -> tuple[str, str]:
        """More for the head line, behind the name of the program and before the mode."""
        return "", ""

    def refresh_top(self) -> None:
        session, top = self.app.session, self.query_one("#top", Static)
        name, company, writing = " ZOHO TERMINAL", "", False
        if session:
            company = f"  {session.company.name}"
            writing = session.gate.write_mode
        mode = (t("SCHREIBEN") if writing else t("LESEN")) if session else ""
        right = f"{mode}  {show_date(datetime.now())} {datetime.now():%H:%M} "
        top.set_class(writing, "writing")
        width, title, (version, user) = max(self.app.size.width, 40), self.headline(), self.extras()
        room = width - len(name) - len(company) - len(right) - 2
        if version and room > len(version):
            name, room = f"{name} {version}", room - len(version) - 1
            title = title if len(title) <= room else ""  # the version is worth more than half a title
        if user and room >= len(title) + len(user) + 2:
            right, room = f"{user}  {right}", room - len(user) - 2
        left, middle = name + company, title[: max(room, 0)].center(max(room, 0))
        top.update(escape(f"{left} {middle} {right}"))

    @property
    def active_bindings(self) -> dict:
        """For the keys at the bottom: their texts in the language of the moment."""
        return {
            name: active._replace(binding=replace(active.binding, description=t(active.binding.description)))
            for name, active in super().active_bindings.items()
        }

    # --- messages ---

    def say(self, text: str, kind: str = "") -> None:
        message = self.query_one("#message", Static)
        message.set_classes(kind)
        message.update(escape(text))

    def action_back(self) -> None:
        self.app.pop_screen()


def count(number: int, one: str, many: str) -> str:
    return f"{number} {t(one) if number == 1 else i18n.many(many)}"


class Dialog(ModalScreen):
    """A box over the screen. Esc and F12 close it without a result."""

    BINDINGS = [*key("f12", "cancel", "Zurück", "escape")]

    def action_cancel(self) -> None:
        self.dismiss(None)


def width_of(table: Table, text: list[list[str]], i: int) -> int:
    """As wide as its longest cell, but no wider than the column may be."""
    column = table.columns[i]
    indent = [2 * level for level in table.levels] if table.levels and i == 0 else [0] * len(text)
    longest = max([len(column.title), *(len(row[i]) + more for row, more in zip(text, indent, strict=True))])
    width = min(max(longest, 3), max(column.width, 4))
    return max(width, len(table.heading(i))) if table.order and table.order[0] == column.key else width


def fill_table(widget: DataTable, table: Table, marks: bool = False, only: list[int] | None = None) -> None:
    """Show a Table, or `only` some of its columns. Amounts stand right, columns nobody filled are left out."""
    from rich.text import Text

    widget.clear(columns=True)
    text = table.text()
    used = only or [i for i, c in enumerate(table.columns) if not text or any(row[i] for row in text)]
    if marks:
        widget.add_column(t("W"), width=1, key="mark")
    for i in used:
        column = table.columns[i]
        title = Text(table.heading(i), justify="right" if column.kind in NUMBERS else "left")
        widget.add_column(title, key=column.key, width=width_of(table, text, i))
    append_rows(widget, table, text, used, 0, marks)


def append_rows(
    widget: DataTable, table: Table, text: list[list[str]], used: list[int], first: int, marks: bool
) -> None:
    from rich.text import Text

    for number, row in enumerate(text, first):
        level = table.levels[number - first] if table.levels else 0
        cells = [Text(" ")] if marks else []
        for i in used:
            column, value = table.columns[i], row[i]
            right = column.kind in NUMBERS
            style = "bold" if table.levels and level == 0 else ""
            if table.levels and i == 0:
                value = "  " * level + value
            raw = table.rows[number - first][i]
            if (right and value.startswith("-") and column.kind != "number") or (
                column.kind == "days" and isinstance(raw, int) and raw < 0
            ):
                style += " red"
            cells.append(
                Text(
                    value, justify="right" if right else "left", style=style.strip(), no_wrap=True, overflow="ellipsis"
                )
            )
        widget.add_row(*cells, key=str(number))


def matching(choices: list[Choice], text: str, limit: int = 500) -> list[Choice]:
    """Choices that contain every typed word."""
    words = fold(text).split()
    return [c for c in choices if all(w in fold(c.label) for w in words)][:limit]
