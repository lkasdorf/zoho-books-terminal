"""The cash flow chart in the menu."""

from __future__ import annotations

from contextlib import nullcontext
from datetime import date

from rich.text import Text
from textual.widgets import Static

from ..cashflow import BLOCKS, CashMonth, cash_history, draw, fits_together, spans
from ..i18n import t
from ..values import show_amount, show_date
from .base import EXPECTED

AREA, QUIET = "#0f4a24", "#5f9a6c"
HEIGHT, PLOT, WIDTH = 12, 9, 60  # lines with title, months and sums; lines of the curve; least width


def edged(lines: list[str], accent: str) -> Text:
    """The curve as a bright line of one line's height on a dark area. Solid green would outshine a large window."""
    out = Text()
    for y, line in enumerate(lines):
        above = lines[y - 1] if 0 < y < len(lines) - 1 else ""
        for x, sign in enumerate(line):
            over = above[x : x + 1]
            if sign not in BLOCKS[1:]:
                out.append(sign, accent if sign in "┤│" else QUIET)
            elif over == "█":
                out.append(sign, AREA)
            elif over and over in BLOCKS[1:]:  # the lower part of the line reaches into this one
                out.append(over, f"{AREA} on {accent}")
            else:
                out.append(sign, accent)
        out.append("\n" if y < len(lines) - 1 else "")
    return out


class CashChart(Static):
    """Loads in the background once it has room. The menu works meanwhile, and a mistake stays in here."""

    def __init__(self) -> None:
        super().__init__(id="cash")
        self.months: list[CashMonth] = []
        self.busy = False
        self.display = False
        self.problem = ""
        self.written = 0  # bookings of the session when it was loaded
        self.framed = False  # in a large window: a title in the frame, all the height there is, and a line on top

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
        self.written = session.client.written
        ahead = session.ahead if session.ahead and session.ahead.take("chart") else None
        source, turn = (
            (ahead.months(), nullcontext()) if ahead else (cash_history(session.client, today), session.loading)
        )
        total = len(spans(today))
        self.count(0, total)

        def run() -> None:
            months, problem = [], ""
            try:
                with turn:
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
        self.name_frame()
        title = "" if self.framed else f"[b]{t('Cashflow')}[/b]  "
        self.update(title + t("wird geladen, {} von {} Monaten", done, total))

    def name_frame(self) -> None:
        self.border_title = t("Cashflow") if self.framed else ""
        self.border_subtitle = self.about() if self.framed and self.months else ""

    def about(self) -> str:
        """Loading costs 13 requests. So a booking does not start it, but the chart says that it is older."""
        if self.app.session.client.written != self.written:
            return t("Stand vor der letzten Buchung, F5 lädt neu")
        return t("Bank und Kasse in {}, Monatsende, letzte 12 Monate", self.app.session.company.currency)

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
        self.name_frame()
        if not self.framed:
            text.append(t("Cashflow"), "bold")
        if self.problem:
            text.append(t("  nicht geladen: {}. F5 versucht es noch einmal", self.problem))
        if self.problem or not self.months or width < WIDTH:
            self.update(text)
            return
        first, last = self.months[0], self.months[-1]
        accent = self.app.current_theme.primary
        if self.framed:
            text.append(edged(draw(self.months, width, self.size.height - 3), accent)).append("\n\n")
        else:
            text.append(f"  {self.about()}\n")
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
