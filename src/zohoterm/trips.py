"""Trips of Zoho Expense: handed in, decided and called off.

Approving, rejecting, cancelling and closing are documented. Handing a trip in, taking it back and opening it again
are not: these are the requests of Zoho's own web page.
"""

from __future__ import annotations

import json

from .config import Company
from .expense_reports import approved_by, step, who_decides
from .forms import FormField, FormSpec, in_hand, need, preview_of, status_in, write_field
from .i18n import t
from .masters import Masters
from .modules import MODULES
from .values import InputError, dig, show, show_amount
from .writes import Plan

TRIPS = MODULES["ze_trips"]
ADVANCES = "unrefunded_advance_count"  # all that Zoho says about them in the record of a trip
SUBMIT = FormSpec(
    "submit_trip",
    "Einreichen",
    "ze_trips",
    (
        FormField("approver", "Genehmigt von", "lookup", lookup="approvers", hint="leer: Zoho bestimmt die Person"),
        FormField("cc", "Kopie an", "mails", hint="Mailadressen, mit Komma getrennt"),
    ),
)
REJECT = FormSpec(
    "reject_trip",
    "Zurückweisen",
    "ze_trips",
    (FormField("comments", "Grund", required=True, hint="für die Person, die sie eingereicht hat"),),
)
CANCEL = FormSpec(
    "cancel_trip",
    "Reise stornieren",
    "ze_trips",
    (FormField("comments", "Grund", required=True, hint="Zoho verlangt ihn"),),
)


def about_trip(trip: dict) -> tuple[tuple[str, str], ...]:
    """What the head of the trip says, and its parts as a number."""
    left_out = ("budget.amount", "budget.currency_code", *(() if trip.get(ADVANCES) else (ADVANCES,)))
    shown = [(c.title, show(dig(trip, c.key), c.kind)) for c in TRIPS.head if c.key not in left_out]
    budget = trip.get("budget") or {}
    worth = (
        f"{show_amount(budget['amount'])} {budget.get('currency_code') or ''}".strip() if budget.get("amount") else ""
    )
    legs = len(trip.get("itineraries") or [])
    rows = (*shown, (t("Budget"), worth), (t("Abschnitte"), str(legs)))
    return tuple((name, text) for name, text in rows if text)


def parts(trip: dict) -> tuple[tuple[str, ...], ...]:
    """The parts of the trip as a table."""
    columns, rows = TRIPS.sections[0].columns, [r for r in trip.get("itineraries") or [] if isinstance(r, dict)]
    if not rows:
        return ()
    table = [[c.title, *(show(dig(row, c.key), c.kind) for row in rows)] for c in columns]
    return tuple(zip(*(column for column in table if any(column[1:])), strict=True))  # nothing under an empty title


def _own_word() -> str:
    return t("Das ist eine eigene Reise. Mit Admin-Rechten ließ Zoho das zu, ohne ist es nicht ausprobiert.")


def submit_plan(trip: dict, values: dict, company: Company) -> Plan:
    """Hand the trip in. From then on it is locked, until it is taken back or rejected."""
    in_hand(trip, module=TRIPS)
    approver, copies = values.get("approver"), values.get("cc")
    notes = []
    for_a_visa = trip.get("travel_type") == "international" and trip.get("is_visa_required")
    if not trip.get("itineraries") and not for_a_visa:
        notes.append(t("Die Webseite von Zoho lässt eine Reise ohne Abschnitte nicht einreichen. Zoho kann ablehnen."))
    if not approver:
        notes.append(t("Wer die Reise genehmigt, bestimmt Zoho nach seinen Einstellungen."))
    notes.append(t("Zoho benachrichtigt die Person, die genehmigt."))
    notes.append(t("Die Reise ist danach gesperrt, bis sie zurückgeholt oder zurückgewiesen wird."))
    notes.append(
        t(
            "Die Dokumentation der Schnittstelle beschreibt diesen Schritt nicht, die Webseite von Zoho macht ihn so. "
            "Ob er geklappt hat, zeigt die Kontrolle nach dem Senden."
        )
    )
    told = {"cc_mail_ids": list(copies or []), **({"approver_id": approver.id} if approver else {})}
    return step(
        trip,
        t("Reise einreichen"),
        "submit",
        {"JSONString": json.dumps(told)},
        company,
        form=True,
        module=TRIPS,
        preview=(
            *about_trip(trip),
            *((f.label, write_field(f, values[f.key])) for f in SUBMIT.fields if values.get(f.key)),
        ),
        table=parts(trip),
        expect={
            "status": status_in("submitted", "approved"),
            **({"approver_id": approved_by(approver)} if approver else {}),
        },
        notes=tuple(notes),
    )


def _to_decide(trip: dict, *others: str) -> None:
    if (status := trip.get("status")) not in ("submitted", *others):
        raise InputError(t("Die Reise ist {}. Das geht nur, solange sie eingereicht ist", show(status, "status")))


def approve_plan(trip: dict, masters: Masters, company: Company) -> Plan:
    """Say yes to a trip."""
    _to_decide(trip, "rejected")
    return step(
        trip,
        t("Reise genehmigen"),
        "approve",
        None,
        company,
        module=TRIPS,
        preview=about_trip(trip),
        table=parts(trip),
        expect={"status": status_in("approved", "submitted")},  # the second if somebody else has to agree too
        notes=(
            *who_decides(trip, masters, _own_word()),
            t("Zoho benachrichtigt die Person, die die Reise eingereicht hat."),
        ),
    )


def reject_plan(trip: dict, values: dict, masters: Masters, company: Company) -> Plan:
    """Send a trip back, with the reason."""
    _to_decide(trip, "approved")
    need(REJECT, values, [])
    return step(
        trip,
        t("Reise zurückweisen"),
        "reject",
        {"comments": values["comments"]},
        company,
        form=True,  # as with reports, where Zoho drops a reason that comes as JSON
        module=TRIPS,
        preview=(*about_trip(trip), *preview_of(REJECT, values, [])),
        table=parts(trip),
        expect={"status": status_in("rejected")},
        notes=(
            *who_decides(trip, masters, _own_word()),
            t("Die Reise geht zurück an die Person, die sie eingereicht hat. Zoho benachrichtigt sie."),
        ),
    )


def to_cancel(trip: dict) -> None:
    if (status := trip.get("status")) not in ("submitted", "approved", "rejected"):
        name = show(status, "status")
        raise InputError(t("Die Reise ist {}. Stornieren lässt sich nur eine, die schon eingereicht war", name))


def cancel_plan(trip: dict, values: dict, company: Company) -> Plan:
    """Call a trip off."""
    to_cancel(trip)
    need(CANCEL, values, [])
    notes = [
        t("Das lässt sich in Zoho nicht zurücknehmen."),
        t("Zoho setzt Beginn und Ende der Reise auf den heutigen Tag."),
    ]
    if trip.get(ADVANCES) != 0:  # not named at all: there may be some
        notes.append(
            t("Vorschüsse zu dieser Reise bleiben stehen. Kommt das Geld zurück, erfasst F9 in 7.5 die Rückzahlung.")
        )
    return step(
        trip,
        t("Reise stornieren"),
        "cancel",
        {"comments": values["comments"]},
        company,
        form=True,
        module=TRIPS,
        preview=(*about_trip(trip), *preview_of(CANCEL, values, [])),
        table=parts(trip),
        expect={"status": status_in("cancelled")},
        notes=tuple(notes),
    )
