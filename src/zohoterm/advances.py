"""Advances of Zoho Expense: handed in, decided, given back, and set off against a report.

Zoho's documentation shows how an advance leaves a report, but not how it gets into one. That request is the one
Zoho's own web page sends. Both answer with a success even if Zoho refuses, so the report has to show the result.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from .config import Company
from .expense_reports import about, advanced, approved_by, moved_already, rows_of, step, who_decides
from .forms import FormField, FormSpec, in_hand, need, preview_of, short, status_in, worth, write_field
from .i18n import t
from .masters import IN_A_REPORT, OPEN_REPORTS, Masters, advance_label
from .modules import MODULES
from .values import InputError, show, show_amount, show_date, to_decimal
from .writes import Plan

ADVANCES = MODULES["ze_advances"]
SUBMIT = FormSpec(
    "submit_advance",
    "Einreichen",
    "ze_advances",
    (FormField("approver", "Genehmigt von", "lookup", lookup="approvers", hint="leer: Zoho bestimmt die Person"),),
)
REJECT = FormSpec(
    "reject_advance",
    "Zurückweisen",
    "ze_advances",
    (FormField("comments", "Grund", required=True, hint="für die Person, die ihn eingereicht hat"),),
)
GIVE_BACK = FormSpec(
    "return_advance",
    "Rückzahlung",
    "ze_advances",
    (
        FormField("date", "Zurückgezahlt am", "date", True, default="today"),
        FormField("account", "Eingang auf", "lookup", True, "money"),
        FormField("refund_notes", "Grund", required=True, hint="Zoho verlangt ihn"),
        FormField("refund_reference_number", "Referenz"),
    ),
)
APPLY = FormSpec(
    "apply_advances",
    "Vorschuss verrechnen",
    "ze_reports",
    (),
    (FormField("advance", "Vorschuss", "lookup", True, "open_advances"),),
    "Vorschüsse",
)


def _worth(advance: dict) -> str:
    return f"{show_amount(advance.get('amount'))} {advance.get('currency_code') or ''}".strip()


def about_advance(advance: dict) -> tuple[tuple[str, str], ...]:
    """Whose advance it is, what it comes to and where it stands."""
    trip = " ".join(str(advance.get(key) or "") for key in ("trip_number", "trip_name")).strip()
    rows = (
        (ADVANCES.single, str(advance.get("reference_number") or "")),
        (t("Datum"), show_date(advance.get("date"))),
        (t("Für wen"), str(advance.get("user_name") or "")),
        (t("Betrag"), _worth(advance)),
        (t("Bezahlt über"), str(advance.get("account_name") or "")),
        (t("Reise"), trip),
        (t("Status"), show(advance.get("status"), "status")),
    )
    return tuple((name, text) for name, text in rows if text)


def is_applied(advance: dict) -> bool:
    """Set off against a report. The list says it with one word, the record names the reports too."""
    return advance.get("advance_status") in IN_A_REPORT or bool(advance.get("expense_reports"))


def is_free(advance: dict) -> bool:
    """Paid out, and nothing has become of it yet."""
    return advance.get("status") == "approved" and not is_applied(advance)


def _own_word() -> str:
    return t("Das ist ein eigener Vorschuss. Mit Admin-Rechten ließ Zoho das zu, ohne ist es nicht ausprobiert.")


def submit_plan(advance: dict, values: dict, company: Company) -> Plan:
    """Hand the advance in. From then on it is locked, until it is taken back or rejected."""
    in_hand(advance, module=ADVANCES)
    approver = values.get("approver")
    notes = [] if approver else [t("Wer den Vorschuss genehmigt, bestimmt Zoho nach seinen Einstellungen.")]
    notes.append(t("Zoho benachrichtigt die Person, die genehmigt."))
    notes.append(t("Der Vorschuss ist danach gesperrt, bis er zurückgeholt oder zurückgewiesen wird."))
    return step(
        advance,
        t("Vorschuss einreichen"),
        "submit",
        None,
        company,
        module=ADVANCES,
        params={"approver_id": approver.id} if approver else {},
        preview=(
            *about_advance(advance),
            *((f.label, write_field(f, values[f.key])) for f in SUBMIT.fields if values.get(f.key)),
        ),
        expect={
            "status": status_in("submitted", "approved"),  # a company without approvals can approve it at once
            **({"approver_id": approved_by(approver)} if approver else {}),
        },
        notes=tuple(notes),
    )


def _to_decide(advance: dict, other: str) -> None:
    if (status := advance.get("status")) not in ("submitted", other):
        raise InputError(t("Der Vorschuss ist {}. Das geht nur, solange er eingereicht ist", show(status, "status")))
    if is_applied(advance):
        raise InputError(t("Der Vorschuss ist schon verrechnet. Zuerst vom Bericht lösen"))


def approve_plan(advance: dict, masters: Masters, company: Company) -> Plan:
    """Say yes to an advance."""
    _to_decide(advance, "rejected")
    return step(
        advance,
        t("Vorschuss genehmigen"),
        "approve",
        None,
        company,
        module=ADVANCES,
        preview=about_advance(advance),
        expect={"status": status_in("approved", "submitted")},  # the second if somebody else has to agree too
        notes=(
            *who_decides(advance, masters, _own_word()),
            t("Zoho benachrichtigt die Person, die den Vorschuss eingereicht hat."),
        ),
    )


def reject_plan(advance: dict, values: dict, masters: Masters, company: Company) -> Plan:
    """Send an advance back, with the reason. An approval can be withdrawn that way too."""
    _to_decide(advance, "approved")
    need(REJECT, values, [])
    notes = [*who_decides(advance, masters, _own_word())]
    if advance.get("status") == "approved":
        notes.append(t("Geld, das schon ausgezahlt ist, kommt dadurch nicht zurück."))
    notes.append(t("Der Vorschuss geht zurück an die Person, die ihn eingereicht hat. Zoho benachrichtigt sie."))
    return step(
        advance,
        t("Vorschuss zurückweisen"),
        "reject",
        None,
        company,
        module=ADVANCES,
        params={"comments": short(t("Grund"), values["comments"], 500)},
        preview=(*about_advance(advance), *preview_of(REJECT, values, [])),
        expect={"status": status_in("rejected")},
        notes=tuple(notes),
    )


# --- the money comes back ---


def to_give_back(advance: dict) -> None:
    """Zoho knows only the return of the whole advance, and only while no report has used it."""
    if is_applied(advance):
        raise InputError(t("Der Vorschuss ist schon verrechnet. Zuerst vom Bericht lösen"))
    if advance.get("status") != "approved":
        status = show(advance.get("status"), "status")
        raise InputError(t("Der Vorschuss ist {}. Zurückzahlen lässt sich nur ein genehmigter", status))


def give_back_plan(advance: dict, values: dict, company: Company) -> Plan:
    """Record that the person has paid the whole advance back. Zoho calls the advance void from then on."""
    to_give_back(advance)
    need(GIVE_BACK, values, [])
    day, account, amount = values["date"], values["account"], to_decimal(advance.get("amount"))
    notes, code = [], advance.get("currency_code")
    if (other := account.data.get("currency_code")) and code and other != code:
        notes.append(
            t("Das Konto läuft in {}, der Vorschuss in {}. Was Zoho dann bucht, ist nicht dokumentiert.", other, code)
        )
    notes.append(t("Zoho kennt nur die Rückzahlung des ganzen Vorschusses. Er ist danach storniert."))
    notes.append(t("Das lässt sich in Zoho nicht zurücknehmen."))
    body = {
        "date": day.isoformat(),
        "account_id": account.id,
        "refund_notes": values["refund_notes"],
        "refund_reference_number": values.get("refund_reference_number"),
    }

    def same_day(found) -> str:
        have = str(found or "")[:10]  # not every answer has to name it
        return t("{} erwartet, {} gefunden", show_date(day), show_date(have)) if have not in ("", body["date"]) else ""

    return step(
        advance,
        t("Vorschuss: Rückzahlung erfassen"),
        "void",
        {key: value for key, value in body.items() if value},
        company,
        module=ADVANCES,
        preview=(*about_advance(advance), *preview_of(GIVE_BACK, values, [(t("Zurück kommen"), _worth(advance))])),
        expect={"status": status_in("void"), "refund_date": same_day},
        notes=tuple(notes),
        search=moved_already(account, day, amount) if amount else None,
    )


# --- advance and report ---


def rows_in(report: dict) -> list[dict]:
    """The advances that are set off against this report."""
    rows = report.get("advance_payments") or []
    return [row for row in rows if isinstance(row, dict) and row.get("advance_payment_id")]


def _names(numbers: dict[str, str], there: bool) -> Callable[[object], str]:
    """For the read-back: the report names these advances, or none of them any more."""

    def same(found) -> str:
        have = {str(row.get("advance_payment_id")) for row in found or [] if isinstance(row, dict)}
        wrong = [name for number, name in numbers.items() if (number in have) is not there]
        if not wrong:
            return ""
        return t("nicht verrechnet: {}", "; ".join(wrong)) if there else t("noch da: {}", "; ".join(wrong))

    return same


def about_report(report: dict) -> tuple[tuple[str, str], ...]:
    code = report.get("currency_code") or ""
    return (
        *about(report),
        (t("Von wem"), str(report.get("submitter_name") or "")),
        (t("Auslagen"), worth(rows_of(report))),
        (t("Erstattungsfähig"), f"{show_amount(report.get('reimbursable_total'))} {code}".strip()),
        (t("Bisher verrechnet"), f"{show_amount(advanced(report))} {code}".strip()),
    )


def _table(rows: list[dict]) -> tuple[tuple[str, ...], ...]:
    return (
        (t("Datum"), t("Für wen"), t("Referenz"), t("Notiz"), t("Betrag")),
        *(
            (
                show_date(row.get("date")),
                str(row.get("user_name") or ""),
                str(row.get("reference_number") or ""),
                str(row.get("notes") or ""),
                _worth(row),
            )
            for row in rows
        ),
    )


def apply_plan(report: dict, lines: list[dict], company: Company) -> Plan:
    """Set advances off against a report, so that only the rest has to be paid back."""
    in_hand(report)
    if not lines:
        raise InputError(t("Mindestens einen Vorschuss angeben"))
    need(APPLY, {}, lines)
    rows, seen = [], dict[str, int]()
    code, name = report.get("currency_code") or "", report.get("submitter_name") or ""
    notes = []
    for number, line in enumerate(lines, 1):
        row = {**line["advance"].data, "advance_payment_id": line["advance"].id}
        if first := seen.get(line["advance"].id):
            raise InputError(t("Zeile {}: Dieser Vorschuss steht schon in Zeile {}", number, first))
        if not is_free(row):
            raise InputError(
                t("Zeile {}: Verrechnen lässt sich nur ein genehmigter Vorschuss, der noch offen ist", number)
            )
        if (other := row.get("currency_code") or code) != code:
            raise InputError(t("Zeile {}: Vorschuss in {}, Bericht in {}", number, other, code))
        if name and (whose := row.get("user_name") or name) != name:
            notes.append(t("Der Vorschuss ist von {}, der Bericht von {}. Zoho kann ablehnen.", whose, name))
        seen[line["advance"].id] = number
        rows.append(row)
    total = sum(to_decimal(row.get("amount")) or 0 for row in rows)
    due = (to_decimal(report.get("reimbursable_total")) or 0) - advanced(report)
    if total > due:
        notes.append(
            t(
                "Das sind {} {} mehr, als der Bericht noch erstattet. Der Rest bleibt laut Zoho bei der Person.",
                show_amount(total - due),
                code,
            )
        )
    notes.append(
        t(
            "Die Dokumentation der Schnittstelle beschreibt diesen Schritt nicht, die Webseite von Zoho macht ihn so. "
            "Ob er geklappt hat, zeigt die Kontrolle nach dem Senden."
        )
    )
    told = [{"advance_payment_id": row["advance_payment_id"], "amount": float(row.get("amount") or 0)} for row in rows]
    return step(
        report,
        t("Vorschuss mit dem Bericht verrechnen"),
        "advance",
        {"JSONString": json.dumps({"advances": told})},
        company,
        form=True,
        preview=(*about_report(report), (t("Wird verrechnet"), f"{show_amount(total)} {code}".strip())),
        table=_table(rows),
        expect={
            "advance_payments": _names({row["advance_payment_id"]: advance_label(row) for row in rows}, True),
        },
        notes=tuple(notes),
    )


def release_plan(report: dict, advance: dict, company: Company) -> Plan:
    """Take an advance back out of a report. It is open again and can go into another one."""
    in_hand(report)
    number = str(advance["advance_payment_id"])
    row = {"currency_code": report.get("currency_code"), **advance}
    return step(
        report,
        t("Vorschuss vom Bericht lösen"),
        "removeadvancepayment",
        {"advance_payment_ids": number},
        company,
        form=True,  # as with the expenses, which Zoho does not take as JSON
        preview=about_report(report),
        table=_table([row]),
        expect={"advance_payments": _names({number: advance_label(row)}, False)},
        notes=(t("Der Vorschuss bleibt in Zoho und ist danach wieder offen."),),
    )


def can_change(report: dict) -> bool:
    """Advances come and go only while the report is in the hands of the person."""
    return report.get("status") in OPEN_REPORTS
