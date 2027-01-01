"""What becomes of a fixed asset once it is in use: its course, its sale and its write-off.

Zoho writes an asset down by itself. All that can be done about it is to start that, to end it with a sale or a
write-off, or to cancel the asset, see status_plan in forms.py.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal

from .api import ApiError, Request, ZohoClient
from .config import Company
from .forms import ZERO, FormField, FormSpec, need, preview_of, status_in, target_of
from .i18n import t
from .modules import IN_USE, MODULES
from .values import InputError, show, show_amount, show_date, to_decimal
from .writes import Plan

ASSETS = MODULES["fixedassets"]
REASON = FormField("reason", "Grund", required=True)
WRITE_OFF = FormSpec(
    "asset_write_off",
    "Ausbuchung",
    "fixedassets",
    (
        FormField("date", "Ausgebucht am", "date", True, default="today"),
        FormField("account", "Aufwand auf", "lookup", True, "cost_accounts", hint="nimmt den Buchwert auf"),
        REASON,
    ),
)
SALE = FormSpec(
    "asset_sale",
    "Verkauf",
    "fixedassets",
    (
        FormField("line", "Position", "choice", True, hint="auf der Rechnung des Verkaufs, F4 Auswahl"),
        FormField("account", "Gewinn oder Verlust auf", "lookup", True, "result_accounts"),
        REASON,
    ),
)


# --- what Zoho keeps in lists below an asset ---


def with_course(asset: dict, client: ZohoClient) -> tuple[dict, str]:
    """The asset with what it was worth when, and what it will be. Also what could not be loaded, or ""."""
    path, found, problem = f"fixedassets/{asset['fixed_asset_id']}", {}, ""
    status = asset.get("status")
    try:
        if status != "draft":
            found["asset_history"] = list(client.pages(f"{path}/history", "asset_history"))
        if status in ("draft", "active"):
            found["asset_forecast"] = by_year(client.get(f"{path}/forecast").get("data") or [])
    except ApiError as exc:
        if status != "draft":  # whether Zoho has a forecast for a draft is not documented
            problem = t("Der Verlauf ließ sich nicht laden: {}", exc)
    return {**asset, **found}, problem


def by_year(rows: list[dict]) -> list[dict]:
    """A forecast by the month can have more than a hundred rows."""
    years: dict[str, dict] = {}
    for row in sorted(rows, key=lambda r: str(r.get("valuation_date"))):
        year = str(row.get("valuation_date"))[:4]
        before = years.get(year, {}).get("depreciated_value", ZERO)
        years[year] = {
            "year": year,
            "depreciated_value": before + (to_decimal(row.get("depreciated_value")) or ZERO),
            "current_value": row.get("current_value"),
        }
    return list(years.values())


# --- the end of an asset ---


def about_asset(asset: dict) -> tuple[tuple[str, str], ...]:
    rows = (
        (t("Anlage"), ", ".join(str(asset[key]) for key in ("asset_number", "asset_name") if asset.get(key))),
        (t("Anlagenart"), asset.get("fixed_asset_type_name")),
        (t("Gekauft"), show_date(asset.get("asset_purchase_date"))),
        (t("Anschaffung"), show(asset.get("asset_cost"), "amount")),
        (t("Buchwert"), show(asset.get("current_asset_value"), "amount")),
        (t("Zuletzt abgeschrieben"), show_date(asset.get("last_depreciation_date"))),
    )
    return tuple((label, str(text)) for label, text in rows if text)


def in_use(asset: dict) -> None:
    """Refuse what Zoho does not document for this status."""
    status = asset.get("status")
    if status == "draft":
        raise InputError(t("Die Anlage ist noch ein Entwurf. Bitte zuerst mit F9 die Abschreibung starten"))
    if status not in IN_USE:
        raise InputError(t("Die Anlage ist {}, sie steht nicht mehr in den Büchern", show(status, "status")))


def _end_plan(
    asset: dict, company: Company, title: str, path: str, body: dict, facts: tuple, expect: dict, notes: tuple
) -> Plan:
    number = str(asset["fixed_asset_id"])
    return Plan(
        company.key,
        title,
        Request("POST", f"fixedassets/{number}/{path}", body=body),
        (*about_asset(asset), *facts),
        (),
        target_of(ASSETS),
        number,
        {"current_asset_value": ZERO, **expect},
        asset,
        notes=(
            *notes,
            t("Zurück geht es nur über Stornieren, und dabei löscht Zoho alle Abschreibungen der Anlage."),
        ),
    )


def write_off_plan(asset: dict, values: dict, company: Company) -> Plan:
    """The asset is gone or worthless. What it was still worth becomes an expense."""
    in_use(asset)
    need(WRITE_OFF, values, [])
    day, account = values["date"], values["account"]
    if day.isoformat() < str(asset.get("asset_purchase_date") or "")[:10]:
        raise InputError(t("Der Tag liegt vor dem Kauf ({})", show_date(asset["asset_purchase_date"])))
    notes = [
        t(
            "Die Abschreibungen bis zum {} bleiben. Was die Anlage dann noch wert ist, bucht Zoho als Aufwand auf {}.",
            show_date(day),
            account.label,
        )
    ]
    if (last := str(asset.get("last_depreciation_date") or "")[:10]) > day.isoformat():
        notes.append(t("Die Abschreibungen nach diesem Tag, zuletzt am {}, löscht Zoho.", show_date(last)))
    if day > date.today():
        notes.append(t("Der Tag liegt in der Zukunft. Was Zoho dann tut, ist nicht dokumentiert."))
    body = {"date": day.isoformat(), "expense_account_id": account.id, "reason": values["reason"]}
    return _end_plan(
        asset,
        company,
        t("Anlage ausbuchen"),
        "writeoff",
        body,
        preview_of(WRITE_OFF, values, []),
        {"status": status_in("write_off")},
        tuple(notes),
    )


def sold_lines(asset: dict, client: ZohoClient) -> list[dict]:
    """The lines of invoices that stand on the account of this asset, the newest first.

    The ledger of the account names the invoices. Those in draft are missing there, and a list of invoices would
    not say what its lines are booked on.
    """
    account = str(asset.get("asset_account_id") or "")
    since = {"date_start": str(asset["asset_purchase_date"])[:10]} if asset.get("asset_purchase_date") else {}
    rows = client.pages("chartofaccounts/transactions", "transactions", {"account_id": account, **since})
    numbers = {str(r["transaction_id"]): str(r.get("transaction_date")) for r in rows if _is_invoice(r)}
    found = []
    for number in sorted(numbers, key=numbers.__getitem__, reverse=True):
        invoice = client.get(f"invoices/{number}").get("invoice") or {}
        lines = [line for line in invoice.get("line_items") or [] if str(line.get("account_id")) == account]
        found += [{"invoice": invoice, "line": line} for line in lines]
    if not found:
        raise InputError(
            t(
                "Der Verkauf braucht eine Rechnung mit einer Position auf {}, und die gibt es noch nicht. Bitte in 1.1 "
                "erfassen und als versendet markieren oder per Mail senden",
                asset.get("asset_account_name") or t("dem Anlagekonto"),
            )
        )
    return found


def _is_invoice(row: dict) -> bool:
    return str(row.get("transaction_type") or "").lower() == "invoice" and bool(row.get("transaction_id"))


def _proceeds(sold: dict) -> Decimal:
    """What a line brings in, in the currency of the books."""
    rate = to_decimal(sold["invoice"].get("exchange_rate")) or Decimal(1)
    return (to_decimal(sold["line"].get("item_total")) or ZERO) * rate


def sold_title(sold: dict) -> str:
    invoice, line = sold["invoice"], sold["line"]
    words = (
        invoice.get("invoice_number"),
        show_date(invoice.get("date")),
        invoice.get("customer_name"),
        " ".join(str(line.get("name") or line.get("description") or "").split()),
        f"{show_amount(line.get('item_total'))} {invoice.get('currency_code') or ''}".strip(),
    )
    return ", ".join(str(word) for word in words if word)


def sale_form(lines: list[dict]) -> FormSpec:
    """The form with the lines of the invoices to choose from."""
    choices = tuple((str(sold["line"]["line_item_id"]), sold_title(sold)) for sold in lines)
    first, *rest = SALE.fields
    line = FormField(first.key, vars(first)["label"], first.kind, True, choices=choices, hint=vars(first)["hint"])
    return FormSpec(SALE.key, vars(SALE)["title"], SALE.module, (line, *rest))


def sale_plan(asset: dict, lines: list[dict], values: dict, company: Company) -> Plan:
    """The asset leaves the books with a line of an invoice. The day of the sale is that of the invoice."""
    in_use(asset)
    form = sale_form(lines)
    need(form, values, [])
    sold = next(one for one in lines if str(one["line"]["line_item_id"]) == values["line"])
    invoice, line, account = sold["invoice"], sold["line"], values["account"]
    brought, worth = _proceeds(sold), to_decimal(asset.get("current_asset_value")) or ZERO
    gain = brought - worth
    notes = [
        t(
            "Als Tag des Verkaufs nimmt Zoho das Datum der Rechnung, {}. Bis dahin schreibt es die Anlage noch ab, "
            "deshalb kann das Ergebnis etwas anders ausfallen.",
            show_date(invoice.get("date")),
        ),
        t("Die Rechnung lässt sich danach in Zoho nicht mehr ändern. Bitte vorher prüfen, ob alles darauf stimmt."),
    ]
    if (many := to_decimal(asset.get("current_quantity"))) and many > 1:
        notes.append(
            t(
                "Die Anlage steht für {} Stück. Ob Zoho nur einen Teil davon verkaufen kann, ist nicht dokumentiert.",
                show(many),
            )
        )
    return _end_plan(
        asset,
        company,
        t("Anlage verkaufen"),
        "sell",
        {
            "expense_account_id": account.id,
            "invoice_id": str(invoice["invoice_id"]),
            "line_item_id": str(line["line_item_id"]),
            "reason": values["reason"],
        },
        (
            *preview_of(form, values, []),
            (t("Erlös"), show_amount(brought)),
            (t("Gewinn, etwa") if gain >= 0 else t("Verlust, etwa"), show_amount(abs(gain))),
        ),
        {"status": status_in("sold"), "associated_transactions": _names(invoice)},
        tuple(notes),
    )


def _names(invoice: dict) -> Callable[[object], str]:
    """For the read-back: the asset says which invoice it went with, if Zoho names them at all."""

    def named(found) -> str:
        if not isinstance(found, list) or any(
            str(r.get("transaction_id")) == str(invoice["invoice_id"]) for r in found
        ):
            return ""
        return t("{} fehlt", invoice.get("invoice_number"))

    return named
