"""Small boxes: choose one, enter a text, filter a list, edit a line."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from rich.markup import escape
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Checkbox, Input, Label, OptionList, Select, Static, TextArea
from textual.widgets.option_list import Option

from .. import clipboard
from ..files import Found, above, listing, remember, start_folder
from ..i18n import t
from ..masters import Choice
from ..modules import Module
from ..reports import periods
from ..session import Query
from ..values import InputError, clean_path, file_problem, parse_date, show_amount, show_date
from .base import DateInput, Dialog, Jobs, key, matching


class ChoiceDialog(Dialog):
    """A list to choose from; typing narrows it."""

    LIMIT = 500  # rows shown at once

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
        self.shown = matching(self.choices, text, self.LIMIT)
        options = self.query_one("#choices", OptionList)
        options.clear_options()
        options.add_options([Option(escape(c.label)) for c in self.shown])
        if self.shown:
            options.highlighted = 0

    def on_input_changed(self, event: Input.Changed) -> None:
        self.show(event.value)

    def on_input_submitted(self) -> None:
        self.enter()

    def enter(self) -> None:
        index = self.query_one("#choices", OptionList).highlighted
        if self.shown and index is not None:
            self.take(self.shown[index])

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.take(self.shown[event.option_index])

    def take(self, choice: Choice) -> None:
        self.dismiss(choice)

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


class FileDialog(Jobs, ChoiceDialog):
    """A file of this computer. Enter opens a folder or takes a file, typing narrows the list or names a path."""

    LIMIT = 5000

    def __init__(self, standard: str = "") -> None:
        super().__init__(t("Datei wählen"), [])
        self.standard = standard  # the folder from the settings
        self.folder: Path | None = None  # None are the drives of Windows

    def compose(self) -> ComposeResult:
        with Vertical(classes="box tall"):
            yield Label(escape(self.title_text), classes="box-title")
            yield Input(placeholder=t("Suchwort oder Pfad"), id="needle", compact=True)
            yield OptionList(id="choices", compact=True)
            yield Static(classes="hint")

    def on_mount(self) -> None:
        self.open(lambda: start_folder(self.standard))

    def usual(self) -> str:
        return t("Enter öffnet oder wählt, Rücktaste geht einen Ordner höher, F12 bricht ab")

    def say(self, text: str, _kind: str = "") -> None:
        self.query_one(".hint", Static).update(escape(text or self.usual()))

    def open(self, place: Callable[[], Path | None]) -> None:
        def work() -> tuple:
            folder = place()
            return folder, listing(folder)

        self.job(work, lambda found: self.opened(*found), t("Ordner wird gelesen ..."))

    def opened(self, folder: Path | None, found: list[Found]) -> None:
        self.folder = folder
        self.query_one(".box-title", Label).update(escape(str(folder) if folder else t("Laufwerke")))
        up = [Choice("..", self.line("..", "", ""))] if folder is not None and above(folder) != folder else []
        self.choices = up + [
            Choice(
                str(item.path),
                self.line(
                    item.path.name or str(item.path),
                    f"{show_date(item.changed)} {item.changed:%H:%M}" if item.changed else "",
                    t("Ordner") if item.is_folder else f"{show_amount(max(item.size / 1024, 1), 0)} KB",
                ),
                {"file": not item.is_folder},
            )
            for item in found
        ]
        needle = self.query_one("#needle", Input)
        with self.prevent(Input.Changed):
            needle.value = ""
        self.show("")
        wanted, self.standard = self.standard, ""  # only the first folder is that of the settings
        if wanted and folder != Path(clean_path(wanted)):
            self.say(t("Ordner aus den Einstellungen nicht gefunden: {}", wanted))

    @staticmethod
    def line(name: str, changed: str, size: str) -> str:
        name = "".join(ch if ch.isprintable() else "?" for ch in name)
        return f"{changed:<16}  {size:>10}  {name}"

    def show(self, text: str) -> None:
        super().show(text)
        # the newest file, for that is most likely the one
        first = next((i for i, choice in enumerate(self.shown) if choice.data.get("file")), None)
        if first is None and len(self.shown) > 1 and self.shown[0].id == "..":
            first = 1
        if first is not None:
            self.query_one("#choices", OptionList).highlighted = first

    def typed(self) -> Path | None:
        """The path in the line, None if it holds a search word or nothing."""
        text = self.query_one("#needle", Input).value.strip()
        path = Path(clean_path(text + "\\" if re.fullmatch(r"[A-Za-z]:", text) else text))
        return (self.folder or Path()) / path if text and (path.is_absolute() or not self.shown) else None

    def enter(self) -> None:
        if path := self.typed():
            self.go(path)
        else:
            super().enter()

    def take(self, choice: Choice) -> None:
        if choice.data.get("file"):
            self.go(Path(choice.id))
        else:
            self.open(lambda: above(self.folder) if choice.id == ".." else Path(choice.id))

    def go(self, path: Path) -> None:
        if path.is_file():
            remember(path.parent)
            self.dismiss(str(path))
        elif path.is_dir():
            self.open(lambda: path)
        else:
            self.say(t("Datei nicht gefunden"))

    def on_key(self, event) -> None:
        # Textual calls the on_key of ChoiceDialog as well
        if event.key == "backspace" and not self.query_one("#needle", Input).value:
            self.open(lambda: above(self.folder))
            event.stop()


class FolderDialog(FileDialog):
    """A folder of this computer. Enter opens one, F2 takes the one that is open."""

    BINDINGS = [*key("f2", "take_folder", "Übernehmen", "ctrl+s")]

    def __init__(self, title: str, standard: str = "") -> None:
        super().__init__(standard)
        self.what = title

    def usual(self) -> str:
        return t("{}: F2 nimmt den Ordner oben, Enter öffnet einen, Rücktaste geht höher, F12 bricht ab", self.what)

    def opened(self, folder: Path | None, found: list[Found]) -> None:
        super().opened(folder, [item for item in found if item.is_folder])

    def go(self, path: Path) -> None:
        if path.is_dir():
            self.open(lambda: path)
        else:
            self.say(t("Ordner nicht gefunden"))

    def action_take_folder(self) -> None:
        if self.working:
            return
        folder, word = self.typed(), self.query_one("#needle", Input).value.strip()
        if folder is None and not word:
            folder = self.folder
        if folder is None:  # a search word or the drives
            self.say(t("Erst mit Enter einen Ordner öffnen, dann F2"))
        elif not folder.is_dir():
            self.say(t("Ordner nicht gefunden"))
        elif not str(folder).isprintable():
            self.say(t("Der Name dieses Ordners lässt sich nicht speichern"))
        else:
            self.dismiss(str(folder))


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

    INPUT = Input

    def __init__(self, title: str, value: str = "", hint: str = "", check: Callable[[str], str] | None = None):
        super().__init__()
        self.title_text, self.value, self.hint, self.check = title, value, hint, check

    def compose(self) -> ComposeResult:
        with Vertical(classes="box"):
            yield Label(escape(self.title_text), classes="box-title")
            yield self.INPUT(self.value, compact=True)
            yield Static(escape(self.hint or t("Enter übernimmt, F12 bricht ab")), classes="hint")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        problem = self.check(event.value) if self.check else ""
        if problem:
            self.query_one(".hint", Static).update(escape(problem))
        else:
            self.dismiss(event.value.strip())


class DayDialog(TextDialog):
    """One day."""

    INPUT = DateInput

    def __init__(self, title: str):
        super().__init__(title, hint=t("TT.MM.JJJJ, h, +7, 2512"), check=self.problem)

    @staticmethod
    def problem(text: str) -> str:
        try:
            parse_date(text)
        except InputError as exc:
            return str(exc)
        return ""


class ReceiptDialog(Jobs, TextDialog):
    """Which file: its path, one from the list, or what is in the clipboard."""

    BINDINGS = [
        *key("f4", "lookup", "Auswahl"),
        *key("f10", "clipboard", "Zwischenablage", "ctrl+t"),
    ]

    def __init__(self, folder: Path, standard: str = ""):
        hint = t("F4 Dateiauswahl, F10 Bild oder Datei aus der Zwischenablage, F12 bricht ab")
        super().__init__(t("Beleg anhängen: Pfad der Datei"), hint=hint, check=file_problem)
        self.folder = folder  # where a picture is saved
        self.standard = standard  # where the list of files starts

    def say(self, text: str, _kind: str = "") -> None:
        self.query_one(".hint", Static).update(escape(text or self.hint))

    def action_lookup(self) -> None:
        if not self.working:  # the clipboard closes this box, which must be the top one then
            self.app.push_screen(FileDialog(self.standard), lambda path: path and self.dismiss(path))

    def action_clipboard(self) -> None:
        self.job(lambda: str(clipboard.take(self.folder)), self.dismiss, t("Die Zwischenablage wird gelesen ..."))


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
                        yield DateInput(
                            show_date(value), id=name, compact=True, placeholder=t("TT.MM.JJJJ, h, -30, 0106")
                        )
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
                    yield DateInput(show_date(value), id=name, compact=True)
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
    """Longer text to read, such as the help. Plain text can go to the clipboard."""

    BINDINGS = [*key("f10", "copy", "Kopieren", "ctrl+c")]

    def __init__(self, title: str, text: str, markup: bool = False):
        super().__init__()
        self.title_text, self.text, self.markup = title, text, markup

    def compose(self) -> ComposeResult:
        with Vertical(classes="box wide"):
            yield Label(escape(self.title_text), classes="box-title")
            with VerticalScroll():
                yield Static(self.text, markup=self.markup)
            plain = t("F10 kopiert alles oder nur das Markierte, F12 schließt")
            yield Static(t("F12 schließt") if self.markup else plain, classes="hint")

    def on_mount(self) -> None:
        self.query_one(VerticalScroll).focus()

    def action_copy(self) -> None:
        # what the mouse has marked comes first, the help with its markup is only good for that
        if text := self.get_selected_text() or ("" if self.markup else self.text):
            self.app.copy_to_clipboard(text)
            self.query_one(".hint", Static).update(t("In die Zwischenablage kopiert, F12 schließt"))
