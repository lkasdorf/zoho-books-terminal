"""The exchange rates of a currency: each counts from its day on, until the next one.

They have paths of their own below the currency. Zoho does not name the record it has made of a new rate, so the
list of the rates is what tells whether something was booked.
"""

from __future__ import annotations

from datetime import date
from decimal import Context, Decimal

from .api import Request, ZohoClient
from .config import Company
from .forms import FormField, FormSpec, _num, need, what_changed
from .i18n import t
from .modules import MODULES
from .values import InputError, show, show_amount, show_date, to_decimal
from .writes import Plan, Trace, Traced

CURRENCIES = MODULES["currencies"]
ONE_RATE = FormSpec(
    "currency_rate",
    "Kurs",
    "currencies",
    (
        FormField("effective_date", "Gültig ab", "date", True, default="today"),
        FormField("rate", "Kurs", "rate", True, hint="was eine Einheit in der Basiswährung kostet"),
    ),
)
FAR = Decimal("0.1")  # a rate that differs more from the one before it is worth a word
DIGITS = Context(prec=10)  # so that 1/2590 can be typed


def path_of(currency: dict) -> str:
    return f"{CURRENCIES.path}/{currency['currency_id']}/exchangerates"


def rates_of(client: ZohoClient, currency: dict) -> list[dict]:
    """The newest first."""
    rows = list(client.pages(path_of(currency), "exchange_rates"))
    return sorted(rows, key=day_of, reverse=True)


def day_of(row: dict) -> str:
    return str(row.get("effective_date") or "")[:10]


def in_force(rows: list[dict], day: date) -> dict | None:
    """The rate that counts on this day."""
    return next((row for row in rows if day_of(row) <= day.isoformat()), None)


def with_rates(client: ZohoClient, currency: dict) -> dict:
    """The currency with its rates. Its own record names neither them nor the one that counts today."""
    if currency.get("is_base_currency"):
        return {**currency, "rates": []}
    rows = rates_of(client, currency)
    now = in_force(rows, date.today()) or {}
    # as the list of currencies calls them, which may be older than the rates
    return {**currency, "exchange_rate": now.get("rate"), "effective_date": now.get("effective_date"), "rates": rows}


def exact(rate) -> str:
    """A rate with all of its decimals: for a small currency the first six are not enough."""
    number = to_decimal(rate)
    if number is None:
        return str(rate or "")
    return show_amount(number, min(max(-number.normalize().as_tuple().exponent, 2), 16))


def worth(currency: dict, rate, base: str) -> str:
    """1 USD = 2.500,00 TZS"""
    return t("1 {} = {} {}", currency.get("currency_code") or "", exact(rate), base)


def rate_line(currency: dict, row: dict, base: str) -> str:
    return t("{} ab {}", worth(currency, row.get("rate"), base), show_date(day_of(row)))


def about(currency: dict, base: str) -> str:
    """The currency and its rate of today, above the fields."""
    name = name_of(currency)
    now = in_force(currency.get("rates") or [], date.today())
    return f"{name}, {rate_line(currency, now, base)}" if now else t("{}, noch ohne Kurs", name)


def name_of(currency: dict) -> str:
    # Zoho puts the code in front of the name by itself
    code, name = show(currency.get("currency_code")), show(currency.get("currency_name"))
    return name if name.startswith(code) else f"{code} {name}".strip()


def can_have_rates(currency: dict) -> None:
    if currency.get("is_base_currency"):
        raise InputError(t("{} ist die Basiswährung und hat keinen Kurs", currency.get("currency_code")))


def _same(row: dict, rate: Decimal) -> bool:
    have = to_decimal(row.get("rate"))
    return have is not None and abs(have - rate) <= rate / 100000  # Zoho may round it


def _number_of(row: dict) -> str:
    return str(row.get("exchange_rate_id") or "")


def _untouched(currency: dict, old: dict, now: list[dict]) -> str:
    """What speaks against a change of this rate: somebody else may have been faster."""
    row = next((r for r in now if _number_of(r) == _number_of(old)), None)
    if row is None or any(row.get(key) != old.get(key) for key in ("effective_date", "rate")):
        return t("Der Kurs wurde in Zoho inzwischen geändert. Bitte neu laden.")
    return ""


def rate_plan(currency: dict, values: dict, base: str, company: Company, old: dict | None = None) -> Plan:
    """A new rate, or the change of `old`. `currency` brings its rates, see with_rates."""
    can_have_rates(currency)
    need(ONE_RATE, values, [])
    day, rate = values["effective_date"], DIGITS.plus(values["rate"])
    if rate <= 0:
        raise InputError(t("{} muss größer als 0 sein", t("Kurs")))
    others = [r for r in currency.get("rates") or [] if old is None or _number_of(r) != _number_of(old)]

    def taken(rows: list[dict]) -> dict | None:
        return next((r for r in rows if day_of(r) == day.isoformat()), None)

    if there := taken(others):
        raise InputError(
            t("Für den {} steht schon der Kurs {}. Ändern geht mit F9", show_date(day), exact(there.get("rate")))
        )
    before, later = in_force(others, day), [r for r in others if day_of(r) > day.isoformat()]
    notes = [
        t("Belege, die schon gebucht sind, behalten ihren Kurs."),
        t(
            "Holt Zoho die Kurse für diese Firma selbst, sind eigene laut Zoho nicht vorgesehen. Umstellen lässt "
            "sich das nur in Zoho bei den Währungen."
        ),
    ]
    if before and (known := to_decimal(before.get("rate"))) and abs(rate / known - 1) > FAR:
        code = currency.get("currency_code")
        notes.insert(
            0,
            t(
                "Achtung: Der Kurs liegt weit neben dem davor ({}). Gefragt ist, was 1 {} in {} kostet.",
                exact(known),
                code,
                base,
            ),
        )
    if later:
        notes.append(t("Der Kurs gilt nur, bis am {} der nächste beginnt.", show_date(day_of(later[-1]))))

    def ready(client: ZohoClient) -> str:
        now = rates_of(client, currency)
        if old and (problem := _untouched(currency, old, now)):
            return problem
        if taken([r for r in now if old is None or _number_of(r) != _number_of(old)]):
            return t("Für den {} steht in Zoho inzwischen ein Kurs. Bitte neu laden.", show_date(day))
        return ""

    def look(client: ZohoClient) -> Traced:
        row = taken(rates_of(client, currency))
        if row is None:
            return Traced(False, t("In Zoho steht für den {} kein Kurs", show_date(day)))
        if not _same(row, rate):
            return Traced(False, t("{}: {} erwartet, {} gefunden", t("Kurs"), exact(rate), exact(row.get("rate"))))
        return Traced(True, t("zurückgelesen, stimmt überein"))

    path = path_of(currency)
    changed = what_changed(ONE_RATE, rate_values(old), values) if old else []
    return Plan(
        company.key,
        t("{} ändern", ONE_RATE.title) if old else t("{} anlegen", ONE_RATE.title),
        Request(
            "PUT" if old else "POST",
            f"{path}/{_number_of(old)}" if old else path,
            body={"effective_date": day.isoformat(), "rate": _num(rate)},
        ),
        (
            (t("Währung"), name_of(currency)),
            (t("Gültig ab"), show_date(day)),
            (t("Kurs"), worth(currency, rate, base)),
            *(((t("Kurs davor"), rate_line(currency, before, base)),) if before else ()),
            *changed,
        ),
        before=old,
        notes=tuple(notes),
        trace=Trace(ready, look),
    )


def rate_undo_plan(currency: dict, old: dict, base: str, company: Company) -> Plan:
    """Delete a rate. The one before it counts again."""
    others = [r for r in currency.get("rates") or [] if _number_of(r) != _number_of(old)]
    before = in_force(others, date.fromisoformat(day_of(old)))
    notes = [
        t("Löschen lässt sich in Zoho nicht zurücknehmen. Der Datensatz bleibt im Protokoll."),
        t("Belege, die schon gebucht sind, behalten ihren Kurs."),
    ]
    if not before:
        notes.append(t("Davor gibt es keinen Kurs für {}.", currency.get("currency_code")))

    def look(client: ZohoClient) -> Traced:
        if any(_number_of(r) == _number_of(old) for r in rates_of(client, currency)):
            return Traced(False, t("in Zoho noch vorhanden"))
        return Traced(True, t("gelöscht, in Zoho nicht mehr vorhanden"))

    return Plan(
        company.key,
        t("{} löschen", ONE_RATE.title),
        Request("DELETE", f"{path_of(currency)}/{_number_of(old)}"),
        (
            (t("Währung"), name_of(currency)),
            (t("Gültig ab"), show_date(day_of(old))),
            (t("Kurs"), worth(currency, old.get("rate"), base)),
            *(((t("Danach gilt wieder"), rate_line(currency, before, base)),) if before else ()),
        ),
        before=old,
        notes=tuple(notes),
        deletes=True,
        trace=Trace(lambda client: _untouched(currency, old, rates_of(client, currency)), look),
    )


def rate_values(old: dict) -> dict:
    return {"effective_date": date.fromisoformat(day_of(old)), "rate": to_decimal(old.get("rate"))}
