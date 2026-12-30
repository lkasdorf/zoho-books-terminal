"""A line of the bank: the bookings that could belong to it, and the form for a new one."""

from __future__ import annotations

from collections.abc import Callable

from rich.markup import escape
from rich.text import Text
from textual.widgets import DataTable, Static

from ..bank import (
    Way,
    adding_up,
    booking_plan,
    describe,
    exclude_plan,
    fits,
    is_document,
    match_plan,
    signed,
    start,
    start_payment,
    suggestions,
    ways,
)
from ..i18n import t
from ..modules import MODULES, Column
from ..tables import from_records
from ..values import InputError, show_amount
from ..writes import REFUSED, Outcome, Plan
from .base import BaseScreen, count, fill_table, key
from .booking import FormScreen, PreviewScreen
from .dialogs import MenuDialog
from .lists import SORT, Sortable


class MatchScreen(Sortable, BaseScreen):
    """The bookings Zoho suggests for a line. What is marked has to add up to it."""

    BINDINGS = [
        *key("f2", "preview", "Vorschau", "ctrl+s"),
        *key("f5", "reload", "Neu laden", "ctrl+r"),
        *key("f6", "new", "Neue Buchung"),
        *SORT,
        *key("f8", "all", "Alle Buchungen", "ctrl+b"),
        *key("f9", "exclude", "Ausschließen", "ctrl+a"),
    ]
    COLUMNS = (
        Column("date", "Datum", 10, "date"),
        Column("transaction_type", "Art", 20, "booking"),
        Column("contact_name", "Kontakt", 30),
        Column("transaction_number", "Nummer", 18),
        Column("reference_number", "Referenz", 20),
        Column("in", "Eingang", 16, "amount"),
        Column("out", "Ausgang", 16, "amount"),
    )

    def __init__(self, line: dict):
        super().__init__()
        self.line = line
        self.found: list[dict] = []
        self.marked: set[int] = set()  # places in found
        self.everything = False

    def headline(self) -> str:
        return t("Bankumsatz zuordnen")

    def body(self) -> list:
        return [
            Static(escape(describe(self.line)), id="facts"),
            DataTable(id="table", cursor_type="row", zebra_stripes=True),
            Static(id="sums"),
            Static(
                t("X markiert, Enter oder F2 ordnet zu. Auf einer offenen Rechnung erfasst Enter die Zahlung"),
                id="codes",
            ),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#table").focus()
        self.action_reload()

    def action_reload(self) -> None:
        def show(found: list[dict]) -> None:
            self.found, self.marked = found, set()
            rows = [{**r, "in" if signed(r) > 0 else "out": r.get("amount")} for r in found]
            self.put(from_records(self.headline(), self.COLUMNS, rows))
            best = [i for i, r in enumerate(found) if r.get("is_best_match") and fits(self.line, [r])]
            if len(best) == 1:
                self.query_one("#table", DataTable).move_cursor(row=self.places.index(best[0]))
            self.tell(bool(best))

        self.job(lambda: suggestions(self.session.client, self.line, self.everything), show)

    def tell(self, best: bool) -> None:
        if self.everything:
            text = count(len(self.found), "Buchung", "Buchungen")
        elif best:
            text = t("Vorschlag gefunden, Enter ordnet ihn zu")
        elif self.found:
            text = t("{}, F8 zeigt alle", count(len(self.found), "Vorschlag", "Vorschläge"))
        else:
            text = t("Zoho schlägt nichts vor. F6 legt eine Buchung an, F8 zeigt alle")
        self.say(text)

    def draw(self) -> None:
        fill_table(self.query_one("#table", DataTable), self.table_, marks=True)
        for number, place in enumerate(self.places):
            if place in self.marked:
                self.mark(number)
        self.show_sums()

    def mark(self, row: int) -> None:
        text = Text("X" if self.places[row] in self.marked else " ", style="bold yellow")
        self.query_one("#table", DataTable).update_cell(str(row), "mark", text)

    def show_sums(self) -> None:
        rows = [self.found[i] for i in self.marked]
        total, wanted = adding_up(self.line, rows), abs(signed(self.line))
        rest = t("geht auf") if fits(self.line, rows) else t("Differenz {}", show_amount(wanted - total))
        text = t("Bankumsatz {}   Markiert {}   {}", show_amount(wanted), show_amount(total), rest) if rows else ""
        self.query_one("#sums", Static).update(escape(text))

    def on_key(self, event) -> None:
        table = self.query_one("#table", DataTable)
        if not table.has_focus or not self.found:
            return
        row = table.cursor_row
        if (event.character or "").upper() == "X" or event.key == "space":
            if is_document(self.found[self.places[row]]):
                self.say(
                    t("Eine offene Rechnung braucht erst ihre Zahlung. Enter auf der Rechnung erfasst sie"), "warn"
                )
            else:
                self.marked ^= {self.places[row]}
                self.mark(row)
                self.show_sums()
                table.move_cursor(row=min(row + 1, len(self.found) - 1))
            event.stop()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if self.found and not self.working:
            self.go(self.found[self.places[event.cursor_row]])

    def action_preview(self) -> None:
        if self.found and not self.working:
            self.go(self.found[self.places[self.query_one("#table", DataTable).cursor_row]])

    def go(self, row: dict) -> None:
        """The marked bookings, or the one under the cursor. An invoice gets its payment instead."""
        if is_document(row) and not self.marked:
            session = self.session
            self.job(
                lambda: start_payment(row, self.line, session.client, session.masters),
                lambda made: self.app.push_screen(BankFormScreen(self.line, *made), self.after),
                t("Auswahllisten werden geladen ..."),
            )
            return
        chosen = [self.found[i] for i in sorted(self.marked)] or [row]
        self.preview(lambda: match_plan(self.line, chosen, self.session.company))

    def preview(self, make: Callable[[], Plan]) -> None:
        try:
            plan = make()
        except InputError as exc:
            self.say(str(exc), "error")
            return
        self.app.push_screen(PreviewScreen(plan, MODULES["banktransactions"]), self.after)

    def action_all(self) -> None:
        if not self.working:
            self.everything = not self.everything
            self.action_reload()

    def action_new(self) -> None:
        choose_way(self, self.line, self.after)

    def action_exclude(self) -> None:
        self.preview(lambda: exclude_plan(self.line, self.session.company))

    def after(self, outcome: Outcome | None) -> None:
        """Done or unclear: the line is no longer what it was. Refused: it stays here."""
        if outcome is not None and outcome.status != REFUSED:
            self.dismiss(outcome)

    def action_back(self) -> None:
        self.dismiss(None)


def choose_way(screen: BaseScreen, line: dict, after: Callable) -> None:
    """Ask what kind of booking the line becomes, then open its form."""
    found = ways(line)

    def chosen(number: str | None) -> None:
        if number is None:
            after(None)
            return
        way = found[int(number)]
        screen.job(
            lambda: start(way, line, screen.session.masters),
            lambda made: screen.app.push_screen(BankFormScreen(line, way, *made), after),
            t("Auswahllisten werden geladen ..."),
        )

    actions = [(str(i), way.form.title) for i, way in enumerate(found)]
    screen.app.push_screen(MenuDialog(t("Was ist dieser Bankumsatz?"), actions), chosen)


class BankFormScreen(FormScreen):
    """The form of a new booking behind a line, which has already filled in what it knows."""

    def __init__(self, line: dict, way: Way, values: dict, lines: list[dict]):
        super().__init__(way.form, values, lines)
        self.line, self.way = line, way

    def headline(self) -> str:
        return t("{} zum Bankumsatz", self.form.title)

    def body(self) -> list:
        return [Static(escape(describe(self.line)), id="facts"), *super().body()]

    async def begin(self, fields) -> None:
        """Start where something is missing: with the first empty field, or with the account of the only line."""
        await super().begin(fields)
        if not self.is_attached:
            return
        empty = [f for f in self.inputs() if f.spec.required and not f.value]
        if empty:
            empty[0].focus()
        elif (waiting := self.next_open_line()) is not None:
            self.edit_line(waiting)

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return booking_plan(self.way, self.line, values, lines, self.session.masters, self.session.company)
