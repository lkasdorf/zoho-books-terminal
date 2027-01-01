"""One open company: client, gate, lists and log, wired together."""

from __future__ import annotations

import shutil
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

from .ahead import Ahead
from .api import ApiError, ZohoClient
from .config import LOCKED, WRITE, Company, ConfigError, Settings
from .forms import MOVES, target_of
from .i18n import t
from .journal import BookingLog
from .masters import Masters, TodaysRates, asset_type
from .modules import Module, parts_of
from .secrets import read_credentials
from .token import TokenSource
from .values import dig, is_void
from .writes import Gate, booked_record


class Locked(ConfigError):
    """The company is not released on this machine."""


@dataclass
class Session:
    company: Company
    client: ZohoClient
    gate: Gate
    masters: Masters
    settings: Settings
    demo: bool = False
    level: str = LOCKED
    ahead: Ahead | None = None  # what was fetched before the company was chosen
    loading: threading.Lock = field(default_factory=threading.Lock)  # chart and work take turns, Zoho allows five calls

    @property
    def receipts(self) -> str:
        """The folder in which the search for a receipt starts."""
        return self.settings.receipts(self.company.key)


class LateTokens:
    """A TokenSource made at the first request. Reading the login may take seconds, the menu need not wait for it."""

    def __init__(self, company: Company, path: Path):
        self._company, self._path = company, path
        self._source: TokenSource | None = None
        self._lock = threading.Lock()

    def _ready(self) -> TokenSource:
        with self._lock:
            if self._source is None:
                self._source = TokenSource(read_credentials(self._company), self._path, self._company.accounts)
            return self._source

    def current(self) -> str:
        return self._ready().current()

    def renew(self, stale: str) -> str:
        return self._ready().renew(stale)

    def state(self) -> dict:
        return self._ready().state()


def open_company(key: str, settings: Settings) -> Session:
    """Open the real books. Without a release nothing is asked, neither the login nor Zoho.

    With one, the login is read at the first request to Zoho.
    """
    company, level = settings.companies[key], settings.level(key)
    if level == LOCKED:
        raise Locked(
            t("{} ist auf diesem Rechner gesperrt. Freigabe: zoho-terminal freigabe {} lesen", company.name, key)
        )
    client = ZohoClient(company, LateTokens(company, settings.token_path), company.api)
    return Session(
        company,
        client,
        Gate(client, BookingLog(settings.log_path), lambda: level, lambda: settings.word(company)),
        Masters(client),
        settings,
        level=level,
    )


@dataclass
class DemoWorld:
    """The rebuilt Zoho with its own token cache, log and export folder."""

    server: object = None
    folder: Path | None = None
    own: bool = field(default=False, init=False)
    settings: Settings = field(init=False)  # of this run, they are never saved

    def __post_init__(self) -> None:
        if self.folder is None:
            self.folder, self.own = Path(tempfile.mkdtemp(prefix="zoho-terminal-demo-")), True
        self.settings = Settings({}, str(self.folder / "export"), str(self.folder / "protokoll"), self.companies)
        if self.server is None:
            from .demo.server import FakeZoho

            self.server = FakeZoho().start()

    @property
    def companies(self) -> dict[str, Company]:
        from .demo.server import COMPANIES

        return COMPANIES

    def open(self, key: str, level: str = WRITE) -> Session:
        from .demo.server import COMPANIES, CREDENTIALS

        company, url, settings = COMPANIES[key], self.server.url, self.settings
        tokens = TokenSource(CREDENTIALS[key], self.folder / "token.json", url)
        client = ZohoClient(company, tokens, url, pause=0)
        settings.access[key] = level
        return Session(
            company,
            client,
            Gate(client, BookingLog(settings.log_path), lambda: level, lambda: settings.word(company)),
            Masters(client),
            settings,
            demo=True,
            level=level,
        )

    def close(self) -> None:
        self.server.stop()
        exported = any((self.folder / "export").glob("*"))
        if self.own and not exported:  # keep what the person may still want to look at
            shutil.rmtree(self.folder, ignore_errors=True)


# --- reading lists -----------------------------------------------------------------


@dataclass
class Query:
    """What a list shows."""

    filter_index: int = 0
    text: str = ""
    start: str = ""
    end: str = ""
    sort: str = ""
    descending: bool = False


@dataclass
class Listing:
    rows: list[dict]
    more: bool
    dropped: int = 0  # rows Zoho sent although they do not fit
    page: int = 1
    reach: str = ""  # last day of the page: what Zoho sends next is not on this side of it
    parts: tuple[Listing, ...] = ()  # joined lists: where each of them stands, with the rows that still wait


def load_page(session: Session, module: Module, query: Query, number: int = 1) -> Listing:
    """One page of a list. Everything asked for is checked again on the rows that come back."""
    params = dict(module.params)
    if module.filters:
        params.update(module.filters[query.filter_index][1])
    chosen = params.get("filter_by", "")
    dated = bool(module.dates and (query.start or query.end))
    if dated:
        params.update(date_start=query.start, date_end=query.end)
        if module.dates_exclude_filter:
            params.pop("filter_by", None)  # together Zoho ignores the dates
    if query.text and module.search:
        params[module.search] = query.text
    column = query.sort or module.order[0]
    if column:
        params["sort_column"] = column
        params["sort_order"] = ("D" if query.descending else "A") if query.sort else module.order[1]
    rows, more = session.client.page(module.path, module.list_key, params, module.product, number)
    kept = [r for r in rows if _fits(module, query, r)]
    if dated and module.dates_exclude_filter and chosen not in ("", "Status.All"):
        kept = [r for r in kept if str(r.get("status") or "").lower() == chosen[7:].lower()]
    if module.party:
        for row in kept:  # Zoho books a payment in the currency of its contact and leaves it out of the list
            if not row.get("currency_code"):
                row["currency_code"] = session.masters.contact_currency(row.get(module.party))
    if module.key == "currencies":
        kept = TodaysRates(session.client).fill(kept)
    days = [day for r in rows if (day := _day(module, r))]
    reach = (min if _newest_first(module, query) else max)(days, default="")
    return Listing(kept, more, len(rows) - len(kept), number, reach)


def load_next(session: Session, module: Module, query: Query, before: Listing | None = None) -> Listing:
    """The rows after those of `before`, also of a joined list."""
    if not module.parts and not module.whole:
        number = before.page + 1 if before else 1
        return replace(load_page(session, module, query, number), page=number)
    if module.whole:
        return _load_whole(session, module, query)

    def step(part: Module, stand: Listing | None) -> Listing:
        if stand and (stand.rows or not stand.more):
            return replace(stand, dropped=0)
        return load_next(session, part, query, stand)

    stands = before.parts if before else (None,) * len(module.parts)
    with ThreadPoolExecutor(len(stands)) as pool:
        loaded = list(pool.map(step, parts_of(module), stands))

    # A row may only be shown when no list can still send one that belongs before it.
    down = _newest_first(module, query)
    edge = (max if down else min)((s.reach for s in loaded if s.more), default="")

    def ready(row: dict) -> bool:
        day = _day(module, row)
        return not edge or not day or (day >= edge if down else day <= edge)

    rows = [row for s in loaded for row in s.rows if ready(row)]
    rows.sort(key=lambda row: _day(module, row), reverse=down)
    parts = tuple(replace(s, rows=[row for row in s.rows if not ready(row)]) for s in loaded)
    return Listing(rows, any(s.more for s in loaded), sum(s.dropped for s in loaded), parts=parts)


def load_rest(session: Session, module: Module, query: Query, before: Listing | None = None) -> Listing:
    """All rows after those of `before`, in one piece."""
    rows, dropped = [], 0
    while before is None or before.more:
        before = load_next(session, module, query, before)
        rows, dropped = rows + before.rows, dropped + before.dropped
    return replace(before, rows=rows, dropped=dropped)


def _load_whole(session: Session, module: Module, query: Query) -> Listing:
    """All rows of all parts. What is left out is decided here, so that nothing depends on a filter of Zoho."""
    column = query.sort or module.order[0]

    def sort(rows: list[dict]) -> None:
        rows.sort(key=lambda row: str(dig(row, column) or "").casefold(), reverse=_newest_first(module, query))

    if module.key == "banklines":
        found = bank_lines(session.client, module.filters[query.filter_index][1]["filter_by"])
        rows = [row for row in found.rows if _fits(module, query, row)]
        sort(rows)
        return replace(found, rows=rows)
    chosen = module.filters[query.filter_index][1].get("part") if module.filters else None
    parts = [part for part in parts_of(module) if chosen in (None, part.key)]

    def fetch(part: Module) -> list[dict]:
        # oldest first: a record that comes in meanwhile moves no other to the next page
        params = {**part.params, "sort_column": part.dates, "sort_order": "A"}
        if part.dates == module.dates:
            params.update(date_start=query.start, date_end=query.end)
        return list(session.client.pages(part.path, part.list_key, params, part.product))

    with ThreadPoolExecutor(len(parts)) as pool:
        rows = [row for found in pool.map(fetch, parts) for row in found if _fits(module, query, row)]
    sort(rows)
    return Listing(rows, False)


BOOKED_LINES = ("categorized", "matched", "manually_added")


def bank_lines(client: ZohoClient, wanted: str) -> Listing:
    """The lines of every bank account with this status. Without an account Zoho may leave some out."""
    accounts = client.pages("bankaccounts", "bankaccounts", {"filter_by": "Status.All"})
    if wanted == "Status.Uncategorized":  # their number stands in the account
        accounts = [a for a in accounts if a.get("uncategorized_transactions") != 0]

    def ask(account: dict, status: str) -> list[dict]:
        params = {"filter_by": status, "sort_column": "date", "sort_order": "A", "account_id": account["account_id"]}
        return list(client.pages("banktransactions", "banktransactions", params))

    def fetch(account: dict) -> list[dict]:
        about = {key: account.get(key) for key in ("account_id", "account_name", "currency_id", "currency_code")}
        rows = [{**about, **row} for row in ask(account, wanted)]
        if wanted == "Status.Excluded":
            # Zoho gives them another status than it is asked for, so the list of the open ones decides
            odd = [r for r in rows if str(r.get("status") or "").lower() not in ("excluded", *BOOKED_LINES)]
            waiting = {r["transaction_id"] for r in ask(account, "Status.Uncategorized")} if odd else set()
            for row in odd:
                if row["transaction_id"] not in waiting:
                    row["status"] = "excluded"
        return rows

    with ThreadPoolExecutor(4) as pool:  # Zoho allows five calls at once
        found = [row for rows in pool.map(fetch, accounts) for row in rows]
    rows = [r for r in found if str(r.get("status") or "").lower() == wanted.removeprefix("Status.").lower()]
    sides = {"debit": "in", "credit": "out"}
    rows = [{**r, sides.get(r.get("debit_or_credit"), "in"): r.get("amount")} for r in rows]
    return Listing(rows, False, len(found) - len(rows))


def _day(module: Module, row: dict) -> str:
    return str(row.get(module.dates) or "")[:10] if module.dates else ""


def _newest_first(module: Module, query: Query) -> bool:
    return query.descending if query.sort else module.order[1] == "D"


# Asked for the one word, Zoho answers with the other.
CALLED = {"unapplied": "unreported"}


def _fits(module: Module, query: Query, row: dict) -> bool:
    if module.where and not module.where(row):
        return False
    if module.dates and (query.start or query.end):
        day = str(row.get(module.dates) or "")[:10]
        if day and not (query.start or "") <= day <= (query.end or "9999"):
            return False
    # the recurring bills have no filter_by, only this; an advance has a second status for what became of it
    wanted = module.filters[query.filter_index][1].get("status") if module.filters else None
    said = [str(row[key]).lower() for key in ("status", "advance_status") if row.get(key)]
    if wanted and said and not {wanted, CALLED.get(wanted)} & set(said):
        return False
    if wanted in CALLED and is_void(row):  # the second status of a void advance stays what it was
        return False
    if query.text and not module.search:
        needle = query.text.casefold()
        return any(needle in str(dig(row, c.key) or "").casefold() for c in module.columns)
    return True


def load_record(session: Session, module: Module, row: dict) -> dict:
    if not module.detail:
        return asset_type(session.client, row) if module.key == "assettypes" else row
    try:
        body = session.client.get(module.record_path().format(id=row[module.id_field]), product=module.product)
    except ApiError as exc:
        # an expense, a payment or a refund: in this list, but unknown here by its number (1045 or 1002, depending)
        if module.key == "banktransactions" and row.get("transaction_type") not in MOVES:
            if str(exc.code) in ("1002", "1045"):
                return row
        raise
    record = booked_record(body, target_of(module))
    if not record:
        return row
    # some records lack what the list row has
    return {**{k: v for k, v in row.items() if k not in record}, **record}
