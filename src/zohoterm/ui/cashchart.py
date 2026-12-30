"""The cash flow chart in the menu."""

from __future__ import annotations

from datetime import date

from rich.text import Text
from textual.widgets import Static

from ..cashflow import CashMonth, cash_history, draw, fits_together, spans
from ..i18n import t
from ..values import show_amount, show_date
from .base import EXPECTED

HEIGHT, PLOT, WIDTH = 12, 9, 60  # lines with title, months and sums; lines of the curve; least width


class CashChart(Static):
    """Loads in the background once it has room. The menu works meanwhile, and a mistake stays in here."""

    def __init__(self) -> None:
        super().__init__(id="cash")
        self.months: list[CashMonth] = []
        self.busy = False
        self.display = False
        self.problem = ""

    def appear(self, room: bool, connected: bool) -> None:
        """Show or hide. A chart nobody sees costs no Zoho calls."""
        self.display = room
        if room and connected and not self.months and not self.problem:
            self.load()

    def on_resize(self) -> None:
        self.paint()

    def load(self) -> None:
        if self.busy:
            return
        self.busy, self.problem = True, ""
        session, today = self.app.session, date.today()
        ahead, session.ahead = session.ahead, None  # good for one time
        source = ahead.months() if ahead and ahead.chart and ahead.fresh else cash_history(session.client, today)
        total = len(spans(today))
        self.update(f"[b]{t('Cashflow')}[/b]  " + t("wird geladen, {} von {} Monaten", 0, total))

        def run() -> None:
            months, problem = [], ""
            try:
                for month in source:
                    months.append(month)
                    if not self.is_attached or not self.app.is_running:
                        return  # the company was left meanwhile
                    self.app.call_from_thread(self.count, len(months), total)
            except EXPECTED as exc:
                problem = str(exc)
            if self.is_attached and self.app.is_running:
                self.app.call_from_thread(self.done, months, problem)

        self.run_worker(run, thread=True)

    def count(self, done: int, total: int) -> None:
        self.update(f"[b]{t('Cashflow')}[/b]  " + t("wird geladen, {} von {} Monaten", done, total))

    def fail(self, problem: str) -> None:
        if not self.busy:
            self.problem = problem
            self.paint()

    def done(self, months: list[CashMonth], problem: str) -> None:
        self.busy, self.problem = False, problem
        if not problem:
            self.months = months
        self.paint()

    def paint(self) -> None:
        if self.busy:
            return
        width, text = self.size.width, Text(no_wrap=True, overflow="ellipsis")
        text.append(t("Cashflow"), "bold")
        if self.problem:
            text.append(t("  nicht geladen: {}. F5 versucht es noch einmal", self.problem))
        if self.problem or not self.months or width < WIDTH:
            self.update(text)
            return
        first, last = self.months[0], self.months[-1]
        text.append(t("  Bank und Kasse in {}, Monatsende, letzte 12 Monate\n", self.app.session.company.currency))
        accent = self.app.current_theme.primary
        for line in draw(self.months, width, PLOT):
            text.append(line + "\n", accent)
        change = last.after - first.before
        text.append(
            t(
                "{}: {}   Veränderung: {}{}   {}: {}",
                show_date(first.start),
                show_amount(first.before),
                "+" if change > 0 else "",
                show_amount(change),
                show_date(last.end),
                show_amount(last.after),
            )
        )
        if not fits_together(self.months):
            text.append(t("   Achtung: Die Monate schließen nicht aneinander an"), "bold")
        self.update(text)
