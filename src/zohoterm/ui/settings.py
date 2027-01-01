"""The settings that need no settings file: folders, language, view of the main menu and the words to confirm."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from rich.markup import escape
from textual.binding import Binding
from textual.widgets import DataTable, Static

from ..config import (
    OVERVIEW,
    ROOMY,
    WRITE,
    Company,
    ConfigError,
    save_export,
    save_receipts,
    save_word,
    settings_file,
    valid_word,
)
from ..i18n import language, t
from ..modules import Column
from ..tables import Table
from .base import BaseScreen, fill_table, key
from .dialogs import FolderDialog, MenuDialog, TextDialog

LANGUAGES = (("en", "English"), ("de", "Deutsch"))  # each in its own language


def views() -> list[tuple[str, str]]:
    return [(ROOMY, t("Menü in zwei Spalten")), (OVERVIEW, t("Übersicht mit großen Zahlen"))]


def clean(word: str) -> str:
    """As it is kept and compared."""
    return word.strip().upper()


@dataclass(frozen=True)
class Setting:
    title: str
    value: str
    about: str
    change: Callable[[], None]
    reset: Callable[[], None] | None = None  # back to what holds without a choice


class SettingsScreen(BaseScreen):
    """One row per setting. A change holds at once and is saved at once."""

    TITLE = "Einstellungen"
    BINDINGS = [
        *key("f2", "change", "Ändern", "ctrl+s"),
        Binding("delete", "reset", show=False),
    ]
    COLUMNS = (Column("number", "Nr.", 3), Column("title", "Einstellung", 50), Column("value", "Wert", 100))

    def body(self) -> list:
        return [
            DataTable(id="table", cursor_type="row"),
            Static(id="about"),
            Static(id="places"),
            Static(id="codes"),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.draw()
        self.query_one("#table").focus()

    def relabel(self) -> None:
        self.draw()

    # --- what there is to set ---

    def rows(self) -> list[Setting]:
        settings, companies = self.session.settings, self.app.companies
        own = [name for name in companies if len(companies) > 1 or settings.receipt_dirs.get(name)]
        return [
            self.receipts(),
            *map(self.receipts, own),
            Setting(
                t("Ordner für Exporte"),
                settings.export_dir or t("Standard: {}", settings.export_path),
                t("Hier landen Exporte, gespeicherte Belege, PDF und Bilder aus der Zwischenablage."),
                lambda: self.ask_folder(t("Ordner für Exporte"), settings.export_dir, self.take_export),
                lambda: self.take_export(""),
            ),
            Setting(
                t("Sprache"),
                dict(LANGUAGES)[language()],
                t("Gilt für die Oberfläche. Namen und Texte aus Zoho bleiben, wie sie sind."),
                lambda: self.app.push_screen(MenuDialog(t("Sprache"), list(LANGUAGES)), self.take_language),
            ),
            Setting(
                t("Ansicht des Hauptmenüs"),
                dict(views())[self.app.settings.view or ROOMY],
                t("Gilt in einem großen Fenster. In einem kleinen steht dort nur das Menü."),
                lambda: self.app.push_screen(MenuDialog(t("Ansicht des Hauptmenüs"), views()), self.take_view),
            ),
            *map(self.word, companies.values()),
        ]

    def receipts(self, company: str = "") -> Setting:
        """The folder for all companies, or for one that has its own."""
        settings = self.session.settings
        chosen = settings.receipt_dirs.get(company) if company else settings.receipt_dir
        title, usual = t("Ordner für Belege"), t("zuletzt benutzter Ordner")
        about = t("In diesem Ordner beginnt die Dateiauswahl, wenn du einen Beleg anhängst.")
        if company:
            title, usual = f"{title}: {self.app.companies[company].name}", t("wie für alle Firmen")
            about = t("Gilt nur für diese Firma und geht dem Ordner für alle Firmen vor.")
        return Setting(
            title,
            chosen or usual,
            about,
            lambda: self.ask_folder(title, settings.receipts(company), lambda f: self.take_receipts(f, company)),
            lambda: self.take_receipts("", company),
        )

    def word(self, company: Company) -> Setting:
        """What confirms a booking of this company."""
        chosen, title = self.session.settings.words.get(company.key, ""), f"{t('Bestätigungswort')}: {company.name}"

        def problem(text: str) -> str:
            fits = not clean(text) or valid_word(clean(text))
            return "" if fits else t("Nur 2 bis 20 Buchstaben ohne Umlaute oder Ziffern, ohne Leerzeichen")

        def ask() -> None:
            hint = t("Enter übernimmt, leer gilt wieder {}, F12 bricht ab", company.word)
            self.app.push_screen(TextDialog(title, chosen, hint, problem), take)

        def take(text: str | None) -> None:
            if text is not None:
                self.take_word(clean(text), company)

        return Setting(
            title,
            chosen or t("Standard: {}", company.word),
            t(
                "Damit bestätigst du Buchungen dieser Firma. Beim Löschen, Senden und bei Dubletten kommt "
                "ein zweites Wort dazu. Die Freigabe in der Konsole fragt weiter nach {}.",
                company.word,
            ),
            ask,
            lambda: self.take_word("", company),
        )

    def draw(self) -> None:
        widget = self.query_one("#table", DataTable)
        at, self.shown = widget.cursor_row, self.rows()
        cells = [[str(n), row.title, row.value] for n, row in enumerate(self.shown, 1)]
        fill_table(widget, Table(t(self.TITLE), self.COLUMNS, cells))
        widget.move_cursor(row=at)
        app = self.app
        levels = [f"{c.name} {t(WRITE if app.world else app.settings.level(n))}" for n, c in app.companies.items()]
        lines = [
            t("Einstellungsdatei: {}", settings_file()),
            t("Buchungsprotokoll: {}", self.session.gate.log.folder),
            t("Freigaben: {}", ", ".join(levels)),
            t("Den Ordner des Protokolls ändert nur die Einstellungsdatei, eine Freigabe nur zoho-terminal freigabe."),
        ]
        self.query_one("#places", Static).update(escape("\n".join(lines)))
        hint = t("Nummer oder Enter ändert, Entf nimmt die Wahl eines Ordners oder Wortes zurück")
        self.query_one("#codes", Static).update(escape(hint))
        self.explain()

    def explain(self) -> None:
        self.query_one("#about", Static).update(escape(self.current.about))

    @property
    def current(self) -> Setting:
        return self.shown[min(self.query_one("#table", DataTable).cursor_row, len(self.shown) - 1)]

    # --- keys ---

    def on_data_table_row_highlighted(self) -> None:
        self.explain()

    def on_data_table_row_selected(self) -> None:
        self.action_change()

    def on_key(self, event) -> None:
        if event.character and event.character.isdigit() and 1 <= int(event.character) <= len(self.shown):
            event.stop()
            self.query_one("#table", DataTable).move_cursor(row=int(event.character) - 1)
            self.action_change()

    def action_change(self) -> None:
        self.current.change()

    def action_reset(self) -> None:
        if self.current.reset:
            self.current.reset()
        else:
            self.say(t("Hier gibt es nichts zurückzunehmen, Enter zeigt die Auswahl"), "warn")

    # --- changes ---

    def ask_folder(self, title: str, start: str, take: Callable[[str], None]) -> None:
        self.app.push_screen(FolderDialog(title, start), lambda folder: folder and take(folder))

    def take_receipts(self, folder: str, company: str) -> None:
        self.session.settings.set_receipts(folder, company)
        self.keep(lambda: save_receipts(folder, company))

    def take_export(self, folder: str) -> None:
        self.session.settings.export_dir = folder
        self.keep(lambda: save_export(folder))

    def take_word(self, word: str, company: Company) -> None:
        settings = self.session.settings
        settings.set_word(word, company.key)
        kept, now = self.keep(lambda: save_word(word, company.key)), settings.word(company)
        same = [c.name for c in self.app.companies.values() if c.key != company.key and settings.word(c) == now]
        if kept and same:  # the word no longer tells the books apart
            self.say(t("{} gilt auch für {}. Achte in der Vorschau auf die Firma", now, ", ".join(same)), "warn")

    def keep(self, save: Callable[[], Path]) -> bool:
        self.draw()
        if self.session.demo:
            self.say(t("Übernommen, nur für diese Vorführung"), "good")
            return True
        try:
            self.say(t("Gespeichert in {}", save()), "good")
        except (ConfigError, OSError) as exc:
            self.say(t("Die Wahl gilt nur für diesen Lauf, sie ließ sich nicht speichern: {}", exc), "warn")
            return False
        return True

    def take_language(self, chosen: str | None) -> None:
        if chosen and chosen != language():
            self.say("")
            self.app.action_language()

    def take_view(self, chosen: str | None) -> None:
        if not chosen:
            return
        self.say("")
        fits = self.app.set_view(chosen)
        self.draw()
        if not fits:
            self.say(t("Übernommen. Zu sehen ist diese Ansicht erst in einem größeren Fenster"), "warn")
