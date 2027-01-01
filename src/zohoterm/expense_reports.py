"""Reports of Zoho Expense: which expenses are in them, who approves them, and the money that goes back.

Zoho answers nearly all of these requests with a message only, so the report itself has to show afterwards
what has become of it.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

from .api import ApiError, Request, ZohoClient
from .bank import PATH as BANK
from .bank import describe, signed
from .config import Company
from .forms import (
    FormField,
    FormSpec,
    hold,
    in_hand,
    need,
    outside,
    picked,
    preview_of,
    status_in,
    target_of,
    worth,
    write_field,
)
from .i18n import t
from .masters import Choice, Masters, expense_label
from .modules import MODULES, Module
from .values import InputError, month_end, show, show_amount, show_date, show_rate, to_decimal
from .writes import Plan, Search

REPORTS = MODULES["ze_reports"]
ZERO, CENT = Decimal(0), Decimal("0.005")
MOST = 200  # expenses in one request
ADD = FormSpec(
    "add_expenses",
    "Auslagen hinzufügen",
    "ze_reports",
    (),
    (FormField("expense", "Auslage", "lookup", True, "open_expenses"),),
    "Auslagen",
)
SUBMIT = FormSpec(
    "submit_report",
    "Einreichen",
    "ze_reports",
    (
        FormField("approver", "Genehmigt von", "lookup", lookup="approvers", hint="leer: Zoho bestimmt die Person"),
        FormField("cc", "Kopie an", "mails", hint="Mailadressen, mit Komma getrennt"),
    ),
)
REJECT = FormSpec(
    "reject_report",
    "Zurückweisen",
    "ze_reports",
    (FormField("comments", "Grund", required=True, hint="steht am Bericht, für die Person, die ihn eingereicht hat"),),
)
CANCEL = FormSpec(  # Zoho insists on the reason, although its documentation shows a request without any
    "cancel_reimbursement",
    "Erstattung zurücknehmen",
    "ze_reports",
    (FormField("comments", "Grund", required=True, hint="Zoho verlangt ihn"),),
)
REIMBURSE = FormSpec(
    "reimburse_report",
    "Auslagen erstatten",
    "ze_reports",
    (
        FormField("date", "Datum", "date", True, default="today"),
        FormField("account", "Bezahlt über", "lookup", True, "money"),
        FormField("exchange_rate", "Kurs", "rate", True, hint="Basiswährung je Einheit", only=("foreign", True)),
        FormField("reference_number", "Referenz"),
        FormField("notes", "Notiz"),
    ),
)


def in_period(expenses: list[Choice], start: str, end: str) -> list[Choice]:
    """Those that fit into a report about these days."""
    return [c for c in expenses if start <= str(c.data.get("date") or "")[:10] <= end]


def own(expenses: list[Choice], name: str) -> list[Choice]:
    """Whose report it is decides what is proposed, if there are expenses of several people."""
    people = {c.data.get("created_by_name") or "" for c in expenses}
    return [c for c in expenses if c.data.get("created_by_name") == name] if name and len(people) > 1 else expenses


def mine(masters: Masters) -> list[Choice]:
    """The expenses in no report yet, as far as they are those of the person who is signed in."""
    free = masters.choices("open_expenses")
    if len({c.data.get("created_by_name") for c in free}) < 2:
        return free
    return own(free, next((u.label for u in masters.choices("expense_users") if u.data.get("is_current_user")), ""))


def period_of(rows: list[dict]) -> tuple[date, date]:
    """The whole months that these expenses are from."""
    days = sorted(date.fromisoformat(str(row["date"])[:10]) for row in rows)
    return days[0].replace(day=1), month_end(days[-1])


def about(report: dict) -> tuple[tuple[str, str], ...]:
    days = t("{} bis {}", show_date(report.get("start_date")), show_date(report.get("end_date")))
    number = " ".join(str(report.get(key) or "") for key in ("report_number", "report_name")).strip()
    return ((REPORTS.single, number), (t("Zeitraum"), days), (t("Status"), show(report.get("status"), "status")))


def rows_of(report: dict) -> list[dict]:
    return [row for row in report.get("expenses") or [] if isinstance(row, dict) and row.get("expense_id")]


def _table(rows: list[dict]) -> tuple[tuple[str, ...], ...]:
    head = (t("Datum"), t("Händler"), t("Kategorie"), t("Referenz"), t("Betrag"))
    return (
        head,
        *(
            (
                show_date(row.get("date")),
                str(row.get("merchant_name") or ""),
                str(row.get("category_name") or ""),
                str(row.get("reference_number") or ""),
                f"{show_amount(row.get('total'))} {row.get('currency_code') or ''}".strip(),
            )
            for row in rows
        ),
    )


def step(
    record: dict,
    action: str,
    path: str,
    body: dict | None,
    company: Company,
    form: bool = False,
    module: Module = REPORTS,
    params: dict | None = None,
    **more,
) -> Plan:
    """The plan for one of the requests below a report, an advance or a trip."""
    number = str(record[module.id_field])
    return Plan(
        company.key,
        action,
        Request("POST", f"{module.path}/{number}/{path}", module.product, params or {}, body, form=form),
        target=target_of(module),
        record_id=number,
        before=record,
        **more,
    )


def add_plan(report: dict, lines: list[dict], company: Company) -> Plan:
    """Put expenses that are in no report yet into this one."""
    doubt = in_hand(report, "draft", "recalled")
    if not lines:
        raise InputError(t("Mindestens eine Auslage angeben"))
    if any(not line.get("expense") for line in lines):
        raise InputError(t("{} fehlt", ADD.lines[0].label))
    rows, had = picked(lines), rows_of(report)
    if len(rows) > MOST:
        raise InputError(t("Zoho nimmt höchstens {} Auslagen auf einmal", MOST))
    numbers = [str(row["expense_id"]) for row in rows]
    days = [str(report.get(key) or "")[:10] for key in ("start_date", "end_date")]
    return step(
        report,
        t("Auslagen in den Bericht legen"),
        "addexpenses",
        {"expense_ids": ",".join(numbers)},
        company,
        form=True,  # as JSON, the way its documentation shows it, Zoho refuses them
        preview=(
            *about(report),
            (t("Bisher im Bericht"), worth(had)),
            (t("Kommen dazu"), worth(rows)),
            (t("Danach im Bericht"), worth(had + rows)),
        ),
        table=_table(rows),
        expect={"expenses": hold([*(str(row["expense_id"]) for row in had), *numbers])},
        notes=(*doubt, *outside(rows, *days)),
    )


def remove_plan(report: dict, expense: dict, company: Company) -> Plan:
    """Take one expense back out. It stays in Zoho and can go into another report."""
    doubt, number = in_hand(report, "draft", "recalled"), str(expense["expense_id"])
    rest = [row for row in rows_of(report) if str(row["expense_id"]) != number]
    return step(
        report,
        t("Auslage aus dem Bericht nehmen"),
        "removeexpenses",
        {"expense_ids": number},
        company,
        form=True,
        preview=(*about(report), (t("Danach im Bericht"), worth(rest))),
        table=_table([expense]),
        expect={"expenses": hold([str(row["expense_id"]) for row in rest], (number,))},
        notes=(*doubt, t("Die Auslage bleibt in Zoho und gehört danach zu keinem Bericht mehr.")),
    )


def submit_values(report: dict, masters: Masters) -> dict:
    """The person this report goes to, as far as Zoho says: who had it before, else the usual one."""
    found = masters.by_id("approvers", report.get("approver_id"), report.get("approver_name") or "")
    if not found:
        users = masters.choices("expense_users")
        mine = next((u.data for u in users if u.data.get("is_current_user")), {})
        found = masters.by_id("approvers", mine.get("default_approver_id"), mine.get("default_approver_name") or "")
    return {"approver": found} if found else {}


def _violations(report: dict, client: ZohoClient) -> list[str]:
    """What the policy of the company has against this report. Zoho does not say which of it stops the report."""
    try:
        body = client.get(f"{REPORTS.path}/{report['report_id']}/validate", product=REPORTS.product)
    except ApiError as exc:
        return [t("Zoho hat den Bericht nicht vorab geprüft: {}", exc)]
    names = {str(row["expense_id"]): expense_label(row) for row in rows_of(report)}
    notes = []
    for found in body.get("violations") or []:
        which, text = names.get(str(found.get("expense_id")), ""), found.get("message") or found.get("violation_type")
        notes.append(t("Verstoß gegen die Richtlinie: {}", f"{text} ({which})" if which else text))
    if not notes and body.get("is_valid") is False:
        notes.append(t("Laut Zoho verstößt der Bericht gegen die Richtlinie, einen Grund nennt es nicht."))
    return notes


def approved_by(approver: Choice) -> Callable[[object], str]:
    """For the read-back. A report that has just been submitted need not name the person yet."""

    def same(found) -> str:
        return t("andere Person als gewählt") if found and str(found) != approver.id else ""

    return same


def submit_plan(report: dict, values: dict, client: ZohoClient, company: Company) -> Plan:
    """Hand the report in. From then on it is locked, until it is taken back or rejected."""
    doubt, rows = in_hand(report, "draft", "recalled"), rows_of(report)
    approver, copies = values.get("approver"), values.get("cc")
    if not rows:
        raise InputError(t("Der Bericht hat keine Auslagen. Zoho nimmt ihn so nicht an"))
    body = {"approver_id": approver.id} if approver else {}
    if copies:
        body["cc_mail_ids"] = list(copies)
    days = [str(report.get(key) or "")[:10] for key in ("start_date", "end_date")]
    notes = [*doubt, *_violations(report, client), *outside(rows, *days)]
    if not approver:
        notes.append(t("Wer den Bericht genehmigt, bestimmt Zoho nach seinen Einstellungen."))
    notes.append(t("Zoho benachrichtigt die Person, die genehmigt."))
    notes.append(t("Bericht und Auslagen sind danach gesperrt, bis er zurückgeholt oder zurückgewiesen wird."))
    return step(
        report,
        t("Expense-Bericht einreichen"),
        "submit",
        body,
        company,
        preview=(
            *about(report),
            (t("Auslagen"), worth(rows)),
            *_paid_back(report),
            *((f.label, write_field(f, values[f.key])) for f in SUBMIT.fields if values.get(f.key)),
        ),
        table=_table(rows),
        expect={
            "status": status_in("submitted", "approved"),  # a company without approvals can approve it at once
            **({"approver_id": approved_by(approver)} if approver else {}),
        },
        notes=tuple(notes),
    )


# --- the other side: approve, reject ---


def _to_decide(report: dict, other: str) -> None:
    """Refuse what nobody has to decide. A decision can be turned round, Zoho only does not document it."""
    if (status := report.get("status")) not in ("submitted", other):
        raise InputError(t("Der Bericht ist {}. Das geht nur, solange er eingereicht ist", show(status, "status")))


def who_decides(report: dict, masters: Masters, word: str = "") -> list[str]:
    """A word if the person who is signed in is not the one Zoho waits for, or has handed this record in."""
    me = next((user for user in masters.choices("expense_users") if user.data.get("is_current_user")), None)
    if me is None:
        return []
    notes, approver = [], str(report.get("approver_id") or "")
    if approver and approver != me.id:
        name = report.get("approver_name") or approver
        notes.append(t("Vorgesehen ist {}, angemeldet ist {}. Zoho kann ablehnen.", name, me.label))
    mail = str(report.get("submitter_email") or report.get("user_email") or "").casefold()
    if str(report.get("submitted_by") or "") == me.id or (mail and mail == str(me.data.get("email") or "").casefold()):
        notes.append(
            word or t("Das ist ein eigener Bericht. Mit Admin-Rechten ließ Zoho das zu, ohne ist es nicht ausprobiert.")
        )
    return notes


def _without_receipt(rows: list[dict]) -> list[str]:
    named = [row for row in rows if "documents" in row or "receipt_name" in row]
    bare = [expense_label(row) for row in named if not (row.get("documents") or row.get("receipt_name"))]
    return [t("Ohne Beleg: {}", "; ".join(bare))] if bare else []


def _paid_back(report: dict) -> tuple[tuple[str, str], ...]:
    """What the person gets back. Zoho names it before the advances, so they stand next to it."""
    code = report.get("currency_code") or ""
    lines = [(t("Erstattungsfähig"), report.get("reimbursable_total"))]
    if had := advanced(report):
        lines.append((t("Verrechneter Vorschuss"), had))
    return tuple((label, f"{show_amount(amount)} {code}".strip()) for label, amount in lines)


def _contents(report: dict) -> tuple[tuple[str, str], ...]:
    """Whose report it is and what it comes to."""
    return (
        *about(report),
        (t("Von wem"), str(report.get("submitter_name") or "")),
        (t("Auslagen"), worth(rows_of(report))),
        *_paid_back(report),
    )


def advanced(report: dict) -> Decimal:
    """What of this report is paid by advances."""
    rows = _rows(report.get("advance_payments"))
    used = [to_decimal(row.get("applied_amount")) for row in rows]
    if rows and None not in used:  # the excess of an advance stays with the person
        return sum(used, ZERO)
    return to_decimal(report.get("advance_total")) or sum((to_decimal(r.get("amount")) or ZERO for r in rows), ZERO)


def approve_plan(report: dict, masters: Masters, company: Company) -> Plan:
    """Say yes to a report. If somebody else has to approve it too, it goes on to that person."""
    _to_decide(report, "rejected")
    rows = rows_of(report)
    days = [str(report.get(key) or "")[:10] for key in ("start_date", "end_date")]
    notes = who_decides(report, masters)
    if report.get("policy_violated") is True:
        notes.append(t("Laut Zoho verstößt der Bericht gegen die Richtlinie der Firma."))
    notes += [*_without_receipt(rows), *outside(rows, *days)]
    # with nothing to pay back Zoho may be done with it at once
    expect: dict = {"status": status_in("approved", "reimbursed")}
    following = str(report.get("next_approver_id") or "")
    if following and following != str(report.get("approver_id") or ""):
        notes.append(t("Danach geht der Bericht weiter an {}.", report.get("next_approver_name") or following))
        expect = {"status": status_in("submitted", "approved"), "approver_id": following}
    notes.append(t("Zoho benachrichtigt die Person, die den Bericht eingereicht hat."))
    return step(
        report,
        t("Expense-Bericht genehmigen"),
        "approve",
        {},
        company,
        preview=_contents(report),
        table=_table(rows),
        expect=expect,
        notes=tuple(notes),
    )


def reject_plan(report: dict, values: dict, masters: Masters, company: Company) -> Plan:
    """Send a report back, with the reason. An approval can be withdrawn that way too."""
    _to_decide(report, "approved")
    need(REJECT, values, [])
    return step(
        report,
        t("Expense-Bericht zurückweisen"),
        "reject",
        {"comments": values["comments"]},
        company,
        form=True,  # as JSON, Zoho rejects the report but drops the reason without a word
        preview=(*_contents(report), *preview_of(REJECT, values, [])),
        table=_table(rows_of(report)),
        expect={"status": status_in("rejected")},
        notes=(
            *who_decides(report, masters),
            t("Der Bericht geht zurück an die Person, die ihn eingereicht hat. Zoho benachrichtigt sie."),
        ),
    )


# --- the money ---


def to_pay(report: dict) -> Decimal:
    """What the person gets back. Refused where Zoho does not document what it would book."""
    if report.get("status") != "approved":
        raise InputError(
            t("Der Bericht ist {}. Erstatten lässt sich nur ein genehmigter", show(report.get("status"), "status"))
        )
    if report.get("reimbursements"):
        raise InputError(t("An diesem Bericht steht schon eine Erstattung. Bitte in Zoho selbst nachsehen"))
    amount = to_decimal(report.get("reimbursable_total")) or ZERO
    if report.get("advance_payments") or advanced(report) > 0:
        amount = to_decimal(report.get("amount_to_be_reimbursed"))
        if amount is None:
            raise InputError(
                t(
                    "Mit diesem Bericht ist ein Vorschuss verrechnet, aber Zoho nennt den Rest nicht. Bitte dort "
                    "erstatten"
                )
            )
        if amount <= 0:
            raise InputError(t("Der verrechnete Vorschuss deckt diesen Bericht, es ist nichts mehr zu erstatten"))
    if amount <= 0:
        raise InputError(t("In diesem Bericht ist nichts zu erstatten"))
    return amount


def reimburse_values(report: dict, masters: Masters) -> dict:
    """What stands in the form at first. A rate is asked for only if the report is not in the base currency."""
    currency = _currency(report, masters)
    rate = to_decimal(currency.data.get("exchange_rate"))
    return {"foreign": True, "exchange_rate": rate or None} if _is_foreign(currency, masters) else {}


def _currency(report: dict, masters: Masters) -> Choice:
    found = masters.by_id("currencies", report.get("currency_id"), report.get("currency_code") or "")
    return found or masters.base_currency()


def _is_foreign(currency: Choice, masters: Masters) -> bool:
    return currency.id != masters.base_currency().id


def reimburse_plan(report: dict, values: dict, masters: Masters, company: Company) -> Plan:
    """Record that the person has got the money back. Zoho Books shows it on the account it came from."""
    amount, currency = to_pay(report), _currency(report, masters)
    foreign = _is_foreign(currency, masters)
    need(REIMBURSE, {**values, "foreign": foreign}, [])
    day, account, rate = values["date"], values["account"], values.get("exchange_rate") if foreign else None
    if rate is not None and rate <= 0:
        raise InputError(t("Kurs für {} fehlt", currency.label))
    code, other = report.get("currency_code") or currency.label, account.data.get("currency_code")
    if other and other != code:
        raise InputError(
            t("Das Konto läuft in {}, der Bericht in {}. Was Zoho dann bucht, ist nicht dokumentiert", other, code)
        )
    extra = [(t("Betrag"), f"{show_amount(amount)} {code}")]
    if rate:
        base = masters.base_currency().label
        extra.append((t("Entspricht"), t("{} {} zum Kurs {}", show_amount(amount * rate), base, show_rate(rate))))
    body = {
        "date": day.isoformat(),
        "account_id": account.id,
        "amount": float(amount),
        "currency_id": currency.id,
        "exchange_rate": float(rate) if rate else None,
        "reference_number": values.get("reference_number"),
        "notes": values.get("notes"),
    }
    notes = []
    if advanced(report) > 0:
        notes.append(t("Mit dem Bericht ist ein Vorschuss verrechnet. Erstattet wird nur, was Zoho als Rest nennt."))
    said = to_decimal(report.get("amount_to_be_reimbursed"))
    if said is not None and abs(said - amount) > CENT:
        notes.append(t("Zoho nennt als noch zu erstatten {} {}. Bitte vorher klären, warum.", show_amount(said), code))
    notes.append(t("Das Programm überweist nichts. Es hält nur fest, dass das Geld gezahlt ist."))
    notes.append(
        t(
            "Sind Expense und Books verbunden, steht die Erstattung danach auch in Books auf diesem Konto. Den Umsatz "
            "der Bank dann in 3.6 zuordnen, nicht neu buchen."
        )
    )
    return step(
        report,
        t("Expense-Bericht erstatten"),
        "reimburse",
        {key: value for key, value in body.items() if value not in (None, "")},
        company,
        preview=(*_contents(report), *preview_of(REIMBURSE, values, extra)),
        table=_table([row for row in rows_of(report) if row.get("is_reimbursable") is not False]),
        expect={"status": status_in("reimbursed"), "reimbursements": _paid(day, amount)},
        notes=tuple(notes),
        search=moved_already(account, day, -amount),
    )


def moved_already(account: Choice, day: date, amount: Decimal) -> Search:
    """The same amount on this account in these days, whatever it was booked as. What went out is negative."""
    near = timedelta(days=7)
    first, last = (day - near).isoformat(), (day + near).isoformat()

    def same(row: dict) -> bool:
        return first <= str(row.get("date") or first)[:10] <= last and abs(signed(row) - amount) <= CENT

    return Search(BANK, BANK, {"account_id": account.id, "date_start": first, "date_end": last}, same, describe)


def paid_text(row: dict) -> str:
    """A reimbursement in one line."""
    worth_ = f"{show_amount(row.get('amount'))} {row.get('currency_code') or ''}".strip()
    return ", ".join(text for text in (show_date(row.get("date")), worth_, str(row.get("notes") or "")) if text)


def _rows(found) -> list[dict]:
    return [row for row in found or [] if isinstance(row, dict)]


def _paid(day: date, amount: Decimal) -> Callable[[object], str]:
    """For the read-back: the report names this payment. The account is not documented there."""

    def noted(found) -> str:
        for row in _rows(found):
            have = to_decimal(row.get("amount"))
            if str(row.get("date") or "")[:10] == day.isoformat() and have is not None and abs(have - amount) <= CENT:
                return ""
        wanted = f"{show_date(day)}, {show_amount(amount)}"
        return t("{} erwartet, {} gefunden", wanted, "; ".join(map(paid_text, _rows(found))) or t("leer"))

    return noted


def to_cancel(report: dict) -> None:
    if report.get("status") != "reimbursed":
        raise InputError(t("Der Bericht ist {}, nicht erstattet", show(report.get("status"), "status")))


def cancel_plan(report: dict, values: dict, company: Company) -> Plan:
    """Take a recorded reimbursement back. The report is then approved again, as it was before."""
    to_cancel(report)
    need(CANCEL, values, [])
    noted = _rows(report.get("reimbursements"))

    def none(found) -> str:
        return t("noch da: {}", "; ".join(map(paid_text, _rows(found)))) if _rows(found) else ""

    return step(
        report,
        t("Expense-Bericht: Erstattung zurücknehmen"),
        "reimburse/cancel",
        {"comments": values["comments"]},
        company,
        form=True,  # as JSON, Zoho asks for the reason again
        preview=(
            *_contents(report),
            *((t("Erstattet"), paid_text(row)) for row in noted),
            *preview_of(CANCEL, values, []),
        ),
        expect={"status": status_in("approved"), "reimbursements": none},
        notes=(
            t("Der Bericht ist danach wieder genehmigt und lässt sich neu erstatten."),
            t("Gelöscht wird nur die Buchung in Zoho. Geld, das schon geflossen ist, kommt dadurch nicht zurück."),
            t(
                "Was dabei aus einem zugeordneten Bankumsatz in Books wird, ist nicht dokumentiert. Bitte danach in "
                "3.6 nachsehen."
            ),
        ),
    )
