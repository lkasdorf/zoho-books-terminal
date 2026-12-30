"""What is waiting in the books: overdue, due soon, not booked yet, without a receipt."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from .api import ApiError
from .cashflow import spans
from .i18n import Text, t
from .modules import LISTS
from .values import InputError, days_until, totals

if TYPE_CHECKING:
    from .session import Session

SOON = 14  # days
PARTS = ("due", "banklines", "noreceipt")  # the lists it comes from, so that both show the same


def _days(row: dict) -> int:
    return days_until(row.get("due_date")) or 0


def _bill(row: dict) -> bool:
    return "bill_id" in row


@dataclass(frozen=True)
class Task:
    key: str
    number: str  # of the menu
    title: str = Text(read=lambda text: t(text, SOON))
    part: str  # one of PARTS
    amount: str
    day: str
    fits: Callable[[dict], bool] = lambda row: True
    urgency: str = ""  # "late" or "soon"
    opens: str = ""  # the list with the rows, if it is not the one they come from
    choice: tuple[str, str] = ("", "")  # its filter


TASKS = (
    Task("late_invoices", "1.1", "Überfällige Rechnungen", "due", "balance", "due_date",
         lambda r: not _bill(r) and _days(r) < 0, "late", "invoices", ("filter_by", "Status.OverDue")),
    Task("late_bills", "2.1", "Überfällige Eingangsrechnungen", "due", "balance", "due_date",
         lambda r: _bill(r) and _days(r) < 0, "late", "bills", ("filter_by", "Status.Overdue")),
    Task("soon_bills", "3.4", "Zu zahlen, nächste {} Tage", "due", "balance", "due_date",
         lambda r: _bill(r) and 0 <= _days(r) <= SOON, "soon", "due", ("part", "bills")),
    Task("bank", "3.6", "Offene Bankumsätze", "banklines", "amount", "date"),
    Task("receipts", "2.10", "Fehlende Belege", "noreceipt", "total", "date"),
)  # fmt: skip


@dataclass
class Work:
    """The rows of each part, or why Zoho did not give them."""

    rows: dict[str, list[dict]] = field(default_factory=dict)
    problems: dict[str, str] = field(default_factory=dict)
    at: datetime = field(default_factory=datetime.now)

    def of(self, task: Task) -> list[dict]:
        return [row for row in self.rows.get(task.part, []) if task.fits(row)]

    def sums(self, task: Task) -> dict[str, Decimal]:
        return totals(self.of(task), task.amount)

    def oldest(self, task: Task) -> str:
        return min((str(row[task.day])[:10] for row in self.of(task) if row.get(task.day)), default="")


def load_work(session: Session) -> Work:
    """One list after the other, each of them asks several times at once. One that fails does not hide the others."""
    from .session import Query, load_rest

    work, today = Work(), date.today()
    for part in PARTS:
        module, query = LISTS[part], Query()
        if module.months:
            query = Query(start=spans(today, module.months - 1)[0][0].isoformat(), end=today.isoformat())
        try:
            work.rows[part] = load_rest(session, module, query).rows
        except (ApiError, InputError) as exc:
            work.problems[part] = str(exc)
    return work
