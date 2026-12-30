"""The lines of a journal as T accounts: one T for each account, debit on the left and credit on the right."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from rich.markup import escape

from .i18n import t
from .values import show_amount, to_decimal

GAP = 4  # between two accounts side by side
LEAST, MOST = 12, 20  # width of one side; the names of the accounts decide in between


@dataclass(frozen=True)
class Entry:
    account: str  # its id, for two accounts can have the same name
    name: str
    side: str  # debit or credit, as Zoho calls them
    amount: Decimal


def of_lines(lines: list[dict]) -> tuple[Entry, ...]:
    """From the lines of the form. What is not complete yet is left out."""
    return tuple(
        Entry(line["account"].id, line["account"].label, line["side"], line["amount"])
        for line in lines
        if line.get("account") and line.get("side") and line.get("amount") is not None
    )


def of_record(record: dict) -> tuple[Entry, ...]:
    """From a journal as Zoho gives it."""
    rows = record.get("line_items")
    return tuple(
        Entry(str(row.get("account_id")), str(row.get("account_name") or ""), row["debit_or_credit"], amount)
        for row in (rows if isinstance(rows, list) else [])
        if row.get("debit_or_credit") in ("debit", "credit") and (amount := to_decimal(row.get("amount"))) is not None
    )


def draw(entries: tuple[Entry, ...], width: int) -> str:
    """As many accounts side by side as there is room for, with markup."""
    accounts: dict[str, list[Entry]] = {}
    for entry in entries:
        accounts.setdefault(entry.account, []).append(entry)
    if not accounts:
        return ""
    longest = max(len(show_amount(e.amount)) for e in entries) + 2
    names = max(len(e.name) for e in entries) // 2 + 1
    side = max(LEAST, longest, min(names, MOST))
    whole = 2 * side + 1
    across = max((width + GAP) // (whole + GAP), 1)
    drawn = [_account(rows, side) for rows in accounts.values()]
    out = []
    for start in range(0, len(drawn), across):
        band = drawn[start : start + across]
        for i in range(max(map(len, band))):
            # below a short account its line goes on, so the band ends evenly
            cells = [account[i] if i < len(account) else _row("", "", side) for account in band]
            out.append((" " * GAP).join(cells))
        out.append("")
    return "\n".join(out[:-1])


def _account(rows: list[Entry], side: int) -> list[str]:
    whole, name = 2 * side + 1, rows[0].name
    if len(name) > whole:
        name = name[: whole - 1] + "…"
    debit, credit = ([show_amount(e.amount) for e in rows if e.side == s] for s in ("debit", "credit"))
    height = max(len(debit), len(credit))
    debit, credit = (texts + [""] * (height - len(texts)) for texts in (debit, credit))
    return [
        f"[bold]{escape(name.center(whole))}[/]",
        f"[dim]{t('Soll').center(side)}│{t('Haben').center(side)}[/]",
        f"[dim]{'─' * side}┼{'─' * side}[/]",
        *[_row(left, right, side) for left, right in zip(debit, credit, strict=True)],
    ]


def _row(left: str, right: str, side: int) -> str:
    return f"{left.rjust(side - 1)} [dim]│[/]{right.rjust(side - 1)} "
