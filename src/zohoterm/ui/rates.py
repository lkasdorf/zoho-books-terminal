"""The exchange rates of a currency, from the list of currencies or from the currency itself."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from rich.markup import escape
from textual.widgets import Static

from ..i18n import t
from ..masters import Choice
from ..rates import (
    CURRENCIES,
    ONE_RATE,
    about,
    can_have_rates,
    name_of,
    own_rates,
    rate_line,
    rate_plan,
    rate_undo_plan,
    rate_values,
    with_rates,
)
from ..session import load_record
from ..values import show
from ..writes import Outcome, Plan
from .base import BaseScreen
from .booking import FormScreen, PreviewScreen
from .dialogs import ChoiceDialog


class RateScreen(FormScreen):
    """A new rate, or one that is there already."""

    def __init__(self, currency: dict, base: str, old: dict | None = None):
        super().__init__(ONE_RATE, rate_values(old) if old else {}, old=old)
        self.currency, self.base = currency, base

    def headline(self) -> str:
        code = show(self.currency.get("currency_code"))
        return t("{}: Kurs ändern", code) if self.old else t("{}: neuer Kurs", code)

    def body(self) -> list:
        return [Static(escape(about(self.currency, self.base)), id="facts"), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return rate_plan(self.currency, values, self.base, self.session.company, self.old)


def _load(screen: BaseScreen, row: dict, after: Callable, then: Callable[[dict, str], None]) -> None:
    """Go on with the currency, its rates and the code of the base currency."""
    session = screen.session

    def load() -> tuple[dict, str]:
        can_have_rates(row)
        currency = load_record(session, CURRENCIES, row)
        can_have_rates(currency)  # the row may be a mere choice
        return with_rates(session.client, currency), session.masters.base_currency().label

    screen.job(load, lambda found: then(*found), failed=lambda _error: after(None))


def _still_there(screen: BaseScreen, row: dict, after: Callable) -> Callable:
    """It is the rate that has changed or gone. The currency stays, and the bar goes back to it."""

    def done(outcome: Outcome | None) -> None:
        if outcome:
            screen.session.masters.reload("currencies")
        after(outcome and replace(outcome, gone=False, record_id=str(row["currency_id"])))

    return done


def add_rate(screen: BaseScreen, row: dict, after: Callable) -> None:
    def then(currency: dict, base: str) -> None:
        screen.app.push_screen(RateScreen(currency, base), _still_there(screen, row, after))

    _load(screen, row, after, then)


def change_rate(screen: BaseScreen, row: dict, after: Callable) -> None:
    def then(currency: dict, base: str, rate: dict) -> None:
        screen.app.push_screen(RateScreen(currency, base, rate), _still_there(screen, row, after))

    _one_rate(screen, row, after, t("Welchen Kurs ändern?"), then)


def delete_rate(screen: BaseScreen, row: dict, after: Callable) -> None:
    def then(currency: dict, base: str, rate: dict) -> None:
        plan = rate_undo_plan(currency, rate, base, screen.session.company)
        screen.app.push_screen(PreviewScreen(plan, CURRENCIES), _still_there(screen, row, after))

    _one_rate(screen, row, after, t("Welchen Kurs löschen?"), then)


def _one_rate(screen: BaseScreen, row: dict, after: Callable, title: str, then: Callable) -> None:
    """Go on with one rate of this currency, chosen by the person."""

    def ready(currency: dict, base: str) -> None:
        rates = {str(r["exchange_rate_id"]): r for r in own_rates(currency)}

        def chosen(choice: Choice | None) -> None:
            if choice is None:
                after(None)
            else:
                then(currency, base, rates[choice.id])

        if rates:
            choices = [Choice(number, rate_line(currency, r, base), r) for number, r in rates.items()]
            screen.app.push_screen(ChoiceDialog(title, choices), chosen)
        else:
            fetched = t(
                "{}: Zoho holt den Kurs selbst. Ändern und löschen lassen sich nur eigene Kurse", name_of(currency)
            )
            screen.say(fetched if currency["rates"] else t("{}, noch ohne Kurs", name_of(currency)), "warn")
            after(None)

    _load(screen, row, after, ready)


def enter_rate(screen: BaseScreen) -> None:
    """From the menu: which currency first, if there is more than one."""
    session = screen.session

    def ready(choices: list[Choice]) -> None:
        def chosen(choice: Choice | None) -> None:
            if choice is not None:
                add_rate(screen, choice.data, lambda _result=None: None)

        if not choices:
            screen.say(t("Außer der Basiswährung gibt es keine Währung"), "warn")
        elif len(choices) == 1:
            chosen(choices[0])
        else:
            screen.app.push_screen(ChoiceDialog(t("Kurs für welche Währung?"), choices), chosen)

    def load() -> list[Choice]:
        found = [c for c in session.masters.choices("currencies") if not c.data.get("is_base_currency")]
        return [Choice(c.id, name_of(c.data), c.data) for c in found]

    screen.job(load, ready)
