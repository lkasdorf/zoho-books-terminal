"""Reports of Zoho Expense: which expenses are in them, and the way to the person who approves them.

Zoho answers all of these requests with a message only, so the report itself has to show afterwards what
has become of it. Approving, rejecting and reimbursing are the business of the other side and not done here.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from .api import ApiError, Request, ZohoClient
from .config import Company
from .forms import FormField, FormSpec, hold, in_hand, month_end, outside, picked, target_of, worth, write_field
from .i18n import t
from .masters import Choice, Masters, expense_label
from .modules import MODULES
from .values import InputError, show, show_amount, show_date
from .writes import Plan

REPORTS = MODULES["ze_reports"]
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


def _plan(report: dict, action: str, path: str, body: dict, company: Company, **more) -> Plan:
    number = str(report["report_id"])
    return Plan(
        company.key,
        action,
        Request("POST", f"{REPORTS.path}/{number}/{path}", REPORTS.product, body=body),
        target=target_of(REPORTS),
        record_id=number,
        before=report,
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
    return _plan(
        report,
        t("Auslagen in den Bericht legen"),
        "addexpenses",
        {"expense_ids": ",".join(numbers)},
        company,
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
    return _plan(
        report,
        t("Auslage aus dem Bericht nehmen"),
        "removeexpenses",
        {"expense_ids": number},
        company,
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


def _approved_by(approver: Choice) -> Callable[[object], str]:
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
    return _plan(
        report,
        t("Expense-Bericht einreichen"),
        "submit",
        body,
        company,
        preview=(
            *about(report),
            (t("Auslagen"), worth(rows)),
            (t("Zu erstatten"), f"{show_amount(report.get('reimbursable_total'))} {report.get('currency_code') or ''}"),
            *((f.label, write_field(f, values[f.key])) for f in SUBMIT.fields if values.get(f.key)),
        ),
        table=_table(rows),
        expect={
            "status": submitted,
            **({"approver_id": _approved_by(approver)} if approver else {}),
        },
        notes=tuple(notes),
    )


def submitted(found) -> str:
    """For the read-back. A company without approvals can approve a report at once."""
    if found in ("submitted", "approved"):
        return ""
    return t("{} erwartet, {} gefunden", show("submitted", "status"), show(found, "status") or t("leer"))
