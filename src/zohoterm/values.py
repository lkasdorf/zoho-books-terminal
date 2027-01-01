"""Reading what people type and showing what Zoho sends: dates, amounts, texts."""

from __future__ import annotations

import calendar
import os
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, DivisionByZero, InvalidOperation
from pathlib import Path

from .i18n import language, t

WINDOWS = os.name == "nt"


class InputError(ValueError):
    pass


# --- dates --------------------------------------------------------------------


def month_end(day: date) -> date:
    return day.replace(day=calendar.monthrange(day.year, day.month)[1])


def named_days(today: date) -> dict[str, date]:
    """The days that have a letter or a word. The English letters are those of QuickBooks: MontH, YeaR.

    A letter may name another day in the other language, as h does. Code that means today says "today".
    """
    yesterday, tomorrow = today - timedelta(days=1), today + timedelta(days=1)
    month, year = (today.replace(day=1), month_end(today)), (date(today.year, 1, 1), date(today.year, 12, 31))
    both = {"t": today, "today": today, "heute": today, "+": tomorrow}
    both |= dict.fromkeys(("g", "gestern", "yesterday", "-"), yesterday)
    if language() == "en":
        return both | dict(zip("mhyr", month + year, strict=True))
    return both | {"h": today} | dict(zip("mejr", month + year, strict=True))


def parse_date(text: str, today: date | None = None) -> date:
    """Short forms: the letters of named_days, +7, -3, 25, 2512, 25.12., 25.12.26, 25/12/26, ISO.

    The day always comes before the month, in both languages.
    """
    today = today or date.today()
    raw = text.strip().lower()
    if day := named_days(today).get(raw):
        return day
    if re.fullmatch(r"[+-]\d{1,4}", raw):
        return today + timedelta(days=int(raw))
    try:
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", raw):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := re.fullmatch(r"(\d{1,2})[./](\d{1,2})[./]?(\d{4}|\d{2})?", raw):
            year = int(m[3]) if m[3] else today.year
            return date(year + 2000 if year < 100 else year, int(m[2]), int(m[1]))
        if re.fullmatch(r"\d{1,2}", raw):
            return today.replace(day=int(raw))
        if m := re.fullmatch(r"(\d{2})(\d{2})(\d{4}|\d{2})?", raw):
            year = int(m[3]) if m[3] else today.year
            return date(year + 2000 if year < 100 else year, int(m[2]), int(m[1]))
    except ValueError as exc:
        raise InputError(t("Kein gültiges Datum: {}", text)) from exc
    raise InputError(t("Kein gültiges Datum: {}", text))


def next_day(text: str, sign: str) -> str:
    """What stands in a field for a day after + or - was pressed there; empty if the key is only a character."""
    if sign == "-" and re.fullmatch(r"\d{4}", text.strip()):
        return ""  # 2012- is the beginning of 2012-12-25, not the day before December 20
    try:
        return show_date((parse_date(text) + timedelta(days=1 if sign == "+" else -1)).isoformat())
    except (InputError, OverflowError):
        return ""


def show_date(value) -> str:
    text = str(value or "").strip()
    if m := re.match(r"(\d{4})-(\d{2})-(\d{2})", text):
        # in English the ISO form: 05/06 is May in one country and June in the other
        return m[0] if language() == "en" else f"{m[3]}.{m[2]}.{m[1]}"
    return text


# --- amounts ------------------------------------------------------------------


def _number(text: str) -> Decimal:
    """One number in German or English notation. What can be read two ways is refused."""
    raw = text.replace(" ", "").replace("\u00a0", "").replace("'", "")
    dots, commas = raw.count("."), raw.count(",")
    if dots and commas:
        decimal = "," if raw.rfind(",") > raw.rfind(".") else "."
        group = "." if decimal == "," else ","
        head, _, tail = raw.partition(decimal)
        if decimal in tail or group in tail or not re.fullmatch(rf"\d{{1,3}}(\{group}\d{{3}})+", head):
            raise InputError(t("Keine gültige Zahl: {}", text))
        raw = head.replace(group, "") + "." + tail
    elif dots + commas > 1:
        sep = "." if dots else ","
        if not re.fullmatch(rf"\d{{1,3}}(\{sep}\d{{3}})+", raw):
            raise InputError(t("Keine gültige Zahl: {}", text))
        raw = raw.replace(sep, "")
    elif dots + commas == 1:
        sep = "." if dots else ","
        head, _, tail = raw.partition(sep)
        if len(tail) == 3 and head not in ("", "0"):
            raise InputError(t("{} ist mehrdeutig: {}{} oder {},{}0 schreiben", text, head, tail, head, tail))
        raw = raw.replace(sep, ".")
    if not re.fullmatch(r"\d+(\.\d*)?|\.\d+", raw):
        raise InputError(t("Keine gültige Zahl: {}", text))
    return Decimal(raw)


def parse_number(text: str) -> Decimal:
    """A number or a small calculation such as 700*0,95 or (12+8)/2."""
    tokens = re.findall(r"[\d.,' \u00a0]*\d[\d.,']*|[-+*/()]|\S", text.strip())
    if not tokens:
        raise InputError(t("Keine Zahl angegeben"))
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        pos += 1
        return tokens[pos - 1]

    def factor() -> Decimal:
        tok = peek()
        if tok is None:
            raise InputError(t("Rechnung unvollständig: {}", text))
        take()
        if tok == "-":
            return -factor()
        if tok == "+":
            return factor()
        if tok == "(":
            value = total()
            if peek() != ")":
                raise InputError(t("Klammer fehlt: {}", text))
            take()
            return value
        return _number(tok.strip())

    def product() -> Decimal:
        value = factor()
        while peek() in ("*", "/"):
            value = value * factor() if take() == "*" else value / factor()
        return value

    def total() -> Decimal:
        value = product()
        while peek() in ("+", "-"):
            value = value + product() if take() == "+" else value - product()
        return value

    try:
        result = total()
    except (DivisionByZero, InvalidOperation) as exc:
        raise InputError(t("Nicht berechenbar: {}", text)) from exc
    if pos != len(tokens):
        raise InputError(t("Keine gültige Zahl: {}", text))
    return result


def parse_amount(text: str, places: int = 2) -> Decimal:
    return round_half_up(parse_number(text), places)


def round_half_up(value: Decimal, places: int = 2) -> Decimal:
    from decimal import ROUND_HALF_UP

    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def to_decimal(value) -> Decimal | None:
    if value in (None, "") or isinstance(value, bool):
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def show_amount(value, places: int = 2) -> str:
    number = to_decimal(value)
    if number is None:
        return str(value or "")
    return _notation(f"{number:,.{places}f}")


def _notation(text: str) -> str:
    """1,234.56 as the language writes it."""
    return text if language() == "en" else text.translate(str.maketrans(",.", ".,"))


def show_rate(value) -> str:
    number = to_decimal(value)
    if number is None:
        return str(value or "")
    text = f"{number:,.6f}".rstrip("0")
    whole, _, frac = text.partition(".")
    return _notation(f"{whole}.{frac.ljust(2, '0')}")


def show_percent(value) -> str:
    """18 or 7.5, without the zeros of an amount."""
    number = to_decimal(value)
    return str(value or "") if number is None else _notation(f"{number.normalize():,f}")


# --- everything else ----------------------------------------------------------

STATUS = {
    "draft": "Entwurf",
    "sent": "versendet",
    "viewed": "gesehen",
    "overdue": "überfällig",
    "paid": "bezahlt",
    "partially_paid": "teilbezahlt",
    "unpaid": "offen",
    "void": "storniert",
    "open": "offen",
    "closed": "geschlossen",
    "accepted": "angenommen",
    "declined": "abgelehnt",
    "expired": "abgelaufen",
    "invoiced": "abgerechnet",
    "partially_invoiced": "teils abgerechnet",
    "billed": "berechnet",
    "partially_billed": "teils berechnet",
    "cancelled": "storniert",
    "canceled": "storniert",
    "cancel": "storniert",
    "issued": "offen",
    "active": "aktiv",
    "inactive": "inaktiv",
    "invited": "eingeladen",
    "completed": "fertig",
    "stopped": "angehalten",
    "published": "gebucht",
    "nonbillable": "nicht berechenbar",
    "billable": "berechenbar",
    "unbilled": "nicht berechnet",
    "reimbursed": "erstattet",
    "submitted": "eingereicht",
    "approved": "genehmigt",
    "rejected": "zurückgewiesen",
    "recalled": "zurückgeholt",
    "applied": "verrechnet",
    "unapplied": "offen",
    "matched": "zugeordnet",
    "categorized": "kategorisiert",
    "manually_added": "manuell",
    "uncategorized": "nicht kategorisiert",
    "excluded": "ausgeschlossen",
    "write_off": "ausgebucht",
    "sold": "verkauft",
    "fully_depreciated": "abgeschrieben",
    "unreported": "ohne Bericht",
    "reported": "im Bericht",
    "pending": "offen",
    "deleted": "gelöscht",
}


BOOKING = {
    "expense": "Ausgabe",
    "expense_refund": "Erstattung Ausgabe",
    "vendor_payment": "Zahlungsausgang",
    "vendorpayment_refund": "Rückzahlung",
    "vendor_credit_refund": "Erstattung",
    "creditnote_refund": "Erstattung",
    "customer_payment": "Zahlungseingang",
    "refund": "Rückzahlung",
    "transfer_fund": "Umbuchung",
    "journal": "Journal",
    "employee_reimbursement": "Auslagen",
    "employee_advance": "Vorschuss",
    "employee_advance_refund": "Rückzahlung Vorschuss",
    "other_income": "Sonstige Einnahme",
    "interest_income": "Zinsen",
    "deposit": "Einzahlung",
    "owner_drawings": "Privatentnahme",
    "owner_contribution": "Einlage",
    "card_payment": "Zahlung Kreditkarte",
    "sales_without_invoices": "Verkauf ohne Rechnung",
    "sales_return": "Rückgabe",
    "base_currency_adjustment": "Währungsanpassung",
    "opening_balance": "Eröffnung",
    "bill": "Eingangsrechnung",
    "invoice": "Rechnung",
    "vendor_credit": "Lieferantengutschrift",
    "creditnote": "Gutschrift",
    "write_off": "Ausbuchung",
    "fixed_asset_depreciation": "Abschreibung",
    "fixed_asset_sale": "Anlagenverkauf",
    # seen in a picture only, cut off after "write"
    "fixed_asset_writeoff": "Ausbuchung",
    "fixed_asset_write_off": "Ausbuchung",
}


# how often something comes back: with a number in front, every 3 months
CYCLE = {"days": "Tage", "weeks": "Wochen", "months": "Monate", "years": "Jahre"}
# what the customer of a project pays for, and what its hours or its costs are held against
BILLING = {
    "fixed_cost_for_project": "Festpreis",
    "based_on_project_hours": "Stundensatz des Projekts",
    "based_on_task_hours": "Stundensatz je Aufgabe",
    "based_on_staff_hours": "Stundensatz je Mitarbeiter",
}
BUDGET = {
    "total_project_cost": "Betrag für das Projekt",
    "total_project_hours": "Stunden für das Projekt",
    "hours_per_task": "Stunden je Aufgabe",
    "hours_per_staff": "Stunden je Mitarbeiter",
}
# what an item is, and what it is there for
PRODUCT = {"goods": "Ware", "service": "Dienstleistung", "digital_service": "Digitale Dienstleistung"}
ITEM_USE = {"sales": "Verkauf", "purchases": "Einkauf", "sales_and_purchases": "Verkauf und Einkauf"}
# what an account of the chart is; the last three are not in the documentation of the API
ACCOUNT_TYPE = {
    "bank": "Bank",
    "cash": "Kasse",
    "credit_card": "Kreditkarte",
    "accounts_receivable": "Forderungen aus Lieferungen",
    "other_current_asset": "Sonstiges Umlaufvermögen",
    "fixed_asset": "Anlagevermögen",
    "other_asset": "Sonstiges Vermögen",
    "accounts_payable": "Verbindlichkeiten aus Lieferungen",
    "other_current_liability": "Kurzfristige Verbindlichkeit",
    "long_term_liability": "Langfristige Verbindlichkeit",
    "equity": "Eigenkapital",
    "income": "Ertrag",
    "other_income": "Sonstiger Ertrag",
    "cost_of_goods_sold": "Wareneinsatz",
    "expense": "Aufwand",
    "other_expense": "Sonstiger Aufwand",
    "stock": "Vorräte",
    "payment_clearing": "Zahlungsverrechnung",
    "other_liability": "Sonstige Verbindlichkeit",
}
# a compound tax is worked out on the price with the other taxes already on it
TAX = {"tax": "einfach", "compound_tax": "zusammengesetzt"}
# a trip of Zoho Expense and the parts of it; the last two are what Zoho's web page calls a hotel and a car
TRAVEL = {"domestic": "Inland", "international": "Ausland"}
LEG = {"flight": "Flug", "hotel": "Hotel", "car": "Auto", "train": "Zug", "bus": "Bus", "ferry": "Fähre"}
LEG_NAMES = {"none": "hotel", "by_road": "car"}
# how an asset is written down; the third and the fourth are for books in the USA and for the global edition
METHOD = {
    "straight_line": "linear",
    "declining_method": "degressiv",
    "200_declining_method": "degressiv, 200 %",
    "150_declining_method": "degressiv, 150 %",
}
PACE = {"monthly": "monatlich", "yearly": "jährlich"}
SPAN = {"months": "Monaten", "days": "Tagen"}
SHARE = {"prorata_basis": "zeitanteilig", "no_prorata": "nicht zeitanteilig"}
COURSE = {
    "acquisition": "Anschaffung",
    "depreciation": "Abschreibung",
    "sale": "Anlagenverkauf",  # "Verkauf" is the sales side of an item or a tax
    "write_off": "Ausbuchung",
}
WORDS = {
    "account": ACCOUNT_TYPE,
    "booking": BOOKING,
    "method": {**METHOD, "non_depreciable": "keine"},
    "pace": PACE,
    "share": SHARE,
    "span": SPAN,
    "course": COURSE,
    "cycle": CYCLE,
    "billing": BILLING,
    "budget": BUDGET,
    "product": PRODUCT,
    "travel": TRAVEL,
    "leg": {**LEG, **{name: LEG[leg] for name, leg in LEG_NAMES.items()}},
    "item_use": {**ITEM_USE, "inventory": "Lagerartikel"},
    "tax": {**TAX, "tax_group": "Steuergruppe"},
}


NUMBERS = ("amount", "whole", "rate", "number")  # kinds that stand right


def show(value, kind: str = "text") -> str:
    """One value as text for a cell or a field."""
    if kind == "amount":
        return show_amount(value) if value not in (None, "") else ""
    if kind in ("whole", "number"):  # an amount, or something counted: days, percent
        number = to_decimal(value)
        return show_amount(number.quantize(Decimal(1), ROUND_HALF_UP) + 0, 0) if number is not None else show(value)
    if kind == "rate":
        return show_rate(value) if value not in (None, "") else ""
    if kind == "date":
        return show_date(value)
    if kind == "days":
        return show_days(value) if isinstance(value, int) else ""
    if kind == "status":
        text = str(value or "")
        if language() != "en":
            return STATUS.get(text.lower(), text)
        return "written off" if text.lower() == "write_off" else text.lower().replace("_", " ")
    if kind in WORDS:
        text = str(value or "")
        # Zoho lists its kinds of bookings nowhere, an unknown one is at least readable
        return t(WORDS[kind].get(text.lower(), text.replace("_", " ") if kind == "booking" else text))
    if isinstance(value, bool):
        return t("ja") if value else t("nein")
    if value is None:
        return ""
    if isinstance(value, float):
        return show_rate(value) if value % 1 else show_amount(value, 0)
    if isinstance(value, (list, tuple)):
        return t("{} Einträge", len(value)) if value else ""
    if isinstance(value, dict):
        told = (v for k, v in value.items() if not str(k).endswith("_id"))  # an address has a number of its own
        return ", ".join(str(v) for v in told if v not in (None, "", [], {}))[:200]
    return " ".join(str(value).split())


_MAIL = re.compile(r"[^@\s<>,;\"']+@[^@\s<>,;\"']+\.[^@\s<>,;.\"']+")


def find_mails(text) -> tuple[str, ...]:
    """The mail addresses in a text, each once."""
    return tuple(dict.fromkeys(_MAIL.findall(str(text or ""))))


def parse_mails(text: str) -> tuple[str, ...]:
    """Typed mail addresses, separated by commas, semicolons or blanks."""
    parts = [part for part in re.split(r"[\s,;]+", text) if part]
    for part in parts:
        if not _MAIL.fullmatch(part):
            raise InputError(t("Keine gültige Mailadresse: {}", part))
    return tuple(dict.fromkeys(parts))


def show_days(days: int) -> str:
    """Days from today: negative ones have passed."""
    if not days:
        return t("heute")
    if days < 0:
        return t("seit 1 Tag") if days == -1 else t("seit {} Tagen", -days)
    return t("in 1 Tag") if days == 1 else t("in {} Tagen", days)


def days_until(day) -> int | None:
    try:
        return (date.fromisoformat(str(day)[:10]) - date.today()).days
    except ValueError:
        return None


def unpaid(record: dict) -> bool:
    """A bill or an invoice that still has to be paid."""
    return (to_decimal(record.get("balance")) or 0) > 0 and record.get("status") not in ("draft", "void", "paid")


def dated_ahead(record: dict) -> str:
    """Drafts may be entered months ahead, and the newest stands on top of the list: easily taken for another."""
    if (days_until(record.get("date")) or 0) <= 0:
        return ""
    return t("Datiert erst auf den {}: Ist wirklich dieser Beleg gemeint?", show_date(record["date"]))


def is_linked(row: dict) -> bool:
    """A booking with a line of the bank behind it."""
    return str(row.get("status") or "").lower() in ("matched", "categorized")


def is_void(record: dict) -> bool:
    return str(record.get("status") or "").lower() in (
        "void",
        "cancelled",
        "canceled",
        "cancel",
    )  # the last three: orders and assets


def totals(rows: list[dict], key: str) -> dict[str, Decimal]:
    """One sum per currency, void ones left out."""
    found: dict[str, Decimal] = {}
    for row in rows:
        if not is_void(row):
            code = row.get("currency_code") or ""
            found[code] = found.get(code, Decimal(0)) + (to_decimal(dig(row, key)) or 0)
    return found


def owed(record: dict) -> dict:
    """The record with what is really open: Zoho goes on naming the whole amount of a void one.

    If the advances of a report come to more than its expenses, Zoho calls the rest a negative reimbursement. It is
    what the person has to pay back, which Zoho names as well. It also goes on naming the rest of a report that is
    reimbursed.
    """
    if record.get("status") == "reimbursed" and record.get("amount_to_be_reimbursed"):
        record = {**record, "amount_to_be_reimbursed": 0}
    if (back := to_decimal(record.get("amount_to_be_refunded"))) is not None:
        rest = "amount_to_be_reimbursed" if back > 0 else "amount_to_be_refunded"
        record = {**record, rest: None}
    if is_void(record):
        gone = {"balance": 0, "advance_status": None}  # a void advance is not waiting for a report any more
        record = {**record, **{key: value for key, value in gone.items() if record.get(key)}}
    return record


def without_receipt(record: dict) -> bool:
    """A bill or an expense no file is attached to. Only rows of a list say so."""
    said = [record[name] for name in ("has_attachment", "expense_receipt_name", "attachment_name") if name in record]
    if not said:
        raise InputError(t("Zoho nennt in dieser Liste nicht, ob ein Beleg anhängt"))
    return not any(said) and record.get("status") != "void"


def dig(record: dict, path: str):
    """record["a"]["b"] for "a.b"; None if anything on the way is missing. "a|b" is a, or b if a is empty."""
    if "|" in path:
        return next((found for part in path.split("|") if (found := dig(record, part)) not in (None, "")), None)
    node = record
    for part in path.split("."):
        if not isinstance(node, dict):
            return None
        node = node.get(part)
    return node


# --- paths ---


def file_problem(text: str) -> str:
    return "" if Path(clean_path(text)).is_file() else t("Datei nicht gefunden")


def clean_path(text: str) -> str:
    """A path as Explorer copies it, in quotes; inside WSL the Windows drives are under /mnt."""
    text = text.strip().strip('"').strip("'")
    if not WINDOWS and (drive := re.match(r"([A-Za-z]):[\\/]", text)):
        text = f"/mnt/{drive[1].lower()}/" + text[3:].replace("\\", "/")
    return str(Path(text).expanduser())
