"""Reconciling: the bookings of a period have to lead from one closing balance of the bank to the next.

Zoho takes a reconciliation only if that adds up, and only the last one can be taken back. Its answer is a
message, so its list is read before and afterwards (Trace in writes.py).
"""

from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .api import PER_PAGE, Request, ZohoClient
from .bank import BOOKED, CENT, OPEN, ZERO, is_open, rows_with, signed
from .config import Company
from .i18n import t
from .values import InputError, is_linked, show, show_amount, show_date, to_decimal
from .writes import Plan, Target, Trace, Traced, booked_record

BACK = timedelta(days=400)  # how long a booking may have waited for the bank
DAY = timedelta(days=1)
# A payment stands in a reconciliation with the part that settles its invoice or bill: path, wrapper, list, id
PAYMENTS = {
    "customer_payment": ("customerpayments", "payment", "invoices", "invoice_payment_id"),
    "vendor_payment": ("vendorpayments", "vendorpayment", "bills", "bill_payment_id"),
}
DIRECT = ("accounts_payable", "accounts_receivable")
ACCOUNT = Target("chartofaccounts/{id}", "chart_of_account", "account_id")


def is_reconciled(row: dict) -> bool:
    return str(row.get("reconcile_status") or "").lower() == "reconciled"


def day_of(row: dict) -> str:
    return str(row.get("date") or "")[:10]


# --- what there is ---------------------------------------------------------------


def path_of(account_id: str) -> str:
    return f"bankaccounts/{account_id}/reconciliations"


def reconciliations(client: ZohoClient, account_id: str) -> list[dict]:
    """The latest first."""
    found: dict[str, dict] = {}
    number, more = 1, True
    while more:
        body = client.get(path_of(account_id), {"page": number, "per_page": PER_PAGE})
        rows = body.get("reconciliations") or []
        rows = [rows] if isinstance(rows, dict) else rows
        new = {str(r["reconciliation_id"]): r for r in rows if str(r["reconciliation_id"]) not in found}
        found.update(new)
        more, number = bool(new) and bool((body.get("page_context") or {}).get("has_more_page")), number + 1
    return sorted(found.values(), key=lambda r: str(r.get("end_date") or ""), reverse=True)


def is_draft(record: dict) -> bool:
    return str(record.get("status") or "").lower() == "draft"


def last_of(rows: list[dict]) -> dict | None:
    done = [r for r in rows if not is_draft(r)]
    return next((r for r in done if r.get("is_last_reconcile")), done[0] if done else None)


def closing_of(record: dict) -> Decimal:
    for key in ("closing_balances", "closing_balance"):  # the real one says the first
        if (amount := to_decimal(record.get(key))) is not None:
            return amount
    raise InputError(t("Zoho nennt den Endsaldo der letzten Abstimmung nicht"))


@dataclass(frozen=True)
class Books:
    """What Zoho has of one account: its last reconciliation, its movements and the lines nobody has booked."""

    account: dict
    done: list[dict]
    rows: list[dict]  # the latest first
    lines: list[dict]

    @property
    def last(self) -> dict | None:
        return last_of(self.done)

    @property
    def is_card(self) -> bool:
        return self.account.get("account_type") == "credit_card"

    @property
    def opening(self) -> Decimal:
        return closing_of(self.last) if self.last else ZERO

    @property
    def start(self) -> date:
        """The periods follow each other without a gap, so the last one decides where the next begins."""
        if self.last:
            return date.fromisoformat(str(self.last["end_date"])[:10]) + DAY
        return date.fromisoformat(day_of(self.rows[-1])) if self.rows else date.today().replace(day=1)

    def waiting(self, end: date) -> list[dict]:
        """The bookings up to this day that no reconciliation holds yet, the oldest first."""
        return [r for r in reversed(self.rows) if not is_reconciled(r) and day_of(r) <= end.isoformat()]

    def moved(self, rows: Iterable[dict]) -> Decimal:
        """What bookings do to the balance. On a credit card that is what is owed, so a payment lowers it."""
        total = sum(map(signed, rows), ZERO)
        return -total if self.is_card else total

    def balance(self, end: date) -> Decimal | None:
        """The balance in Zoho on this day: that of today without everything that came later."""
        now = to_decimal(self.account.get("balance"))
        return None if now is None else now - self.moved(r for r in self.rows if day_of(r) > end.isoformat())


def load(client: ZohoClient, account_id: str) -> Books:
    accounts = client.pages("bankaccounts", "bankaccounts", {"filter_by": "Status.All"})
    account = next((a for a in accounts if str(a["account_id"]) == account_id), None)
    if account is None:
        raise InputError(t("Dieses Konto führt Zoho nicht unter den Bankkonten"))
    done = reconciliations(client, account_id)
    last = last_of(done)
    first = (date.fromisoformat(str(last["end_date"])[:10]) - BACK).isoformat() if last else ""
    rows = []
    for row in rows_with(client, account_id, BOOKED):
        if day_of(row) < first:
            break
        rows.append(row)
    rows.sort(key=day_of, reverse=True)
    return Books(account, done, rows, [r for r in rows_with(client, account_id, OPEN) if is_open(r)])


def usual_end(start: date) -> date:
    """The end of the month, or today while it is running."""
    following = (start.replace(day=1) + timedelta(days=32)).replace(day=1)
    return max(start, min(following - DAY, date.today()))


def propose(books: Books, start: date, end: date, closing: Decimal) -> tuple[list[dict], bool]:
    """The bookings that probably belong to the period, and whether they lead to the closing balance.

    What the bank has reported comes first. Without its lines everything in the period does.
    """
    waiting = books.waiting(end)
    linked = [r for r in waiting if is_linked(r)]
    period = [r for r in waiting if day_of(r) >= start.isoformat()]
    both = [r for r in waiting if is_linked(r) or day_of(r) >= start.isoformat()]
    for rows in (linked, period, both, waiting):
        if rows and abs(books.opening + books.moved(rows) - closing) <= CENT:
            return rows, True
    return (linked or period), False


# --- which numbers go in ------------------------------------------------------------


def numbers_of(client: ZohoClient, rows: list[dict]) -> list[str]:
    """What Zoho wants to be given for each booking.

    Mostly that is its own number. For a payment it is that of the entry behind its only invoice or bill. The
    payment keeps its own number if it settles several, or if it was booked as an advance first and set off later.
    """
    kinds: dict[str, str] = {}

    def direct(account_id: str) -> bool:
        if account_id not in kinds:
            record = booked_record(client.get(f"chartofaccounts/{account_id}"), ACCOUNT)
            kinds[account_id] = str(record.get("account_type") or "")
        return kinds[account_id] in ("", *DIRECT)

    def number(row: dict) -> str:
        own = str(row["transaction_id"])
        if row.get("transaction_type") not in PAYMENTS:
            return own
        path, wrapper, part, key = PAYMENTS[row["transaction_type"]]
        record = client.get(f"{path}/{own}").get(wrapper) or {}
        if (other := str(record.get("offset_account_id") or "")) and not direct(other):
            return own
        found = [str(entry[key]) for entry in record.get(part) or [] if entry.get(key)]
        return found[0] if len(found) == 1 else own

    with ThreadPoolExecutor(4) as pool:  # Zoho allows five calls at once
        return list(pool.map(number, rows))


# --- reconcile and take back ----------------------------------------------------------


def _amount(value: Decimal, books: Books) -> str:
    return f"{show_amount(value)} {books.account.get('currency_code') or ''}".strip()


def _span(record: dict) -> str:
    return t("{} bis {}", show_date(record.get("start_date")), show_date(record.get("end_date")))


def about(row: dict) -> tuple[str, ...]:
    """A booking as a row of the preview."""
    amount = show_amount(row.get("amount"))
    return (
        show_date(row.get("date")),
        show(row.get("transaction_type"), "booking"),
        str(row.get("payee") or row.get("offset_account_name") or row.get("description") or ""),
        str(row.get("reference_number") or ""),
        *((amount, "") if signed(row) > 0 else ("", amount)),
    )


def moving(row: dict) -> tuple:
    """What tells one movement from another. The number alone does not: a payment with a fee has two."""
    return str(row["transaction_id"]), day_of(row), signed(row)


def check_period(books: Books, start: date, end: date) -> None:
    if end < start:
        raise InputError(t("Bis liegt vor Von"))
    if books.last and start != books.start:
        raise InputError(t("Der Zeitraum muss am {} beginnen, am Tag nach der letzten Abstimmung", _day(books.start)))
    if end > date.today():
        raise InputError(t("Der Zeitraum endet in der Zukunft"))


def _day(day: date) -> str:
    return show_date(day.isoformat())


def warnings(books: Books, start: date, end: date, closing: Decimal, chosen: list[dict]) -> list[str]:
    """What a difference of zero does not show: Zoho leaves out what is not marked without a word."""
    out, taken = [], {moving(row) for row in chosen}
    left = [r for r in books.waiting(end) if moving(r) not in taken]
    if any(is_draft(r) for r in books.done):
        out.append(t("Achtung: In Zoho liegt noch der Entwurf einer Abstimmung für dieses Konto."))
    if not books.last:
        out.append(t("Das ist die erste Abstimmung dieses Kontos, sie beginnt mit einem Saldo von null."))
    if lines := [r for r in books.lines if day_of(r) <= end.isoformat()]:
        out.append(t("Achtung: Bis {} noch nicht verbuchte Bankumsätze: {}. Siehe 3.6.", _day(end), len(lines)))
    if left:
        out.append(
            t(
                "Buchungen bis {}, die offen bleiben: {}, zusammen {}. Sie kommen in einen späteren Zeitraum.",
                _day(end),
                len(left),
                _amount(books.moved(left), books),
            )
        )
    now = books.balance(end)
    if now is not None and abs(now - books.moved(left) - closing) > CENT:
        out.append(
            t(
                "Achtung: In Zoho beträgt der Saldo am {} {}. Das passt auch mit den offenen Buchungen nicht zu {}.",
                _day(end),
                _amount(now, books),
                _amount(closing, books),
            )
        )
    return out


def reconcile_plan(
    books: Books, start: date, end: date, closing: Decimal, chosen: list[dict], client: ZohoClient, company: Company
) -> Plan:
    check_period(books, start, end)
    if not chosen:
        raise InputError(t("Es ist keine Buchung markiert"))
    if gap := closing - books.opening - books.moved(chosen):
        raise InputError(t("Es fehlen noch {}. Zoho stimmt nur ab, was aufgeht", _amount(gap, books)))
    account_id, known = str(books.account["account_id"]), {str(r["reconciliation_id"]) for r in books.done}
    oldest = min(day_of(r) for r in chosen)
    # a payment with a fee has two movements and one number
    numbers = list(dict.fromkeys(numbers_of(client, chosen)))

    def ready(client: ZohoClient) -> str:
        if {str(r["reconciliation_id"]) for r in reconciliations(client, account_id)} != known:
            return t("Die Abstimmungen dieses Kontos haben sich in Zoho geändert. Bitte neu laden.")
        now = set()
        for row in rows_with(client, account_id, BOOKED):
            if day_of(row) < oldest:
                break
            if not is_reconciled(row):
                now.add(moving(row))
        if changed := next((row for row in chosen if moving(row) not in now), None):
            text = ", ".join(filter(None, about(changed)))
            return t("Diese Buchung hat sich in Zoho geändert: {}. Bitte neu laden.", text)
        return ""

    def look(client: ZohoClient) -> Traced:
        for record in reconciliations(client, account_id):
            number = str(record["reconciliation_id"])
            if number not in known and str(record.get("end_date"))[:10] == end.isoformat():
                return Traced(True, t("Abstimmung steht in Zoho"), number)
        return Traced(False, t("Die Abstimmung steht nicht in Zoho"))

    def complete(found) -> str:
        have = {str(row.get("transaction_id")) for row in found or []}
        missing = len(set(numbers) - have)
        return t("{} von {} fehlen", missing, len(numbers)) if missing else ""

    incoming = [r for r in chosen if signed(r) > 0]
    outgoing = [r for r in chosen if signed(r) <= 0]
    body = {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "closing_balance": float(closing),
        "save_option": "reconcile",
        # the documentation shows objects here, the real one takes nothing but the numbers
        "transactions_to_be_reconciled": numbers,
    }
    return Plan(
        company.key,
        t("Konto abstimmen"),
        Request("POST", path_of(account_id), body=body),
        (
            (t("Bankkonto"), str(books.account.get("account_name") or "")),
            (t("Zeitraum"), t("{} bis {}", _day(start), _day(end))),
            (t("Anfangssaldo"), _amount(books.opening, books)),
            (t("Eingänge"), f"{len(incoming)}, {_amount(sum(map(signed, incoming), ZERO), books)}"),
            (t("Ausgänge"), f"{len(outgoing)}, {_amount(-sum(map(signed, outgoing), ZERO), books)}"),
            (t("Endsaldo"), _amount(closing, books)),
        ),
        (
            tuple(t(name) for name in ("Datum", "Art", "Kontakt", "Referenz", "Eingang", "Ausgang")),
            *map(about, sorted(chosen, key=day_of)),
        ),
        target=Target(f"{path_of(account_id)}/{{id}}", "reconciliation", "reconciliation_id"),
        expect={"transactions": complete},
        notes=tuple(warnings(books, start, end, closing, chosen)),
        trace=Trace(ready, look, doubtful=True),
    )


def undo_plan(account: dict, client: ZohoClient, company: Company) -> Plan:
    """Take the last reconciliation back. Zoho does that for no other one."""
    account_id, name = str(account["account_id"]), str(account.get("account_name") or "")
    last = last_of(reconciliations(client, account_id))
    if last is None:
        raise InputError(t("{} ist in Zoho noch nie abgestimmt worden", name))
    number = str(last["reconciliation_id"])

    def there(client: ZohoClient) -> tuple[dict | None, dict | None]:
        rows = reconciliations(client, account_id)
        return next((r for r in rows if str(r["reconciliation_id"]) == number), None), last_of(rows)

    def ready(client: ZohoClient) -> str:
        found, latest = there(client)
        if found is None or str(latest["reconciliation_id"]) != number:
            return t("Die Abstimmungen dieses Kontos haben sich in Zoho geändert. Bitte neu laden.")
        return ""

    def look(client: ZohoClient) -> Traced:
        if there(client)[0]:
            return Traced(False, t("Die Abstimmung steht noch in Zoho"))
        return Traced(True, t("Abstimmung ist zurückgenommen"))

    return Plan(
        company.key,
        t("Abstimmung zurücknehmen"),
        Request("DELETE", f"{path_of(account_id)}/{number}"),
        (
            (t("Bankkonto"), name),
            (t("Zeitraum"), _span(last)),
            (t("Endsaldo"), f"{show_amount(closing_of(last))} {account.get('currency_code') or ''}".strip()),
        ),
        record_id=number,
        before=last,
        notes=(t("Die Buchungen bleiben, sie sind danach nur wieder offen für eine neue Abstimmung."),),
        deletes=True,
        trace=Trace(ready, look),
    )
