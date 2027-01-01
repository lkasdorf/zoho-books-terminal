"""The entry forms: their fields, their checks and the body each one sends to Zoho.

A form only makes a Plan. Sending is the business of writes.py.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from .api import Request, Upload, ZohoClient
from .config import Company
from .i18n import Text, seconds, t
from .masters import (
    IN_A_REPORT,
    OPEN_REPORTS,
    OWN_FIELDS,
    SOURCE_TYPES,
    Choice,
    Masters,
    advance_label,
    asset_type,
    expense_label,
    own_name,
    report_label,
    tax_active,
    trip_label,
)
from .modules import CANCELLED, IN_USE, MODULES, OPENED, SOURCES, Module, StatusAction
from .months import Month, move, strays
from .taccounts import of_lines
from .values import (
    ACCOUNT_TYPE,
    BILLING,
    BUDGET,
    CYCLE,
    ITEM_USE,
    LEG,
    LEG_NAMES,
    METHOD,
    PACE,
    PRODUCT,
    SHARE,
    TAX,
    TRAVEL,
    InputError,
    clean_path,
    dated_ahead,
    dig,
    file_problem,
    is_linked,
    is_void,
    month_end,
    parse_date,
    parse_mails,
    parse_number,
    round_half_up,
    show,
    show_amount,
    show_date,
    show_percent,
    show_rate,
    to_decimal,
    unpaid,
)
from .writes import (
    LABELS,
    Plan,
    Receipt,
    Search,
    Source,
    Taken,
    Target,
    Trace,
    Traced,
    booked_record,
    differences,
    same_text,
)

ZERO = Decimal(0)


# --- description of the forms -------------------------------------------------


@dataclass(frozen=True)
class FormField:
    key: str
    label: str = Text()
    kind: str = "text"  # text, date, amount, number, rate, lookup, choice, days, count, file, tin, vrn, mails
    required: bool = False
    lookup: str = ""  # list in masters.py
    choices: tuple[tuple[str, str], ...] = Text((), seconds)  # value and label
    default: str = ""  # as typed, in a form that both languages read: "today"
    hint: str = Text("")
    only: tuple[str, ...] = ()  # another field and its values: this one is asked for only then

    @property
    def long(self) -> bool:
        """A text that may have several lines."""
        return self.kind == "text" and self.key in ("description", "notes", "terms", "purchase_description")


def asked(spec: FormField, values: dict) -> bool:
    """Whether the other values leave a question for this field. A line needs those of the head as well."""
    return not spec.only or values.get(spec.only[0]) in spec.only[1:]


@dataclass(frozen=True)
class FormSpec:
    key: str
    title: str = Text()
    module: str
    fields: tuple[FormField, ...]
    lines: tuple[FormField, ...] = ()
    line_title: str = Text("")


PAYMENT_MODES = tuple((m, m) for m in ("Bank Transfer", "Cash", "Credit Card", "M-Pesa", "Cheque", "Bank Remittance"))
TAX_MODE = FormField(
    "tax_mode",
    "Preise sind",
    "choice",
    choices=(("gross", "brutto"), ("net", "netto")),
    hint="Pflicht, sobald eine Zeile Steuer über 0 % hat",
)
CURRENCY = FormField("currency", "Währung", "lookup", True, "currencies")
RATE = FormField("exchange_rate", "Kurs", "rate", hint="Basiswährung je Einheit, bei Basiswährung leer")
TERMS = FormField("payment_terms", "Zahlungsziel", "days", hint="Tage, 0 = sofort fällig")
RECEIPT = FormField("receipt", "Beleg", "file", hint="F4 Dateiauswahl, F10 Zwischenablage, angehängt nach der Buchung")
CONTACT = (
    FormField("contact_name", "Name", required=True),
    FormField("company_name", "Firma"),
    CURRENCY,
    FormField("first_name", "Vorname"),
    FormField("last_name", "Nachname"),
    FormField("email", "Mail"),
    FormField("phone", "Telefon"),
    FormField("website", "Internet"),
    FormField("address", "Straße"),
    FormField("city", "Ort"),
    FormField("country", "Land"),
    FormField("notes", "Notiz"),
)
# Zoho keeps a bank account apart from the contact, so it is booked as a step of its own
TAX_NUMBERS = (
    FormField("tin", "TIN", "tin", hint="9 Ziffern"),
    FormField("vrn", "VRN", "vrn", hint="8 Ziffern und Buchstabe"),
    FormField("tax_number", "Tax Number", hint="Steuernummer in freier Form, zum Beispiel aus dem Ausland"),
)
CUSTOMER = (*CONTACT[:3], *TAX_NUMBERS, *CONTACT[3:])
VENDOR = (
    *CONTACT[:3],
    *TAX_NUMBERS,
    TERMS,
    *CONTACT[3:],
)

SALES_FIELDS = (
    FormField("item", "Artikel", "lookup", lookup="items"),
    FormField("name", "Bezeichnung"),
    FormField("description", "Text"),
    FormField("quantity", "Menge", "number", True, default="1"),
    FormField("rate", "Preis", "number", True),
    FormField("account", "Konto", "lookup", lookup="sales_accounts"),
    FormField("project", "Projekt", "lookup", lookup="projects"),
    FormField("tax", "Steuer", "lookup", lookup="taxes"),
)
ORDERED_FIELDS = tuple(f for f in SALES_FIELDS if f.key != "account")  # no account is documented for an order
BILL_FIELDS = (
    FormField("account", "Konto", "lookup", True, "accounts"),
    FormField("description", "Text"),
    FormField("quantity", "Menge", "number", True, default="1"),
    FormField("rate", "Preis", "number", True),
    FormField("tax", "Steuer", "lookup", lookup="taxes"),
)

# what was ordered needs a name, the bill for it as well
ORDER_FIELDS = (
    FormField("item", "Artikel", "lookup", lookup="bought_items"),
    FormField("name", "Bezeichnung"),
    *BILL_FIELDS,
)

# how often a recurring one comes back, and from when to when
RHYTHM = (
    FormField("repeat_every", "Abstand", "count", True, default="1", hint="3 bei Monaten heißt alle 3 Monate"),
    FormField(
        "recurrence_frequency",
        "Turnus",
        "choice",
        True,
        choices=tuple(CYCLE.items()),
        default="months",
    ),
    FormField("start_date", "Beginn", "date", True),
    FormField("end_date", "Endet am", "date", hint="leer: ohne Ende"),
)
# a report of Zoho Expense
REPORT = (
    FormField("report_name", "Name", required=True),
    FormField("start_date", "Von", "date", True, default="1"),
    FormField("end_date", "Bis", "date", True),
    FormField("description", "Zweck"),
)

SOLD, BOUGHT = ("sales", "sales_and_purchases"), ("purchases", "sales_and_purchases")
ITEM = (
    FormField("name", "Name", required=True),
    FormField("product_type", "Art", "choice", True, choices=tuple(PRODUCT.items())),
    FormField("item_type", "Verwendung", "choice", True, choices=tuple(ITEM_USE.items()), default="sales"),
    FormField("unit", "Einheit", hint="zum Beispiel h, Stück, kg"),
    FormField("sku", "Artikelnummer", hint="gibt es in Zoho nur einmal"),
    FormField("rate", "Verkaufspreis", "number", True, only=("item_type", *SOLD)),
    FormField("account", "Erlöskonto", "lookup", True, "sales_accounts", only=("item_type", *SOLD)),
    FormField("description", "Beschreibung", hint="steht auf Rechnungen, F4 für mehrere Zeilen"),
    FormField("purchase_rate", "Einkaufspreis", "number", only=("item_type", *BOUGHT)),
    FormField("purchase_account", "Aufwandskonto", "lookup", True, "accounts", only=("item_type", *BOUGHT)),
    FormField("purchase_description", "Einkaufstext", only=("item_type", *BOUGHT)),
    FormField("vendor", "Lieferant", "lookup", lookup="vendors", only=("item_type", *BOUGHT)),
    FormField("tax", "Steuer", "lookup", lookup="taxes"),
)

PROJECT = (
    FormField("project_name", "Name", required=True),
    FormField("customer", "Kunde", "lookup", True, "customers"),
    FormField("billing_type", "Abrechnung", "choice", True, choices=tuple(BILLING.items())),
    FormField("project_rate", "Stundensatz", "number", True, only=("billing_type", "based_on_project_hours")),
    FormField("fixed_price", "Festpreis", "amount", True, only=("billing_type", "fixed_cost_for_project")),
    FormField("budget_type", "Budget", "choice", choices=tuple(BUDGET.items()), hint="leer: ohne Budget, F4 Auswahl"),
    FormField("budget_amount", "Budget als Betrag", "amount", True, only=("budget_type", "total_project_cost")),
    FormField("budget_hours", "Budget in Stunden", "number", True, only=("budget_type", "total_project_hours")),
    FormField("description", "Beschreibung"),
)
# whoever works on the project; the others follow with F9
FIRST_PERSON = (
    FormField("user", "Mitarbeiter", "lookup", True, "users", hint="weitere danach mit F9, F4 Auswahl"),
    FormField("user_rate", "Stundensatz", "number", True, only=("billing_type", "based_on_staff_hours")),
    FormField("user_hours", "Budget in Stunden", "number", only=("budget_type", "hours_per_staff")),
)
# Zoho keeps these for its banking module, they stand neither above nor below another account
ALONE = ("bank", "credit_card", "payment_clearing")
# what the balance sheet shows can be kept in another currency
KEPT_IN = tuple(
    kind for kind in ACCOUNT_TYPE if kind not in (*SOURCE_TYPES["other_income"], *SOURCE_TYPES["expense_refund"])
)
ACCOUNT = (
    FormField("account_name", "Name", required=True),
    FormField("account_type", "Art", "choice", True, choices=tuple(ACCOUNT_TYPE.items())),
    FormField("account_code", "Code", hint="Kontonummer, gibt es in Zoho nur einmal"),
    FormField(
        "parent",
        "Übergeordnet",
        "lookup",
        lookup="parent_accounts",
        hint="ein Konto derselben Art, leer: keines",
        only=("account_type", *(kind for kind in ACCOUNT_TYPE if kind not in ALONE)),
    ),
    FormField("currency", "Währung", "lookup", True, "currencies", only=("account_type", *KEPT_IN)),
    FormField("description", "Beschreibung"),
)
YES_NO = (("yes", "ja"), ("no", "nein"))
# a trip of Zoho Expense and its parts. Zoho calls the same things differently for a flight, a hotel and so on
TRIP = (
    FormField("trip_name", "Name", required=True),
    FormField("travel_type", "Art", "choice", True, choices=tuple(TRAVEL.items()), default="domestic"),
    FormField(
        "country",
        "Zielland",
        required=True,
        hint="zwei Buchstaben, zum Beispiel KE",
        only=("travel_type", "international"),
    ),
    FormField(
        "visa", "Visum nötig", "choice", True, choices=YES_NO, default="no", only=("travel_type", "international")
    ),
    FormField("business_purpose", "Zweck"),
    FormField("budget_amount", "Budget", "amount"),
    FormField("currency", "Währung", "lookup", lookup="currencies", hint="des Budgets"),
    RATE,
)
RIDES = ("flight", "car", "train", "bus", "ferry")
LEGS = (
    FormField("mode", "Art", "choice", True, choices=tuple(LEG.items())),
    FormField("origin", "Von", required=True, hint="beim Flug der Flughafen, zum Beispiel DAR", only=("mode", *RIDES)),
    FormField(
        "destination", "Nach", required=True, hint="beim Flug der Flughafen, zum Beispiel NBO", only=("mode", *RIDES)
    ),
    FormField("place", "Ort", required=True, only=("mode", "hotel")),
    FormField("from_day", "Beginn", "date", True),
    FormField("to_day", "Letzter Tag", "date", True, only=("mode", "hotel", "car")),
    FormField("description", "Text"),
)
TASK = (
    FormField("task_name", "Aufgabe", required=True),
    FormField("rate", "Stundensatz", "number", True, only=("billing_type", "based_on_task_hours")),
    FormField("budget_hours", "Budget in Stunden", "number", only=("budget_type", "hours_per_task")),
    FormField("billable", "Abrechenbar", "choice", True, choices=YES_NO, default="yes"),
    FormField("description", "Text"),
)

TAX_RATE = (
    FormField("tax_name", "Name", required=True),
    FormField("tax_percentage", "Prozent", "number", True, hint="zum Beispiel 18 oder 7,5"),
    FormField(
        "tax_type",
        "Art",
        "choice",
        True,
        choices=tuple(TAX.items()),
        default="tax",
        hint="zusammengesetzt: kommt auf den Preis samt den anderen Steuern",
    ),
)
# Zoho asks the same before it changes a rate that is in use
TAX_MOVES = FormField(
    "moves",
    "Umstellen",
    "choice",
    True,
    choices=(("no", "nichts"), ("yes", "Entwürfe und Wiederkehrendes")),
    hint="was den geänderten Steuersatz mit übernimmt",
)
# how an asset is written down; its type brings all of this along
BY_RATE, BY_LIFE = "declining_method", "straight_line"
DEPRECIATION = (
    FormField("depreciation_method", "Abschreibung", "choice", True, choices=tuple(METHOD.items())),
    FormField("depreciation_percentage", "Satz in Prozent", "number", True, only=("depreciation_method", BY_RATE)),
    FormField("depreciation_frequency", "Turnus", "choice", True, choices=tuple(PACE.items())),
    FormField("total_life", "Nutzungsdauer", "count", hint="Monate, 60 = 5 Jahre"),
    FormField(
        "computation_type", "Berechnung", "choice", choices=tuple(SHARE.items()), hint="erster und letzter Zeitraum"
    ),
    FormField("expense_account", "Aufwand auf", "lookup", True, "cost_accounts"),
    FormField("depreciation_account", "Wertberichtigung", "lookup", True, "asset_accounts"),
)
ASSET = (
    FormField("asset_name", "Name", required=True),
    FormField("type", "Anlagenart", "lookup", True, "asset_types", hint="füllt die Abschreibung aus, F4 Auswahl"),
    FormField("asset_account", "Anlagekonto", "lookup", True, "asset_accounts", hint="Konto, auf dem der Kauf steht"),
    FormField("asset_purchase_date", "Gekauft am", "date", True),
    FormField("asset_cost", "Anschaffungskosten", "amount", True, hint="in der Basiswährung"),
    *DEPRECIATION[:5],
    FormField("depreciation_start_date", "Abschreibung ab", "date", True),
    FormField("dep_start_value", "Startwert", "amount", hint="leer: die Anschaffungskosten"),
    FormField("salvage_value", "Restwert", "amount", hint="bleibt am Ende stehen"),
    *DEPRECIATION[5:],
    FormField("serial_no", "Seriennummer"),
    FormField("warranty_expiry_date", "Garantie bis", "date"),
    FormField("description", "Beschreibung"),
    FormField("notes", "Notiz"),
)
# of a type they are only what its assets start with, so none of them is a must
ASSET_TYPE = (
    FormField("fixed_asset_type_name", "Name", required=True),
    *(
        FormField(f.key, vars(f)["label"], f.kind, False, f.lookup, vars(f)["choices"], "", vars(f)["hint"], f.only)
        for f in DEPRECIATION
    ),
)
OF_TYPE = tuple(f.key for f in DEPRECIATION)

FORMS: dict[str, FormSpec] = {
    f.key: f
    for f in (
        FormSpec("customer", "Kunde", "customers", CUSTOMER),
        FormSpec("vendor", "Lieferant", "vendors", VENDOR),
        FormSpec(
            "expense",
            "Ausgabe",
            "expenses",
            (
                FormField("date", "Datum", "date", True, default="today"),
                FormField("paid_through", "Bezahlt über", "lookup", True, "money"),
                FormField("vendor", "Lieferant", "lookup", lookup="vendors"),
                FormField("payment_mode", "Zahlart", "choice", choices=PAYMENT_MODES),
                CURRENCY,
                RATE,
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("description", "Beschreibung"),
                RECEIPT,
            ),
            (
                FormField("account", "Konto", "lookup", True, "accounts"),
                FormField("amount", "Betrag", "amount", True),
                FormField("tax", "Steuer", "lookup", lookup="taxes"),
                FormField("description", "Text"),
            ),
            "Positionen",
        ),
        FormSpec(
            "bill",
            "Eingangsrechnung",
            "bills",
            (
                FormField("vendor", "Lieferant", "lookup", True, "vendors"),
                FormField("bill_number", "Nummer", required=True),
                FormField("date", "Datum", "date", True, default="today"),
                FormField("due_date", "Fällig", "date", hint="leer: sofort"),
                CURRENCY,
                RATE,
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("notes", "Notiz"),
                RECEIPT,
            ),
            BILL_FIELDS,
            "Positionen",
        ),
        FormSpec(
            "purchaseorder",
            "Bestellung",
            "purchaseorders",
            (
                FormField("vendor", "Lieferant", "lookup", True, "vendors"),
                FormField("purchaseorder_number", "Nummer", hint="leer: Zoho vergibt sie"),
                FormField("date", "Datum", "date", True, default="today"),
                FormField("delivery_date", "Liefertermin", "date", hint="leer: ohne Termin"),
                CURRENCY,
                RATE,
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("notes", "Notiz", hint="steht auf der Bestellung, F4 für mehrere Zeilen"),
                FormField("terms", "Bedingungen"),
                RECEIPT,
            ),
            ORDER_FIELDS,
            "Positionen",
        ),
        FormSpec(
            "vendorcredit",
            "Lieferantengutschrift",
            "vendorcredits",
            (
                FormField("vendor", "Lieferant", "lookup", True, "vendors"),
                FormField("vendor_credit_number", "Nummer", hint="leer: Zoho vergibt sie"),
                FormField("date", "Datum", "date", True, default="today"),
                CURRENCY,
                RATE,
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("notes", "Notiz"),
            ),
            BILL_FIELDS,
            "Positionen",
        ),
        FormSpec(
            "vendorpayment",
            "Zahlungsausgang",
            "vendorpayments",
            (
                FormField("vendor", "Lieferant", "lookup", True, "vendors"),
                FormField("date", "Datum", "date", True, default="today"),
                FormField("paid_through", "Bezahlt über", "lookup", True, "money"),
                FormField("payment_mode", "Zahlart", "choice", True, choices=PAYMENT_MODES),
                FormField("amount", "Betrag", "amount", hint="leer: Summe der Rechnungen"),
                CURRENCY,
                RATE,
                FormField("reference_number", "Referenz"),
                FormField("description", "Beschreibung"),
            ),
            (
                FormField("bill", "Eingangsrechnung", "lookup", True, "open_bills"),
                FormField("amount_applied", "Angerechnet", "amount", hint="leer: offener Betrag"),
            ),
            "Eingangsrechnungen",
        ),
        FormSpec(
            "invoice",
            "Rechnung",
            "invoices",
            (
                FormField("customer", "Kunde", "lookup", True, "customers"),
                FormField("invoice_number", "Nummer", hint="leer: Zoho vergibt sie"),
                FormField("date", "Datum", "date", True, default="today"),
                FormField("due_date", "Fällig", "date", hint="leer: sofort"),
                CURRENCY,
                RATE,
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("subject_content", "Betreff"),
                FormField("notes", "Notiz"),
                FormField("terms", "Bedingungen"),
                RECEIPT,
            ),
            SALES_FIELDS,
            "Positionen",
        ),
        FormSpec(
            "salesorder",
            "Auftrag",
            "salesorders",
            (
                FormField("customer", "Kunde", "lookup", True, "customers"),
                FormField("salesorder_number", "Nummer", hint="leer: Zoho vergibt sie"),
                FormField("date", "Datum", "date", True, default="today"),
                FormField("shipment_date", "Liefertermin", "date", hint="leer: ohne Termin"),
                CURRENCY,
                RATE,
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("notes", "Notiz", hint="steht auf dem Auftrag, F4 für mehrere Zeilen"),
                FormField("terms", "Bedingungen"),
                RECEIPT,
            ),
            ORDERED_FIELDS,
            "Positionen",
        ),
        FormSpec(
            "creditnote",
            "Gutschrift",
            "creditnotes",
            (
                FormField("customer", "Kunde", "lookup", True, "customers"),
                FormField("creditnote_number", "Nummer", hint="leer: Zoho vergibt sie"),
                FormField("date", "Datum", "date", True, default="today"),
                CURRENCY,
                RATE,
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("notes", "Notiz"),
                FormField("terms", "Bedingungen"),
            ),
            SALES_FIELDS,
            "Positionen",
        ),
        FormSpec(
            "estimate",
            "Angebot",
            "estimates",
            (
                FormField("customer", "Kunde", "lookup", True, "customers"),
                FormField("estimate_number", "Nummer", hint="leer: Zoho vergibt sie"),
                FormField("date", "Datum", "date", True, default="today"),
                FormField("expiry_date", "Gültig bis", "date", hint="leer: ohne Frist"),
                CURRENCY,
                RATE,
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("subject_content", "Betreff"),
                FormField("project", "Projekt", "lookup", lookup="projects"),
                FormField("notes", "Notiz"),
                FormField("terms", "Bedingungen"),
            ),
            (
                FormField("item", "Artikel", "lookup", lookup="items"),
                FormField("name", "Bezeichnung"),
                FormField("description", "Text"),
                FormField("quantity", "Menge", "number", True, default="1"),
                FormField("rate", "Preis", "number", True),
                FormField("tax", "Steuer", "lookup", lookup="taxes"),
            ),
            "Positionen",
        ),
        FormSpec(
            "recurringinvoice",
            "Wiederkehrende Rechnung",
            "recurringinvoices",
            (
                FormField("recurrence_name", "Name", required=True, hint="gibt es in Zoho nur einmal"),
                FormField("customer", "Kunde", "lookup", True, "customers"),
                *RHYTHM,
                TERMS,
                CURRENCY,
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("notes", "Notiz"),
                FormField("terms", "Bedingungen"),
            ),
            SALES_FIELDS,
            "Positionen",
        ),
        FormSpec(
            "recurringbill",
            "Wiederkehrende Eingangsrechnung",
            "recurringbills",
            (
                FormField("recurrence_name", "Name", required=True, hint="gibt es in Zoho nur einmal"),
                FormField("vendor", "Lieferant", "lookup", True, "vendors"),
                *RHYTHM,
                TERMS,
                CURRENCY,
                TAX_MODE,
                FormField("notes", "Notiz"),
            ),
            BILL_FIELDS,
            "Positionen",
        ),
        FormSpec(
            "recurringexpense",
            "Wiederkehrende Ausgabe",
            "recurringexpenses",
            (
                FormField("recurrence_name", "Name", required=True, hint="gibt es in Zoho nur einmal"),
                *RHYTHM,
                FormField("account", "Konto", "lookup", True, "accounts"),
                FormField("amount", "Betrag", "amount", True),
                FormField("tax", "Steuer", "lookup", lookup="taxes"),
                TAX_MODE,
                FormField("paid_through", "Bezahlt über", "lookup", True, "money"),
                CURRENCY,
                FormField("vendor", "Lieferant", "lookup", lookup="vendors"),
                FormField("description", "Beschreibung"),
            ),
        ),
        FormSpec(
            "customerpayment",
            "Zahlungseingang",
            "customerpayments",
            (
                FormField("customer", "Kunde", "lookup", True, "customers"),
                FormField("date", "Datum", "date", True, default="today"),
                FormField("account", "Eingang auf", "lookup", True, "money"),
                FormField("payment_mode", "Zahlart", "choice", True, choices=PAYMENT_MODES, default="Bank Transfer"),
                FormField("amount", "Betrag", "amount", hint="leer: Summe der Rechnungen"),
                CURRENCY,
                RATE,
                FormField("bank_charges", "Bankgebühr", "amount"),
                FormField("reference_number", "Referenz"),
                FormField("description", "Beschreibung"),
            ),
            (
                FormField("invoice", "Rechnung", "lookup", True, "open_invoices"),
                FormField("amount_applied", "Angerechnet", "amount", hint="leer: offener Betrag"),
            ),
            "Rechnungen",
        ),
        FormSpec(
            "journal",
            "Journal",
            "journals",
            (
                FormField("date", "Datum", "date", True, default="today"),
                FormField("reference_number", "Referenz", required=True),
                CURRENCY,
                RATE,
                FormField("notes", "Notiz", required=True),
            ),
            (
                FormField("account", "Konto", "lookup", True, "accounts"),
                FormField("side", "Soll/Haben", "choice", True, choices=(("debit", "Soll"), ("credit", "Haben"))),
                FormField("amount", "Betrag", "amount", True),
                FormField("description", "Text"),
            ),
            "Buchungszeilen",
        ),
        FormSpec(
            "transfer",
            "Umbuchung",
            "banktransactions",
            (
                FormField("date", "Datum", "date", True, default="today"),
                FormField("from_account", "Von Konto", "lookup", True, "money"),
                FormField("to_account", "Nach Konto", "lookup", True, "money"),
                FormField("amount", "Betrag", "amount", True),
                CURRENCY,
                RATE,
                FormField("reference_number", "Referenz"),
                FormField("description", "Beschreibung"),
            ),
        ),
        FormSpec(
            "moneyin",
            "Andere Einnahme",
            "banktransactions",
            (
                FormField("date", "Datum", "date", True, default="today"),
                FormField(
                    "kind",
                    "Art",
                    "choice",
                    True,
                    choices=(
                        ("other_income", "Sonstige Einnahme"),
                        ("interest_income", "Zinsen"),
                        ("owner_contribution", "Einlage"),
                        ("deposit", "Einzahlung"),
                        ("expense_refund", "Erstattung Ausgabe"),
                    ),
                ),
                FormField("from_account", "Konto", "lookup", True, "source_accounts"),
                FormField("to_account", "Eingang auf", "lookup", True, "money"),
                FormField("amount", "Betrag", "amount", True),
                CURRENCY,
                RATE,
                FormField("payment_mode", "Zahlart", "choice", choices=PAYMENT_MODES, default="Bank Transfer"),
                FormField("reference_number", "Referenz"),
                FormField("description", "Beschreibung"),
            ),
        ),
        FormSpec(
            "drawing",
            "Privatentnahme",
            "banktransactions",
            (
                FormField("date", "Datum", "date", True, default="today"),
                FormField("from_account", "Von Konto", "lookup", True, "money"),
                FormField("to_account", "Konto", "lookup", True, "accounts"),
                FormField("amount", "Betrag", "amount", True),
                CURRENCY,
                RATE,
                FormField("reference_number", "Referenz"),
                FormField("description", "Beschreibung"),
            ),
        ),
        FormSpec(
            "ze_expense",
            "Auslage",
            "ze_expenses",
            (
                FormField("date", "Datum", "date", True, default="today"),
                FormField("report", "Bericht (Entwurf)", "lookup", True, "draft_reports"),
                FormField("merchant", "Händler", "lookup", True, "merchants"),
                FormField("payment_mode", "Zahlart", "choice", True, choices=PAYMENT_MODES),
                FormField(
                    "reimbursable",
                    "Erstattungsfähig",
                    "choice",
                    True,
                    choices=YES_NO,
                    default="yes",
                    hint="ja: privat bezahlt, nein: von der Firma bezahlt",
                ),
                FormField(
                    "paid_through",
                    "Bezahlt über",
                    "lookup",
                    True,
                    "money",
                    hint="Konto der Firma, das bezahlt hat, F4 Auswahl",
                    only=("reimbursable", "no"),
                ),
                TAX_MODE,
                FormField("reference_number", "Referenz"),
                FormField("control_number", "Kontrollnummer", hint="Feld Control Number, von der EFD-Quittung"),
                RECEIPT,
            ),
            (
                FormField("category", "Kategorie", "lookup", True, "categories"),
                FormField("amount", "Betrag", "amount", True),
                FormField("tax", "Steuer", "lookup", lookup="ze_taxes"),
                FormField("description", "Text"),
            ),
            "Positionen",
        ),
        FormSpec(
            "ze_report",
            "Expense-Bericht",
            "ze_reports",
            REPORT,
            (FormField("expense", "Auslage", "lookup", True, "open_expenses"),),
            "Auslagen",
        ),
        # a change leaves the expenses alone, they come and go by requests of their own
        FormSpec("ze_report_head", "Expense-Bericht", "ze_reports", REPORT),
        FormSpec(
            "ze_advance",
            "Vorschuss",
            "ze_advances",
            (
                FormField("date", "Datum", "date", True, default="today"),
                FormField("employee", "Für wen", "lookup", True, "expense_users"),
                FormField("amount", "Betrag", "amount", True),
                CURRENCY,
                RATE,
                FormField(
                    "paid_through", "Bezahlt über", "lookup", lookup="money", hint="Konto, von dem das Geld kommt"
                ),
                FormField("trip", "Reise", "lookup", lookup="trips"),
                FormField("reference_number", "Referenz"),
                FormField("notes", "Notiz"),
                RECEIPT,
            ),
        ),
        FormSpec("ze_trip", "Reise", "ze_trips", TRIP, LEGS, "Abschnitte"),
        FormSpec("item", "Artikel", "items", ITEM),
        FormSpec("account", "Konto", "chartofaccounts", ACCOUNT),
        FormSpec("project", "Projekt", "projects", (*PROJECT[:-1], *FIRST_PERSON, PROJECT[-1]), TASK, "Aufgaben"),
        # a change leaves tasks and people alone, F9 has steps of their own for them
        FormSpec("project_head", "Projekt", "projects", PROJECT),
        FormSpec("tax", "Steuersatz", "taxes", TAX_RATE),
        FormSpec("tax_change", "Steuersatz", "taxes", (*TAX_RATE, TAX_MOVES)),
        FormSpec("fixedasset", "Anlage", "fixedassets", ASSET),
        FormSpec("assettype", "Anlagenart", "assettypes", ASSET_TYPE),
    )
}


@dataclass(frozen=True)
class Offset:
    """How a credit is set off: against what, whose, and where its record says so."""

    form: FormSpec
    doc: str
    party: str
    shown: str  # the list in the record of the credit
    row_id: str  # names one entry, to undo it


SET_OFF = FormField("amount_applied", "Verrechnet", "amount", hint="leer: so viel wie möglich")
OFFSETS: dict[str, Offset] = {
    "creditnotes": Offset(
        FormSpec(
            "set_off_invoices",
            "Verrechnung",
            "creditnotes",
            (),
            (FormField("invoice", "Rechnung", "lookup", True, "open_invoices"), SET_OFF),
            "Rechnungen",
        ),
        "invoice",
        "customer",
        "invoices",
        "creditnote_invoice_id",
    ),
    "vendorcredits": Offset(
        FormSpec(
            "set_off_bills",
            "Verrechnung",
            "vendorcredits",
            (),
            (FormField("bill", "Eingangsrechnung", "lookup", True, "open_bills"), SET_OFF),
            "Eingangsrechnungen",
        ),
        "bill",
        "vendor",
        "bills_credited",
        "vendor_credit_bill_id",
    ),
}


@dataclass(frozen=True)
class Refund:
    """Money for what is left of a credit: the form, and what Zoho calls the refund and its account."""

    form: FormSpec
    party: str
    wrapper: str  # around one refund, in front of its id and of the name of the list
    account: str  # in the request

    @property
    def id_field(self) -> str:
        return f"{self.wrapper}_id"

    @property
    def shown(self) -> str:
        """The list of refunds, also in the record of a vendor credit."""
        return f"{self.wrapper}s"


def _refund(module: str, party: str, account: str, wrapper: str, account_key: str) -> Refund:
    form = FormSpec(
        f"refund_{module}",
        "Erstattung",
        module,
        (
            FormField("date", "Datum", "date", True, default="today"),
            FormField("account", account, "lookup", True, "money"),
            FormField("payment_mode", "Zahlart", "choice", True, choices=PAYMENT_MODES, default="Bank Transfer"),
            FormField("amount", "Betrag", "amount", hint="leer: alles, was offen ist"),
            RATE,
            FormField("reference_number", "Referenz"),
            FormField("description", "Beschreibung"),
        ),
    )
    return Refund(form, party, wrapper, account_key)


REFUNDS: dict[str, Refund] = {
    "creditnotes": _refund("creditnotes", "customer", "Bezahlt über", "creditnote_refund", "from_account_id"),
    "vendorcredits": _refund("vendorcredits", "vendor", "Eingang auf", "vendor_credit_refund", "account_id"),
}
SET_OFF_NOTE = "Die Gutschrift ist schon verrechnet. Fällt sie weg, sind die Rechnungen wieder offen."
REFUNDED_NOTE = "Von dieser Gutschrift ist schon Geld erstattet. Bitte zuerst mit F9 die Erstattung löschen."
SETTLED_NOTE = (
    "Darauf ist schon etwas bezahlt oder verrechnet. Zoho löscht den Beleg erst, wenn die Zahlungen gelöscht "
    "und die Gutschriften gelöst sind."
)
HOURS_NOTE = (
    "Diese Rechnung enthält erfasste Zeiten. Ob Zoho sie danach wieder als offen führt, ist nicht dokumentiert. "
    "Bitte in 5.5 nachsehen, bevor sie noch einmal abgerechnet werden."
)
VOID_HOURS_NOTE = (
    "Diese Rechnung enthält erfasste Zeiten. Zoho führt sie auch nach dem Stornieren als abgerechnet, 5.5 bietet sie "
    "dann nicht mehr an."
)
VOID_ORDER_NOTE = "Die Bestellung zu dieser Rechnung gilt in Zoho auch nach dem Stornieren als berechnet."
ORDER_NOTE = (
    "Diese Rechnung gehört zu einer Bestellung. Zoho führt die Bestellung wieder als offen, sobald keine Rechnung dazu "
    "mehr da ist."
)
SOLD_NOTE = "Diese Rechnung gehört zu einem Auftrag. Ihre Mengen sind dort danach wieder offen."
VOID_SOLD_NOTE = (
    "Diese Rechnung gehört zu einem Auftrag. Zoho zählt ihre Mengen dort auch nach dem Stornieren als abgerechnet, "
    "frei werden sie erst mit dem Löschen der Rechnung."
)
CREDIT_FORMS = {"invoices": "creditnote", "bills": "vendorcredit"}  # what takes back a document of this module
PAYMENTS = {"vendorpayment": ("bill", "vendor"), "customerpayment": ("invoice", "customer")}  # settles what of whom
# what Zoho calls a booking between two accounts, and the form for it
MOVES = {
    "transfer_fund": "transfer",
    "card_payment": "transfer",
    "owner_drawings": "drawing",
    "other_income": "moneyin",
    "interest_income": "moneyin",
    "owner_contribution": "moneyin",
    "deposit": "moneyin",
    "expense_refund": "moneyin",
}
RECURRING = ("recurringinvoices", "recurringbills", "recurringexpenses")  # what Zoho makes documents of by itself
REFUND_KINDS = {refund.wrapper: module for module, refund in REFUNDS.items()}  # among the bookings of the bank
LOCKED = ("submitted", "approved", "reimbursed")  # an expense whose report has left the hands of the person


# --- typed text to value and back ----------------------------------------------


def read_field(spec: FormField, text: str, masters: Masters, values: dict | None = None):
    """The value behind what was typed; None for an empty field."""
    text = text.strip()
    if not text:
        return None
    if spec.kind == "date":
        return parse_date(text)
    if spec.kind == "amount":
        return round_half_up(parse_number(text))
    if spec.kind in ("number", "rate"):
        return parse_number(text)
    if spec.kind == "days":
        days = parse_number(text)
        if days < 0 or days != days.to_integral_value():
            raise InputError(t("{}: bitte ganze Tage eingeben, 0 = sofort fällig", spec.label))
        return days
    if spec.kind == "count":
        number = parse_number(text)
        if number < 1 or number != number.to_integral_value():
            raise InputError(t("{}: bitte eine ganze Zahl ab 1 eingeben", spec.label))
        return number
    if spec.kind == "lookup":
        return masters.find(spec.lookup, text, values)
    if spec.kind == "choice":
        hits = [value for value, label in spec.choices if text.casefold() in (label.casefold(), value)]
        hits = hits or [value for value, label in spec.choices if label.casefold().startswith(text.casefold())]
        if len(hits) != 1:
            raise InputError(t("{}: möglich sind ", spec.label) + ", ".join(label for _, label in spec.choices))
        return hits[0]
    if spec.kind in ("tin", "vrn"):
        return _tax_number(spec.kind, text)
    if spec.kind == "mails":
        return parse_mails(text)
    if spec.kind == "file":
        if problem := file_problem(text):
            raise InputError(f"{spec.label}: {problem}")
        return clean_path(text)
    return text


def _tax_number(kind: str, text: str) -> str:
    """TIN or VRN as Zoho keeps them: without spaces and dashes."""
    plain = re.sub(r"[\s\-./]", "", text).upper()
    if kind == "tin" and not re.fullmatch(r"[0-9]{9}", plain):
        raise InputError(t("Eine TIN hat 9 Ziffern"))
    if kind == "vrn" and not re.fullmatch(r"[0-9]{8}[A-Z]?", plain):
        raise InputError(t("Eine VRN hat 8 Ziffern und einen Buchstaben"))
    return plain


def write_field(spec: FormField, value) -> str:
    """The value as it stands in the form."""
    if value is None or value == "":
        return ""
    if isinstance(value, Choice):
        return value.label
    if spec.kind == "date":
        return show_date(value)
    if spec.kind == "amount":
        return show_amount(value)
    if spec.kind in ("number", "rate"):
        return show_rate(value)
    if spec.kind in ("days", "count"):
        return str(int(value))
    if spec.kind == "choice":
        return dict(spec.choices).get(value, str(value))
    if spec.kind == "mails":
        return ", ".join(value)
    return str(value)


def follow_up(form: FormSpec, key: str, values: dict, masters: Masters) -> dict:
    """Fields that a choice fills in, only where the person has not entered anything."""
    chosen, out = values.get(key), {}
    if form.key == "ze_report" and key == "start_date" and chosen and not values.get("end_date"):
        out["end_date"] = month_end(chosen)  # most reports are about one month
    if form.key in ("bill", "invoice") and key in ("vendor", "customer", "date") and not values.get("due_date"):
        if due := _due_by_terms(values):
            out["due_date"] = due
    if form.key == "fixedasset" and key == "asset_purchase_date" and chosen:
        if not values.get("depreciation_start_date"):
            out["depreciation_start_date"] = chosen
    if not isinstance(chosen, Choice):
        return out
    if form.key == "fixedasset" and key == "type":
        usual = _depreciation(chosen.data, masters)
        out |= {name: value for name, value in usual.items() if value and values.get(name) in (None, "")}
    if key in ("vendor", "customer") and TERMS in form.fields and values.get("payment_terms") is None:
        terms = to_decimal(chosen.data.get("payment_terms"))
        if terms is not None and terms >= 0:  # Zoho has negative numbers for "end of the month" and the like
            out["payment_terms"] = terms
    if key in ("vendor", "customer", "paid_through", "account", "from_account") and not values.get("currency"):
        currency = masters.by_id("currencies", chosen.data.get("currency_id"), chosen.data.get("currency_code") or "")
        pays = form.key == "expense" or (form.key, key) == ("recurringexpense", "paid_through")
        if currency and (key in ("vendor", "customer", "from_account") or pays):
            out["currency"] = currency
    currency = out.get("currency") or (chosen if key == "currency" else None)
    if currency and any(f.key == "exchange_rate" for f in form.fields) and not values.get("exchange_rate"):
        rate = to_decimal(currency.data.get("exchange_rate"))
        if rate and not currency.data.get("is_base_currency"):
            out["exchange_rate"] = rate
    if form.key in ("vendorpayment", "customerpayment") and key in ("bill", "invoice"):
        if not values.get("amount_applied"):
            out["amount_applied"] = to_decimal(chosen.data.get("balance"))
    if key == "item":
        # what an item costs is another price than the one it is sold for, never take one for the other
        bought = "purchase_" if form.key == "purchaseorder" else ""
        for field_key, of_item in (("name", "name"), ("description", f"{bought}description")):
            if not values.get(field_key) and chosen.data.get(of_item):
                out[field_key] = chosen.data[of_item]
        if not values.get("rate") and to_decimal(chosen.data.get(f"{bought}rate")):
            out["rate"] = to_decimal(chosen.data[f"{bought}rate"])
        if bought and not values.get("account"):
            name = chosen.data.get("purchase_account_name") or ""
            if account := masters.by_id("accounts", chosen.data.get("purchase_account_id"), name):
                out["account"] = account
    return out


def _due_by_terms(values: dict) -> date | None:
    """The due date the payment terms lead to: those of the last invoice, else those of the contact."""
    party, day = values.get("vendor") or values.get("customer"), values.get("date")
    terms = values.get("_terms")
    if terms is None and isinstance(party, Choice):
        terms = to_decimal(party.data.get("payment_terms"))
    if terms is None or not day:
        return None
    if terms == -2:  # Zoho's number for "Due end of the month"
        return month_end(day)
    return day + timedelta(days=int(terms)) if terms >= 0 else None


# --- from a record to a form ----------------------------------------------------


def form_for(module: Module, record: dict, copy: bool = False) -> FormSpec:
    """The form that changes or copies this record. If there is none, the error says where to go instead."""
    if module.key == "banktransactions":
        return FORMS[_move(record)]
    form = FORMS.get(module.form)
    if form is None:
        raise InputError(t("{} lassen sich hier nicht erfassen", module.title))
    if module.key == "ze_expenses":
        if (record.get("mileage_type") or "non_mileage") != "non_mileage":
            raise InputError(t("Fahrten nach Kilometern bitte in Zoho selbst erfassen und ändern"))
        if not copy and record.get("status") in LOCKED:
            status = show(record["status"], "status")
            raise InputError(t("Die Auslage ist {}. Ändern geht nur, solange ihr Bericht ein Entwurf ist", status))
    if module.key == "ze_reports" and not copy:
        in_hand(record)
        return FORMS["ze_report_head"]
    if module.key in ("ze_advances", "ze_trips") and not copy and not never_asked(module, record):
        in_hand(record, module=module)
    if module.key == "items":
        ordinary(record)
    if module.key == "projects":
        if (billing := record.get("billing_type")) not in BILLING:  # by the day, for one: Zoho does not document it
            raise InputError(t("Die Abrechnung '{}' ist hier unbekannt, bitte in Zoho selbst bearbeiten", billing))
        return form if copy else FORMS["project_head"]
    if module.key == "recurringexpenses" and len(record.get("line_items") or []) > 1:
        raise InputError(t("Diese Ausgabe hat mehrere Zeilen, bitte in Zoho selbst bearbeiten"))
    if module.key == "taxes":
        single(record)
        return form if copy else FORMS["tax_change"]
    if module.key == "fixedassets" and not copy and record.get("status") != "draft":
        status = show(record.get("status"), "status")
        if record.get("status") in CANCELLED:
            raise InputError(t("Die Anlage ist {}. Ändern geht erst, wenn sie mit F9 wieder ein Entwurf ist", status))
        raise InputError(
            t("Die Anlage ist {}. Zoho ändert nur Entwürfe, dafür müsste sie erst mit F9 storniert werden", status)
        )
    if module.key in ("fixedassets", "assettypes"):
        if (method := record.get("depreciation_method")) and method not in METHOD:  # without any, for one
            raise InputError(t("Die Abschreibung '{}' ist hier unbekannt, bitte in Zoho selbst bearbeiten", method))
        if in_days(record):
            raise InputError(t("Die Nutzungsdauer zählt hier in Tagen, bitte in Zoho selbst bearbeiten"))
    return form


def in_days(record: dict) -> bool:
    """Whether an asset or a type of assets counts its life in days. The forms and the documentation know months."""
    return bool(to_decimal(record.get("total_life"))) and (record.get("total_life_basis") or "months") != "months"


def single(tax: dict) -> None:
    """Refuse a group of taxes: Zoho keeps those in a place of their own."""
    if (tax.get("tax_type") or "tax") not in TAX:
        raise InputError(t("Hier gehen nur einzelne Steuersätze. Steuergruppen bitte in Zoho selbst bearbeiten"))


VARIANT = ("attribute_name1", "attribute_option_name1", "has_variant")


def ordinary(item: dict) -> None:
    """Refuse items that have more to them than this form shows."""
    kinds = {
        t("ein Lagerartikel"): item.get("item_type") == "inventory",
        t("ein Kombiartikel"): item.get("is_combo_product") is True,
        # Zoho gives every item a group_id, even one that stands alone. Only a variant has an attribute such as a size.
        t("eine Variante einer Artikelgruppe"): any(item.get(key) for key in VARIANT),
    }
    if found := next((kind for kind, fits in kinds.items() if fits), ""):
        raise InputError(t("Das ist {}, bitte in Zoho selbst bearbeiten", found))


def never_asked(module: Module, record: dict) -> bool:
    """An advance in a company without approvals: Zoho approves it at once, and it can still be changed.

    The record says so in can_edit, which is not documented. Where the field is missing, Zoho decides.
    """
    open_still = record.get("status") == "approved" and record.get("advance_status") not in IN_A_REPORT
    return module.key == "ze_advances" and open_still and record.get("can_edit") is not False


def in_hand(record: dict, *documented: str, module: Module | None = None) -> tuple[str, ...]:
    """Refuse what no longer works once a report, an advance or a trip is submitted.

    What Zoho documents for fewer cases gets a word.
    """
    status = record.get("status")
    name = show(status, "status")
    if status not in OPEN_REPORTS:
        raise InputError(
            {
                "ze_advances": t("Der Vorschuss ist {}. Das geht nur, solange er nicht eingereicht ist", name),
                "ze_trips": t("Die Reise ist {}. Das geht nur, solange sie nicht eingereicht ist", name),
            }.get(
                module.key if module else "",
                t("Der Bericht ist {}. Das geht nur, solange er nicht eingereicht ist", name),
            )
        )
    if status in (documented or OPEN_REPORTS):
        return ()
    words = ", ".join(show(word, "status") for word in documented)
    return (t("Der Bericht ist {}. Dokumentiert ist dieser Schritt nur für: {}. Zoho kann ablehnen.", name, words),)


def _move(record: dict) -> str:
    """Key of the form for a booking of the bank. Many rows there belong to another list."""
    kind = str(record.get("transaction_type") or "")
    if str(record.get("status") or "").lower() in ("uncategorized", "excluded", "pending"):
        raise InputError(t("Das ist ein Bankumsatz und noch keine Buchung. Er wird im Bankabgleich verbucht"))
    if home := {**SOURCES, **REFUND_KINDS}.get(kind):
        name = show(kind, "booking")
        raise InputError(t("{} bitte in der Liste {} öffnen", name, MODULES[home].title))
    if kind not in MOVES:
        raise InputError(t("{} bitte in Zoho selbst bearbeiten", show(kind, "booking") or t("Diese Buchung")))
    if len(record.get("line_items") or []) > 1:
        raise InputError(t("Diese Buchung hat mehrere Zeilen, bitte in Zoho selbst bearbeiten"))
    return MOVES[kind]


TEXTS = ("subject_content", "notes", "terms")  # what a new invoice may repeat, open to change in the form
TAGGED = (
    "invoice",
    "estimate",
    "salesorder",
    "purchaseorder",
    "creditnote",
    "vendorcredit",
    "recurringinvoice",
    "recurringbill",
)  # a copy keeps the tags of the lines


def _currency(record: dict, masters: Masters) -> Choice | None:
    """Payments received are documented with the code only."""
    code = record.get("currency_code") or ""
    if found := masters.by_id("currencies", record.get("currency_id"), code):
        return found
    return next((c for c in masters.choices("currencies") if c.label == code), None) if code else None


def _rate_on(row: dict, masters: Masters) -> Choice | None:
    """The tax rate of a document. Once changed, the one before is in no list, only what it is on still names it."""
    found = masters.by_id("all_taxes", row.get("tax_id"), row.get("tax_name") or "")
    percent = to_decimal(row.get("tax_percentage"))
    if not found or found.data or percent is None:
        return found
    label = f"{found.label} ({show_percent(percent)} %)"
    return Choice(found.id, label, {"tax_percentage": percent, "status": "inactive"})


def load(form: FormSpec, record: dict, masters: Masters, copy: bool = False) -> tuple[dict, list[dict]]:
    """Form values of an existing record. Every line keeps its original under "_line"."""
    look = masters.by_id
    values: dict = {"currency": _currency(record, masters)}
    rate = to_decimal(record.get("exchange_rate"))
    if rate and values["currency"] and not values["currency"].data.get("is_base_currency"):
        values["exchange_rate"] = rate
    for spec in form.fields:
        if spec.kind == "text" and record.get(spec.key):
            values[spec.key] = str(record[spec.key])
        if spec.kind == "date" and (day := str(record.get(spec.key) or "").strip()):
            values[spec.key] = date.fromisoformat(day[:10])
        if spec.kind == "amount" and to_decimal(record.get(spec.key)):
            values[spec.key] = to_decimal(record[spec.key])
        if spec.kind in ("days", "count") and (number := to_decimal(record.get(spec.key))) is not None and number >= 0:
            values[spec.key] = number  # of payment terms: Zoho uses negative ones for "end of the month" and the like
        if spec.key.startswith(OWN):
            values[spec.key] = _own_value(record, spec.key.removeprefix(OWN))
    lines: list[dict] = []
    rows = record.get("line_items") or []
    if form.key in ("customer", "vendor"):
        address = record.get("billing_address") or {}
        person = next((p for p in record.get("contact_persons") or [] if p.get("is_primary_contact")), {})
        for key in ("first_name", "last_name", "email", "phone"):
            values[key] = person.get(key) or values.get(key) or ""
        values.update(
            address=address.get("address") or "", city=address.get("city") or "", country=address.get("country") or ""
        )
        for key in OWN_FIELDS:
            values[key] = str((_own_field(record, key) or {}).get("value") or "")
    elif form.key == "journal":
        values["date"] = date.fromisoformat(record["journal_date"][:10])
        lines = [
            {
                "account": look("accounts", r.get("account_id"), r.get("account_name") or ""),
                "side": r.get("debit_or_credit"),
                "amount": to_decimal(r.get("amount")),
                "description": r.get("description") or "",
                "_line": r,
            }
            for r in rows
        ]
    elif form.module == "banktransactions":
        for spec in form.fields:
            if spec.key in ("from_account", "to_account"):
                name = record.get(f"{spec.key}_name") or ""
                values[spec.key] = look(spec.lookup, record.get(f"{spec.key}_id"), name)
        values["kind"], values["payment_mode"] = record.get("transaction_type"), record.get("payment_mode") or None
    elif form.module == "taxes":
        percent = to_decimal(record.get("tax_percentage"))
        values.update(tax_percentage=percent, tax_type=record.get("tax_type") or "tax", moves="no")
    elif form.key in ("fixedasset", "assettype"):
        if _same_amount(record, "dep_start_value", to_decimal(record.get("asset_cost")) or ZERO):
            values.pop("dep_start_value", None)  # left empty it follows the cost
        values.update(
            _depreciation(record, masters),
            type=look("asset_types", record.get("fixed_asset_type_id"), record.get("fixed_asset_type_name") or ""),
            asset_account=look(
                "asset_accounts", record.get("asset_account_id"), record.get("asset_account_name") or ""
            ),
        )
    elif form.key == "item":
        values.update(
            product_type=record.get("product_type"),
            item_type=record.get("item_type"),
            rate=to_decimal(record.get("rate")),
            purchase_rate=to_decimal(record.get("purchase_rate")),
            account=look("accounts", record.get("account_id"), record.get("account_name") or ""),
            purchase_account=look(
                "accounts", record.get("purchase_account_id"), record.get("purchase_account_name") or ""
            ),
            vendor=look("vendors", record.get("vendor_id"), record.get("vendor_name") or ""),
            tax=_rate_on(record, masters),
        )
    elif form.key == "account":
        values["account_type"] = record.get("account_type")
        values["currency"] = values["currency"] or masters.base_currency()
        name = record.get("parent_account_name") or ""
        values["parent"] = look("accounts", record.get("parent_account_id"), name)
    elif form.module == "projects":
        values.update(_project_values(record, masters))
        if form.lines:
            values["user"] = _first_active(record, masters)
            lines = [task_values(row) for row in record.get("tasks") or []]
    elif form.key == "ze_expense":
        values["merchant"] = look("merchants", record.get("merchant_id"), record.get("merchant_name") or "")
        values["payment_mode"] = record.get("payment_mode") or None
        values["reimbursable"] = "no" if record.get("is_reimbursable") is False else "yes"
        if values["reimbursable"] == "no":  # behind the others stands the account for what employees get back
            account = record.get("paid_through_account_id")
            values["paid_through"] = look("money", account, record.get("paid_through_account_name") or "")
        if not copy:
            values["report"] = look("draft_reports", record.get("report_id"), record.get("report_name") or "")
            values["control_number"] = str((_control(record) or {}).get("value") or "")
        lines = [
            {
                "category": look("categories", r.get("category_id"), r.get("category_name") or ""),
                "amount": to_decimal(r.get("amount")),
                "tax": _rate_on(r, masters),
                "description": r.get("description") or "",
                "_line": r,
            }
            for r in rows
        ]
    elif form.key == "ze_advance":
        values["employee"] = look("expense_users", record.get("user_id"), record.get("user_name") or "")
        values["paid_through"] = look("money", record.get("account_id"), record.get("account_name") or "")
        if record.get("trip_id"):
            values["trip"] = look("trips", record["trip_id"], trip_label(record))
    elif form.key == "ze_trip":
        budget = record.get("budget") or {}
        values.update(
            travel_type=record.get("travel_type"),
            country=str(record.get("destination_country_code") or ""),
            visa="yes" if record.get("is_visa_required") is True else "no",
            budget_amount=to_decimal(budget.get("amount")) or None,
            currency=_currency(budget, masters),
        )
        rate = to_decimal(budget.get("exchange_rate"))
        if rate and values["currency"] and not values["currency"].data.get("is_base_currency"):
            values["exchange_rate"] = rate
        # cancelling a trip moves its parts to a list of their own
        legs = record.get("itineraries") or record.get("cancelled_itineraries") or []
        lines = [leg_values(row) for row in legs if isinstance(row, dict)]
    else:
        for party, kind in (("vendor", "vendors"), ("customer", "customers")):
            if any(f.key == party for f in form.fields):
                values[party] = look(kind, record.get(f"{party}_id"), record.get(f"{party}_name") or "")
        values["paid_through"] = look(
            "money", record.get("paid_through_account_id"), record.get("paid_through_account_name") or ""
        )
        values["payment_mode"] = record.get("payment_mode") or None
        if form.key == "estimate":
            values["project"] = _project(record, masters)
        if form.key == "customerpayment":
            values["account"] = look("money", record.get("account_id"), record.get("account_name") or "")
        if form.key in PAYMENTS and not copy:
            values["_paid"], lines = _paid(form, record, values, masters)
        if form.key == "recurringexpense":  # one account in the head, a line of its own only repeats it
            row = {**(record.get("line_item") or {}), **{k: v for k, v in record.items() if v not in (None, "")}}
            values["account"] = look("accounts", row.get("account_id"), row.get("account_name") or "")
            values["tax"] = _rate_on(row, masters)
        if "recurrence_frequency" in record:
            values["recurrence_frequency"] = str(record["recurrence_frequency"] or "").lower()
        in_lines = {f.key for f in form.lines}
        for r in rows if in_lines else ():
            line = {
                "account": look("accounts", r.get("account_id"), r.get("account_name") or ""),
                "tax": _rate_on(r, masters),
                "name": r.get("name") or "",
                "item": look("items", r.get("item_id"), r.get("name") or "") if "item" in in_lines else None,
                **(
                    {"project": look("projects", r.get("project_id"), r.get("project_name") or "")}
                    if "project" in in_lines
                    else {}
                ),
                "description": r.get("description") or "",
                "amount": to_decimal(r.get("amount")),
                "quantity": to_decimal(r.get("quantity")),
                "rate": to_decimal(r.get("rate")),
                "_line": r,
            }
            lines.append(line)
    if any(f.key == "tax_mode" for f in form.fields):
        values["tax_mode"] = "gross" if record.get("is_inclusive_tax") else "net"
        if form.key in ("creditnote", "ze_expense", "recurringinvoice") and "is_inclusive_tax" not in record:
            del values["tax_mode"]  # not documented there: with tax the form asks instead of guessing
    if copy:
        if form.key == "ze_trip":  # another trip has days of its own
            lines = [{k: v for k, v in line.items() if k not in ("from_day", "to_day")} for line in lines]
        if form.key == "ze_advance":
            values.pop("trip", None)
        for line in lines:
            old = line.pop("_line", None) or {}
            if form.key in TAGGED and (kept := {k: old[k] for k in ("tags", "unit") if old.get(k)}):
                line["_line"] = kept  # Zoho can demand tags; hours and expenses were billed with the old one
        numbers = (
            "bill_number",
            "invoice_number",
            "estimate_number",
            "salesorder_number",
            "purchaseorder_number",
            "creditnote_number",
            "vendor_credit_number",
            "reference_number",
            "control_number",
            "recurrence_name",
            "project_name",
            "name",  # of an item
            "sku",
            "account_name",
            "account_code",
            "tax_name",
            "serial_no",
            "fixed_asset_type_name",
            "dep_start_value",  # what another asset was worth when its depreciation began
        )
        for key in (*numbers, *OWN_FIELDS):
            values.pop(key, None)
        if "date" in values:
            values["date"] = date.today()
        days = ("asset_purchase_date", "depreciation_start_date", "warranty_expiry_date")
        for key in ("due_date", "expiry_date", "delivery_date", "shipment_date", "start_date", "end_date", *days):
            values.pop(key, None)
    known = {f.key for f in form.fields} | {"_paid"}
    return {k: v for k, v in values.items() if k in known and v not in (None, "")}, lines


def _paid(form: FormSpec, payment: dict, values: dict, masters: Masters) -> tuple[dict, list[dict]]:
    """What a payment has settled so far, by document, and the lines for it."""
    doc, party = PAYMENTS[form.key]
    rows = [r for r in payment.get(f"{doc}s") or [] if to_decimal(r.get("amount_applied"))]
    paid = _set_off(rows, doc, "amount_applied")
    if not rows or not values.get(party):
        return paid, []
    known = {c.id: c for c in masters.choices(f"open_{doc}s", {party: values[party], "_paid": paid})}
    lines = []
    for row in rows:
        key = str(row[f"{doc}_id"])
        choice = known.get(key) or Choice(key, str(row.get(f"{doc}_number") or key))
        lines.append({doc: choice, "amount_applied": to_decimal(row.get("amount_applied")), "_line": row})
    return paid, lines


def _depreciation(record: dict, masters: Masters) -> dict:
    """How an asset or a type of assets is written down, as far as the forms can say it."""
    method, life = record.get("depreciation_method"), to_decimal(record.get("total_life"))
    accounts = {
        name: masters.by_id(kind, record.get(f"{name}_id"), record.get(f"{name}_name") or "")
        for name, kind in (("expense_account", "cost_accounts"), ("depreciation_account", "asset_accounts"))
    }
    return {
        "depreciation_method": method if method in METHOD else None,
        **{key: record.get(key) or None for key in ("depreciation_frequency", "computation_type")},
        "depreciation_percentage": to_decimal(record.get("depreciation_percentage")) if method == BY_RATE else None,
        "total_life": None if in_days(record) else life or None,
        **accounts,
    }


OWN = "own_"  # in front of the id of a custom field, as the key of its field in the form
OWN_TEXTS = ("string", "text", "text_box", "number", "decimal", "amount", "percent", "date", "url", "email", "phone")


def own_fields(form: FormSpec, masters: Masters) -> FormSpec:
    """The form of an asset with the custom fields of this company, as far as they can be typed.

    What choices Zoho names for one is not documented. Without any it is typed as the web page shows it.
    """
    found = []
    for choice in masters.choices("asset_fields"):
        kind, values = str(choice.data.get("data_type") or "string"), ()
        if kind == "dropdown":
            rows = choice.data.get("values") or choice.data.get("options") or []
            names = [row.get("name") or row.get("value") if isinstance(row, dict) else row for row in rows]
            values = tuple((str(name), str(name)) for name in names if name)
        elif kind not in OWN_TEXTS:
            continue  # it stays as it is
        must = choice.data.get("is_mandatory") is True
        found.append(FormField(OWN + choice.id, choice.label, "choice" if values else "text", must, choices=values))
    return FormSpec(form.key, vars(form)["title"], form.module, (*form.fields, *found))


def _own_value(record: dict, field_id: str) -> str:
    rows = record.get("custom_fields") or []
    return next((str(f.get("value") or "") for f in rows if str(f.get("customfield_id")) == field_id), "")


def _own_values(form: FormSpec, values: dict, old: dict | None) -> list[dict] | None:
    """The custom fields of the form for the request, with those that it does not show."""
    shown = {f.key.removeprefix(OWN): values.get(f.key) or "" for f in form.fields if f.key.startswith(OWN)}
    kept = [f for f in _custom_fields(old or {}) or [] if str(f.get("customfield_id")) not in shown]
    # an empty text takes away what stood there
    typed = [{"customfield_id": k, "value": v} for k, v in shown.items() if v or _own_value(old or {}, k)]
    return kept + typed or None


def _project_values(project: dict, masters: Masters) -> dict:
    """The head of a project. Zoho keeps a price for the hour and one for the whole in the same place."""
    billing, budget, price = project.get("billing_type"), project.get("budget_type"), to_decimal(project.get("rate"))
    return {
        "customer": masters.by_id("customers", project.get("customer_id"), project.get("customer_name") or ""),
        "billing_type": billing,
        "project_rate": price if billing == "based_on_project_hours" else None,
        "fixed_price": price if billing == "fixed_cost_for_project" else None,
        "budget_type": budget if budget in BUDGET else None,
        "budget_hours": budget_of(project.get("budget_hours")),
    }


def _first_active(project: dict, masters: Masters) -> Choice | None:
    """Somebody of this project who can still work on another one."""
    active = {c.id: c for c in masters.choices("users")}
    return next((c for row in people_of(project, masters) if (c := active.get(str(row.get("user_id"))))), None)


def task_values(row: dict) -> dict:
    """A task as it stands in the form."""
    return {
        "task_name": str(row.get("task_name") or ""),
        "rate": to_decimal(row.get("rate")),
        "budget_hours": budget_of(row.get("budget_hours")),
        "billable": "no" if row.get("is_billable") is False else "yes",
        "description": str(row.get("description") or ""),
        "_line": row,
    }


# what Zoho calls the two places and the two days of each way to travel
_RIDE = ("departure_city", "arrival_city", "departure_date", "")
LEG_KEYS = {
    "flight": ("departure_airport_code", "arrival_airport_code", "departure_date", ""),
    "hotel": ("city", "", "check_in_date", "check_out_date"),
    "car": ("pick_up_location", "drop_off_location", "pick_up_date", "drop_off_date"),
    "train": _RIDE,
    "bus": _RIDE,
    "ferry": _RIDE,
}


def leg_values(row: dict) -> dict:
    """A part of a trip as it stands in the form."""
    said = str(row.get("travel_mode") or "")
    mode = LEG_NAMES.get(said, said)
    if mode not in LEG_KEYS:
        raise InputError(t("Ein Abschnitt dieser Reise ist von der Art '{}', bitte in Zoho selbst bearbeiten", said))
    own = row.get(mode) or {}
    first, second, start, end = (own.get(key) if key else None for key in LEG_KEYS[mode])
    days = [date.fromisoformat(str(day)[:10]) if day else None for day in (start, end)]
    places = {"place": first} if mode == "hotel" else {"origin": first, "destination": second}
    return {"mode": mode, **places, "from_day": days[0], "to_day": days[1]} | {
        "description": str(row.get("description") or ""),
        "_line": row,
    }


def budget_of(value) -> Decimal | None:
    """The hours of a budget. Zoho documents a text without its form, so 40, 40.5 and 40:30 all count."""
    if m := re.fullmatch(r"(\d+):([0-5]\d)", str(value or "").strip()):
        return (int(m[1]) + Decimal(int(m[2])) / 60) or None
    return to_decimal(value) or None


def _project(estimate: dict, masters: Masters) -> Choice | None:
    """A quote has one project for all of its lines."""
    project = estimate.get("project") or estimate
    return masters.by_id("projects", project.get("project_id"), project.get("project_name") or "")


# --- from a form to a plan ------------------------------------------------------


def template(form: FormSpec, records: list[dict], masters: Masters) -> tuple[dict, list[dict]]:
    """What a new record takes over from the last ones of the same contact, the newest first.

    Prices stay out, so that an old amount can never be booked by oversight. The rate is of its day.
    """
    values, lines = load(form, records[0], masters, copy=True)
    known = {f.key for f in form.lines} - {"rate"} | {"_line"}
    head = {k: values[k] for k in ("currency", "tax_mode") if k in values}
    if form.key == "invoice":
        head |= {k: values[k] for k in TEXTS if k in values}
        head |= {"_terms": to_decimal(records[0].get("payment_terms")), "_standing": _standing(records)}
    return head, [{k: v for k, v in line.items() if k in known} for line in lines]


def _agreed(form: FormSpec, record: dict, number: str, masters: Masters) -> tuple[dict, list[dict]]:
    """What a quote or an order from a customer says, in the form for the document that follows from it."""
    values, lines = load(form, record, masters)
    project = _project(record, masters)
    for line in lines:
        old = line["_line"]
        line["_line"] = {k: old[k] for k in ("tags", "unit", "discount", "header_name") if old.get(k)}
        line["project"] = line.get("project") or project
    values["date"] = date.today()
    if values.pop("exchange_rate", None):  # that was the rate of its day
        rate = to_decimal(values["currency"].data.get("exchange_rate"))
        values |= {"exchange_rate": rate} if rate else {}
    values["reference_number"] = record.get("reference_number") or number
    return values, lines


def _to_invoice(record: dict, number: str, invoices: list[dict], masters: Masters) -> tuple[dict, list[dict], dict]:
    """An invoice for this quote or order. What was agreed comes from there, everything else from the last invoices.

    So note and terms are those of an invoice. Only a customer without one gets the texts of the quote or the order.
    The third thing is what the preview has to know about all this.
    """
    form = FORMS["invoice"]
    values, lines = _agreed(form, record, number, masters)
    if invoices:
        head, _ = template(form, invoices, masters)
        for key in ("notes", "terms"):
            values.pop(key, None)
        values |= {k: head[k] for k in ("notes", "terms", "_terms") if head.get(k) is not None}
        # subject and lines are not those of an invoice, so nothing in them is left from one
        texts = {k: v for k, v in head["_standing"]["texts"].items() if k != "subject_content"}
        values["_standing"] = head["_standing"] | {
            "texts": texts,
            "descriptions": set(),
            "quantities": set(),
            "hours": False,
        }
    texts = {} if invoices else {k: values[k] for k in ("notes", "terms") if k in values}
    return values, lines, {"record": record, "worth": _worth(values, lines), "texts": texts}


def _still_to_invoice(quote: dict) -> str:
    """The number of a quote that is not invoiced yet."""
    number = str(quote.get("estimate_number") or "")
    if quote.get("status") == "invoiced":
        raise InputError(t("Angebot {} ist schon abgerechnet", number))
    return number


def from_estimate(record: dict, invoices: list[dict], masters: Masters) -> tuple[dict, list[dict]]:
    """An invoice for this quote."""
    values, lines, about = _to_invoice(record, _still_to_invoice(record), invoices, masters)
    return values | {"_estimate": about}, lines


def order_from_estimate(record: dict, orders: list[dict], masters: Masters) -> tuple[dict, list[dict]]:
    """A sales order for this quote. Note and terms are those of the customer's last order, if there is one."""
    number, status = _still_to_invoice(record), record.get("status")
    if status != "accepted":
        word = show(status, "status")
        raise InputError(t("Nur ein angenommenes Angebot wird zum Auftrag, {} ist {}. F9 ändert es", number, word))
    values, lines = _agreed(FORMS["salesorder"], record, number, masters)
    told = orders[0] if orders else record
    texts = {k: str(told[k]) for k in ("notes", "terms") if told.get(k)}
    for key in ("notes", "terms"):
        values.pop(key, None)
    about = {"record": record, "worth": _worth(values, lines), "texts": texts}
    about["from"] = str(told.get("salesorder_number") or number)
    return values | texts | {"_estimate": about}, lines


def order_to_invoice(record: dict) -> str:
    """What speaks against an invoice for this sales order, or "" if there can be one."""
    number, status = str(record.get("salesorder_number") or ""), record.get("status")
    if status == "draft":
        return t("Auftrag {} ist noch ein Entwurf. Bitte zuerst per Mail senden oder mit F9 öffnen", number)
    if status in ("invoiced", "closed"):
        return t("Auftrag {} ist schon abgerechnet", number)
    if status not in ("open", "overdue", "partially_invoiced"):
        return t("Zu Auftrag {} gibt es keine Rechnung, sein Status: {}", number, show(status, "status"))
    return ""


def _not_invoiced(row: dict) -> Decimal:
    """How much of a line of an order is still to be invoiced, as far as Zoho says so.

    How much is invoiced is documented for the inventory of Zoho only, whether anything is for the books as well.
    """
    quantity, done = (to_decimal(row.get(key)) for key in ("quantity", "quantity_invoiced"))
    if done is None:
        done = quantity if row.get("is_invoiced") else ZERO
    return max((quantity or ZERO) - (done or ZERO), ZERO)


def from_salesorder(record: dict, invoices: list[dict], masters: Masters) -> tuple[dict, list[dict]]:
    """An invoice for what is still open of this order."""
    if problem := order_to_invoice(record):
        raise InputError(problem)
    number = str(record.get("salesorder_number") or "")
    rows = [
        {**row, "quantity": left}
        for row in record.get("line_items") or []
        if row.get("line_item_id") and (left := _not_invoiced(row)) > 0
    ]
    if not rows:
        raise InputError(t("Zoho nennt zu Auftrag {} keine offenen Positionen", number))
    values, lines, about = _to_invoice({**record, "line_items": rows}, number, invoices, masters)
    for line, row in zip(lines, rows, strict=True):
        line["_line"]["salesorder_item_id"] = str(row["line_item_id"])
    left = {str(row["line_item_id"]): row["quantity"] for row in rows}
    return values | {"_sold": {**about, "record": record, "left": left}}, lines


def order_to_bill(record: dict) -> str:
    """What speaks against a bill for this order, or "" if there can be one."""
    number, status = str(record.get("purchaseorder_number") or ""), record.get("status")
    if status == "draft":
        return t("Bestellung {} ist noch ein Entwurf. Bitte zuerst per Mail senden oder mit F9 öffnen", number)
    if status in ("billed", "closed"):
        return t("Bestellung {} ist schon berechnet", number)
    if status not in (*OPENED, "partially_billed"):
        return t("Zu Bestellung {} gibt es keine Rechnung, ihr Status: {}", number, show(status, "status"))
    return ""


def from_order(record: dict, proposal: dict, masters: Masters) -> tuple[FormSpec, dict, list[dict]]:
    """A bill for this order, from what Zoho says is still open there, and the form for it.

    Its number stands on the vendor's bill, and the due date follows from the terms of payment.
    """
    if problem := order_to_bill(record):
        raise InputError(problem)
    number, offered = str(record.get("purchaseorder_number") or ""), proposal.get("bill") or {}
    rows = [
        row
        for row in offered.get("line_items") or []
        if row.get("purchaseorder_item_id") and (to_decimal(row.get("quantity")) or ZERO) > 0
    ]
    if not rows:
        raise InputError(t("Zoho nennt zu Bestellung {} keine offenen Positionen", number))
    form = replace(FORMS["bill"], lines=(ORDER_FIELDS[1], *BILL_FIELDS))
    head = ("vendor_id", "vendor_name", "currency_id", "currency_code", "exchange_rate", "is_inclusive_tax")
    values, lines = load(form, {k: record[k] for k in head if k in record} | {"line_items": rows}, masters)
    kept = ("purchaseorder_item_id", "item_id", "name", "project_id", "customer_id", "is_billable", "tags")
    for line in lines:
        line["_line"] = {k: line["_line"][k] for k in kept if line["_line"].get(k)}
    values |= {"date": date.today(), "reference_number": number}
    if values.pop("exchange_rate", None):  # that was the rate of its day
        rate = to_decimal(values["currency"].data.get("exchange_rate"))
        values |= {"exchange_rate": rate} if rate else {}
    left: dict[str, Decimal] = {}
    for row in rows:
        key = str(row["purchaseorder_item_id"])
        left[key] = left.get(key, ZERO) + to_decimal(row["quantity"])
    values["_order"] = {"record": record, "worth": _worth(values, lines), "left": left}
    return form, values, lines


def credit_for(module: Module, record: dict, masters: Masters) -> tuple[dict, list[dict]]:
    """A credit note for this invoice, or a vendor credit for this bill, with the same lines and rate."""
    number = str(record.get(module.name_field) or "")
    if record.get("status") in ("draft", "void"):
        raise InputError(t("{} {} ist nicht gültig, dazu gibt es keine Gutschrift", module.single, number))
    values, lines = load(FORMS[CREDIT_FORMS[module.key]], record, masters)
    # discounts and the like are not documented for credits, so they are named and left to the person
    left_out = [label for label, _ in _charges(record, lines)]
    kept = ("tags", "unit") if module.key == "invoices" else ("tags", "unit", "item_id", "name", "project_id")
    for line in lines:
        line["_line"] = {k: line["_line"][k] for k in kept if line["_line"].get(k)}
    for key in ("notes", "terms"):  # those of a bill or an invoice
        values.pop(key, None)
    values |= {"date": date.today(), "reference_number": number}
    values["_credits"] = {"module": module, "record": record, "left_out": left_out}
    return values, lines


def _worth(values: dict, lines: list[dict]) -> tuple:
    """What the total of an invoice depends on."""
    parts = [(ln.get("quantity"), ln.get("rate"), ln["tax"].id if ln.get("tax") else "") for ln in lines]
    currency = values.get("currency")
    return currency.id if currency else "", values.get("tax_mode") if any(p[2] for p in parts) else "", parts


def for_month(record: dict, month: Month, masters: Masters, code: str) -> tuple[dict, list[dict]]:
    """A journal once more for another month: date and texts move there, the amounts stay to be checked.

    `code` is the language of the month names in these books.
    """
    day = date.fromisoformat(record["journal_date"][:10])
    was = Month.of(day)
    values, lines = load(FORMS["journal"], record, masters)
    values["date"] = month.day_like(day)
    for key in ("reference_number", "notes"):
        if values.get(key):
            values[key] = move(values[key], was, month, code)
    if values.pop("exchange_rate", None):  # that was the rate of its day
        rate = to_decimal(values["currency"].data.get("exchange_rate"))
        values |= {"exchange_rate": rate} if rate else {}
    for line in lines:
        old = line["_line"]
        line["description"] = move(line["description"], was, month, code)
        kept = ("customer_id", "customer_name", "project_id", "tags", "amount")
        line["_line"] = {k: old[k] for k in kept if k in old}
    rows = record.get("line_items") or []
    values["_source"] = {
        "id": str(record["journal_id"]),
        "name": t("Journal {} vom {}", record.get("entry_number"), show_date(day)),
        "month": was,
        "reference": record.get("reference_number") or "",
        "left_out": [
            *(str(f.get("label") or "") for f in record.get("custom_fields") or [] if f.get("value")),
            *(t("Steuer in Zeile {}", n) for n, row in enumerate(rows, 1) if row.get("tax_id")),
        ],
    }
    return values, lines


def _from_month(form: FormSpec, values: dict, lines: list[dict]) -> list[str]:
    """What to check in a journal made from one of another month."""
    source = values.get("_source")
    if not source:
        return []
    notes, month, was = [], Month.of(values["date"]), source["month"]
    if month > Month.of(date.today()):
        notes.append(t("{} hat noch nicht begonnen", month.title))
    if same_text(values.get("reference_number"), source["reference"]):
        notes.append(t("Referenz wie in {}", source["name"]))
    same = [n for n, ln in enumerate(lines, 1) if to_decimal((ln.get("_line") or {}).get("amount")) == ln["amount"]]
    if len(same) == len(lines):
        notes.append(t("Alle Beträge wie in {}", source["name"]))
    elif same:
        notes.append(t("Beträge wie in {}: Zeile {}", source["name"], ", ".join(map(str, same))))
    named = [f.label for f in form.fields if f.kind == "text" and strays(values.get(f.key) or "", month, was)]
    for number, line in enumerate(lines, 1):
        if strays(line.get("description") or "", month, was):
            named.append(t("Text in Zeile {}", number))
    if named:
        notes.append(t("Nennt noch einen anderen Monat: {}", ", ".join(named)))
    if source["left_out"]:
        notes.append(t("Nicht übernommen: {}", ", ".join(source["left_out"])))
    return notes


def _standing(records: list[dict]) -> dict:
    """What the form does not show, and what it shows but was new on each of the last two invoices.

    Own fields go along only if both agree on them. The rest belongs to one invoice, like the number of a
    fiscal receipt.
    """
    last, before = records[0], records[1] if len(records) > 1 else {}
    rows, earlier_rows = last.get("line_items") or [], before.get("line_items") or []
    descriptions, quantities = (
        {str(r.get(key) or "") for r in rows} - {str(r.get(key) or "") for r in earlier_rows} - {""}
        for key in ("description", "quantity")
    )
    earlier = {f.get("customfield_id"): f.get("value") for f in before.get("custom_fields") or []}
    own = [f for f in last.get("custom_fields") or [] if f.get("customfield_id") and f.get("value") not in (None, "")]
    return {
        "number": last.get("invoice_number") or "",
        "alone": not before,
        "texts": {k: str(last[k]) for k in TEXTS if last.get(k) and last[k] != before.get(k)},
        "descriptions": descriptions,
        "quantities": {to_decimal(q) for q in quantities} - {Decimal(1)},
        "hours": any(r.get("time_entry_ids") for r in rows),
        "template_id": last.get("template_id") or "",
        "template_name": last.get("template_name") or "",
        "custom_fields": [f for f in own if earlier.get(f["customfield_id"]) == f["value"]],
        "left_out": [
            str(f.get("label") or f["customfield_id"]) for f in own if earlier.get(f["customfield_id"]) != f["value"]
        ],
    }


def _from_last(form: FormSpec, values: dict, lines: list[dict]) -> tuple[dict, dict, list[tuple[str, str]], list[str]]:
    """Of the last invoices: what goes along, what must be read back, how the preview shows it, what to check."""
    was = values.get("_standing")
    if not was:
        return {}, {}, [], []
    body = {"template_id": was["template_id"]} if was["template_id"] else {}
    expect: dict = {}
    if fields := _custom_fields(was):
        body["custom_fields"] = fields
        labels = {str(f["customfield_id"]): str(f.get("label") or f["customfield_id"]) for f in was["custom_fields"]}

        def stored(found) -> str:
            have = {str(f.get("customfield_id")): str(f.get("value") or "") for f in found or []}
            gone = [f for f in fields if have.get(str(f["customfield_id"])) != str(f["value"])]
            return ", ".join(
                t(
                    "{} {} erwartet, {} gefunden",
                    labels[str(f["customfield_id"])],
                    f["value"],
                    have.get(str(f["customfield_id"])) or t("leer"),
                )
                for f in gone
            )

        expect["custom_fields"] = stored
    shown = [(str(f.get("label") or f["customfield_id"]), str(f["value"])) for f in was["custom_fields"]]
    if was["template_id"]:
        shown.append((t("PDF-Vorlage"), was["template_name"] or was["template_id"]))
    same = [f.label for f in form.fields if f.key in was["texts"] and values.get(f.key) == was["texts"][f.key]]
    for number, line in enumerate(lines, 1):
        if line.get("description") in was["descriptions"]:
            same.append(t("Text in Zeile {}", number))
        if line.get("quantity") in was["quantities"]:
            same.append(t("Menge in Zeile {}", number))
    notes = []
    if same:
        names = ", ".join(same)
        notes.append(
            t("Steht noch wie in {}: {}", was["number"], names)
            if was["alone"]
            else t("Steht noch wie in {}, war dort aber neu: {}", was["number"], names)
        )
    if was["left_out"]:
        names = ", ".join(was["left_out"])
        notes.append(
            t("Nicht übernommen, es gibt nur eine Rechnung zum Vergleich: {}", names)
            if was["alone"]
            else t("Nicht übernommen, weil es sich zuletzt geändert hat: {}", names)
        )
    if was["hours"]:
        notes.append(
            t("{} rechnete erfasste Zeiten ab. Diese hier tut das nicht, dafür gibt es 5.5 im Menü.", was["number"])
        )
    return body, expect, shown, notes


def need(form: FormSpec, values: dict, lines: list[dict], free: tuple[str, ...] = ()) -> None:
    for spec in form.fields:
        if spec.required and asked(spec, values) and spec.key not in free and values.get(spec.key) in (None, "", ()):
            raise InputError(t("{} fehlt", spec.label))
    for number, line in enumerate(lines, 1):
        for spec in form.lines:
            if spec.required and asked(spec, {**values, **line}) and line.get(spec.key) in (None, ""):
                raise InputError(t("Zeile {}: {} fehlt", number, spec.label))


def in_force(values: dict, lines: list[dict]) -> None:
    """Refuse a tax rate that Zoho has put by. What is copied or filled in from the last document may still name it."""
    for number, row in enumerate((values, *lines)):
        tax = row.get("tax")
        if isinstance(tax, Choice) and not tax_active(tax.data):
            text = t("Der Steuersatz {} ist in Zoho nicht mehr aktiv, F4 zeigt die anderen", tax.label)
            raise InputError(t("Zeile {}: {}", number, text) if number else text)


def _num(value: Decimal) -> int | float:
    """A JSON number. Amounts of money stay exact in a float up to 15 digits."""
    if len(value.normalize().as_tuple().digits) > 15:
        raise InputError(t("{} hat zu viele Stellen", value))
    return int(value) if value == value.to_integral_value() else float(value)


def _clean(body: dict) -> dict:
    return {k: v for k, v in body.items() if v is not None}


def _money(values: dict, masters: Masters) -> tuple[Choice, Decimal]:
    """Currency and rate. A foreign currency without a rate is refused, Zoho would take its own."""
    currency: Choice = values["currency"]
    if currency.id == masters.base_currency().id:
        return currency, Decimal(1)
    rate = values.get("exchange_rate")
    if not rate or rate <= 0:
        raise InputError(t("Kurs für {} fehlt", currency.label))
    return currency, rate


def _taxes(values: dict, lines: list[dict], amounts: list[Decimal]) -> tuple[bool, Decimal, Decimal, Decimal]:
    """Gross or net, then net, tax and gross of the document."""
    rates = [to_decimal(line["tax"].data.get("tax_percentage")) for line in lines if line.get("tax")]
    # with 0 % both answers come to the same amounts, only a rate that Zoho does not name has to be asked for
    if any(rate != 0 for rate in rates) and not values.get("tax_mode"):
        raise InputError(t("Preise sind brutto oder netto? Bei Zeilen mit Steuer ist die Angabe Pflicht"))
    gross = values.get("tax_mode") == "gross"
    tax = ZERO
    for line, amount in zip(lines, amounts, strict=True):
        percent = to_decimal(line["tax"].data.get("tax_percentage")) if line.get("tax") else ZERO
        percent = percent or ZERO
        tax += round_half_up(amount * percent / (100 + percent) if gross else amount * percent / 100)
    total = sum(amounts, ZERO)
    return (gross, total - tax, tax, total) if gross else (gross, total, tax, total + tax)


def _expected_sum(gross: bool, tax: Decimal, net: Decimal, total: Decimal) -> dict:
    """What can be known for sure. With net prices the tax is Zoho's rounding, so the net sum is compared."""
    return {"total": total} if gross or not tax else {"sub_total": net}


def _custom_fields(record: dict) -> list[dict] | None:
    rows = []
    for f in record.get("custom_fields") or []:
        # payments and bookings of the bank are documented with a position and a label instead of this id
        name = ("customfield_id",) if f.get("customfield_id") else ("index", "label")
        if f.get("value") not in (None, "") and any(f.get(k) for k in name):
            rows.append({k: f[k] for k in name if f.get(k)} | {"value": f["value"]})
    return rows or None


def _own_field(record: dict | None, name: str) -> dict | None:
    """The custom field called TIN, VRN or Tax Number, "TIN No" counts too."""
    rows = (record or {}).get("custom_fields") or []
    return next((f for f in rows if own_name(f.get("label")) == name and f.get("customfield_id")), None)


def _tags(line: dict) -> list[dict] | None:
    rows = [
        {"tag_id": t["tag_id"], "tag_option_id": t["tag_option_id"]}
        for t in line.get("tags") or []
        if t.get("tag_id") and t.get("tag_option_id")
    ]
    return rows or None


def _keep(record: dict | None, *keys: str) -> dict:
    """Fields a form does not show. A change replaces the record, so they go back as they are."""
    record = record or {}
    out = {k: record[k] for k in keys if record.get(k) not in (None, "", [], {})}
    if record and (fields := _custom_fields(record)):
        out["custom_fields"] = fields
    return out


def _keep_line(line: dict, *keys: str) -> dict:
    old = line.get("_line") or {}
    out = {k: old[k] for k in keys if old.get(k) not in (None, "", [], {})}
    if tags := _tags(old):
        out["tags"] = tags
    return out


# what Zoho works into the total by itself; the form shows it nowhere else
CHARGES = {"discount": "Rabatt", "shipping_charge": "Versandkosten", "adjustment": "Anpassung"}
TOGETHER = (*CHARGES, "discount_type", "is_discount_before_tax", "adjustment_description")


def _counts(value) -> bool:
    """Whether a charge is more than nothing. A discount may be a percentage such as "10.00%"."""
    number = to_decimal(str(value or 0).strip(" %"))
    return number is None or number != 0


def _charges(body: dict, lines: list[dict]) -> list[tuple[str, str]]:
    """Discounts and the like, as the preview shows them."""

    def text(value) -> str:
        return str(value) if "%" in str(value) else show_amount(value)

    out = [(t(label), text(body[key])) for key, label in CHARGES.items() if _counts(body.get(key))]
    for number, line in enumerate(lines, 1):
        if _counts(discount := (line.get("_line") or {}).get("discount")):
            out.append((t("Rabatt in Zeile {}", number), text(discount)))
    return out


def _sales_line(line: dict, *kept: str) -> dict:
    """A line of a quote or an invoice."""
    return {
        **_keep_line(line, "line_item_id", "unit", "discount", "header_name", *kept),
        "item_id": line["item"].id if line.get("item") else None,
        "name": line.get("name") or "",
        "description": line.get("description") or "",
        "rate": _num(line["rate"]),
        "quantity": _num(line["quantity"]),
        "tax_id": line["tax"].id if line.get("tax") else "",
        "account_id": line["account"].id if line.get("account") else None,
    }


def _project_line(line: dict, *kept: str) -> dict:
    """The same with a project of its own. One that was taken out goes along empty."""
    had = (line.get("_line") or {}).get("project_id")
    project = line["project"].id if line.get("project") else ("" if had else None)
    return _clean({**_sales_line(line, *kept), "project_id": project})


def _bill_line(line: dict, *kept: str) -> dict:
    """A line of a bill or a vendor credit."""
    return {
        **_keep_line(line, "line_item_id", "item_id", "name", "project_id", *kept),
        "account_id": line["account"].id,
        "description": line.get("description") or "",
        "rate": _num(line["rate"]),
        "quantity": _num(line["quantity"]),
        "tax_id": line["tax"].id if line.get("tax") else "",
    }


def _order_line(line: dict) -> dict:
    """A line of an order to a vendor: the names of a sale, the account of a bill."""
    return _clean(_sales_line(line, "project_id", "location_id", "line_item_category"))


def _sales_amounts(lines: list[dict]) -> list[Decimal]:
    amounts = _line_amounts(lines)
    if any(not (line.get("name") or line.get("description") or line.get("item")) for line in lines):
        raise InputError(t("Jede Position braucht Artikel, Bezeichnung oder Text"))
    return amounts


def preview_of(form: FormSpec, values: dict, extra: list[tuple[str, str]]) -> tuple[tuple[str, str], ...]:
    shown = [(f.label, write_field(f, values.get(f.key))) for f in form.fields if values.get(f.key) not in (None, "")]
    return tuple(shown + extra)


def what_changed(form: FormSpec, was: dict, values: dict, but: tuple[str, ...] = ()) -> list[tuple[str, str]]:
    """What the fields said that are different now."""
    return [
        (t("{} bisher", f.label), write_field(f, was.get(f.key)) or t("leer"))
        for f in form.fields
        if f.key not in but and asked(f, was) and write_field(f, was.get(f.key)) != write_field(f, values.get(f.key))
    ]


def table_of(form: FormSpec, lines: list[dict]) -> tuple[tuple[str, ...], ...]:
    used = [f for f in form.lines if any(line.get(f.key) not in (None, "") for line in lines)]
    if not lines:
        return ()
    head = tuple(f.label for f in used)
    rows = [tuple(write_field(f, line.get(f.key)) for f in used) for line in lines]
    hidden = {}  # what a line carries along without a field for it
    if form.key in (*TAGGED, "bill", "journal"):
        hidden[t("Tags")] = [_tag_text(line) for line in lines]
    if form.key == "invoice":
        hidden[t("Stunden")] = [(line.get("_line") or {}).get("clock") or "" for line in lines]
    if form.key == "journal":
        hidden[t("Kontakt")] = [str((line.get("_line") or {}).get("customer_name") or "") for line in lines]
    if any("_was" in line for line in lines):  # a payment that is changed
        hidden[t("Bisher")] = [show_amount(line["_was"]) for line in lines]
    for title, texts in hidden.items():
        if any(texts):
            head, rows = (*head, title), [(*row, text) for row, text in zip(rows, texts, strict=True)]
    return (head, *rows)


def _tag_text(line: dict) -> str:
    tags = (line.get("_line") or {}).get("tags") or []
    return ", ".join(f"{tag.get('tag_name') or tag.get('tag_id')}: {tag.get('tag_option_name') or ''}" for tag in tags)


@dataclass
class _Draft:
    """What a builder hands over; build() makes the Plan of it."""

    body: dict
    expect: dict
    extra: list[tuple[str, str]]
    search: Search | None = None
    notes: tuple[str, ...] = ()
    params: dict = field(default_factory=dict)
    source: Source | None = None
    taken: Taken | None = None
    then: Callable[[dict], Plan] | None = None
    beside: Callable[[], str] | None = None
    trace: Trace | None = None


def status_in(*good: str, kind: str = "status") -> Callable[[object], str]:
    """For the read-back: one of these words of Zoho, the first is the one to name."""

    def reached(found) -> str:
        if found in good:
            return ""
        return t("{} erwartet, {} gefunden", show(good[0], kind), show(found, kind) or t("leer"))

    return reached


def switched(wanted: bool) -> Callable[[object], str]:
    """For the read-back: yes or no, in the words of the person."""

    def same(found) -> str:
        return "" if bool(found) is wanted else t("{} erwartet, {} gefunden", show(wanted), show(bool(found)))

    return same


def _told(wanted) -> Callable[[object], str]:
    """For the read-back: this value, if Zoho names the field at all. Not every record is documented with it."""

    def same(found) -> str:
        if found is None:
            return ""
        if isinstance(wanted, Decimal):
            have, shown = to_decimal(found), show_rate(wanted)
            if have is not None and abs(have - wanted) <= max(Decimal("0.005"), abs(wanted) / 100000):
                return ""
            return t("{} erwartet, {} gefunden", shown, show_rate(found) if have is not None else found)
        # Zoho may write a kind of payment in its own way
        want, have = ("".join(str(v or "").split()).casefold() for v in (wanted, found))
        return "" if want == have else t("{} erwartet, {} gefunden", wanted or t("leer"), found or t("leer"))

    return same


def _still_there(fields: list[dict]) -> Callable[[object], str]:
    """For the read-back: these custom fields with their values. Only what has gone wrong is named."""

    def stored(found) -> str:
        rows = [f for f in found or [] if isinstance(f, dict)]
        gone = []
        for own in fields:
            name = next(k for k in ("customfield_id", "label", "index") if own.get(k))
            have = next((str(f.get("value") or "") for f in rows if str(f.get(name)) == str(own[name])), "")
            if have.strip() != str(own["value"]).strip():
                gone.append(t("{} erwartet, {} gefunden", own["value"] or t("leer"), have or t("leer")))
        return ", ".join(gone)

    return stored


def _on_statement(old: dict, moved: bool) -> list[str]:
    """What to know before a booking changes that the statement of the bank already counts on."""
    notes = []
    if old.get("reconcile_status") == "reconciled":
        notes.append(t("Achtung: In Zoho ist diese Buchung schon mit dem Kontoauszug abgestimmt."))
    if moved and _has_line(old):
        notes.append(
            t(
                "Hinter dieser Buchung steht ein Bankumsatz. Was daraus wird, ist nicht dokumentiert: bitte danach "
                "im Bankabgleich nachsehen."
            )
        )
    return notes


def _has_line(record: dict) -> bool:
    """A line of the bank stands behind this booking. The record of a payment says it another way than the list."""
    return is_linked(record) or bool(record.get("imported_transactions"))


def _near(day: date, days: int) -> dict:
    return {
        "date_start": (day - timedelta(days=days)).isoformat(),
        "date_end": (day + timedelta(days=days)).isoformat(),
    }


def _same_amount(row: dict, key: str, amount: Decimal) -> bool:
    have = to_decimal(row.get(key))
    return have is not None and abs(have - amount) <= Decimal("0.005")


def _within(row: dict, day: date, days: int, key: str = "date") -> bool:
    try:
        return abs(date.fromisoformat(str(row.get(key))[:10]) - day).days <= days
    except ValueError:
        return True


def _contact(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    kind = form.key
    person = {k: values.get(k) or "" for k in ("first_name", "last_name", "email", "phone")}
    body = {
        **_keep(old, "payment_terms", "payment_terms_label", "credit_limit", "language_code", "facebook", "twitter"),
        "contact_name": values["contact_name"],
        "company_name": values.get("company_name") or "",
        "contact_type": kind,
        "currency_id": values["currency"].id,
        "website": values.get("website") or "",
        "notes": values.get("notes") or "",
    }
    address = {k: v for k, v in ((old or {}).get("billing_address") or {}).items() if k != "address_id" and v}
    address.update({k: values.get(k) or "" for k in ("address", "city", "country")})
    if any(address.values()):
        body["billing_address"] = address
    persons = [
        {
            k: p[k]
            for k in (
                "contact_person_id",
                "salutation",
                "first_name",
                "last_name",
                "email",
                "phone",
                "mobile",
                "designation",
                "department",
                "is_primary_contact",
            )
            if p.get(k)
        }
        for p in (old or {}).get("contact_persons") or []
    ]
    if any(person.values()) or persons:
        main = next((p for p in persons if p.get("is_primary_contact")), None)
        if main is None:
            main = {"is_primary_contact": True}
            persons.insert(0, main)
        main.update(person)
        body["contact_persons"] = persons
    name = values["contact_name"]
    expect = {"contact_name": name, "contact_type": kind}
    if kind == "vendor":
        _payment_terms(values, old, body, expect)
    _tax_numbers(kind, values, masters, old, body, expect)
    return _Draft(
        body,
        expect,
        [],
        Search(
            "contacts",
            "contacts",
            {"contact_name_contains": name.split()[0][:100], "filter_by": "Status.All"},
            lambda r: same_text(r.get("contact_name"), name),
            lambda r: (
                f"{r.get('contact_name')} ({t('Kunde') if r.get('contact_type') == 'customer' else t('Lieferant')}, "
                f"{show(r.get('status'), 'status')})"
            ),
        ),
    )


def _payment_terms(values: dict, old: dict | None, body: dict, expect: dict) -> None:
    """Into the body and into what the read-back must show."""
    days, was = values.get("payment_terms"), to_decimal((old or {}).get("payment_terms"))
    if days is None and was is not None and was > 0:
        days = ZERO  # emptied
    if days is not None:
        if days != was:
            body["payment_terms"] = int(days)
            body["payment_terms_label"] = f"Net {int(days)}" if days else "Due on Receipt"
        expect["payment_terms"] = int(days)


def _tax_numbers(kind: str, values: dict, masters: Masters, old: dict | None, body: dict, expect: dict) -> None:
    """TIN, VRN and Tax Number, into the body and into what the read-back must show."""
    wanted, labels = {}, {}
    for key in OWN_FIELDS:
        text, have = values.get(key) or "", _own_field(old, key)
        if text or have:
            field_id = str(have["customfield_id"]) if have else masters.own_field(kind, key)
            wanted[field_id], labels[field_id] = text, OWN_FIELDS[key]
    if not wanted:
        return
    others = [f for f in body.get("custom_fields") or [] if str(f.get("customfield_id")) not in wanted]
    body["custom_fields"] = others + [{"customfield_id": k, "value": v} for k, v in wanted.items()]

    def stored(found) -> str:
        have = {str(f.get("customfield_id")): str(f.get("value") or "") for f in found or []}
        return ", ".join(
            t("{} {} erwartet, {} gefunden", labels[k], v or t("leer"), have.get(k) or t("leer"))
            for k, v in wanted.items()
            if have.get(k, "").strip() != v.strip()
        )

    expect["custom_fields"] = stored


def _expense(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    currency, rate = _money(values, masters)
    if not lines:
        raise InputError(t("Mindestens eine Position erfassen"))
    amounts = [line["amount"] for line in lines]
    if any(a <= 0 for a in amounts):
        raise InputError(t("Beträge müssen größer als null sein"))
    gross, net, tax, total = _taxes(values, lines, amounts)
    day, through = values["date"], values["paid_through"]
    if any(line["account"].id == through.id for line in lines):
        raise InputError(t("Konto und Bezahlt über sind dasselbe Konto"))
    body = {
        **_keep(old, "merchant_id", "customer_id", "project_id", "is_billable", "tags"),
        "date": day.isoformat(),
        "account_id": lines[0]["account"].id,
        "paid_through_account_id": through.id,
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        "is_inclusive_tax": gross,
        "payment_mode": values.get("payment_mode") or "",
        "reference_number": values.get("reference_number") or "",
        "description": values.get("description") or "",
        "vendor_id": values["vendor"].id if values.get("vendor") else None,
        "line_items": [
            {
                **_keep_line(line, "line_item_id"),
                "account_id": line["account"].id,
                "amount": _num(line["amount"]),
                "tax_id": line["tax"].id if line.get("tax") else "",
                "description": line.get("description") or "",
            }
            for line in lines
        ],
    }
    if "tags" in body and (tags := _tags(old or {})):
        body["tags"] = tags
    expect = {
        "date": day.isoformat(),
        "paid_through_account_id": through.id,
        "currency_id": currency.id,
        "reference_number": body["reference_number"],
        **_expected_sum(gross, tax, net, total),
        "line_items": [{"account_id": line["account"].id, "amount": line["amount"]} for line in lines],
    }
    return _Draft(
        _clean(body),
        _clean(expect),
        _sums(net, tax, total, currency, rate, masters),
        Search(
            "expenses",
            "expenses",
            _near(day, 0),
            lambda r: _within(r, day, 0) and _same_amount(r, "total", total),
            lambda r: (
                f"{show_date(r.get('date'))} {r.get('account_name')} {show_amount(r.get('total'))} "
                f"{r.get('currency_code')} {r.get('reference_number') or ''}".strip()
            ),
        ),
    )


def _sums(net: Decimal, tax: Decimal, total: Decimal, currency: Choice, rate: Decimal, masters: Masters) -> list:
    out = (
        [(t("Netto"), f"{show_amount(net)} {currency.label}"), (t("Steuer"), f"{show_amount(tax)} {currency.label}")]
        if tax
        else []
    )
    out.append((t("Gesamt"), f"{show_amount(total)} {currency.label}"))
    if rate != 1:
        out.append(
            (
                t("Entspricht"),
                t("{} {} zum Kurs {}", show_amount(total * rate), masters.base_currency().label, show_rate(rate)),
            )
        )
    return out


def _sums_with(charges: list[tuple[str, str]], *sums) -> tuple[list[tuple[str, str]], list[str]]:
    """The sums for the preview and a note. With a discount only the sum of the lines is known here."""
    if not charges:
        return _sums(*sums), []
    _net, _tax, total, currency = sums[:4]
    shown = [(t("Summe der Zeilen"), f"{show_amount(total)} {currency.label}"), *charges]
    return shown, [t("Die Endsumme rechnet Zoho, hier fehlt noch: {}", ", ".join(label for label, _ in charges))]


def _line_amounts(lines: list[dict]) -> list[Decimal]:
    if not lines:
        raise InputError(t("Mindestens eine Position erfassen"))
    return [round_half_up(line["quantity"] * line["rate"]) for line in lines]


def _due(values: dict) -> date:
    due = values.get("due_date") or values["date"]
    if due < values["date"]:
        raise InputError(t("Fällig liegt vor dem Datum"))
    return due


def _bill(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    currency, rate = _money(values, masters)
    amounts = _line_amounts(lines)
    gross, net, tax, total = _taxes(values, lines, amounts)
    if total <= 0:
        raise InputError(t("Die Summe muss größer als null sein"))
    vendor, number, day, due = values["vendor"], values["bill_number"], values["date"], _due(values)
    ordered, ordered_back, order, check, source = ({}, {}, [], [], None) if old else _ordered(values, lines)
    rows = [_bill_line(line, "customer_id", "is_billable", "purchaseorder_item_id") for line in lines]
    if ordered:  # only that form asks for the names
        rows = [{**row, "name": line.get("name") or ""} for row, line in zip(rows, lines, strict=True)]
    body = {
        **ordered,
        **_keep(old, "terms", "adjustment", "adjustment_description", "purchaseorder_ids"),
        "vendor_id": vendor.id,
        "bill_number": number,
        "date": day.isoformat(),
        "due_date": due.isoformat(),
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        "is_inclusive_tax": gross,
        "reference_number": values.get("reference_number") or "",
        "notes": values.get("notes") or "",
        "line_items": rows,
    }
    expect = {
        "vendor_id": vendor.id,
        "bill_number": number,
        "date": day.isoformat(),
        "due_date": due.isoformat(),
        "currency_id": currency.id,
        **_expected_sum(gross, tax, net, total),
        "line_items": [{"account_id": line["account"].id} for line in lines],
        **ordered_back,
    }
    if "adjustment" in body:
        expect.pop("total", None)
    notes, terms = check, to_decimal(vendor.data.get("payment_terms"))
    if not old and terms and not values.get("due_date"):
        label = vendor.data.get("payment_terms_label") or show_rate(terms)
        notes = [t("Fällig ist leer und gilt als sofort. Das Zahlungsziel des Lieferanten ist: {}", label), *notes]
    return _Draft(
        body,
        expect,
        [*order, *_sums(net, tax, total, currency, rate, masters)],
        Search(
            "bills",
            "bills",
            {"vendor_id": vendor.id},
            lambda r: r.get("status") != "void" and same_text(r.get("bill_number"), number),
            lambda r: t(
                "{} vom {} über {} {} ({})",
                r.get("bill_number"),
                show_date(r.get("date")),
                show_amount(r.get("total")),
                r.get("currency_code"),
                show(r.get("status"), "status"),
            ),
        ),
        notes=tuple(notes),
        source=source,
    )


def _same_document(
    key: str, who: Choice, number: str | None, day: date, total: Decimal, dead: str, since: str = ""
) -> Search:
    """Documents of this contact with the same number, or with the same total on the same day.

    What is made from another record could have been made from it on any day `since` then.
    """
    module, party = MODULES[key], "vendor" if key in ("vendorcredits", "purchaseorders") else "customer"
    name = module.name_field

    def same(row: dict) -> bool:
        if row.get("status") == dead or str(row.get(f"{party}_id") or who.id) != who.id:
            return False
        when = str(row.get("date") or "") >= since if since else _within(row, day, 0)
        return same_text(row.get(name), number) or (when and _same_amount(row, "total", total))

    return Search(
        module.path,
        module.list_key,
        # no filter for the vendor of a credit is documented
        dict(module.params) if key == "vendorcredits" else {f"{party}_id": who.id},
        same,
        lambda r: t(
            "{} vom {} über {} {} ({})",
            r.get(name),
            show_date(r.get("date")),
            show_amount(r.get("total")),
            r.get("currency_code"),
            show(r.get("status"), "status"),
        ),
    )


def _estimate(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    currency, rate = _money(values, masters)
    amounts = _sales_amounts(lines)
    gross, net, tax, total = _taxes(values, lines, amounts)
    customer, number, day = values["customer"], values.get("estimate_number"), values["date"]
    until, project = values.get("expiry_date"), values.get("project")
    if until and until < day:
        raise InputError(t("Gültig bis liegt vor dem Datum"))
    persons = [
        {k: p[k] for k in ("contact_person_id", "communication_preference") if p.get(k)}
        for p in (old or {}).get("contact_persons_associated") or []
    ]
    empty = "" if old else None
    body = {
        **_keep(
            old,
            "template_id",
            "contact_persons",
            "salesperson_id",
            "salesperson_name",
            "location_id",
            "accept_retainer",
            "retainer_percentage",
            *TOGETHER,
        ),
        "contact_persons_associated": persons or None,
        "tags": _tags(old or {}),
        "customer_id": customer.id,
        "estimate_number": number or None,
        "date": day.isoformat(),
        "expiry_date": until.isoformat() if until else empty,
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        "is_inclusive_tax": gross,
        "reference_number": values.get("reference_number") or "",
        "subject_content": values.get("subject_content") or empty,
        "project_id": project.id if project else empty,
        "notes": values.get("notes") or "",
        "terms": values.get("terms") or empty,
        "line_items": [_clean(_sales_line(line, "project_id")) for line in lines],
    }
    charges = _charges(body, lines)
    shown, notes = _sums_with(charges, net, tax, total, currency, rate, masters)
    expect = {
        "customer_id": customer.id,
        "estimate_number": number,
        "date": day.isoformat(),
        "expiry_date": until.isoformat() if until else empty,
        "currency_id": currency.id,
        "line_items": [{"rate": line["rate"], "quantity": line["quantity"]} for line in lines],
        **{k: values[k] for k in ("subject_content", "terms") if values.get(k)},
        **({} if charges else _expected_sum(gross, tax, net, total)),
    }
    if not old:
        notes.append(t("Das Angebot wird als Entwurf angelegt und nicht verschickt."))
    elif old.get("status") not in ("draft", None):
        notes.append(t("Der Kunde kennt vielleicht den bisherigen Stand: {}", show(old["status"], "status")))
    return _Draft(
        _clean(body),
        _clean(expect),
        shown,
        _same_document("estimates", customer, number, day, total, "declined"),
        tuple(notes),
        _own_number(number, (old or {}).get("estimate_number")),
    )


def _salesorder(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    """An order from a customer. Nothing is booked with it, only with the invoice for it."""
    currency, rate = _money(values, masters)
    amounts = _sales_amounts(lines)
    gross, net, tax, total = _taxes(values, lines, amounts)
    customer, number, day = values["customer"], values.get("salesorder_number"), values["date"]
    until = values.get("shipment_date")
    if until and until < day:
        raise InputError(t("Der Liefertermin liegt vor dem Datum"))
    offered, offered_back, offer, more, source = ({}, {}, [], [], None) if old else _behind(form, values, lines)
    persons = [
        {k: p[k] for k in ("contact_person_id", "communication_preference") if p.get(k)}
        for p in (old or {}).get("contact_persons_associated") or []
    ]
    empty = "" if old else None
    body = {
        **offered,
        **_keep(
            old,
            "template_id",
            "salesperson_id",
            "salesperson_name",
            "merchant_id",
            "location_id",
            "pricebook_id",
            "delivery_method",
            "billing_address_id",
            "shipping_address_id",
            "crm_owner_id",
            "zcrm_potential_id",
            *TOGETHER,
        ),
        "contact_persons_associated": persons or None,
        "tags": _tags(old or {}),
        "customer_id": customer.id,
        "salesorder_number": number or None,
        "date": day.isoformat(),
        "shipment_date": until.isoformat() if until else empty,
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        "is_inclusive_tax": gross,
        "reference_number": values.get("reference_number") or "",
        "notes": values.get("notes") or "",
        "terms": values.get("terms") or empty,
        "line_items": [_project_line(line, "location_id", "line_item_category") for line in lines],
    }
    charges = _charges(body, lines)
    shown, later = _sums_with(charges, net, tax, total, currency, rate, masters)
    expect = {
        "customer_id": customer.id,
        "salesorder_number": number,
        "date": day.isoformat(),
        "shipment_date": until.isoformat() if until else empty,
        "currency_id": currency.id,
        "line_items": [
            {"rate": line["rate"], "quantity": line["quantity"]}
            | ({"project_id": line["project"].id} if line.get("project") else {})
            for line in lines
        ],
        **({"terms": values["terms"]} if values.get("terms") else {}),
        **({} if charges else _expected_sum(gross, tax, net, total)),
        **offered_back,
        # Zoho refuses the quote behind it in a change, so nothing but the reading back tells that the link stays
        "estimate_id": offered_back.get("estimate_id") or (old or {}).get("estimate_id") or None,
    }
    notes = [*more, *later]
    if not old:
        notes.insert(0, t("Der Auftrag wird als Entwurf angelegt und nicht verschickt."))
    elif old.get("status") not in ("draft", None):
        notes.append(t("Der Kunde kennt vielleicht den bisherigen Stand: {}", show(old["status"], "status")))
    if is_invoiced(old or {}):
        notes.append(t("Zu diesem Auftrag gibt es schon eine Rechnung. Sie ändert sich nicht mit."))
    since = min(str(source.before.get("date") or "")[:10], day.isoformat()) if source else ""
    return _Draft(
        _clean(body),
        _clean(expect),
        [*offer, *shown],
        _same_document("salesorders", customer, number, day, offered_back.get("total", total), "void", since),
        tuple(notes),
        _own_number(number, (old or {}).get("salesorder_number")),
        source=source,
    )


def is_invoiced(order: dict) -> bool:
    """Something of this order from a customer stands on an invoice."""
    return order.get("status") in ("partially_invoiced", "invoiced", "closed") or bool(_invoices_of(order))


def _invoices_of(order: dict) -> list[dict]:
    """The invoices for an order from a customer, if Zoho names them. Only its inventory is documented with them."""
    return [row for row in order.get("invoices") or [] if not is_void(row)]


def _comes_from_order(invoice: dict) -> bool:
    lines = invoice.get("line_items") or []
    return bool(invoice.get("salesorder_id") or any(line.get("salesorder_item_id") for line in lines))


def _sold(values: dict, lines: list[dict]) -> tuple[dict, dict, list[tuple[str, str]], list[str], Source | None]:
    """Of the order behind an invoice: what goes along, what must be read back, preview, notes and what to watch."""
    order = values.get("_sold")
    if not order:
        return {}, {}, [], [], None
    record, left = order["record"], order["left"]
    number, partly = str(record.get("salesorder_number") or ""), record.get("status") == "partially_invoiced"
    if values["customer"].id != str(record.get("customer_id")):
        raise InputError(t("Auftrag {} gehört zu {}, der Kunde muss bleiben", number, record.get("customer_name")))
    taken: dict[str, Decimal] = {}
    notes = []
    for place, line in enumerate(lines, 1):
        if key := _ordered_as(line):
            taken[key] = taken.get(key, ZERO) + line["quantity"]
            if taken[key] > left.get(key, ZERO):
                more = t("Zeile {}: mehr, als an Auftrag {} noch offen ist. Zoho kann das ablehnen", place, number)
                notes.append(more)
    if not taken:
        raise InputError(t("Keine Position stammt noch aus Auftrag {}, so gehört die Rechnung nicht zu ihm", number))
    worth = f"{show_amount(record.get('total'))} {record.get('currency_code') or ''}".strip()
    if partly and any(row.get("quantity_invoiced") is None for row in record.get("line_items") or []):
        notes.append(
            t("Auftrag {} ist schon teilweise abgerechnet, und Zoho nennt die Mengen nicht. Bitte jede prüfen.", number)
        )
    elif partly:
        notes.append(t("Auftrag {} ist schon teilweise abgerechnet, hier steht der Rest laut Zoho.", number))
    if there := _invoices_of(record):
        names = ", ".join(f"{row.get('invoice_number')} ({show(row.get('status'), 'status')})" for row in there)
        notes.append(t("Zu Auftrag {} gibt es schon: {}", number, names))
    if any(taken.get(key, ZERO) < quantity for key, quantity in left.items()):
        notes.append(t("Der Rest von Auftrag {} bleibt offen.", number))
    same = _worth(values, lines) == order["worth"]
    if not same:
        notes.append(t("Die Positionen weichen von Auftrag {} über {} ab", number, worth))
    texts = [
        f.label for f in FORMS["invoice"].fields if values.get(f.key) and values[f.key] == order["texts"].get(f.key)
    ]
    if texts:
        notes.append(t("Steht noch wie in {}: {}", number, ", ".join(texts)))
    kept = (*TOGETHER, "salesperson_id", "salesperson_name")
    body = {k: record[k] for k in kept if record.get(k) not in (None, "")}
    if partly:  # a percentage is meant for every part, an amount may be on an invoice already
        once = [key for key in CHARGES if _counts(body.get(key)) and "%" not in str(body[key])]
        body = {k: v for k, v in body.items() if k not in once}
        if once:
            names = ", ".join(t(CHARGES[key]) for key in once)
            notes.append(t("Nicht übernommen, weil vielleicht schon abgerechnet: {}", names))
    if own := [str(f.get("label") or "") for f in record.get("custom_fields") or [] if f.get("value")]:
        notes.append(t("Nicht übernommen: {}", ", ".join(own)))
    # what an order says while the invoice for it is a draft is not documented, so the lines of the invoice have to tell
    source = Source(target_of(MODULES["salesorders"]), record, {}, t("Auftrag {}", number))
    whole = same and not partly and record.get("total") is not None
    expect = {"total": to_decimal(record["total"])} if whole else {}
    shown = [(t("Auftrag"), f"{number}, {worth}, {show(record.get('status'), 'status')}")]
    return body, expect, shown, notes, source


def _order(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    """An order to a vendor. Nothing is booked with it, only with the bill for it."""
    currency, rate = _money(values, masters)
    amounts = _sales_amounts(lines)
    gross, net, tax, total = _taxes(values, lines, amounts)
    vendor, number, day = values["vendor"], values.get("purchaseorder_number"), values["date"]
    until = values.get("delivery_date")
    if until and until < day:
        raise InputError(t("Der Liefertermin liegt vor dem Datum"))
    persons = [
        {k: p[k] for k in ("contact_person_id", "communication_preference") if p.get(k)}
        for p in (old or {}).get("contact_persons_associated") or []
    ]
    empty = "" if old else None
    body = {
        **_keep(
            old,
            "template_id",
            "location_id",
            "pricebook_id",
            "billing_address_id",
            "delivery_org_address_id",
            "delivery_customer_id",
            "attention",
            "ship_via",
            "salesorder_id",
            "crm_owner_id",
            "discount_account_id",
            *TOGETHER,
        ),
        "contact_persons_associated": persons or None,
        "tags": _tags(old or {}),
        "vendor_id": vendor.id,
        "purchaseorder_number": number or None,
        "date": day.isoformat(),
        "delivery_date": until.isoformat() if until else empty,
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        "is_inclusive_tax": gross,
        "reference_number": values.get("reference_number") or "",
        "notes": values.get("notes") or "",
        "terms": values.get("terms") or empty,
        "line_items": [_order_line(line) for line in lines],
    }
    charges = _charges(body, lines)
    shown, notes = _sums_with(charges, net, tax, total, currency, rate, masters)
    expect = {
        "vendor_id": vendor.id,
        "purchaseorder_number": number,
        "date": day.isoformat(),
        "delivery_date": until.isoformat() if until else empty,
        "currency_id": currency.id,
        "line_items": [
            {"account_id": line["account"].id, "rate": line["rate"], "quantity": line["quantity"]} for line in lines
        ],
        **({"terms": values["terms"]} if values.get("terms") else {}),
        **({} if charges else _expected_sum(gross, tax, net, total)),
    }
    if not old:
        notes.append(t("Die Bestellung wird als Entwurf angelegt und nicht verschickt."))
    elif old.get("status") not in ("draft", None):
        notes.append(t("Der Lieferant kennt vielleicht den bisherigen Stand: {}", show(old["status"], "status")))
    if is_billed(old or {}):
        notes.append(t("Zu dieser Bestellung gibt es schon eine Eingangsrechnung. Sie ändert sich nicht mit."))
    return _Draft(
        _clean(body),
        _clean(expect),
        shown,
        _same_document("purchaseorders", vendor, number, day, total, "cancelled"),
        tuple(notes),
        _own_number(number, (old or {}).get("purchaseorder_number")),
    )


def is_billed(order: dict) -> bool:
    """Something of this order stands on a bill, or somebody has said so."""
    return order.get("status") in ("partially_billed", "billed", "closed")


def _ordered(values: dict, lines: list[dict]) -> tuple[dict, dict, list[tuple[str, str]], list[str], Source | None]:
    """Of the order behind a bill: what goes along, what must be read back, preview, notes and what to watch."""
    order = values.get("_order")
    if not order:
        return {}, {}, [], [], None
    record, left = order["record"], order["left"]
    number, order_id = str(record.get("purchaseorder_number") or ""), str(record["purchaseorder_id"])
    if values["vendor"].id != str(record.get("vendor_id")):
        whose = record.get("vendor_name")
        raise InputError(t("Bestellung {} gehört zu {}, der Lieferant muss bleiben", number, whose))
    billed: dict[str, Decimal] = {}
    notes = []
    for place, line in enumerate(lines, 1):
        if key := str((line.get("_line") or {}).get("purchaseorder_item_id") or ""):
            billed[key] = billed.get(key, ZERO) + line["quantity"]
            if billed[key] > left.get(key, ZERO):
                more = t("Zeile {}: mehr, als an Bestellung {} noch offen ist. Zoho kann das ablehnen", place, number)
                notes.append(more)
    if not billed:
        raise InputError(t("Keine Position stammt noch aus Bestellung {}, so gehört die Rechnung nicht zu ihr", number))
    worth = f"{show_amount(record.get('total'))} {record.get('currency_code') or ''}".strip()
    status = show(record.get("status"), "status")
    all_of_it = all(billed.get(key, ZERO) >= quantity for key, quantity in left.items())
    if record.get("status") == "partially_billed":
        notes.append(t("Bestellung {} ist schon teilweise berechnet, hier steht der Rest laut Zoho.", number))
    elif {str(row.get("line_item_id")) for row in record.get("line_items") or []} - set(left):
        all_of_it = False
        notes.append(t("Zoho nennt nicht alle Positionen von Bestellung {} als offen, bitte vergleichen", number))
    if not all_of_it:
        notes.append(t("Der Rest von Bestellung {} bleibt offen.", number))
    if _worth(values, lines) != order["worth"]:
        notes.append(t("Die Positionen weichen von Bestellung {} über {} ab", number, worth))
    charges = [label for label, _ in _charges(record, [{"_line": row} for row in record.get("line_items") or []])]
    if left_out := charges + [str(f.get("label") or "") for f in record.get("custom_fields") or [] if f.get("value")]:
        notes.append(t("Nicht übernommen: {}", ", ".join(left_out)))
    # an order that is billed in part is documented for the web version only, the list of the API knows no such status
    became = status_in("billed", "closed") if all_of_it else status_in("partially_billed", *OPENED)
    source = Source(target_of(MODULES["purchaseorders"]), record, {"status": became}, t("Bestellung {}", number))
    return (
        {"purchaseorder_ids": [order_id]},
        {"purchaseorder_ids": _names(order_id, number)},
        [(t("Bestellung"), f"{number}, {worth}, {status}")],
        notes,
        source,
    )


def _names(record_id: str, name: str) -> Callable[[object], str]:
    """For the read-back: this record is among the ones that are named by their ids."""

    def named(found) -> str:
        return "" if record_id in [str(one) for one in found or []] else t("{} fehlt", name)

    return named


def _behind(
    form: FormSpec, values: dict, lines: list[dict]
) -> tuple[dict, dict, list[tuple[str, str]], list[str], Source | None]:
    """Of the quote behind an invoice or an order: what goes along and must be read back, preview, notes, source."""
    quote = values.get("_estimate")
    if not quote:
        return {}, {}, [], [], None
    record, customer = quote["record"], values["customer"]
    number, status = str(record.get("estimate_number") or ""), show(record.get("status"), "status")
    if customer.id != str(record.get("customer_id")):
        raise InputError(t("Angebot {} gehört zu {}, der Kunde muss bleiben", number, record.get("customer_name")))
    body = {k: record[k] for k in (*TOGETHER, "salesperson_id", "salesperson_name") if record.get(k) not in (None, "")}
    invoiced = form.module == "invoices"
    body["invoiced_estimate_id" if invoiced else "estimate_id"] = str(record["estimate_id"])
    worth, notes = f"{show_amount(record.get('total'))} {record.get('currency_code') or ''}".strip(), []
    if record.get("status") != "accepted":
        notes.append(t("Angebot {} ist nicht als angenommen markiert, sein Status: {}", number, status))
    same = _worth(values, lines) == quote["worth"]
    if not same:
        notes.append(t("Die Positionen weichen von Angebot {} über {} ab", number, worth))
    texts = [f.label for f in form.fields if values.get(f.key) and values[f.key] == quote["texts"].get(f.key)]
    if texts:
        notes.append(t("Steht noch wie in {}: {}", quote.get("from") or number, ", ".join(texts)))
    if left := [str(f.get("label") or "") for f in record.get("custom_fields") or [] if f.get("value")]:
        notes.append(t("Nicht übernommen: {}", ", ".join(left)))

    # what becomes of a quote that an order was made from is not documented
    became = {"status": status_in("invoiced")} if invoiced else {}
    source = Source(target_of(MODULES["estimates"]), record, became, t("Angebot {}", number))
    expect = {"total": to_decimal(record.get("total"))} if same and record.get("total") is not None else {}
    if not invoiced:
        expect["estimate_id"] = body["estimate_id"]
    return body, expect, [(t("Angebot"), f"{number}, {worth}, {status}")], notes, source


def _invoice(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    currency, rate = _money(values, masters)
    amounts = _sales_amounts(lines)
    gross, net, tax, total = _taxes(values, lines, amounts)
    customer, number, day, due = values["customer"], values.get("invoice_number"), values["date"], _due(values)
    standing, standing_back, shown, notes = ({}, {}, [], []) if old else _from_last(form, values, lines)
    behind = _sold(values, lines) if values.get("_sold") else _behind(form, values, lines)
    offered, offered_back, offer, more, source = ({}, {}, [], [], None) if old else behind
    worked, check, taken = values["_hours"].about(values, lines) if values.get("_hours") else ([], [], None)
    body = {
        **standing,
        **offered,
        **_keep(old, "template_id", "contact_persons", "salesperson_id", "invoiced_estimate_id", *TOGETHER),
        "customer_id": customer.id,
        "date": day.isoformat(),
        "due_date": due.isoformat(),
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        "is_inclusive_tax": gross,
        "reference_number": values.get("reference_number") or "",
        "notes": values.get("notes") or "",
        "terms": values.get("terms") or ("" if old else None),
        "subject_content": values.get("subject_content") or None,
        "invoice_number": number or None,
        "line_items": [_project_line(line, "time_entry_ids", "expense_id", "salesorder_item_id") for line in lines],
    }
    charges = _charges(body, lines)
    sums, later = _sums_with(charges, net, tax, total, currency, rate, masters)
    expect = {
        "customer_id": customer.id,
        "invoice_number": number,
        "date": day.isoformat(),
        "due_date": due.isoformat(),
        "currency_id": currency.id,
        "line_items": [
            {"rate": line["rate"], "quantity": line["quantity"]}
            | ({"project_id": line["project"].id} if line.get("project") else {})
            | ({"time_entry_ids": _those(ids)} if (ids := _hours_of(line)) else {})
            | ({"salesorder_item_id": ordered} if (ordered := _ordered_as(line)) else {})
            for line in lines
        ],
        **({"terms": values["terms"]} if values.get("terms") else {}),
        **standing_back,
        **({} if charges else _expected_sum(gross, tax, net, total)),
        **offered_back,
    }
    if not old:
        notes = [t("Die Rechnung wird als Entwurf angelegt und nicht verschickt."), *check, *more, *notes]
    since = min(str(source.before.get("date") or "")[:10], day.isoformat()) if values.get("_sold") and source else ""
    return _Draft(
        _clean(body),
        _clean(expect),
        [*offer, *worked, *sums, *shown],
        _same_document("invoices", customer, number, day, offered_back.get("total", total), "void", since),
        (*notes, *later),
        _own_number(number, (old or {}).get("invoice_number")),
        source=source,
        taken=taken,
    )


def _ordered_as(line: dict) -> str:
    """The line of a customer's order that a line of an invoice belongs to."""
    return str((line.get("_line") or {}).get("salesorder_item_id") or "")


def _hours_of(line: dict) -> list[str]:
    """The entries of the timesheet that a line of an invoice bills."""
    return [str(number) for number in (line.get("_line") or {}).get("time_entry_ids") or []]


def _those(ids: list[str]) -> Callable[[object], str]:
    """For the read-back: a line still names these entries, in any order. Zoho may leave the field out."""

    def same(found) -> str:
        if found is None or {str(number) for number in found} == set(ids):
            return ""
        return t("{} erwartet, {} gefunden", len(ids), len(found))

    return same


def _against(form: FormSpec, values: dict, who: Choice, currency: Choice, total: Decimal, company: Company) -> _Draft:
    """Of the invoice or bill behind a credit: preview, notes, and setting it off as the next step."""
    given = values.get("_credits")
    if not given:
        return _Draft({}, {}, [])
    record, source, offset = given["record"], given["module"], OFFSETS[form.module]
    name = f"{source.single} {record.get(source.name_field)}"
    if who.id != str(record.get(f"{offset.party}_id")):
        owner = record.get(f"{offset.party}_name")
        raise InputError(t("{} gehört zu {}, der Kontakt muss bleiben", name, owner))
    if (code := record.get("currency_code") or currency.label) != currency.label:
        raise InputError(t("{} ist in {}, die Währung muss bleiben", name, code))
    whole, left = to_decimal(record.get("total")) or ZERO, to_decimal(record.get("balance")) or ZERO
    notes = []
    if total > whole:
        notes.append(t("Die Gutschrift ist höher als {} über {} {}", name, show_amount(whole), code))
    if given["left_out"]:
        notes.append(t("Nicht übernommen: {}", ", ".join(given["left_out"])))
    then = None
    if unpaid(record):
        line = {offset.doc: Choice(str(record[source.id_field]), str(record.get(source.name_field) or ""), record)}
        notes.append(
            t("Die Verrechnung mit {} folgt danach als zweiter Schritt und bekommt eine eigene Vorschau.", name)
        )

        def then(credit: dict) -> Plan:
            return set_off_plan(MODULES[form.module], credit, [line], company)

    else:
        notes.append(t("{} ist schon bezahlt. Die Gutschrift bleibt als Guthaben stehen.", name))
    worth = t("{} über {} {}, offen {}", record.get(source.name_field), show_amount(whole), code, show_amount(left))
    return _Draft({}, {}, [(source.single, worth)], notes=tuple(notes), then=then)


def _own_number(number: str | None, had) -> dict:
    """A number of one's own is refused while Zoho counts, unless this is said."""
    return {"ignore_auto_number_generation": "true"} if number and number != had else {}


def _creditnote(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    currency, rate = _money(values, masters)
    amounts = _sales_amounts(lines)
    gross, net, tax, total = _taxes(values, lines, amounts)
    if total <= 0:
        raise InputError(t("Die Summe muss größer als null sein"))
    customer, number, day = values["customer"], values.get("creditnote_number"), values["date"]
    behind = _against(form, values, customer, currency, total, masters.client.company)
    persons = [
        {k: p[k] for k in ("contact_person_id", "communication_preference") if p.get(k)}
        for p in (old or {}).get("contact_persons_associated") or []
    ]
    # one that is set off next has to be valid right away, any other can be looked at first
    draft = old.get("status") == "draft" if old else behind.then is None
    body = {
        **_keep(old, "template_id", "contact_persons", "location_id", "subject_content", *TOGETHER),
        "contact_persons_associated": persons or None,
        "tags": _tags(old or {}),
        "customer_id": customer.id,
        "creditnote_number": number or None,
        "date": day.isoformat(),
        "is_draft": True if draft else None,
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        "is_inclusive_tax": gross,
        "reference_number": values.get("reference_number") or "",
        "notes": values.get("notes") or "",
        "terms": values.get("terms") or ("" if old else None),
        "line_items": [_project_line(line, "invoice_id", "invoice_item_id") for line in lines],
    }
    charges = _charges(body, lines)
    shown, notes = _sums_with(charges, net, tax, total, currency, rate, masters)
    room = Decimal("0.005") * (len(lines) + 1)

    def about(found) -> str:
        """Zoho may round the tax of each line or that of all together, and it does not document the net sum here."""
        have = to_decimal(found)
        if have is not None and abs(have - total) <= room:
            return ""
        return t("{} erwartet, {} gefunden", show_amount(total), show_amount(found) or t("leer"))

    expect = {
        "customer_id": customer.id,
        "creditnote_number": number,
        "date": day.isoformat(),
        "currency_code": currency.label,
        "status": status_in("draft") if draft else (None if old else status_in("open")),
        "line_items": [
            {"rate": line["rate"], "quantity": line["quantity"]}
            | ({"project_id": line["project"].id} if line.get("project") else {})
            for line in lines
        ],
        **({"terms": values["terms"]} if values.get("terms") else {}),
        "total": None if charges else (total if gross or not tax else about),
    }
    if not old:
        notes.insert(
            0,
            t("Die Gutschrift wird als Entwurf angelegt. Erst nach dem Öffnen zählt sie in den Büchern.")
            if draft
            else t("Die Gutschrift gilt sofort und zählt in den Büchern."),
        )
    return _Draft(
        _clean(body),
        _clean(expect),
        [*behind.extra, *shown],
        _same_document("creditnotes", customer, number, day, total, "void"),
        (*notes, *behind.notes),
        _own_number(number, (old or {}).get("creditnote_number")),
        then=behind.then,
    )


def _vendorcredit(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    currency, rate = _money(values, masters)
    amounts = _line_amounts(lines)
    for line in lines:  # Zoho refuses one that does not say what it is for (code 12020)
        if not (line.get("description") or any((line.get("_line") or {}).get(k) for k in ("name", "item_id"))):
            raise InputError(t("Jede Position braucht einen Text"))
    gross, net, tax, total = _taxes(values, lines, amounts)
    if total <= 0:
        raise InputError(t("Die Summe muss größer als null sein"))
    vendor, number, day = values["vendor"], values.get("vendor_credit_number"), values["date"]
    behind = _against(form, values, vendor, currency, total, masters.client.company)
    body = {
        **_keep(old, "location_id", "pricebook_id"),
        "tags": _tags(old or {}),
        "vendor_id": vendor.id,
        "vendor_credit_number": number or None,
        "date": day.isoformat(),
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        "is_inclusive_tax": gross,
        "reference_number": values.get("reference_number") or "",
        "notes": values.get("notes") or "",
        "line_items": [_bill_line(line, "unit") for line in lines],
    }
    expect = {
        "vendor_id": vendor.id,
        "vendor_credit_number": number,
        "date": day.isoformat(),
        "currency_id": currency.id,
        "status": None if old else status_in("open"),
        **_expected_sum(gross, tax, net, total),
        "line_items": [{"account_id": line["account"].id} for line in lines],
    }
    notes = () if old else (t("Die Gutschrift ist sofort gebucht, einen Entwurf legt Zoho hier nicht an."),)
    return _Draft(
        _clean(body),
        _clean(expect),
        [*behind.extra, *_sums(net, tax, total, currency, rate, masters)],
        _same_document("vendorcredits", vendor, number, day, total, "void"),
        (*notes, *behind.notes),
        _own_number(number, (old or {}).get("vendor_credit_number")),
        then=behind.then,
    )


def _applied(lines: list[dict], doc: str) -> list[Decimal]:
    """What goes to each bill or invoice, never more than is open there. An empty amount is all of it."""
    applied: list[Decimal] = []
    for number, line in enumerate(lines, 1):
        balance = to_decimal(line[doc].data.get("balance"))
        amount = line.get("amount_applied") or balance
        if not amount or amount <= 0:
            raise InputError(t("Zeile {}: Betrag fehlt", number))
        if balance is not None and amount > balance:
            raise InputError(
                t("Zeile {}: {} ist mehr als offen ({})", number, show_amount(amount), show_amount(balance))
            )
        applied.append(amount)
        line["amount_applied"] = amount
    if len({line[doc].id for line in lines}) != len(lines):
        raise InputError(t("Eine Rechnung steht doppelt in den Zeilen"))
    return applied


def _payment(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    """Money in or out. The applied amount goes as amount_applied; Zoho ignores any other name without a word."""
    out = form.key == "vendorpayment"
    doc, party = PAYMENTS[form.key]
    if old:
        _same_party(old, values, party)
    currency, rate = _money(values, masters)
    applied = _applied(lines, doc)
    for number, line in enumerate(lines, 1):
        if (code := line[doc].data.get("currency_code")) and code != currency.label:
            raise InputError(t("Zeile {}: Rechnung in {}, Zahlung in {}", number, code, currency.label))
    total = values.get("amount") or sum(applied, ZERO)
    if total <= 0:
        raise InputError(t("Betrag oder Rechnung angeben"))
    rest = total - sum(applied, ZERO)
    if rest < 0:
        raise InputError(t("Angerechnet sind {}, gezahlt nur {}", show_amount(sum(applied, ZERO)), show_amount(total)))
    values["amount"] = total
    who, day, account = values[party], values["date"], values["paid_through" if out else "account"]
    account_key = "paid_through_account_id" if out else "account_id"
    docs = [
        {**_same_entry(line, doc, old), f"{doc}_id": line[doc].id, "amount_applied": _num(amount)}
        for line, amount in zip(lines, applied, strict=True)
    ]
    body = {
        **_keep(old, "location_id", "retainerinvoice_id", "is_paid_via_print_check", "check_details"),
        "tags": _tags(old or {}),
        f"{party}_id": who.id,
        "date": day.isoformat(),
        "amount": _num(total),
        "payment_mode": values["payment_mode"],
        account_key: account.id,
        "reference_number": values.get("reference_number") or "",
        "description": values.get("description") or "",
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        f"{doc}s": docs if old else docs or None,
    }
    charges = values.get("bank_charges")
    if charges or (not out and _differs(old or {}, bank_charges=ZERO)):  # emptied
        body["bank_charges"] = _num(charges or ZERO)
    expect = {
        f"{party}_id": who.id,
        "date": day.isoformat(),
        "amount": total,
        account_key: account.id,
        "bank_charges": charges,
        f"{doc}s": [{f"{doc}_id": line[doc].id, "amount_applied": a} for line, a in zip(lines, applied, strict=True)],
    }
    back = _paid_back(old or {})
    if rest < back:
        gone = f"{show_amount(back)} {currency.label}"
        raise InputError(t("Davon sind {} schon zurückgezahlt, so viel muss ohne Rechnung bleiben", gone))
    notes = []
    if rest > back:
        notes.append(
            t(
                "{} {} sind keiner Rechnung zugeordnet und bleiben als Guthaben stehen.",
                show_amount(rest - back),
                currency.label,
            )
        )
    if old:
        notes += _changed_payment(form, values, lines, applied, old, expect)
        expect["exchange_rate"] = _told(rate) if rate != 1 else None
        money = {"amount": total} if out else {"amount": total, "bank_charges": charges or ZERO}
        expect |= {} if out else {"bank_charges": _told(charges or ZERO)}
        notes += _on_statement(old, _differs(old, **money) or str(old.get(account_key)) != account.id)
    return _Draft(
        _clean(body),
        _clean(expect),
        _sums(ZERO, ZERO, total, currency, rate, masters),
        Search(
            form.key + "s",
            form.key + "s",
            {f"{party}_id": who.id, **_near(day, 7)},
            lambda r: (
                _within(r, day, 7)
                and _same_amount(r, "amount", total)
                and str(r.get(f"{party}_id") or who.id) == who.id
            ),
            lambda r: t(
                "Zahlung {} vom {} über {} {}",
                r.get("payment_number") or "",
                show_date(r.get("date")),
                show_amount(r.get("amount")),
                r.get("reference_number") or "",
            ).strip(),
        ),
        tuple(notes),
    )


def _same_party(old: dict, values: dict, party: str) -> None:
    """The documents behind a payment belong to its contact, so it cannot move to another one."""
    who, currency = values[party], values["currency"]
    if str(old.get(f"{party}_id")) != who.id:
        raise InputError(t("Eine Zahlung bleibt bei ihrem Kontakt, sonst löschen und neu erfassen"))
    if (code := old.get("currency_code")) and code != currency.label:
        raise InputError(t("Eine Zahlung bleibt in ihrer Währung, sonst löschen und neu erfassen"))


def _same_entry(line: dict, doc: str, payment: dict | None) -> dict:
    """What a payment says about this document besides the amount. Another document starts from nothing.

    Also for a line that was taken out and entered again: without the old number Zoho reads it as another
    payment next to the first one, and refuses.
    """
    rows = [line.get("_line") or {}, *((payment or {}).get(f"{doc}s") or [])]
    old = next((r for r in rows if str(r.get(f"{doc}_id")) == line[doc].id), {})
    kept = (f"{doc}_payment_id", "tax_amount_withheld")
    return {k: old[k] for k in kept if old.get(k) not in (None, "")}


def _paid_back(payment: dict) -> Decimal:
    """What of a payment has already gone back, in its own currency."""
    refunds = payment.get("vendorpayment_refunds") or []
    some = (to_decimal(r.get("amount_fcy") or r.get("amount_bcy") or r.get("amount")) or ZERO for r in refunds)
    return to_decimal(payment.get("amount_refunded")) or sum(some, ZERO)


def _differs(old: dict, **values: Decimal) -> bool:
    return any(abs((to_decimal(old.get(key)) or ZERO) - value) > Decimal("0.005") for key, value in values.items())


def _changed_payment(
    form: FormSpec, values: dict, lines: list[dict], applied: list[Decimal], old: dict, expect: dict
) -> list[str]:
    """Next to each document what it had before, below what is no longer paid. Completes what to read back."""
    doc, _party = PAYMENTS[form.key]
    rows = old.get(f"{doc}s") or []
    was = _set_off(rows, doc, "amount_applied")
    names = {str(r.get(f"{doc}_id")): str(r.get(f"{doc}_number") or r.get(f"{doc}_id")) for r in rows}
    now = {line[doc].id: amount for line, amount in zip(lines, applied, strict=True)}
    for line in lines:
        line["_was"] = was.get(line[doc].id, ZERO)
        names[line[doc].id] = str(line[doc].data.get(f"{doc}_number") or names.get(line[doc].id) or line[doc].label)

    def settled(found) -> str:
        """In any order: the same amounts as asked for, and nothing else."""
        have = _set_off(found, doc, "amount_applied")
        return ", ".join(
            t(
                "{} {} erwartet, {} gefunden",
                names.get(key, key),
                *map(show_amount, (now.get(key, ZERO), have.get(key, ZERO))),
            )
            for key in {**now, **have}
            if abs(now.get(key, ZERO) - have.get(key, ZERO)) > Decimal("0.005")
        )

    expect[f"{doc}s"] = settled
    expect["payment_mode"] = _told(values["payment_mode"])
    expect |= {key: values.get(key) or "" for key in ("reference_number", "description")}
    if fields := _custom_fields(old):
        expect["custom_fields"] = _still_there(fields)
    gone = [f"{names[key]} ({show_amount(amount)})" for key, amount in was.items() if amount and key not in now]
    return [t("Nicht mehr damit bezahlt und danach wieder offen: {}", ", ".join(gone))] if gone else []


def total_of(form: FormSpec, values: dict, lines: list[dict]) -> Decimal:
    """What a form moves on the bank account, before any bank charges."""
    if form.key == "expense":
        return _taxes(values, lines, [line["amount"] for line in lines])[3]
    applied = (line.get("amount_applied") or to_decimal(_doc_of(line).get("balance")) or ZERO for line in lines)
    return values.get("amount") or sum(applied, ZERO)


def _doc_of(line: dict) -> dict:
    return next((line[doc].data for doc in ("bill", "invoice") if line.get(doc)), {})


def payment_for(module: Module, record: dict, masters: Masters) -> tuple[dict, list[dict]]:
    """The payment form with this open bill or invoice in it."""
    doc, party, kind = ("bill", "vendor", "vendors") if module.key == "bills" else ("invoice", "customer", "customers")
    who = masters.by_id(kind, record[f"{party}_id"], record.get(f"{party}_name") or "")
    currency = masters.by_id("currencies", record.get("currency_id"), record.get("currency_code") or "")
    wanted = [c for c in masters.choices(f"open_{doc}s", {party: who}) if c.id == str(record[f"{doc}_id"])]
    if not wanted:
        raise InputError(t("Diese Rechnung ist nicht offen"))
    values = {party: who, "currency": currency}
    rate = to_decimal(record.get("exchange_rate"))
    if rate and currency and not currency.data.get("is_base_currency"):
        values["exchange_rate"] = rate
    return values, [{doc: wanted[0], "amount_applied": to_decimal(wanted[0].data.get("balance"))}]


def _journal(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    currency, rate = _money(values, masters)
    if len(lines) < 2:
        raise InputError(t("Ein Journal braucht mindestens zwei Zeilen"))
    if any(line["amount"] <= 0 for line in lines):
        raise InputError(t("Beträge müssen größer als null sein"))
    debit, credit = (sum((ln["amount"] for ln in lines if ln["side"] == s), ZERO) for s in ("debit", "credit"))
    if debit != credit:
        raise InputError(t("Soll {} und Haben {} gehen nicht auf", show_amount(debit), show_amount(credit)))
    day, reference = values["date"], values["reference_number"]
    body = {
        **_keep(old, "journal_type", "location_id"),
        "journal_date": day.isoformat(),
        "reference_number": reference,
        "notes": values["notes"],
        "currency_id": currency.id,
        "exchange_rate": _num(rate),
        "line_items": [
            {
                **_keep_line(line, "line_id", "customer_id", "tax_id", "project_id"),
                "account_id": line["account"].id,
                "debit_or_credit": line["side"],
                "amount": _num(line["amount"]),
                "description": line.get("description") or "",
            }
            for line in lines
        ],
    }
    contacts = [(line.get("_line") or {}).get("customer_id") for line in lines]
    expect = {
        "journal_date": day.isoformat(),
        "reference_number": reference,
        "total": debit,
        "line_items": [
            {"account_id": line["account"].id, "debit_or_credit": line["side"], "amount": line["amount"]}
            | ({"customer_id": contact} if contact else {})
            for line, contact in zip(lines, contacts, strict=True)
        ],
    }
    source = values.get("_source") or {}
    return _Draft(
        body,
        expect,
        _sums(ZERO, ZERO, debit, currency, rate, masters),
        Search(
            "journals",
            "journals",
            _near(day, 31),
            lambda r: (
                str(r.get("journal_id")) != source.get("id")  # the journal this one was made from
                and (
                    same_text(r.get("reference_number"), reference)
                    or (_within(r, day, 0, "journal_date") and _same_amount(r, "total", debit))
                )
            ),
            lambda r: t(
                "Journal {} vom {} über {}, {}",
                r.get("entry_number"),
                show_date(r.get("journal_date")),
                show_amount(r.get("total")),
                r.get("reference_number") or t("ohne Referenz"),
            ),
        ),
        ()
        if old
        else (*_from_month(form, values, lines), t("Ein Journal ist sofort gebucht, Zoho legt keinen Entwurf an.")),
    )


def _transfer(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    """From one account to another. What Zoho calls it depends on the accounts: a transfer, an income, a drawing."""
    currency, rate = _money(values, masters)
    source, target, amount, day = values["from_account"], values["to_account"], values["amount"], values["date"]
    if source.id == target.id:
        raise InputError(t("Von Konto und Nach Konto sind gleich"))
    if amount <= 0:
        raise InputError(t("Der Betrag muss größer als null sein"))
    usual = {"drawing": "owner_drawings"}.get(form.key, "transfer_fund")
    kind = values.get("kind") or (old or {}).get("transaction_type") or usual
    tags = {key: _tags({"tags": (old or {}).get(key)}) for key in ("tags", "from_account_tags", "to_account_tags")}
    kept = ("location_id", "customer_id", "vendor_id", "user_id", "tax_id", "is_inclusive_tax", "bank_charges")
    # without currency_id Zoho reads the amount in the base currency
    body = {
        **_keep(old, *kept),
        **tags,
        "transaction_type": kind,
        "from_account_id": source.id,
        "to_account_id": target.id,
        "currency_id": currency.id,
        "amount": _num(amount),
        "exchange_rate": _num(rate),
        "date": day.isoformat(),
        "reference_number": values.get("reference_number") or "",
        "description": values.get("description") or "",
    }
    if form.key == "moneyin" and (values.get("payment_mode") or (old or {}).get("payment_mode")):
        body["payment_mode"] = values.get("payment_mode") or ""
    expect = {
        "date": day.isoformat(),
        "amount": amount,
        "from_account_id": source.id,
        "to_account_id": target.id,
        "currency_id": currency.id,
    }
    notes = []
    if old:
        expect |= {"transaction_type": kind, "exchange_rate": _told(rate) if rate != 1 else None}
        expect |= {key: body[key] for key in ("reference_number", "description")}
        if fields := _custom_fields(old):
            expect["custom_fields"] = _still_there(fields)
        accounts = [str(old.get(f"{key}_id")) for key in ("from_account", "to_account")]
        notes = _on_statement(old, _differs(old, amount=amount) or accounts != [source.id, target.id])
    return _Draft(
        _clean(body),
        _clean(expect),
        _sums(ZERO, ZERO, amount, currency, rate, masters),
        Search(
            "banktransactions",
            "banktransactions",
            {"account_id": target.id if form.key == "moneyin" else source.id, **_near(day, 3)},
            lambda r: _within(r, day, 3) and _same_amount(r, "amount", amount),
            lambda r: (
                f"{show_date(r.get('date'))} {show(r.get('transaction_type'), 'booking')} "
                f"{show_amount(r.get('amount'))} {r.get('description') or r.get('payee') or ''}".strip()
            ),
        ),
        tuple(notes),
    )


def _ze_expense(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    if not lines:
        raise InputError(t("Mindestens eine Position erfassen"))
    amounts = [line["amount"] for line in lines]
    if any(a <= 0 for a in amounts):
        raise InputError(t("Beträge müssen größer als null sein"))
    gross, net, tax, total = _taxes(values, lines, amounts)
    report, day, merchant = values.get("report"), values["date"], values["merchant"]  # an old one may be in none
    period = report.data if report else {}
    start, end = period.get("start_date") or "", period.get("end_date") or ""
    if not start <= day.isoformat() <= (end or "9999"):
        raise InputError(t("{} liegt nicht im Bericht ({} bis {})", show_date(day), show_date(start), show_date(end)))
    money = old or period
    currency = masters.by_id("currencies", money.get("currency_id"), money.get("currency_code") or "")
    if currency is None:
        currency = masters.base_currency()
    rate = to_decimal((old or {}).get("exchange_rate")) or Decimal(1)
    reference = values.get("reference_number") or ""
    refunded, through = values["reimbursable"] == "yes", values.get("paid_through")
    body = {
        **_keep(old, "paid_through_account_id", "customer_id", "project_id"),
        "currency_id": currency.id,
        "date": day.isoformat(),
        "is_reimbursable": refunded,
        "merchant_id": merchant.id,
        "report_id": report.id if report else None,
        "payment_mode": values["payment_mode"],
        "is_inclusive_tax": gross,
        "is_billable": bool((old or {}).get("is_billable", False)),
        "reference_number": reference,
        "line_items": [
            {
                **_keep_line(line, "line_item_id", "item_order"),
                "category_id": line["category"].id,
                "amount": _num(line["amount"]),
                "tax_id": line["tax"].id if line.get("tax") else "",
                "description": line.get("description") or "",
            }
            for line in lines
        ],
    }
    account = []  # for the preview, where the form does not say it
    if through:
        body["paid_through_account_id"] = through.id
    elif old and old.get("is_reimbursable") is False:
        body["paid_through_account_id"], name = _refund_account(masters)
        account = [(t("Bezahlt über"), name)]
    number, have = values.get("control_number") or "", _control(old or {})
    if number or have:
        field_id = str(have["customfield_id"]) if have else _control_field(masters, report)
        others = [f for f in body.get("custom_fields") or [] if str(f.get("customfield_id")) != field_id]
        body["custom_fields"] = [*others, {"customfield_id": field_id, "value": number}]
    expect = {
        "date": day.isoformat(),
        "merchant_id": merchant.id,
        "report_id": body["report_id"],
        "is_reimbursable": body["is_reimbursable"],
        "payment_mode": values["payment_mode"],
        "reference_number": reference,
        **_expected_sum(gross, tax, net, total),
    }
    if through:
        expect["paid_through_account_id"] = through.id
    elif "paid_through_account_id" in body:
        expect["paid_through_account_id"] = _told(body["paid_through_account_id"])
    if old:
        if reference == str(old.get("reference_number") or ""):
            del body["reference_number"]  # not documented for a change, so it goes along only if it has to
        people = [{k: p[k] for k in ("attendee_id", "user_id") if p.get(k)} for p in old.get("attendees") or []]
        body["attendees"] = [p for p in people if p] or None
        expect |= {key: _told(str(body[key])) for key in ("customer_id", "project_id") if key in body}
        expect["line_items"] = [{"category_id": ln["category"].id, "amount": ln["amount"]} for ln in lines]
        if body.get("custom_fields"):
            expect["custom_fields"] = _still_there(body["custom_fields"])
    return _Draft(
        _clean(body),
        _clean(expect),
        account + _sums(net, tax, total, currency, rate, masters),
        Search(
            "expenses",
            "expenses",
            _near(day, 0),
            lambda r: _within(r, day, 0) and _same_amount(r, "total", total),
            lambda r: t(
                "{} {} {} {} in {}",
                show_date(r.get("date")),
                r.get("merchant_name"),
                show_amount(r.get("total")),
                r.get("reference_number") or "",
                r.get("report_name") or t("keinem Bericht"),
            ),
            "expense",
        ),
        _what_it_means(refunded, old),
    )


def _what_it_means(refunded: bool, old: dict | None) -> tuple[str, ...]:
    if old and refunded == (old.get("is_reimbursable") is not False):
        return ()
    if not refunded:
        text = t(
            "Nicht erstattungsfähig, von der Firma bezahlt. Der Betrag zählt im Bericht nicht unter „Zu erstatten“."
        )
    elif old:
        text = t("Jetzt erstattungsfähig, der Betrag zählt im Bericht unter „Zu erstatten“.")
    else:
        return (t("Erstattungsfähig, landet im Entwurf. Der Bericht wird nicht eingereicht."),)
    return (text,) if old else (text, t("Landet im Entwurf. Der Bericht wird nicht eingereicht."))


def _refund_account(masters: Masters) -> tuple[str, str]:
    """The account behind expenses that employees get back.

    Zoho picks it by itself for a new expense. For a change it is only documented that a field left out stays, and
    that would be the account of the company that did not pay after all.
    """
    rows, _ = masters.client.page("expenses", "expenses", product="expense")
    for row in sorted(rows, key=lambda r: str(r.get("date") or ""), reverse=True):
        if row.get("is_reimbursable") is True and row.get("paid_through_account_id"):
            number = str(row["paid_through_account_id"])
            return number, str(row.get("paid_through_account_name") or number)
    raise InputError(t("Das Konto für Erstattungen ist nicht bekannt. Bitte in Zoho auf erstattungsfähig umstellen"))


# --- a report of Zoho Expense ---


def picked(lines: list[dict]) -> list[dict]:
    """The expenses of these lines, each only once."""
    seen: dict[str, int] = {}
    for number, line in enumerate(lines, 1):
        if first := seen.get(line["expense"].id):
            raise InputError(t("Zeile {}: Diese Auslage steht schon in Zeile {}", number, first))
        seen[line["expense"].id] = number
    return [{**line["expense"].data, "expense_id": line["expense"].id} for line in lines]


def worth(rows: list[dict]) -> str:
    """How many expenses and what they come to, one sum per currency."""
    sums: dict[str, Decimal] = {}
    for row in rows:
        code = row.get("currency_code") or ""
        sums[code] = sums.get(code, ZERO) + (to_decimal(row.get("total")) or ZERO)
    shown = ", ".join(f"{show_amount(total)} {code}".strip() for code, total in sorted(sums.items()))
    return t("{}, zusammen {}", len(rows), shown) if rows else t("keine")


def outside(rows: list[dict], start: str, end: str) -> list[str]:
    """A word about expenses that are not of the days of the report. Zoho does not say what it makes of them."""
    odd = [row for row in rows if not start <= str(row.get("date") or start)[:10] <= (end or "9999")]
    return [t("Nicht im Zeitraum des Berichts: {}", "; ".join(map(expense_label, odd)))] if odd else []


def hold(numbers: list[str], but: tuple[str, ...] = ()) -> Callable[[object], str]:
    """For the read-back: the report has these expenses, and not those."""

    def held(found) -> str:
        have = {str(row.get("expense_id")) for row in found or [] if isinstance(row, dict)}
        gone, left = [n for n in numbers if n not in have], [n for n in but if n in have]
        parts = [t("{} von {} fehlen im Bericht", len(gone), len(numbers))] if gone else []
        parts += [t("{} noch im Bericht", len(left))] if left else []
        return ", ".join(parts)

    return held


def _named(name: str) -> Callable[[object], str]:
    """For the read-back: the name of a report. Zoho Expense can be set to give the names itself."""

    def same(found) -> str:
        if " ".join(str(found or "").split()) == name:
            return ""
        return t(
            "Zoho hat den Bericht '{}' genannt. In den Einstellungen von Zoho Expense ist wohl eingestellt, dass Namen "
            "automatisch entstehen",
            found or t("leer"),
        )

    return same


def _ze_report(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    name, start, end = " ".join(values["report_name"].split()), values["start_date"], values["end_date"]
    if end < start:
        raise InputError(t("Das Ende liegt vor dem Beginn"))
    # whether a change without them leaves the report empty is not documented, so they go along
    rows = [row for row in old.get("expenses") or [] if row.get("expense_id")] if old else picked(lines)
    numbers, days = [str(row["expense_id"]) for row in rows], (start.isoformat(), end.isoformat())
    text = values.get("description") or ""
    body = {
        **_keep(old, "customer_id", "project_id"),
        "tags": _tags(old or {}),
        "report_name": name,
        "start_date": days[0],
        "end_date": days[1],
        "description": text if text or old else None,
        "expenses": [{"expense_id": number, "order": i} for i, number in enumerate(numbers, 1)] or None,
    }
    expect = {
        "report_name": _named(name),
        "start_date": _on(start),
        "end_date": _on(end),
        "description": _told(text),
        **({"expenses": hold(numbers)} if numbers else {}),
        **({} if old else {"status": status_in("draft")}),
    }
    if body.get("custom_fields"):
        expect["custom_fields"] = _still_there(body["custom_fields"])
    notes = [*outside(rows, *days)]
    if old:
        notes += in_hand(old, "draft", "recalled")
    else:
        notes.append(t("Der Bericht ist danach ein Entwurf. Eingereicht wird er erst mit F9 und Einreichen."))

    def same(row: dict) -> bool:
        period = tuple(str(row.get(key) or "")[:10] for key in ("start_date", "end_date"))
        return same_text(row.get("report_name"), name) or period == days

    return _Draft(
        _clean(body),
        expect,
        [(t("Auslagen"), worth(rows))],
        Search("expensereports", "expense_reports", {"filter_by": "Status.All"}, same, report_label, "expense"),
        tuple(notes),
    )


def _control(expense: dict) -> dict | None:
    """The custom field Control Number of an expense."""
    rows = [f for f in expense.get("custom_fields") or [] if f.get("customfield_id")]
    return next((f for f in rows if str(f.get("label") or "").strip().casefold() == "control number"), None)


def _control_field(masters: Masters, report: Choice | None) -> str:
    """Id of the custom field Control Number, taken from an expense that has it."""
    client, seen = masters.client, set()

    def in_report() -> list[dict]:
        body = client.get(f"expensereports/{report.id}", product="expense") if report else {}
        return (body.get("expense_report") or {}).get("expenses") or []

    def lately() -> list[dict]:
        rows, _ = client.page("expenses", "expenses", product="expense")
        return sorted(rows, key=lambda row: str(row.get("date") or ""), reverse=True)[:10]

    for look in (in_report, lately):  # a new report has none yet
        for number in [row["expense_id"] for row in look() if row["expense_id"] not in seen]:
            seen.add(number)
            if custom := _control(client.get(f"expenses/{number}", product="expense").get("expense") or {}):
                return str(custom["customfield_id"])
    raise InputError(t("Feld Control Number nicht gefunden: keine der letzten Auslagen hat es"))


# --- an advance and a trip of Zoho Expense ---


def _ze_advance(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    who, day, amount = values["employee"], values["date"], values["amount"]
    if amount <= 0:
        raise InputError(t("Der Betrag muss größer als null sein"))
    currency, rate = _money(values, masters)
    foreign, had = currency.id != masters.base_currency().id, old or {}
    through, trip = values.get("paid_through"), values.get("trip")
    texts = {
        "reference_number": short(t("Referenz"), values.get("reference_number") or "", 50),
        "notes": short(t("Notiz"), values.get("notes") or "", 255),
    }
    chosen = {"account_id": through.id if through else "", "trip_id": trip.id if trip else ""} | texts
    same_money = str(had.get("currency_id") or "") == currency.id and to_decimal(had.get("exchange_rate")) == rate
    body = {
        **_keep(old, "customer_id", "project_id", "location_id", *(("rcy_exchange_rate",) if same_money else ())),
        "user_id": who.id,
        "date": day.isoformat(),
        "amount": _num(amount),
        "currency_id": currency.id,
        "exchange_rate": _num(rate) if foreign else None,
        # an empty one only where there is something to take away
        **{key: value if value or had.get(key) else None for key, value in chosen.items()},
    }
    expect = {
        "user_id": who.id,
        "date": _on(day),
        "amount": amount,
        "currency_id": currency.id,
        **({"exchange_rate": _told(rate)} if foreign else {}),
        **{key: value if value else _told("") for key, value in chosen.items()},
    }
    if body.get("custom_fields"):
        expect["custom_fields"] = _still_there(body["custom_fields"])
    extra, notes = [], []
    if not through and not old:
        del expect["account_id"]  # Zoho then takes one by itself
        notes.append(t("Ohne Konto setzt Zoho selbst eines ein, zum Beispiel Petty Cash."))
    if foreign:
        base = masters.base_currency().label
        extra.append((t("Entspricht"), t("{} {} zum Kurs {}", show_amount(amount * rate), base, show_rate(rate))))
    if not old:
        notes.append(
            t(
                "Eingereicht wird der Vorschuss erst mit F9 und Einreichen. Verlangt die Firma keine Genehmigung, "
                "genehmigt Zoho ihn sofort."
            )
        )
    if had.get("status") == "rejected":
        notes.append(t("Zoho kann den zurückgewiesenen Vorschuss beim Speichern sofort wieder genehmigen."))
    if through:
        other = through.data.get("currency_code")
        if other and other != currency.label:
            notes.append(
                t(
                    "Das Konto läuft in {}, der Vorschuss in {}. Was Zoho dann bucht, ist nicht dokumentiert.",
                    other,
                    currency.label,
                )
            )
        notes.append(t("Das Programm überweist nichts. Es hält nur fest, dass das Geld gezahlt ist."))
        notes.append(
            t(
                "Sind Expense und Books verbunden, kann der Vorschuss danach auch in Books auf diesem Konto stehen. "
                "Den Umsatz der Bank dann in 3.6 zuordnen, nicht neu buchen."
            )
        )

    def same(row: dict) -> bool:
        whose = str(row.get("user_id") or who.id) == who.id and row.get("status") not in ("void", "rejected")
        return whose and _same_amount(row, "amount", amount) and _within(row, day, 7)

    module = MODULES["ze_advances"]
    search = Search(
        module.path, module.list_key, {"filter_by": "Status.All", "user_id": who.id}, same, advance_label, "expense"
    )
    return _Draft(_clean(body), expect, extra, search, tuple(notes))


KEPT_OF_LEG = ("meal_type", "seat_type", "class", "time_preference", "car_type", "driver_type")  # not in the form


def _leg(number: int, line: dict) -> dict:
    """A part of a trip, in the words that Zoho has for this way to travel."""
    mode, was, end = line["mode"], line.get("_line") or {}, line.get("to_day")
    places = [" ".join(str(line.get(key) or "").split()) for key in ("origin", "destination")]
    if mode == "hotel":
        places = [" ".join(line["place"].split()), ""]
    if mode == "flight":
        for place in places:
            if not re.fullmatch(r"[A-Za-z]{3}", place):
                raise InputError(
                    t(
                        "Zeile {}: '{}' ist kein Flughafen. Zoho braucht drei Buchstaben, zum Beispiel DAR",
                        number,
                        place,
                    )
                )
        places = [place.upper() for place in places]
    if end and end < line["from_day"]:
        raise InputError(t("Zeile {}: Das Ende liegt vor dem Beginn", number))
    days = [line["from_day"].isoformat(), end.isoformat() if end else ""]
    said = str(was.get("travel_mode") or "")
    stays = LEG_NAMES.get(said, said) == mode  # as another kind of travel it is another part for Zoho
    return {
        **({"itinerary_id": was["itinerary_id"]} if stays and was.get("itinerary_id") else {}),
        "travel_mode": said if stays else mode,
        "is_personal_travel": was.get("is_personal_travel") is True,
        "description": line.get("description") or "",
        mode: {
            **{k: v for k, v in (was.get(mode) or {}).items() if k in KEPT_OF_LEG and v not in (None, "")},
            **{key: value for key, value in zip(LEG_KEYS[mode], (*places, *days), strict=True) if key},
        },
    }


def _leg_text(row: dict) -> str:
    """A part of a trip in one line, to compare it and to name it."""
    said = str(row.get("travel_mode") or "")
    mode = LEG_NAMES.get(said, said)
    own = row.get(mode) or {}
    first, second, start, end = (str(own.get(key) or "") if key else "" for key in LEG_KEYS.get(mode, ("",) * 4))
    way = f"{first}, {second}" if second else first
    return " ".join(part for part in (show(mode, "leg"), way, show_date(start), show_date(end)) if part)


def _parts(legs: list[dict], new: bool) -> Callable[[object], str]:
    """For the read-back: the trip has these parts and no others."""
    wanted = [_leg_text(leg) for leg in legs]

    def same(found) -> str:
        have = [_leg_text(row) for row in found or [] if isinstance(row, dict)]
        gone, more = list(wanted), []
        for text in have:
            gone.remove(text) if text in gone else more.append(text)
        said = [t("es fehlt {}", "; ".join(gone))] if gone else []
        said += [t("noch da: {}", "; ".join(more))] if more else []
        if gone and new and not have:
            said.append(t("bitte die Abschnitte mit Ändern an der Reise nachtragen"))
        return ", ".join(said)

    return same


def _ze_trip(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    name, had, abroad = " ".join(values["trip_name"].split()), old or {}, values["travel_type"] == "international"
    country, purpose = (values.get("country") or "").strip().upper(), values.get("business_purpose") or ""
    if abroad and not re.fullmatch(r"[A-Z]{2}", country):
        raise InputError(t("Zielland: Zoho braucht zwei Buchstaben, zum Beispiel KE für Kenia"))
    amount = values.get("budget_amount")
    if amount is not None and amount < 0:
        raise InputError(t("{} darf nicht negativ sein", t("Budget")))
    legs = [_leg(number, line) for number, line in enumerate(lines, 1)]
    body = {
        "trip_name": name,
        "travel_type": values["travel_type"],
        "destination_country_code": country if abroad else None,
        "is_visa_required": values.get("visa") == "yes" if abroad else None,
        "business_purpose": purpose if purpose or had.get("business_purpose") else None,
        # Zoho keeps what a change leaves out, but deletes every part of the trip that is not in this list
        "itineraries": legs if legs or old else None,
    }
    expect: dict = {
        "trip_name": name,
        "travel_type": values["travel_type"],
        "business_purpose": _told(purpose),
        **({"destination_country_code": _told(country)} if abroad else {}),
        **({"is_visa_required": values.get("visa") == "yes"} if abroad else {}),
        "itineraries": _parts(legs, not old),
    }
    was = had.get("budget") or {}
    if amount:
        currency, rate = _money(values, masters)
        body["budget"] = {"amount": _num(amount), "currency_id": currency.id}
        if currency.id != masters.base_currency().id:
            body["budget"]["exchange_rate"] = _num(rate)
        expect["budget"] = {"amount": amount, "currency_id": currency.id}
    else:
        if to_decimal(was.get("amount")) and was.get("currency_id"):
            body["budget"] = {"amount": 0, "currency_id": was["currency_id"]}
            expect["budget"] = lambda found: _told(ZERO)((found or {}).get("amount"))
        for key in ("budget_amount", "currency", "exchange_rate"):  # they say nothing without a budget
            values.pop(key, None)
    notes, stay = [], {str(leg["itinerary_id"]) for leg in legs if "itinerary_id" in leg}
    gone = [row for row in had.get("itineraries") or [] if str(row.get("itinerary_id")) not in stay]
    if gone:
        notes.append(t("Zoho löscht diese Abschnitte: {}", "; ".join(map(_leg_text, gone))))
    if not old:
        notes.append(t("Eingereicht wird die Reise erst mit F9 und Einreichen."))
    search = Search(
        "trips",
        "trips",
        {},
        lambda row: same_text(row.get("trip_name"), name) and row.get("status") != "cancelled",
        lambda row: f"{trip_label(row)}, {show(row.get('status'), 'status')}",
        "expense",
    )
    return _Draft(_clean(body), expect, [], search, tuple(notes))


# --- what comes back by itself ---


def _on(day: date | None) -> Callable[[object], str]:
    """For the read-back: this day. Zoho may write a time behind it, and a blank for none."""

    def same(found) -> str:
        have = str(found or "").strip()[:10]
        if have == (day.isoformat() if day else ""):
            return ""
        return t("{} erwartet, {} gefunden", show_date(day) or t("leer"), show_date(have) or t("leer"))

    return same


def _profile(form: FormSpec, values: dict, old: dict | None) -> _Draft:
    """What all recurring ones have in common: the name, how often and from when to when."""
    module, name, currency = MODULES[form.module], " ".join(values["recurrence_name"].split()), values["currency"]
    every, turn = values["repeat_every"], values["recurrence_frequency"]
    start, end, today = values["start_date"], values.get("end_date"), date.today()
    if len(name) > 100:
        raise InputError(t("Der Name darf höchstens 100 Zeichen haben"))
    if every < 1:
        raise InputError(t("{}: bitte eine ganze Zahl ab 1 eingeben", t("Abstand")))
    if end and end < start:
        raise InputError(t("Das Ende liegt vor dem Beginn"))
    notes = []
    body = {
        "recurrence_name": name,
        "repeat_every": int(every),
        "recurrence_frequency": turn,
        "start_date": start.isoformat(),
        "end_date": end.isoformat() if end else ("" if old else None),
        "currency_id": currency.id,
        "is_inclusive_tax": values.get("tax_mode") == "gross",
    }
    expect = {
        "recurrence_name": name,
        "repeat_every": int(every),
        "recurrence_frequency": status_in(turn, kind="cycle"),
        "start_date": _on(start),
        "end_date": _on(end),
        "currency_id": currency.id,
    }
    rate = (old or {}).get("exchange_rate")
    if not currency.data.get("is_base_currency"):
        if old and str(old.get("currency_id") or "") == currency.id and to_decimal(rate):
            body["exchange_rate"] = rate
        else:
            notes.append(t("Den Kurs für {} setzt Zoho selbst.", currency.label))
    if end and end < today:
        notes.append(t("Das Ende ist schon vorbei, Zoho legt nichts mehr an."))
    elif old and old.get("status") == "stopped":
        expect["status"] = status_in("stopped")
        notes.append(t("Angehalten bleibt angehalten. Weiter geht es erst mit F9 und Fortsetzen."))
    elif not old and start <= today:
        notes.append(
            t(
                "Der Beginn liegt nicht in der Zukunft: Den ersten Beleg kann Zoho gleich anlegen. Für Tage vor heute "
                "legt es laut Dokumentation nichts an."
            )
        )
    if old:
        notes.append(t("Die Änderung gilt für künftige Belege. Schon angelegte bleiben, wie sie sind."))
    elif module.key == "recurringinvoices":
        notes.append(
            t(
                "Zoho legt die Rechnungen an jedem Termin selbst an. Ob sie Entwürfe bleiben oder gleich an den Kunden "
                "gehen, bestimmen die Einstellungen in Zoho. Die Schnittstelle nennt sie nicht."
            )
        )
    else:
        notes.append(t("Zoho legt die Belege an jedem Termin selbst an, ohne noch einmal zu fragen."))
    party = "customer" if module.key == "recurringinvoices" else "vendor"
    who = values.get(party)

    def describe(row: dict) -> str:
        whose = row.get(f"{party}_name") or row.get("account_name") or ""
        worth = f"{show_amount(row.get('total'))} {row.get('currency_code') or ''}".strip()
        parts = (whose, worth, show(row.get("status"), "status"))
        return f"{row.get('recurrence_name')} ({', '.join(part for part in parts if part)})"

    search = Search(
        module.path,
        module.list_key,
        dict(module.params),
        lambda r: same_text(r.get("recurrence_name"), name),
        describe,
    )
    if who:
        body[f"{party}_id"], expect[f"{party}_id"] = who.id, _told(who.id)
    return _Draft(body, expect, [(t("Wiederholung"), _spoken(int(every), turn, start, end))], search, tuple(notes))


def _spoken(every: int, turn: str, start: date, end: date | None) -> str:
    """How often and from when to when, as one would say it."""
    once, often = {
        "days": (t("jeden Tag"), t("alle {} Tage", every)),
        "weeks": (t("jede Woche"), t("alle {} Wochen", every)),
        "months": (t("jeden Monat"), t("alle {} Monate", every)),
        "years": (t("jedes Jahr"), t("alle {} Jahre", every)),
    }[turn]
    first = once if every == 1 else often
    if end:
        return t("{} ab {} bis {}", first, show_date(start), show_date(end))
    return t("{} ab {}, ohne Ende", first, show_date(start))


def _told_sum(gross: bool, tax: Decimal, net: Decimal, total: Decimal) -> dict:
    """The sum for the read-back. The records of recurring ones are not documented with it, their lines are."""
    return {key: _told(value) for key, value in _expected_sum(gross, tax, net, total).items()}


def _recurring_invoice(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    amounts = _sales_amounts(lines)
    gross, net, tax, total = _taxes(values, lines, amounts)
    if total <= 0:
        raise InputError(t("Die Summe muss größer als null sein"))
    profile = _profile(form, values, old)
    persons = [
        {k: p[k] for k in ("contact_person_id", "communication_preference") if p.get(k)}
        for p in (old or {}).get("contact_persons_associated") or []
    ]
    empty = "" if old else None
    body = {
        **_keep(
            old,
            "template_id",
            "contact_persons",
            "salesperson_id",
            "salesperson_name",
            "location_id",
            "subject_content",
            "payment_options",
            "allow_partial_payments",
            "payment_terms",
            "payment_terms_label",
            *TOGETHER,
        ),
        **profile.body,
        "contact_persons_associated": persons or None,
        "tags": _tags(old or {}),
        "reference_number": values.get("reference_number") or empty,
        "notes": values.get("notes") or empty,
        "terms": values.get("terms") or empty,
        "line_items": [_project_line(line) for line in lines],
    }
    charges = _charges(body, lines)
    shown, more = _sums_with(charges, net, tax, total, values["currency"], Decimal(1), masters)
    expect = {
        **profile.expect,
        **{k: values[k] for k in ("reference_number", "notes", "terms") if values.get(k)},
        "line_items": [
            {
                "quantity": line["quantity"],
                "rate": _told(line["rate"]),
                **({"project_id": line["project"].id} if line.get("project") else {}),
                **({"account_id": _told(line["account"].id)} if line.get("account") else {}),
            }
            for line in lines
        ],
        **({} if charges else _told_sum(gross, tax, net, total)),
    }
    _payment_terms(values, old, body, expect)
    if "payment_terms" in expect:  # documented for the request only
        expect["payment_terms"] = _told(Decimal(expect["payment_terms"]))
    elif old and "payment_terms" not in old:
        more.append(
            t("Zoho nennt das Zahlungsziel dieser Vorlage nicht. Ob es ohne Angabe bleibt, ist nicht dokumentiert.")
        )
    return replace(
        profile, body=_clean(body), expect=expect, extra=[*profile.extra, *shown], notes=(*profile.notes, *more)
    )


def _recurring_bill(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    amounts = _line_amounts(lines)
    gross, net, tax, total = _taxes(values, lines, amounts)
    if total <= 0:
        raise InputError(t("Die Summe muss größer als null sein"))
    profile = _profile(form, values, old)
    body = {
        **_keep(
            old,
            "terms",
            "reference_number",
            "location_id",
            "pricebook_id",
            "discount_account_id",
            "payment_terms",
            "payment_terms_label",
            *TOGETHER,
        ),
        **profile.body,
        "tags": _tags(old or {}),
        "notes": values.get("notes") or ("" if old else None),
        "line_items": [_bill_line(line, "unit", "customer_id", "is_billable") for line in lines],
    }
    charges = _charges(body, lines)
    shown, more = _sums_with(charges, net, tax, total, values["currency"], Decimal(1), masters)
    expect = {
        **profile.expect,
        **({"notes": values["notes"]} if values.get("notes") else {}),
        "line_items": [
            {"account_id": line["account"].id, "quantity": line["quantity"], "rate": line["rate"]} for line in lines
        ],
        **({} if charges else _told_sum(gross, tax, net, total)),
    }
    _payment_terms(values, old, body, expect)
    return replace(
        profile, body=_clean(body), expect=expect, extra=[*profile.extra, *shown], notes=(*profile.notes, *more)
    )


def _recurring_expense(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    account, amount, through, vendor = (values.get(k) for k in ("account", "amount", "paid_through", "vendor"))
    if amount <= 0:
        raise InputError(t("Der Betrag muss größer als null sein"))
    if account.id == through.id:
        raise InputError(t("Konto und Bezahlt über sind dasselbe Konto"))
    gross, net, tax, total = _taxes(values, [values], [amount])
    profile, had = _profile(form, values, old), old or {}
    body = {
        **_keep(old, "customer_id", "project_id", "is_billable", "location_id"),
        **profile.body,
        "tags": _tags(had) or _tags(had.get("line_item") or {}),
        "account_id": account.id,
        "amount": _num(amount),
        "tax_id": values["tax"].id if values.get("tax") else "",
        # these three are documented for the list or the answer only, so the read-back has to show them
        "paid_through_account_id": through.id,
        "vendor_id": vendor.id if vendor else ("" if had.get("vendor_id") else None),
        "description": values.get("description") or ("" if old else None),
    }
    expect = {
        **profile.expect,
        "account_id": account.id,
        "amount": amount,
        "paid_through_account_id": through.id,
        **({"vendor_id": vendor.id} if vendor else {}),
        **({"description": values["description"]} if values.get("description") else {}),
        **_told_sum(gross, tax, net, total),
    }
    shown = _sums(net, tax, total, values["currency"], Decimal(1), masters)
    return replace(profile, body=_clean(body), expect=expect, extra=[*profile.extra, *shown])


# --- items and projects ---

TITLE, DETAILS = 100, 500  # characters that Zoho takes for a name and for the text of a project or a task
ITEM_TEXT = 2000
# what only Zoho itself shows of an item; a change sends it back
ITEM_KEPT = (
    "hsn_or_sac",
    "sat_item_key_code",
    "unitkey_code",
    "item_code",
    "is_taxable",
    "tax_exemption_id",
    "purchase_tax_exemption_id",
    "purchase_tax_rule_id",
    "sales_tax_rule_id",
    "avatax_tax_code",
    "avatax_use_code",
    "product_tax_category",
    "item_tax_preferences",
)


def short(label: str, text: str, limit: int) -> str:
    """This text, unless Zoho has no room for it."""
    if (much := len(text) - limit) > 0:
        raise InputError(t("{}: Zoho nimmt höchstens {} Zeichen, das sind {} zu viel", label, limit, much))
    return text


def not_negative(fields: tuple[FormField, ...], values: dict) -> None:
    for spec in fields:
        if spec.kind in ("number", "amount") and (values.get(spec.key) or ZERO) < 0:
            raise InputError(t("{} darf nicht negativ sein", spec.label))


def _item(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    name = short(t("Name"), " ".join(values["name"].split()), TITLE)
    use, tax, notes = values["item_type"], values.get("tax"), []
    sold, bought = use in SOLD, use in BOUGHT
    not_negative(form.fields, values)
    texts = {key: values.get(key) or "" for key in ("unit", "sku", "description", "purchase_description")}
    short(t("Beschreibung"), texts["description"], ITEM_TEXT)
    short(t("Einkaufstext"), texts["purchase_description"], ITEM_TEXT)
    price, cost = values.get("rate"), values.get("purchase_rate")
    if not sold:
        price = to_decimal((old or {}).get("rate")) or ZERO
        notes.append(t("Zoho verlangt auch hier einen Verkaufspreis. Gesendet wird {}.", show_rate(price)))
    ids = {"tax_id": tax}
    if sold:
        ids["account_id"] = values["account"]
    if bought:
        ids |= {"purchase_account_id": values["purchase_account"], "vendor_id": values.get("vendor")}
    if not bought:
        del texts["purchase_description"]
    body = {
        **_keep(old, *ITEM_KEPT),
        "name": name,
        "product_type": values["product_type"],
        "item_type": use,
        "rate": _num(price),
        "purchase_rate": _num(cost or ZERO) if bought and (cost is not None or old) else None,
        # an empty text or id takes away what stood there
        **{key: text if text or (old or {}).get(key) else None for key, text in texts.items()},
        **{key: one.id if one else ("" if (old or {}).get(key) else None) for key, one in ids.items()},
    }
    if tax:  # it is taxed now, whatever kept it from that before
        for key in ("is_taxable", "tax_exemption_id"):
            body.pop(key, None)
    expect = {
        "name": name,
        "rate": price,
        "description": texts["description"],
        **{key: _told(body[key]) for key in ("product_type", "item_type")},
        **{key: _told(text) for key, text in texts.items() if key != "description"},
        **{key: _told(one.id if one else "") for key, one in ids.items()},
        **({"purchase_rate": _told(cost or ZERO)} if bought else {}),
        **({} if old else {"status": status_in("active")}),
    }
    if body.get("custom_fields"):
        expect["custom_fields"] = _still_there(body["custom_fields"])
    code = masters.base_currency().label
    return _Draft(
        _clean(body),
        expect,
        [(t("Währung"), code)] if price or cost else [],
        Search(
            "items",
            "items",
            {"name_contains": name.split()[0], "filter_by": "Status.All"},
            lambda r: same_text(r.get("name"), name),
            lambda r: f"{r.get('name')} ({show_rate(r.get('rate'))} {code}, {show(r.get('status'), 'status')})",
        ),
        tuple(notes),
    )


def _account(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    name, kind = " ".join(values["account_name"].split()), values["account_type"]
    code = short(t("Code"), " ".join((values.get("account_code") or "").split()), 50)
    text, parent, was = values.get("description") or "", values.get("parent"), old or {}
    if parent and parent.id == str(was.get("account_id")):
        raise InputError(t("Ein Konto kann nicht sich selbst übergeordnet sein"))
    if parent and (other := parent.data.get("account_type")) and other != kind:
        other = show(other, "account")
        raise InputError(t("Das übergeordnete Konto hat eine andere Art ({}). Zoho verlangt dieselbe.", other))
    notes = []
    if old and kind != was.get("account_type"):
        if was.get("is_system_account"):
            notes.append(t("Das Konto hat Zoho selbst angelegt. Seine Art lässt sich laut Zoho nicht ändern."))
        elif was.get("is_involved_in_transaction"):
            notes.append(t("Auf dem Konto ist schon gebucht. Seine Art lässt sich laut Zoho nicht mehr ändern."))
    currency = values.get("currency")
    if currency and not was.get("currency_id") and currency.id == masters.base_currency().id:
        currency = None  # goes without saying
    above = parent.id if parent else ""
    if kind not in ACCOUNT_TYPE:  # one of Zoho's own, such as those for taxes: the form asks less about it
        above = str(was.get("parent_account_id") or "")
    texts = {"account_code": code, "description": text, "parent_account_id": above}
    body = {
        "currency_id": was.get("currency_id") or None,
        **_keep(old, "can_show_in_ze", "include_in_vat_return", "show_on_dashboard"),
        "account_name": name,
        "account_type": kind,
        # an empty text or id takes away what stood there
        **{key: value if value or was.get(key) else None for key, value in texts.items()},
        **({"currency_id": currency.id} if currency else {}),
    }
    expect = {
        "account_name": name,
        "account_type": _told(kind),
        **{key: _told(value) for key, value in texts.items()},
        **({"currency_id": _told(currency.id)} if currency else {}),
        **({} if old else {"is_active": switched(True)}),
    }
    if body.get("custom_fields"):
        expect["custom_fields"] = _still_there(body["custom_fields"])

    def alike(row: dict) -> bool:
        return same_text(row.get("account_name"), name) or bool(code) and same_text(row.get("account_code"), code)

    def named(row: dict) -> str:
        words = [f"{row.get('account_code') or ''} {row.get('account_name') or ''}".strip()]
        words += [show(row.get("account_type"), "account"), "" if row.get("is_active", True) else t("stillgelegt")]
        return ", ".join(word for word in words if word)

    every = {"filter_by": "AccountType.All"}
    return _Draft(
        _clean(body), expect, [], Search("chartofaccounts", "chartofaccounts", every, alike, named), tuple(notes)
    )


# what only Zoho itself shows of a tax rate; a change sends it back
TAX_KEPT = (
    "tax_factor",
    "tax_specific_type",
    "tax_authority_id",
    "tax_authority_name",
    "country_code",
    "purchase_tax_expense_account_id",
    "tds_payable_account_id",
    "is_value_added",
    "is_editable",
)
# everything that Zoho can move to the changed rate
TAX_MOVED = (
    "update_draft_invoice",
    "update_draft_so",
    "update_recurring_invoice",
    "update_recurring_bills",
    "update_recurring_expense",
    "update_project",
    "update_subscription",
)


def tax_label(tax: dict) -> str:
    facts = (f"{show_percent(tax.get('tax_percentage'))} %", show(tax.get("status"), "status"))
    return f"{tax.get('tax_name')} ({', '.join(filter(None, facts))})"


def _rate_of(percent: Decimal) -> Callable[[object], str]:
    """For the read-back: exactly this rate. Half a cent too much on every hundred would go unnoticed for long."""

    def same(found) -> str:
        if to_decimal(found) == percent:
            return ""
        return t("{} erwartet, {} gefunden", show_percent(percent), show_percent(found) or t("leer"))

    return same


def _tax(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    name, percent, kind = " ".join(values["tax_name"].split()), values["tax_percentage"], values["tax_type"]
    not_negative(form.fields, values)
    if percent > 100:
        raise InputError(t("Ein Steuersatz über 100 % ist sicher ein Tippfehler: {}", show_percent(percent)))
    body = {**_keep(old, *TAX_KEPT), "tax_name": name, "tax_percentage": _num(percent), "tax_type": kind}
    expect = {"tax_name": name, "tax_percentage": _rate_of(percent), "tax_type": _told(kind)}
    notes, trace = [], None
    if old:
        moves = values["moves"] == "yes"
        body |= dict.fromkeys(TAX_MOVED, moves)
        trace = _changed_tax(str(old["tax_id"]), expect)
        if old.get("is_editable") is False:
            notes.append(t("Zoho nennt diesen Steuersatz nicht änderbar und lehnt die Änderung wohl ab."))
        notes += [
            t("Zoho kann den bisherigen Steuersatz dabei stilllegen und dafür einen neuen anlegen."),
            t(
                "Umgestellt werden Entwürfe von Rechnungen und Aufträgen, Wiederkehrendes, Projekte und Abos, "
                "im Versuch auch ein Angebot. Zoho macht das erst einige Minuten danach."
            )
            if moves
            else t("Entwürfe, Wiederkehrendes und Projekte behalten den bisherigen Steuersatz."),
            t("Ob sich gebuchte Belege und Artikel mit ändern, ist nicht dokumentiert. Bitte danach nachsehen."),
        ]
    search = Search("settings/taxes", "taxes", {}, lambda r: same_text(r.get("tax_name"), name), tax_label)
    return _Draft(body, expect, [], search, tuple(notes), trace=trace)


def _changed_tax(number: str, wanted: dict) -> Trace:
    """Zoho changes a tax rate in its place, or puts it by and makes a new one of it. The list says which."""
    known: set[str] = set()

    def rates(client: ZohoClient) -> dict[str, dict]:
        return {str(row.get("tax_id")): row for row in client.pages("settings/taxes", "taxes")}

    def ready(client: ZohoClient) -> str:
        known.update(rates(client))
        return ""

    def look(client: ZohoClient) -> Traced:
        mine = {key: row for key, row in rates(client).items() if key == number or key not in known}
        was = mine.get(number)
        fits = [key for key, row in mine.items() if tax_active(row) and not differences(wanted, row)]
        if number in fits:
            return Traced(True, t("Steuersatz ist geändert"), number)
        if fits:
            state = show(was.get("status"), "status") if was else t("nicht mehr in der Liste")
            text = t("Zoho hat dafür einen neuen Steuersatz angelegt, der bisherige ist {}", state)
            return Traced(True, text, fits[0])
        there = ", ".join(map(tax_label, mine.values())) or t("nichts")
        return Traced(False, t("Der geänderte Steuersatz steht nicht in Zoho, dort steht: {}", there))

    return Trace(ready, look)


WORKED = ("total_hours", "billed_hours", "un_billed_hours", "non_billable_hours", "log_time")


def has_hours(record: dict) -> bool:
    """Whether hours are recorded on this project or task."""
    return any(re.search("[1-9]", str(record.get(key) or "")) for key in WORKED)


def people_of(project: dict, masters: Masters) -> list[dict]:
    """Who works on a project. The record of the real Zoho names them, documented is only a list below it."""
    if isinstance(rows := project.get("users"), list):
        return rows
    return list(masters.client.pages(f"projects/{project['project_id']}/users", "users"))


def with_people(project: dict, masters: Masters) -> dict:
    """The project with those who work on it, for a change that sends them along and for the log."""
    return {**project, "users": people_of(project, masters)}


def _people_moved(project: dict, masters: Masters) -> Callable[[], str]:
    """Asked right before a change: it replaces the people too, and the record has no time of its last change."""

    def known(rows: list[dict]) -> list:
        return sorted([str(row.get(key) or "") for key in ("user_id", *ROW_LABELS)] for row in rows)

    def moved() -> str:
        # first the record again: for a project without people Zoho answers the list with an error
        now = masters.client.get(f"projects/{project['project_id']}").get("project") or {}
        if known(people_of({**now, "project_id": project["project_id"]}, masters)) == known(project["users"]):
            return ""
        return t("Die Mitarbeiter des Projekts wurden in Zoho inzwischen geändert. Bitte neu laden.")

    return moved


def whole_hours(label: str, wanted: Decimal | None, was=None) -> str | None:
    """A budget as Zoho takes it. How it wants minutes is not documented, so only an old one may have some."""
    if wanted is None:
        return "" if budget_of(was) else None
    if was is not None and budget_of(was) == wanted:
        return str(was)
    if wanted < 1 or wanted != wanted.to_integral_value():
        raise InputError(t("{}: bitte ganze Stunden ab 1 eingeben", label))
    return str(int(wanted))


def task_body(line: dict, billing: str, budget: str) -> dict:
    """What Zoho gets of a task. What the form does not ask for goes back as it was."""
    old = line.get("_line") or {}
    not_negative(TASK, line)
    text = short(t("Text"), line.get("description") or "", DETAILS)
    billable = line.get("billable") != "no"
    by_task, limited = billing == "based_on_task_hours", budget == "hours_per_task"
    return _clean(
        {
            "task_id": old.get("task_id"),
            "task_name": short(t("Aufgabe"), " ".join(line["task_name"].split()), TITLE),
            "description": text if text or old.get("description") else None,
            "rate": _num(line["rate"]) if by_task else old.get("rate"),
            "budget_hours": whole_hours(t("Budget in Stunden"), line.get("budget_hours"), old.get("budget_hours"))
            if limited
            else old.get("budget_hours"),
            # not documented for requests, so only sent where it says something
            "is_billable": billable if "is_billable" in old or not billable else None,
        }
    )


def person_row(line: dict, billing: str, budget: str) -> dict:
    """The same for somebody who works on the project."""
    old, user = line.get("_line") or {}, line["user"]
    if str(old.get("user_id")) != user.id:  # somebody else was put into this line
        old = {}
    by_person, limited = billing == "based_on_staff_hours", budget == "hours_per_staff"
    label = t("Budget in Stunden")
    return {
        "user_id": user.id,
        "user_name": user.label,
        "rate": _num(line["rate"]) if by_person else old.get("rate"),
        "budget_hours": whole_hours(label, line.get("budget_hours"), old.get("budget_hours"))
        if limited
        else old.get("budget_hours"),
        "cost_rate": old.get("cost_rate"),
    }


def _alike(key: str, want, have) -> bool:
    if key == "budget_hours":
        return budget_of(want) == budget_of(have)
    if isinstance(want, bool):
        return want is (str(have).lower() == "true")
    numbers = to_decimal(want), to_decimal(have)
    if key in ("rate", "cost_rate"):
        return abs((numbers[0] or ZERO) - (numbers[1] or ZERO)) <= Decimal("0.005")
    return " ".join(str(want or "").split()) == " ".join(str(have or "").split())


def told_as(key: str, wanted) -> Callable[[object], str]:
    """For the read-back: this value of a project, a task or a person, however Zoho writes it."""

    def same(found) -> str:
        if found is None or _alike(key, wanted, found):
            return ""
        return t("{} erwartet, {} gefunden", *(show(v) or t("leer") for v in (wanted, found)))

    return same


ROW_LABELS = {
    "rate": "Stundensatz",
    "cost_rate": "Kostensatz",
    "budget_hours": "Budget in Stunden",
    "is_billable": "Abrechenbar",
    "description": "Text",
    "task_name": "Name",
}


def rows_there(
    wanted: list[dict], key: str, name: Callable[[dict], str], alone: bool = True, fetch: Callable | None = None
) -> Callable[[object], str]:
    """For the read-back: each of these rows once and with its values, and nothing next to them.

    What a row is not documented with cannot tell anything. The same goes for a list that is missing altogether,
    unless there is a way to fetch it.
    """

    def there(found) -> str:
        if found is None and fetch:
            found = fetch()
        if found is None:
            return ""
        rows, problems = [r for r in found if isinstance(r, dict)], []
        for want in wanted:
            hits = [r for r in rows if _alike(key, want[key], r.get(key))]
            if len(hits) != 1:
                problems.append(t("{} steht mehrfach da", name(want)) if hits else t("{} fehlt", name(want)))
                continue
            for field_key, label in ROW_LABELS.items():
                value = want.get(field_key)
                if value is not None and (problem := told_as(field_key, value)(hits[0].get(field_key))):
                    problems.append(f"{name(want)}, {t(label)}: {problem}")
        known = [want[key] for want in wanted]
        if alone:
            more = [r for r in rows if not any(_alike(key, one, r.get(key)) for one in known)]
            problems += [t("{} ist dazugekommen", name(r)) for r in more]
        return ", ".join(problems)

    return there


def task_title(row: dict) -> str:
    return str(row.get("task_name") or row.get("task_id") or "")


def person_title(row: dict) -> str:
    return str(row.get("user_name") or row.get("user_id") or "")


def once(names: list[str], keys: list[str]) -> None:
    """Two tasks of the same name could not be told apart in the timesheet, and nobody works on a project twice."""
    seen: dict[str, int] = {}
    for number, (name, one) in enumerate(zip(names, keys, strict=True), 1):
        if first := seen.get(one):
            raise InputError(t("Zeile {}: {} steht schon in Zeile {}", number, name, first))
        seen[one] = number


def plain(name) -> str:
    return " ".join(str(name or "").split()).casefold()


def project_draft(
    form: FormSpec,
    values: dict,
    lines: list[dict],
    masters: Masters,
    old: dict | None,
    people: list[dict] | None = None,
) -> _Draft:
    """A project with its tasks. A change sends the tasks and the people along, or Zoho might drop them.

    `people` replaces those who work on it. `old` names them as well, see with_people.
    """
    name = short(t("Name"), " ".join(values["project_name"].split()), TITLE)
    customer, billing, budget = values["customer"], values["billing_type"], values.get("budget_type")
    text, notes = short(t("Beschreibung"), values.get("description") or "", DETAILS), []
    not_negative(form.fields, values)
    price = values.get("fixed_price") if billing == "fixed_cost_for_project" else values.get("project_rate")
    hours_label = t("Budget in Stunden")
    if old:
        tasks = [
            {k: row[k] for k in ("task_id", *ROW_LABELS) if row.get(k) not in (None, "")}
            for row in old.get("tasks") or []
        ]
        staff = old["users"] if people is None else people
        moved = str(old.get("customer_id") or "") != customer.id
        if moved and has_hours(old):
            raise InputError(t("Auf dieses Projekt sind schon Stunden gebucht, der Kunde lässt sich nicht mehr ändern"))
        notes += _about_billing(old, billing)
        first = str(staff[0]["user_id"]) if staff else next((c.id for c in masters.choices("users")), None)
    else:
        names = [line["task_name"] for line in lines]
        once(names, [plain(name) for name in names])
        tasks, moved = [task_body(line, billing, budget) for line in lines], False
        first, rate = values["user"].id, values.get("user_rate")
        limit = whole_hours(hours_label, values.get("user_hours"))
        # user_id alone puts nobody on the project, and then Zoho takes no hours from that person
        staff = [_clean({"user_id": first, "rate": None if rate is None else _num(rate), "budget_hours": limit})]
        if not tasks:
            notes.append(t("Ohne Aufgabe lassen sich in 5.4 keine Zeiten auf das Projekt erfassen."))
    had = (old or {}).get("budget_type")
    body = {
        **_keep(old, "cost_budget_amount", *(() if moved else ("currency_id",))),
        "project_name": name,
        "customer_id": customer.id,
        "description": text if text or old else None,
        "billing_type": billing,
        "rate": None if price is None else _num(price),
        # a word that is not documented goes back as it is, a budget that is gone leaves an empty one
        "budget_type": budget or (had if had and had not in BUDGET else "" if had else None),
        "budget_amount": _num(values["budget_amount"]) if values.get("budget_amount") is not None else None,
        "budget_hours": whole_hours(hours_label, values.get("budget_hours"), (old or {}).get("budget_hours"))
        if budget == "total_project_hours"
        else None,
        "user_id": first,
        "tasks": tasks or None,
        "users": [{k: row[k] for k in ("user_id", *ROW_LABELS) if row.get(k) not in (None, "")} for row in staff]
        or None,
    }
    code = customer.data.get("currency_code") or masters.contact_currency(customer.id)
    names = {str(row.get("user_id")): person_title(row) for row in staff}
    fetch = (lambda: people_of({"project_id": old["project_id"]}, masters)) if old else None

    def named(row: dict) -> str:
        return names.get(str(row.get("user_id"))) or person_title(row)

    expect = {
        "project_name": name,
        "customer_id": customer.id,
        "billing_type": billing,
        "description": _told(text),
        **({"currency_code": _told(code)} if code else {}),
        **({} if price is None else {"rate": _told(price)}),
        **({"budget_type": _told(body["budget_type"])} if body["budget_type"] is not None else {}),
        **({"budget_amount": _told(values["budget_amount"])} if values.get("budget_amount") is not None else {}),
        **({"tasks": rows_there(tasks, "task_id" if old else "task_name", task_title)} if tasks else {}),
        **({"users": rows_there(staff, "user_id", named, bool(old), fetch)} if staff else {}),
        **({} if old else {"status": status_in("active")}),
    }
    if body["budget_hours"] is not None:
        expect["budget_hours"] = told_as("budget_hours", body["budget_hours"])
    if body.get("custom_fields"):
        expect["custom_fields"] = _still_there(body["custom_fields"])
    return _Draft(
        _clean(body),
        expect,
        [(t("Währung"), code)] if code else [],
        Search(
            "projects",
            "projects",
            {"filter_by": "Status.All"},
            lambda r: same_text(r.get("project_name"), name),
            lambda r: f"{r.get('project_name')} ({r.get('customer_name')}, {show(r.get('status'), 'status')})",
        ),
        tuple(notes),
        beside=_people_moved(old, masters) if old else None,
    )


def _about_billing(old: dict, billing: str) -> list[str]:
    """What to do and to know when the hours are billed another way from now on."""
    if billing == old.get("billing_type"):
        return []
    notes = []
    if has_hours(old):
        notes.append(t("Auf dieses Projekt sind schon Stunden gebucht. Offene rechnet 5.5 danach zum neuen Preis ab."))
    if billing == "based_on_task_hours":
        notes.append(t("Den Stundensatz jeder Aufgabe bitte danach mit F9 eintragen."))
    if billing == "based_on_staff_hours":
        notes.append(t("Den Stundensatz jedes Mitarbeiters bitte danach mit F9 eintragen."))
    return notes


def _same_asset(row: dict, name: str, cost: Decimal, day: date) -> bool:
    return same_text(row.get("asset_name"), name) or (
        _same_amount(row, "asset_cost", cost) and _within(row, day, 7, "asset_purchase_date")
    )


def asset_title(row: dict) -> str:
    """An asset in one line."""
    words = (row.get("asset_number"), row.get("asset_name"), show_date(row.get("asset_purchase_date")))
    return ", ".join(
        str(w) for w in (*words, show_amount(row.get("asset_cost")), show(row.get("status"), "status")) if w
    )


def _depreciation_body(values: dict, old: dict | None) -> dict:
    """What a form says about the depreciation. Nothing typed is nothing sent, unless something stood there."""
    old, rate, life = old or {}, values.get("depreciation_percentage"), values.get("total_life")
    if rate is not None and not 0 < rate <= 100:
        raise InputError(t("Der Satz muss über 0 und höchstens 100 Prozent sein"))
    accounts = {f"{key}_id": values.get(key) for key in ("expense_account", "depreciation_account")}
    return {
        **{
            key: values.get(key) or ("" if old.get(key) else None)
            for key in ("depreciation_method", "depreciation_frequency", "computation_type")
        },
        "depreciation_percentage": _num(rate)
        if rate is not None
        else (0 if old.get("depreciation_percentage") else None),
        "total_life": _num(life) if life else (0 if old.get("total_life") else None),
        **{key: one.id if one else ("" if old.get(key) else None) for key, one in accounts.items()},
    }


def _told_numbers(body: dict) -> dict:
    """For the read-back. How Zoho writes a number that is zero is not documented, so that one is left out."""
    return {
        key: _told(Decimal(str(value)) if isinstance(value, (int, float)) else value)
        for key, value in body.items()
        if value != 0
    }


def _asset(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    """A fixed asset. Zoho keeps it as a draft and books nothing before its depreciation is started."""
    not_negative(form.fields, values)
    name, cost = " ".join(values["asset_name"].split()), values["asset_cost"]
    start, rest = values.get("dep_start_value") or cost, values.get("salvage_value") or ZERO
    bought, begin = values["asset_purchase_date"], values["depreciation_start_date"]
    method, life = values["depreciation_method"], values.get("total_life")
    if cost <= 0:
        raise InputError(t("Die Anschaffungskosten müssen größer als null sein"))
    if start > cost:
        raise InputError(t("Der Startwert darf höchstens die Anschaffungskosten betragen ({})", show_amount(cost)))
    if rest >= start:
        raise InputError(t("Der Restwert muss kleiner sein als der Startwert"))
    if begin < bought:
        raise InputError(t("Die Abschreibung kann nicht vor dem Kauf beginnen"))
    if method != BY_RATE and not life:
        raise InputError(t("{} fehlt", t("Nutzungsdauer")))
    day = values.get("warranty_expiry_date")
    texts = {key: values.get(key) or "" for key in ("serial_no", "description", "notes")}
    texts["warranty_expiry_date"] = day.isoformat() if day else ""
    how = _clean(_depreciation_body(values, old))
    body = {
        "asset_name": name,
        "fixed_asset_type_id": values["type"].id,
        "asset_account_id": values["asset_account"].id,
        "asset_cost": _num(cost),
        "asset_purchase_date": bought.isoformat(),
        **how,
        "depreciation_start_date": begin.isoformat(),
        "dep_start_value": _num(start),
        "salvage_value": _num(rest),
        **{key: text if text or (old or {}).get(key) else None for key, text in texts.items()},
        "tags": _tags(old or {}),
        "custom_fields": _own_values(form, values, old),
    }
    expect = {
        "asset_name": name,
        "asset_cost": cost,
        "asset_purchase_date": bought.isoformat(),
        "status": status_in("draft"),
        **{key: _told(body[key]) for key in ("fixed_asset_type_id", "asset_account_id", "depreciation_start_date")},
        **{key: _told(text) for key, text in texts.items()},
        **_told_numbers({**how, "dep_start_value": _num(start), "salvage_value": _num(rest)}),
    }
    if life:
        expect["total_life_basis"] = _told("months")  # the type may count in days, which cannot be said here
    if body["custom_fields"]:
        expect["custom_fields"] = _still_there(body["custom_fields"])
    extra = [(t("Währung"), masters.base_currency().label)]
    if method == BY_LIFE:
        extra.append((t("Abschreibung im Monat, etwa"), show_amount((start - rest) / life)))
    notes = [
        t(
            "Die Anlage bleibt ein Entwurf, Zoho bucht noch nichts. Abgeschrieben wird erst nach F9, "
            "Abschreibung starten."
        )
    ]
    if not old:
        notes.append(
            t(
                "Der Kauf selbst wird hier nicht gebucht. Steht er auf einer Eingangsrechnung oder in einem Journal "
                "mit einem Anlagekonto, hat Zoho dafür schon einen Entwurf angelegt: dann bitte diesen ändern."
            )
        )
    search = Search(
        "fixedassets",
        "fixedassets",
        {"filter_by": "Status.All"},
        lambda row: _same_asset(row, name, cost, bought),
        asset_title,
    )
    return _Draft(_clean(body), expect, extra, search, tuple(notes))


def _asset_type(form: FormSpec, values: dict, lines: list[dict], masters: Masters, old: dict | None) -> _Draft:
    """What the assets of one kind start with."""
    module, name = MODULES[form.module], " ".join(values["fixed_asset_type_name"].split())
    how = _clean(_depreciation_body(values, old))
    expect = {
        "fixed_asset_type_name": name,
        **_told_numbers(how),
    }
    search = Search(
        module.path,
        module.list_key,
        {},
        lambda row: same_text(row.get("fixed_asset_type_name"), name),
        lambda row: str(row.get("fixed_asset_type_name")),
    )
    notes = [t("Anlagen, die es schon gibt, behalten ihre eigenen Angaben.")] if old else []
    if old and "total_life" not in old:
        notes.append(t("Turnus, Nutzungsdauer und Berechnung nennt Zoho hier nicht. Was leer ist, bleibt, wie es ist."))
    return _Draft(
        {"fixed_asset_type_name": name, **how},
        expect,
        [],
        search,
        tuple(notes),
        trace=_in_list(module, old, lambda row: same_text(row.get("fixed_asset_type_name"), name), expect),
    )


def _in_list(
    module: Module, old: dict | None, fits: Callable[[dict], bool] = lambda row: False, expect: dict | None = None
) -> Trace:
    """For records that Zoho shows in their list only. Without `expect` it is about one that is deleted."""
    number = str(old[module.id_field]) if old else ""

    def rows(client: ZohoClient) -> list[dict]:
        return list(client.pages(module.path, module.list_key, module.params, module.product))

    def mine(row: dict) -> bool:
        return str(row.get(module.id_field)) == number if number else fits(row)

    before: set[str] = set()

    def ready(client: ZohoClient) -> str:
        there = rows(client)
        if not old:  # one of the same name may be there already, the preview has said so
            before.update(str(row.get(module.id_field)) for row in there)
            return ""
        now = next((asset_type(client, row) for row in there if mine(row)), {})
        if now and all(now.get(key) == old[key] for key in old):
            return ""
        return t("Der Datensatz wurde in Zoho inzwischen geändert. Bitte neu laden.")

    def look(client: ZohoClient) -> Traced:
        found = [row for row in rows(client) if mine(row) and str(row.get(module.id_field)) not in before]
        if expect is None:
            return (
                Traced(False, t("in Zoho noch vorhanden"))
                if found
                else Traced(True, t("gelöscht, in Zoho nicht mehr vorhanden"))
            )
        if not found:
            return Traced(False, t("in Zoho nicht gefunden, bitte dort nachsehen, bevor neu gebucht wird"))
        record = asset_type(client, found[0])
        problems = differences(expect, record)
        text = ", ".join(problems) or t("zurückgelesen, stimmt überein")
        if unnamed := [t(LABELS[key]) for key in expect if key not in record]:
            text += ". " + t("Von Zoho nicht genannt und deshalb nicht geprüft: {}", ", ".join(unnamed))
        return Traced(not problems, text, str(record.get(module.id_field) or ""))

    return Trace(ready, look)


BUILDERS: dict[str, Callable[..., _Draft]] = {
    "customer": _contact,
    "vendor": _contact,
    "expense": _expense,
    "bill": _bill,
    "vendorpayment": _payment,
    "invoice": _invoice,
    "estimate": _estimate,
    "salesorder": _salesorder,
    "purchaseorder": _order,
    "creditnote": _creditnote,
    "vendorcredit": _vendorcredit,
    "recurringinvoice": _recurring_invoice,
    "recurringbill": _recurring_bill,
    "recurringexpense": _recurring_expense,
    "customerpayment": _payment,
    "journal": _journal,
    "transfer": _transfer,
    "moneyin": _transfer,
    "drawing": _transfer,
    "ze_expense": _ze_expense,
    "ze_report": _ze_report,
    "ze_report_head": _ze_report,
    "ze_advance": _ze_advance,
    "ze_trip": _ze_trip,
    "item": _item,
    "account": _account,
    "project": project_draft,
    "project_head": project_draft,
    "tax": _tax,
    "tax_change": _tax,
    "fixedasset": _asset,
    "assettype": _asset_type,
}


def target_of(module: Module) -> Target:
    return Target(module.record_path(), module.wrapper, module.id_field, module.product)


def build(
    form: FormSpec, values: dict, lines: list[dict], masters: Masters, company: Company, old: dict | None = None
) -> Plan:
    """The plan for a new record, or for the change of `old`."""
    module = MODULES[form.module]
    if old:
        form_for(module, old)  # the record may have moved on since the list was loaded
        if module.key == "projects":
            old = with_people(old, masters)
    values, lines = dict(values), [dict(line) for line in lines]
    for spec in form.fields:
        if not asked(spec, values):
            values.pop(spec.key, None)  # typed before the other field made it pointless
    for line in lines:
        for spec in form.lines:
            if not asked(spec, {**values, **line}):
                line.pop(spec.key, None)
    # an expense that is in no report yet may stay there
    need(form, values, lines, ("report",) if old and not old.get("report_id") else ())
    if not old:
        in_force(values, lines)
    receipt = _receipt(module, values["receipt"], company) if values.get("receipt") else None
    draft = BUILDERS[form.key](form, values, lines, masters, old)
    preview = preview_of(form, {k: v for k, v in values.items() if k != "receipt"}, draft.extra)
    if not old and "terms" not in draft.body and any(f.key == "terms" for f in form.fields):
        preview = (*preview, (t("Bedingungen"), t("leer, Zoho setzt seine Vorgabe ein, falls es eine gibt")))
    if receipt:
        name, size = receipt.upload.name, show_amount(len(receipt.upload.content), 0)
        preview = (*preview, (t("Beleg"), t("{} ({} Bytes), wird gleich nach der Buchung angehängt", name, size)))
    entries = of_lines(lines) if form.key == "journal" else ()
    if not old:
        return Plan(
            company.key,
            t("{} anlegen", form.title),
            Request("POST", module.path, module.product, draft.params, draft.body),
            preview,
            table_of(form, lines),
            target_of(module) if module.detail else None,
            expect=draft.expect,
            search=draft.search,
            notes=draft.notes,
            then=draft.then,
            receipt=receipt,
            source=draft.source,
            taken=draft.taken,
            entries=entries,
            trace=draft.trace,
        )
    record_id = str(old[module.id_field])
    was, was_lines = load(form, old, masters)
    changed = what_changed(form, was, values, ("receipt", "moves"))
    if not changed and lines == was_lines:
        if receipt:
            return receipt.plan(old)
        raise InputError(t("Es ist nichts geändert, es gibt nichts zu buchen"))
    return Plan(
        company.key,
        t("{} ändern", form.title),
        Request("PUT", f"{module.path}/{record_id}", module.product, draft.params, draft.body),
        (*preview, *changed),
        table_of(form, lines),
        target_of(module) if module.detail else None,
        record_id,
        draft.expect,
        old,
        # Zoho Expense changes only the fields it is sent
        notes=(
            *((t("Die Änderung ersetzt den ganzen Datensatz in Zoho."),) if module.product == "books" else ()),
            *draft.notes,
            *(receipt.plan(old).notes if receipt else ()),  # such as the receipt that it replaces
        ),
        receipt=receipt,
        entries=entries,
        beside=draft.beside,
        trace=draft.trace,
    )


# --- the small actions -----------------------------------------------------------


def _headline(module: Module, record: dict) -> tuple[tuple[str, str], ...]:
    rows = ((c.title, show(dig(record, c.key), c.kind)) for c in module.head or module.columns)
    return tuple((title, text) for title, text in rows if text)


def _zohos_own(account: dict) -> list[str]:
    if not account.get("is_system_account"):
        return []
    return [t("Das Konto hat Zoho selbst angelegt. Solche Konten lassen sich laut Zoho weder stilllegen noch löschen.")]


def delete_plan(module: Module, record: dict, company: Company) -> Plan:
    if not module.deletable:
        raise InputError(t("{} werden hier nicht gelöscht", module.title))
    record_id = str(record[module.id_field])
    if module.key == "banktransactions":
        _move(record)  # whether it is a booking of this list at all
        if _has_line(record):
            raise InputError(t("Hinter dieser Buchung steht ein Bankumsatz. Bitte zuerst mit F9 die Zuordnung lösen"))
    notes = [t("Löschen lässt sich in Zoho nicht zurücknehmen. Der Datensatz bleibt im Protokoll.")]
    if module.key in ("vendorpayments", "customerpayments"):
        notes.append(t("Die ganze Zahlung verschwindet, die Rechnungen sind danach wieder offen."))
    notes += _on_statement(record, True)
    if _is_set_off(module, record):
        notes.append(t(SET_OFF_NOTE))
    if refunded(module, record):
        notes.append(t(REFUNDED_NOTE))
    if module.key in CREDIT_FORMS and _is_settled(record):
        notes.append(t(SETTLED_NOTE))
    if _bills_hours(module, record):
        notes.append(t(HOURS_NOTE))
    if module.key == "invoices" and _comes_from_order(record):
        notes.append(t(SOLD_NOTE))
    if module.key == "salesorders" and is_invoiced(record):
        notes.append(t("Zu diesem Auftrag gibt es schon eine Rechnung. Abgerechnete Aufträge löscht Zoho nicht."))
    if module.key == "bills" and record.get("purchaseorder_ids"):
        notes.append(t(ORDER_NOTE))
    if module.key == "purchaseorders" and is_billed(record):
        notes.append(t("Zu dieser Bestellung gibt es schon eine Eingangsrechnung, Zoho kann das Löschen ablehnen."))
    if module.key == "ze_reports":
        notes += in_hand(record, "draft", "rejected")
        notes.append(t("Die Auslagen bleiben in Zoho und gehören danach zu keinem Bericht mehr."))
    if module.key == "ze_advances":
        if never_asked(module, record):
            notes.append(t("Zoho löscht einen genehmigten Vorschuss nur, wenn die Firma keine Genehmigung verlangt."))
        else:
            in_hand(record, module=module)
        if record.get("account_id"):
            notes.append(t("Geld, das schon ausgezahlt ist, kommt dadurch nicht zurück."))
    if module.key == "ze_trips":
        in_hand(record, module=module)
    if module.key == "items":
        notes.append(t("Steht der Artikel schon auf einem Beleg, lehnt Zoho das Löschen ab. Dann hilft Stilllegen."))
    if module.key == "chartofaccounts":
        notes.append(t("Ist auf dem Konto schon gebucht, lehnt Zoho das Löschen ab. Dann hilft Stilllegen."))
        notes += _zohos_own(record)
    if module.key == "taxes":
        single(record)
        notes.append(t("Steht der Steuersatz schon auf einem Beleg, lehnt Zoho das Löschen ab."))
    if module.key == "projects":
        if has_hours(record):
            raise InputError(
                t(
                    "Auf dieses Projekt sind Stunden gebucht, und was beim Löschen aus ihnen wird, ist nicht "
                    "dokumentiert. Bitte mit F9 stilllegen"
                )
            )
        if record.get("tasks"):
            notes.append(t("Die Aufgaben des Projekts verschwinden mit ihm."))
    if module.key in RECURRING:
        notes.append(t("Gelöscht wird nur die Vorlage. Belege, die Zoho daraus schon angelegt hat, bleiben."))
    if module.key == "fixedassets":
        if not disposable(record):
            status = show(record.get("status"), "status")
            raise InputError(
                t("Die Anlage ist {}. Zoho löscht nur Entwürfe und stornierte. Bitte zuerst mit F9 stornieren", status)
            )
        notes.append(t("Der Kauf bleibt gebucht, denn er steht auf der Eingangsrechnung oder in einem Journal."))
    if module.key == "assettypes":
        notes.append(t("Gibt es schon Anlagen dieser Art, lehnt Zoho das Löschen ab."))
    return Plan(
        company.key,
        t("{} löschen", module.single),
        Request("DELETE", f"{module.path}/{record_id}", module.product),
        _headline(module, record),
        (),
        target_of(module) if module.detail else None,
        record_id,
        before=record,
        notes=tuple(notes),
        deletes=True,
        trace=None if module.detail else _in_list(module, record),
    )


def disposable(asset: dict) -> bool:
    """Whether Zoho deletes this asset."""
    return asset.get("status") in ("draft", *CANCELLED)


def _asset_notes(wanted: str, asset: dict) -> list[str]:
    """What Zoho books when an asset changes its status."""
    if wanted == "active":
        begin = str(asset.get("depreciation_start_date") or "")[:10]
        if begin and begin >= date.today().isoformat():
            first = t("Zoho schreibt die Anlage ab dem {} von selbst ab.", show_date(begin))
        else:
            first = t(
                "Zoho bucht jetzt sofort alle Abschreibungen ab dem {} bis heute und danach jede weitere von selbst.",
                show_date(begin) or t("Kauf"),
            )
        return [
            first,
            t(
                "Ändern lässt sich die Anlage danach nicht mehr. Zurück geht es nur über Stornieren, und dabei löscht "
                "Zoho alle ihre Abschreibungen."
            ),
        ]
    if wanted not in CANCELLED:
        return []
    notes = [
        t(
            "Zoho löscht dabei alle Abschreibungen dieser Anlage, auch die aus früheren Jahren. Gewinn und Bilanz "
            "dieser Jahre ändern sich."
        )
    ]
    if asset.get("status") == "sold":
        notes.append(
            t(
                "Auch die Buchung des Verkaufs löscht Zoho. Die Rechnung bleibt und steht weiter auf dem Anlagekonto. "
                "Soll sie weg, ist sie danach selbst zu stornieren oder zu löschen."
            )
        )
    elif asset.get("status") == "write_off":
        notes.append(t("Auch die Buchung der Ausbuchung löscht Zoho."))
    return notes


def status_plan(module: Module, action: StatusAction, record: dict, company: Company) -> Plan:
    if action.never and record.get(action.never):  # the list row may lack the field
        raise InputError(
            t("{} geht hier nicht: Mit diesem {} arbeitet das Programm selbst", action.title, module.single)
        )
    record_id, wanted = str(record[module.id_field]), action.result[action.says]
    # an open document whose due date has passed comes back as overdue
    reached = status_in(wanted, "overdue") if wanted in ("open", "sent") else status_in(wanted)
    if module.key == "purchaseorders" and wanted != "cancelled":
        reached = status_in(*OPENED) if wanted == "open" else status_in(wanted, "closed")
    if isinstance(wanted, bool):
        reached = switched(wanted)
    notes = [action.note] if action.note else []
    if module.key == "fixedassets":
        notes += _asset_notes(wanted, record)
        # one that is old enough is written down completely at once
        reached = status_in(*{"active": IN_USE, "draft": ("draft",)}.get(wanted, CANCELLED))
    if module.key == "chartofaccounts" and not wanted:
        notes += _zohos_own(record)
        if left := to_decimal(record.get("closing_balance")):
            notes.append(t("Auf dem Konto steht noch ein Saldo von {}.", show_amount(left)))
    if wanted == "sent" and (ahead := dated_ahead(record)):
        notes.append(ahead)
    if wanted == "void" and _is_set_off(module, record):
        notes.append(t(SET_OFF_NOTE))
    if wanted == "void" and refunded(module, record):
        notes.append(t(REFUNDED_NOTE))
    if wanted == "void" and _bills_hours(module, record):
        notes.append(t(VOID_HOURS_NOTE))
    if wanted == "void" and module.key == "invoices" and _comes_from_order(record):
        notes.append(t(VOID_SOLD_NOTE))
    if wanted == "void" and module.key == "bills" and record.get("purchaseorder_ids"):
        notes.append(t(VOID_ORDER_NOTE))
    return Plan(
        company.key,
        f"{module.single}: {action.title}",
        Request("POST", f"{module.path}/{record_id}/{action.path}", module.product),
        _headline(module, record),
        (),
        target_of(module),
        record_id,
        {action.says: reached},
        record,
        notes=tuple(notes),
    )


# --- setting a credit off ----------------------------------------------------------


def _set_off(rows, doc: str, field: str = "amount") -> dict[str, Decimal]:
    """What a credit or a payment has already given to each bill or invoice."""
    out: dict[str, Decimal] = {}
    for row in rows or []:
        key = str(row.get(f"{doc}_id"))
        out[key] = out.get(key, ZERO) + (to_decimal(row.get(field)) or ZERO)
    return out


def _is_set_off(module: Module, record: dict) -> bool:
    return module.key in OFFSETS and bool(record.get(OFFSETS[module.key].shown))


def _bills_hours(module: Module, record: dict) -> bool:
    lines = record.get("line_items") or [] if module.key == "invoices" else []
    return any(line.get("time_entry_ids") for line in lines)


def _is_settled(record: dict) -> bool:
    """Something of a bill or an invoice is paid or set off. A void one owes nothing for another reason."""
    total, balance = to_decimal(record.get("total")), to_decimal(record.get("balance"))
    return not is_void(record) and None not in (total, balance) and balance < total


def spread(lines: list[dict], doc: str, free: Decimal) -> list[dict]:
    """Lines without an amount get what is open there, from the top and as far as the credit lasts."""
    left, out = free - sum((line.get("amount_applied") or ZERO for line in lines), ZERO), []
    for line in lines:
        if line.get(doc) and not line.get("amount_applied"):
            amount = max(min(to_decimal(line[doc].data.get("balance")) or ZERO, left), ZERO)
            line, left = {**line, "amount_applied": amount or None}, left - amount
        out.append(line)
    return out


def _credit_name(module: Module, record: dict) -> str:
    return f"{module.single} {record.get(module.name_field)}"


def set_off_plan(module: Module, record: dict, lines: list[dict], company: Company) -> Plan:
    """This credit against open invoices of the customer, or against open bills of the vendor."""
    offset, name = OFFSETS[module.key], _credit_name(module, record)
    doc, code, free = offset.doc, record.get("currency_code") or "", to_decimal(record.get("balance")) or ZERO
    if record.get("status") == "draft":
        raise InputError(t("{} ist noch ein Entwurf. Zuerst mit F9 öffnen", name))
    if not unpaid(record):
        raise InputError(t("{} hat nichts mehr zu verrechnen", name))
    if not lines:
        raise InputError(t("Mindestens eine Rechnung angeben"))
    lines = spread([dict(line) for line in lines], doc, free)
    need(offset.form, {}, lines)
    if any(not line.get("amount_applied") for line in lines):
        raise InputError(t("{} ist mit den Zeilen davor schon aufgebraucht", name))
    applied = _applied(lines, doc)
    for number, line in enumerate(lines, 1):
        if (other := line[doc].data.get("currency_code") or code) != code:
            raise InputError(t("Zeile {}: Rechnung in {}, Gutschrift in {}", number, other, code))
    total = sum(applied, ZERO)
    if total > free:
        raise InputError(t("Verrechnet würden {}, offen sind nur {}", show_amount(total), show_amount(free)))
    record_id, had = str(record[module.id_field]), _set_off(record.get(offset.shown), doc)
    names = [str(line[doc].data.get(f"{doc}_number") or line[doc].label) for line in lines]

    def entered(found) -> str:
        if found is None:  # then only the open amount tells
            return ""
        now = _set_off(found, doc)
        gone = [
            text
            for text, line, amount in zip(names, lines, applied, strict=True)
            if abs(now.get(line[doc].id, ZERO) - had.get(line[doc].id, ZERO) - amount) > Decimal("0.005")
        ]
        return t("nicht wie gewünscht verrechnet: {}", ", ".join(gone)) if gone else ""

    rows = []
    for text, line, amount in zip(names, lines, applied, strict=True):
        balance = to_decimal(line[doc].data.get("balance")) or amount
        rows.append((text, *map(show_amount, (balance, amount, balance - amount))))
    return Plan(
        company.key,
        t("{} verrechnen", module.single),
        Request(
            "POST",
            f"{module.path}/{record_id}/{doc}s",
            module.product,
            body={
                f"{doc}s": [
                    {f"{doc}_id": line[doc].id, "amount_applied": _num(amount)}
                    for line, amount in zip(lines, applied, strict=True)
                ]
            },
        ),
        (
            (module.single, f"{record.get(module.name_field)}, {record.get(f'{offset.party}_name')}"),
            (t("Offen bisher"), f"{show_amount(free)} {code}"),
            (t("Verrechnet"), f"{show_amount(total)} {code}"),
            (t("Bleibt offen"), f"{show_amount(free - total)} {code}"),
        ),
        ((offset.form.lines[0].label, t("Offen bisher"), t("Verrechnet"), t("Bleibt offen")), *rows),
        target_of(module),
        record_id,
        {"balance": free - total, offset.shown: entered},
        record,
    )


def set_off_rows(module: Module, record: dict, masters: Masters) -> list[dict]:
    """What this credit has been set off against, each with the id that undoes it."""
    if module.key != "creditnotes":
        return record.get(OFFSETS[module.key].shown) or []
    # the record names the invoices without these ids
    rows = masters.client.get(f"{module.path}/{record[module.id_field]}/invoices").get("invoices_credited") or []
    return [{**row, "amount": row.get("credited_amount")} for row in rows]


def undo_plan(module: Module, record: dict, row: dict, company: Company) -> Plan:
    """Take one invoice or bill back out of a credit."""
    offset, code = OFFSETS[module.key], record.get("currency_code") or ""
    amount, free = to_decimal(row.get("amount")), to_decimal(record.get("balance")) or ZERO
    if not row.get(offset.row_id) or amount is None:
        raise InputError(t("Zoho nennt diese Verrechnung nicht vollständig, bitte dort lösen"))
    record_id = str(record[module.id_field])
    return Plan(
        company.key,
        t("{}: Verrechnung lösen", module.single),
        Request("DELETE", f"{module.path}/{record_id}/{offset.doc}s/{row[offset.row_id]}", module.product),
        (
            (module.single, f"{record.get(module.name_field)}, {record.get(f'{offset.party}_name')}"),
            (offset.form.lines[0].label, str(row.get(f"{offset.doc}_number") or "")),
            *([(t("Datum"), show_date(row["date"]))] if row.get("date") else []),
            (t("Verrechnet"), f"{show_amount(amount)} {code}"),
            (t("Danach offen"), f"{show_amount(free + amount)} {code}"),
        ),
        (),
        target_of(module),
        record_id,
        {"balance": free + amount},
        record,
        notes=(t("Der Betrag ist danach in der Gutschrift und in der Rechnung wieder offen."),),
    )


# --- refunding a credit --------------------------------------------------------------


def refund_amount(row: dict) -> Decimal:
    """What a refund comes to in the currency of its credit. The list and the record name it differently."""
    return next((a for key in ("amount_fcy", "amount", "amount_bcy") if (a := to_decimal(row.get(key)))), ZERO)


def refunded(module: Module, record: dict) -> Decimal:
    """What of a credit has been paid out, or has come in. Its record says what is open and what is set off.

    The row of a list does not name the invoices, there it is all that is used.
    """
    total, balance = to_decimal(record.get("total")), to_decimal(record.get("balance"))
    if module.key not in REFUNDS or record.get("status") in ("draft", "void") or None in (total, balance):
        return ZERO
    offset = OFFSETS[module.key]
    rest = total - balance - sum(_set_off(record.get(offset.shown), offset.doc).values(), ZERO)
    return rest if rest > Decimal("0.005") else ZERO


def refunds_of(module: Module, record: dict, masters: Masters) -> list[dict]:
    """The refunds of this credit, as the list names them."""
    path = f"{module.path}/{record[module.id_field]}/refunds"
    return list(masters.client.pages(path, REFUNDS[module.key].shown))


def _refund_target(module: Module, record: dict) -> Target:
    refund = REFUNDS[module.key]
    return Target(f"{module.path}/{record[module.id_field]}/refunds/{{id}}", refund.wrapper, refund.id_field)


def refund_record(module: Module, record: dict, row: dict, masters: Masters) -> dict:
    """One refund with all that Zoho says about it, some of it only in the list."""
    target = _refund_target(module, record)
    body = masters.client.get(target.path.format(id=row[target.id_field]))
    return {**row, **booked_record(body, target)}


def refund_values(module: Module, record: dict, masters: Masters, old: dict | None = None) -> dict:
    """What stands in the form at first: everything that is open, or the refund that is to be changed."""
    currency = _currency(record, masters)
    foreign = currency and not currency.data.get("is_base_currency")
    if not old:
        rate = to_decimal(record.get("exchange_rate")) if foreign else None
        return _clean({"currency": currency, "amount": to_decimal(record.get("balance")), "exchange_rate": rate})
    rate = to_decimal(old.get("exchange_rate"))
    if not rate and (both := [to_decimal(old.get(key)) for key in ("amount_bcy", "amount_fcy")]) and all(both):
        rate = round(both[0] / both[1], 10)  # of a credit note only the list tells, by the two amounts
    return _clean(
        {
            "currency": currency,
            "date": date.fromisoformat(old["date"][:10]),
            "account": masters.by_id("money", old.get("account_id"), old.get("account_name") or ""),
            "payment_mode": old.get("refund_mode") or None,
            "amount": refund_amount(old),
            "exchange_rate": rate if foreign else None,
            "reference_number": old.get("reference_number") or None,
            "description": old.get("description") or None,
        }
    )


def refund_plan(
    module: Module, record: dict, values: dict, masters: Masters, company: Company, old: dict | None = None
) -> Plan:
    """What is left of a credit note goes out to the customer, what is left of a vendor credit comes in."""
    refund, name, code = REFUNDS[module.key], _credit_name(module, record), record.get("currency_code") or ""
    free = (to_decimal(record.get("balance")) or ZERO) + (refund_amount(old) if old else ZERO)
    if record.get("status") == "draft":
        raise InputError(t("{} ist noch ein Entwurf. Zuerst mit F9 öffnen", name))
    if is_void(record) or free <= 0:
        raise InputError(t("{} hat nichts mehr zu erstatten", name))
    amount = free if values.get("amount") is None else values["amount"]
    if amount <= 0:
        raise InputError(t("Der Betrag muss größer als null sein"))
    if amount > free:
        raise InputError(t("Erstattet würden {}, offen sind nur {}", show_amount(amount), show_amount(free)))
    values = {**values, "currency": _currency(record, masters), "amount": amount}
    need(refund.form, values, [])
    currency, rate = _money(values, masters)
    day, account, mode, rest = values["date"], values["account"], values["payment_mode"], free - amount
    texts = {key: values.get(key) or "" for key in ("reference_number", "description")}
    target, notes, changed = _refund_target(module, record), [], []
    if old:
        was = refund_values(module, record, masters, old)
        # for a credit note Zoho does not say which account it was
        changed = what_changed(refund.form, was, values, () if was.get("account") else ("account",))
        notes = _on_statement(old, refund_amount(old) != amount or was.get("account", account).id != account.id)
        if not was.get("account"):
            notes.append(t("Zoho nennt das bisherige Konto dieser Erstattung nicht. Gebucht wird das hier gewählte."))
    record_id = str(record[module.id_field])
    path = f"{module.path}/{record_id}/refunds"
    return Plan(
        company.key,
        t("{}: Erstattung ändern", module.single) if old else t("{}: Erstattung erfassen", module.single),
        Request(
            "PUT" if old else "POST",
            f"{path}/{old[refund.id_field]}" if old else path,
            module.product,
            body={
                "date": day.isoformat(),
                "refund_mode": mode,
                "amount": _num(amount),
                "exchange_rate": _num(rate),
                refund.account: account.id,
                **texts,
            },
        ),
        (
            (module.single, f"{record.get(module.name_field)}, {record.get(f'{refund.party}_name')}"),
            (t("Offen ohne diese Erstattung") if old else t("Offen bisher"), f"{show_amount(free)} {code}"),
            *preview_of(refund.form, values, _sums(ZERO, ZERO, amount, currency, rate, masters)),
            *changed,
            (t("Bleibt offen"), f"{show_amount(rest)} {code}"),
        ),
        (),
        target,
        str(old[refund.id_field]) if old else "",
        {
            "date": day.isoformat(),
            "amount": amount,
            "refund_mode": _told(mode),
            "account_id": _told(account.id),
            **({"exchange_rate": _told(rate)} if rate != 1 else {}),
            **texts,
        },
        old,
        None if old else _same_refund(path, refund, day, amount),
        tuple(notes),
        source=Source(target_of(module), record, {"balance": rest}, name),
    )


def _same_refund(path: str, refund: Refund, day: date, amount: Decimal) -> Search:
    return Search(
        path,
        refund.shown,
        {},
        lambda r: _within(r, day, 7) and abs(refund_amount(r) - amount) <= Decimal("0.005"),
        refund_text,
    )


def refund_text(row: dict) -> str:
    """A refund in one line."""
    words = (show_date(row.get("date")), show_amount(refund_amount(row)), row.get("reference_number") or "")
    return t("Erstattung vom {} über {} {}", *words).strip()


def refund_undo_plan(module: Module, record: dict, old: dict, company: Company) -> Plan:
    """Delete a refund. What it took from the credit is open again."""
    refund, code = REFUNDS[module.key], record.get("currency_code") or ""
    amount, balance = refund_amount(old), to_decimal(record.get("balance")) or ZERO
    target, refund_id = _refund_target(module, record), str(old[refund.id_field])
    facts = (
        (t("Datum"), show_date(old.get("date"))),
        (refund.form.fields[1].label, old.get("account_name")),
        (t("Zahlart"), old.get("refund_mode")),
        (t("Referenz"), old.get("reference_number")),
    )
    return Plan(
        company.key,
        t("{}: Erstattung löschen", module.single),
        Request("DELETE", target.path.format(id=refund_id), module.product),
        (
            (module.single, f"{record.get(module.name_field)}, {record.get(f'{refund.party}_name')}"),
            *((label, str(value)) for label, value in facts if value),
            (t("Betrag"), f"{show_amount(amount)} {code}"),
            (t("Danach offen"), f"{show_amount(balance + amount)} {code}"),
        ),
        (),
        target,
        refund_id,
        before=old,
        notes=(
            t("Löschen lässt sich in Zoho nicht zurücknehmen. Der Datensatz bleibt im Protokoll."),
            t("Gelöscht wird nur die Buchung in Zoho. Geld, das schon geflossen ist, kommt dadurch nicht zurück."),
            *_on_statement(old, True),
        ),
        deletes=True,
        source=Source(target_of(module), record, {"balance": balance + amount}, _credit_name(module, record)),
    )


def _content(file: Path) -> bytes:
    try:
        content = file.read_bytes()
    except OSError as exc:
        raise InputError(t("Datei nicht lesbar: {}", file)) from exc
    if not content:
        raise InputError(t("Datei ist leer: {}", file))
    return content


def _receipt(module: Module, path: str, company: Company) -> Receipt:
    """The upload that goes with a booking. It is read now: a bad file stops the booking, and a later change of it
    does not get past the preview."""
    file = Path(path)
    upload = _upload(module, file)
    return Receipt(upload, lambda record: attachment_plan(module, record, file, company, upload))


def _upload(module: Module, file: Path) -> Upload:
    if not module.attachment:
        raise InputError(t("{} nehmen hier keine Belege an", module.title))
    return Upload("receipt" if module.attachment == "receipt" else "attachment", file.name, _content(file))


def attachment_plan(module: Module, record: dict, file: Path, company: Company, upload: Upload | None = None) -> Plan:
    upload = upload or _upload(module, file)
    record_id = str(record[module.id_field])
    have = [str(d.get("file_name")) for d in record.get("documents") or []]
    notes = []
    if module.attachment == "receipt" and have:
        notes.append(t("Der vorhandene Beleg wird ersetzt: {}", ", ".join(have)))
    elif file.name in have:
        notes.append(t("Ein Beleg mit diesem Namen hängt schon dran: {}", file.name))

    def attached(found) -> str:
        # attachment_name is empty on read-back, the list of documents is right
        names = [str(d.get("file_name")) for d in found or []]
        return "" if file.name in names else t("{} erwartet, {} gefunden", file.name, ", ".join(names) or t("keiner"))

    return Plan(
        company.key,
        t("{}: Beleg anhängen", module.single),
        Request(
            "POST",
            f"{module.path}/{record_id}/{module.attachment}",
            module.product,
            upload=upload,
        ),
        (*_headline(module, record), (t("Datei"), t("{} ({} Bytes)", file, show_amount(len(upload.content), 0)))),
        (),
        target_of(module),
        record_id,
        {"documents": attached},
        record,
        notes=tuple(notes),
    )
