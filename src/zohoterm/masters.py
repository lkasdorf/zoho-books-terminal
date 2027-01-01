"""The lists a form chooses from: accounts, contacts, taxes, open bills and so on."""

from __future__ import annotations

import re
import threading
import unicodedata
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date

from .api import ApiError, QuotaReached, ZohoClient
from .i18n import t
from .values import InputError, show, show_amount, show_date, show_percent, to_decimal, unpaid

# accounts money can come from or go to
BANK_TYPES = ("bank", "cash", "credit_card", "payment_clearing")  # what Zoho lists under its bank accounts
MONEY_TYPES = {
    "cash",
    "bank",
    "credit_card",
    "payment_clearing",
    "other_current_asset",
    "other_current_liability",
    "long_term_liability",
    "equity",
    "loan",
    "other_liability",
}
# where other money in comes from, by the kind of the booking; a deposit can come from any account
SOURCE_TYPES = {
    "other_income": ("income", "other_income"),
    "interest_income": ("income", "other_income"),
    "owner_contribution": ("equity",),
    "expense_refund": ("expense", "cost_of_goods_sold", "other_expense"),
}

# what the documentation allows for the depreciation of an asset, and where its sale can leave a gain or a loss
COST_TYPES = ("expense", "other_expense")
RESULT_TYPES = ("other_income", "income", "other_expense", "expense")
SHORT_LISTS = (
    "source_accounts",
    "parent_accounts",
    "asset_accounts",
    "cost_accounts",
    "result_accounts",
)  # a help, Zoho decides

# reports, advances and trips of Zoho Expense that are still, or again, in the hands of the person
OPEN_REPORTS = ("draft", "recalled", "rejected")
TRIP_OVER = ("closed", "cancelled", "rejected")
IN_A_REPORT = (
    "applied",
    "reported",
)  # what an advance says once it is in a report: as documented, and as on the web page


@dataclass(frozen=True)
class Choice:
    id: str
    label: str
    data: dict = field(default_factory=dict, compare=False, repr=False)


def fold(text) -> str:
    """Lower case without accents, for searching."""
    plain = unicodedata.normalize("NFKD", str(text or "").casefold())
    return "".join(ch for ch in plain if not unicodedata.combining(ch))


def label_words(label) -> list[str]:
    """The words of a field name: "TIN No" gives tin and no."""
    return re.findall(r"[a-z0-9]+", fold(label))


# custom fields of a contact, found in Zoho by the words of their label
OWN_FIELDS = {"tin": "TIN", "vrn": "VRN", "tax_number": "Tax Number"}


def own_name(label) -> str | None:
    """Which of OWN_FIELDS a custom field is. The first fits, so none of them is ever two at once."""
    words = set(label_words(label))
    return next((name for name in OWN_FIELDS if words.issuperset(name.split("_"))), None)


def tax_active(tax: dict) -> bool:
    return str(tax.get("status") or "active").lower() == "active"


def report_label(report: dict) -> str:
    """A report in one line. That it is a draft goes without saying."""
    label = t(
        "{} {} ({} bis {}, {})",
        report.get("report_number"),
        report.get("report_name") or "",
        show_date(report.get("start_date")),
        show_date(report.get("end_date")),
        report.get("submitter_name") or t("ohne Namen"),
    )
    return label if report.get("status") == "draft" else f"{label}, {show(report.get('status'), 'status')}"


def expense_label(expense: dict, whose: bool = False) -> str:
    """An expense in one line."""
    worth = f"{show_amount(expense.get('total'))} {expense.get('currency_code') or ''}".strip()
    words = [show_date(expense.get("date")), expense.get("merchant_name") or expense.get("category_name"), worth]
    words += [expense.get("reference_number"), expense.get("created_by_name") if whose else ""]
    return ", ".join(str(word) for word in words if word)


def advance_label(advance: dict) -> str:
    """An advance in one line."""
    worth = f"{show_amount(advance.get('amount'))} {advance.get('currency_code') or ''}".strip()
    words = (show_date(advance.get("date")), advance.get("user_name"), worth, advance.get("reference_number"))
    return ", ".join(str(word) for word in (*words, advance.get("trip_number")) if word)


def advance_fits(advance: dict, report: dict) -> bool:
    """What Zoho's web page offers for a report: advances of the same person in the same currency."""
    name = report.get("submitter_name")
    whose = advance.get("user_name") or name
    return advance.get("currency_code") == report.get("currency_code") and (not name or whose == name)


def trip_label(trip: dict) -> str:
    """A trip in one line. Without a part of it that has a date it has none itself."""
    words = f"{trip.get('trip_number') or ''} {trip.get('trip_name') or ''}".strip()
    days = [show_date(trip.get(key)) for key in ("start_date", "end_date")]
    return t("{} ({} bis {})", words, *days) if all(days) else words


# --- exchange rates ---


def rate_path(currency: dict) -> str:
    return f"settings/currencies/{currency['currency_id']}/exchangerates"


def rates_of(client: ZohoClient, currency: dict) -> list[dict]:
    """The newest first. If Zoho fetches the rates by itself, there is only the one of today, without a day."""
    try:
        rows = list(client.pages(rate_path(currency), "exchange_rates"))
    except ApiError as exc:
        if str(exc.code) != "1002":
            raise
        rows = []  # Zoho says that the list does not exist, not that it is empty
    return sorted(rows, key=lambda row: day_of(row) or "9999", reverse=True)


def day_of(row: dict) -> str:
    return str(row.get("effective_date") or "")[:10]


def in_force(rows: list[dict], day: date) -> dict | None:
    """The rate that counts on this day."""
    return next((row for row in rows if day_of(row) <= day.isoformat()), None)


def asset_type(client: ZohoClient, row: dict) -> dict:
    """A type of assets with all it says. The list of Zoho names neither how long nor how often it writes down.

    The request is the one of the web page and not documented. If Zoho refuses it, the row is all there is.
    """
    if "total_life" in row:
        return row
    try:
        body = client.get("fixedassettypes/editpage", {"fixed_asset_type_id": str(row["fixed_asset_type_id"])})
    except ApiError as exc:
        if isinstance(exc, QuotaReached) or exc.status in (0, 429) or exc.status >= 500:
            raise
        return row
    found = body.get("fixed_asset_type")
    return {**row, **found} if isinstance(found, dict) else row


class TodaysRates:
    """What the currencies are worth today, each of them asked once.

    Where Zoho fetches the rates by itself, its list of currencies does not tell: it says 0, or a rate that somebody
    has entered all the same.
    """

    def __init__(self, client: ZohoClient):
        self.client = client
        self.clear()

    def clear(self) -> None:
        self.fetched: bool | None = None  # by Zoho, a setting of the company
        self.known: dict[str, dict] = {}  # by currency

    def fill(self, rows: Iterable[dict]) -> list[dict]:
        """The list of currencies with the rates that count today."""
        rows = list(rows)
        foreign = [row for row in rows if not row.get("is_base_currency")]
        if foreign and self.fetched is None:
            self.fetched = self._ask_setting(foreign[0])
        silent = [row for row in foreign if self.fetched or not to_decimal(row.get("exchange_rate"))]
        if unasked := [row for row in silent if str(row["currency_id"]) not in self.known]:
            with ThreadPoolExecutor(4) as pool:
                found = list(pool.map(self._ask_rate, unasked))
            self.known |= {str(row["currency_id"]): rate for row, rate in zip(unasked, found, strict=True) if rate}

        def told(row: dict) -> dict:
            rate = self.known.get(str(row["currency_id"])) or {}
            return {**row, "exchange_rate": rate.get("rate"), "effective_date": rate.get("effective_date")}

        return [told(row) if row in silent or not to_decimal(row.get("exchange_rate")) else row for row in rows]

    def _ask_setting(self, currency: dict) -> bool | None:
        """Only the record of a currency names it."""
        if "auto_exchange_rate_enabled" in currency:
            return bool(currency["auto_exchange_rate_enabled"])
        try:
            record = self.client.get(f"settings/currencies/{currency['currency_id']}").get("currency") or {}
        except ApiError:
            return None
        return bool(record.get("auto_exchange_rate_enabled"))

    def _ask_rate(self, currency: dict) -> dict:
        try:
            return in_force(rates_of(self.client, currency), date.today()) or {}
        except ApiError:
            return {}  # the currency is still worth showing, and the forms ask for a rate


class Masters:
    """Loads each list once per session; reload() forgets them."""

    def __init__(self, client: ZohoClient):
        self.client = client
        self._cache: dict[str, list[Choice]] = {}
        self._rates = TodaysRates(client)
        self._lock = threading.RLock()

    def reload(self, kind: str = "") -> None:
        """After a booking all lists are forgotten, but not the exchange rates: no document changes them."""
        with self._lock:
            if kind:
                self._cache.pop(kind, None)
            else:
                self._cache.clear()
            if kind == "currencies":
                self._rates.clear()

    def choices(self, kind: str, values: dict | None = None) -> list[Choice]:
        """The choices for a lookup. Lists that depend on the form (open bills) are never kept."""
        if kind in ("open_bills", "open_invoices"):
            return self._open(kind, values or {})
        if kind == "open_expenses":
            return self._open_expenses()
        if kind == "open_advances":
            return self._open_advances((values or {}).get("_report"))
        if kind == "source_accounts":
            rows, types = self.choices("sales_accounts"), SOURCE_TYPES.get((values or {}).get("kind"), ())
            return [c for c in rows if c.data.get("account_type") in types] or rows
        if kind == "parent_accounts":
            own = (values or {}).get("account_type")
            return [c for c in self.choices("accounts") if c.data.get("account_type") == own]
        if kind == "bought_items":  # an item that does not say what it is for stays in
            return [c for c in self.choices("items") if c.data.get("item_type") != "sales"]
        with self._lock:
            if kind not in self._cache:
                self._cache[kind] = getattr(self, f"_load_{kind}")()
            rows = self._cache[kind]
        who = (values or {}).get("customer")
        if kind == "projects" and isinstance(who, Choice):
            return [c for c in rows if str(c.data.get("customer_id")) == who.id]
        return rows

    def find(self, kind: str, text: str, values: dict | None = None) -> Choice:
        """The one choice a typed text means: id, whole label, account code or a unique beginning or part."""
        rows, needle = self.choices(kind, values), fold(text.strip())
        exact = [c for c in rows if needle in (fold(c.id), fold(c.label), fold(c.data.get("account_code")))]
        starts = [c for c in rows if fold(c.label).startswith(needle)]
        parts = [c for c in rows if needle in fold(c.label)]
        for hits in (exact, starts, parts):
            if len(hits) == 1:
                return hits[0]
            if hits:
                raise InputError(t("'{}' ist nicht eindeutig ({} Treffer), F4 zeigt die Auswahl", text, len(hits)))
        if kind in SHORT_LISTS:
            return self.find("accounts", text)
        raise InputError(t("'{}' nicht gefunden, F4 zeigt die Auswahl", text))

    def account_of(self, number: str, code: str, name: str) -> Choice:
        """The account behind a line of a report. Only what is named exactly: a part of a name may be another one."""
        if number:
            return self.by_id("accounts", number, name)
        rows = self.choices("accounts")
        hits = [c for c in rows if (str(c.data.get("account_code") or "") == code if code else c.label == name)]
        if len(hits) != 1:
            raise InputError(t("Zu {} gibt es kein Kontoblatt", name))
        return hits[0]

    def by_id(self, kind: str, record_id, label: str = "", values: dict | None = None) -> Choice | None:
        """The choice with this id. An id that is not in the list keeps its label, so nothing gets lost."""
        if not record_id:
            return None
        for choice in self.choices(kind, values):
            if choice.id == str(record_id):
                return choice
        return Choice(str(record_id), label or str(record_id))

    # --- the lists ---

    def _rows(self, path: str, key: str, params: dict | None = None, product: str = "books") -> list[dict]:
        return list(self.client.pages(path, key, params, product))

    def _load_accounts(self) -> list[Choice]:
        rows = self._rows("chartofaccounts", "chartofaccounts", {"filter_by": "AccountType.All"})
        found = [
            Choice(str(r["account_id"]), str(r.get("account_name") or ""), r) for r in rows if r.get("is_active", True)
        ]
        return sorted(found, key=lambda c: fold(c.label))

    def _load_sales_accounts(self) -> list[Choice]:
        """Income first. The others stay below: travel costs charged on are often booked on their expense account."""
        rank = {"income": 0, "other_income": 1}
        return sorted(self.choices("accounts"), key=lambda c: rank.get(c.data.get("account_type"), 2))

    def _load_asset_accounts(self) -> list[Choice]:
        """For the asset itself and for what has been written off: Zoho keeps both under the fixed assets."""
        return [c for c in self.choices("accounts") if c.data.get("account_type") == "fixed_asset"]

    def _load_cost_accounts(self) -> list[Choice]:
        return [c for c in self.choices("accounts") if c.data.get("account_type") in COST_TYPES]

    def _load_result_accounts(self) -> list[Choice]:
        """Where the gain or the loss of a sale can go, the accounts for what is out of the ordinary first."""
        rows = [c for c in self.choices("accounts") if c.data.get("account_type") in RESULT_TYPES]
        return sorted(rows, key=lambda c: RESULT_TYPES.index(c.data["account_type"]))

    def _load_asset_types(self) -> list[Choice]:
        rows = [asset_type(self.client, row) for row in self._rows("fixedassettypes", "fixed_asset_types")]
        found = [Choice(str(r["fixed_asset_type_id"]), str(r.get("fixed_asset_type_name") or ""), r) for r in rows]
        return sorted(found, key=lambda c: fold(c.label))

    def _load_asset_fields(self) -> list[Choice]:
        """The custom fields of the assets. That Zoho lists them under this name is not documented."""
        try:
            return self._own_fields("fixed_asset")
        except ApiError as exc:
            if not 400 <= (exc.status or 0) < 500:
                raise
            return []  # the form works without them, and Zoho says so if it wants one

    def _load_money(self) -> list[Choice]:
        rank = {"bank": 0, "cash": 0, "credit_card": 1}
        money = [c for c in self.choices("accounts") if c.data.get("account_type") in MONEY_TYPES]
        return sorted(money, key=lambda c: (rank.get(c.data.get("account_type"), 2), fold(c.label)))

    def _load_banks(self) -> list[Choice]:
        return [c for c in self.choices("money") if c.data.get("account_type") in BANK_TYPES]

    def _contacts(self, kind: str) -> list[Choice]:
        rows = self._rows("contacts", "contacts", {"contact_type": kind, "filter_by": "Status.Active"})
        found = [
            Choice(str(r["contact_id"]), str(r.get("contact_name") or ""), r)
            for r in rows
            if r.get("contact_type", kind) == kind
        ]
        return sorted(found, key=lambda c: fold(c.label))

    def _load_vendors(self) -> list[Choice]:
        return self._contacts("vendor")

    def _load_customers(self) -> list[Choice]:
        return self._contacts("customer")

    def _load_vendor_fields(self) -> list[Choice]:
        return self._own_fields("vendor")

    def _load_customer_fields(self) -> list[Choice]:
        return self._own_fields("contact")  # what Zoho calls customers here

    def _own_fields(self, entity: str) -> list[Choice]:
        rows = self._rows("settings/fields", "fields", {"entity": entity, "filter_custom_fields": "true"})
        return [Choice(str(r["field_id"]), str(r.get("label") or ""), r) for r in rows if r.get("is_active", True)]

    def own_field(self, kind: str, name: str) -> str:
        """Id of the custom field called TIN, VRN or Tax Number. Vendors and customers have fields of their own."""
        hits = [c.id for c in self.choices(f"{kind}_fields") if own_name(c.label) == name]
        if len(hits) != 1:
            whose = t("Lieferanten") if kind == "vendor" else t("Kunden")
            what = t("gibt es mehrfach") if hits else t("gibt es bei dieser Firma in Zoho nicht")
            raise InputError(t("Das Zusatzfeld {} {} ({})", OWN_FIELDS[name], what, whose))
        return hits[0]

    def _load_taxes(self) -> list[Choice]:
        return [c for c in self.choices("all_taxes") if tax_active(c.data)]

    def _load_all_taxes(self) -> list[Choice]:
        """With those that are put by: documents from before still name them, and their rate counts there."""
        return [
            Choice(str(r["tax_id"]), f"{r.get('tax_name')} ({show_percent(r.get('tax_percentage'))} %)", r)
            for r in self._rows("settings/taxes", "taxes")
        ]

    def _load_ze_taxes(self) -> list[Choice]:
        # Books and Expense share the organisation and its tax ids
        return self.choices("taxes")

    def _load_currencies(self) -> list[Choice]:
        return [
            Choice(str(r["currency_id"]), str(r.get("currency_code") or ""), r)
            for r in self._rates.fill(self._rows("settings/currencies", "currencies"))
        ]

    def _load_items(self) -> list[Choice]:
        return [
            Choice(str(r["item_id"]), str(r.get("name") or ""), r)
            for r in self._rows("items", "items", {"filter_by": "Status.Active"})
        ]

    def _load_projects(self) -> list[Choice]:
        try:
            rows = self._rows("projects", "projects", {"filter_by": "Status.Active"})
        except ApiError as exc:
            if exc.code != 57:
                raise
            return []  # a token without this right can still write invoices
        found = [Choice(str(r["project_id"]), str(r.get("project_name") or ""), r) for r in rows]
        return sorted(found, key=lambda c: fold(c.label))

    def _load_users(self) -> list[Choice]:
        """Who can have worked on something, the owner of this login first."""
        rows = self._rows("users", "users", {"filter_by": "Status.Active"})
        found = [
            Choice(str(r["user_id"]), str(r.get("name") or r.get("email") or ""), r)
            for r in rows
            if str(r.get("status") or "active").lower() == "active"
        ]
        return sorted(found, key=lambda c: (not c.data.get("is_current_user"), fold(c.label)))

    def owner(self) -> str:
        """Who this login belongs to in Zoho, empty if Zoho does not say."""
        # not kept: this runs when a company opens, and whoever joins later shall still be in the lists
        return next((c.label for c in self._load_users() if c.data.get("is_current_user")), "")

    def tasks(self, project_id: str) -> list[Choice]:
        """The open tasks of a project. Only its single record names them."""
        kind = f"tasks {project_id}"
        with self._lock:
            if kind not in self._cache:
                project = self.client.get(f"projects/{project_id}").get("project") or {}
                self._cache[kind] = [
                    Choice(str(r["task_id"]), str(r.get("task_name") or ""), r)
                    for r in project.get("tasks") or []
                    if str(r.get("status") or "active").lower() not in ("closed", "inactive", "completed")
                ]
            return self._cache[kind]

    def _load_merchants(self) -> list[Choice]:
        found = [
            Choice(str(r["merchant_id"]), str(r.get("merchant_name") or ""), r)
            for r in self._rows("merchants", "merchants", product="expense")
        ]
        return sorted(found, key=lambda c: fold(c.label))

    def _load_categories(self) -> list[Choice]:
        found = [
            Choice(str(r["category_id"]), str(r.get("category_name") or ""), r)
            for r in self._rows("expensecategories", "expense_accounts", product="expense")
            if str(r.get("status") or "active").lower() == "active"
        ]
        return sorted(found, key=lambda c: fold(c.label))

    def _load_draft_reports(self) -> list[Choice]:
        """The reports that still take expenses, by far most of them drafts."""
        rows = self._rows("expensereports", "expense_reports", {"filter_by": "Status.All"}, "expense")
        found = [Choice(str(r["report_id"]), report_label(r), r) for r in rows if r.get("status") in OPEN_REPORTS]
        return sorted(found, key=lambda c: str(c.data.get("start_date") or ""), reverse=True)

    def _open_expenses(self) -> list[Choice]:
        """Expenses that are in no report yet, the oldest first. Zoho documents no filter for them."""
        rows = [r for r in self._rows("expenses", "expenses", product="expense") if not r.get("report_id")]
        whose = len({r.get("created_by_name") for r in rows}) > 1  # a report takes only those of one person
        found = [Choice(str(r["expense_id"]), expense_label(r, whose), r) for r in rows]
        return sorted(found, key=lambda c: str(c.data.get("date") or ""))

    def _open_advances(self, report: dict | None = None) -> list[Choice]:
        """Advances that are paid out and not set off yet, the oldest first. For a report: those that fit it."""
        rows = self._rows("advancepayments", "advance_payments|advances", {"status": "unapplied"}, "expense")
        free = [r for r in rows if r.get("status") == "approved" and r.get("advance_status") not in IN_A_REPORT]
        free = [r for r in free if report is None or advance_fits(r, report)]
        found = [Choice(str(r["advance_payment_id"]), advance_label(r), r) for r in free]
        return sorted(found, key=lambda c: str(c.data.get("date") or ""))

    def _load_trips(self) -> list[Choice]:
        """Trips that money can still be handed out for, the newest first."""
        rows = [r for r in self._rows("trips", "trips", product="expense") if r.get("status") not in TRIP_OVER]
        found = [Choice(str(r["trip_id"]), trip_label(r), r) for r in rows]
        return sorted(found, key=lambda c: str(c.data.get("start_date") or "9"), reverse=True)

    def _load_expense_users(self) -> list[Choice]:
        try:
            rows = self._rows("users", "users", product="expense")
        except ApiError as exc:
            if exc.status not in (401, 403) and exc.code != 57:
                raise
            return []  # not everybody may see the others, Zoho then knows the approver by itself
        active = [r for r in rows if str(r.get("status") or "active").lower() == "active"]
        found = [Choice(str(r["user_id"]), str(r.get("name") or r.get("email") or ""), r) for r in active]
        return sorted(found, key=lambda c: fold(c.label))

    def _load_approvers(self) -> list[Choice]:
        return [c for c in self.choices("expense_users") if c.data.get("can_approve", True)]

    def _open(self, kind: str, values: dict) -> list[Choice]:
        """Unpaid bills of the chosen vendor or unpaid invoices of the chosen customer.

        While a payment is changed, what it has paid so far counts as open again.
        """
        path, party, number = (
            ("bills", "vendor", "bill_number") if kind == "open_bills" else ("invoices", "customer", "invoice_number")
        )
        who = values.get(party)
        if not isinstance(who, Choice):
            raise InputError(t("Zuerst den Lieferanten wählen") if party == "vendor" else t("Zuerst den Kunden wählen"))
        rows, paid = [], values.get("_paid") or {}
        for r in self._rows(path, path, {f"{party}_id": who.id, "sort_column": "date", "sort_order": "A"}):
            if own := paid.get(str(r[f"{path[:-1]}_id"])):
                rows.append({**r, "balance": (to_decimal(r.get("balance")) or 0) + own})
            elif unpaid(r):
                rows.append(r)
        return [
            Choice(
                str(r[f"{path[:-1]}_id"]),
                t(
                    "{} vom {}, offen {} {}",
                    r.get(number),
                    show_date(r.get("date")),
                    show_amount(r.get("balance")),
                    r.get("currency_code") or "",
                ).strip(),
                r,
            )
            for r in rows
        ]

    # --- single facts ---

    def contact_currency(self, contact_id) -> str:
        """Currency code of a contact, also of an inactive one."""
        for choice in self.choices("contact_currencies"):
            if choice.id == str(contact_id):
                return choice.label
        return ""

    def _load_contact_currencies(self) -> list[Choice]:
        rows = self._rows("contacts", "contacts", {"filter_by": "Status.All"})
        return [Choice(str(r["contact_id"]), str(r.get("currency_code") or "")) for r in rows]

    def last(self, doc: str, contact_id: str, count: int = 1) -> list[dict]:
        """The newest bills of a vendor, or invoices or orders of a customer, with their lines, void ones left out."""
        path, party = f"{doc}s", "vendor_id" if doc == "bill" else "customer_id"
        rows, _ = self.client.page(path, path, {party: contact_id, "sort_column": "date", "sort_order": "D"}, size=50)
        rows = [r for r in rows if r.get("status") != "void" and str(r.get(party)) == contact_id]
        rows.sort(key=lambda r: (str(r.get("date") or ""), str(r.get("created_time") or "")), reverse=True)
        return [self.client.get(f"{path}/{r[f'{doc}_id']}")[doc] for r in rows[:count]]

    def bill_from_order(self, order_id: str) -> dict:
        """What Zoho would put on a bill for this order. Only it knows how much of it is still open."""
        return self.client.get("bills/editpage/frompurchaseorders", {"purchaseorder_ids": order_id})

    def base_currency(self) -> Choice:
        for choice in self.choices("currencies"):
            if choice.data.get("is_base_currency"):
                return choice
        return self.find("currencies", self.client.company.currency)


class Prepared(Masters):
    """The same lists plus some that were fetched beforehand, so typing never waits for Zoho."""

    def __init__(self, masters: Masters, ready: dict[str, list[Choice]]):
        self.client, self._cache, self._lock, self._ready = masters.client, masters._cache, masters._lock, ready
        self._rates = masters._rates

    def choices(self, kind: str, values: dict | None = None) -> list[Choice]:
        return self._ready[kind] if kind in self._ready else super().choices(kind, values)
