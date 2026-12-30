"""A plain table: what lists and reports hand to the screen and to the export."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from .masters import fold
from .modules import Column, Module, label_of
from .values import NUMBERS, days_until, dig, owed, show, to_decimal


@dataclass
class Table:
    title: str
    columns: tuple[Column, ...]
    rows: list[list]  # raw values, one per column
    levels: list[int] = field(default_factory=list)  # depth of each row in a report, 0 is the top
    notes: list[str] = field(default_factory=list)  # printed above the table
    subtitle: str = ""
    summary: str = ""  # one line below the table
    checked: str = ""  # said when there are no notes
    refs: list[tuple[str, str] | None] = field(default_factory=list)  # module and id of the record behind a row
    groups: list[int] = field(default_factory=list)  # rows of the same number may change places, those of 0 may not
    order: tuple[str, bool] | None = None  # sorted by this column, True is downwards

    def text(self) -> list[list[str]]:
        return [[show(v, c.kind) for v, c in zip(row, self.columns, strict=True)] for row in self.rows]

    def heading(self, i: int) -> str:
        """The title of a column, with an arrow if the rows are sorted by it."""
        column = self.columns[i]
        if not self.order or self.order[0] != column.key:
            return column.title
        return f"{column.title} {'▼' if self.order[1] else '▲'}"

    def ranking(self, key: str, down: bool) -> list[int]:
        """The rows in their new order, each group within its own places. Those without a value come last either way."""
        i = next(n for n, c in enumerate(self.columns) if c.key == key)
        groups, new = self.groups or [1] * len(self.rows), list(range(len(self.rows)))
        for group in set(groups) - {0}:
            places = [n for n, g in enumerate(groups) if g == group]
            ranks = {n: _rank(self.rows[n][i], self.columns[i].kind) for n in places}
            filled = sorted((n for n in places if ranks[n] is not None), key=ranks.get, reverse=down)
            for place, n in zip(places, [*filled, *(n for n in places if ranks[n] is None)], strict=True):
                new[place] = n
        return new

    def arranged(self, key: str, down: bool) -> Table:
        """The same table, sorted by a column."""
        new = self.ranking(key, down)
        refs = [self.refs[n] for n in new] if self.refs else []
        return replace(self, rows=[self.rows[n] for n in new], refs=refs, order=(key, down))


def falls(column: Column) -> bool:
    """Whether the first sort goes downwards: the largest amount and the latest day are what one looks for."""
    return column.kind in (*NUMBERS, "date", "size")


def _rank(value, kind: str):
    """What a value is sorted by, None if there is none."""
    if kind in (*NUMBERS, "days"):
        return to_decimal(value)
    if kind == "date":
        return str(value or "")[:10] or None
    if kind == "size":  # of a file: 21 B, 1.4 MB
        found = re.match(r"([\d.]+)\s*([KMG]?)B", str(value or "").upper())
        return float(found[1]) * 1024 ** " KMG".index(found[2] or " ") if found else None
    # RE-9 before RE-10: text and numbers take turns, so that only like is compared with like
    parts = re.split(r"([0-9]+)", fold(show(value, kind)))
    return [int(p) if n % 2 else p for n, p in enumerate(parts)] if any(parts) else None


def from_records(title: str, columns: tuple[Column, ...], records: list[dict]) -> Table:
    return Table(title, columns, [[dig(r, c.key) for c in columns] for r in records])


def from_list(module: Module, records: list[dict]) -> Table:
    """The rows of a list. A joined one also says which kind each row is and how far its day is."""
    records = [owed(r) for r in records]
    if module.parts:
        records = [{**r, "kind": label_of(module, r), "days": days_until(r.get(module.dates))} for r in records]
    return from_records(module.title, module.columns, records)
