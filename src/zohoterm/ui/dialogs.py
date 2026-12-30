"""Small boxes: choose one, enter a text, filter a list, edit a line."""

from __future__ import annotations

from collections.abc import Callable

from rich.markup import escape
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Checkbox, Input, Label, OptionList, Select, Static, TextArea
from textual.widgets.option_list import Option

from ..i18n import t
from ..masters import Choice
from ..modules import Module
from ..reports import periods
from ..session import Query
from ..values import InputError, parse_date, show_date
from .base import Dialog, key, matching


class ChoiceDialog(Dialog):
    """A list to choose from; typing narrows it."""

    def __init__(self, title: str, choices: list[Choice], text: str = ""):
        super().__init__()
        self.title_text, self.choices, self.start = title, choices, text
        self.shown: list[Choice] = []

    def compose(self) -> ComposeResult:
        with Vertical(classes="box tall"):
            yield Label(escape(self.title_text), classes="box-title")
            yield Input(self.start, placeholder=t("Suchwort"), id="needle", compact=True)
            yield OptionList(id="choices", compact=True)
            yield Static(t("Enter wählt, F12 bricht ab"), classes="hint")

    def on_mount(self) -> None:
        self.show(self.start)
        self.query_one("#needle", Input).focus()

    def show(self, text: str) -> None:
        self.shown = matching(self.choices, text)
        options = self.query_one("#choices", OptionList)
        options.clear_options()
        options.add_options([Option(escape(c.label)) for c in self.shown])
        if self.shown:
            options.highlighted = 0

    def on_input_changed(self, event: Input.Changed) -> None:
        self.show(event.value)

    def on_input_submitted(self) -> None:
        index = self.query_one("#choices", OptionList).highlighted
        if self.shown and index is not None:
            self.dismiss(self.shown[index])

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(self.shown[event.option_index])

    def on_key(self, event) -> None:
        # the arrows move the list while the cursor stays in the search word
        if event.key in ("up", "down", "pageup", "pagedown") and self.query_one("#needle", Input).has_focus:
            options = self.query_one("#choices", OptionList)
            {
                "up": options.action_cursor_up,
                "down": options.action_cursor_down,
                "pageup": options.action_page_up,
                "pagedown": options.action_page_down,
            }[event.key]()
            event.stop()


class MenuDialog(Dialog):
    """Numbered actions; the number or Enter chooses."""

    def __init__(self, title: str, actions: list[tuple[str, str]]):
        super().__init__()
        self.title_text, self.actions = title, actions

    def compose(self) -> ComposeResult:
        with Vertical(classes="box"):
            yield Label(escape(self.title_text), classes="box-title")
            yield OptionList(
                *[Option(escape(f"{i}  {text}")) for i, (_, text) in enumerate(self.actions, 1)],
                id="choices",
                compact=True,
            )
            yield Static(t("Nummer oder Enter wählt, F12 bricht ab"), classes="hint")

    def on_mount(self) -> None:
        self.query_one("#choices", OptionList).focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(self.actions[event.option_index][0])

    def on_key(self, event) -> None:
        if event.character and event.character.isdigit() and 1 <= int(event.character) <= len(self.actions):
            event.stop()
            self.dismiss(self.actions[int(event.character) - 1][0])


class TextDialog(Dialog):
    """One line of text."""

    def __init__(self, title: str, value: str = "", hint: str = "", check: Callable[[str], str] | None = None):
        super().__init__()
        self.title_text, self.value, self.hint, self.check = title, value, hint, check

    def compose(self) -> ComposeResult:
        with Vertical(classes="box"):
            yield Label(escape(self.title_text), classes="box-title")
            yield Input(self.value, compact=True)
            yield Static(escape(self.hint or t("Enter übernimmt, F12 bricht ab")), classes="hint")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        problem = self.check(event.value) if self.check else ""
        if problem:
            self.query_one(".hint", Static).update(escape(problem))
        else:
            self.dismiss(event.value.strip())


class LongTextDialog(Dialog):
    """A text of several lines."""

    BINDINGS = [*key("f2", "done", "Übernehmen", "ctrl+s")]

    def __init__(self, title: str, value: str):
        super().__init__()
        self.title_text, self.value = title, value

    def compose(self) -> ComposeResult:
        with Vertical(classes="box"):
            yield Label(escape(self.title_text), classes="box-title")
            yield TextArea(self.value, compact=True)
            yield Static(t("Enter beginnt eine neue Zeile, F2 übernimmt, F12 bricht ab"), classes="hint")

    def action_done(self) -> None:
        self.dismiss(self.query_one(TextArea).text.strip())


class QueryDialog(Dialog):
    """Search word, status, period and order of a list."""

    BINDINGS = [*key("f2", "apply", "Anwenden", "ctrl+s")]

    def __init__(self, module: Module, query: Query):
        super().__init__()
        self.module, self.old = module, query

    def compose(self) -> ComposeResult:
        module, query = self.module, self.old
        with Vertical(classes="box"):
            yield Label(t("{}: Suchen, filtern, sortieren", escape(module.title)), classes="box-title")
            with Horizontal(classes="row"):
                yield Label(t("Suchwort"), classes="label")
                yield Input(query.text, id="text", compact=True)
            if module.filters:
                with Horizontal(classes="row"):
                    yield Label(t("Auswahl") if module.parts else t("Status"), classes="label")
                    yield Select(
                        [(name, i) for i, (name, _) in enumerate(module.filters)],
                        value=query.filter_index,
                        allow_blank=False,
                        id="status",
                        compact=True,
                    )
            if module.dates:
                for name, text, value in (("start", t("Von"), query.start), ("end", t("Bis"), query.end)):
                    with Horizontal(classes="row"):
                        yield Label(text, classes="label")
                        yield Input(show_date(value), id=name, compact=True, placeholder=t("TT.MM.JJJJ, h, -30, 0106"))
            if module.sorts:
                with Horizontal(classes="row"):
                    yield Label(t("Sortieren"), classes="label")
                    yield Select(
                        [(title, name) for name, title in module.sorts],
                        value=query.sort or module.order[0] or module.sorts[0][0],
                        allow_blank=False,
                        id="sort",
                        compact=True,
                    )
                descending = query.descending if query.sort else module.order[1] == "D"
                yield Checkbox(t("absteigend"), descending, id="descending", compact=True)
            yield Static(t("F2 oder Enter wendet an, F12 bricht ab"), classes="hint")

    def on_input_submitted(self) -> None:
        self.action_apply()

    def action_apply(self) -> None:
        module, query = self.module, Query(text=self.query_one("#text", Input).value.strip())
        try:
            if module.dates:
                for name in ("start", "end"):
                    text = self.query_one(f"#{name}", Input).value.strip()
                    setattr(query, name, parse_date(text).isoformat() if text else "")
            if query.start and query.end and query.end < query.start:
                raise InputError(t("Bis liegt vor Von"))
        except InputError as exc:
            self.query_one(".hint", Static).update(escape(str(exc)))
            return
        if module.filters:
            query.filter_index = int(self.query_one("#status", Select).value)
        if module.sorts:
            query.sort = str(self.query_one("#sort", Select).value)
            query.descending = self.query_one("#descending", Checkbox).value
        self.dismiss(query)


class PeriodDialog(Dialog):
    """Period of a report: one of the usual ones or typed."""

    BINDINGS = [*key("f2", "apply", "Anwenden", "ctrl+s")]

    def __init__(self, title: str, start: str, end: str):
        super().__init__()
        self.title_text, self.start, self.end = title, start, end
        self.periods = periods()

    def compose(self) -> ComposeResult:
        with Vertical(classes="box"):
            yield Label(escape(t("{}: Zeitraum", self.title_text)), classes="box-title")
            yield OptionList(
                *[
                    Option(f"{i}  {name}: {t('{} bis {}', show_date(a), show_date(b))}")
                    for i, (name, a, b) in enumerate(self.periods, 1)
                ],
                id="choices",
                compact=True,
            )
            for name, text, value in (("start", t("Von"), self.start), ("end", t("Bis"), self.end)):
                with Horizontal(classes="row"):
                    yield Label(text, classes="label")
                    yield Input(show_date(value), id=name, compact=True)
            yield Static(t("Enter wählt, F2 nimmt Von und Bis, F12 bricht ab"), classes="hint")

    def on_mount(self) -> None:
        self.query_one("#choices", OptionList).focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        _, start, end = self.periods[event.option_index]
        self.dismiss((start, end))

    def on_input_submitted(self) -> None:
        self.action_apply()

    def action_apply(self) -> None:
        try:
            start, end = (parse_date(self.query_one(f"#{n}", Input).value) for n in ("start", "end"))
            if end < start:
                raise InputError(t("Bis liegt vor Von"))
        except InputError as exc:
            self.query_one(".hint", Static).update(escape(str(exc)))
            return
        self.dismiss((start, end))


class TextView(Dialog):
    """Longer text to read, such as the help."""

    def __init__(self, title: str, text: str, markup: bool = False):
        super().__init__()
        self.title_text, self.text, self.markup = title, text, markup

    def compose(self) -> ComposeResult:
        with Vertical(classes="box wide"):
            yield Label(escape(self.title_text), classes="box-title")
            with VerticalScroll():
                yield Static(self.text, markup=self.markup)
            yield Static(t("F12 schließt"), classes="hint")

    def on_mount(self) -> None:
        self.query_one(VerticalScroll).focus()
