"""From the timesheet to an invoice: whose hours, which days and how they are split into lines."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from rich.markup import escape
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Checkbox, Input, Label, Select, Static

from ..hours import (
    TASK,
    WAYS,
    Basis,
    Open,
    basis,
    currency_of,
    from_hours,
    lines_of,
    minutes_in,
    open_hours,
    span,
    total,
)
from ..i18n import t
from ..masters import Choice
from ..times import clock
from ..values import InputError, parse_date, show_amount, show_date
from .base import DateInput, Dialog, Jobs, count, key
from .booking import FormScreen
from .dialogs import ChoiceDialog


class HoursDialog(Dialog):
    """Which of the open hours go on the invoice. What that comes to stands below while it is chosen."""

    BINDINGS = [*key("f2", "apply", "Weiter", "ctrl+s")]

    def __init__(self, base: Basis):
        super().__init__()
        self.base = base

    def compose(self) -> ComposeResult:
        days = [str(entry["log_date"]) for entry in self.base.open.entries]
        with Vertical(classes="box"):
            yield Label(escape(t("{}: Stunden abrechnen", self.base.open.customer.label)), classes="box-title")
            for name, text, value in (("start", t("Von"), days[0]), ("end", t("Bis"), days[-1])):
                with Horizontal(classes="row"):
                    yield Label(text, classes="label")
                    yield DateInput(show_date(value), id=name, compact=True, placeholder=t("TT.MM.JJJJ, h, -30, 0106"))
            with Horizontal(classes="row"):
                yield Label(t("Zeilen"), classes="label")
                yield Select(
                    [(t(text), way) for way, text in WAYS.items()],
                    value=TASK,
                    allow_blank=False,
                    id="way",
                    compact=True,
                )
            yield Checkbox(t("Notizen der Einträge in den Text der Zeilen"), id="notes", compact=True)
            yield Static(id="worth")
            yield Static(t("F2 oder Enter öffnet die Rechnung, F12 bricht ab"), classes="hint")

    def on_mount(self) -> None:
        self.show()

    def on_input_changed(self) -> None:
        self.show()

    def on_select_changed(self) -> None:
        self.show()

    def on_checkbox_changed(self) -> None:
        self.show()

    def chosen(self) -> tuple[list[dict], str, bool]:
        days: list[date | None] = []
        for name in ("start", "end"):
            text = self.query_one(f"#{name}", Input).value.strip()
            days.append(parse_date(text) if text else None)
        if None not in days and days[1] < days[0]:
            raise InputError(t("Bis liegt vor Von"))
        entries = list(self.base.open.within(*days).entries)
        if not entries:
            raise InputError(t("In diesem Zeitraum sind keine Stunden offen"))
        return entries, str(self.query_one("#way", Select).value), self.query_one("#notes", Checkbox).value

    def show(self) -> None:
        worth = self.query_one("#worth", Static)
        try:
            entries, *how = self.chosen()
            lines = lines_of(self.base, entries, *how)
        except InputError as exc:
            worth.update(escape(str(exc)))
            return
        found = [
            t("{} Stunden", clock(minutes_in(entries))),
            count(len(entries), "Eintrag", "Einträge"),
            count(len(lines), "Rechnungszeile", "Rechnungszeilen"),
        ]
        amount = total(lines)
        if amount is None:
            found.append(t("in Zoho fehlt ein Preis"))
        else:
            found.append(f"{show_amount(amount)} {currency_of(self.base)}".strip())
        worth.update(escape(", ".join(found)))

    def on_input_submitted(self) -> None:
        self.action_apply()

    def action_apply(self) -> None:
        try:
            chosen = self.chosen()
            lines_of(self.base, *chosen)
        except InputError:  # stands there already
            return
        self.dismiss(chosen)


def bill_hours(screen: Jobs, after: Callable | None = None, contact_id: str = "", project_id: str = "") -> None:
    """Ask for the customer, unless one is given, then for the days, and open the invoice form with the hours."""
    session = screen.app.session

    def load() -> list[Open]:
        found = open_hours(session.client, project_id)
        return [one for one in found if contact_id in ("", one.customer.id)]

    def loaded(found: list[Open]) -> None:
        if not found:
            screen.say(t("Es sind keine Stunden offen, die sich abrechnen lassen"), "warn")
        elif contact_id or project_id:
            whose(found[0])
        else:
            by_id = {one.customer.id: one for one in found}
            choices = [Choice(number, _label(one)) for number, one in by_id.items()]
            screen.app.push_screen(
                ChoiceDialog(t("Offene Stunden, welcher Kunde?"), choices),
                lambda choice: choice and whose(by_id[choice.id]),
            )

    def whose(one: Open) -> None:
        screen.job(
            lambda: basis(one, session.client, session.masters), ask, t("Projekte und Preise werden geladen ...")
        )

    def ask(base: Basis) -> None:
        screen.app.push_screen(HoursDialog(base), lambda chosen: chosen and make(base, chosen))

    def make(base: Basis, chosen: tuple[list[dict], str, bool]) -> None:
        entries = chosen[0]
        origin = t("aus {} erfassten Stunden, {}", clock(minutes_in(entries)), span(entries))
        screen.job(
            lambda: from_hours(base, *chosen, session.masters),
            lambda made: screen.app.push_screen(FormScreen("invoice", *made, origin=origin), after),
            t("Auswahllisten werden geladen ..."),
        )

    screen.job(load, loaded, t("Offene Stunden werden geladen ..."))


def _label(one: Open) -> str:
    return f"{one.customer.label}, {t('{} Stunden', clock(minutes_in(one.entries)))}, {span(one.entries)}"
