"""The rebuilt Zoho: an HTTP server on 127.0.0.1 that behaves like the API, traps included.

It copies what is known about the real one:
- vendorpayments counts only bills[].amount_applied and paid_through_account_id
- a changed payment names the entry behind each bill or invoice, otherwise the line counts next to the old one
- a line of a vendor credit needs a name, an item or a text
- a transfer without currency_id is read in the base currency
- expenses with dates and filter_by together ignores the dates
- PUT replaces the record
- deleting a payment reopens its bills
- the mail of a quote comes without "data" around it, that of an invoice with it
- an invoice made with invoiced_estimate_id marks its quote as invoiced
- a sales order is made from an accepted quote only, which stays accepted, and a change of it must not name the quote
- the record of a credit note lacks the net sum, the kind of its prices, whether it was mailed and
  last_modified_time, its list has the last two; the mail of one comes as a list with one entry
- a credit goes to invoices or bills by amount_applied only, and never more than is open on either side
- what is left of a credit is refunded below it; for a credit note Zoho wants from_account_id and then names neither
  the account nor the rate, for a vendor credit it wants account_id and names both
- the list of refunds has amount_bcy and amount_fcy, that of credit notes no amount
- only the record of a vendor credit names its refunds, and a credit with a refund cannot be deleted
- the list of vendor credits takes no vendor_id, and they have neither mails nor files
- the record of a movement on a bank account lacks last_modified_time
- an expense in Zoho Expense changes only in the fields that are sent, and not at all once its report is submitted
- a report takes and gives back expenses by a text with their numbers, is submitted only with expenses in it and only
  as a draft or taken back, is deleted only as a draft or rejected, and all of that is answered with a message only
- a report is approved or rejected only while it is submitted, and only by the person it waits for; a second one can
  come after that; it is reimbursed only once it is approved, from an account that has to be named, and it then names
  the day and the sum but not the account
- an advance is changed only while it is not submitted, and its steps are answered with a message only; it gets into
  a report as JSON in the field JSONString of a form and out of it by a text with its number, both only while the report
  is not submitted; what Zoho has against that stands in "data" of an answer that calls itself a success
- a trip has its parts below the name of the way to travel, a flight goes between airports of three letters, a trip
  abroad needs a country of two letters; a change keeps what it does not name, but deletes parts that are not in it
- the reason for rejecting or cancelling a trip comes as the field of a form
- a line of the bank that is not booked yet is missing from the list with all movements
- requests about such a line are answered with a message only; its number then stands in the bookings behind it
- uncategorize wants the number of the line, and it deletes the booking that was made from the line
- a statement is imported as the bank sees it: what is sent as a credit is listed as a debit; long texts with one of
  > / & in them are refused, and the last statement comes as an object, not as the list of the documentation
- a reconciliation takes a plain list of numbers, and for a payment that of the entry behind its only invoice or bill;
  1043 are numbers it does not take, 19001 is a balance that does not add up, 19005 a period that overlaps another
- what is owed on a credit card is a positive balance there too, and only the last reconciliation can be taken back
- the names of recurring ones are unique, and what is created for them starts today at the earliest
- the record of a recurring invoice lacks last_modified_time, the kind of its prices and its payment terms, that of a
  recurring bill its sums and the next day, and a change of a recurring bill is answered with a message only
- hours are worked on a task of the project, a change replaces the entry, and one with hours forgets begin and end
- hours have no time of their last change, a blank stands where begin and end are not known, and the list of projects
  leaves out their tasks
- an invoice names the hours it bills in time_entry_ids of its lines, and those then say "invoiced" and name it
- a recurring expense has its one line as "line_item", a time behind its days, and a blank for a day it does not have
- an item needs a name and a price, also one that is only bought, which in turn needs an account for that
- the record of an item or a project lacks last_modified_time, and that of a project the people who work on it: they
  stand in a list below it, as the tasks do as well, and only that of the people names rates and budgets
- a project needs a name, a customer, a way of billing and somebody who works on it
- what Zoho would put on a bill for an order stands below bills/editpage, and the bill names the order and its lines
- a new asset is a draft, and only a draft can be changed; once it is active it is written down at once from its first
  day up to today; only drafts and cancelled ones can be deleted, and what was written off is gone once it is cancelled
- an asset is sold with a line of an invoice on its account, on the day of that invoice, which then cannot be changed
- the record of an asset lacks last_modified_time and its list the accounts; history and forecast are lists below it,
  and what is done to an asset is answered with a message only
- there is no request for a single type of assets
- the record of a single account comes without "chart_of_account" around it, a changed or a new one with it; accounts
  have no status but is_active, and one that is booked on can neither be deleted nor become another kind
- the record of a single currency lacks its rate and the day of it; the rates stand in a list below it, a new one is
  answered without its number, and a changed or deleted one with a message only
- a tax rate needs a name and a percentage, its single record lacks the status, and a change of the percentage puts the
  rate by and makes a new one, as the help of Zoho ERP describes it; drafts and recurring ones take it over if asked to
What Zoho does with a credit that is already set off when it is deleted or voided is a guess, and so are
the choice of bookings it suggests for a line and what it says when they do not add up. The same goes for a
booking that has a line behind it and is changed: here the line stays with it. That a credit with a refund
cannot be voided either is a guess too, and so is how a refund is called among the movements of the bank.
For recurring ones it is a guess that their records name the status, how often they come back and, for an expense,
the account it is paid from, and what Zoho says to a second one of the same name. Nothing is ever created here.
For reports it is a guess that a change without their expenses empties them, that Zoho picks the usual approver if none
is named, that an expense cannot be moved straight from one report to another, and what counts as a violation.
The same goes for the wording when somebody else approves, for a sum other than the whole one being refused, and for
what the books make of a reimbursement: here a payment from the account against what is owed to employees, which is
gone when it is cancelled. The books do not know the expenses behind it.
For advances it is a guess that a whole one is applied even if the report is smaller, that the report then names the
rest to be reimbursed, and that the books show an advance and its return once it is approved. For trips it is a guess
that a new one takes its parts along, as the web page of Zoho sends them, and that a reopened one is approved again.
For statements it is a guess what Zoho says when there is none, that taking one back leaves the bookings behind its
lines alone, and what it says to a reconciliation that is not the last one.
That invoiced hours can be neither changed nor deleted is a guess, and so is what Zoho says then. The same goes for
a draft that already takes its hours, for what Zoho refuses among them, and for hours that are open again once their
invoice drops them or is deleted. Once it is voided they stay invoiced, as in the real Zoho.
For items and projects it is a guess that the record names what an item is for, its accounts and what it costs, that a
name is taken only once, that a changed project loses the tasks and people it is not sent with, that a task with its
number is the same one as before, that a budget of hours comes back as it was sent, and that neither a project nor a
task can be deleted once somebody has worked on it.
For orders to vendors it is a guess that a mail opens a draft and how that mail looks, that one which is billed in part
says "partially_billed", offers only the rest and can still be billed, that a draft cannot, that no more can be billed
than was ordered, that an order is open again once its bill is gone, and that one with a bill cannot be deleted.
The same goes for the list of items: that it names what an item costs and the account for that is not documented.
For accounts it is a guess that a name and a code are taken only once, that one with accounts below it cannot be
deleted, and what Zoho says when it refuses. For rates it is a guess that a day takes only one of them, that the
base currency takes none, and that the list of currencies names the newest one that is not in the future.
For tax rates it is a guess that a change of the name alone happens in place, that the answer names the new rate, that
two active ones cannot share a name, and what Zoho says when one on a document is to be deleted.
For assets it is a guess how much is written off when, what a cancelled one says and shows, that one with an invoice
behind it is let go when it is cancelled, which bookings a sale and a write-off leave in the ledger and what they are
called there, that the name of a type is taken only once, what Zoho says when it refuses, and that there is a forecast
for a draft.
Faults can be switched on for the tests, see Fault.
"""

from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from urllib.parse import parse_qs, urlsplit

from ..config import Company
from ..modules import MODULES
from ..months import Month
from ..secrets import Credentials
from ..values import month_end
from . import data

LOGOS = str(Path(__file__).parent) + "/"
# invented companies with invented organisations, so a slip could never reach real books
COMPANIES = {
    "muster": Company(
        "muster",
        "Muster Trading Ltd (Demo)",
        "MUSTER",
        "1000001",
        "TZS",
        "Demo",
        "Demo",
        ("books", "expense"),
        LOGOS + "muster.ans",
    ),
    "beispiel": Company(
        "beispiel",
        "Beispiel LLC (Demo)",
        "BEISPIEL",
        "1000002",
        "USD",
        "Demo",
        "Demo",
        ("books",),
        LOGOS + "beispiel.ans",
    ),
}
CREDENTIALS = {key: Credentials(f"demo-client-{key}", "demo-secret", f"demo-refresh-{key}") for key in COMPANIES}
PDF = b"%PDF-1.4\n% Demo\n%%EOF\n"
# fields only the single record has, not the row in a list
# where the kinds of bookings keep their id, the others are called like their kind
NUMBERS = {
    "vendor_payment": "payment_id",
    "customer_payment": "payment_id",
    **dict.fromkeys(("fixed_asset_depreciation", "fixed_asset_sale", "fixed_asset_write_off"), "fixed_asset_id"),
    **dict.fromkeys(
        (
            "transfer_fund",
            "card_payment",
            "deposit",
            "other_income",
            "interest_income",
            "owner_contribution",
            "owner_drawings",
            "expense_refund",
        ),
        "transaction_id",
    ),
    **dict.fromkeys(("employee_advance", "employee_advance_refund"), "advance_payment_id"),  # a guess too
    "write_off": "invoice_id",  # a guess, as Zoho does not document how the ledger shows it
}
BANKS = ("bank", "cash", "credit_card")
EARNED, SPENT = ("income", "other_income"), ("expense", "cost_of_goods_sold", "other_expense")
OWNED = (*BANKS, "accounts_receivable", "other_current_asset", "fixed_asset", "other_asset")
OWED = ("accounts_payable", "other_current_liability", "long_term_liability")
# where the records behind the movements of a bank account are
BEHIND = {
    "expense": "expenses",
    "vendor_payment": "vendorpayments",
    "customer_payment": "customerpayments",
    "journal": "journals",
}
# what a line of the bank can become, by the end of the path
MADE = {"expenses": "expenses", "vendorpayments": "vendorpayments", "customerpayments": "customerpayments"}
DETAIL_ONLY = (
    "line_items",
    "documents",
    "payments",
    "contact_persons",
    "billing_address",
    "custom_fields",
    "bank_accounts",
    "tasks",
    "users",
    "terms",
    "purchaseorder_ids",
    "bills",
    "bills_credited",
    "is_inclusive_tax",
    "sub_total",
    "tax_total",
    "itineraries",
    "cancelled_itineraries",
    "budget",
    "expense_reports",
    "advance_payments",
    "write_off_amount",
    "write_off_day",
)
RECURRING = {  # what is created next, and what the documentation of the single record leaves out
    "recurringinvoices": (
        "next_invoice_date",
        ("last_modified_time", "is_inclusive_tax", "payment_terms", "tax_total"),
    ),
    "recurringbills": ("next_bill_date", ("next_bill_date", "sub_total", "tax_total", "total")),
    "recurringexpenses": ("next_expense_date", ("line_items", "last_created_date", "next_expense_date")),
}
# what the documentation of a single credit note leaves out
UNNAMED = ("sub_total", "tax_total", "is_inclusive_tax", "is_emailed", "last_modified_time", "mailed")
TAXES = "settings/taxes"
TAX_UNNAMED = ("status", "is_editable", "created_time", "last_modified_time", "documents")  # by its single record
# what can move to a changed tax rate; sales orders, projects and subscriptions have no taxes here
MOVED = {
    "invoices": "update_draft_invoice",
    "recurringinvoices": "update_recurring_invoice",
    "recurringbills": "update_recurring_bills",
    "recurringexpenses": "update_recurring_expense",
}
IN_HAND = ("draft", "recalled", "rejected")  # what the person can still change in Zoho Expense
PETTY_CASH = "A1003"  # the account of an advance that names none
# what a part of a trip must say, by the way to travel
RIDE = ("departure_city", "departure_date", "arrival_city")
LEGS = {
    "flight": ("departure_airport_code", "departure_date", "arrival_airport_code"),
    "hotel": ("check_in_date", "check_out_date", "city"),
    "car": ("pick_up_location", "pick_up_date", "drop_off_location", "drop_off_date"),
    **dict.fromkeys(("train", "bus", "ferry"), RIDE),
}
SALES = "A4000"  # for the lines of an invoice or a credit note that name no account
# what the list says of an asset, and what its record does not
ASSET_ROW = (
    "fixed_asset_id",
    "asset_number",
    "asset_name",
    "asset_account_name",
    "fixed_asset_type_name",
    "asset_purchase_date",
    "asset_cost",
    "current_asset_value",
    "dep_start_value",
    "depreciation_method",
    "depreciation_frequency",
    "depreciation_start_date",
    "computation_type",
    "total_life",
    "status",
    "created_time",
)
TYPE_ROW = (
    "fixed_asset_type_id",
    "fixed_asset_type_name",
    "depreciation_method",
    "expense_account_id",
    "expense_account_name",
    "depreciation_account_id",
    "depreciation_account_name",
    "created_time",
)
ASSET_HIDDEN = ("history", "booked", "last_modified_time")
CUSTOM = {"CF1": "Control Number"}  # custom fields of an expense in Zoho Expense
HOURS = "projects/timeentries"  # the only records below another list, and not a list of the menu
BILLED = ("fixed_cost_for_project", "based_on_project_hours", "based_on_staff_hours", "based_on_task_hours")
BUDGETS = ("total_project_cost", "total_project_hours", "hours_per_task", "hours_per_staff")
# numbers that Zoho counts by itself here, so that one of its own has to be announced
COUNTED = {
    "invoices": "Invoice",
    "estimates": "Estimate",
    "salesorders": "Sales order",
    "creditnotes": "Credit note",
    "vendorcredits": "Vendor credit",
    "purchaseorders": "Purchase order",
}


@dataclass(frozen=True)
class Followed:
    """What is made of an order, and the field in its lines that names a line of the order."""

    path: str
    id_field: str
    link: str


FOLLOWED = {
    "purchaseorders": Followed("bills", "bill_id", "purchaseorder_item_id"),
    "salesorders": Followed("invoices", "invoice_id", "salesorder_item_id"),
}


@dataclass(frozen=True)
class Offset:
    """Where a credit goes to, and the names of the entries that say so."""

    doc: str
    party: str
    number: str
    entries: str  # in the record of the credit
    row_id: str


OFFSETS = {
    "creditnotes": Offset("invoice", "customer", "creditnote_number", "invoices", "creditnote_invoice_id"),
    "vendorcredits": Offset("bill", "vendor", "vendor_credit_number", "bills_credited", "vendor_credit_bill_id"),
}


@dataclass(frozen=True)
class Refund:
    """The names of a refund: around it and in front of its id, and for the account in a request."""

    name: str
    account: str


REFUNDS = {
    "creditnotes": Refund("creditnote_refund", "from_account_id"),
    "vendorcredits": Refund("vendor_credit_refund", "account_id"),
}
SEARCHED = (
    "invoice_number",
    "bill_number",
    "reference_number",
    "customer_name",
    "vendor_name",
    "description",
    "contact_name",
    "account_name",
    "account_code",
    "notes",
    "name",
    "payee",
    "report_name",
    "estimate_number",
    "creditnote_number",
    "vendor_credit_number",
    "purchaseorder_number",
    "salesorder_number",
    "recurrence_name",
    "user_name",
)


@dataclass
class Fault:
    """What goes wrong with the next matching request.

    drop: connection closed before anything is done; lost: done, but the answer never arrives;
    html, empty, http_500, http_429, http_401: that answer, nothing done.
    """

    kind: str
    method: str = "GET"
    path: str = ""
    times: int = 1


class Refusal(Exception):
    def __init__(self, status: int, code: int, message: str):
        super().__init__(message)
        self.status, self.code = status, code


@dataclass
class Seen:
    method: str
    path: str
    params: dict
    body: dict | None
    product: str
    files: dict = field(default_factory=dict)


def _num(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _spelled(expense: dict, line: dict | None = None) -> dict:
    """A recurring expense as the documentation shows it, in the list and as a single record."""
    days = [key for key in ("start_date", "end_date", "next_expense_date") if key in expense]
    said = {key: f"{expense[key]}T00:00:00.000Z" if expense[key] else " " for key in days}
    return {**expense, **said, "last_modified_time": " ", **({"line_item": line} if line else {})}


def _only_text(expense: dict) -> str:
    """What an expense of Zoho Expense says in a list: its own text, else the one of its only line."""
    lines = expense.get("line_items") or []
    return expense.get("description") or (lines[0].get("description") or "" if len(lines) == 1 else "")


class Books:
    """The records of one organisation and what Zoho works out from them."""

    def __init__(self, company: str, today: date):
        self.company = company
        self.base = COMPANIES[company].currency
        self.today = today
        self.approves_advances = True  # a setting of Zoho Expense, without it a new advance is approved at once
        self.next_id = 5000
        self.next_entry = 0  # what a payment has given to one bill or invoice
        self.next_rate = 0
        self.clock = 0
        self.files: dict[tuple[str, str], list[tuple[str, bytes]]] = {}
        self.mails: list[dict] = []
        self.store: dict[tuple[str, str], dict[str, dict]] = {}
        ids = {(m.product, m.path): m.id_field for m in MODULES.values()}
        ids[("books", "settings/fields")] = "field_id"
        ids[("expense", "users")] = "user_id"
        ids[("books", HOURS)] = "time_entry_id"
        ids |= {("books", f"{path}/refunds"): f"{refund.name}_id" for path, refund in REFUNDS.items()}
        self.ids = ids
        sources = [("books", data.books(company, today))]
        if company == "muster":
            sources.append(("expense", data.expense(today)))
        for product, tables in sources:
            for path, rows in tables.items():
                self.store[(product, path)] = {}
                for row in rows:
                    row = dict(row)
                    if ids[(product, path)] in row:
                        self.store[(product, path)][row[ids[(product, path)]]] = row
                        continue
                    if "pay" in row:
                        self._fill_payment(path, row)
                    wish, written_off = row.get("status"), row.pop("written_off", "")
                    covers = row.pop("covers", None)  # which invoice or bill a credit has paid the rest of
                    billed = row.pop("billed", "")  # number of the bill or the invoice for the first line of an order
                    record = self.create(product, path, row)
                    if wish and path in RECURRING:
                        self.set_status(path, record[ids[(product, path)]], wish)
                    if wish and path in ("invoices", "bills", "estimates", *OFFSETS):
                        record["status"] = wish
                        self._settle(path, record)
                    if path in FOLLOWED:
                        record["status"] = wish
                        self._settle(path, record)
                    if billed:
                        self._bill_first(path, record, billed)
                    if covers is not None:
                        self._cover(path, record, covers)
                    if written_off:
                        self.write_off(record["invoices"][0]["invoice_id"], written_off)
                    if record["documents"]:
                        self.files[(path, record[ids[(product, path)]])] = [
                            (d["file_name"], PDF) for d in record["documents"]
                        ]
        for asset in self.table("books", "fixedassets").values():
            self._worth(asset, [])
            if asset["status"] == "active":
                asset["booked"] = False  # by the journals
                self._write_down(asset)
        self.rates: dict[str, list[dict]] = {}  # by currency
        self.fetched: dict[str, float] = {}  # the rates of today, if this company lets Zoho fetch them
        self.entered: set[str] = set()  # the currencies that got a rate all the same
        for currency in self.table("books", "settings/currencies").values():
            for row in data.exchange_rates(today, currency):
                self.exchange_rate(currency, row)
        self.lines: dict[str, dict] = {}  # what the banks report
        self.booked: dict[tuple[str, str], str] = {}  # account and movement to the line behind it
        self.statements: list[dict] = []  # as they were imported, the last one at the end
        self.reconciled: list[dict] = []  # in the order of their periods
        for number, row in enumerate(data.bank_lines(company, today), 9001):
            self._add_line(str(number), row)
        for account_id in dict.fromkeys(line["account_id"] for line in self.lines.values()):
            self._keep_statement(account_id, [r for r in self.lines.values() if r["account_id"] == account_id])
        before = (today.replace(day=1) - timedelta(days=1)).replace(day=1) - timedelta(days=1)
        self._reconcile_first("A1001", before.isoformat())

    def table(self, product: str, path: str) -> dict[str, dict]:
        return self.store.setdefault((product, path), {})

    def _fill_payment(self, path: str, row: dict) -> None:
        doc = "invoice" if path == "customerpayments" else "bill"
        paid = list(self.table("books", doc + "s").values())[row.pop("pay")]
        row["amount"] = round(paid["total"] - row.pop("short", 0), 2)
        row[doc + "s"] = [{f"{doc}_id": paid[f"{doc}_id"], "amount_applied": row["amount"]}]

    def _cover(self, path: str, record: dict, index: int) -> None:
        doc = OFFSETS[path].doc
        open_one = list(self.table("books", doc + "s").values())[index]
        amount = min(open_one["balance"], record["balance"])
        part = {f"{doc}_id": open_one[f"{doc}_id"], "amount_applied": amount}
        self.set_off(path, record, {doc + "s": [part]}, record["date"])

    def _bill_first(self, path: str, order: dict, number: str) -> None:
        made = FOLLOWED[path]
        bills = self.table("books", made.path).values()
        bill = next(b for b in bills if number in (b.get("bill_number"), b.get("invoice_number")))
        if path == "purchaseorders":
            bill["purchaseorder_ids"] = [order["purchaseorder_id"]]
        bill["line_items"][0][made.link] = order["line_items"][0]["line_item_id"]
        self._settle_orders(made.path, bill)

    def write_off(self, invoice_id: str, day: str) -> None:
        """Give up what is still open of an invoice. Only the ledger says when, as in the real one."""
        invoice = self.table("books", "invoices")[invoice_id]
        invoice.update(write_off_amount=invoice["balance"], write_off_day=day, balance=0.0)
        self._settle("invoices", invoice)

    # --- the lines of the banks ---

    def _add_line(self, number: str, row: dict) -> None:
        account = self.table("books", "chartofaccounts")[row["account_id"]]
        amount, wanted, opened = row.pop("amount", 0.0), row.pop("of", []), row.pop("open", "")
        moves = {m["reference_number"]: m["amount"] for m in self.movements(row["account_id"])} if wanted else {}
        amount += sum(moves[reference] for reference in wanted)
        for path, name in (("bills", "bill_number"), ("invoices", "invoice_number")):
            amount += sum(r["balance"] for r in self.table("books", path).values() if opened and r[name] == opened)
        self.lines[number] = {
            "transaction_id": number,
            "status": "uncategorized",
            "transaction_type": "uncategorized",
            "imported_transaction_id": "",
            **{k: account[k] for k in ("account_name", "account_type", "currency_id", "currency_code")},
            "amount": round(amount - row.pop("less", 0.0), 2),
            "offset_account_name": "",
            **row,
        }

    def _keep_statement(self, account_id: str, lines: list[dict], start: str = "", end: str = "") -> None:
        days = sorted(line["date"] for line in lines)
        self.statements.append(
            {
                "statement_id": str(8001 + len(self.statements)),
                "account_id": account_id,
                "from_date": start or days[0],
                "to_date": end or days[-1],
                "source": "csv",
                "lines": [line["transaction_id"] for line in lines],
            }
        )

    def import_statement(self, body: dict) -> None:
        self._must(body, "account_id", "start_date", "end_date", "transactions")
        self._known("chartofaccounts", body["account_id"], "Account")
        for part in body["transactions"]:
            self._must(part, "date", "debit_or_credit", "amount")
            if part["debit_or_credit"] not in ("debit", "credit") or _num(part["amount"]) <= 0:
                raise Refusal(400, 4, "Invalid value passed for debit_or_credit")
            if len(text := part.get("description", "")) > 100 or re.search(r"[<>/&]", text):
                raise Refusal(400, 4, "Invalid value passed for description")
        new = []
        for part in body["transactions"]:
            number = str(max(9000, *map(int, self.lines)) + 1)
            row = {
                "account_id": body["account_id"],
                "date": part["date"],
                "amount": _num(part["amount"]),
                "debit_or_credit": "credit" if part["debit_or_credit"] == "debit" else "debit",
                **{key: part.get(key, "") for key in ("payee", "description", "reference_number")},
            }
            self._add_line(number, row)
            new.append(self.lines[number])
        self._keep_statement(body["account_id"], new, body["start_date"], body["end_date"])

    def last_statement(self, account_id: str) -> dict:
        """The one imported last, with its lines. The real Zoho does not give their description here."""
        mine = [s for s in self.statements if s["account_id"] == account_id]
        if not mine:
            return {}
        kept = ("transaction_id", "date", "amount", "payee", "reference_number", "status")
        rows = [{key: self.lines[n][key] for key in kept} for n in mine[-1]["lines"]]
        return {**{k: v for k, v in mine[-1].items() if k != "lines"}, "transactions": rows}

    def drop_statement(self, account_id: str, number: str) -> None:
        last = self.last_statement(account_id)
        if last.get("statement_id") != number:
            raise Refusal(400, 1002, "Statement does not exist.")
        kept = next(s for s in self.statements if s["statement_id"] == number)
        for line in kept["lines"]:
            for link in self._links(line):
                del self.booked[link]
            del self.lines[line]
        self.statements.remove(kept)

    # --- reconciling ---

    def _number_for(self, movement: dict) -> str:
        """What a reconciliation wants to be given for a movement."""
        number, kind = movement["transaction_id"], movement["transaction_type"]
        if kind not in ("customer_payment", "vendor_payment"):
            return number
        doc = "invoice" if kind == "customer_payment" else "bill"
        payment = self.table("books", BEHIND[kind])[number]
        parts = payment[f"{doc}s"]
        return parts[0][f"{doc}_payment_id"] if len(parts) == 1 and not payment.get("offset_account_id") else number

    def _owed(self, account_id: str, rows: list[dict]) -> float:
        """What movements do to a balance. On a credit card that is what is owed."""
        total = sum(m["amount"] if m["debit_or_credit"] == "debit" else -m["amount"] for m in rows)
        card = self.table("books", "chartofaccounts")[account_id]["account_type"] == "credit_card"
        return round(-total if card else total, 2)

    def _reconcile_first(self, account_id: str, end: str) -> None:
        rows = [m for m in self.movements(account_id) if m["date"] <= end]
        if rows:
            body = {
                "start_date": min(m["date"] for m in rows),
                "end_date": end,
                "closing_balance": self._owed(account_id, rows),
                "save_option": "reconcile",
                "transactions_to_be_reconciled": list(dict.fromkeys(map(self._number_for, rows))),
            }
            self.reconcile(account_id, body)

    def reconcile(self, account_id: str, body: dict) -> None:
        self._must(body, "start_date", "end_date", "save_option", "transactions_to_be_reconciled")
        numbers = body["transactions_to_be_reconciled"]
        if body["save_option"] != "reconcile" or not all(isinstance(n, str) for n in numbers):
            raise Refusal(400, 4, "Invalid value passed for transactions_to_be_reconciled")
        mine = self.reconciliations(account_id)
        if mine and body["start_date"] <= mine[-1]["end_date"]:
            raise Refusal(400, 19005, "The period overlaps with another reconciliation.")
        rows = [m for m in self.movements(account_id) if not m["reconcile_status"]]
        chosen = [m for m in rows if self._number_for(m) in numbers and m["date"] <= body["end_date"]]
        if set(map(self._number_for, chosen)) != set(numbers):
            raise Refusal(400, 1043, "Invalid Data")
        opening = mine[-1]["closing_balances"] if mine else 0.0
        if abs(opening + self._owed(account_id, chosen) - _num(body.get("closing_balance"))) > 0.005:
            raise Refusal(400, 19001, "The closing balance does not match the cleared amount.")
        self.reconciled.append(
            {
                "reconciliation_id": str(7001 + len(self.reconciled)),
                "account_id": account_id,
                "start_date": body["start_date"],
                "end_date": body["end_date"],
                "closing_balances": _num(body["closing_balance"]),
                "status": "reconciled",
                "transactions": [{"transaction_id": number} for number in numbers],
                "holds": {m["transaction_id"] for m in chosen},
            }
        )

    def reconciliations(self, account_id: str) -> list[dict]:
        return [r for r in self.reconciled if r["account_id"] == account_id]

    def reconciliation(self, account_id: str, number: str) -> dict:
        found = next((r for r in self.reconciliations(account_id) if r["reconciliation_id"] == number), None)
        if found is None:
            raise Refusal(404, 1002, "Reconciliation does not exist.")
        return found

    def undo_reconciliation(self, account_id: str, number: str) -> None:
        found = self.reconciliation(account_id, number)
        if found is not self.reconciliations(account_id)[-1]:
            raise Refusal(400, 19007, "Only the last reconciliation can be undone.")
        self.reconciled.remove(found)

    def line(self, number: str, params: dict, status: str = "uncategorized") -> dict:
        line = self.lines.get(number)
        if line is None or line["status"] != status or params.get("account_id") != line["account_id"]:
            raise Refusal(400, 108005, "The transaction could not be found.")
        return line

    def _links(self, number: str) -> list[tuple[str, str]]:
        return [link for link, line in self.booked.items() if line == number]

    def bank_rows(self, account_id: str = "") -> list[dict]:
        """The movements of one bank account with the lines nobody has booked, or those of all accounts without them."""
        if account_id:
            waiting = [
                line
                for line in self.lines.values()
                if line["account_id"] == account_id and line["status"] in ("uncategorized", "excluded")
            ]
            return self.movements(account_id) + waiting
        rows: list[dict] = []
        for account in self.table("books", "chartofaccounts").values():
            if account["account_type"] in BANKS:  # a transfer between two of them shows up once
                seen = {r["transaction_id"] for r in rows}
                rows += [m for m in self.movements(account["account_id"]) if m["transaction_id"] not in seen]
        return rows

    def movement(self, record_id: str) -> dict:
        """One of them with all its fields and the line behind it."""
        row = next((r for r in self.bank_rows() if r["transaction_id"] == record_id), None)
        if row is None:
            raise Refusal(404, 1002, "Resource does not exist.")
        if record_id not in self.table("books", "banktransactions"):  # an expense or a payment has its own path
            if row["transaction_type"] in ("customer_payment", "vendor_payment"):
                raise Refusal(404, 1002, "Transaction does not exist.")
            raise Refusal(400, 1045, "The transaction ID provided is invalid.")
        stored = dict(self.table("books", "banktransactions")[record_id])  # in the currency it was entered in
        stored.pop("last_modified_time", None)
        now = {key: row[key] for key in ("status", "imported_transaction_id")}
        return {**row, **stored, **now, "imported_transactions": self.imported(row["imported_transaction_id"])}

    def imported(self, number: str) -> list[dict]:
        """How the record of a booking names the line behind it."""
        line = self.lines.get(number)
        kept = ("date", "amount", "payee", "description", "reference_number", "account_id")
        return [{"imported_transaction_id": number, **{k: line[k] for k in kept}}] if line else []

    def suggestions(self, line: dict, everything: bool) -> list[dict]:
        numbers = {p["transaction_id"]: p["entry_number"] for p in self.postings()}
        day = date.fromisoformat(line["date"])

        def away(row: dict) -> int:
            return abs((date.fromisoformat(row["date"]) - day).days)

        free = [m for m in self.movements(line["account_id"]) if not m["imported_transaction_id"]]
        same = [m for m in free if m["debit_or_credit"] == line["debit_or_credit"]]
        near = [m for m in same if away(m) <= 60 and m["amount"] <= line["amount"] + 0.005]
        found = [
            {
                **{k: m[k] for k in ("transaction_id", "date", "transaction_type", "amount", "debit_or_credit")},
                "reference_number": m["reference_number"],
                "transaction_number": numbers[m["transaction_id"]],
                "contact_name": m["payee"],
                "is_paid_via_print_check": False,
                "is_best_match": abs(m["amount"] - line["amount"]) < 0.005 and away(m) <= 10,
            }
            for m in (free if everything else near)
        ]
        kind, party = ("invoice", "customer") if line["debit_or_credit"] == "debit" else ("bill", "vendor")
        found += [
            {
                "transaction_id": r[f"{kind}_id"],
                "date": r["date"],
                "transaction_type": kind,
                "amount": r["balance"],
                "debit_or_credit": line["debit_or_credit"],
                "reference_number": r["reference_number"],
                "transaction_number": r[f"{kind}_number"],
                "contact_name": r[f"{party}_name"],
                "is_paid_via_print_check": False,
                "is_best_match": False,
            }
            for r in self.table("books", f"{kind}s").values()
            if r["balance"] > 0
            and r["status"] not in ("draft", "void")
            and r["currency_code"] == line["currency_code"]
            and (everything or abs(r["balance"] - line["amount"]) < 0.005)
        ]
        return sorted(found, key=lambda r: r["date"], reverse=True)

    def match(self, line: dict, body: dict) -> None:
        self._must(body, "transactions_to_be_matched")
        free = {(r["transaction_id"], r["transaction_type"]): r for r in self.suggestions(line, True)}
        chosen = []
        for part in body["transactions_to_be_matched"]:
            row = free.get((part.get("transaction_id"), part.get("transaction_type")))
            if row is None or row["transaction_type"] in ("invoice", "bill"):
                raise Refusal(400, 1002, "Transaction does not exist.")
            chosen.append(row)
        total = sum(r["amount"] * (1 if r["debit_or_credit"] == line["debit_or_credit"] else -1) for r in chosen)
        if abs(total - line["amount"]) > 0.005:
            raise Refusal(400, 108003, "The amounts of the transactions do not match.")
        for row in chosen:
            self.booked[line["account_id"], row["transaction_id"]] = line["transaction_id"]
        line["status"] = "matched"

    def categorize(self, line: dict, kind: str, body: dict) -> None:
        """A new booking from a line. Only what the documentation of this request names is taken."""
        path, body = MADE.get(kind, "banktransactions"), dict(body)
        if path == "expenses" and not body.get("line_items"):
            names = ("account_id", "amount", "tax_id", "description")
            body["line_items"] = [{k: body[k] for k in names if k in body}]
        for party in ("customer", "vendor"):
            if path == f"{party}payments":
                if "currency_id" in body:
                    raise Refusal(400, 15, "Invalid Element currency_id")
                self._must(body, f"{party}_id")
                self._known("contacts", body[f"{party}_id"], party.capitalize())
                body["currency_id"] = self._name("contacts", body[f"{party}_id"], "currency_id")
        record = self.create("books", path, body)
        record_id = record[self.ids[("books", path)]]
        moved = [m for m in self.movements(line["account_id"]) if m["transaction_id"] == record_id]
        total = sum(m["amount"] * (1 if m["debit_or_credit"] == line["debit_or_credit"] else -1) for m in moved)
        if abs(total - line["amount"]) > 0.01:
            self.delete("books", path, record_id)
            raise Refusal(400, 108003, "The amount does not match the one of the transaction.")
        self.booked[line["account_id"], record_id] = line["transaction_id"]
        line["status"] = "categorized"

    def release(self, number: str, params: dict, action: str) -> None:
        """Take a line back out: unmatch leaves its bookings alone, uncategorize deletes the one made from it."""
        line = self.line(number, params, "matched" if action == "unmatch" else "categorized")
        for account, record_id in self._links(number):
            kind = next(m["transaction_type"] for m in self.movements(account) if m["transaction_id"] == record_id)
            del self.booked[account, record_id]
            if action == "uncategorize":
                self.delete("books", BEHIND.get(kind, "banktransactions"), record_id)
        line["status"] = "uncategorized"

    # --- helpers ---

    def _stamp(self) -> str:
        self.clock += 1
        return f"2026-06-01T{self.clock // 3600 % 24:02}:{self.clock // 60 % 60:02}:{self.clock % 60:02}+0300"

    def _name(self, path: str, record_id, key: str, product: str = "books") -> str:
        return str(self.table(product, path).get(str(record_id or ""), {}).get(key) or "")

    def _must(self, body: dict, *keys: str) -> None:
        for key in keys:
            if body.get(key) in (None, "", []):
                raise Refusal(400, 4, f"Invalid value passed for {key}")

    def _known(self, path: str, record_id, what: str, product: str = "books") -> None:
        if record_id and str(record_id) not in self.table(product, path):
            raise Refusal(400, 1002, f"{what} does not exist.")

    def _overdue(self, record: dict) -> bool:
        return str(record.get("due_date") or "9") < self.today.isoformat()

    def _settle(self, path: str, record: dict) -> None:
        """Status and balance after a payment or a change."""
        if path == "estimates":
            if record["status"] in ("sent", "expired"):
                record["status"] = "expired" if str(record["expiry_date"] or "9") < self.today.isoformat() else "sent"
            return
        if path in FOLLOWED:
            if path == "salesorders" and record["status"] in ("open", "overdue"):
                record["status"] = "overdue" if str(record["shipment_date"] or "9") < self.today.isoformat() else "open"
            return
        if record.get("status") in ("draft", "void"):
            return
        if path in OFFSETS:
            record["status"] = "open" if record["balance"] > 0.005 else "closed"
            return
        if record["balance"] <= 0.005:
            record["balance"], record["status"] = 0.0, "paid"
        elif record["balance"] < record["total"] - 0.005:
            record["status"] = "partially_paid"
        else:
            record["status"] = "overdue" if self._overdue(record) else ("open" if path == "bills" else "sent")

    def _last_payment(self, record: dict) -> None:
        record["last_payment_date"] = max((p["date"] for p in record["payments"]), default="")

    # --- writing ---

    def create(self, product: str, path: str, body: dict) -> dict:
        self.next_id += 1
        id_field = self.ids[(product, path)]
        record = self._shape(product, path, dict(body), None)
        record[id_field] = str(self.next_id)
        record["created_time"] = record["last_modified_time"] = self._stamp()
        record.setdefault("documents", [])
        self.table(product, path)[record[id_field]] = record
        self._settle_orders(path, record)
        return record

    def change(self, product: str, path: str, record_id: str, body: dict) -> dict:
        old = self.record(product, path, record_id)
        if path == "invoices":
            self._not_sold_with(record_id)
        record = self._shape(product, path, dict(body), old)
        if path == TAXES and record["tax_percentage"] != old["tax_percentage"] and self._taxed(record_id):
            return self._replace_rate(old, body)
        id_field = self.ids[(product, path)]
        record[id_field], record["documents"] = record_id, old.get("documents", [])
        record["created_time"], record["last_modified_time"] = old.get("created_time"), self._stamp()
        self.table(product, path)[record_id] = record
        self._settle_orders(path, old, record)
        return record

    def record(self, product: str, path: str, record_id: str) -> dict:
        record = self.table(product, path).get(record_id)
        if record is None:
            raise Refusal(404, 1002, "Resource does not exist.")
        return record

    def delete(self, product: str, path: str, record_id: str) -> None:
        record = self.record(product, path, record_id)
        if path in ("bills", "invoices") and record["balance"] < record["total"] - 0.005:
            raise Refusal(400, 1040, "Payments are recorded for this transaction. It cannot be deleted.")
        if path in ("vendorpayments", "customerpayments"):
            self._give_back(path, record, record_id)
        if path in OFFSETS:
            self._must_be_whole(path, record)
            self._release(path, record)
        if path == "invoices":
            self._bill_hours([], record_id)
        if path == "purchaseorders" and any(left < line["quantity"] for line, left in self.open_lines(record)):
            raise Refusal(400, 36023, "Bills are recorded for this purchase order. It cannot be deleted.")
        if path == "salesorders" and any(left < line["quantity"] for line, left in self.open_lines(record, path)):
            raise Refusal(400, 36024, "Invoiced sales order cannot be deleted.")
        if path == "invoices":
            self._not_sold_with(record_id)
        if path == "fixedassets" and record["status"] not in ("draft", "cancelled"):
            raise Refusal(400, 120006, f"This asset is {record['status']}. It cannot be deleted.")
        if path == "fixedassettypes" and any(
            asset["fixed_asset_type_id"] == record_id for asset in self.table("books", "fixedassets").values()
        ):
            raise Refusal(
                400, 100020, "This fixed asset type cannot be deleted as it has been associated with fixed assets."
            )
        if path == "items" and self._sells(record_id):
            raise Refusal(400, 2006, "Items which are a part of other transactions cannot be deleted.")
        if path == TAXES and self._taxed(record_id):
            raise Refusal(400, 100019, "This tax cannot be deleted because it has been used in transactions.")
        if path == "projects" and self.worked("project_id", record_id):
            raise Refusal(400, 15004, "Time entries are recorded for this project. It cannot be deleted.")
        if path == "chartofaccounts":
            if record["is_system_account"] or self.is_booked_on(record_id) or self._accounts_below(record_id):
                raise Refusal(400, 11004, "Accounts associated in any transaction/products could not be deleted.")
        if path == "expensereports":
            if record["status"] not in ("draft", "rejected"):
                raise Refusal(400, 3011, f"This report is {record['status']}. It cannot be deleted.")
            self._put_into(None, self.in_report(record_id))
            self._take_out(record_id)
        if path in ("advancepayments", "trips") and record["status"] not in IN_HAND and not self.never_asked(record):
            raise Refusal(400, 3030, f"This record is {record['status']}. It cannot be deleted.")
        del self.table(product, path)[record_id]
        self._settle_orders(path, record)
        self._let_go(record_id)

    def _let_go(self, record_id: str) -> None:
        """The lines of the bank behind a booking that is gone wait again."""
        for link in [link for link in self.booked if link[1] == record_id]:
            number = self.booked.pop(link)
            if not self._links(number):
                self.lines[number]["status"] = "uncategorized"

    def _give_back(self, path: str, payment: dict, payment_id: str) -> None:
        """What a payment has settled is open again."""
        doc = "bill" if path == "vendorpayments" else "invoice"
        for part in payment.get(doc + "s") or []:
            paid = self.record("books", doc + "s", part[f"{doc}_id"])
            paid["balance"] = round(paid["balance"] + part["amount_applied"], 2)
            paid["status"] = "open"
            paid["payments"] = [p for p in paid.get("payments", []) if p["payment_id"] != payment_id]
            self._last_payment(paid)
            self._settle(doc + "s", paid)

    def set_status(self, path: str, record_id: str, action: str) -> None:
        record = self.record("books", path, record_id)
        if path in OFFSETS and action == "void":
            self._must_be_whole(path, record)
        if path == "invoices":
            self._not_sold_with(record_id)
        if path == "chartofaccounts":
            if record["is_system_account"]:
                raise Refusal(400, 11010, "Default accounts cannot be marked as inactive.")
            record.update(is_active=action == "active", last_modified_time=self._stamp())
            return
        if path in RECURRING:
            if record["status"] != {"stop": "active", "resume": "stopped"}[action]:
                raise Refusal(400, 1003, f"This one is {record['status']}.")
            record["status"] = "stopped" if action == "stop" else "active"
            self._plan_next(path, record)
            record["last_modified_time"] = self._stamp()
            return
        if path == "purchaseorders":
            before = {"open": ("draft",), "billed": ("open", "partially_billed"), "cancelled": ("open",)}
            if record["status"] not in before.get(action, ()):
                raise Refusal(400, 36012, f"This purchase order is {record['status']}.")
            record.update(status=action, last_modified_time=self._stamp())
            return
        if path == "salesorders" and record["status"] not in {"open": ("draft",), "void": ("open", "overdue")}[action]:
            raise Refusal(400, 36012, f"This sales order is {record['status']}.")
        record["status"] = {
            "open": "open",
            "void": "void",
            "draft": "draft",
            "sent": "sent",
            "active": "active",
            "inactive": "inactive",
            "accepted": "accepted",
            "declined": "declined",
        }[action]
        if path in OFFSETS and action == "void":
            self._release(path, record)
        if path in ("bills", "invoices", "estimates", "salesorders", *OFFSETS) and action != "void":
            self._settle(path, record)
        self._settle_orders(path, record)
        record["last_modified_time"] = self._stamp()

    # --- orders to vendors and from customers, and the bills and invoices for them ---

    def open_lines(self, order: dict, path: str = "purchaseorders", but: str = "") -> list[tuple[dict, float]]:
        """The lines of an order, each with what no bill or invoice has taken of it. The one named `but` is left out.

        A void one counts as well, for orders to vendors as for those from customers: so it is at the real Zoho.
        """
        taken: dict[str, float] = {}
        made = FOLLOWED[path]
        for bill in self.table("books", made.path).values():
            if bill[made.id_field] == but:
                continue
            for line in bill["line_items"]:
                if key := line.get(made.link):
                    taken[key] = taken.get(key, 0.0) + _num(line["quantity"])
        return [
            (line, max(_num(line["quantity"]) - taken.get(line["line_item_id"], 0.0), 0.0))
            for line in order["line_items"]
        ]

    def _settle_orders(self, path: str, *bills: dict) -> None:
        """What the orders behind these bills or invoices say, now that something about those is different."""
        if path == "bills":
            orders, done = "purchaseorders", "billed"
            numbers = {number for bill in bills for number in bill.get("purchaseorder_ids") or []}
        elif path == "invoices":
            orders, done = "salesorders", "invoiced"
            numbers = {order["salesorder_id"] for bill in bills for order in self.sold(bill)}
        else:
            return
        for number in numbers:
            if (order := self.table("books", orders).get(number)) is None:
                continue
            rows = self.open_lines(order, orders)
            rest, whole = sum(left for _, left in rows), sum(_num(line["quantity"]) for line, _ in rows)
            order["status"] = done if rest <= 0 else "open" if rest == whole else f"partially_{done}"
            self._settle(orders, order)
            order["last_modified_time"] = self._stamp()

    def sold(self, invoice: dict) -> list[dict]:
        """The orders of customers that the lines of this invoice belong to."""
        keys = {line.get("salesorder_item_id") for line in invoice.get("line_items") or []} - {None, ""}
        orders = self.table("books", "salesorders").values()
        return [order for order in orders if keys & {line["line_item_id"] for line in order["line_items"]}]

    def _check_sold(self, body: dict, invoice_id: str) -> None:
        """The orders of an invoice are those of its customer, and it takes no more than is open there."""
        left = {
            line["line_item_id"]: open_
            for order in self.sold(body)
            if order["customer_id"] == body["customer_id"] and order["status"] not in ("draft", "void")
            for line, open_ in self.open_lines(order, "salesorders", invoice_id)
        }
        for line in body["line_items"]:
            if key := line.get("salesorder_item_id"):
                if key not in left:
                    raise Refusal(400, 4, "Invalid value passed for salesorder_item_id")
                left[key] -= _num(line["quantity"])
                if left[key] < 0:
                    raise Refusal(400, 36026, "Quantity recorded cannot be more than quantity ordered.")

    def sold_as(self, order: dict) -> dict:
        """The record of a customer's order: what is invoiced of it, and with which invoices."""
        lines = [
            {**line, "quantity_invoiced": _num(line["quantity"]) - left, "is_invoiced": left < _num(line["quantity"])}
            for line, left in self.open_lines(order, "salesorders")
        ]
        named = ("invoice_id", "invoice_number", "status", "date", "due_date", "total", "balance")
        invoices = [i for i in self.table("books", "invoices").values() if order in self.sold(i)]
        return {**order, "line_items": lines, "invoices": [{k: i[k] for k in named} for i in invoices]}

    def bill_proposal(self, number: str) -> dict:
        """What stands on the page for a new bill once an order is chosen."""
        order = self.record("books", "purchaseorders", number)
        if order["status"] not in ("open", "partially_billed"):
            raise Refusal(400, 36012, f"This purchase order is {order['status']}.")
        kept = ("item_id", "name", "account_id", "account_name", "description", "rate", "tax_id", "tax_name", "tags")
        lines = [
            {"purchaseorder_item_id": line["line_item_id"], "quantity": left}
            | {key: line[key] for key in (*kept, "project_id", "project_name", "unit") if line.get(key)}
            for line, left in self.open_lines(order)
            if left > 0
        ]
        head = ("vendor_id", "vendor_name", "currency_id", "currency_code", "exchange_rate", "is_inclusive_tax")
        bill = {key: order[key] for key in head}
        bill |= {"reference_number": order["purchaseorder_number"], "adjustment": 0.0, "line_items": lines}
        return {"purchaseorder_ids": [number], "bill": {**bill, "purchaseorders": self.orders_of([number])}}

    def orders_of(self, numbers: list[str]) -> list[dict]:
        """The orders of a bill, as its record names them."""
        orders = [order for n in numbers if (order := self.table("books", "purchaseorders").get(n))]
        return [
            {
                "purchaseorder_id": order["purchaseorder_id"],
                "purchaseorder_number": order["purchaseorder_number"],
                "purchaseorder_date": date.fromisoformat(order["date"]).strftime("%d %b %Y"),
                "purchaseorder_status": order["status"],
            }
            for order in orders
        ]

    def _check_orders(self, body: dict, bill_id: str, had: list[str]) -> None:
        """The orders of a bill are those of its vendor, and it takes no more than is open there."""
        left: dict[str, float] = {}
        for number in body["purchaseorder_ids"]:
            self._known("purchaseorders", number, "Purchase order")
            order = self.table("books", "purchaseorders")[number]
            fits = number in had or order["status"] in ("open", "partially_billed")
            if order["vendor_id"] != body["vendor_id"] or not fits:
                raise Refusal(400, 4, "Invalid value passed for purchaseorder_ids")
            left |= {line["line_item_id"]: open_ for line, open_ in self.open_lines(order, "purchaseorders", bill_id)}
        for line in body["line_items"]:
            if key := line.get("purchaseorder_item_id"):
                if key not in left:
                    raise Refusal(400, 4, "Invalid value passed for purchaseorder_item_id")
                left[key] -= _num(line["quantity"])
                if left[key] < 0:
                    raise Refusal(400, 36022, "Quantity recorded cannot be more than quantity ordered.")

    def _order(self, path: str, body: dict, old: dict | None) -> dict:
        self._must(body, "vendor_id", "date")
        self._known("contacts", body["vendor_id"], "Vendor")
        number = body.get("purchaseorder_number") or (old or {}).get("purchaseorder_number")
        number = number or f"BE-AUTO-{self._number(path):03}"
        if any(row is not old and row["purchaseorder_number"] == number for row in self.table("books", path).values()):
            raise Refusal(400, 13011, f"{number} has already been used.")
        for line in body.get("line_items") or []:
            self._must(line, "account_id")
            if not (line.get("item_id") or line.get("name") or line.get("description")):
                raise Refusal(400, 12020, "Item name or description is mandatory.")
        net, tax = self._lines(body, "rate")
        body.update(
            vendor_name=self._name("contacts", body["vendor_id"], "contact_name"),
            purchaseorder_number=number,
            delivery_date=body.get("delivery_date") or "",
            custom_fields=self._own_fields(body, "purchaseorder"),
            template_name="Standard" if body.get("template_id") else "",
            status=(old or {}).get("status") or "draft",
            is_emailed=(old or body).get("is_emailed", False),
            **self._total(body, net, tax),
        )
        return body

    def _sales_order(self, path: str, body: dict, old: dict | None) -> dict:
        self._must(body, "customer_id", "date")
        self._known("contacts", body["customer_id"], "Customer")
        if old and "estimate_id" in body:
            raise Refusal(400, 8, "Invalid Element estimate_id")
        self._known("estimates", body.get("estimate_id"), "Estimate")
        quote = self.table("books", "estimates").get(body.get("estimate_id") or "", {})
        if quote.get("customer_id", body["customer_id"]) != body["customer_id"]:
            raise Refusal(400, 4, "Invalid value passed for estimate_id")
        if quote and not old and quote["status"] != "accepted":
            raise Refusal(400, -1, "Only accepted quotes can be converted to sales orders.")
        number = body.get("salesorder_number") or (old or {}).get("salesorder_number")
        number = number or f"AU-AUTO-{self._number(path):03}"
        if any(row is not old and row["salesorder_number"] == number for row in self.table("books", path).values()):
            raise Refusal(400, 13011, f"{number} has already been used.")
        net, tax = self._lines(body, "rate")
        body.update(
            customer_name=self._name("contacts", body["customer_id"], "contact_name"),
            salesorder_number=number,
            shipment_date=body.get("shipment_date") or "",
            estimate_id=(old or body).get("estimate_id") or "",
            custom_fields=self._own_fields(body, "salesorder"),
            template_name="Standard" if body.get("template_id") else "",
            status=(old or {}).get("status") or "draft",
            is_emailed=(old or body).get("is_emailed", False),
            **self._total(body, net, tax),
        )
        self._settle(path, body)
        return body

    def order_draft(self, order: dict) -> dict:
        """The mail of an order to a vendor or from a customer."""
        bought, company = "purchaseorder_number" in order, COMPANIES[self.company].name
        number = order["purchaseorder_number" if bought else "salesorder_number"]
        persons = self.table("books", "contacts")[order["vendor_id" if bought else "customer_id"]]["contact_persons"]
        what, day = ("Purchase", order["delivery_date"]) if bought else ("Sales", order["shipment_date"])
        until = f"<p>{'Please' if bought else 'We'} deliver by {day}.</p>" if day else ""
        return {
            "subject": f"{what} Order {number} from {company}",
            "body": f"<p>Dear {persons[0]['first_name']} {persons[0]['last_name']},</p>"
            f"<p>{what} order <b>{number}</b> for {order['currency_code']} {order['total']:,.2f} is attached.</p>"
            f"{until}<p>Regards,<br>{company}</p>",
            "to_contacts": [{**p, "selected": p["is_primary_contact"]} for p in persons],
            "from_emails": [{"user_name": company, "email": "demo@terminal.example", "selected": True}],
            "file_name": f"{number}.pdf",
            "error_list": [],
        }

    def send_order(self, order: dict, body: dict, files: bool) -> None:
        self._must(body, "to_mail_ids", "body")
        names = [d["file_name"] for d in order["documents"]] if files else []
        name = "purchaseorder_number" if "purchaseorder_number" in order else "salesorder_number"
        self.mails.append({**body, name: order[name], "files": names})
        if order["status"] == "draft":
            order["status"] = "open"
            self._settle("purchaseorders" if name == "purchaseorder_number" else "salesorders", order)
        order.update(is_emailed=True, last_modified_time=self._stamp())

    # --- credits against invoices and bills ---

    def set_off(self, path: str, credit: dict, body: dict, day: str) -> None:
        offset, parts = OFFSETS[path], []
        doc, party = offset.doc, f"{offset.party}_id"
        if credit["status"] != "open":
            raise Refusal(400, 12001, f"Only an open {COUNTED[path].lower()} can be applied.")
        self._must(body, doc + "s")
        for part in body[doc + "s"]:
            paid, amount = self.record("books", doc + "s", str(part.get(f"{doc}_id"))), _num(part.get("amount_applied"))
            if amount <= 0:
                raise Refusal(400, 4, "Invalid value passed for amount_applied")
            if paid[party] != credit[party] or paid["currency_id"] != credit["currency_id"]:
                raise Refusal(400, 12002, f"The {doc} is not one of this {offset.party} in this currency.")
            if paid["status"] in ("draft", "void") or amount > paid["balance"] + 0.005:
                raise Refusal(400, 24016, "The amount entered is more than the balance due.")
            parts.append((paid, amount))
        if sum(amount for _, amount in parts) > credit["balance"] + 0.005:
            raise Refusal(400, 12003, "The amount entered is more than the credits available.")
        for paid, amount in parts:
            self.next_id += 1
            credit[offset.entries].append(
                {
                    offset.row_id: str(self.next_id),
                    f"{doc}_id": paid[f"{doc}_id"],
                    f"{doc}_number": paid[f"{doc}_number"],
                    "date": day,
                    "amount": amount,
                }
            )
            self._move(path, credit, paid, amount)

    def _move(self, path: str, credit: dict, paid: dict, amount: float) -> None:
        """This much from the credit to the invoice or bill, or back if it is negative."""
        self._use(path, credit, amount)
        self._use(OFFSETS[path].doc + "s", paid, amount)

    def _use(self, path: str, record: dict, amount: float) -> None:
        """This much less is open there."""
        record["balance"] = round(record["balance"] - amount, 2)
        self._settle(path, record)
        record["last_modified_time"] = self._stamp()

    def undo(self, path: str, credit: dict, row_id: str) -> None:
        offset = OFFSETS[path]
        row = next((r for r in credit[offset.entries] if r[offset.row_id] == row_id), None)
        if row is None:
            raise Refusal(404, 1002, "Resource does not exist.")
        credit[offset.entries].remove(row)
        paid = self.record("books", offset.doc + "s", row[f"{offset.doc}_id"])
        self._move(path, credit, paid, -row["amount"])

    def _release(self, path: str, credit: dict) -> None:
        for row in list(credit[OFFSETS[path].entries]):
            self.undo(path, credit, row[OFFSETS[path].row_id])

    # --- refunds of credits ---

    def refunds(self, path: str, credit: dict | None = None) -> list[dict]:
        """The refunds of one credit, or of all of them."""
        module = MODULES[path]
        rows = self.table("books", f"{path}/refunds").values()
        return [r for r in rows if credit is None or r[module.id_field] == credit[module.id_field]]

    def _must_be_whole(self, path: str, credit: dict) -> None:
        if self.refunds(path, credit):
            raise Refusal(400, 12005, "Refunds are recorded for this credit. Delete them first.")

    def refund(self, path: str, credit: dict, body: dict, old: dict | None = None) -> dict:
        """Pay out what is left of a credit note, or take in what is left of a vendor credit."""
        names, module, party = REFUNDS[path], MODULES[path], OFFSETS[path].party
        if not old and credit["status"] != "open":
            raise Refusal(400, 12001, f"Only an open {COUNTED[path].lower()} can be refunded.")
        self._must(body, "date", "amount", names.account)
        account, amount = str(body[names.account]), round(_num(body["amount"]), 2)
        self._known("chartofaccounts", account, "Account")
        had = old["amount"] if old else 0.0
        if amount <= 0:
            raise Refusal(400, 4, "Invalid value passed for amount")
        if amount > credit["balance"] + had + 0.005:
            raise Refusal(400, 12006, "The refund amount is more than the credits available.")
        self.next_id += 0 if old else 1
        id_field = f"{names.name}_id"
        refund = {
            id_field: old[id_field] if old else str(self.next_id),
            module.id_field: credit[module.id_field],
            module.name_field: credit[module.name_field],
            "customer_name": credit[f"{party}_name"],
            "contact_id": credit[f"{party}_id"],
            "date": body["date"],
            "refund_mode": body.get("refund_mode", ""),
            "reference_number": body.get("reference_number", ""),
            "description": body.get("description", ""),
            "amount": amount,
            "exchange_rate": _num(body.get("exchange_rate")) or credit["exchange_rate"],
            "account_id": account,
            "account_name": self._name("chartofaccounts", account, "account_name"),
        }
        self.table("books", f"{path}/refunds")[refund[id_field]] = refund
        self._use(path, credit, round(amount - had, 2))
        return refund

    def undo_refund(self, path: str, credit: dict, refund: dict) -> None:
        refund_id = refund[f"{REFUNDS[path].name}_id"]
        del self.table("books", f"{path}/refunds")[refund_id]
        self._let_go(refund_id)
        self._use(path, credit, -refund["amount"])

    @staticmethod
    def refund_row(path: str, refund: dict) -> dict:
        """A refund as the lists name it: what it comes to in both currencies, but not from which account."""
        left_out = ("exchange_rate", "account_id", "account_name", "contact_id")
        row = {k: v for k, v in refund.items() if k not in left_out}
        if path == "creditnotes":
            del row["amount"]
        bcy = round(refund["amount"] * refund["exchange_rate"], 2)
        return {**row, "amount_bcy": bcy, "amount_fcy": refund["amount"]}

    def refund_record(self, path: str, refund: dict) -> dict:
        """One refund. Of a credit note neither the account nor the rate is named."""
        left_out = ("exchange_rate", "account_id", "account_name") if path == "creditnotes" else ("customer_name",)
        named = {k: v for k, v in refund.items() if k not in (*left_out, "contact_id", MODULES[path].name_field)}
        if path == "creditnotes":
            return named
        number = self.booked.get((refund["account_id"], refund["vendor_credit_refund_id"]), "")
        return {**named, "imported_transactions": self.imported(number)}

    @staticmethod
    def entries(path: str, credit: dict) -> dict:
        """What a credit was set off against, as the path below its record says it."""
        rows = credit[OFFSETS[path].entries]
        if path == "vendorcredits":
            return {"bills_credited": rows}
        names = ("creditnote_id", "creditnote_number")
        rows = [
            {k: v for k, v in r.items() if k != "amount"}
            | {k: credit[k] for k in names}
            | {"credited_amount": r["amount"]}
            for r in rows
        ]
        return {"invoices_credited": rows}

    # --- mail: nothing leaves this machine, it is only noted ---

    def mail_draft(self, invoice: dict) -> dict:
        number, company = invoice["invoice_number"], COMPANIES[self.company].name
        persons = self.table("books", "contacts")[invoice["customer_id"]]["contact_persons"]
        amount = f"{invoice['currency_code']} {invoice['total']:,.2f}"
        return {
            "subject": f"Invoice {number} from {company}",
            "body": "<style>p {color: #333}</style>"
            f"<p>Dear {persons[0]['first_name']} {persons[0]['last_name']},</p><p>Thank you for your business. "
            f"Invoice <b>{number}</b> is attached.</p><table><tr><td>Amount:</td><td>{amount}</td></tr>"
            f"<tr><td>Due date:</td><td>{invoice['due_date']}</td></tr></table>"
            f'<p><a href="https://portal.terminal.example/{invoice["invoice_id"]}">View invoice</a></p>'
            f"<p>Regards,<br>{company}</p>",
            "to_contacts": [{**p, "selected": p["is_primary_contact"]} for p in persons],
            "to_mails_str": ", ".join(p["email"] for p in persons if p["is_primary_contact"]),
            "cc_mails_list": [{"user_name": "Erika Beispiel", "email": "erika@terminal.example"}],
            "cc_mails_str": "",
            "bcc_mails": [],
            "from_emails": [{"user_name": company, "email": "demo@terminal.example", "selected": True}],
            "attach_pdf": True,
            "file_name": f"{number}.pdf",
            "error_list": [],
        }

    def quote_draft(self, quote: dict) -> dict:
        """The mail of a quote, with only those fields that Zoho documents for it."""
        number, company = quote["estimate_number"], COMPANIES[self.company].name
        persons = self.table("books", "contacts")[quote["customer_id"]]["contact_persons"]
        until = f"<p>It is valid until {quote['expiry_date']}.</p>" if quote["expiry_date"] else ""
        return {
            "subject": f"Estimate {number} from {company}",
            "body": f"<p>Dear {persons[0]['first_name']} {persons[0]['last_name']},</p><p>Thank you for contacting us. "
            f"Estimate <b>{number}</b> for {quote['currency_code']} {quote['total']:,.2f} is attached.</p>{until}"
            f'<p><a href="https://portal.terminal.example/{quote["estimate_id"]}">View estimate</a></p>'
            f"<p>Regards,<br>{company}</p>",
            "to_contacts": [{**p, "selected": p["is_primary_contact"]} for p in persons],
            "from_emails": [{"user_name": company, "email": "demo@terminal.example", "selected": True}],
            "file_name": f"{number}.pdf",
            "error_list": [],
            "customer_id": quote["customer_id"],
        }

    def credit_draft(self, credit: dict) -> dict:
        """The mail of a credit note, with only those fields that Zoho documents for it."""
        number, company = credit["creditnote_number"], COMPANIES[self.company].name
        persons = self.table("books", "contacts")[credit["customer_id"]]["contact_persons"]
        return {
            "subject": f"Credit note {number} from {company}",
            "body": f"<p>Dear {persons[0]['first_name']} {persons[0]['last_name']},</p>"
            f"<p>Credit note <b>{number}</b> for {credit['currency_code']} {credit['total']:,.2f} is attached.</p>"
            f"<p>Regards,<br>{company}</p>",
            "to_contacts": [{**p, "selected": p["is_primary_contact"]} for p in persons],
            "from_emails": [{"user_name": company, "email": "demo@terminal.example", "selected": True}],
            "file_name": f"{number}.pdf",
            "error_list": [],
        }

    def send_credit(self, credit: dict, body: dict) -> None:
        """Whether a draft becomes valid by this is not documented, here it stays one."""
        self._must(body, "to_mail_ids")
        self.mails.append({**body, "creditnote_number": credit["creditnote_number"]})
        self.next_id += 1
        mail = {
            "mailhistory_id": str(self.next_id),
            "from": "demo@terminal.example",
            "to_mail_ids": ", ".join(body["to_mail_ids"]),
            "subject": body.get("subject") or "",
            "date": self.today.isoformat(),
        }
        credit["mailed"].insert(0, mail)
        credit["is_emailed"], credit["last_modified_time"] = True, self._stamp()

    def reminder_draft(self, invoice: dict) -> dict:
        self._remindable(invoice)
        draft, number = self.mail_draft(invoice), invoice["invoice_number"]
        amount = f"{invoice['currency_code']} {invoice['balance']:,.2f}"
        greeting = draft["body"][draft["body"].index("<p>Dear") : draft["body"].index("</p>") + 4]
        return draft | {
            "subject": f"Payment reminder for invoice {number}",
            "body": f"{greeting}<p>You might have missed the payment date. Invoice <b>{number}</b> was due on "
            f"{invoice['due_date']}.</p><p>Open amount: {amount}</p>"
            "<p>If you have already paid, please ignore this reminder.</p>"
            f"<p>Regards,<br>{COMPANIES[self.company].name}</p>",
        }

    @staticmethod
    def _remindable(invoice: dict) -> None:
        if invoice["status"] in ("draft", "void", "paid"):
            raise Refusal(400, 4003, "Reminders can be sent only for open or overdue invoices.")

    def remind(self, invoice: dict, body: dict) -> None:
        self._remindable(invoice)
        self._must(body, "to_mail_ids")
        self.mails.append({**body, "invoice_number": invoice["invoice_number"], "reminder": True})
        invoice["reminders_sent"] = invoice.get("reminders_sent", 0) + 1
        invoice["last_reminder_sent_date"] = date.today().isoformat()
        invoice["last_modified_time"] = self._stamp()

    def send_mail(self, invoice: dict, body: dict, files: bool) -> None:
        self._must(body, "to_mail_ids")
        names = [d["file_name"] for d in invoice["documents"]] if files else []
        self.mails.append({**body, "invoice_number": invoice["invoice_number"], "files": names})
        invoice["is_emailed"] = True
        if invoice["status"] == "draft":
            self.set_status("invoices", invoice["invoice_id"], "sent")
        invoice["last_modified_time"] = self._stamp()

    def send_quote(self, quote: dict, body: dict) -> None:
        self._must(body, "to_mail_ids")
        files = {d["document_id"]: d["file_name"] for d in quote["documents"]}
        if unknown := [d for d in body.get("mail_documents") or [] if d not in files]:
            raise Refusal(400, 1002, f"Document {unknown[0]} does not exist.")
        names = [files[d] for d in body.get("mail_documents") or []]
        self.mails.append({**body, "estimate_number": quote["estimate_number"], "files": names})
        quote["is_emailed"] = True
        if quote["status"] == "draft":
            self.set_status("estimates", quote["estimate_id"], "sent")
        quote["last_modified_time"] = self._stamp()

    # --- what a stored record looks like ---

    def _shape(self, product: str, path: str, body: dict, old: dict | None) -> dict:
        if product == "expense":
            if path == "expensereports":
                return self._ze_report(body, old)
            if path == "advancepayments":
                return self._advance(body, old)
            if path == "trips":
                return self._trip(body, old)
            if path != "expenses":
                raise Refusal(400, 57, "You are not authorized to perform this operation")
            return self._ze_expense(body, old)
        maker = {
            "contacts": self._contact,
            "invoices": self._document,
            "bills": self._document,
            "estimates": self._estimate,
            "purchaseorders": self._order,
            "salesorders": self._sales_order,
            "creditnotes": self._credit,
            "vendorcredits": self._credit,
            "expenses": self._expense,
            "journals": self._journal,
            "vendorpayments": self._payment,
            "customerpayments": self._payment,
            "banktransactions": self._transfer,
            **dict.fromkeys(RECURRING, self._recurring),
            HOURS: self._hours,
            "items": self._item,
            "projects": self._project,
            "chartofaccounts": self._account,
            TAXES: self._tax,
            "fixedassets": self._asset,
            "fixedassettypes": self._asset_type,
        }.get(path)
        if maker is None:
            raise Refusal(400, 5, "Invalid URL Passed")
        if path in (HOURS, "items", "projects", "chartofaccounts", TAXES, "fixedassets", "fixedassettypes"):
            return maker(body, old)
        currency = body.get("currency_id") or f"C-{self.base}"
        self._known("settings/currencies", currency, "Currency")
        body["currency_id"], body["currency_code"] = (
            currency,
            self._name("settings/currencies", currency, "currency_code"),
        )
        usual = 1.0
        if path in RECURRING and body["currency_code"] != self.base:  # what the program leaves to Zoho
            usual = self.table("books", "settings/currencies")[currency]["exchange_rate"]
        body["exchange_rate"] = _num(body.get("exchange_rate")) or usual
        return maker(path, body, old)

    def _number(self, path: str) -> int:
        return len(self.table("books", path)) + 1

    def _contact(self, path: str, body: dict, old: dict | None) -> dict:
        self._must(body, "contact_name", "contact_type")
        for row in self.table("books", "contacts").values():
            if (
                row is not old
                and row["contact_name"] == body["contact_name"]
                and row["contact_type"] == body["contact_type"]
            ):
                raise Refusal(400, 3062, f'The {body["contact_type"]} "{body["contact_name"]}" already exists.')
        main = next((p for p in body.get("contact_persons") or [] if p.get("is_primary_contact")), {})
        return {
            **body,
            "status": (old or {}).get("status", "active"),
            "payment_terms": body.get("payment_terms", 0),
            "payment_terms_label": body.get("payment_terms_label", "Due on Receipt"),
            "custom_fields": self._own_fields(body, "vendor" if body["contact_type"] == "vendor" else "contact"),
            "bank_accounts": (old or {}).get("bank_accounts", []),
            "email": main.get("email", ""),
            "phone": main.get("phone", ""),
            "outstanding_receivable_amount": 0,
            "outstanding_payable_amount": 0,
        }

    def owed(self, contact: dict) -> dict:
        """What is open with a contact and what of its payments and credits is not used yet."""

        def of(path: str, key: str) -> float:
            who = contact["contact_id"]
            mine = (r for r in self.table("books", path).values() if who in (r.get("vendor_id"), r.get("customer_id")))
            return round(sum(r.get(key) or 0 for r in mine if r.get("status") not in ("draft", "void")), 2)

        return {
            "outstanding_receivable_amount": of("invoices", "balance"),
            "outstanding_payable_amount": of("bills", "balance"),
            "unused_credits_receivable_amount": of("customerpayments", "unused_amount") + of("creditnotes", "balance"),
            "unused_credits_payable_amount": of("vendorpayments", "balance") + of("vendorcredits", "balance"),
        }

    def _own_fields(self, body: dict, entity: str) -> list[dict]:
        """Custom fields come back with their label, empty ones not at all."""
        known, out = self.table("books", "settings/fields"), []
        for row in body.get("custom_fields") or []:
            spec = known.get(row["customfield_id"])
            if spec is None or spec["entity"] != entity:
                raise Refusal(400, 15, "Invalid custom field.")
            if spec["data_type"] == "number" and row["value"] and not str(row["value"]).isdigit():
                raise Refusal(400, 15, f"Please enter a valid value for {spec['label']}.")
            if row["value"]:
                out.append({**row, "label": spec["label"]})
        return out

    def _lines(self, body: dict, key: str, id_key: str = "line_item_id", account: str = "") -> tuple[float, float]:
        """Fill in the lines, with the account for those that name none; returns net and tax."""
        self._must(body, "line_items")
        net = tax = 0.0
        gross = bool(body.get("is_inclusive_tax"))
        lines = []
        for order, line in enumerate(body["line_items"], 1):
            line = dict(line)
            if account and not line.get("account_id"):
                line["account_id"] = account
            self._known("chartofaccounts", line.get("account_id"), "Account")
            self._known("settings/taxes", line.get("tax_id"), "Tax")
            amount = (
                _num(line.get("amount")) if key == "amount" else _num(line.get("rate")) * _num(line.get("quantity", 1))
            )
            percent = _num(
                self.table("books", "settings/taxes").get(line.get("tax_id") or "", {}).get("tax_percentage")
            )
            part = amount * percent / (100 + percent) if gross else amount * percent / 100
            part = round(part, 2)
            line.setdefault(id_key, f"L{self.next_id}{order:02}")
            if line.get("project_id"):
                self._known("projects", line["project_id"], "Project")
                line["project_name"] = self._name("projects", line["project_id"], "project_name")
            if any(tag["tag_id"] != data.TAG["tag_id"] for tag in line.get("tags") or []):
                raise Refusal(400, 11, "Invalid reporting tag.")
            if line.get("tags"):
                line["tags"] = [dict(data.TAG)]  # names come back even if only ids were sent
            line.update(
                account_name=self._name("chartofaccounts", line.get("account_id"), "account_name"),
                account_code=self._name("chartofaccounts", line.get("account_id"), "account_code"),
                tax_name=self._name("settings/taxes", line.get("tax_id"), "tax_name"),
                tax_percentage=percent,
                item_total=round(amount - part if gross and key != "amount" else amount, 2),
            )
            net += amount - part if gross else amount
            tax += part
            lines.append(line)
        body["line_items"] = lines
        return round(net, 2), round(tax, 2)

    def _document(self, path: str, body: dict, old: dict | None) -> dict:
        party, number = ("customer", "invoice_number") if path == "invoices" else ("vendor", "bill_number")
        self._must(body, f"{party}_id", "date")
        self._known("contacts", body[f"{party}_id"], party.capitalize())
        if path == "invoices" and not body.get(number):
            body[number] = (old or {}).get(number) or f"RE-AUTO-{self._number(path):03}"
        self._must(body, number)
        for row in self.table("books", path).values():
            if row is not old and row[number] == body[number] and row[f"{party}_id"] == body[f"{party}_id"]:
                raise Refusal(400, 13011, f"{body[number]} has already been used.")
        quote = self._quote_behind(body) if path == "invoices" and old is None else None
        invoice_id = (old or {}).get("invoice_id", str(self.next_id))  # create() has counted already
        hours = self._hours_behind(body, invoice_id) if path == "invoices" else []
        if path == "bills":
            body["purchaseorder_ids"] = [str(n) for n in body.get("purchaseorder_ids") or []]
            self._check_orders(body, (old or {}).get("bill_id", ""), (old or {}).get("purchaseorder_ids") or [])
        else:
            self._check_sold(body, (old or {}).get("invoice_id", ""))
        net, tax = self._lines(body, "rate", account=SALES if party == "customer" else "")
        paid = round(old["total"] - old["balance"], 2) if old else 0.0
        body.update(
            {
                f"{party}_name": self._name("contacts", body[f"{party}_id"], "contact_name"),
                **self._total(body, net, tax),
                "due_date": body.get("due_date") or body["date"],
            }
        )
        body["balance"] = round(body["total"] - paid, 2)
        body["payments"] = (old or {}).get("payments", [])
        body["status"] = (old or {}).get("status") or ("open" if path == "bills" else "draft")
        if path == "invoices":
            body["last_payment_date"] = (old or {}).get("last_payment_date", "")
            body["custom_fields"] = self._own_fields(body, "invoice")
            body["template_name"] = "Standard" if body.get("template_id") else ""
            body["payment_terms"] = (date.fromisoformat(body["due_date"]) - date.fromisoformat(body["date"])).days
            for name, start in (("reminders_sent", 0), ("last_reminder_sent_date", ""), ("is_emailed", False)):
                body[name] = (old or body).get(name, start)
        self._settle(path, body)
        if quote:
            quote.update(status="invoiced", last_modified_time=self._stamp())
        if path == "invoices":
            self._bill_hours(hours, invoice_id)
        return body

    @staticmethod
    def _total(body: dict, net: float, tax: float) -> dict:
        """The sums, with what Zoho takes off or adds for the document as a whole."""
        taken = str(body.get("discount") or 0)
        off = net * _num(taken.strip(" %")) / 100 if "%" in taken else _num(taken)
        if net and body.get("is_discount_before_tax"):
            tax = round(tax * (1 - off / net), 2)
        more = _num(body.get("shipping_charge")) + _num(body.get("adjustment"))
        return {"sub_total": net, "tax_total": tax, "total": round(net - off + tax + more, 2)}

    def _hours_behind(self, body: dict, invoice_id: str) -> list[dict]:
        """The entries of the timesheet an invoice bills: those of its customer, and none twice."""
        out: list[dict] = []
        for line in body.get("line_items") or []:
            for number in line.get("time_entry_ids") or []:
                self._known(HOURS, number, "Time entry")
                entry = self.table("books", HOURS)[number]
                fits = entry["customer_id"] == body["customer_id"] and entry["is_billable"] and entry not in out
                fits = fits and line.get("project_id") in (None, "", entry["project_id"])
                if not fits or (entry["billed_status"] == "invoiced" and entry["invoice_id"] != invoice_id):
                    raise Refusal(400, 4, "Invalid value passed for time_entry_ids")
                out.append(entry)
        return out

    def _bill_hours(self, hours: list[dict], invoice_id: str) -> None:
        """These entries are on this invoice, and no others."""
        for entry in self.table("books", HOURS).values():
            if entry["invoice_id"] == invoice_id:
                entry.update(billed_status="unbilled", invoice_id="")
        for entry in hours:
            entry.update(billed_status="invoiced", invoice_id=invoice_id)

    def _quote_behind(self, body: dict) -> dict | None:
        """The quote an invoice is made from. The invoice must be for the same customer and only once."""
        if not (quote_id := body.get("invoiced_estimate_id")):
            return None
        self._known("estimates", quote_id, "Estimate")
        quote = self.table("books", "estimates")[quote_id]
        if quote["customer_id"] != body["customer_id"] or quote["status"] == "invoiced":
            raise Refusal(400, 4, "Invalid value passed for invoiced_estimate_id")
        return quote

    def _estimate(self, path: str, body: dict, old: dict | None) -> dict:
        self._must(body, "customer_id", "date")
        self._known("contacts", body["customer_id"], "Customer")
        self._known("projects", body.get("project_id"), "Project")
        number = body.get("estimate_number") or (old or {}).get("estimate_number") or f"AN-AUTO-{self._number(path):03}"
        if any(row is not old and row["estimate_number"] == number for row in self.table("books", path).values()):
            raise Refusal(400, 13011, f"{number} has already been used.")
        net, tax = self._lines(body, "rate")
        project = body.pop("project_id", "") or ""
        body.update(
            customer_name=self._name("contacts", body["customer_id"], "contact_name"),
            estimate_number=number,
            expiry_date=body.get("expiry_date") or "",
            project={"project_id": project, "project_name": self._name("projects", project, "project_name")}
            if project
            else {},
            custom_fields=self._own_fields(body, "estimate"),
            template_name="Standard" if body.get("template_id") else "",
            status=(old or {}).get("status") or "draft",
            is_emailed=(old or body).get("is_emailed", False),
            **self._total(body, net, tax),
        )
        self._settle(path, body)
        return body

    def _credit(self, path: str, body: dict, old: dict | None) -> dict:
        offset, prefix = OFFSETS[path], "GS" if path == "creditnotes" else "LG"
        party, name = offset.party, offset.number
        self._must(body, f"{party}_id", *(("date",) if party == "customer" else ()))
        self._known("contacts", body[f"{party}_id"], party.capitalize())
        if party == "vendor" and any(
            not (line.get("name") or line.get("item_id") or line.get("description"))
            for line in body.get("line_items") or []
        ):
            raise Refusal(400, 12020, "Item name or description is mandatory")  # code and words are the real ones
        number = body.get(name) or (old or {}).get(name) or f"{prefix}-AUTO-{self._number(path):03}"
        if any(row is not old and row[name] == number for row in self.table("books", path).values()):
            raise Refusal(400, 13011, f"{number} has already been used.")
        net, tax = self._lines(body, "rate", account=SALES if party == "customer" else "")
        entries = (old or {}).get(offset.entries, [])
        used = round(sum(r["amount"] for r in (*entries, *(self.refunds(path, old) if old else ()))), 2)
        sums = self._total(body, net, tax)
        if sums["total"] < used - 0.005:
            raise Refusal(400, 12004, "The total is less than the credits already applied.")
        draft = bool(body.pop("is_draft", False)) and party == "customer"
        body.setdefault("date", self.today.isoformat())
        body.update(
            {
                f"{party}_name": self._name("contacts", body[f"{party}_id"], "contact_name"),
                name: number,
                **sums,
                "balance": round(sums["total"] - used, 2),
                offset.entries: entries,
                "status": (old or {}).get("status") or ("draft" if draft else "open"),
            }
        )
        if party == "customer":
            body["is_emailed"] = (old or body).get("is_emailed", False)
            body["mailed"] = (old or {}).get("mailed", [])
            body["template_name"] = "Standard" if body.get("template_id") else ""
        self._settle(path, body)
        return body

    def _expense(self, path: str, body: dict, old: dict | None) -> dict:
        self._must(body, "date", "paid_through_account_id")
        self._known("chartofaccounts", body["paid_through_account_id"], "Account")
        net, tax = self._lines(body, "amount")
        first = body["line_items"][0]
        several = len(body["line_items"]) > 1
        body.update(
            account_id=first["account_id"],
            account_name="Split" if several else first["account_name"],
            paid_through_account_name=self._name("chartofaccounts", body["paid_through_account_id"], "account_name"),
            vendor_name=self._name("contacts", body.get("vendor_id"), "contact_name"),
            sub_total=net,
            tax_amount=tax,
            tax_name=first["tax_name"],
            total=round(net + tax, 2),
            status="nonbillable",
            bcy_total=round((net + tax) * body["exchange_rate"], 2),
        )
        return body

    def _recurring(self, path: str, body: dict, old: dict | None) -> dict:
        """What Zoho makes invoices, bills or expenses of by itself, day by day."""
        party = {"recurringinvoices": "customer", "recurringbills": "vendor"}.get(path)
        self._must(body, "recurrence_name", "recurrence_frequency", *([f"{party}_id"] if party else ["account_id"]))
        if path != "recurringinvoices":
            self._must(body, "start_date", "repeat_every")
        if body["recurrence_frequency"] not in ("days", "weeks", "months", "years"):
            raise Refusal(400, 4, "Invalid value passed for recurrence_frequency")
        for row in self.table("books", path).values():
            if row is not old and row["recurrence_name"].lower() == body["recurrence_name"].lower():
                raise Refusal(400, 1001, f"The name {body['recurrence_name']} has already been used.")
        for key, what in (("customer_id", "Customer"), ("vendor_id", "Vendor")):
            self._known("contacts", body.get(key), what)
            if body.get(key):
                body[key.replace("_id", "_name")] = self._name("contacts", body[key], "contact_name")
        if path == "recurringexpenses":
            self._must(body, "amount")
            through = body.get("paid_through_account_id")
            self._known("chartofaccounts", through, "Account")
            body["line_items"] = [{k: body[k] for k in ("account_id", "amount", "tax_id", "tags") if body.get(k)}]
            net, tax = self._lines(body, "amount")
            body.update(
                sub_total=net,
                total=round(net + tax, 2),
                paid_through_account_name=self._name("chartofaccounts", through, "account_name"),
                **{k: body["line_items"][0][k] for k in ("account_name", "tax_name", "tax_percentage")},
            )
        else:
            net, tax = self._lines(body, "rate", account=SALES if party == "customer" else "")
            body.update(self._total(body, net, tax))
        if path == "recurringinvoices":
            body["custom_fields"] = self._own_fields(body, "invoice")
            body["last_sent_date"] = (old or {}).get("last_sent_date", "")
        body["repeat_every"] = int(body.get("repeat_every") or 1)
        body["start_date"] = body.get("start_date") or self.today.isoformat()
        body["end_date"] = body.get("end_date") or ""
        body["status"] = (old or {}).get("status") or "active"
        self._plan_next(path, body)
        return body

    def _plan_next(self, path: str, record: dict) -> None:
        """The next day something is created, and whether there is one at all."""
        start, turn = date.fromisoformat(record["start_date"]), record["recurrence_frequency"]
        day, step = start, 0
        while day < self.today:
            step += record["repeat_every"]
            if turn in ("days", "weeks"):
                day = start + timedelta(days=step * (7 if turn == "weeks" else 1))
            else:
                day = Month.of(start).plus(step * (12 if turn == "years" else 1)).day_like(start)
        over = bool(record["end_date"]) and day.isoformat() > record["end_date"]
        if record["status"] != "stopped":
            record["status"] = "expired" if over else "active"
        record[RECURRING[path][0]] = day.isoformat() if record["status"] == "active" else ""

    def _journal(self, path: str, body: dict, old: dict | None) -> dict:
        self._must(body, "journal_date", "line_items")
        lines = [dict(line) for line in body["line_items"]]
        sums = {
            side: round(sum(_num(ln["amount"]) for ln in lines if ln["debit_or_credit"] == side), 2)
            for side in ("debit", "credit")
        }
        if sums["debit"] != sums["credit"]:
            raise Refusal(400, 11002, "Please ensure that the debit and credits are equal.")
        for order, line in enumerate(lines, 1):
            self._known("chartofaccounts", line.get("account_id"), "Account")
            line.setdefault("line_id", f"J{self.next_id}{order:02}")
            line["account_name"] = self._name("chartofaccounts", line["account_id"], "account_name")
        return {
            **body,
            "line_items": lines,
            "total": sums["debit"],
            "status": "published",
            "journal_type": "both",
            "entry_number": (old or {}).get("entry_number") or str(self._number(path)),
        }

    def _payment(self, path: str, body: dict, old: dict | None) -> dict:
        doc, party = ("invoice", "customer") if path == "customerpayments" else ("bill", "vendor")
        self._must(body, f"{party}_id", "date", "amount")
        self._known("contacts", body[f"{party}_id"], party.capitalize())
        payment_id = old[self.ids["books", path]] if old else str(self.next_id)
        amount, parts, entries, key = _num(body["amount"]), [], {}, f"{doc}_payment_id"
        had: dict[str, float] = {}  # by a payment that is changed: open again before anything is counted
        for part in (old or {}).get(doc + "s") or []:
            had[part[f"{doc}_id"]] = had.get(part[f"{doc}_id"], 0.0) + part["amount_applied"]
            entries[part[key]] = part[f"{doc}_id"]
        if doc == "invoice":  # a line without its entry comes on top of what was there
            twice = [part for part in body.get("invoices") or [] if part.get("invoice_id") in had and key not in part]
            on_top = sum(had[part["invoice_id"]] + _num(part.get("amount_applied")) for part in twice)
            if on_top > amount + 0.005:
                raise Refusal(  # code and words are the real ones
                    400,
                    24015,
                    "The amount entered for individual invoice(s) exceeds the total payment the customer has made. "
                    "Please check and retry.",
                )
        for part in body.get(doc + "s") or []:
            paid = self.record("books", doc + "s", str(part.get(f"{doc}_id")))
            # as the real one: any other name than amount_applied counts as nothing
            applied, balance = _num(part.get("amount_applied")), paid["balance"] + had.get(paid[f"{doc}_id"], 0.0)
            if applied > balance + 0.005:
                raise Refusal(400, 24016, "The amount entered is more than the balance due.")
            self.next_entry += 1
            if key in part and entries.get(part[key]) != paid[f"{doc}_id"]:
                raise Refusal(400, 1002, f"{doc.capitalize()} payment does not exist.")
            if doc == "bill" and key not in part and paid["bill_id"] in had and paid["balance"] <= 0:
                raise Refusal(400, 28011, "The bill has already been paid.")  # the code is the real one
            parts.append(
                {
                    key: part.get(key) or f"E{self.next_entry}",
                    **({"tax_amount_withheld": part["tax_amount_withheld"]} if "tax_amount_withheld" in part else {}),
                    f"{doc}_id": paid[f"{doc}_id"],
                    f"{doc}_number": paid[f"{doc}_number"],
                    "amount_applied": applied,
                    "total": paid["total"],
                    "balance": round(balance - applied, 2),
                }
            )
        if old:
            self._give_back(path, old, payment_id)
        for part in parts:
            paid = self.record("books", doc + "s", part[f"{doc}_id"])
            paid["balance"] = part["balance"]
            paid.setdefault("payments", []).append(
                {
                    "payment_id": payment_id,
                    "date": body["date"],
                    "amount": part["amount_applied"],
                    "payment_mode": body.get("payment_mode"),
                    "paid_through_account_name": self._name(
                        "chartofaccounts", body.get("paid_through_account_id"), "account_name"
                    ),
                }
            )
            self._last_payment(paid)
            self._settle(doc + "s", paid)
        rest = round(amount - sum(p["amount_applied"] for p in parts), 2)
        account = body.get("paid_through_account_id" if doc == "bill" else "account_id") or "A1003"
        body.update(
            {
                f"{party}_name": self._name("contacts", body[f"{party}_id"], "contact_name"),
                doc + "s": parts,
                f"{doc}_numbers": ", ".join(p[f"{doc}_number"] for p in parts),
                "amount": amount,
                "payment_number": (old or {}).get("payment_number") or str(self._number(path)),
                "balance": rest,
                "unused_amount": rest,
            }
        )
        if doc == "bill":
            body.pop("account_id", None)
            body.update(
                paid_through_account_id=account,
                paid_through_account_name=self._name("chartofaccounts", account, "account_name"),
            )
        else:
            body.update(account_id=account, account_name=self._name("chartofaccounts", account, "account_name"))
        return body

    # --- tax rates ---

    def _tax(self, body: dict, old: dict | None) -> dict:
        self._must(body, "tax_name", "tax_percentage")
        if not 0 <= _num(body["tax_percentage"]) <= 100:
            raise Refusal(400, 4, "Invalid value passed for tax_percentage")
        if (kind := body.get("tax_type") or "tax") not in ("tax", "compound_tax"):
            raise Refusal(400, 4, "Invalid value passed for tax_type")
        others = [r for r in self.table("books", TAXES).values() if r is not old and r["status"] == "Active"]
        if any(row["tax_name"].lower() == body["tax_name"].lower() for row in others):
            raise Refusal(400, 1001, f"The tax {body['tax_name']} already exists.")
        more = {key: value for key, value in body.items() if not key.startswith("update_")}
        return {**more, "tax_percentage": _num(body["tax_percentage"]), "tax_type": kind, "status": "Active"}

    def _taxed(self, tax_id: str) -> bool:
        """Whether this rate is on any document."""
        rows = [row for (product, _), rows in self.store.items() if product == "books" for row in rows.values()]
        return any(line.get("tax_id") == tax_id for row in rows for line in row.get("line_items") or [])

    def _replace_rate(self, old: dict, body: dict) -> dict:
        """The rate before is put by, and a new one takes its place on what is to move to it."""
        old["status"] = "Inactive"
        rate = self.create("books", TAXES, body)
        for path in (path for path, asked in MOVED.items() if body.get(asked)):
            for record in list(self.table("books", path).values()):
                lines = [dict(line) for line in record["line_items"]]
                mine = [line for line in lines if line.get("tax_id") == old["tax_id"]]
                if not mine or (path == "invoices" and record["status"] != "draft"):
                    continue
                for line in mine:
                    line["tax_id"] = rate["tax_id"]
                named = {"tax_id": rate["tax_id"]} if record.get("tax_id") else {}  # an expense says it in its head
                self.change("books", path, record[self.ids[("books", path)]], {**record, **named, "line_items": lines})
        return rate

    # --- items, projects and what belongs to them ---

    def _short(self, body: dict, **limits: int) -> None:
        for key, most in limits.items():
            if len(str(body.get(key) or "")) > most:
                raise Refusal(400, 15, f"Please ensure that the {key} has less than {most} characters.")

    def _only(self, path: str, key: str, value, old: dict | None) -> None:
        """Nobody else may have this name."""
        if value and any(row is not old and row.get(key) == value for row in self.table("books", path).values()):
            raise Refusal(400, 1001, f"'{value}' already exists.")

    def _sells(self, item_id: str) -> bool:
        paths = ("invoices", "estimates", "salesorders", "creditnotes", "recurringinvoices")
        records = [record for path in paths for record in self.table("books", path).values()]
        return any(line.get("item_id") == item_id for record in records for line in record.get("line_items") or [])

    def _item(self, body: dict, old: dict | None) -> dict:
        self._must(body, "name", "rate")
        self._short(body, name=100, description=2000)
        self._only("items", "name", body["name"], old)
        self._only("items", "sku", body.get("sku"), old)
        use = body.get("item_type") or "sales"
        if use not in ("sales", "purchases", "sales_and_purchases"):
            raise Refusal(400, 4, "Invalid value passed for item_type")
        if use != "sales":
            self._must(body, "purchase_account_id")
        for key in ("account_id", "purchase_account_id"):
            self._known("chartofaccounts", body.get(key), "Account")
        self._known("contacts", body.get("vendor_id"), "Vendor")
        self._known("settings/taxes", body.get("tax_id"), "Tax")
        account = body.get("account_id") or (SALES if use != "purchases" else "")
        texts = ("sku", "unit", "description", "purchase_description", "purchase_account_id", "vendor_id", "tax_id")
        return {
            "name": body["name"],
            "rate": _num(body["rate"]),
            "status": (old or {}).get("status", "active"),
            "product_type": body.get("product_type") or "goods",
            "item_type": use,
            **{key: body.get(key) or "" for key in (*texts, "hsn_or_sac")},
            "purchase_rate": _num(body.get("purchase_rate")),
            "account_id": account,
            "account_name": self._name("chartofaccounts", account, "account_name"),
            "purchase_account_name": self._name("chartofaccounts", body.get("purchase_account_id"), "account_name"),
            "vendor_name": self._name("contacts", body.get("vendor_id"), "contact_name"),
            "tax_name": self._name("settings/taxes", body.get("tax_id"), "tax_name"),
            # as in the real Zoho: an item that stands alone has a group as well, but no attribute
            "group_id": (old or {}).get("group_id") or f"G{self.next_id}",
            "attribute_name1": "",
            "attribute_option_name1": "",
            "has_variant": False,
        }

    def _account(self, body: dict, old: dict | None) -> dict:
        self._must(body, "account_name", "account_type")
        self._short(body, account_code=50)
        kind, old = body["account_type"], old or {}
        if kind not in (*OWNED, *OWED, "equity", *EARNED, *SPENT):
            raise Refusal(400, 4, "Invalid value passed for account_type")
        for key in ("account_name", "account_code"):
            self._only("chartofaccounts", key, body.get(key), old or None)
        number = old.get("account_id", "")
        if old and kind != old["account_type"] and (old["is_system_account"] or self.is_booked_on(number)):
            raise Refusal(400, 11003, "The type of an account with transactions cannot be changed.")
        parent, currency = body.get("parent_account_id") or "", body.get("currency_id") or f"C-{self.base}"
        self._known("chartofaccounts", parent, "Account")
        self._known("settings/currencies", currency, "Currency")
        if parent and (kind in ("bank", "credit_card") or parent == number):
            raise Refusal(400, 4, "Invalid value passed for parent_account_id")
        if parent and self.table("books", "chartofaccounts")[parent]["account_type"] != kind:
            raise Refusal(400, 11039, "The chosen parent and child accounts should be of the same type.")
        return {
            "account_name": body["account_name"],
            "account_type": kind,
            "account_code": body.get("account_code") or "",
            "description": body.get("description") or "",
            "currency_id": currency,
            "currency_code": self._name("settings/currencies", currency, "currency_code"),
            "parent_account_id": parent,
            "is_active": old.get("is_active", True),
            "is_system_account": old.get("is_system_account", False),
            "can_show_in_ze": bool(body.get("can_show_in_ze")),
        }

    def is_booked_on(self, account_id: str) -> bool:
        """Whether anything was booked on this account or is sold or bought on it."""
        items = self.table("books", "items").values()
        return any(p["account_id"] == account_id for p in self.postings()) or any(
            account_id in (item.get("account_id"), item.get("purchase_account_id")) for item in items
        )

    def _accounts_below(self, account_id: str) -> bool:
        return any(a.get("parent_account_id") == account_id for a in self.table("books", "chartofaccounts").values())

    def exchange_rate(self, currency: dict, body: dict, old: dict | None = None) -> dict:
        """A new rate of a currency, or one that is changed."""
        self._must(body, "effective_date", "rate")
        rows = self.rates.setdefault(currency["currency_id"], [])
        if currency["is_base_currency"]:
            raise Refusal(400, 4, "Exchange rates cannot be added to the base currency.")
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", str(body["effective_date"])):
            raise Refusal(400, 4, "Invalid value passed for effective_date")
        if _num(body["rate"]) <= 0:
            raise Refusal(400, 4, "Invalid value passed for rate")
        if any(row is not old and row["effective_date"] == body["effective_date"] for row in rows):
            raise Refusal(400, 1001, "An exchange rate already exists for this date.")
        self.next_rate += 1
        made = {
            "exchange_rate_id": (old or {}).get("exchange_rate_id") or f"R{self.next_rate}",
            "currency_id": currency["currency_id"],
            "currency_code": currency["currency_code"],
            "effective_date": body["effective_date"],
            "rate": _num(body["rate"]),
        }
        if old:
            rows.remove(old)
        rows.append(made)
        self._rate_of_today(currency)
        return made

    def drop_rate(self, currency: dict, rate: dict) -> None:
        self.rates[currency["currency_id"]].remove(rate)
        self._rate_of_today(currency)

    def _rate_of_today(self, currency: dict) -> None:
        known = [r for r in self.rates[currency["currency_id"]] if r["effective_date"] <= self.today.isoformat()]
        last = max(known, key=lambda r: r["effective_date"], default={"rate": 1.0, "effective_date": ""})
        currency.update(exchange_rate=last["rate"], effective_date=last["effective_date"])

    def people(self, project: dict) -> list[dict]:
        """Who works on a project, with their rates and hours."""
        rows = []
        for row in project.get("users") or []:
            user = self.record("books", "users", row["user_id"])
            known = {"user_name": user["name"], **{key: user[key] for key in ("email", "user_role", "status")}}
            hours = self.worked("project_id", project["project_id"], user_id=row["user_id"])
            rows.append({**row, **known, "is_current_user": user["is_current_user"], **hours})
        return rows

    def _project(self, body: dict, old: dict | None) -> dict:
        self._must(body, "project_name", "customer_id", "billing_type", "user_id")
        self._short(body, project_name=100, description=500)
        self._only("projects", "project_name", body["project_name"], old)
        self._known("contacts", body["customer_id"], "Customer")
        if body["billing_type"] not in BILLED:
            raise Refusal(400, 4, "Invalid value passed for billing_type")
        if body.get("budget_type") and body["budget_type"] not in BUDGETS:
            raise Refusal(400, 4, "Invalid value passed for budget_type")
        customer = self.table("books", "contacts")[body["customer_id"]]
        people = list(body.get("users") or [])  # as in the real Zoho, user_id alone puts nobody on the project
        for row in people:
            self._known("users", row["user_id"], "User")
        tasks: list[dict] = []
        for row in body.get("tasks") or []:
            tasks.append(self.task(row, tasks, old))
        return {
            "project_name": body["project_name"],
            "customer_id": body["customer_id"],
            "customer_name": customer["contact_name"],
            "currency_code": customer["currency_code"],
            "description": body.get("description") or "",
            "status": (old or {}).get("status", "active"),
            "billing_type": body["billing_type"],
            "rate": _num(body.get("rate")),
            "budget_type": body.get("budget_type") or "",
            "budget_amount": _num(body.get("budget_amount")),
            "budget_hours": str(body.get("budget_hours") or ""),
            "tasks": tasks,
            "users": [
                {
                    "user_id": row["user_id"],
                    "rate": _num(row.get("rate")),
                    "budget_hours": str(row.get("budget_hours") or ""),
                    "cost_rate": _num(row.get("cost_rate")),
                }
                for row in people
            ],
            **({"total_hours": old["total_hours"]} if "total_hours" in (old or {}) else {}),
        }

    def task(self, body: dict, others: list[dict], project: dict | None = None) -> dict:
        """A task as it is stored. With its number it is one that the project has already."""
        self._must(body, "task_name")
        self._short(body, task_name=100, description=500)
        if any(row["task_name"] == body["task_name"] for row in others):
            raise Refusal(400, 15005, f"The task '{body['task_name']}' already exists.")
        was: dict = {}
        if number := body.get("task_id"):
            was = next((row for row in (project or {}).get("tasks") or [] if row["task_id"] == number), {})
            if not was:
                raise Refusal(400, 1002, "Task does not exist.")
        else:
            self.next_id += 1
            number = str(self.next_id)
        return {
            "task_id": number,
            "task_name": body["task_name"],
            "description": body.get("description") or "",
            "rate": _num(body.get("rate")),
            "budget_hours": str(body.get("budget_hours") or ""),
            "status": was.get("status", "active"),
            "is_billable": bool(body.get("is_billable", True)),
        }

    def worked(self, key: str, number: str, **more: str) -> dict[str, str]:
        """The hours on a project, a task or by a person; empty without any."""
        rows = [
            entry
            for entry in self.table("books", HOURS).values()
            if entry[key] == number and all(entry[k] == v for k, v in more.items())
        ]

        def spent(*entries: dict) -> str:
            minutes = sum(int(h) * 60 + int(m) for h, m in (entry["log_time"].split(":") for entry in entries))
            return f"{minutes // 60:02}:{minutes % 60:02}"

        billed = [entry for entry in rows if entry["billed_status"] == "invoiced"]
        free = [entry for entry in rows if not entry["is_billable"]]
        waiting = [entry for entry in rows if entry not in billed and entry not in free]
        if not rows:
            return {}
        return {
            "total_hours": spent(*rows),
            "billed_hours": spent(*billed),
            "un_billed_hours": spent(*waiting),
            "non_billable_hours": spent(*free),
        }

    # --- assets ---

    def _how(self, body: dict) -> None:
        """What assets and their types have in common."""
        if body.get("depreciation_percentage") and not 0 <= _num(body["depreciation_percentage"]) <= 100:
            raise Refusal(400, 4, "Invalid value passed for depreciation_percentage")
        for key in ("expense_account_id", "depreciation_account_id", "asset_account_id"):
            self._known("chartofaccounts", body.get(key), "Account")
            if body.get(key):
                body[f"{key[:-3]}_name"] = self._name("chartofaccounts", body[key], "account_name")

    def _asset_type(self, body: dict, old: dict | None) -> dict:
        self._must(body, "fixed_asset_type_name")
        self._only("fixedassettypes", "fixed_asset_type_name", body["fixed_asset_type_name"], old)
        for key in ("depreciation_frequency", "total_life", "computation_type"):
            if old and key in old:
                body.setdefault(key, old[key])  # the real one keeps what it is not told
        self._how(body)
        return body

    def _asset(self, body: dict, old: dict | None) -> dict:
        must = ("asset_name", "fixed_asset_type_id", "asset_account_id", "asset_cost", "asset_purchase_date")
        self._must(body, *must)
        self._known("fixedassettypes", body["fixed_asset_type_id"], "Fixed asset type")
        if old and old["status"] != "draft":
            raise Refusal(400, 120005, f"This asset is {old['status']}. It cannot be edited.")
        self._how(body)
        for key, usual in (
            ("depreciation_start_date", body["asset_purchase_date"]),
            ("dep_start_value", body["asset_cost"]),
            ("salvage_value", 0),
            ("total_life", 0),
            ("depreciation_percentage", 0),
            ("serial_no", ""),
            ("warranty_expiry_date", ""),
            ("description", ""),
            ("notes", ""),
            ("tags", []),
        ):
            body[key] = body.get(key) or usual
        body["fixed_asset_type_name"] = self._name(
            "fixedassettypes", body["fixed_asset_type_id"], "fixed_asset_type_name"
        )
        body["custom_fields"] = self._own_fields(body, "fixed_asset")
        body["status"] = "draft"
        body["asset_number"] = (old or {}).get("asset_number") or f"AN-{self._number('fixedassets')}"
        self._worth(body, [])
        return body

    @staticmethod
    def _worth(asset: dict, history: list[dict]) -> None:
        """What an asset says of itself after these steps."""
        last = history[-1]["current_value"] if history else asset["dep_start_value"]
        written = [row["valuation_date"] for row in history if row["type"] == "depreciation"]
        over = bool(history) and history[-1]["type"] in ("sale", "write_off")
        asset.update(
            history=history,
            current_asset_value=last,
            accumulated_dep_value=0 if over else round(asset["asset_cost"] - last, 2),
            last_depreciation_date=written[-1] if written else "",
            current_quantity=0 if over else 1,
            total_life_basis="months",
        )
        asset.setdefault("associated_transactions", [])

    @staticmethod
    def _step(asset: dict, day: date, kind: str, before: float, after: float, *parts: tuple[str, float]) -> dict:
        return {
            "valuation_id": f"{asset['asset_number']}-{day.isoformat()}-{kind}",
            "valuation_date": day.isoformat(),
            "type": kind,
            "description": "",
            "depreciated_value": round(before - after, 2) if kind == "depreciation" else 0,
            "revise_value": round(after - before, 2),
            "current_value": round(after, 2),
            "accumulated_value": round(asset["asset_cost"] - after, 2) if kind == "depreciation" else 0,
            "is_journal_posted": kind != "acquisition",
            "parts": parts if asset.get("booked", True) else (),
        }

    def _course(self, asset: dict, until: date, exact: bool = False) -> list[dict]:
        """What is written off by the end of each month or year, or also up to this very day."""
        start = date.fromisoformat(asset["depreciation_start_date"])
        value, rest, life = _num(asset["dep_start_value"]), _num(asset["salvage_value"]), int(asset["total_life"] or 0)
        whole, by_rate, out = value - rest, asset["depreciation_method"] == "declining_method", []
        yearly, shared = asset["depreciation_frequency"] == "yearly", asset.get("computation_type") == "prorata_basis"
        told, first, number = value, start if shared else start.replace(day=1), 0
        while value > rest + 0.005 and number < 600:
            number += 1
            end = month_end(first)
            last = min(end, until)
            if last < first or (last < end and not exact):
                break
            share = ((last - first).days + 1) / end.day
            full = value * _num(asset["depreciation_percentage"]) / 1200 if by_rate else whole / (life or 60)
            value = round(max(value - full * share, rest), 2)
            if life and number >= life + (start.day > 1 and shared):
                value = rest  # its time is over
            if not yearly or end.month == 12 or last < end or value <= rest:
                parts = (asset["expense_account_id"], told - value), (asset["depreciation_account_id"], value - told)
                out.append(self._step(asset, last, "depreciation", told, value, *parts))
                told = value
            first = end + timedelta(days=1)
        return out

    def _write_down(self, asset: dict) -> None:
        bought = date.fromisoformat(asset["asset_purchase_date"])
        start = self._step(asset, bought, "acquisition", 0, asset["dep_start_value"])
        self._worth(asset, [start, *self._course(asset, self.today)])
        done = asset["current_asset_value"] <= _num(asset["salvage_value"]) + 0.005
        asset["status"] = "fully_depreciated" if done else "active"

    def asset_lists(self, asset: dict, name: str) -> list[dict]:
        """What was written off so far, the last first, or what will be."""
        if name == "history":
            return [{k: v for k, v in row.items() if k != "parts"} for row in reversed(asset["history"])]
        known = {row["valuation_date"] for row in asset["history"]}
        rows = self._course(asset, self.today.replace(year=self.today.year + 50, day=1))
        left_out = ("parts", "type", "valuation_id", "description", "revise_value", "is_journal_posted")
        return [
            {k: v for k, v in row.items() if k not in left_out} for row in rows if row["valuation_date"] not in known
        ]

    def move_asset(self, asset: dict, action: str, body: dict) -> str:
        in_use = ("active", "fully_depreciated")
        before = {
            "status/active": ("draft",),
            "status/cancel": (*in_use, "sold", "write_off"),
            "status/draft": ("cancelled",),
            "writeoff": in_use,
            "sell": in_use,
        }
        if action not in before:
            raise Refusal(404, 5, "Invalid URL Passed")
        if asset["status"] not in before[action]:
            raise Refusal(400, 120007, f"This asset is {asset['status']}.")
        if action == "status/active":
            self._must(asset, "expense_account_id", "depreciation_account_id", "depreciation_method")
            self._write_down(asset)
            return "The asset has been marked as active."
        if action in ("status/cancel", "status/draft"):
            asset["associated_transactions"], asset["booked"] = [], True
            self._worth(asset, [])
            asset["status"] = "cancelled" if action == "status/cancel" else "draft"
            return f"The asset has been marked as {asset['status']}."
        self._must(body, "expense_account_id", "reason", *(("date",) if action == "writeoff" else ()))
        self._known("chartofaccounts", body["expense_account_id"], "Account")
        if action == "writeoff":
            day, brought, kind = date.fromisoformat(body["date"]), 0.0, "write_off"
        else:
            self._must(body, "invoice_id", "line_item_id")
            invoice = self.record("books", "invoices", str(body["invoice_id"]))
            line = next((ln for ln in invoice["line_items"] if ln["line_item_id"] == body["line_item_id"]), None)
            if (
                invoice["status"] in ("draft", "void")
                or line is None
                or line["account_id"] != asset["asset_account_id"]
            ):
                raise Refusal(400, 120008, "The invoice does not sell this asset.")
            self._not_sold_with(invoice["invoice_id"])
            day, kind = date.fromisoformat(invoice["date"]), "sale"
            brought = round(line["item_total"] * _num(invoice["exchange_rate"]), 2)
            asset["associated_transactions"] = [
                {
                    "transaction_id": invoice["invoice_id"],
                    "transaction_item_id": line["line_item_id"],
                    "entity_type": "invoice",
                    "transaction_number": invoice["invoice_number"],
                    "transaction_date": invoice["date"],
                    "status": invoice["status"],
                    "type": "sale",
                }
            ]
        rows = [asset["history"][0], *self._course(asset, day, exact=kind == "sale")]
        value, cost = rows[-1]["current_value"], asset["asset_cost"]
        if kind == "sale":
            asset["associated_transactions"][0]["amount"] = value  # what left the books, not what was paid
        parts = (
            (asset["asset_account_id"], brought - cost),
            (asset["depreciation_account_id"], cost - value),
            (body["expense_account_id"], value - brought),
        )
        self._worth(asset, [*rows, self._step(asset, day, kind, value, 0, *parts)])
        asset["status"] = "sold" if kind == "sale" else kind
        return "The asset has been sold." if kind == "sale" else "The asset has been written off."

    def _not_sold_with(self, invoice_id: str) -> None:
        for asset in self.table("books", "fixedassets").values():
            if any(row["transaction_id"] == invoice_id for row in asset["associated_transactions"]):
                raise Refusal(400, 120009, "This invoice is associated with a fixed asset.")

    def _hours(self, body: dict, old: dict | None) -> dict:
        """One entry of the timesheet."""
        self._may_change_hours(old)
        self._must(body, "project_id", "task_id", "user_id", "log_date")
        self._known("projects", body["project_id"], "Project")
        self._known("users", body["user_id"], "User")
        project = self.table("books", "projects")[body["project_id"]]
        task = next((row for row in project["tasks"] if row["task_id"] == body["task_id"]), None)
        if task is None:
            raise Refusal(400, 1002, "Task does not exist.")
        if all(row["user_id"] != body["user_id"] for row in self.people(project)):
            text = "This staff is not associated with this project. Hence, this timesheet entry cannot be made."
            raise Refusal(404, 1002, text)
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", body["log_date"]):
            raise Refusal(400, 4, "Invalid value passed for log_date")
        if len(body.get("notes") or "") > 500:
            raise Refusal(400, 15, "Please ensure that the notes has less than 500 characters.")
        begin, end = str(body.get("begin_time") or "").strip(), str(body.get("end_time") or "").strip()
        clock, spent = r"([01]?\d|2[0-3]):[0-5]\d", str(body.get("log_time") or "")
        if begin and end and not spent:
            if not (re.fullmatch(clock, begin) and re.fullmatch(clock, end)):
                raise Refusal(400, 4, "Invalid value passed for begin_time")
            (h1, m1), (h2, m2) = (map(int, text.split(":")) for text in (begin, end))
            minutes = (h2 * 60 + m2) - (h1 * 60 + m1)
            spent = f"{minutes // 60:02}:{minutes % 60:02}"
        else:
            begin = end = " "
            if not re.fullmatch(clock + "|24:00", spent) or spent in ("0:00", "00:00"):
                raise Refusal(400, 4, "Invalid value passed for log_time")
        user = self.table("books", "users")[body["user_id"]]
        return {
            "project_id": body["project_id"],
            "project_name": project["project_name"],
            "customer_id": project["customer_id"],
            "customer_name": project["customer_name"],
            "task_id": body["task_id"],
            "task_name": task["task_name"],
            "user_id": body["user_id"],
            "user_name": user["name"],
            "is_current_user": user["is_current_user"],
            "log_date": body["log_date"],
            "begin_time": begin,
            "end_time": end,
            "log_time": spent,
            "is_billable": bool(body.get("is_billable", task["is_billable"])),
            "billed_status": (old or body).get("billed_status", "unbilled"),
            "invoice_id": (old or {}).get("invoice_id", ""),
            "notes": body.get("notes") or "",
            "timer_started_at": "",
            "timer_duration_in_minutes": "",
            "timesheet_custom_fields": [],
            "cost_rate": _num(body.get("cost_rate")),
        }

    @staticmethod
    def _may_change_hours(entry: dict | None) -> None:
        if entry and entry["billed_status"] == "invoiced":
            raise Refusal(400, 31020, "Time entries that have been invoiced cannot be changed.")

    def _transfer(self, path: str, body: dict, old: dict | None) -> dict:
        if NUMBERS.get(body.get("transaction_type")) != "transaction_id":
            raise Refusal(400, 4, "Invalid value passed for transaction_type")
        self._must(body, "from_account_id", "to_account_id", "amount", "date")
        for key in ("from_account", "to_account"):
            self._known("chartofaccounts", body[f"{key}_id"], "Account")
            body[f"{key}_name"] = self._name("chartofaccounts", body[f"{key}_id"], "account_name")
        return {
            **body,
            "account_id": body["from_account_id"],
            "account_name": body["from_account_name"],
            "payee": "",
            "offset_account_name": body["to_account_name"],
            "status": "manually_added",
            "debit_or_credit": "credit",
        }

    def _ze_expense(self, body: dict, old: dict | None) -> dict:
        if old:
            if old["status"] in ("submitted", "approved", "reimbursed"):
                raise Refusal(400, 3010, "This expense cannot be edited.")
            self._must(body, "line_items")
            body = {**old, **body}
        self._must(body, "date", "merchant_id", "line_items")
        known = {f["customfield_id"]: f.get("label") for f in (old or {}).get("custom_fields") or []}
        body["custom_fields"] = [
            {**f, "label": f.get("label") or known.get(f["customfield_id"]) or CUSTOM.get(f["customfield_id"], "")}
            for f in body.get("custom_fields") or []
        ]
        report = self.table("expense", "expensereports").get(str(body.get("report_id") or ""), {})
        # what employees get back stands on an account of its own, without being asked for it
        through = body.get("paid_through_account_id") or ("A3010" if body.get("is_reimbursable") else "")
        self._known("chartofaccounts", through, "Account")
        lines, total, tax_total = [], 0.0, 0.0
        for order, line in enumerate(body["line_items"], 1):
            self._known("expensecategories", line.get("category_id"), "Category", "expense")
            percent = _num(
                self.table("books", "settings/taxes").get(line.get("tax_id") or "", {}).get("tax_percentage")
            )
            amount = _num(line["amount"])
            tax = 0.0 if body.get("is_inclusive_tax") else round(amount * percent / 100, 2)
            total, tax_total = total + amount, tax_total + tax
            lines.append(
                {
                    "line_item_id": f"Z{self.next_id}{order:02}",
                    **line,
                    "item_total": amount,
                    "category_name": self._name("expensecategories", line["category_id"], "category_name", "expense"),
                    "tax_name": self._name("settings/taxes", line.get("tax_id"), "tax_name"),
                }
            )
        return {
            **body,
            "paid_through_account_id": through,
            "paid_through_account_name": self._name("chartofaccounts", through, "account_name"),
            "line_items": lines,
            "total": round(total + tax_total, 2),
            "sub_total": round(total, 2),
            "merchant_name": self._name("merchants", body["merchant_id"], "merchant_name", "expense"),
            "category_name": lines[0]["category_name"],
            "category_id": lines[0]["category_id"],
            "currency_code": self._name("settings/currencies", body.get("currency_id"), "currency_code"),
            "report_name": report.get("report_name", ""),
            "report_number": report.get("report_number", ""),
            "status": report.get("status", "unreported"),
        }

    # --- reports of Zoho Expense ---

    def in_report(self, report_id: str) -> list[dict]:
        return [e for e in self.table("expense", "expenses").values() if e.get("report_id") == report_id]

    def _put_into(self, report: dict | None, expenses: list[dict]) -> None:
        """What an expense says about its report, also after the report has changed."""
        for row in expenses:
            row.update({key: (report or {}).get(key, "") for key in ("report_id", "report_number", "report_name")})
            row["status"] = report["status"] if report else "unreported"

    def _picked(self, numbers, report_id: str = "") -> list[dict]:
        """These expenses, each in no report yet, or in this one."""
        rows = [self.record("expense", "expenses", str(number).strip()) for number in numbers]
        for row in rows:
            if (row.get("report_id") or "") not in ("", report_id):
                raise Refusal(400, 3012, "The expense is already part of another report.")
        return rows

    def _ze_report(self, body: dict, old: dict | None) -> dict:
        if old and old["status"] not in ("draft", "recalled"):
            raise Refusal(400, 3010, f"This report is {old['status']}. It cannot be edited.")
        given = body.pop("expenses", [])
        body = {**(old or {}), **body}
        self._must(body, "report_name", "start_date", "end_date")
        report_id = old["report_id"] if old else str(self.next_id)
        rows = self._picked([part["expense_id"] for part in given], report_id)
        usual = {} if old else {"report_number": f"ER-{self._number_of_report():05}", "status": "draft"}
        user = next(u for u in self.table("expense", "users").values() if u["is_current_user"])
        report = {
            "description": "",
            "submitter_name": user["name"],
            "submitter_email": user["email"],
            "currency_code": self.base,
            "currency_id": f"C-{self.base}",
            "approver_id": "",
            "approver_name": "",
            **usual,
            **body,
            "report_id": report_id,
        }
        self._put_into(None, self.in_report(report_id))
        self._put_into(report, rows)
        return report

    def _number_of_report(self) -> int:
        numbers = (int(r["report_number"][3:]) for r in self.table("expense", "expensereports").values())
        return max(numbers, default=0) + 1

    def violations(self, report_id: str) -> list[dict]:
        """An invented rule: whatever costs more than 23,000 needs a receipt."""
        return [
            {
                "expense_id": row["expense_id"],
                "violation_type": "receipt_required",
                "message": "A receipt is required for expenses above TZS 23,000.",
            }
            for row in self.in_report(report_id)
            if row["total"] > 23000 and not row["documents"]
        ]

    def handle_report(self, report: dict, action: str, body: dict, form: bool = False) -> str:
        """One of the requests below a report. What it answers is a message only."""
        status, rows = report["status"], self.in_report(report["report_id"])
        if action in ("addexpenses", "removeexpenses", "submit") and status not in ("draft", "recalled"):
            raise Refusal(400, 3013, f"This report is {status}.")
        if action in ("addexpenses", "removeexpenses"):
            if not form or not body.get("expense_ids"):  # the real Zoho does not take them as JSON
                raise Refusal(400, 4, "Invalid value passed for expense_ids")
            picked = self._picked(body["expense_ids"].split(","), report["report_id"])
            self._put_into(report if action == "addexpenses" else None, picked)
            said = "The expenses have been added." if action == "addexpenses" else "The expenses have been removed."
        elif action == "submit":
            if not rows:
                raise Refusal(400, 3014, "The report has no expenses.")
            users = self.table("expense", "users")
            mine = next(u for u in users.values() if u["is_current_user"])
            chosen = body.get("approver_id") or mine["default_approver_id"]
            if not users.get(chosen, {}).get("can_approve"):
                raise Refusal(400, 3015, "This user cannot approve reports.")
            report.update(status="submitted", approver_id=chosen, approver_name=users[chosen]["name"])
            report["submitted_date"] = self.today.isoformat()
            self.mails.append({"report_id": report["report_id"], "to": users[chosen]["email"], **body})
            said = "The report has been submitted."
        elif action == "takeback":
            if status != "submitted":
                raise Refusal(400, 3016, "Only a submitted report can be recalled.")
            report["status"], said = "recalled", "The report has been recalled."
        elif action in ("approve", "reject"):
            if status not in ("submitted", "rejected" if action == "approve" else "approved"):
                raise Refusal(400, 3017, f"This report is {status}. It cannot be approved or rejected.")
            users = self.table("expense", "users")
            if not users.get(report["approver_id"], {}).get("is_current_user"):
                raise Refusal(400, 3018, "You are not the approver of this report.")
            following = report.pop("next_approver_id", "") if action == "approve" else ""
            if following:
                report.update(approver_id=following, approver_name=users[following]["name"], next_approver_name="")
            else:
                report["status"] = "approved" if action == "approve" else "rejected"
            heard = body if form else {}  # the real Zoho drops a reason that comes as JSON
            self.mails.append({"report_id": report["report_id"], "to": report["submitter_email"], **heard})
            said = f"The report has been {'approved' if action == 'approve' else 'rejected'}."
        elif action == "reimburse/cancel":
            if status != "reimbursed":
                raise Refusal(400, 3021, "This report is not reimbursed.")
            if not form or not body.get("comments"):  # as the real Zoho, which does not see it in JSON
                raise Refusal(400, 113037, "Enter the reason for canceling the reimbursement.")
            for row in report.pop("reimbursements", []):
                self._let_go(row["employee_reimbursement_id"])
            report["status"], said = "approved", "The reimbursement has been cancelled."
        else:
            raise Refusal(404, 5, "Invalid URL Passed")
        self._put_into(report, self.in_report(report["report_id"]))
        report["last_modified_time"] = self._stamp()
        return said

    def reimburse(self, report: dict, body: dict) -> dict:
        """Note that the person has got the money back, and book it."""
        if report["status"] != "approved":
            raise Refusal(400, 3019, f"This report is {report['status']}. Only an approved one can be reimbursed.")
        self._must(body, "account_id")
        self._known("chartofaccounts", body["account_id"], "Account")
        due = self.still_owed(report)
        amount = round(_num(body.get("amount", due)), 2)
        if amount <= 0 or amount != due:
            raise Refusal(400, 3020, "The amount is not the one to be reimbursed.")
        self.next_id += 1
        row = {
            "employee_reimbursement_id": str(self.next_id),
            "date": body.get("date") or self.today.isoformat(),
            "amount": amount,
            "bcy_amount": round(amount * (_num(body.get("exchange_rate")) or 1.0), 2),
            "exchange_rate": _num(body.get("exchange_rate")) or 1.0,
            "entity_type": "expense_report",
            "currency_id": report["currency_id"],
            "currency_code": report["currency_code"],
            "reference_number": body.get("reference_number", ""),
            "notes": body.get("notes", ""),
            "account_id": body["account_id"],
        }
        report.update(status="reimbursed", reimbursements=[row], last_modified_time=self._stamp())
        self._put_into(report, self.in_report(report["report_id"]))
        return report

    # --- advances and trips of Zoho Expense ---

    def _me(self) -> dict:
        return next(u for u in self.table("expense", "users").values() if u["is_current_user"])

    def _numbered(self, path: str, key: str, front: str) -> str:
        rows = (str(r.get(key) or "") for r in self.table("expense", path).values())
        return f"{front}{max((int(n[len(front) :]) for n in rows if n.startswith(front)), default=0) + 1:05}"

    def _advance(self, body: dict, old: dict | None) -> dict:
        if old and old["status"] not in IN_HAND and not self.never_asked(old):
            raise Refusal(400, 3031, f"This advance is {old['status']}. It cannot be edited.")
        self._must(body, "date", "amount", "currency_id", "user_id")
        self._known("users", body["user_id"], "User", "expense")
        self._known("settings/currencies", body["currency_id"], "Currency")
        self._known("chartofaccounts", body.get("account_id"), "Account")
        self._known("trips", body.get("trip_id"), "Trip", "expense")
        if len(body.get("notes") or "") > 255 or len(body.get("reference_number") or "") > 50:
            raise Refusal(400, 15, "Please ensure that the text has less characters.")
        user = self.table("expense", "users")[body["user_id"]]
        trip = self.table("expense", "trips").get(body.get("trip_id") or "", {})
        through = body.get("account_id", "" if old else PETTY_CASH)  # Zoho takes one by itself
        kept = {
            k: v
            for k, v in (old or {}).items()
            if k in ("advance_payment_id", "status", "approver_id", "approver_name")
        }
        return {
            "status": "draft" if self.approves_advances else "approved",
            "advance_status": "unreported",
            "reference_number": "",
            "notes": "",
            "trip_id": "",
            "approver_id": "",
            "approver_name": "",
            **kept,
            **body,
            "account_id": through,
            "exchange_rate": _num(body.get("exchange_rate")) or 1.0,
            "user_name": user["name"],
            "user_email": user["email"],
            "currency_code": self._name("settings/currencies", body["currency_id"], "currency_code"),
            "account_name": self._name("chartofaccounts", through, "account_name"),
            "trip_number": trip.get("trip_number", ""),
            "trip_name": trip.get("trip_name", ""),
        }

    def _trip(self, body: dict, old: dict | None) -> dict:
        if old and old["status"] not in IN_HAND:
            raise Refusal(400, 3032, f"This trip is {old['status']}. It cannot be edited.")
        if old:
            if "itineraries" not in body:
                raise Refusal(400, 4, "Invalid value passed for itineraries")
            body = {**old, **body}
        self._must(body, "trip_name", "travel_type")
        if body["travel_type"] not in ("domestic", "international"):
            raise Refusal(400, 4, "Invalid value passed for travel_type")
        if body["travel_type"] == "domestic":
            body = {**body, "destination_country_code": "", "is_visa_required": False}
        elif not re.fullmatch(r"[A-Z]{2}", body.get("destination_country_code") or ""):
            raise Refusal(400, 4, "Invalid value passed for destination_country_code")
        if budget := body.get("budget"):
            self._known("settings/currencies", budget.get("currency_id"), "Currency")
            code = self._name("settings/currencies", budget.get("currency_id"), "currency_code")
            body["budget"] = {"exchange_rate": 1.0, **budget, "currency_code": code}
        known = {row["itinerary_id"] for row in (old or {}).get("itineraries") or []}
        legs, days = [], []
        for number, leg in enumerate(body.get("itineraries") or [], 1):
            mode = leg.get("travel_mode")
            if mode not in LEGS or any(other in leg for other in LEGS if other != mode):
                raise Refusal(400, 4, "Invalid value passed for travel_mode")
            self._must(leg.get(mode) or {}, *LEGS[mode])
            if mode == "flight" and not all(re.fullmatch(r"[A-Z]{3}", leg[mode][k]) for k in LEGS[mode] if "code" in k):
                raise Refusal(400, 4, "Invalid value passed for airport code")
            if leg.get("itinerary_id", "") not in ("", *known):
                raise Refusal(400, 1002, "Itinerary does not exist.")
            days += [day for key, day in leg[mode].items() if key.endswith("_date") and day]
            legs.append({"itinerary_id": f"I{self.next_id}{number:02}", "description": "", **leg})
        me = self._me()
        return {
            "trip_number": self._numbered("trips", "trip_number", "TRIP-"),
            "status": "draft",
            "user_id": me["user_id"],
            "user_name": me["name"],
            "user_email": me["email"],
            "business_purpose": "",
            "approver_id": "",
            "approver_name": "",
            **body,
            "itineraries": legs,
            "start_date": min(days, default=""),
            "end_date": max(days, default=""),
        }

    def handle_step(self, path: str, record: dict, action: str, params: dict, body: dict, form: bool) -> str:
        """Submit, decide, return, close and so on. What it answers is a message only."""
        trip, status = path == "trips", record["status"]
        what, users, me = "trip" if trip else "advance", self.table("expense", "users"), self._me()
        need = {
            "submit": IN_HAND,
            "recall": ("submitted",),
            "approve": ("submitted", "rejected"),
            "reject": ("submitted", "approved"),
            **(
                {"cancel": ("submitted", "approved", "rejected"), "close": ("approved",), "reopen": ("closed",)}
                if trip
                else {"void": ("approved",)}
            ),
        }
        if action not in need:
            raise Refusal(404, 5, "Invalid URL Passed")
        if status not in need[action] or record.get("advance_status") == "reported":
            raise Refusal(400, 3033, f"This {what} is {status}.")
        if action == "submit":
            given = json.loads(body["JSONString"]) if trip and form and "JSONString" in body else params
            chosen = given.get("approver_id") or me["default_approver_id"]
            if not users.get(chosen, {}).get("can_approve"):
                raise Refusal(400, 3015, f"This user cannot approve {what}s.")
            record.update(status="submitted", approver_id=chosen, approver_name=users[chosen]["name"])
            record["submitted_date"] = self.today.isoformat()
        elif action in ("approve", "reject"):
            if record["approver_id"] != me["user_id"]:
                raise Refusal(400, 3018, f"You are not the approver of this {what}.")
            record["status"] = "approved" if action == "approve" else "rejected"
        elif action == "void":
            self._must(body, "date", "account_id")
            self._known("chartofaccounts", body["account_id"], "Account")
            named = {"refund_account_id": body["account_id"], "refund_date": body["date"]}
            texts = {key: body.get(key, "") for key in ("refund_notes", "refund_reference_number")}
            record.update(status="void", refund_amount=record["amount"], **named, **texts)
        else:
            record["status"] = {"recall": "recalled", "cancel": "cancelled", "close": "closed", "reopen": "approved"}[
                action
            ]
        reason = (body if trip and form else params).get("comments", "")
        if action == "cancel" and not reason:
            raise Refusal(400, 3034, "Enter the reason for cancelling the trip.")
        if action == "cancel":  # the real one does that too, and leaves the advances alone
            record.update(start_date=self.today.isoformat(), end_date=self.today.isoformat())
            legs = record.pop("itineraries", None) or []
            record["cancelled_itineraries"] = [{**leg, "status": "cancelled"} for leg in legs]
        self.mails.append({f"{what}_id": record[self.ids[("expense", path)]], "action": action, "comments": reason})
        record["last_modified_time"] = self._stamp()
        return f"The {what} has been updated."

    @staticmethod
    def never_asked(record: dict) -> bool:
        """An advance that Zoho approved at once, as nobody has to. It can still be changed until it is in a report."""
        free = record["status"] == "approved" and record.get("advance_status") == "unreported"
        return free and not record["approver_id"]

    def advances_in(self, report: dict) -> list[dict]:
        """The advances that are set off against this report, and how much of each it has used up."""
        rows = [
            a for a in self.table("expense", "advancepayments").values() if a.get("report_id") == report["report_id"]
        ]
        left, out = sum(e["total"] for e in self.in_report(report["report_id"]) if e["is_reimbursable"]), []
        for row in rows:
            used = min(row["amount"], left)
            left -= used
            named = ("advance_payment_id", "date", "reference_number", "notes", "currency_code", "amount")
            out.append({**{k: row[k] for k in named}, "applied_amount": used, "excess_amount": row["amount"] - used})
        return out

    def still_owed(self, report: dict) -> float:
        """What is left to be reimbursed."""
        back = sum(e["total"] for e in self.in_report(report["report_id"]) if e["is_reimbursable"])
        return round(back - sum(row["applied_amount"] for row in self.advances_in(report)), 2)

    def _take_out(self, report_id: str, numbers: tuple[str, ...] = ()) -> None:
        for row in self.table("expense", "advancepayments").values():
            if row.get("report_id") == report_id and (not numbers or row["advance_payment_id"] in numbers):
                row.update(report_id="", advance_status="unreported", last_modified_time=self._stamp())

    def move_advances(self, report: dict, action: str, body: dict, form: bool) -> list[dict]:
        """Advances into a report or out of it. What goes wrong is only said in a list beside the success."""
        if not form:
            raise Refusal(400, 4, "Invalid value passed for JSONString")
        if action == "advance":
            numbers = [row["advance_payment_id"] for row in json.loads(body["JSONString"])["advances"]]
        else:
            numbers = body["advance_payment_ids"].split(",")
        wrong = []
        for number in numbers:
            row = self.record("expense", "advancepayments", number)
            fits = row["status"] == "approved" and row["currency_code"] == report["currency_code"]
            free = row["advance_status"] == "unreported" if action == "advance" else row.get("report_id")
            if report["status"] not in IN_HAND or not fits or not free or row["user_name"] != report["submitter_name"]:
                wrong.append({"advance_payment_id": number, "message": "The advance cannot be used for this report."})
            elif action == "advance":
                row.update(report_id=report["report_id"], advance_status="reported", last_modified_time=self._stamp())
            else:
                self._take_out(report["report_id"], (number,))
        report["last_modified_time"] = self._stamp()
        return wrong

    # --- the ledger behind the reports ---

    def postings(self) -> list[dict]:
        """Every document as debit and credit in the base currency."""
        out: list[dict] = []

        def post(record: dict, day: str, kind: str, number: str, contact: str, parts: list[tuple[str, float]]) -> None:
            rate = _num(record.get("exchange_rate")) or 1.0
            names = [self._name("chartofaccounts", a, "account_name") for a, _ in parts]
            for i, (account, amount) in enumerate(parts):
                value = round(amount * rate, 2)
                if value:
                    out.append(
                        {
                            "account_id": account,
                            "transaction_id": record[NUMBERS.get(kind, f"{kind}_id")],
                            "transaction_date": day,
                            "transaction_type": kind,
                            "entry_number": number,
                            "payee": contact,
                            "description": record.get("description") or record.get("notes") or "",
                            "offset_account_name": names[0] if i else names[-1],
                            "reference_number": record.get("reference_number", ""),
                            "debit_amount": max(value, 0.0),
                            "credit_amount": max(-value, 0.0),
                        }
                    )

        for r in self.table("books", "invoices").values():
            if r["status"] not in ("draft", "void"):
                parts = [(ln["account_id"], -ln["item_total"]) for ln in r["line_items"]]
                post(
                    r,
                    r["date"],
                    "invoice",
                    r["invoice_number"],
                    r["customer_name"],
                    [("A1200", r["total"]), *parts, ("A3020", -r["tax_total"])],
                )
            if amount := r.get("write_off_amount"):
                post(
                    r,
                    r["write_off_day"],
                    "write_off",
                    r["invoice_number"],
                    r["customer_name"],
                    [("A1200", -amount), ("A2096", amount)],
                )
        for r in self.table("books", "bills").values():
            if r["status"] not in ("draft", "void"):
                parts = [(ln["account_id"], ln["item_total"]) for ln in r["line_items"]]
                post(
                    r,
                    r["date"],
                    "bill",
                    r["bill_number"],
                    r["vendor_name"],
                    [("A3000", -r["total"]), *parts, ("A3020", r["tax_total"])],
                )
        for path, due, sign in (("creditnotes", "A1200", -1), ("vendorcredits", "A3000", 1)):
            offset = OFFSETS[path]
            for r in self.table("books", path).values():
                if r["status"] in ("draft", "void"):
                    continue
                parts = [(ln["account_id"], -sign * ln["item_total"]) for ln in r["line_items"]]
                post(
                    r,
                    r["date"],
                    MODULES[path].id_field.removesuffix("_id"),
                    r[offset.number],
                    r[f"{offset.party}_name"],
                    [(due, sign * r["total"]), *parts, ("A3020", -sign * r["tax_total"])],
                )
            for r in self.refunds(path):
                post(
                    r,
                    r["date"],
                    REFUNDS[path].name,
                    r[offset.number],
                    r["customer_name"],
                    [(due, -sign * r["amount"]), (r["account_id"], sign * r["amount"])],
                )
        for r in self.table("books", "expenses").values():
            share = r["sub_total"] / (sum(_num(ln["amount"]) for ln in r["line_items"]) or 1)
            parts = [(ln["account_id"], round(_num(ln["amount"]) * share, 2)) for ln in r["line_items"]]
            post(
                r,
                r["date"],
                "expense",
                "",
                r["vendor_name"],
                [(r["paid_through_account_id"], -r["total"]), *parts, ("A3020", r["tax_amount"])],
            )
        for r in self.table("books", "journals").values():
            post(
                r,
                r["journal_date"],
                "journal",
                r["entry_number"],
                "",
                [
                    (ln["account_id"], _num(ln["amount"]) * (1 if ln["debit_or_credit"] == "debit" else -1))
                    for ln in r["line_items"]
                ],
            )
        for r in self.table("books", "vendorpayments").values():
            post(
                r,
                r["date"],
                "vendor_payment",
                r["payment_number"],
                r["vendor_name"],
                [("A3000", r["amount"]), (r["paid_through_account_id"], -r["amount"])],
            )
        for r in self.table("books", "customerpayments").values():
            post(
                r,
                r["date"],
                "customer_payment",
                r["payment_number"],
                r["customer_name"],
                [
                    ("A1200", -r["amount"]),
                    (r["account_id"], r["amount"]),
                    # a movement of its own, as in the real one
                    ("A2090", _num(r.get("bank_charges"))),
                    (r["account_id"], -_num(r.get("bank_charges"))),
                ],
            )
        for asset in self.table("books", "fixedassets").values():
            for row in asset["history"]:
                if row["parts"]:
                    kind = f"fixed_asset_{row['type']}"
                    post(asset, row["valuation_date"], kind, asset["asset_number"], "", list(row["parts"]))
        for report in self.table("expense", "expensereports").values():
            for r in report.get("reimbursements") or []:
                if account := r.get("account_id"):
                    parts = [("A3010", r["amount"]), (account, -r["amount"])]
                    post(r, r["date"], "employee_reimbursement", "", report["submitter_name"], parts)
        for r in self.table("expense", "advancepayments").values():
            if r.get("account_id") and r["status"] in ("approved", "void"):  # owed by the person until a report uses it
                parts = [("A3010", r["amount"]), (r["account_id"], -r["amount"])]
                post(r, r["date"], "employee_advance", r["reference_number"], r["user_name"], parts)
            if r["status"] == "void":
                parts = [(r["refund_account_id"], r["amount"]), ("A3010", -r["amount"])]
                post(
                    r, r["refund_date"], "employee_advance_refund", r["refund_reference_number"], r["user_name"], parts
                )
        for r in self.table("books", "banktransactions").values():
            post(
                r,
                r["date"],
                r["transaction_type"],
                "",
                "",
                [(r["to_account_id"], r["amount"]), (r["from_account_id"], -r["amount"])],
            )
        return out

    def movements(self, account_id: str) -> list[dict]:
        """What went in and out of a bank account, in its own currency."""
        account = self.table("books", "chartofaccounts")[account_id]
        currency = self.table("books", "settings/currencies")[account["currency_id"] or f"C-{self.base}"]
        rate = 1.0 if currency["is_base_currency"] else currency["exchange_rate"]

        settled = {number for r in self.reconciliations(account_id) for number in r["holds"]}

        def line(movement: dict) -> dict:
            return self.lines.get(self.booked.get((account_id, movement["transaction_id"]), ""), {})

        return [
            {
                "transaction_id": p["transaction_id"],
                "date": p["transaction_date"],
                "transaction_type": p["transaction_type"],
                "status": line(p).get("status", "manually_added"),
                "imported_transaction_id": line(p).get("transaction_id", ""),
                "reconcile_status": "reconciled" if p["transaction_id"] in settled else "",
                "account_id": account_id,
                "account_name": account["account_name"],
                "currency_code": account["currency_code"],
                "amount": round((p["debit_amount"] + p["credit_amount"]) / rate, 2),
                "debit_or_credit": "debit" if p["debit_amount"] else "credit",
                "payee": p["payee"],
                "description": p["description"],
                "offset_account_name": p["offset_account_name"],
                "reference_number": p["reference_number"],
            }
            for p in self.postings()
            if p["account_id"] == account_id
        ]

    def _balances(self, start: str, end: str) -> dict[str, float]:
        sums: dict[str, float] = {}
        for p in self.postings():
            if start <= p["transaction_date"] <= end:
                sums[p["account_id"]] = sums.get(p["account_id"], 0.0) + p["debit_amount"] - p["credit_amount"]
        return {k: round(v, 2) for k, v in sums.items()}

    def _section(
        self, name: str, sums: dict[str, float], kinds: tuple[str, ...], sign: int, extra: list | None = None
    ) -> dict:
        rows = [
            {
                "name": a["account_name"],
                "account_code": a["account_code"],
                "account_id": a["account_id"],
                "total": round(sign * sums.get(a["account_id"], 0.0), 2),
            }
            for a in self.table("books", "chartofaccounts").values()
            if a["account_type"] in kinds and sums.get(a["account_id"])
        ] + (extra or [])
        return {
            "name": name,
            "total_label": f"Summe {name}",
            "total": round(sum(r["total"] for r in rows), 2),
            "account_transactions": rows,
        }

    def report(self, name: str, params: dict) -> dict:
        start, end = params.get("from_date", ""), params.get("to_date", "")
        custom = params.get("filter_by") == "TransactionDate.CustomDate"
        if not custom and name != "trialbalance":
            # as the real one: another period than asked for, without a word
            start, end = self.today.replace(day=1).isoformat(), self.today.isoformat()
        period, as_of = {"from_date": start, "to_date": end}, {"to_date": end}
        money = ("bank", "cash", "credit_card")
        if name == "profitandloss":
            sums = self._balances(start, end)
            income, cost = (
                self._section("Erlöse", sums, EARNED, -1),
                self._section("Aufwand", sums, SPENT, 1),
            )
            total = round(income["total"] - cost["total"], 2)
            return {
                "profit_and_loss": [
                    {"name": "", "total_label": "Ergebnis", "total": total, "account_transactions": [income, cost]}
                ],
                "page_context": period,
            }
        sums = self._balances("", end)
        if name == "balancesheet":
            kinds = {k: a["account_type"] for k, a in self.table("books", "chartofaccounts").items()}
            left = -sum(v for k, v in sums.items() if kinds[k] in (*EARNED, *SPENT))
            result = {"name": "Laufendes Ergebnis", "total": round(left, 2)}
            assets = self._section("Vermögen", sums, OWNED, 1)
            debts = self._section("Schulden", sums, OWED, -1)
            equity = self._section("Eigenkapital", sums, ("equity",), -1, [result])
            return {
                "balance_sheet": [
                    assets,
                    {
                        "name": "Schulden und Eigenkapital",
                        "total_label": "Summe Schulden und Eigenkapital",
                        "total": round(debts["total"] + equity["total"], 2),
                        "account_transactions": [debts, equity],
                    },
                ],
                "page_context": as_of,
            }
        if name == "trialbalance":
            if custom:  # as the real one: only what moved in the period
                sums = self._balances(start, end)
            # as the real one: all five sections, and in them only accounts with a balance
            groups: dict[str, list] = {name: [] for name in ("Assets", "Liabilities", "Equities", "Income", "Expense")}
            sections = {"liability": "Liabilities", "payable": "Liabilities", "credit": "Liabilities"}
            sections |= {"equity": "Equities", "income": "Income", "expense": "Expense", "sold": "Expense"}
            for a in self.table("books", "chartofaccounts").values():
                if value := sums.get(a["account_id"]):
                    groups[sections.get(a["account_type"].split("_")[-1], "Assets")].append(
                        {
                            "name": a["account_name"],
                            "account_code": a["account_code"],
                            "net_debit_total": max(value, 0.0) or "",
                            "net_credit_total": max(-value, 0.0) or "",
                        }
                    )
            return {
                "trialbalance": [
                    {
                        "name": "Total",  # as the real one, without total_label
                        "net_debit_total": round(sum(max(v, 0) for v in sums.values()), 2),
                        "net_credit_total": round(sum(max(-v, 0) for v in sums.values()), 2),
                        "account_transactions": [{"name": k, "account_transactions": v} for k, v in groups.items()],
                    }
                ],
                "page_context": period if custom else {},
            }
        if name == "cashflow":
            flow = self._section("Zahlungsmittel", self._balances(start, end), money, 1)
            after = self._section("", sums, money, 1)["total"]
            return {
                "cash_flow": [
                    {"name": "Beginning Cash Balance", "total": round(after - flow["total"], 2)},
                    {"name": "Net Change in cash", "total": flow["total"], "account_transactions": [flow]},
                    {"name": "Ending Cash Balance", "total": after},
                ],
                "page_context": period,
            }
        if name == "salesbycustomer":
            rows: dict[str, dict] = {}
            for r in self.table("books", "invoices").values():
                if r["status"] not in ("draft", "void") and start <= r["date"] <= end:
                    row = rows.setdefault(
                        r["customer_id"],
                        {
                            "customer_name": r["customer_name"],
                            "count": 0,
                            "sales": 0.0,
                            "sales_with_tax": 0.0,
                            "currency_code": r["currency_code"],
                        },
                    )
                    row["count"] += 1  # as the real one: currency of the customer, amounts in the one of the books
                    row["sales"] += r["sub_total"] * r["exchange_rate"]
                    row["sales_with_tax"] += r["total"] * r["exchange_rate"]
            return {"sales": list(rows.values()), "page_context": period}
        if name == "taxsummary":
            return {
                "tax": [
                    {**t, "transaction_amount": 0.0, "tax_amount": 0.0}
                    for t in self.table("books", "settings/taxes").values()
                ],
                "page_context": period,
            }
        raise Refusal(404, 5, "Invalid URL Passed")


class _Server(ThreadingHTTPServer):
    def server_bind(self) -> None:
        # HTTPServer also looks up the name of the address, which takes seconds on some machines
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class FakeZoho:
    """The server. Use as a context manager or with start() and stop()."""

    def __init__(self, today: date | None = None):
        self.today = today or date.today()
        self.lock = threading.RLock()
        self.seen: list[Seen] = []
        self.faults: list[Fault] = []
        self.tokens: dict[str, str] = {}  # access token to company
        self.token_requests = 0
        self.token_answer: tuple[int, dict] | None = None
        self.organizations: list[dict] | None = None  # what every login belongs to, instead of its one company
        self.remaining = 4500
        self.stopped = False
        self.books = {c.org_id: Books(key, self.today) for key, c in COMPANIES.items()}
        fake = self

        class Handler(_Handler):
            zoho = fake

        self._server = _Server(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def start(self) -> FakeZoho:
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def stop(self) -> None:
        if self.stopped:
            return
        self.stopped = True
        self._server.shutdown()
        self._server.server_close()

    __enter__ = start

    def __exit__(self, *_exc) -> None:
        self.stop()

    def of(self, company: str) -> Books:
        return self.books[COMPANIES[company].org_id]

    def writes(self) -> list[Seen]:
        return [s for s in self.seen if s.method != "GET"]

    def fault_for(self, method: str, path: str) -> str:
        with self.lock:
            for fault in self.faults:
                if fault.times > 0 and fault.method == method and fault.path in path:
                    fault.times -= 1
                    return fault.kind
        return ""


class _Handler(BaseHTTPRequestHandler):
    zoho: FakeZoho
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args) -> None:
        pass

    def _answer(self, status: int, body, kind: str = "application/json;charset=UTF-8", name: str = "") -> None:
        content = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Rate-Limit-Remaining", str(self.zoho.remaining))
        if name:
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.end_headers()
        self.wfile.write(content)

    def _hang_up(self) -> None:
        self.close_connection = True
        import socket

        self.connection.shutdown(socket.SHUT_RDWR)

    def _payload(self) -> tuple[dict | None, dict]:
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        kind = self.headers.get("Content-Type", "")
        if kind.startswith("application/json"):
            return json.loads(raw), {}
        if kind.startswith("multipart/form-data"):
            message = BytesParser(policy=HTTP).parsebytes(f"Content-Type: {kind}\r\n\r\n".encode() + raw)
            return None, {
                part.get_param("name", header="content-disposition"): (
                    part.get_filename(),
                    part.get_payload(decode=True),
                )
                for part in message.iter_parts()
            }
        if self._is_form():
            return {k: v[0] for k, v in parse_qs(raw.decode()).items()}, {}
        return None, {}

    def _handle(self) -> None:
        if self.zoho.stopped:  # an old connection must not outlive the server
            self._hang_up()
            return
        parts = urlsplit(self.path)
        params = {k: v[0] for k, v in parse_qs(parts.query).items()}
        body, files = self._payload()
        if parts.path == "/oauth/v2/token":
            self._token(body or {})
            return
        product = "expense" if parts.path.startswith("/expense/v1/") else "books"
        path = re.sub(r"^/(books/v3|expense/v1)/", "", parts.path)
        zoho = self.zoho
        fault = zoho.fault_for(self.command, path)
        with zoho.lock:
            zoho.seen.append(Seen(self.command, path, params, body, product, files))
            zoho.remaining -= 1
        if fault == "drop":
            self._hang_up()
            return
        if fault == "empty":
            self._answer(200, b"")
            return
        if fault == "html":
            self._answer(502, b"<html>Bad Gateway</html>", "text/html")
            return
        if fault.startswith("http_"):
            self._answer(int(fault[5:]), {"code": 14 if fault == "http_401" else 1000, "message": "Fault for the test"})
            return
        try:
            with zoho.lock:
                status, answer, name = self._work(product, path, params, body, files)
        except Refusal as exc:
            status, answer, name = exc.status, {"code": exc.code, "message": str(exc)}, ""
        if fault == "lost":
            self._hang_up()
        elif isinstance(answer, bytes):
            self._answer(status, answer, "application/pdf", name)
        else:
            self._answer(status, answer)

    def _is_form(self) -> bool:
        return self.headers.get("Content-Type", "").startswith("application/x-www-form-urlencoded")

    do_GET = do_POST = do_PUT = do_DELETE = _handle

    def _token(self, form: dict) -> None:
        zoho = self.zoho
        with zoho.lock:
            zoho.token_requests += 1
            if zoho.token_answer:
                self._answer(*zoho.token_answer)
                return
            for key, creds in CREDENTIALS.items():
                if (form.get("refresh_token"), form.get("client_id"), form.get("client_secret")) == (
                    creds.refresh_token,
                    creds.client_id,
                    creds.client_secret,
                ):
                    token = f"demo-token-{key}-{zoho.token_requests}-{int(time.time())}"
                    zoho.tokens[token] = key
                    self._answer(200, {"access_token": token, "expires_in": 3600, "token_type": "Bearer"})
                    return
            self._answer(400, {"error": "invalid_client"})

    def _work(self, product: str, path: str, params: dict, body: dict | None, files: dict) -> tuple[int, object, str]:
        zoho = self.zoho
        company = zoho.tokens.get(self.headers.get("Authorization", "").removeprefix("Zoho-oauthtoken "))
        if company is None:
            raise Refusal(401, 14, "Invalid value passed for authtoken.")
        org = (
            params.get("organization_id")
            if product == "books"
            else self.headers.get("X-com-zoho-expense-organizationid")
        )
        if org != COMPANIES[company].org_id:
            raise Refusal(400, 6041, "This user is not associated with the CompanyID/CompanyName.")
        books = zoho.books[org]
        ok = {"code": 0, "message": "success"}
        if path == "organizations":
            own = [{"organization_id": org, "name": COMPANIES[company].name}]
            return 200, {**ok, "organizations": own if zoho.organizations is None else zoho.organizations}, ""
        if path.startswith("reports/"):
            return 200, {**ok, **books.report(path.split("/")[1], params)}, ""
        if path == "bankaccounts":
            return 200, {**ok, "bankaccounts": self._bank_accounts(books), "page_context": {"has_more_page": False}}, ""
        if path == "bankstatements" and self.command == "POST":
            books.import_statement(body or {})
            return 201, {**ok, "message": "Your bank statement has been imported."}, ""
        if path.startswith("bankaccounts/") and (answer := self._statement(books, path.split("/")[1:], body or {})):
            return 200, {**ok, **answer}, ""
        if path == "chartofaccounts/transactions":
            rows = [
                p
                for p in books.postings()
                if p["account_id"] == params.get("account_id")
                and params.get("date_start", "") <= p["transaction_date"] <= params.get("date_end", "9")
            ]
            return (
                200,
                {**ok, **self._page(sorted(rows, key=lambda p: p["transaction_date"]), "transactions", params)},
                "",
            )
        if path.startswith("banktransactions") and (answer := self._bank(books, path, params, body or {})):
            return 200 if self.command == "GET" else 201, {**ok, **answer}, ""
        if path == HOURS or path.startswith(f"{HOURS}/"):
            return self._timesheet(books, path[len(HOURS) + 1 :], params, body or {}, ok)
        if path == "settings/fields" and self.command == "GET":
            rows = [f for f in books.table("books", path).values() if f["entity"] == params.get("entity")]
            return 200, {**ok, "fields": rows}, ""
        if product == "expense" and path == "users" and self.command == "GET":
            return 200, {**ok, **self._page(list(books.table(product, path).values()), "users", params)}, ""
        if path == "fixedassettypes/editpage" and self.command == "GET":  # not documented, the web page uses it
            record = books.record(product, "fixedassettypes", params.get("fixed_asset_type_id", ""))
            named = self._detail(books, MODULES["assettypes"], record)
            return 200, {**ok, "fixed_asset_type": {"total_life_basis": "months", **named}}, ""
        if path == "bills/editpage/frompurchaseorders" and self.command == "GET":
            return 200, {**ok, **books.bill_proposal(params.get("purchaseorder_ids", ""))}, ""
        module, rest = self._module(product, path)
        if module is None:
            raise Refusal(404, 5, "Invalid URL Passed")
        if not rest:
            if self.command == "GET":
                return 200, {**ok, **self._list(books, module, params)}, ""
            if self.command == "POST":
                self._own_number(module, params, body or {}, None)
                record, wrapper = books.create(product, module.path, body or {}), module.wrapper.split("|")[0]
                answer = {"expenses": [record]} if product == "expense" else {module.wrapper: record}
                if module.path in ("expensereports", "advancepayments", "trips", "fixedassets", "fixedassettypes"):
                    answer = {wrapper: self._detail(books, module, record)}
                return 201, {**ok, **answer}, ""
            raise Refusal(405, 5, "Method not allowed")
        record_id, action, wrapper = rest[0], "/".join(rest[1:]), module.wrapper.split("|")[0]
        if module.path in REFUNDS and record_id == "refunds" and self.command == "GET" and not action:
            wanted = params.get("customer_id", "")
            rows = [r for r in books.refunds(module.path) if wanted in ("", r["contact_id"])]
            return 200, {**ok, **self._refund_list(books, module.path, rows, params)}, ""
        record = books.record(product, module.path, record_id)
        if module.path == "fixedassettypes" and self.command == "GET":
            raise Refusal(405, 5, "Method not allowed")
        if self.command == "GET" and not action:
            if params.get("accept") == "pdf":
                return 200, PDF, f"{record.get(module.name_field)}.pdf"
            if module.path == "chartofaccounts":
                return 200, {**ok, **self._detail(books, module, record)}, ""
            return 200, {**ok, wrapper: self._detail(books, module, record)}, ""
        if self.command == "PUT" and not action:
            self._own_number(module, params, body or {}, record)
            record = books.change(product, module.path, record_id, body or {})
            if module.path == "recurringbills":
                return 200, {**ok, "message": "Recurring Bill information has been updated."}, ""
            if module.path in ("fixedassets", "fixedassettypes"):
                record = self._detail(books, module, record)
            return 200, {**ok, wrapper: record}, ""
        if self.command == "DELETE" and not action:
            books.delete(product, module.path, record_id)
            return 200, ok, ""
        if module.path == "expensereports" and action == "validate" and self.command == "GET":
            found = books.violations(record_id)
            return 200, {**ok, "is_valid": not found, "violations": found}, ""
        if module.path == "expensereports" and action == "reimburse" and self.command == "POST":
            books.reimburse(record, body or {})
            return 200, {**ok, "expense_report_reimbursed": self._detail(books, module, record)}, ""
        if module.path == "expensereports" and action in ("advance", "removeadvancepayment") and self.command == "POST":
            return 200, {**ok, "data": books.move_advances(record, action, body or {}, self._is_form())}, ""
        if (
            module.path in ("advancepayments", "trips")
            and not action.startswith("documents")
            and self.command == "POST"
        ):
            said = books.handle_step(module.path, record, action, params, body or {}, self._is_form())
            return 200, {**ok, "message": said}, ""
        if module.path == "expensereports" and self.command == "POST":
            return 200, {**ok, "message": books.handle_report(record, action, body or {}, self._is_form())}, ""
        if module.path == "fixedassets" and self.command == "GET" and action == "history":
            return 200, {**ok, **self._page(books.asset_lists(record, action), "asset_history", params)}, ""
        if module.path == "fixedassets" and self.command == "GET" and action == "forecast":
            return 200, {**ok, "data": books.asset_lists(record, action)}, ""
        if module.path == "fixedassets" and self.command == "POST":
            return 200, {**ok, "message": books.move_asset(record, action, body or {})}, ""
        if module.path == "invoices" and action == "email":
            if self.command == "GET":
                return 200, {**ok, "data": books.mail_draft(record)}, ""
            books.send_mail(record, body or {}, params.get("send_attachment") == "true")
            return 200, {**ok, "message": "Your invoice has been sent."}, ""
        if module.path == "estimates" and action == "email":
            if self.command == "GET":
                return 200, {**ok, **books.quote_draft(record)}, ""
            books.send_quote(record, body or {})
            return 200, {**ok, "message": "Your estimate has been sent."}, ""
        if module.path in FOLLOWED and action == "email":
            if self.command == "GET":
                return 200, {**ok, "data": books.order_draft(record)}, ""
            books.send_order(record, body or {}, params.get("send_attachment") == "true")
            return 200, {**ok, "message": f"Your {COUNTED[module.path].lower()} has been sent."}, ""
        if module.path == "creditnotes" and action == "emailhistory" and self.command == "GET":
            return 200, {**ok, "email_history": record["mailed"]}, ""
        if module.path == "creditnotes" and action == "email":
            if self.command == "GET":
                return 200, {**ok, "data": [books.credit_draft(record)]}, ""
            books.send_credit(record, body or {})
            return 200, {**ok, "message": "Your credit note has been sent."}, ""
        if module.path == "settings/currencies" and action.split("/")[0] == "exchangerates":
            return self._rates(books, record, action.partition("/")[2], params, body or {}, ok)
        if module.path == "projects" and action.split("/")[0] in ("tasks", "users"):
            return self._below_project(books, record, action.split("/"), params, body or {}, ok)
        if module.path in OFFSETS and action.split("/")[0] == OFFSETS[module.path].doc + "s":
            return self._offsets(books, module.path, record, action.partition("/")[2], body or {}, ok)
        if module.path in REFUNDS and action.split("/")[0] == "refunds":
            return self._refunds(books, module.path, record, action.partition("/")[2], params, body or {}, ok)
        if module.path == "invoices" and action == "paymentreminder":
            if self.command == "GET":
                return 200, {**ok, "data": books.reminder_draft(record)}, ""
            books.remind(record, body or {})
            return 200, {**ok, "message": "Your payment reminder has been sent."}, ""
        if action.split("/")[0] in ("attachment", "receipt", "documents") and module.path != "vendorcredits":
            return self._attachment(books, module, record, action, files, ok)
        if self.command == "POST" and action.removeprefix("status/") in (
            "open",
            "void",
            "sent",
            "accepted",
            "declined",
            "active",
            "inactive",
            *(("draft",) if module.path in ("creditnotes", "invoices") else ()),
            *(("stop", "resume") if module.path in RECURRING else ()),
            *(("billed", "cancelled") if module.path == "purchaseorders" else ()),
        ):
            books.set_status(module.path, record_id, action.removeprefix("status/"))
            return 200, ok, ""
        raise Refusal(404, 5, "Invalid URL Passed")

    def _bank(self, books: Books, path: str, params: dict, body: dict) -> dict | None:
        """The movements of the bank accounts and the lines behind them. None for what other records do as well."""
        parts = path.split("/")[1:]
        if self.command == "GET" and not parts:
            wanted = params.get("filter_by", "Status.All").removeprefix("Status.").lower()
            rows = books.bank_rows(params.get("account_id", ""))
            if wanted == "all":
                rows = [r for r in rows if r["status"] not in ("uncategorized", "excluded")]
            else:
                rows = [r for r in rows if r["status"].replace("_", "") == wanted]
            if wanted == "excluded":
                if not params.get("account_id"):
                    raise Refusal(400, 4, "The account does not exist.")
                rows = [{**r, "status": "uncategorized"} for r in rows]  # the real one does not say excluded either
            rows = [r for r in rows if params.get("date_start", "") <= r["date"] <= params.get("date_end", "9")]
            needle = params.get("search_text", "").lower()
            rows = [r for r in rows if any(needle in str(r.get(k) or "").lower() for k in SEARCHED)]
            rows.sort(key=lambda r: r["date"], reverse=params.get("sort_order", "D") == "D")
            return self._page(rows, "banktransactions", params)
        if self.command == "GET" and len(parts) == 1:
            return {"banktransaction": books.movement(parts[0])}
        if parts[:1] == ["uncategorized"] and len(parts) >= 3:
            number, action = parts[1], parts[2]
            line = books.line(number, params, "excluded" if action == "restore" else "uncategorized")
            if self.command == "GET" and action == "match":
                rows = books.suggestions(line, params.get("show_all_transactions") == "true")
                return self._page(rows, "matching_transactions", params)
            if self.command == "POST" and action == "match":
                books.match(line, body)
                return {"message": "The transaction has been matched."}
            if self.command == "POST" and action == "categorize":
                books.categorize(line, "/".join(parts[3:]), body)
                return {"message": "The transaction is now categorized."}
            if self.command == "POST" and action in ("exclude", "restore"):
                line["status"] = "excluded" if action == "exclude" else "uncategorized"
                return {"message": f"The transaction has been {action}d."}
        if self.command == "POST" and parts[1:] in (["unmatch"], ["uncategorize"]):
            books.release(parts[0], params, parts[1])
            return {"message": f"The transaction has been {parts[1].removesuffix('e')}ed."}
        return None

    def _statement(self, books: Books, parts: list[str], body: dict) -> dict | None:
        """The statements and the reconciliations below a bank account."""

        def shown(record: dict, *left_out: str) -> dict:
            last = record is books.reconciliations(record["account_id"])[-1]
            return {**{k: v for k, v in record.items() if k not in ("holds", *left_out)}, "is_last_reconcile": last}

        account_id, *rest = parts
        books._known("chartofaccounts", account_id, "Account")
        if rest == ["statement", "lastimported"] and self.command == "GET":
            return {"statement": books.last_statement(account_id)}
        if rest[:1] == ["statement"] and len(rest) == 2 and self.command == "DELETE":
            books.drop_statement(account_id, rest[1])
            return {"message": "You have successfully deleted the last imported statement."}
        if rest == ["reconciliations"] and self.command == "GET":
            rows = [shown(r, "transactions") for r in books.reconciliations(account_id)]
            return {"reconciliations": rows}
        if rest == ["reconciliations"] and self.command == "POST":
            books.reconcile(account_id, body)
            return {"message": "The reconciliation has been created."}
        if rest[:1] == ["reconciliations"] and len(rest) == 2 and self.command == "GET":
            return {"reconciliation": shown(books.reconciliation(account_id, rest[1]))}
        if rest[:1] == ["reconciliations"] and len(rest) == 2 and self.command == "DELETE":
            books.undo_reconciliation(account_id, rest[1])
            return {"message": "The reconciliation has been deleted."}
        return None

    def _timesheet(self, books: Books, record_id: str, params: dict, body: dict, ok: dict) -> tuple[int, object, str]:
        """The hours below the projects: a list, single entries, and no time of their last change."""

        def shown(entry: dict) -> dict:
            return {k: v for k, v in entry.items() if k not in ("last_modified_time", "documents")}

        if not record_id:
            if self.command == "POST":
                body.pop("billed_status", None)
                made = shown(books.create("books", HOURS, body))
                return 201, {**ok, "message": "Your timesheet entry has been added.", "time_entry": made}, ""
            first, last = params.get("from_date", ""), params.get("to_date", "9")
            rows = [
                shown(entry)
                for entry in books.table("books", HOURS).values()
                if first <= entry["log_date"] <= last
                and params.get("filter_by") in (None, "Date.All", f"Status.{entry['billed_status'].capitalize()}")
                and all(params.get(key, "") in ("", entry[key]) for key in ("user_id", "project_id"))
            ]
            rows.sort(key=lambda entry: entry["log_date"], reverse=True)
            return 200, {**ok, **self._page(rows, "time_entries", params)}, ""
        entry = books.record("books", HOURS, record_id)
        if self.command == "PUT":
            entry = books.change("books", HOURS, record_id, body)
            return 200, {**ok, "message": "Your timesheet entry has been updated.", "time_entry": shown(entry)}, ""
        if self.command == "DELETE":
            books._may_change_hours(entry)
            books.delete("books", HOURS, record_id)
            return 200, {**ok, "message": "Your timesheet entry has been deleted."}, ""
        return 200, {**ok, "time_entry": shown(entry)}, ""

    def _below_project(
        self, books: Books, project: dict, path: list[str], params: dict, body: dict, ok: dict
    ) -> tuple[int, object, str]:
        """The tasks of a project and the people who work on it."""
        about = {key: project[key] for key in ("project_id", "project_name")}
        if path == ["users"] and self.command == "GET":
            if not (rows := books.people(project)):  # what the real Zoho says to this
                raise Refusal(404, 1002, "Project does not exist.")
            return 200, {**ok, **self._page(rows, "users", params)}, ""
        if path[0] != "tasks" or len(path) > 2:
            raise Refusal(405, 5, "Method not allowed")
        tasks = project.setdefault("tasks", [])
        if len(path) == 1 and self.command == "GET":  # the real Zoho answers, but without the documented "tasks"
            return 200, {**ok, "page_context": {"page": 1, "has_more_page": False}}, ""

        def shown(row: dict) -> dict:
            return {**about, **{key: value for key, value in row.items() if key != "budget_hours"}}

        if len(path) == 1 and self.command == "POST":
            body.pop("task_id", None)
            tasks.append(books.task(body, tasks))
            return 201, {**ok, "message": "The task has been added.", "task": shown(tasks[-1])}, ""
        task = next((row for row in tasks if row["task_id"] == path[-1]), None)
        if task is None:
            raise Refusal(404, 1002, "Resource does not exist.")
        if self.command == "PUT":
            others = [row for row in tasks if row is not task]
            tasks[tasks.index(task)] = task = books.task({**body, "task_id": path[1]}, others, project)
        if self.command == "DELETE":
            if books.worked("task_id", task["task_id"]):
                raise Refusal(400, 15006, "Time entries are recorded for this task. It cannot be deleted.")
            tasks.remove(task)
            return 200, {**ok, "message": "The project task has been deleted successfully."}, ""
        return 200, {**ok, "task": shown(task)}, ""

    def _rates(self, books: Books, currency: dict, rate_id: str, params: dict, body: dict, ok: dict) -> tuple:
        """The exchange rates below a currency."""
        rows = books.rates.get(currency["currency_id"]) or []
        if not rate_id and self.command == "GET" and currency["currency_id"] in books.fetched:
            today = {key: currency[key] for key in ("currency_id", "currency_code")}
            today |= {"is_market_closed_rates": False, "rate": books.fetched[currency["currency_id"]]}
            return 200, {**ok, **self._page([today], "exchange_rates", params)}, ""
        if not rate_id and self.command == "GET":
            if not rows:
                raise Refusal(404, 1002, "Resource does not exist.")
            rows = [r for r in rows if r["effective_date"] >= params.get("from_date", "")]
            rows = sorted(rows, key=lambda r: r["effective_date"], reverse=params.get("sort_order") == "D")
            return 200, {**ok, **self._page(rows, "exchange_rates", params)}, ""
        if not rate_id and self.command == "POST":
            books.exchange_rate(currency, body)
            books.entered.add(currency["currency_id"])
            return 201, {**ok, "message": "The exchange rate has been added.", "exchange_rate": 1}, ""
        rate = next((r for r in rows if r["exchange_rate_id"] == rate_id), None)
        if rate is None:
            raise Refusal(404, 1002, "Resource does not exist.")
        if self.command == "PUT":
            books.exchange_rate(currency, body, rate)
            return 200, {**ok, "message": "The exchange rate has been updated."}, ""
        if self.command == "DELETE":
            books.drop_rate(currency, rate)
            return 200, {**ok, "message": "Exchange rate successfully deleted"}, ""
        raise Refusal(405, 5, "Method not allowed")

    @staticmethod
    def _own_number(module, params: dict, body: dict, old: dict | None) -> None:
        """Zoho counts some documents by itself here, so a number of one's own has to be announced."""
        number = body.get(module.name_field) if module.path in COUNTED else None
        if number and number != (old or {}).get(module.name_field):
            if params.get("ignore_auto_number_generation") != "true":
                raise Refusal(400, 4097, f"{COUNTED[module.path]} numbers are generated automatically.")

    def _offsets(self, books: Books, path: str, credit: dict, row_id: str, body: dict, ok: dict) -> tuple:
        if self.command == "GET" and not row_id:
            return 200, {**ok, **books.entries(path, credit)}, ""
        if self.command == "POST" and not row_id:
            books.set_off(path, credit, body, books.today.isoformat())
            return 201, {**ok, "message": "Credits have been applied."}, ""
        if self.command == "DELETE" and row_id:
            books.undo(path, credit, row_id)
            return 200, {**ok, "message": "Credits applied have been deleted."}, ""
        raise Refusal(405, 5, "Method not allowed")

    def _refund_list(self, books: Books, path: str, rows: list[dict], params: dict) -> dict:
        shown = [books.refund_row(path, r) for r in sorted(rows, key=lambda r: r["date"], reverse=True)]
        return self._page(shown, f"{REFUNDS[path].name}s", params)

    def _refunds(
        self, books: Books, path: str, credit: dict, refund_id: str, params: dict, body: dict, ok: dict
    ) -> tuple:
        name, mine = REFUNDS[path].name, books.refunds(path, credit)
        if not refund_id:
            if self.command == "GET":
                return 200, {**ok, **self._refund_list(books, path, mine, params)}, ""
            if self.command == "POST":
                made = books.refund(path, credit, body)
                return 201, {**ok, "message": "The refund has been saved.", name: books.refund_record(path, made)}, ""
            raise Refusal(405, 5, "Method not allowed")
        refund = next((r for r in mine if r[f"{name}_id"] == refund_id), None)
        if refund is None:
            raise Refusal(404, 1002, "Resource does not exist.")
        if self.command == "DELETE":
            books.undo_refund(path, credit, refund)
            return 200, {**ok, "message": "The refund has been deleted."}, ""
        if self.command == "PUT":
            refund = books.refund(path, credit, body, refund)
        return 200, {**ok, name: books.refund_record(path, refund)}, ""

    @staticmethod
    def _module(product: str, path: str):
        for module in MODULES.values():
            if module.product == product and (path == module.path or path.startswith(module.path + "/")):
                rest = path[len(module.path) :].strip("/")
                return module, rest.split("/") if rest else []
        return None, []

    @staticmethod
    def _detail(books: Books, module, record: dict) -> dict:
        if module.path == "settings/currencies":
            return {**record, "auto_exchange_rate_enabled": bool(books.fetched)}
        if module.path == "expensereports":
            rows = books.in_report(record["report_id"])
            total = round(sum(e["total"] for e in rows), 2)
            back = round(sum(e["total"] for e in rows if e["is_reimbursable"]), 2)
            used = books.advances_in(record)
            over = round(sum(row["excess_amount"] for row in used), 2)
            left = round(books.still_owed(record) - over, 2)  # Zoho names it after the reimbursement too
            sums = {"total": total, "reimbursable_total": back, "amount_to_be_reimbursed": left}
            sums |= {"amount_to_be_refunded": over, "advance_total": round(sum(row["amount"] for row in used), 2)}
            sums["advance_payments"] = used
            hidden = ("account_id", "exchange_rate", "reference_number")  # not documented there
            paid = [{k: v for k, v in r.items() if k not in hidden} for r in record.get("reimbursements") or []]
            rows = [{**row, "description": _only_text(row)} for row in rows]
            return {**record, "expenses": rows, "reimbursements": paid, **sums}
        if module.path == "advancepayments":
            report = books.table("expense", "expensereports").get(record.get("report_id") or "")
            used = (
                {row["advance_payment_id"]: row["applied_amount"] for row in books.advances_in(report)}
                if report
                else {}
            )
            named = {f"report_{key}": report[f"report_{key}"] for key in ("id", "number", "name")} if report else {}
            row = (
                {**named, "report_status": report["status"], "amount": used[record["advance_payment_id"]]}
                if report
                else {}
            )
            free = record["status"] in IN_HAND or books.never_asked(record)
            return {**record, "can_edit": free, "expense_reports": [row] if row else []}
        if module.path == "trips":
            paid = [a for a in books.table("expense", "advancepayments").values() if a["status"] != "void"]
            count = sum(a["trip_id"] == record["trip_id"] for a in paid)
            return {**record, "unrefunded_advance_count": count}
        if module.path == "vendorpayments":
            number = books.booked.get((record["paid_through_account_id"], record["payment_id"]), "")
            return {**record, "imported_transactions": books.imported(number)}
        if module.path == "bills":
            return {**record, "purchaseorders": books.orders_of(record["purchaseorder_ids"])}
        if module.path == "salesorders":
            return books.sold_as(record)
        if module.path == "invoices" and (orders := books.sold(record)):
            first = {k: orders[0][k] for k in ("salesorder_id", "salesorder_number")}
            rows = [{k: o[k] for k in first} | {"salesorder_order_status": o["status"]} for o in orders]
            return {**record, **first, "salesorders": rows}
        if module.path == "estimates":  # only the list says it
            return {k: v for k, v in record.items() if k != "is_emailed"}
        if module.path == "creditnotes":
            named = {k: v for k, v in record.items() if k not in UNNAMED}
            return {**named, "updated_time": record["last_modified_time"]}
        if module.path in RECURRING:
            named = {k: v for k, v in record.items() if k not in RECURRING[module.path][1]}
            return _spelled(named, record["line_items"][0]) if module.path == "recurringexpenses" else named
        if module.path == "items":
            return {k: v for k, v in record.items() if k not in ("last_modified_time", "documents")}
        if module.path == "settings/currencies":
            return {k: v for k, v in record.items() if k not in ("exchange_rate", "effective_date")}
        if module.path == "chartofaccounts":
            number = record["account_id"]
            named = {k: v for k, v in record.items() if k != "documents"}
            said = {"is_involved_in_transaction": books.is_booked_on(number)}
            return {**named, **said, "closing_balance": books._balances("", "9").get(number, 0.0)}
        if module.path == TAXES:
            return {k: v for k, v in record.items() if k not in TAX_UNNAMED}
        if module.path == "fixedassettypes":
            return {k: v for k, v in record.items() if k not in ("created_time", "last_modified_time", "documents")}
        if module.path == "fixedassets":
            return {k: v for k, v in record.items() if k not in ASSET_HIDDEN}
        if module.path == "projects":
            named = {k: v for k, v in record.items() if k not in ("last_modified_time", "documents")}
            tasks = [{**row, **books.worked("task_id", row["task_id"])} for row in record.get("tasks") or []]
            hours = books.worked("project_id", record["project_id"]) or {"total_hours": "00:00"}
            return {**hours, **named, "tasks": tasks, "users": books.people(record)}
        if module.path == "vendorcredits":
            refunds = books.refunds(module.path, record)
            total = round(sum(r["amount"] for r in refunds), 2)
            rows = [books.refund_row(module.path, r) for r in refunds]
            return {**record, "vendor_credit_refunds": rows, "total_refunded_amount": total}
        return {**record, **books.owed(record)} if module.path == "contacts" else record

    def _attachment(
        self, books: Books, module, record: dict, action: str, files: dict, ok: dict
    ) -> tuple[int, object, str]:
        kind = action.split("/")[0]
        store = books.files.setdefault((module.path, record[module.id_field]), [])
        if self.command == "GET":
            if module.path == "creditnotes" and kind == "attachment":
                raise Refusal(404, 5, "Invalid URL Passed")
            if not store:
                raise Refusal(404, 1002, "Attachment not found.")
            wanted = action.split("/")[1] if "/" in action else "D1"
            name, content = store[int(wanted[1:]) - 1]
            return 200, content, name
        name_of_field = "receipt" if kind == "receipt" else "attachment"
        if name_of_field not in files:
            raise Refusal(400, 4, f"Invalid value passed for {name_of_field}")
        if kind == "receipt":
            store.clear()
        store.append(files[name_of_field])
        record["documents"] = [
            {"document_id": f"D{i}", "file_name": n, "file_size_formatted": f"{len(c)} B"}
            for i, (n, c) in enumerate(store, 1)
        ]
        return 201, ok, ""

    def _bank_accounts(self, books: Books) -> list[dict]:
        sums = books._balances("", "9")
        rows = [a for a in books.table("books", "chartofaccounts").values() if a["account_type"] in BANKS]

        def waiting(account: dict) -> list[dict]:
            mine = (r for r in books.lines.values() if r["account_id"] == account["account_id"])
            return [r for r in mine if r["status"] == "uncategorized"]

        def balance(account: dict) -> float:
            """In its own currency. What is owed on a credit card is positive, as in the real one."""
            total = sum(
                r["amount"] if r["debit_or_credit"] == "debit" else -r["amount"]
                for r in books.movements(account["account_id"])
            )
            return round(-total if account["account_type"] == "credit_card" else total, 2) + 0.0  # no minus zero

        return [
            {
                **a,
                "balance": balance(a),
                "bcy_balance": sums.get(a["account_id"], 0.0) * (-1 if a["account_type"] == "credit_card" else 1) + 0.0,
                "uncategorized_transactions": len(waiting(a)),
            }
            for a in rows
        ]

    @staticmethod
    def _page(rows: list[dict], key: str, params: dict) -> dict:
        number, size = int(params.get("page", 1)), int(params.get("per_page", 200))
        cut = rows[(number - 1) * size : number * size]
        return {
            key: cut,
            "page_context": {"page": number, "per_page": size, "has_more_page": len(rows) > number * size},
        }

    def _list(self, books: Books, module, params: dict) -> dict:
        rows = list(books.table(module.product, module.path).values())
        if module.path == "expensereports":
            rows = [self._detail(books, module, r) for r in rows]
            for name in (
                "expenses",
                "reimbursements",
                "amount_to_be_reimbursed",
                "advance_total",
                "advance_payments",
                "amount_to_be_refunded",
            ):
                rows = [{k: v for k, v in r.items() if k != name} for r in rows]
        if module.path == "contacts":
            rows = [self._detail(books, module, r) for r in rows]
        if module.path == "advancepayments":
            rows = self._some_advances(books, rows, params)
            params = {k: v for k, v in params.items() if k not in ("status", "filter_by")}
        if module.path == TAXES:  # a rate that was put by is left out
            rows = [r for r in rows if r["status"] == "Active"]
        if module.path == "chartofaccounts":
            names = {r["account_id"]: r["account_name"] for r in rows}
            rows = [{**r, "parent_account_name": names.get(r.get("parent_account_id"), "")} for r in rows]
        for key in ("contact_type", "vendor_id", "customer_id", "report_id", "status"):
            if params.get(key) and (module.path, key) != ("vendorcredits", "vendor_id"):
                rows = [r for r in rows if str(r.get(key)) == params[key]]
        if params.get("account_id"):
            rows = [
                r
                for r in rows
                if params["account_id"] in (r.get("account_id"), r.get("from_account_id"), r.get("to_account_id"))
            ]
        if params.get("contact_name_contains"):
            rows = [r for r in rows if params["contact_name_contains"].lower() in r["contact_name"].lower()]
        if params.get("name_contains"):
            rows = [r for r in rows if params["name_contains"].lower() in r["name"].lower()]
        wanted = params.get("filter_by", "")
        if wanted.startswith("Type.Approval,"):  # what waits for the person who asks
            me = next(u["user_id"] for u in books.table("expense", "users").values() if u["is_current_user"])
            rows, wanted = [r for r in rows if r.get("approver_id") == me], wanted.partition(",")[2]
        wanted = wanted.removeprefix("Type.Trip,")
        if module.path == "chartofaccounts" and wanted not in ("", "AccountType.All"):
            kind = wanted.split(".")[1].lower()
            rows = [
                r
                for r in rows
                if (kind in ("active", "inactive") and r["is_active"] == (kind == "active"))
                or kind in r["account_type"]
            ]
        elif wanted.startswith("Status.") and wanted != "Status.All":
            said = {
                "partiallypaid": "partially_paid",
                "partiallyinvoiced": "partially_invoiced",
                "takenback": "recalled",
            }
            said |= {"fullydepreciated": "fully_depreciated", "writeoff": "write_off", "cancel": "cancelled"}
            name = said.get(wanted[7:].lower(), wanted[7:].lower())
            if name == "unpaid":
                rows = [r for r in rows if r.get("status") in ("sent", "overdue", "partially_paid")]
            else:
                rows = [r for r in rows if str(r.get("status")).lower() == name]
        day = module.dates
        if day and not (module.key == "expenses" and wanted):
            rows = [r for r in rows if params.get("date_start", "") <= str(r.get(day)) <= params.get("date_end", "9")]
        if params.get("search_text"):
            needle = params["search_text"].lower()
            rows = [r for r in rows if any(needle in str(r.get(k) or "").lower() for k in SEARCHED)]
        if column := params.get("sort_column"):
            rows.sort(
                key=lambda r: (isinstance(r.get(column), str), r.get(column) or 0),
                reverse=params.get("sort_order") == "D",
            )
        left_out = {*DETAIL_ONLY, "currency_code"} if module.party else DETAIL_ONLY
        if module.path == "creditnotes":
            left_out = {*DETAIL_ONLY, "invoices", "mailed"}
        if module.path == TAXES:
            left_out = {*DETAIL_ONLY, "created_time", "last_modified_time"}
        slim = [{k: v for k, v in r.items() if k not in left_out} for r in rows]
        if module.path == "settings/currencies" and books.fetched:
            untold = {"exchange_rate": 0.0, "effective_date": ""}
            slim = [row if row["currency_id"] in books.entered else {**row, **untold} for row in slim]
        if module.path == "recurringexpenses":
            slim = [_spelled(row) for row in slim]
        if module.path == "fixedassets":
            slim = [{k: v for k, v in row.items() if k in ASSET_ROW} for row in slim]
        if module.path == "fixedassettypes":
            slim = [{k: v for k, v in row.items() if k in TYPE_ROW} for row in slim]
        if module.key == "ze_expenses":  # the text of the only line stands in the list as well
            slim = [{**row, "description": _only_text(r)} for row, r in zip(slim, rows, strict=True)]
        if module.key in ("bills", "expenses", "invoices", "purchaseorders", "salesorders"):
            slim = [{**row, "has_attachment": bool(r["documents"])} for row, r in zip(slim, rows, strict=True)]
        return self._page(slim, module.list_key.split("|")[0], params)

    @staticmethod
    def _some_advances(books: Books, rows: list[dict], params: dict) -> list[dict]:
        """The list of advances takes its status in two ways, and has one of its own for what became of them."""
        wanted = params.get("status") or params.get("filter_by", "").removeprefix("Status.").lower()
        # The real Zoho is asked for one word and answers with the other.
        wanted = {"unapplied": "unreported", "applied": "reported"}.get(wanted, wanted)
        if wanted not in ("", "all"):
            rows = [r for r in rows if wanted in (r["status"], r["advance_status"])]
        if params.get("type") == "myapproval":
            rows = [r for r in rows if r.get("approver_id") == books._me()["user_id"]]
        return [r for r in rows if params.get("user_id") in (None, r["user_id"])]
