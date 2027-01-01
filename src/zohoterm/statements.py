"""The statement of the bank: read from a file, imported into Zoho and taken back.

Zoho wants the lines and not the file, so the file is read here. Banks agree on nothing but the comma: the
separator, the titles, the order of day and month and the decimal sign are worked out from the whole column, and
the person sees and corrects the result before anything is sent.
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from .api import ApiError, Request, ZohoClient
from .bank import BOOKED, EXCLUDED, OPEN, SPAN, ZERO, is_open, rows_with, signed
from .config import Company
from .i18n import t
from .masters import fold, label_words
from .values import InputError, clean_path, is_linked, show_amount, show_date, to_decimal
from .writes import Plan, Trace, Traced

LARGEST = 5_000_000  # bytes, no statement is longer
SEPARATORS = ";\t,|"
TEXT = 100  # characters that Zoho keeps of a text
NEAR = 5  # days between a line and the booking behind it that still pass for the same

# what a column can hold, in the order in which it is asked for
FIELDS = {
    "date": "Datum",
    "amount": "Betrag",
    "way": "Soll/Haben",
    "in": "Eingang",
    "out": "Ausgang",
    "payee": "Kontakt",
    "description": "Beschreibung",
    "reference_number": "Referenz",
}
# how banks call them, the best one first; a title may say more than that
TITLES = {
    "date": (
        "buchungstag",
        "buchungsdatum",
        "transaction date",
        "trans date",
        "txn date",
        "posting date",
        "booking date",
        "date",
        "datum",
        "buchung",
        "valuta",
        "wertstellung",
    ),
    "in": (
        "eingang",
        "haben",
        "gutschrift",
        "einzahlung",
        "deposits",
        "deposit",
        "money in",
        "paid in",
        "credits",
        "credit",
    ),
    "out": (
        "ausgang",
        "soll",
        "lastschrift",
        "auszahlung",
        "withdrawals",
        "withdrawal",
        "money out",
        "paid out",
        "debits",
        "debit",
    ),
    "amount": ("betrag", "umsatz", "amount"),
    "way": ("soll haben", "debit credit", "credit debit", "dr cr", "cr dr", "s h", "type", "art"),
    "payee": (
        "payee",
        "zahlungsempfanger",
        "empfanger",
        "zahlungspflichtiger",
        "auftraggeber",
        "beguenstigter",
        "begunstigter",
        "counterparty",
        "beneficiary",
        "merchant",
        "name",
    ),
    "description": (
        "description",
        "verwendungszweck",
        "beschreibung",
        "narration",
        "narrative",
        "particulars",
        "details",
        "memo",
        "remarks",
        "buchungstext",
        "text",
    ),
    "reference_number": (
        "reference number",
        "reference",
        "referenz",
        "kundenreferenz",
        "ref",
        "cheque",
        "check",
        "transaction id",
    ),
}
STATES = ("offen", "ausgeschlossen", "verbucht")  # of a line that Zoho has already
INCOMING = {"h", "haben", "c", "cr", "credit", "gutschrift", "deposit", "in"}
OUTGOING = {"s", "soll", "d", "dr", "debit", "belastung", "lastschrift", "withdrawal", "out"}
MONTHS = {
    name: number
    for number, names in enumerate(
        ("jan", "feb", "mar mrz mae", "apr", "may mai", "jun", "jul", "aug", "sep", "oct okt", "nov", "dec dez"), 1
    )
    for name in names.split()
}


# --- the file ----------------------------------------------------------------------


@dataclass(frozen=True)
class Sheet:
    """The file as rows of cells, all equally wide."""

    name: str
    head: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class Columns:
    """Which column holds what, by their places. Either the amount with its sign, or one column for each way."""

    places: tuple[tuple[str, int], ...] = ()
    turned: bool = False  # a card may report what was spent without a sign

    def __getitem__(self, name: str) -> int | None:
        return dict(self.places).get(name)

    @property
    def missing(self) -> str:
        if self["date"] is None:
            return t("Welche Spalte enthält das Datum?")
        if all(self[name] is None for name in ("amount", "in", "out")):
            return t("Welche Spalte enthält den Betrag, oder welche Eingang und Ausgang?")
        if self["amount"] is not None and not (self["in"] is None and self["out"] is None):
            return t("Entweder Betrag oder Eingang und Ausgang, nicht beides")
        return ""


@dataclass(frozen=True)
class Found:
    """What the file says with these columns."""

    lines: tuple[dict, ...]
    skipped: tuple[str, ...] = ()  # rows without a day or an amount, such as a total
    unsure: bool = False  # whether day and month could stand the other way round


def read_file(path: str) -> Sheet:
    file = Path(clean_path(path))
    if file.suffix.lower() in (".xls", ".xlsx", ".pdf", ".zip"):
        raise InputError(t("{} lässt sich nicht lesen. Bitte bei der Bank als CSV laden", file.name))
    if file.stat().st_size > LARGEST:
        raise InputError(t("{} ist zu groß für einen Kontoauszug", file.name))
    text = _decode(file.read_bytes())
    if "\0" in text:
        raise InputError(t("{} lässt sich nicht lesen. Bitte bei der Bank als CSV laden", file.name))
    sheet = max((_cut(file.name, text, sep) for sep in SEPARATORS), key=_worth)
    if not sheet.rows or len(sheet.rows[0]) < 2:
        raise InputError(t("In {} stehen keine Umsätze. Bitte bei der Bank als CSV laden", file.name))
    return sheet


def _decode(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _cut(name: str, text: str, separator: str) -> Sheet:
    try:
        rows = [[" ".join(c.split()) for c in row] for row in csv.reader(io.StringIO(text), delimiter=separator)]
    except csv.Error:
        return Sheet(name, (), ())
    rows = [row for row in rows if any(row)]
    wide = max(map(len, rows), default=0)
    filled = [tuple(row + [""] * (wide - len(row))) for row in rows]
    # some banks put the account and the period above the titles
    top = next((n for n, row in enumerate(filled[:60]) if not guess(Sheet(name, row, ())).missing), None)
    if top is None:
        return Sheet(name, (), tuple(filled))
    return Sheet(name, filled[top], tuple(row for row in filled[top + 1 :] if row != filled[top]))


def _worth(sheet: Sheet) -> tuple:
    """With the right separator there are titles, or at least more than one column in most rows."""
    return bool(sheet.head), sum(sum(map(bool, row)) > 2 for row in sheet.rows)


def _named(title: str, name: str) -> int:
    """How well a title fits a name: 2 is the same, 1 contains it."""
    words, wanted = " ".join(label_words(title)), name
    return 2 if words == wanted else 1 if f" {wanted} " in f" {words} " else 0


def guess(sheet: Sheet) -> Columns:
    """The columns as their titles name them."""
    places: dict[str, int] = {}

    def find(field: str) -> int | None:
        for fit in (2, 1):
            for name in TITLES[field]:
                for place, title in enumerate(sheet.head):
                    if place not in places.values() and _named(title, name) == fit:
                        return place
        return None

    def take(*fields: str) -> bool:
        found = False
        for field in fields:
            place = find(field)
            if place is not None and (field != "way" or _says_way(sheet, place)):
                places[field], found = place, True
        return found

    take("date", "way")  # the second one now, or a title such as Debit/Credit would pass for an amount
    take("in", "out")
    if not {"in", "out"} <= set(places):  # one of them alone is no way to say what an amount does
        alone = {name: places.pop(name) for name in ("in", "out") if name in places}
        if not take("amount"):
            places.update(alone)
    if "amount" not in places:
        places.pop("way", None)
    take("payee", "description", "reference_number")
    return Columns(tuple(places.items()))


def _says_way(sheet: Sheet, place: int) -> bool:
    said = {fold(row[place]).strip(". ") for row in sheet.rows} - {""}
    if not sheet.rows:  # only the titles are being looked at
        return _named(sheet.head[place], "type") + _named(sheet.head[place], "art") == 0
    return bool(said) and said <= {*INCOMING, *OUTGOING, "+", "-"}


def title_of(sheet: Sheet, place: int) -> str:
    """A column as it is offered to choose from: its title, or what stands in it."""
    if sheet.head and sheet.head[place]:
        return sheet.head[place]
    example = next((row[place] for row in sheet.rows if row[place]), "")
    return t("Spalte {} ({})", place + 1, example[:30]) if example else t("Spalte {}", place + 1)


# --- what the cells say --------------------------------------------------------------

_TIME = r"(?:[ T,]+\d{1,2}:\d{2}.*)?"
_ISO = re.compile(rf"(\d{{4}})[-/.]?(\d{{2}})[-/.]?(\d{{2}}){_TIME}")
_PLAIN = re.compile(rf"(\d{{1,2}})([./-])(\d{{1,2}})[./-](\d{{4}}|\d{{2}}){_TIME}")
_NAMED = re.compile(rf"(\d{{1,2}})[ .-]*([a-z]{{3,9}})[ .,-]*(\d{{4}}|\d{{2}}){_TIME}")
_FIRST = re.compile(rf"([a-z]{{3,9}})[ .-]*(\d{{1,2}})[ ,-]+(\d{{4}}){_TIME}")


def _day(cell: str, month_first: bool = False) -> date | None:
    text = fold(cell).strip()
    try:
        if m := _ISO.fullmatch(text.upper()):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := _PLAIN.fullmatch(text.upper()):
            day, month = (int(m[3]), int(m[1])) if month_first and m[2] != "." else (int(m[1]), int(m[3]))
            return date(_year(m[4]), month, day)
        if m := _NAMED.fullmatch(text):
            return date(_year(m[3]), MONTHS[m[2][:3]], int(m[1]))
        if m := _FIRST.fullmatch(text):
            return date(_year(m[3]), MONTHS[m[1][:3]], int(m[2]))
    except (ValueError, KeyError):
        pass
    return None


def _year(text: str) -> int:
    return int(text) + (2000 if len(text) == 2 else 0)


def _month_first(cells: list[str]) -> tuple[bool, bool]:
    """Whether the month stands first in a column of days, and whether that is certain."""
    pairs = [(int(m[1]), int(m[3])) for cell in cells if (m := _PLAIN.fullmatch(cell.strip())) and m[2] != "."]
    if not pairs or any(first > 12 for first, _ in pairs):
        return False, True
    if any(second > 12 for _, second in pairs):
        return True, True

    def stretch(month_first: bool) -> timedelta:
        days = [day for cell in cells if (day := _day(cell, month_first))]
        return max(days) - min(days)

    # a statement covers some weeks: read the wrong way round it seems to cover many months
    return stretch(True) < stretch(False), False


_AMOUNT = re.compile(r"[^\d(+-]*(\()?[^\d+-]*([+-])?[^\d]*?([.,]?\d[\d.,' ]*)(-)?\)?\s*([^\d]*)")


def _figures(cell: str) -> tuple[bool | None, str] | None:
    """Sign and digits of an amount: 1,200.50 CR, (1.200,50) or TZS -1200. None stands for no sign at all."""
    text = cell.replace("\u2212", "-").replace("\u00a0", " ").replace("\u202f", " ").strip()
    text = re.sub(r"^([+-]?)([.,]\d)", r"\g<1>0\2", text)
    if len(text) > 40 or not (m := _AMOUNT.fullmatch(text)):
        return None
    word = fold(m[5]).strip(". )")
    minus = m[1] or m[2] == "-" or m[4] or word in OUTGOING
    plus = m[2] == "+" or word in INCOMING
    return (False if minus else True if plus else None), re.sub(r"[' ]", "", m[3])


def _decimal_sign(numbers: list[str]) -> str:
    """The decimal sign of a whole column: the one with which every number makes sense."""
    for places in (r"\d{0,2}", r"\d+"):
        for sign, group in ((".", ","), (",", ".")):
            shape = re.compile(rf"\d{{1,3}}(\{group}\d{{3}})+(\{sign}{places})?|\d+(\{sign}{places})?|\{sign}{places}")
            if all(map(shape.fullmatch, numbers)):
                return sign
    raise InputError(t("Die Beträge der Spalte lassen sich nicht lesen, zum Beispiel {}", numbers[0]))


def read_lines(sheet: Sheet, columns: Columns) -> Found:
    """The movements of the file. Money that comes in is positive."""
    if columns.missing:
        raise InputError(columns.missing)
    month_first, sure = _month_first([row[columns["date"]] for row in sheet.rows])
    named = [name for name in ("amount", "in", "out") if columns[name] is not None]
    kept, skipped = [], []
    for row in sheet.rows:
        day = _day(row[columns["date"]], month_first)
        cells = {name: row[columns[name]] for name in named if row[columns[name]].strip(" -.")}
        if day and cells:
            read = {name: _figures(cell) for name, cell in cells.items()}
            if wrong := next((cells[name] for name, found in read.items() if found is None), None):
                raise InputError(t("Kein Betrag am {}: {}", show_date(day.isoformat()), wrong))
            kept.append((day, row, read))
        else:
            skipped.append(", ".join(filter(None, row))[:80])
    if not kept:
        raise InputError(t("In der Datei steht mit diesen Spalten kein Umsatz"))
    sign = _decimal_sign([digits for _, _, read in kept for _, digits in read.values()])
    group = "," if sign == "." else "."
    lines = []
    for day, row, read in kept:
        amount = ZERO
        for name, (plus, digits) in read.items():
            value = Decimal(digits.replace(group, "").replace(sign, ".").strip(".") or 0)
            if name == "amount":
                amount += _directed(row, columns, value, plus)
            else:  # a column of its own says the way, whatever sign the bank puts on top
                amount += value if name == "in" else -value
        if not amount:
            skipped.append(", ".join(filter(None, row))[:80])
            continue
        texts = {
            name: clean(row[columns[name]]) if columns[name] is not None else ""
            for name in ("payee", "description", "reference_number")
        }
        lines.append({"date": day.isoformat(), "amount": -amount if columns.turned else amount, **texts})
    if not lines:
        raise InputError(t("In der Datei steht mit diesen Spalten kein Umsatz"))
    return Found(tuple(lines), tuple(skipped), not sure)


def _directed(row: tuple[str, ...], columns: Columns, value: Decimal, plus: bool | None) -> Decimal:
    if columns["way"] is None:
        return -value if plus is False else value
    said = fold(row[columns["way"]]).strip(". ")
    if said in INCOMING or said == "+":
        return value
    if said in OUTGOING or said == "-":
        return -value
    raise InputError(t("Soll oder Haben? In der Spalte steht {}", row[columns["way"]] or t("nichts")))


def clean(text: str) -> str:
    """A text as Zoho takes it. The real one refuses long ones with > / or & in them, so only plain signs go."""
    for sign, plain in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")):
        text = text.replace(sign, plain)
    text = re.sub(r"[/_\\–—]", "-", text)
    plain = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    return " ".join(re.sub(r"[^A-Za-z0-9 .,:\-]", " ", plain).split())[:TEXT].strip()


# --- what Zoho has already --------------------------------------------------------------


@dataclass(frozen=True)
class Known:
    """A line of the bank in Zoho. Of a booked one Zoho lists only the bookings behind it."""

    number: str
    day: str
    amount: Decimal
    state: str = STATES[0]


def known_lines(client: ZohoClient, account_id: str, since: str) -> list[Known]:
    """The lines Zoho has of an account, as far as they can matter for days from `since` on."""
    waiting = [r for r in rows_with(client, account_id, OPEN) if is_open(r)]
    numbers = {str(r["transaction_id"]) for r in waiting}
    # Zoho calls the excluded ones uncategorized as well
    excluded = [
        r
        for r in rows_with(client, account_id, EXCLUDED)
        if str(r["transaction_id"]) not in numbers and str(r.get("status")).lower() in ("excluded", "uncategorized")
    ]
    found = [
        Known(str(r["transaction_id"]), str(r["date"])[:10], signed(r), state)
        for rows, state in zip((waiting, excluded), STATES, strict=False)
        for r in rows
    ]
    first = (date.fromisoformat(since) - SPAN).isoformat()
    behind: dict[str, Known] = {}
    for row in rows_with(client, account_id, BOOKED):
        if str(row["date"])[:10] < first:
            break
        if is_linked(row) and (number := str(row.get("imported_transaction_id") or "")):
            before = behind.get(number, Known(number, str(row["date"])[:10], ZERO, STATES[2]))
            behind[number] = replace(before, amount=before.amount + signed(row))
    return found + list(behind.values())


def compare(lines: Iterable[dict], known: Iterable[Known]) -> list[Known | None]:
    """The line in Zoho that each line of the file is, or None. No line of Zoho counts twice."""
    free, lines = list(known), list(lines)
    out: list[Known | None] = [None] * len(lines)
    for near in (0, NEAR):  # a booking may have another day than its line
        for place, line in enumerate(lines):
            if out[place] is not None:
                continue
            day = date.fromisoformat(line["date"])
            fits = [
                (abs((date.fromisoformat(one.day) - day).days), n)
                for n, one in enumerate(free)
                if one.amount == line["amount"] and (one.state == STATES[2] or one.day == line["date"])
            ]
            if fits and min(fits)[0] <= near:
                out[place] = free.pop(min(fits)[1])
    return out


# --- import and take back ----------------------------------------------------------------


def sides(lines: Iterable[dict]) -> tuple[list[Decimal], list[Decimal]]:
    amounts = [line["amount"] for line in lines]
    return [a for a in amounts if a > 0], [a for a in amounts if a < 0]


def _money(value: Decimal, account: dict) -> str:
    return f"{show_amount(value)} {account.get('currency_code') or ''}".strip()


def import_plan(
    account: dict, lines: list[dict], known: list[Known], file: str, company: Company, notes: tuple[str, ...] = ()
) -> Plan:
    """All marked lines with one request. Zoho answers with a message only, so its lists tell what has arrived."""
    if not lines:
        raise InputError(t("Es ist kein Umsatz markiert"))
    account_id, before = str(account["account_id"]), {one.number for one in known}
    lines = sorted(lines, key=lambda line: line["date"])
    start, end = lines[0]["date"], lines[-1]["date"]
    if end > date.today().isoformat():
        notes += (t("Achtung: Mindestens ein Umsatz liegt in der Zukunft, am {}.", show_date(end)),)

    def fresh(client: ZohoClient) -> list[Known]:
        return [one for one in known_lines(client, account_id, start) if one.number not in before]

    def ready(client: ZohoClient) -> str:
        there = sum(one is not None for one in compare(lines, fresh(client)))
        return t("{} dieser Umsätze stehen inzwischen in Zoho. Bitte neu laden.", there) if there else ""

    def look(client: ZohoClient) -> Traced:
        new = fresh(client)
        missing = sum(one is None for one in compare(lines, new))
        if not missing:
            return Traced(True, t("Bankumsätze stehen in Zoho: {}", len(lines)))
        turned = [{**line, "amount": -line["amount"]} for line in lines]
        if None not in compare(turned, new):
            return Traced(False, t("Zoho hat Eingang und Ausgang vertauscht. Bitte den Kontoauszug zurücknehmen"))
        return Traced(False, t("In Zoho fehlen Bankumsätze: {} von {}", missing, len(lines)))

    incoming, outgoing = sides(lines)
    body = {
        "account_id": account_id,
        "start_date": start,
        "end_date": end,
        "transactions": [
            {
                "date": line["date"],
                # as the bank says it: a credit is money that comes in, which Zoho then lists as a debit
                "debit_or_credit": "credit" if line["amount"] > 0 else "debit",
                "amount": float(abs(line["amount"])),
                **{key: line[key] for key in ("payee", "description", "reference_number") if line[key]},
            }
            for line in lines
        ],
    }
    return Plan(
        company.key,
        t("Kontoauszug einlesen"),
        Request("POST", "bankstatements", body=body),
        (
            (t("Bankkonto"), str(account.get("account_name") or "")),
            (t("Datei"), file),
            (t("Zeitraum"), t("{} bis {}", show_date(start), show_date(end))),
            (t("Eingänge"), f"{len(incoming)}, {_money(sum(incoming, ZERO), account)}"),
            (t("Ausgänge"), f"{len(outgoing)}, {_money(-sum(outgoing, ZERO), account)}"),
        ),
        (
            tuple(t(name) for name in ("Datum", "Kontakt", "Beschreibung", "Referenz", "Eingang", "Ausgang")),
            *(
                (
                    show_date(line["date"]),
                    line["payee"],
                    line["description"],
                    line["reference_number"],
                    *((show_amount(line["amount"]), "") if line["amount"] > 0 else ("", show_amount(-line["amount"]))),
                )
                for line in lines
            ),
        ),
        notes=notes,
        trace=Trace(ready, look),
    )


def last_import(client: ZohoClient, account_id: str) -> dict | None:
    """The statement that was imported last. Documented as a list, the real one sends it alone."""
    try:
        found = client.get(f"bankaccounts/{account_id}/statement/lastimported").get("statement")
    except ApiError as exc:
        if exc.status in (400, 404):  # there is none
            return None
        raise
    if isinstance(found, list):
        found = found[0] if found else None
    return found if found and found.get("statement_id") else None


def undo_import_plan(account: dict, client: ZohoClient, company: Company) -> Plan:
    account_id, name = str(account["account_id"]), str(account.get("account_name") or "")
    last = last_import(client, account_id)
    if last is None:
        raise InputError(t("Zu {} ist in Zoho kein Kontoauszug eingelesen", name))
    number, lines = str(last["statement_id"]), last.get("transactions") or []
    waiting = {str(r["transaction_id"]): r for r in rows_with(client, account_id, OPEN) if is_open(r)}
    gone = sum(str(line.get("transaction_id")) not in waiting for line in lines)
    # Zoho leaves the description out here, only the open lines have it
    lines = [{**waiting.get(str(line.get("transaction_id")), {}), **line} for line in lines]
    notes = [t("Zoho löscht die eingelesenen Bankumsätze, ohne Weg zurück. Die Datei der Bank bleibt.")]
    if gone:
        text = t(
            "Achtung: {} von {} sind nicht mehr offen. Was Zoho mit ihren Buchungen macht, ist nicht dokumentiert. "
            "Besser vorher in 3.2 die Zuordnung lösen.",
            gone,
            len(lines),
        )
        notes.append(text)

    def current(client: ZohoClient) -> bool:
        now = last_import(client, account_id)
        return now is not None and str(now["statement_id"]) == number

    def ready(client: ZohoClient) -> str:
        return "" if current(client) else t("Inzwischen ist ein anderer Kontoauszug der letzte. Bitte neu laden.")

    def look(client: ZohoClient) -> Traced:
        if current(client):
            return Traced(False, t("Der Kontoauszug steht noch in Zoho"))
        return Traced(True, t("Kontoauszug ist zurückgenommen"))

    return Plan(
        company.key,
        t("Kontoauszug zurücknehmen"),
        Request("DELETE", f"bankaccounts/{account_id}/statement/{number}"),
        (
            (t("Bankkonto"), name),
            (t("Zeitraum"), t("{} bis {}", show_date(last.get("from_date")), show_date(last.get("to_date")))),
            (t("Bankumsätze"), str(len(lines))),
        ),
        (
            tuple(t(name) for name in ("Datum", "Kontakt", "Beschreibung", "Referenz", "Betrag")),
            *(
                (
                    show_date(line.get("date")),
                    *(str(line.get(key) or "") for key in ("payee", "description", "reference_number")),
                    show_amount(to_decimal(line.get("amount"))),
                )
                for line in lines
            ),
        ),
        record_id=number,
        before=last,
        notes=tuple(notes),
        deletes=True,
        trace=Trace(ready, look),
    )
