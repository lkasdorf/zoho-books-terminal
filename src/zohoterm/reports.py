"""Zoho's reports as tables.

Zoho answers a report with a tree of sections and accounts. A period it does not accept is
replaced by its own without a word, so page_context is checked after every call.
"""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .api import ApiError, ZohoClient
from .forms import REFUNDS, refund_amount
from .i18n import Text, t
from .masters import fold
from .modules import MODULES, SOURCES, Column
from .tables import Table, from_records
from .values import round_half_up, show_amount, show_date, to_decimal, unpaid

CHILDREN = ("account_transactions", "accounts", "sub_accounts", "child_accounts", "rows", "sections")


@dataclass(frozen=True)
class Report:
    key: str
    title: str = Text()
    path: str
    shape: str  # tree, months (a tree with a column for each), balance (debit and credit), flat, account, statement,
    # party (one vendor or customer), payers (how long all customers take to pay) or payer (one of them)
    columns: tuple[Column, ...]
    as_of: bool = False  # a day instead of a period


MONTHS = ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez")
AT_ONCE = 4  # Zoho allows five to ten calls at the same time, one stays free for the person
MOST_MONTHS = 24  # each is a call of its own
CENT = Decimal("0.01")
WAITING = ("uncategorized", "pending")  # fetched from the bank, but not in the books yet
# the sections of the trial balance by the beginning of their name, and the types of account that belong there
SECTIONS = {
    "asset": ("asset", "bank", "cash", "receivable", "stock", "clearing"),
    "liabilit": ("liabilit", "payable", "credit_card"),
    "equit": ("equity",),
    "income": ("income",),
    "expense": ("expense", "cost_of_goods"),
}
NOT_BOOKED = ("draft", "void", "pending_approval", "approved", "rejected")


@dataclass(frozen=True)
class Side:
    """Where the documents of a vendor or a customer are."""

    party: str  # prefix of the id and the name in every document
    masters: str
    bills: str
    payments: str
    credits: str
    owed: str  # suffix of the balances in the contact
    direct: str = ""  # paid at once, never open
    write_offs: bool = False


SIDES = {
    "vendoraccount": Side("vendor", "vendors", "bills", "vendorpayments", "vendorcredits", "payable", "expenses"),
    "customeraccount": Side(
        "customer", "customers", "invoices", "customerpayments", "creditnotes", "receivable", write_offs=True
    ),
}
BAD_DEBT = "bad debt"  # part of the name of the account that Zoho books write-offs to
KINDS = {
    "bills": "bill",
    "invoices": "invoice",
    "vendorcredits": "vendor_credit",
    "creditnotes": "creditnote",
    "vendorpayments": "vendor_payment",
    "customerpayments": "customer_payment",
    "expenses": "expense",
}
_PARTY = (
    Column("date", "Datum", 10, "date"),
    Column("transaction_type", "Art", 21, "booking"),
    Column("number", "Nummer", 18),
    Column("billed", "Rechnung", 16, "amount"),
    Column("paid", "Ausgleich", 16, "amount"),  # payments, credits and write-offs, less what was refunded
    Column("saldo", "Saldo", 16, "amount"),
    Column("open", "Offen", 16, "amount"),
)
_TEXT = (Column("due", "Fällig", 10, "date"), Column("text", "Beschreibung", 44))
_NAME = Column("name", "Bezeichnung", 52)
_CODE = Column("account_code", "Code", 8)

REPORTS: dict[str, Report] = {
    r.key: r
    for r in (
        Report(
            "profitandloss",
            "Gewinn und Verlust",
            "reports/profitandloss",
            "tree",
            (_NAME, _CODE, Column("total", "Betrag", 20, "amount")),
        ),
        Report(
            "profitbymonth",
            "GuV nach Monaten",
            "reports/profitandloss",
            "months",
            (Column("name", "Bezeichnung", 40), _CODE, Column("total", "Gesamt", 16, "whole")),
        ),
        Report(
            "balancesheet",
            "Bilanz",
            "reports/balancesheet",
            "tree",
            (_NAME, _CODE, Column("total", "Betrag", 20, "amount")),
            as_of=True,
        ),
        Report(
            "trialbalance",
            "Saldenliste",
            "reports/trialbalance",
            "balance",
            (
                _NAME,
                _CODE,
                Column("net_debit_total", "Soll", 20, "amount"),
                Column("net_credit_total", "Haben", 20, "amount"),
            ),
            as_of=True,
        ),
        Report(
            "cashflow",
            "Kapitalfluss",
            "reports/cashflow",
            "tree",
            (_NAME, _CODE, Column("total", "Betrag", 20, "amount")),
        ),
        Report(
            "account",
            "Kontoblatt",
            "chartofaccounts/transactions",
            "account",
            (
                Column("transaction_date", "Datum", 10, "date"),
                Column("transaction_type", "Art", 22, "booking"),
                Column("entry_number", "Nummer", 14),
                Column("payee", "Kontakt", 24),
                Column("description", "Beschreibung", 34),
                Column("offset_account_name", "Gegenkonto", 26),
                Column("reference_number", "Referenz", 18),
                Column("debit_amount", "Soll", 16, "amount"),
                Column("credit_amount", "Haben", 16, "amount"),
            ),
        ),
        Report(
            "statement",
            "Kontoauszug",
            "banktransactions",
            "statement",
            (
                Column("date", "Datum", 10, "date"),
                Column("transaction_type", "Art", 18, "booking"),
                Column("who", "Kontakt oder Text", 30),
                # the amounts have to fit into 120 columns, the rest may be further right
                Column("in", "Eingang", 16, "amount"),
                Column("out", "Ausgang", 16, "amount"),
                Column("saldo", "Saldo", 18, "amount"),
                Column("description", "Beschreibung", 34),
                Column("offset_account_name", "Gegenkonto", 28),
                Column("reference_number", "Referenz", 18),
            ),
        ),
        Report(
            "vendoraccount",
            "Kontoübersicht",
            "contacts",
            "party",
            (*_PARTY, Column("direct", "Direkt bezahlt", 16, "amount"), Column("code", "Whg", 4), *_TEXT),
        ),
        Report("customeraccount", "Kontoübersicht", "contacts", "party", (*_PARTY, *_TEXT)),
        Report(
            "salesbycustomer",
            "Umsatz nach Kunden",
            "reports/salesbycustomer",
            "sales",
            (
                Column("customer_name", "Kunde", 40),
                Column("count", "Anzahl", 8, "number"),
                Column("sales", "Umsatz netto", 20, "amount"),
                Column("sales_with_tax", "Umsatz brutto", 20, "amount"),
                Column("code", "Whg", 4),
            ),
        ),
        Report(
            "payers",
            "Zahlungsverhalten",
            "invoices",
            "payers",
            (
                Column("name", "Kunde", 28),
                Column("count", "Anzahl", 6, "number"),
                Column("days", "Dauer", 6, "number"),
                Column("late", "Verzug", 6, "number"),
                Column("last", "Letzte 3", 8, "number"),
                Column("most", "Höchster", 8, "number"),
                Column("in_time", "Pünktlich %", 11, "number"),
                Column("open", "Offen", 16, "amount"),
                Column("overdue", "Überfällig", 16, "amount"),
                Column("code", "Whg", 4),
            ),
        ),
        Report(
            "payer",
            "Zahlungsverhalten",
            "invoices",
            "payer",
            (
                Column("number", "Nummer", 18),
                Column("date", "Datum", 10, "date"),
                Column("due", "Fällig", 10, "date"),
                Column("paid", "Bezahlt am", 10, "date"),
                Column("days", "Dauer", 6, "number"),
                Column("late", "Verzug", 6, "number"),
                Column("total", "Betrag", 16, "amount"),
                Column("open", "Offen", 16, "amount"),
                Column("status", "Status", 14, "status"),
            ),
        ),
        Report(
            "taxsummary",
            "Steuerübersicht",
            "reports/taxsummary",
            "flat",
            (
                Column("tax_name", "Steuer", 34),
                Column("tax_percentage", "Prozent", 10, "rate"),
                Column("transaction_amount", "Umsatz", 20, "amount"),
                Column("tax_amount", "Steuerbetrag", 20, "amount"),
            ),
        ),
    )
}


def periods(today: date | None = None) -> list[tuple[str, date, date]]:
    """The usual periods to choose from."""
    today = today or date.today()
    month = today.replace(day=1)
    last_end = month - timedelta(days=1)
    quarter = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
    before = quarter - timedelta(days=1)
    return [
        (t("Dieses Jahr"), date(today.year, 1, 1), today),
        (t("Dieser Monat"), month, today),
        (t("Letzter Monat"), last_end.replace(day=1), last_end),
        (t("Dieses Quartal"), quarter, today),
        (t("Letztes Quartal"), date(before.year, 3 * ((before.month - 1) // 3) + 1, 1), before),
        (t("Letztes Jahr"), date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)),
    ]


def _content(body: dict) -> list[dict]:
    """The report's own list: the first one beside code, message and page_context."""
    for key, value in body.items():
        if key != "page_context" and isinstance(value, list):
            return [row for row in value if isinstance(row, dict)]
    return []


def _name(node: dict) -> str:
    return str(node.get("name") or node.get("account_name") or "")


def _children(node: dict) -> list[dict]:
    return next((node[k] for k in CHILDREN if isinstance(node.get(k), list) and node[k]), [])


def _walk(
    nodes: list[dict], columns: tuple[Column, ...], level: int = 0
) -> Iterator[tuple[int, list, int, tuple[str, str] | None]]:
    """Sections before their accounts, the sum of a section after them. The accounts of one section have a number.

    Last comes the account behind the row, with an empty id where Zoho names none.
    """
    amounts = [c.key for c in columns if c.kind in ("amount", "whole")]
    for node in nodes:
        name, children = _name(node), _children(node)
        totals = [to_decimal(node.get(k)) for k in amounts]
        if not children:
            if name or any(totals):
                # without any amount it is a section in which there is nothing, and that keeps its place
                group = 0 if all(amount is None for amount in totals) else id(nodes)
                account = ("accounts", str(node.get("account_id") or "")) if name and group else None
                yield level, [name, node.get("account_code") or "", *totals], group, account
            continue
        inner = level + 1 if name else level
        if name:
            yield level, [name, "", *[None] * len(amounts)], 0, None
        yield from _walk(children, columns, inner)
        if any(t is not None for t in totals):
            bare = not name or name.casefold() == "total"  # the trial balance calls its root "Total"
            label = str(node.get("total_label") or (t("Summe") if bare else t("Summe {}", name)))
            yield level, [label, "", *totals], 0, None


def _tree(title: str, columns: tuple[Column, ...], nodes: list[dict]) -> Table:
    table = Table(title, columns, [])
    for level, row, group, account in _walk(nodes, columns):
        table.levels.append(level)
        table.rows.append(row)
        table.groups.append(group)
        table.refs.append(account)
    return table


def check_period(report: Report, body: dict, start: date, end: date) -> list[str]:
    """Refuse another period than the one asked for; warn if Zoho does not say."""
    context = body.get("page_context") or {}
    got_from, got_to = str(context.get("from_date") or ""), str(context.get("to_date") or "")
    wrong = got_to and got_to != end.isoformat()
    if not report.as_of:
        wrong = wrong or (got_from and got_from != start.isoformat())
    if wrong:
        raise ApiError(
            t("Zoho hat einen anderen Zeitraum geliefert: {} bis {}", show_date(got_from), show_date(got_to))
        )
    if not got_to or not (got_from or report.as_of):
        return [t("Achtung: Zoho nennt den Zeitraum der Antwort nicht.")]
    return []


def _compare(body: dict, report: Report, sheet: Table, end: date) -> list[str]:
    """Without filter_by Zoho does not name the day. So every account has to show what it has in the balance sheet."""
    here = {row[0]: row[2:] for _, row, _, _ in _walk(_content(body), report.columns)}
    there = {row[0]: row[2] for row in sheet.rows if row[2] is not None}
    both = [name for name in here if name in there]
    wrong = [n for n in both if abs(abs((here[n][0] or 0) - (here[n][1] or 0)) - abs(there[n])) > CENT]
    if wrong:
        raise ApiError(
            t(
                "Zoho liefert für den {} eine Saldenliste, die nicht zur Bilanz passt ({} von {} "
                "Konten weichen ab). Die Bilanz stimmt, die Saldenliste bleibt zu",
                show_date(end),
                len(wrong),
                len(both),
            )
        )
    return [] if both else [t("Achtung: Die Saldenliste ließ sich nicht mit der Bilanz vergleichen.")]


def _with_empty(content: list[dict], accounts: list[dict]) -> tuple[list[dict], int]:
    """The trial balance with the accounts that Zoho leaves out because they have no balance, and how many these are."""
    known: set = set()

    def note(nodes: list[dict]) -> None:
        for node in nodes:
            known.update((str(node.get("account_id") or ""), (_name(node), str(node.get("account_code") or ""))))
            note(_children(node))

    def place(node: dict) -> tuple:
        code = str(node.get("account_code") or "")
        return not code, code.rjust(12), fold(_name(node))

    note(content)
    left: dict[str, list[dict]] = {}
    for account in accounts:
        name, code = str(account.get("account_name") or ""), str(account.get("account_code") or "")
        if account.get("is_active") is False or str(account.get("account_id")) in known or (name, code) in known:
            continue
        kind = str(account.get("account_type") or "")
        section = next((s for s, parts in SECTIONS.items() if any(part in kind for part in parts)), "")
        row = {"name": name, "account_code": code, "account_id": account.get("account_id")}
        row |= {"net_debit_total": 0, "net_credit_total": 0}
        left.setdefault(section, []).append(row)
    added = sum(map(len, left.values()))
    sections = []
    for node in _children(content[0]) if len(content) == 1 else content:
        rows = _children(node)
        if new := left.pop(next((s for s in left if s and _name(node).lower().startswith(s)), None), None):
            # in the order of the accounts, as long as Zoho has none below another
            flat = not any(_children(row) for row in rows)
            rows = sorted([*rows, *new], key=place) if flat else [*rows, *sorted(new, key=place)]
        sections.append({**node, CHILDREN[0]: rows})
    if rest := [row for rows in left.values() for row in rows]:
        sections.append({"name": t("Ohne Saldo"), CHILDREN[0]: sorted(rest, key=place)})
    return [{**content[0], CHILDREN[0]: sections}] if len(content) == 1 else sections, added


def run(
    client: ZohoClient,
    key: str,
    start: date,
    end: date,
    account_id: str = "",
    account_name: str = "",
    whole: bool = False,
) -> Table:
    """whole: the trial balance with all active accounts, also those without a balance."""
    report = REPORTS[key]
    if end < start:
        raise ApiError(t("Das Ende liegt vor dem Beginn"))
    span = t("Stand {}", show_date(end)) if report.as_of else t("{} bis {}", show_date(start), show_date(end))
    if report.shape == "account":
        return _account(client, report, start, end, account_id, account_name, span)
    if report.shape == "statement":
        return _statement(client, report, start, end, account_id, account_name, span)
    if report.shape == "party":
        return _party(client, report, start, end, account_id, account_name, span)
    if report.shape in ("payers", "payer"):
        return _payers(client, report, start, end, account_id, account_name, span)
    if report.shape == "months":
        return _by_month(client, report, start, end, span)
    params = {"from_date": start.isoformat(), "to_date": end.isoformat(), "filter_by": "TransactionDate.CustomDate"}
    if report.shape == "balance":
        # with filter_by Zoho adds up the movements since from_date, without it come the closing balances
        body = client.get(report.path, {k: v for k, v in params.items() if k != "filter_by"})
        notes = _compare(body, report, run(client, "balancesheet", start, end), end)
    else:
        body = client.get(report.path, params)
        notes = check_period(report, body, start, end)
    content, empty = _content(body), None
    if report.shape == "balance" and whole and content:
        accounts = client.pages("chartofaccounts", "chartofaccounts", {"filter_by": "AccountType.All"})
        content, empty = _with_empty(content, list(accounts))
    if report.shape == "sales" and content:
        # Zoho names the currency of the customer, but the amounts are in the one of the books
        sums = {k: sum(to_decimal(r.get(k)) or 0 for r in content) for k in ("count", "sales", "sales_with_tax")}
        content = [{**r, "code": client.company.currency} for r in [*content, {"customer_name": t("Summe"), **sums}]]
    if report.shape in ("flat", "sales"):
        table = Table(report.title, report.columns, [[row.get(c.key) for c in report.columns] for row in content])
        if report.shape == "sales" and content:
            table.groups = [*[1] * (len(content) - 1), 0]
    else:
        table = _tree(report.title, report.columns, content)
    if not table.rows:
        notes.append(t("Der Bericht ist leer."))
    table.notes, table.subtitle = notes, f"{client.company.name}, {span}"
    if empty is not None:
        table.checked = t("Mit allen aktiven Konten, davon ohne Saldo: {}", empty)
    return table


def months(start: date, end: date) -> list[tuple[date, date]]:
    """The period cut at the ends of its months."""
    out = []
    while start <= end:
        last = min(end, (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1))
        out.append((start, last))
        start = last + timedelta(days=1)
    return out


def _merge(into: list[dict], nodes: list[dict], column: str) -> None:
    """Lay the tree of one period over the common one. Zoho leaves out accounts without a booking in the period."""
    place = 0
    for node in nodes:
        name, code = _name(node), node.get("account_code") or ""
        who = node.get("account_id") or (name or node.get("total_label"), code)
        at = next((i for i, there in enumerate(into) if there["who"] == who), None)
        if at is None:  # it stands where this period has it, after the same neighbour
            at, label = place, node.get("total_label")
            new = {"who": who, "name": name, "account_code": code, "account_id": node.get("account_id")}
            into.insert(at, {**new, "total_label": label, "rows": []})
        place, there = at + 1, into[at]
        if (total := to_decimal(node.get("total"))) is not None:
            there[column] = there.get(column, 0) + total
        _merge(there["rows"], _children(node), column)


def _leaves(nodes: list[dict]) -> Iterator[dict]:
    for node in nodes:
        yield from _leaves(node["rows"]) if node["rows"] else (node,)


def _by_month(client: ZohoClient, report: Report, start: date, end: date, span: str) -> Table:
    """One report per month and one for the whole period, which has to be their sum."""
    parts = months(start, end)
    if len(parts) > MOST_MONTHS:
        raise ApiError(t("Das sind {} Monate, möglich sind höchstens {}", len(parts), MOST_MONTHS))

    def fetch(part: tuple[date, date]) -> tuple[list[dict], list[str]]:
        first, last = part
        params = {"from_date": first.isoformat(), "to_date": last.isoformat()}
        body = client.get(report.path, {**params, "filter_by": "TransactionDate.CustomDate"})
        return _content(body), check_period(report, body, first, last)

    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = list(pool.map(fetch, [(start, end), *parts]))
    keys, tree = [first.isoformat()[:7] for first, _ in parts], []
    for key, (content, _) in zip(("total", *keys), found, strict=True):
        _merge(tree, content, key)
    name, code, total = report.columns
    titles = [f"{t(MONTHS[first.month - 1])} {first:%y}" for first, _ in parts]
    columns = (name, code, *(Column(k, title, 14, "whole") for k, title in zip(keys, titles, strict=True)), total)
    table = _tree(report.title, columns, tree)
    table.subtitle = f"{client.company.name}, {span}"
    table.notes = list(dict.fromkeys(note for _, notes in found for note in notes))
    wrong = [
        n["name"] or n["total_label"]
        for n in _leaves(tree)
        if abs(sum(n.get(k, 0) for k in keys) - n.get("total", 0)) > CENT * len(keys)
    ]
    if not table.rows:
        table.notes.append(t("Der Bericht ist leer."))
    elif wrong:
        table.notes.append(
            t("Achtung: Die Monate ergeben zusammen nicht den ganzen Zeitraum, zum Beispiel bei {}.", wrong[0])
        )
    else:
        table.checked = t("Die Summe der Monate stimmt mit dem Bericht über den ganzen Zeitraum überein")
    return table


def _account(
    client: ZohoClient, report: Report, start: date, end: date, account_id: str, name: str, span: str
) -> Table:
    if not account_id:
        raise ApiError(t("Für das Kontoblatt bitte ein Konto wählen"))
    rows = list(
        client.pages(
            report.path,
            "transactions",
            {
                "account_id": account_id,
                "date_start": start.isoformat(),
                "date_end": end.isoformat(),
                "sort_column": "transaction_date",
                "sort_order": "A",
            },
        )
    )
    inside = [r for r in rows if start.isoformat() <= str(r.get("transaction_date"))[:10] <= end.isoformat()]
    inside.sort(key=lambda r: str(r.get("transaction_date")))
    table = Table(
        t("Kontoblatt {}", name).strip(), report.columns, [[r.get(c.key) for c in report.columns] for r in inside]
    )
    if len(inside) != len(rows):
        table.notes.append(t("{} Zeilen außerhalb des Zeitraums weggelassen.", len(rows) - len(inside)))
    if inside:
        sums = [sum((to_decimal(r.get(k)) or 0) for r in inside) for k in ("debit_amount", "credit_amount")]
        table.rows.append([None, "", "", "", t("Summe"), "", "", *sums])
        table.groups = [*[1] * len(inside), 0]
    else:
        table.notes.append(t("Keine Buchungen im Zeitraum."))
    table.subtitle = f"{client.company.name}, {span}"
    return table


def _statement(
    client: ZohoClient, report: Report, start: date, end: date, account_id: str, name: str, span: str
) -> Table:
    """A bank account with its running balance.

    Zoho names only the balance of today. So everything booked since the start is taken off it,
    also what came after the end, and the balance sheet of the day before has to agree.
    """
    if not account_id:
        raise ApiError(t("Für den Kontoauszug bitte ein Bankkonto wählen"))
    before, later = start - timedelta(days=1), max(end, date.today()) + timedelta(days=366)
    params = {
        "account_id": account_id,
        "filter_by": "Status.All",
        "date_start": start.isoformat(),
        "date_end": later.isoformat(),
        "sort_column": "date",
    }
    with ThreadPoolExecutor(3) as pool:
        accounts = pool.submit(lambda: list(client.pages("bankaccounts", "bankaccounts", {"filter_by": "Status.All"})))
        moves = pool.submit(lambda: list(client.pages(report.path, "banktransactions", params)))
        sheet = pool.submit(run, client, "balancesheet", before, before)
    account = next((a for a in accounts.result() if str(a.get("account_id")) == account_id), None)
    if account is None or (now := to_decimal(account.get("balance"))) is None:
        raise ApiError(t("Zoho nennt für {} keinen Kontostand", name or t("dieses Konto")))
    card, code = account.get("account_type") == "credit_card", str(account.get("currency_code") or "")

    since = [r for r in moves.result() if str(r.get("date"))[:10] >= start.isoformat()]
    since = [r for r in since if str(r.get("account_id") or account_id) == account_id]
    since.sort(key=lambda r: str(r.get("date")))
    booked = [(r, _signed(r)) for r in since if r.get("status") not in (*WAITING, "excluded")]
    # what is owed on a credit card is positive in Zoho
    balance = opening = (-now if card else now) - sum(value for _, value in booked)
    inside = [(r, value) for r, value in booked if value and str(r["date"])[:10] <= end.isoformat()]

    came = sum((value for _, value in inside if value > 0), Decimal(0))
    went = -sum((value for _, value in inside if value < 0), Decimal(0))
    lines = [{"date": start.isoformat(), "transaction_type": t("Anfangsbestand"), "saldo": opening}]
    for r, value in inside:
        balance += value
        who, text = r.get("payee"), r.get("description")
        words = {"who": who or text, "description": text if who else ""}
        lines.append({**r, **words, "in" if value > 0 else "out": abs(value), "saldo": balance})
    ends = {"in": came, "out": went, "saldo": balance}
    lines.append({"date": end.isoformat(), "transaction_type": t("Endbestand"), **ends})

    table = from_records(t("Kontoauszug {}", name).strip(), report.columns, lines)
    table.refs = [
        (SOURCES.get(str(r.get("transaction_type")), "banktransactions"), str(r["transaction_id"]))
        if r.get("transaction_id")
        else None
        for r in lines
    ]
    table.groups = [0, *[1] * len(inside), 0]
    table.subtitle = f"{client.company.name}, {span}, {code}"
    table.summary = t(
        "Anfangsbestand {} | Eingänge {} | Ausgänge {} | Endbestand {} {}",
        show_amount(opening),
        show_amount(came),
        show_amount(went),
        show_amount(balance),
        code,
    ) + (t(" | Minus heißt Schulden") if card else "")
    open_lines = [r for r in since if r.get("status") in WAITING]
    if account.get("uncategorized_transactions") and not open_lines:  # Status.All leaves them out
        wanted = {"account_id": account_id, "filter_by": "Status.Uncategorized"}
        open_lines = list(client.pages(report.path, "banktransactions", wanted))
    waiting = sum(start.isoformat() <= str(r["date"])[:10] <= end.isoformat() for r in open_lines)
    if waiting:
        what = t("1 Bankumsatz ist") if waiting == 1 else t("{} Bankumsätze sind", waiting)
        table.notes.append(t("Achtung: {} in Zoho noch nicht verbucht und in diesem Auszug nicht enthalten.", what))
    table.checked = f"{len(inside)} {t('Buchung') if len(inside) == 1 else t('Buchungen')}. "
    if code != client.company.currency:
        table.checked += t("Der Anfangsbestand lässt sich bei Fremdwährung nicht mit der Bilanz vergleichen")
        return table
    try:
        listing = sheet.result().rows
    except ApiError as e:
        table.notes.append(t("Der Anfangsbestand ist nicht geprüft, die Bilanz vom {} fehlt: {}", show_date(before), e))
        return table
    # accounts without a balance are not in the balance sheet
    listed = next((row[2] for row in listing if row[0] == account.get("account_name") and row[2]), 0)
    if abs(abs(listed) - abs(opening)) > CENT:
        table.notes.append(
            t(
                "Achtung: Der Auszug beginnt mit {}, die Bilanz vom {} nennt {}.",
                show_amount(opening),
                show_date(before),
                show_amount(listed),
            )
        )
    else:
        table.checked += t("Der Anfangsbestand stimmt mit der Bilanz vom {} überein", show_date(before))
    return table


def _write_offs(client: ZohoClient, invoices: dict[str, str]) -> list[dict]:
    """The write-offs of these invoices (id to number).

    Only the invoice names the amount in its own currency, and only the ledger of the account names the day.
    """
    accounts = client.pages("chartofaccounts", "chartofaccounts", {"filter_by": "AccountType.All"})
    ids = {number: key for key, number in invoices.items()}
    days: dict[str, str] = {}
    for account in [a for a in accounts if BAD_DEBT in str(a.get("account_name")).lower()]:
        for r in client.pages("chartofaccounts/transactions", "transactions", {"account_id": account["account_id"]}):
            # how a write-off names its invoice is not documented
            key = str(r.get("transaction_id"))
            if key not in invoices:
                key = ids.get(str(r.get("entry_number"))) or ids.get(str(r.get("reference_number")))
            if key:  # one that was cancelled and done again has several lines, the last one counts
                days[key] = max(days.get(key, ""), str(r.get("transaction_date"))[:10])
    with ThreadPoolExecutor(AT_ONCE) as pool:
        records = list(pool.map(lambda key: client.get(f"invoices/{key}").get("invoice") or {}, days))
    out = []
    for (key, day), record in zip(days.items(), records, strict=True):
        if amount := to_decimal(record.get("write_off_amount")):
            out.append(
                {
                    "date": day,
                    "transaction_type": "write_off",
                    "number": invoices[key],
                    "ref": ("invoices", key),
                    "paid": amount,
                }
            )
    return out


def _refunds(client: ZohoClient, side: Side, credits: dict[str, str], contact_id: str) -> list[dict]:
    """What of these credits (id to number) was paid out to the customer, or came back from the vendor."""
    module, refund = MODULES[side.credits], REFUNDS[side.credits]
    # the documentation calls this filter customer_id on both sides, so every row is looked at
    rows = client.pages(f"{module.path}/refunds", refund.shown, {"customer_id": contact_id})
    return [
        {
            "date": str(r.get("date"))[:10],
            "transaction_type": refund.wrapper,
            "number": credits[key],
            "ref": (side.credits, key),
            "text": ", ".join(str(w) for w in (r.get("reference_number"), r.get("description")) if w),
            "paid": -refund_amount(r),
        }
        for r in rows
        if (key := str(r.get(module.id_field))) in credits
    ]


def _party(client: ZohoClient, report: Report, start: date, end: date, contact_id: str, name: str, span: str) -> Table:
    """Everything between the company and one vendor or customer, with what is open after each booking.

    Zoho documents no call for it. The lists do not name write-offs, refunds and journals, so the result is
    held against the open amount of the contact. If something is missing, the refunds of credits and the
    write-offs are looked up, and what is left gets a line of its own.
    """
    if not contact_id:
        raise ApiError(t("Für die Kontoübersicht bitte einen Lieferanten oder Kunden wählen"))
    side = SIDES[report.key]
    by_id, by_name = f"{side.party}_id", f"{side.party}_name"

    def fetch(key: str) -> list[dict]:
        module = MODULES[key]
        # no filter for the vendor of a credit is documented; Zoho may ignore others, so every row is looked at
        params = {} if key == "vendorcredits" else {by_id: contact_id}
        rows = client.pages(module.path, module.list_key, {**module.params, **params})
        return [r for r in rows if (str(r[by_id]) == contact_id if r.get(by_id) else r.get(by_name) == name)]

    keys = [k for k in (side.bills, side.credits, side.payments, side.direct) if k]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        asked = pool.submit(client.get, f"contacts/{contact_id}")
        found = dict(zip(keys, pool.map(fetch, keys), strict=True))
    contact = asked.result().get("contact") or {}
    code, today = str(contact.get("currency_code") or client.company.currency), date.today().isoformat()

    lines, drafts, foreign = [], 0, 0
    for key in keys:
        module = MODULES[key]
        for r in found[key]:
            if r.get("status") in NOT_BOOKED:
                drafts += r["status"] == "draft"
                continue
            if key != side.direct and (r.get("currency_code") or code) != code:
                foreign += 1  # there is one balance, and it is in the currency of the contact
                continue
            amount = to_decimal(r.get("amount") if key == side.payments else r.get("total"))
            if amount is None:
                raise ApiError(t("Zoho nennt bei einer Buchung vom {} keinen Betrag", show_date(r.get("date"))))
            line = {
                "date": str(r.get("date"))[:10],
                "transaction_type": KINDS[key],
                "number": r.get(module.name_field) if key != side.direct else r.get("reference_number"),
                "ref": (key, str(r[module.id_field])),
                "text": r.get("reference_number"),
            }
            if key == side.bills:
                left = to_decimal(r.get("balance")) or 0
                line |= {"billed": amount, "open": left or None, "due": r.get("due_date") if left else None}
            elif key == side.direct:
                other = str(r.get("currency_code") or code)
                words = (r.get("account_name"), r.get("description"))
                line |= {"direct": amount, "currency": other, "code": other if other != code else ""}
                line["text"] = ", ".join(str(w) for w in words if w)
            else:
                line["paid"] = amount
                if key == side.payments:
                    numbers = r.get("bill_numbers") or r.get("invoice_numbers")
                    line["text"] = ", ".join(str(w) for w in (numbers, r.get("reference_number")) if w)
            lines.append(line)

    def change(some: list[dict]) -> Decimal:
        return sum((r.get("billed", 0) - r.get("paid", 0) for r in some), Decimal(0))

    first, last = start.isoformat(), end.isoformat()
    begin = to_decimal(contact.get("opening_balance_amount")) or Decimal(0)
    owed = to_decimal(contact.get(f"outstanding_{side.owed}_amount"))
    unused = to_decimal(contact.get(f"unused_credits_{side.owed}_amount")) or 0
    rest = None if owed is None else owed - unused - begin - change(lines)
    credits = {r["ref"][1]: str(r["number"]) for r in lines if r["ref"][0] == side.credits}
    if credits and rest is not None and abs(rest) > CENT:
        try:
            refunds = _refunds(client, side, credits, contact_id)
        except ApiError:  # then the line for what is missing says so
            refunds = []
        lines += refunds
        rest -= change(refunds)
    if side.write_offs and rest is not None and abs(rest) > CENT:
        written_off = _write_offs(client, {r["ref"][1]: str(r["number"]) for r in lines if "billed" in r})
        lines += written_off
        rest -= change(written_off)
    lines.sort(key=lambda r: r["date"])  # on the same day bills stay before payments
    opening = balance = begin + change([r for r in lines if r["date"] < first])
    inside = [r for r in lines if first <= r["date"] <= last]
    for r in inside:
        balance += change([r])
        if "direct" not in r:
            r["saldo"] = balance

    notes, checked = [], ""
    if foreign:
        notes.append(t("Achtung: Belege in anderer Währung als {} fehlen in dieser Übersicht: {}.", code, foreign))
    if rest is None:
        notes.append(t("Achtung: Zoho nennt den offenen Betrag nicht, der Saldo ist nicht geprüft."))
    elif abs(rest) <= CENT:
        checked = t("Der Saldo stimmt mit dem offenen Betrag in Zoho überein")
    elif last < today:
        notes.append(
            t(
                "Achtung: Bis heute fehlen hier {} {} aus Ausbuchungen, Erstattungen, Abzügen oder Journalen. "
                "Zoho nennt sie nicht einzeln, der Saldo kann deshalb abweichen.",
                show_amount(rest),
                code,
            )
        )
    else:
        balance += rest
        words = t("Ausbuchungen, Erstattungen, Abzüge oder Journale")
        inside.append({"transaction_type": t("Ohne Datum"), "saldo": balance, "text": words})
        notes.append(
            t(
                "Achtung: {} {} nennt Zoho nicht einzeln, siehe die Zeile ohne Datum. Die Salden davor enthalten "
                "sie nicht.",
                show_amount(rest),
                code,
            )
        )

    billed, paid = (sum((r.get(k, 0) for r in inside), Decimal(0)) for k in ("billed", "paid"))
    direct: dict[str, Decimal] = {}
    for r in inside:
        if "direct" in r:
            direct[r["currency"]] = direct.get(r["currency"], 0) + r["direct"]
    late = sum((r["open"] for r in lines if r.get("open") and str(r["due"] or today) < today), Decimal(0))
    ends = {"billed": billed, "paid": paid, "saldo": balance, "direct": direct.get(code)}
    lines = [
        {"date": first, "transaction_type": t("Anfangsbestand"), "saldo": opening},
        *inside,
        {"date": last, "transaction_type": t("Endbestand"), **ends},
    ]
    table = from_records(f"{report.title} {name}".strip(), report.columns, lines)
    table.refs, table.groups = [r.get("ref") for r in lines], [0, *[1] * len(inside), 0]
    table.subtitle, table.notes, table.checked = f"{client.company.name}, {span}, {code}", notes, checked
    if drafts:
        table.checked = ". ".join(w for w in (checked, t("Entwürfe nicht enthalten: {}", drafts)) if w)
    parts = [t("Offen {} {}", show_amount(balance), code)]
    if late and last >= today:  # Zoho only knows what is open today
        parts.append(t("davon überfällig {}", show_amount(late)))
    parts.append(t("Rechnungen {}", show_amount(billed)))
    for title, kinds in (
        (t("Zahlungen {}"), (KINDS[side.payments],)),
        (t("Gutschriften {}"), (KINDS[side.credits],)),
        (t("Erstattungen {}"), (REFUNDS[side.credits].wrapper,)),
        (t("Ausbuchungen {}"), ("write_off",)),
    ):
        some = [r["paid"] for r in inside if r["transaction_type"] in kinds]
        if some:
            parts.append(title.format(show_amount(abs(sum(some)))))
    if direct:
        parts.append(t("Direkt bezahlt {}", "  ".join(f"{show_amount(v)} {k}" for k, v in sorted(direct.items()))))
    if min(r.get("saldo", 0) for r in lines) < 0:
        parts.append(t("Minus heißt Guthaben"))
    table.summary = " | ".join(parts)
    return table


def _day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _payers(client: ZohoClient, report: Report, start: date, end: date, contact_id: str, name: str, span: str) -> Table:
    """How long customers take to pay: a line for each of them, or for each invoice of one.

    An invoice belongs to the day of its last payment. Zoho has no filter for that day, so all invoices are
    loaded. What is open is as of today and stays out of the averages.
    """
    one = report.shape == "payer"
    if one and not contact_id:
        raise ApiError(t("Bitte einen Kunden wählen"))
    module, today = MODULES["invoices"], date.today()
    rows = client.pages(module.path, module.list_key, {**module.params, **({"customer_id": contact_id} if one else {})})
    rows = [r for r in rows if not one or str(r.get("customer_id")) == contact_id]
    paid = [r for r in rows if r.get("status") == "paid"]
    if paid and not any("last_payment_date" in r for r in paid):
        raise ApiError(t("Zoho nennt in der Liste der Rechnungen keinen Zahlungstag"))

    lines, unknown = [], 0
    for r in rows:
        issued, due, day = (_day(r.get(k)) for k in ("date", "due_date", "last_payment_date"))
        line = {
            "id": str(r.get("customer_id")),
            "name": r.get("customer_name"),
            "code": str(r.get("currency_code") or client.company.currency),
            "number": r.get("invoice_number"),
            "date": r.get("date"),
            "due": r.get("due_date"),
            "status": r.get("status"),
            "total": to_decimal(r.get("total")),
            "ref": ("invoices", str(r[module.id_field])),
        }
        if r.get("status") == "paid":
            if not day or not issued:
                unknown += 1
                continue
            if not start <= day <= end:
                continue
            line |= {"paid": day.isoformat(), "days": (day - issued).days, "late": (day - (due or issued)).days}
        elif unpaid(r):
            late = (today - (due or today)).days
            line |= {"open": to_decimal(r["balance"]), "late": late if late > 0 else None}
        else:
            continue
        lines.append(line)
    lines.sort(key=lambda r: str(r["date"]))

    if one:
        out = lines
        title = f"{report.title} {name}".strip()
    else:
        groups: dict[tuple[str, str], list[dict]] = {}
        for line in lines:  # amounts of two currencies cannot be added
            groups.setdefault((line["id"], line["code"]), []).append(line)
        out = [
            {"name": some[-1]["name"], "code": code, "ref": ("customers", key), **_habit(some)}
            for (key, code), some in groups.items()
        ]
        out.sort(key=lambda r: ("late" not in r, -r.get("late", 0), str(r["name"]).casefold()))
        title = report.title
    table = from_records(title, report.columns, out)
    table.refs = [r["ref"] for r in out]
    table.subtitle = f"{client.company.name}, {span}"
    if unknown:
        words = t(
            "Achtung: Bei bezahlten Rechnungen fehlt der Zahlungstag, sie sind hier nicht enthalten: {}.", unknown
        )
        table.notes.append(words)
    table.checked = t("Bezahlt vom {} bis {}, offen Stand heute", show_date(start), show_date(end))

    whole = _habit(lines)
    parts = [_paid_words(whole)]
    for key, words in (("open", t("Offen {}")), ("overdue", t("davon überfällig {}"))):
        sums: dict[str, Decimal] = {}
        for line in lines:
            if "open" in line and (key == "open" or line["late"]):
                sums[line["code"]] = sums.get(line["code"], 0) + line["open"]
        if sums:
            parts.append(words.format("  ".join(f"{show_amount(v)} {k}" for k, v in sorted(sums.items()))))
    table.summary = " | ".join(parts)
    return table


def _habit(lines: list[dict]) -> dict:
    """What the invoices of one customer add up to. The averages need at least one that was paid."""

    def mean(values: list[int]) -> Decimal:
        return round_half_up(Decimal(sum(values)) / len(values), 1)

    owing = [r for r in lines if "open" in r]
    late = [r["late"] for r in sorted((r for r in lines if "paid" in r), key=lambda r: r["paid"])]
    out = {
        "count": len(late),
        "open": sum(r["open"] for r in owing) or None,
        "overdue": sum(r["open"] for r in owing if r["late"]) or None,
    }
    if late:
        out |= {
            "days": mean([r["days"] for r in lines if "paid" in r]),
            "late": mean(late),
            "most": max(late),
            "in_time": mean([100 * (days <= 0) for days in late]),
        }
    if len(late) > 3:  # shows whether it is getting better or worse
        out["last"] = mean(late[-3:])
    return out


def _paid_words(habit: dict) -> str:
    if not habit["count"]:
        return t("Im Zeitraum wurde keine Rechnung bezahlt")
    days = int(round_half_up(habit["late"], 0))
    if not days:
        when = t("am Tag der Fälligkeit")
    elif days > 0:
        when = t("1 Tag nach Fälligkeit") if days == 1 else t("{} Tage nach Fälligkeit", days)
    else:
        when = t("1 Tag vor Fälligkeit") if days == -1 else t("{} Tage vor Fälligkeit", -days)
    number = t("1 Rechnung bezahlt") if habit["count"] == 1 else t("{} Rechnungen bezahlt", habit["count"])
    share = show_amount(round_half_up(habit["in_time"], 0), 0)
    return t("{}, im Schnitt {}, {} % pünktlich", number, when, share)


def _signed(row: dict) -> Decimal:
    """What a movement does to its account: in is debit, out is credit."""
    amount, side = to_decimal(row.get("amount")), row.get("debit_or_credit")
    if amount is None or side not in ("debit", "credit"):
        raise ApiError(
            t("Zoho nennt bei einer Buchung vom {} keinen Betrag oder keine Seite", show_date(row.get("date")))
        )
    return amount if side == "debit" else -amount
