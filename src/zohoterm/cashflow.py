"""Cash at the end of each month and its chart in plain characters."""

from __future__ import annotations

import math
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .api import ApiError, ZohoClient
from .i18n import language, t
from .reports import AT_ONCE, MONTHS, REPORTS, check_period
from .values import to_decimal

BLOCKS = " ▁▂▃▄▅▆▇█"
STEPS = 4


@dataclass(frozen=True)
class CashMonth:
    start: date
    end: date
    before: Decimal
    after: Decimal


def spans(today: date, back: int = 12) -> list[tuple[date, date]]:
    """The current month up to today and the full months before it, oldest first."""
    out, end = [], today
    for _ in range(back + 1):
        out.append((end.replace(day=1), end))
        end = end.replace(day=1) - timedelta(days=1)
    return out[::-1]


def cash_history(client: ZohoClient, today: date) -> Iterator[CashMonth]:
    """One report per month, Zoho has no call for the whole curve."""
    report = REPORTS["cashflow"]

    def month(span: tuple[date, date]) -> CashMonth:
        start, end = span
        body = client.get(
            report.path,
            {"from_date": start.isoformat(), "to_date": end.isoformat(), "filter_by": "TransactionDate.CustomDate"},
        )
        check_period(report, body, start, end)
        return CashMonth(start, end, _balance(body, "beginning cash"), _balance(body, "ending cash"))

    with ThreadPoolExecutor(AT_ONCE) as pool:
        yield from pool.map(month, spans(today))


def _balance(body: dict, words: str) -> Decimal:
    for node in body.get("cash_flow") or []:
        label = str(node.get("name") or node.get("total_label") or "").casefold()
        if label.startswith(words) and (value := to_decimal(node.get("total"))) is not None:
            return value
    raise ApiError(t("Zoho nennt im Kapitalfluss keinen Kassenbestand"))


def fits_together(months: list[CashMonth]) -> bool:
    """Each month has to begin with what the one before left."""
    return all(abs(a.after - b.before) <= 1 for a, b in zip(months, months[1:], strict=False))


def _scale(low: float, high: float) -> tuple[float, float]:
    """Lower end and step of four round, even steps that hold all values."""
    size = 10.0 ** (math.floor(math.log10((high - low) / STEPS or 1.0)) if high > low else 0)
    for step in (size * f for f in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 15, 20)):
        start = step * math.floor(low / step)
        if start + STEPS * step >= high:
            break
    return start, step


def _short(value: float, top: float) -> str:
    if not value:
        return "0"
    size, unit = (
        (1e9, " Mrd") if top >= 1e9 else (1e6, " Mio") if top >= 1e6 else (1e3, " Tsd") if top >= 1e4 else (1, "")
    )
    text = f"{value / size:.2f}".rstrip("0").rstrip(".")
    return (text if language() == "en" else text.replace(".", ",")) + t(unit)


def draw(months: list[CashMonth], width: int, height: int) -> list[str]:
    """The curve as a filled area with its scale: `height` lines and the names of the months below."""
    values = [float(months[0].before), *(float(m.after) for m in months)]
    rows = (height - 1) // STEPS * STEPS  # the line above them only carries the highest label
    low, step = _scale(min(0.0, *values), max(0.0, *values))
    high = low + STEPS * step
    ticks = {n * rows // STEPS: _short(low + n * step, max(high, -low)) for n in range(STEPS + 1)}
    margin = max(map(len, ticks.values())) + 1
    room = width - margin - 1
    last = len(values) - 1

    levels = []
    for x in range(room):
        at = x * last / (room - 1)
        i = min(int(at), last - 1)
        value = values[i] + (values[i + 1] - values[i]) * (at - i)
        levels.append(round((value - low) / (high - low) * rows * 8))
    lines = []
    for row in range(rows, -1, -1):
        label = ticks.get(row, "")
        area = "".join(BLOCKS[max(0, min(8, level - row * 8))] for level in levels)
        lines.append(f"{label:>{margin - 1}} {'┤' if label else '│'}{area}")

    names = [" "] * (width + 2)
    every = 1 if (room - 1) / last >= 4 else 2
    for i in range(last, 0, -every):
        middle = margin + 1 + round(i * (room - 1) / last)
        begin = min(middle - 1, width - 3)
        names[begin : begin + 3] = t(MONTHS[months[i - 1].end.month - 1])
    return [*lines, "".join(names).rstrip()]
