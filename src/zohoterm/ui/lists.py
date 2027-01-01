"""Lists, single records, receipts and the global search."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date

from rich.markup import escape
from rich.text import Text
from textual.containers import VerticalScroll
from textual.widgets import DataTable, Static

from .. import advances, trips
from ..api import ApiError
from ..assets import with_course
from ..bank import exclude_plan, is_excluded, is_open, move_batch, release_batch, release_plan, restore_plan
from ..cashflow import spans
from ..expense_reports import (
    add_plan,
    advanced,
    approve_plan,
    period_of,
    reimburse_values,
    remove_plan,
    rows_of,
    submit_values,
    to_cancel,
    to_pay,
)
from ..export import free_path, save
from ..forms import (
    CREDIT_FORMS,
    FORMS,
    LOCKED,
    OFFSETS,
    REFUNDS,
    FormSpec,
    credit_for,
    delete_plan,
    disposable,
    for_month,
    form_for,
    from_estimate,
    from_order,
    from_salesorder,
    load,
    order_from_estimate,
    order_to_bill,
    order_to_invoice,
    own_fields,
    payment_for,
    people_of,
    refund_record,
    refund_text,
    refund_undo_plan,
    refund_values,
    refunded,
    refunds_of,
    set_off_rows,
    status_plan,
    undo_plan,
)
from ..i18n import language, t
from ..mail import CREDIT_MAIL, MAIL, REMINDER, fetch_draft, no_reminder
from ..masters import (
    OPEN_REPORTS,
    TRIP_OVER,
    Choice,
    advance_fits,
    advance_label,
    expense_label,
    report_label,
    trip_label,
)
from ..modules import GLOBAL_SEARCH, IN_USE, LISTS, MODULES, Column, Module, label_of, module_of, parts_of
from ..months import Month, spoken
from ..rates import with_rates
from ..session import Listing, Query, load_next, load_page, load_record, load_rest
from ..tables import Table, falls, from_list, from_records
from ..taccounts import of_record
from ..values import (
    InputError,
    days_until,
    dig,
    is_linked,
    is_void,
    owed,
    parse_date,
    show,
    show_amount,
    show_date,
    to_decimal,
    totals,
    unpaid,
)
from ..writes import Batch, Outcome, Plan
from .assets import sell, write_off
from .base import BaseScreen, TAccounts, append_rows, count, fill_table, key
from .booking import (
    AddExpensesScreen,
    BatchPreview,
    CancelScreen,
    ExpenseReportScreen,
    FormScreen,
    MailScreen,
    PreviewScreen,
    RefundScreen,
    ReimburseScreen,
    RejectScreen,
    SetOffScreen,
    StepScreen,
    SubmitScreen,
    attach,
    form_screen,
)
from .dialogs import MenuDialog, QueryDialog
from .hours import bill_hours
from .projects import add_task, change_people, change_task, delete_task
from .rates import add_rate, change_rate, delete_rate

SOON = 7  # days
SUMMED = ("total", "amount", "balance", "total|amount", "in", "out")
CODES = {
    "2": "Ändern",
    "3": "Kopieren",
    "4": "Löschen",
    "5": "Anzeigen",
    "6": "Kontoübersicht",
    "7": "Mail senden",
    "8": "Belege",
    "9": "Erinnern",
    "B": "In Bericht legen",
    "E": "Erstatten",
    "N": "Nächster Monat",
    "A": "In Auftrag umwandeln",
    "R": "In Rechnung umwandeln",
    "V": "Verrechnen",
    "Z": "Zuordnen",
}
STEPS = {  # of a project, a currency or an asset
    "task": add_task,
    "task2": change_task,
    "task4": delete_task,
    "people": change_people,
    "rate": add_rate,
    "rate2": change_rate,
    "rate4": delete_rate,
    "sell": sell,
    "writeoff": write_off,
}
NEW_BELOW = {"projects": "Neue Aufgabe", "currencies": "Neuer Kurs"}  # what F6 adds to a record
EXPENSE_STEPS = ("submit", "approve", "reject", "back", "cancel")  # of an advance or a trip
ACCOUNTS = {"vendors": "vendoraccount", "customers": "customeraccount"}


def export(screen: BaseScreen, make: Callable[[], Table]) -> None:
    """Ask for the format, then save the table."""
    session = screen.session

    def chosen(kind: str | None) -> None:
        if kind:
            screen.job(
                lambda: save(make(), session.settings.export_path, session.company.key, kind),
                lambda path: screen.say(t("Gespeichert: {}", path), "good"),
                t("Export läuft ..."),
            )

    screen.app.push_screen(MenuDialog(t("Export"), [("xlsx", "Excel"), ("csv", "CSV")]), chosen)


def sums(rows: list[dict], key: str) -> str:
    return "  ".join(f"{show_amount(v)} {k}".strip() for k, v in sorted(totals(rows, key).items()) if v)


def origin_of(module: Module, record: dict) -> str:
    """Where the lines of a form come from."""
    return t(
        "nach {} vom {} über {} {}",
        record.get(module.name_field),
        show_date(record.get("date")),
        show_amount(record.get("total")),
        record.get("currency_code") or "",
    )


def due_sums(module: Module, rows: list[dict]) -> list[str]:
    """What is open on each side: overdue, within the next days, later."""
    lines = []
    for label in module.labels:
        mine = [(days_until(r.get(module.dates)) or 0, r) for r in rows if label_of(module, r) == label]
        spans = (
            (t("überfällig"), [r for days, r in mine if days < 0]),
            (t("nächste {} Tage", SOON), [r for days, r in mine if 0 <= days <= SOON]),
            (t("später"), [r for days, r in mine if days > SOON]),
        )
        shown = [f"{name} {sums(some, 'balance')}" for name, some in spans if some]
        if len(shown) > 1:
            shown.append(t("zusammen {}", sums([r for _, r in mine], "balance")))
        if shown:
            lines.append(f"{label}: {' | '.join(shown)}")
    return lines


class RecordActions:
    """What can be done with one record, from the list as well as from its own screen."""

    module: Module
    rows: list[dict] = []
    month: Month | None = None  # the month that code N works for, once it is chosen
    place = ""

    def run_code(self, code: str, row: dict, after: Callable) -> None:
        module = module_of(self.module, row)
        if code == "5":
            self.app.push_screen(RecordScreen(module, row), after)
        elif code == "6" and module.key in ACCOUNTS:
            contact = Choice(str(row["contact_id"]), str(row.get("contact_name") or ""), row)
            self.app.open_statement(contact, ACCOUNTS[module.key], after)
        elif code == "6":
            self.say(t("Eine Kontoübersicht gibt es nur bei Lieferanten und Kunden"), "warn")
            after(None)
        elif code == "7" and module.mail:
            self.write_mail(module, row, after, CREDIT_MAIL if module.key == "creditnotes" else MAIL)
        elif code == "9" and module.key == "invoices" and unpaid(row):
            self.write_mail(module, row, after, REMINDER)
        elif code == "9":
            why_not = no_reminder(row) if module.key == "invoices" else ""
            self.say(why_not or t("Erinnern lässt sich nur an offene Rechnungen"), "warn")
            after(None)
        elif code == "7":
            self.say(
                t("Per Mail gehen von hier nur Rechnungen, Angebote, Aufträge, Gutschriften und Bestellungen hinaus"),
                "warn",
            )
            after(None)
        elif code in ("A", "R") and module.key == "estimates" and row.get("status") == "invoiced":
            self.say(t("Angebot {} ist schon abgerechnet", row.get("estimate_number")), "warn")
            after(None)
        elif code == "A" and module.key == "estimates":
            self.to_order(module, row, after)
        elif code == "A":
            self.say(t("In einen Auftrag umwandeln lassen sich nur Angebote"), "warn")
            after(None)
        elif code == "R" and module.key == "salesorders" and (problem := order_to_invoice(row)):
            self.say(problem, "warn")
            after(None)
        elif code == "R" and module.key in ("estimates", "salesorders"):
            self.to_invoice(module, row, after)
        elif code == "R" and module.key == "purchaseorders" and (problem := order_to_bill(row)):
            self.say(problem, "warn")
            after(None)
        elif code == "R" and module.key == "purchaseorders":
            self.to_bill(module, row, after)
        elif code == "R":
            self.say(t("In eine Rechnung umwandeln lassen sich nur Angebote, Aufträge und Bestellungen"), "warn")
            after(None)
        elif code == "V" and module.key in OFFSETS and unpaid(row):
            self.set_off(module, row, after)
        elif code == "V" and module.key == "ze_reports" and advances.can_change(row):
            self.use_advances(row, after)
        elif code == "V" and module.key == "ze_reports":
            self.say(t("Einen Vorschuss nimmt nur ein Bericht auf, der nicht eingereicht ist"), "warn")
            after(None)
        elif code == "V" and module.key == "ze_advances" and advances.is_free(row):
            self.use_advance(row, after)
        elif code == "V" and module.key == "ze_advances":
            self.say(t("Verrechnen lassen sich nur genehmigte Vorschüsse, die noch offen sind"), "warn")
            after(None)
        elif code == "V":
            self.say(t("Verrechnen lassen sich nur offene Gutschriften"), "warn")
            after(None)
        elif code == "E" and module.key in REFUNDS and unpaid(row):
            self.refund(module, row, after)
        elif code == "E" and module.key == "ze_reports" and row.get("status") == "approved":
            self.reimburse(row, after)
        elif code == "E":
            self.say(t("Erstatten lassen sich nur offene Gutschriften und genehmigte Expense-Berichte"), "warn")
            after(None)
        elif code == "B":
            self.into_report([row], after)
        elif code == "Z" and is_open(row):
            self.app.open_line(row, after)
        elif code == "Z":
            self.say(t("Zuordnen lassen sich nur offene Bankumsätze"), "warn")
            after(None)
        elif code == "N" and module.key != "journals":
            self.say(t("Für den nächsten Monat anlegen lassen sich nur Journale"), "warn")
            after(None)
        elif code == "N" and self.month:
            self.once_more(module, row, self.month, after)
        elif code == "N":
            self.ask_month([row], lambda month: self.once_more(module, row, month, after))
        elif code == "8" and self.module.key == "noreceipt":
            self.job(
                lambda: load_record(self.session, module, row), lambda record: self.first_receipt(module, record, after)
            )
        elif code == "8":
            self.app.push_screen(ReceiptScreen(module, row), after)
        elif code in ("2", "3", "4"):
            self.job(
                lambda: load_record(self.session, module, row),
                lambda record: self.start_code(module, code, record, after),
            )
        else:
            self.status_code(code, row, after)

    def into_report(self, rows: list[dict], after: Callable) -> None:
        """Put these expenses into one report, all with one booking. It is asked once which one."""
        session = self.session
        if problem := self.not_free(rows):
            self.say(problem, "warn")
            after(None)
            return

        def new() -> None:
            start, end = period_of(rows)
            lines = [{"expense": Choice(str(r["expense_id"]), expense_label(r), r)} for r in rows]
            self.app.push_screen(ExpenseReportScreen({"start_date": start, "end_date": end}, lines), after)

        def prepare() -> list[Choice]:
            session.masters.reload("draft_reports")  # somebody may just have created or submitted one
            return session.masters.choices("draft_reports")

        def ready(reports: list[Choice]) -> None:
            def chosen(number: str | None) -> None:
                if number is None:
                    after(None)
                elif number == "new":
                    new()
                else:
                    self.job(lambda: self.put_into(number, rows), self.shown(after))

            if reports:
                actions = [("new", t("Neuer Bericht")), *((c.id, c.label) for c in reports)]
                self.app.push_screen(MenuDialog(t("In welchen Bericht?"), actions), chosen)
            else:
                new()

        self.job(prepare, ready)

    def not_free(self, rows: list[dict]) -> str:
        """Why these rows cannot go into a report."""
        if any(module_of(self.module, row).key != "ze_expenses" for row in rows):
            return t("In einen Bericht legen lassen sich nur Auslagen")
        if bound := [row for row in rows if row.get("report_id")]:
            return t("Schon in einem Bericht: {}", "; ".join(map(expense_label, bound)))
        return ""

    def put_into(self, report_id: str, rows: list[dict]) -> Plan:
        report = load_record(self.session, MODULES["ze_reports"], {"report_id": report_id})
        lines = [{"expense": Choice(str(r["expense_id"]), expense_label(r), r)} for r in rows]
        return add_plan(report, lines, self.session.company)

    def shown(self, after: Callable) -> Callable[[Plan], None]:
        """Goes on with the preview of a plan about a report."""
        return lambda plan: self.app.push_screen(PreviewScreen(plan, MODULES["ze_reports"]), after)

    def add_expenses(self, row: dict, after: Callable) -> None:
        """The expenses in no report yet, to be put into this one."""
        session = self.session

        def ready(found: tuple[dict, list[Choice]]) -> None:
            report, free = found
            if not free:
                self.say(t("Es gibt keine Auslage ohne Bericht"), "warn")
                after(None)
                return
            self.app.push_screen(AddExpensesScreen(report, free), after)

        self.job(
            lambda: (load_record(session, self.module, row), session.masters.choices("open_expenses")),
            ready,
            t("Auslagen ohne Bericht werden gesucht ..."),
        )

    def enter_expense(self, report: dict, after: Callable) -> None:
        """A new expense that goes straight into this report."""
        if report.get("status") not in OPEN_REPORTS:
            self.say(t("Der Bericht ist eingereicht und nimmt keine Auslagen mehr auf"), "warn")
            return
        values: dict = {"report": Choice(str(report["report_id"]), report_label(report), report)}
        first, last = (str(report.get(key) or "")[:10] for key in ("start_date", "end_date"))
        if not first <= parse_date("today").isoformat() <= (last or "9999"):
            values["date"] = None  # today would be refused, and any other day only a guess
        self.app.push_screen(form_screen("ze_expense", values), after)

    def remove_expense(self, report_id: str, after: Callable, expense_id: str = "") -> None:
        """Take an expense out of its report. In the report itself the person chooses which."""
        session = self.session

        def ready(report: dict) -> None:
            rows = rows_of(report)

            def chosen(number: str | None) -> None:
                row = next((r for r in rows if str(r["expense_id"]) == number), None)
                if row is None:
                    after(None)
                    return
                self.job(lambda: remove_plan(report, row, session.company), self.shown(after))

            if expense_id:
                chosen(expense_id)
            elif rows:
                actions = [(str(r["expense_id"]), expense_label(r)) for r in rows]
                self.app.push_screen(MenuDialog(t("Welche Auslage herausnehmen?"), actions), chosen)
            else:
                self.say(t("Der Bericht hat keine Auslagen"), "warn")
                after(None)

        self.job(lambda: load_record(session, MODULES["ze_reports"], {"report_id": report_id}), ready)

    def submit(self, row: dict, after: Callable) -> None:
        """Hand a report in."""
        session = self.session

        def prepare() -> tuple[dict, dict]:
            report = load_record(session, self.module, row)
            return report, submit_values(report, session.masters)

        def ready(found: tuple[dict, dict]) -> None:
            if not rows_of(found[0]):
                self.say(t("Der Bericht hat keine Auslagen"), "warn")
                after(None)
                return
            self.app.push_screen(SubmitScreen(*found), after)

        self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    def decide(self, code: str, row: dict, after: Callable) -> None:
        """Approve a report, send it back, or take a recorded reimbursement of it back."""
        session = self.session

        def fetch() -> dict:
            return load_record(session, MODULES["ze_reports"], row)

        if code == "reject":
            self.job(fetch, lambda report: self.app.push_screen(RejectScreen(report), after))
        elif code == "approve":
            self.job(lambda: approve_plan(fetch(), session.masters, session.company), self.shown(after))
        else:

            def paid() -> dict:
                report = fetch()
                to_cancel(report)  # says at once why not, instead of after the form
                return report

            self.job(paid, lambda report: self.app.push_screen(CancelScreen(report), after))

    def reimburse(self, row: dict, after: Callable) -> None:
        """Ask when and from which account the money went back."""
        session = self.session

        def prepare() -> tuple[dict, dict]:
            report = load_record(session, MODULES["ze_reports"], row)
            to_pay(report)  # says at once why not, instead of after the form
            return report, reimburse_values(report, session.masters)

        def ready(found: tuple[dict, dict]) -> None:
            self.app.push_screen(ReimburseScreen(*found), after)

        self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    # --- advances and trips of Zoho Expense ---

    def take_step(self, module: Module, code: str, row: dict, after: Callable) -> None:
        """Hand an advance or a trip in, decide about it, or end it."""
        session, source = self.session, advances if module.key == "ze_advances" else trips
        masters, company = session.masters, session.company
        title = show(row.get(module.name_field)) or module.single

        def fetch() -> dict:
            return load_record(session, module, row)

        def make(record: dict, values: dict) -> Plan:
            if code == "submit":
                return source.submit_plan(record, values, company)
            if code == "reject":
                return source.reject_plan(record, values, masters, company)
            if code == "back":
                return advances.give_back_plan(record, values, company)
            return trips.cancel_plan(record, values, company)

        def prepare() -> tuple[dict, dict]:
            record = fetch()
            if code == "back":  # says at once why not, instead of after the form
                advances.to_give_back(record)
            if code == "cancel":
                trips.to_cancel(record)
            return record, submit_values(record, masters) if code == "submit" else {}

        def ready(found: tuple[dict, dict]) -> None:
            record, values = found
            form = {"back": advances.GIVE_BACK, "cancel": trips.CANCEL}.get(code)
            form = form or (source.SUBMIT if code == "submit" else source.REJECT)
            facts = (advances.about_advance if source is advances else trips.about_trip)(record)
            screen = StepScreen(form, f"{title}: {form.title}", facts, lambda typed, _: make(record, typed), values)
            self.app.push_screen(screen, after)

        if code == "approve":
            self.job(
                lambda: source.approve_plan(fetch(), masters, company),
                lambda plan: self.app.push_screen(PreviewScreen(plan, module), after),
            )
        else:
            self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    def use_advances(self, row: dict, after: Callable) -> None:
        """Set advances off against this report. The only one that fits is already filled in."""
        session = self.session

        def prepare() -> tuple[dict, list[Choice]]:
            report = load_record(session, MODULES["ze_reports"], row)
            return report, session.masters.choices("open_advances", {"_report": report})

        def ready(found: tuple[dict, list[Choice]]) -> None:
            report, free = found
            if not free:
                who, code = report.get("submitter_name") or "", report.get("currency_code") or ""
                self.say(t("Kein offener Vorschuss von {} in {}", who, code), "warn")
                after(None)
                return
            screen = StepScreen(
                advances.APPLY,
                t("{}: Vorschuss verrechnen", show(report.get("report_name"))),
                advances.about_report(report),
                lambda _, lines: advances.apply_plan(report, lines, session.company),
                {"_report": report},
                [{"advance": free[0]}] if len(free) == 1 else [],
            )
            self.app.push_screen(screen, after)

        self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    def use_advance(self, row: dict, after: Callable) -> None:
        """Set this advance off against a report of the same person. It is asked which one, if there are several."""
        session = self.session

        def prepare() -> tuple[Choice, list[Choice]]:
            advance = load_record(session, MODULES["ze_advances"], row)
            session.masters.reload("draft_reports")  # somebody may just have created or submitted one
            reports = [c for c in session.masters.choices("draft_reports") if advance_fits(advance, c.data)]
            return Choice(str(advance["advance_payment_id"]), advance_label(advance), advance), reports

        def ready(found: tuple[Choice, list[Choice]]) -> None:
            advance, reports = found

            def plan(number: str) -> Plan:
                report = load_record(session, MODULES["ze_reports"], {"report_id": number})
                return advances.apply_plan(report, [{"advance": advance}], session.company)

            def chosen(number: str | None) -> None:
                if number is None:
                    after(None)
                else:
                    self.job(lambda: plan(number), self.shown(after))

            if not reports:
                who, code = advance.data.get("user_name") or "", advance.data.get("currency_code") or ""
                self.say(t("Kein Bericht von {} in {}, der nicht eingereicht ist", who, code), "warn")
                after(None)
            elif len(reports) == 1:
                chosen(reports[0].id)
            else:
                actions = [(c.id, c.label) for c in reports]
                self.app.push_screen(MenuDialog(t("Mit welchem Bericht verrechnen?"), actions), chosen)

        self.job(prepare, ready)

    def release_advance(self, module: Module, row: dict, after: Callable) -> None:
        """Take an advance back out of a report, from either side. If there are several, the person chooses."""
        session = self.session

        def prepare() -> tuple[dict, list[dict]]:
            record = load_record(session, module, row)
            if module.key == "ze_reports":
                return record, advances.rows_in(record)
            return record, [r for r in record.get("expense_reports") or [] if r.get("report_id")]

        def ready(found: tuple[dict, list[dict]]) -> None:
            record, rows = found

            def plan(other: dict) -> Plan:
                if module.key == "ze_reports":
                    return advances.release_plan(record, other, session.company)
                report = load_record(session, MODULES["ze_reports"], {"report_id": str(other["report_id"])})
                return advances.release_plan(report, record, session.company)

            def chosen(number: str | None) -> None:
                if number is None:
                    after(None)
                else:
                    self.job(lambda: plan(rows[int(number)]), self.shown(after))

            def name(other: dict) -> str:
                if module.key == "ze_reports":
                    return advance_label({"currency_code": record.get("currency_code"), **other})
                return f"{other.get('report_number') or ''} {other.get('report_name') or ''}".strip()

            if not rows:
                self.say(t("Hier ist kein Vorschuss verrechnet"), "warn")
                after(None)
            elif len(rows) == 1:
                chosen("0")
            else:
                self.app.push_screen(
                    MenuDialog(t("Welche Verrechnung lösen?"), [(str(i), name(r)) for i, r in enumerate(rows)]), chosen
                )

        self.job(prepare, ready)

    def ask_month(self, rows: list[dict], then: Callable[[Month], None]) -> None:
        """One month for all of these journals. The one after the newest of them stands first."""
        newest = max(Month.of(row["journal_date"]) for row in rows)
        months = [newest.plus(n) for n in range(1, 7)]

        def chosen(number: str | None) -> None:
            if number is not None:
                then(months[int(number)])

        actions = [(str(i), month.title) for i, month in enumerate(months)]
        self.app.push_screen(MenuDialog(t("Für welchen Monat anlegen?"), actions), chosen)

    def once_more(self, module: Module, row: dict, month: Month, after: Callable) -> None:
        """The form with this journal in it, moved to another month."""
        session, seen, place = self.session, self.rows, self.place

        def texts(rows: list[dict]) -> list[str]:
            return [str(r.get(key) or "") for r in rows for key in ("reference_number", "notes")]

        def prepare() -> tuple[dict, tuple[dict, list[dict]]]:
            record = load_record(session, module, row)
            # November is the same word in German and English, the other journals tell which one is meant
            code = spoken(texts([record])) or spoken(texts(seen))
            code = code or spoken(texts(load_page(session, module, Query()).rows)) or language()
            return record, for_month(record, month, session.masters, code)

        def ready(found: tuple[dict, tuple[dict, list[dict]]]) -> None:
            record, (values, lines) = found
            origin = t(
                "nach {} vom {} über {} {}",
                record.get("entry_number"),
                show_date(record.get("journal_date")),
                show_amount(record.get("total")),
                record.get("currency_code") or "",
            )
            self.app.push_screen(FormScreen(module.form, values, lines, origin=origin, place=place), after)

        self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    def to_invoice(self, module: Module, row: dict, after: Callable) -> None:
        """The invoice form with this quote in it, or with what is still open of this order."""
        session = self.session

        def prepare() -> tuple[dict, tuple[dict, list[dict]]]:
            record = load_record(session, module, row)
            before = session.masters.last("invoice", str(record.get("customer_id")), 2)
            make = from_salesorder if module.key == "salesorders" else from_estimate
            return record, make(record, before, session.masters)

        def ready(found: tuple[dict, tuple[dict, list[dict]]]) -> None:
            record, (values, lines) = found
            self.app.push_screen(FormScreen("invoice", values, lines, origin=origin_of(module, record)), after)

        self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    def to_order(self, module: Module, row: dict, after: Callable) -> None:
        """The form of a sales order with this quote in it."""
        session = self.session

        def prepare() -> tuple[dict, tuple[dict, list[dict]]]:
            record = load_record(session, module, row)
            before = session.masters.last("salesorder", str(record.get("customer_id")))
            return record, order_from_estimate(record, before, session.masters)

        def ready(found: tuple[dict, tuple[dict, list[dict]]]) -> None:
            record, (values, lines) = found
            self.app.push_screen(FormScreen("salesorder", values, lines, origin=origin_of(module, record)), after)

        self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    def to_bill(self, module: Module, row: dict, after: Callable) -> None:
        """The form of a bill with what is still open of this order in it."""
        session = self.session

        def prepare() -> tuple[dict, tuple]:
            record = load_record(session, module, row)
            if problem := order_to_bill(record):
                raise InputError(problem)
            proposal = session.masters.bill_from_order(str(record[module.id_field]))
            return record, from_order(record, proposal, session.masters)

        def ready(found: tuple[dict, tuple]) -> None:
            record, (form, values, lines) = found
            self.app.push_screen(FormScreen(form, values, lines, origin=origin_of(module, record)), after)

        self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    def take_back(self, module: Module, row: dict, after: Callable) -> None:
        """The form of a credit with this invoice or bill in it."""
        session = self.session

        def prepare() -> tuple[dict, tuple[dict, list[dict]]]:
            record = load_record(session, module, row)
            return record, credit_for(module, record, session.masters)

        def ready(found: tuple[dict, tuple[dict, list[dict]]]) -> None:
            record, (values, lines) = found
            form = CREDIT_FORMS[module.key]
            self.app.push_screen(FormScreen(form, values, lines, origin=origin_of(module, record)), after)

        self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    def set_off(self, module: Module, row: dict, after: Callable) -> None:
        """Set a credit off. The document it names, or the only open one, is already filled in."""
        session, offset = self.session, OFFSETS[module.key]
        doc, party, wanted = offset.doc, offset.party, offset.form.lines[0].lookup

        def prepare() -> tuple[dict, list[Choice]]:
            record = load_record(session, module, row)
            who = Choice(str(record[f"{party}_id"]), "")
            found = session.masters.choices(wanted, {party: who})
            return record, [c for c in found if c.data.get("currency_code") == record.get("currency_code")]

        def ready(found: tuple[dict, list[Choice]]) -> None:
            record, choices = found
            if not choices:
                name, code = record.get(f"{party}_name"), record.get("currency_code")
                self.say(t("{} hat keine offene Rechnung in {}", name, code), "warn")
                after(None)
                return
            named = [c for c in choices if c.data.get(f"{doc}_number") == record.get("reference_number")]
            fits = named or choices
            line = {doc: fits[0]} if len(fits) == 1 else None
            self.app.push_screen(SetOffScreen(module, record, line), after)

        self.job(prepare, ready, t("Auswahllisten werden geladen ..."))

    def undo_set_off(self, module: Module, row: dict, after: Callable) -> None:
        """Take one invoice or bill back out of a credit."""
        session, offset = self.session, OFFSETS[module.key]

        def prepare() -> tuple[dict, list[dict]]:
            record = load_record(session, module, row)
            return record, set_off_rows(module, record, session.masters)

        def ready(found: tuple[dict, list[dict]]) -> None:
            record, rows = found

            def chosen(number: str | None) -> None:
                if number is None:
                    after(None)
                    return
                try:
                    plan = undo_plan(module, record, rows[int(number)], session.company)
                except InputError as exc:
                    self.say(str(exc), "error")
                    after(None)
                    return
                self.app.push_screen(PreviewScreen(plan, module), after)

            if not rows:
                self.say(t("Diese Gutschrift ist mit keiner Rechnung verrechnet"), "warn")
                after(None)
            elif len(rows) == 1:
                chosen("0")
            else:
                code = record.get("currency_code") or ""
                actions = [
                    (str(i), f"{r.get(f'{offset.doc}_number')}, {show_amount(r.get('amount'))} {code}")
                    for i, r in enumerate(rows)
                ]
                self.app.push_screen(MenuDialog(t("Welche Verrechnung lösen?"), actions), chosen)

        self.job(prepare, ready)

    def refund(self, module: Module, row: dict, after: Callable) -> None:
        """Pay out what is left of a credit note, or enter what a vendor has paid back."""
        session = self.session

        def prepare() -> tuple[dict, dict]:
            record = load_record(session, module, row)
            return record, refund_values(module, record, session.masters)

        self.job(
            prepare,
            lambda found: self.app.push_screen(RefundScreen(module, *found), after),
            t("Auswahllisten werden geladen ..."),
        )

    def one_refund(self, module: Module, row: dict, after: Callable, title: str, then: Callable) -> None:
        """Go on with the refund of this credit. If there are several, the person chooses."""
        session = self.session

        def prepare() -> tuple[dict, list[dict]]:
            record = load_record(session, module, row)
            return record, refunds_of(module, record, session.masters)

        def ready(found: tuple[dict, list[dict]]) -> None:
            record, rows = found

            def chosen(number: str | None) -> None:
                if number is None:
                    after(None)
                    return
                self.job(
                    lambda: refund_record(module, record, rows[int(number)], session.masters),
                    lambda refund: then(record, refund),
                )

            if not rows:
                self.say(t("Von dieser Gutschrift ist nichts erstattet"), "warn")
                after(None)
            elif len(rows) == 1:
                chosen("0")
            else:
                self.app.push_screen(MenuDialog(title, [(str(i), refund_text(r)) for i, r in enumerate(rows)]), chosen)

        self.job(prepare, ready)

    def change_refund(self, module: Module, row: dict, after: Callable) -> None:
        session = self.session

        def then(record: dict, refund: dict) -> None:
            self.job(
                lambda: refund_values(module, record, session.masters, refund),
                lambda values: self.app.push_screen(RefundScreen(module, record, values, refund), after),
                t("Auswahllisten werden geladen ..."),
            )

        self.one_refund(module, row, after, t("Welche Erstattung ändern?"), then)

    def delete_refund(self, module: Module, row: dict, after: Callable) -> None:
        def done(outcome: Outcome | None) -> None:
            # it is the refund that has gone, the credit is still there
            after(outcome and replace(outcome, gone=False))

        def then(record: dict, refund: dict) -> None:
            plan = refund_undo_plan(module, record, refund, self.session.company)
            self.app.push_screen(PreviewScreen(plan, module), done)

        self.one_refund(module, row, after, t("Welche Erstattung löschen?"), then)

    def write_mail(self, module: Module, row: dict, after: Callable, form: FormSpec = MAIL) -> None:
        """The mail as Zoho has prepared it, to be checked and sent."""

        def fetch() -> tuple[dict, dict]:
            record = load_record(self.session, module, row)
            return record, fetch_draft(self.session.client, module, str(row[module.id_field]), form)

        self.job(
            fetch,
            lambda found: self.app.push_screen(MailScreen(module, *found, form), after),
            t("Zoho bereitet die Mail vor ..."),
        )

    def first_receipt(self, module: Module, record: dict, after: Callable) -> None:
        """Ask for the missing file, unless one has come in since the list was loaded."""
        if record.get("documents"):
            self.app.push_screen(ReceiptScreen(module, record), lambda _=None: after(True))
        else:
            attach(self, module, record, after)

    def start_code(self, module: Module, code: str, record: dict, after: Callable) -> None:
        session, copy = self.session, code == "3"
        try:
            if code == "4":
                self.app.push_screen(PreviewScreen(delete_plan(module, record, session.company), module), after)
                return
            form = form_for(module, record, copy)
        except InputError as exc:
            self.say(str(exc), "error")
            after(None)
            return

        def fetch() -> tuple[dict, list[dict]]:
            whole = own_fields(form, session.masters) if form.key == "fixedasset" else form
            return load(whole, record, session.masters, copy)

        def open_form(loaded: tuple[dict, list[dict]]) -> None:
            self.app.push_screen(form_screen(form.key, *loaded, old=None if copy else record), after)

        self.job(fetch, open_form, t("Auswahllisten werden geladen ..."))

    def status_code(self, name: str, row: dict, after: Callable) -> None:
        module = module_of(self.module, row)
        action = next(a for a in module.actions if a.key == name)

        def ready(record: dict) -> None:
            try:
                plan = status_plan(module, action, record, self.session.company)
            except InputError as exc:
                self.say(str(exc), "error")
                after(None)
                return
            self.app.push_screen(PreviewScreen(plan, module), after)

        self.job(lambda: load_record(self.session, module, row), ready)

    def pay(self, record: dict, after: Callable) -> None:
        """Payment form with this bill or invoice already in it."""
        module, masters = module_of(self.module, record), self.session.masters
        form = "vendorpayment" if module.key == "bills" else "customerpayment"
        self.job(
            lambda: payment_for(module, record, masters),
            lambda made: self.app.push_screen(FormScreen(form, *made), after),
        )

    def action_list(self, module: Module, row: dict) -> list[tuple[str, str]]:
        out = [("statement", t("Kontoauszug"))] if module.key == "bankaccounts" else []
        if row.get("uncategorized_transactions"):
            out.append(("lines", t("Offene Bankumsätze")))
        if module.key == "bankaccounts":
            out += [
                ("import", t("Kontoauszug einlesen")),
                ("unimport", t("Letzten Kontoauszug zurücknehmen")),
                ("reconcile", t("Konto abstimmen")),
            ]
        if is_open(row) or (module.key == "banklines" and not row):
            out.append(("Z", t(CODES["Z"])))
        if is_open(row):
            out += [("line", t("Neue Buchung dazu")), ("exclude", t("Ausschließen"))]
        if is_excluded(row):
            out.append(("restore", t("Wieder öffnen")))
        if module.key == "banktransactions" and is_linked(row):
            out.append(("release", t("Zuordnung zum Bankumsatz lösen")))
        out.append(("5", t("Anzeigen")))
        if module.key in ACCOUNTS:
            out.append(("6", t("Kontoübersicht")))
        if self.has_form(module, row):
            out.append(("2", t("Ändern")))
        if self.has_form(module, row, copy=True):
            out.append(("3", t("Kopieren")))
        if module.key == "journals":
            out.append(("N", t("Für den nächsten Monat anlegen")))
        if module.key == "ze_reports" and row.get("status") in OPEN_REPORTS:
            out += [
                ("new", t("Neue Auslage")),
                ("add", t("Auslagen hinzufügen")),
                ("remove", t("Auslage herausnehmen")),
                ("submit", t("Einreichen")),
            ]
        if module.key == "ze_reports" and (not row or advances.can_change(row)):
            out.append(("V", t("Vorschuss verrechnen")))
            # The real list says nothing about advances. Then it is offered, and the record tells whether there is one.
            if row and (advanced(row) or "advance_total" not in row):
                out.append(("release_advance", t("Vorschuss lösen")))
        if module.key in ("ze_advances", "ze_trips"):
            out += self.expense_steps(module, row)
        if module.key == "ze_reports":
            status = row.get("status")
            if status in ("submitted", "rejected"):
                out.append(("approve", t("Genehmigen")))
            if status == "approved" or not row:
                out.append(("E", t("Auslagen erstatten")))
            if status in ("submitted", "approved"):
                out.append(("reject", t("Zurückweisen")))
            if status == "reimbursed":
                out.append(("unpay", t("Erstattung zurücknehmen")))
        if module.key == "ze_expenses" and not row.get("report_id"):
            out.append(("B", t(CODES["B"])))
        elif module.key == "ze_expenses" and row.get("status") not in LOCKED:
            out.append(("remove", t("Aus dem Bericht nehmen")))
        if module.key == "projects":  # the list does not say whether there are any tasks
            out.append(("task", t("Neue Aufgabe")))
            if row.get("tasks", True):
                out += [("task2", t("Aufgabe ändern")), ("task4", t("Aufgabe löschen"))]
            out.append(("people", t("Mitarbeiter und Sätze")))
        if module.key == "fixedassets" and row.get("status") in IN_USE:
            out += [("sell", t("Verkaufen")), ("writeoff", t("Ausbuchen"))]
        if module.key == "currencies" and not row.get("is_base_currency"):
            out += [("rate", t("Neuer Kurs")), ("rate2", t("Kurs ändern")), ("rate4", t("Kurs löschen"))]
        out += [(a.key, a.title) for a in module.actions if a.fits(row)]
        if module.key in ("bills", "invoices") and unpaid(row):
            out.append(("pay", t("Zahlung erfassen")))
        if module.key in CREDIT_FORMS and row and row.get("status") not in ("draft", "void"):
            out.append(("credit", t("Gutschrift dazu erfassen")))
        if module.key in OFFSETS and (unpaid(row) or not row):  # without a row: what the list can do at all
            out += [("V", t(CODES["V"])), ("E", t("Erstattung erfassen"))]
        used = (to_decimal(row.get("total")) or 0) > (to_decimal(row.get("balance")) or 0)
        if module.key in OFFSETS and used and row.get("status") not in ("draft", "void"):
            if row.get(OFFSETS[module.key].shown, True):  # the list does not say what has used it
                out.append(("undo", t("Verrechnung lösen")))
        if refunded(module, row):
            out += [("refund2", t("Erstattung ändern")), ("refund4", t("Erstattung löschen"))]
        if module.attachment:
            out.append(("8", self.receipt_word()))
        if module.pdf:
            out.append(("pdf", t("PDF speichern")))
        if module.mail and not is_void(row):
            out.append(("7", t(CODES["7"])))
        if module.key == "estimates" and row.get("status") != "invoiced":
            out += [("A", t(CODES["A"])), ("R", t(CODES["R"]))]
        if module.key == "salesorders" and (not row or not order_to_invoice(row)):
            out.append(("R", t(CODES["R"])))
        if module.key == "purchaseorders" and (not row or not order_to_bill(row)):
            out.append(("R", t("In Eingangsrechnung umwandeln")))
        if module.key in ("customers", "projects"):
            out.append(("hours", t("Stunden abrechnen")))
        if module.key == "invoices" and (unpaid(row) or not row):
            out.append(("9", t("Zahlungserinnerung senden")))
        # among the bookings of the bank only what has a form here belongs to this list
        partly = module.key in ("banktransactions", "ze_reports", "ze_advances", "ze_trips", "taxes")
        can_go = not partly or self.has_form(module, row)
        if module.key == "fixedassets" and row:
            can_go = disposable(row)
        if module.deletable and can_go:
            out.append(("4", t("Löschen")))
        return out

    @staticmethod
    def expense_steps(module: Module, row: dict) -> list[tuple[str, str]]:
        """What can be done with an advance or a trip, by where it stands."""
        status, advance = row.get("status"), module.key == "ze_advances"
        used = advance and advances.is_applied(row)
        out = [("submit", t("Einreichen"))] if status in OPEN_REPORTS else []
        if status in ("submitted", "rejected"):
            out.append(("approve", t("Genehmigen")))
        if status in ("submitted", "approved") and not used:
            out.append(("reject", t("Zurückweisen")))
        if advance and (not row or advances.is_free(row)):
            out.append(("V", t("Mit Bericht verrechnen")))
        if used:
            out.append(("release_advance", t("Vom Bericht lösen")))
        if advance and advances.is_free(row):
            out.append(("back", t("Rückzahlung erfassen")))
        if not advance and row and status not in TRIP_OVER:
            out.append(("advance", t("Vorschuss dazu erfassen")))
        if not advance and status in ("submitted", "approved", "rejected"):
            out.append(("cancel", t("Reise stornieren")))
        return out

    @staticmethod
    def has_form(module: Module, row: dict, copy: bool = False) -> bool:
        """Whether this row can be changed or copied. Without a row: what the list can do at all."""
        if not row:
            return module.form in FORMS
        try:
            return bool(form_for(module, row, copy))
        except InputError:
            return False

    def receipt_word(self) -> str:
        return t("Beleg anhängen") if self.module.key == "noreceipt" else t(CODES["8"])

    def open_actions(self, row: dict, after: Callable) -> None:
        module = module_of(self.module, row)

        def chosen(code: str | None) -> None:
            if code == "pay":
                self.job(lambda: load_record(self.session, module, row), lambda record: self.pay(record, after))
            elif code == "pdf":
                self.save_pdf(module, row)
            elif code == "statement":
                self.open_statement(row)
            elif code == "credit":
                self.take_back(module, row, after)
            elif code == "undo":
                self.undo_set_off(module, row, after)
            elif code == "new":
                self.enter_expense(row, after)
            elif code == "add":
                self.add_expenses(row, after)
            elif code == "remove" and module.key == "ze_expenses":
                self.remove_expense(str(row["report_id"]), after, str(row["expense_id"]))
            elif code == "remove":
                self.remove_expense(str(row["report_id"]), after)
            elif module.key in ("ze_advances", "ze_trips") and code in EXPENSE_STEPS:
                self.take_step(module, code, row, after)
            elif code == "release_advance":
                self.release_advance(module, row, after)
            elif code == "advance":
                trip = Choice(str(row["trip_id"]), trip_label(row), row)
                self.app.push_screen(FormScreen("ze_advance", {"trip": trip}), after)
            elif code == "submit":
                self.submit(row, after)
            elif code in ("approve", "reject", "unpay"):
                self.decide(code, row, after)
            elif code == "refund2":
                self.change_refund(module, row, after)
            elif code == "refund4":
                self.delete_refund(module, row, after)
            elif code == "lines":
                self.app.push_screen(ListScreen(LISTS["banklines"], Query(text=str(row["account_name"]))), after)
            elif code in ("import", "unimport", "reconcile"):
                self.app.open_account(code, row, after)
            elif code == "line":
                self.app.open_line(row, after, new=True)
            elif code in STEPS:
                STEPS[code](self, row, after)
            elif code == "hours":
                bill_hours(self, after, **{module.id_field: str(row[module.id_field])})
            elif code in ("exclude", "restore", "release"):
                self.change_line(code, module, row, after)
            elif code:
                self.run_code(code, row, after)

        self.month, self.place = None, ""  # a run that broke off may have left them
        name = show(row.get(module.name_field))
        self.app.push_screen(MenuDialog(f"{module.single} {name}", self.action_list(module, row)), chosen)

    def change_line(self, code: str, module: Module, row: dict, after: Callable) -> None:
        """A line of the bank that needs no booking, or one that shall wait for another."""
        session = self.session

        def prepare() -> Plan:
            if code == "release":
                return release_plan(row, load_record(session, module, row), session.client, session.company)
            return (exclude_plan if code == "exclude" else restore_plan)(row, session.company)

        self.job(prepare, lambda plan: self.app.push_screen(PreviewScreen(plan, MODULES["banktransactions"]), after))

    def open_statement(self, row: dict) -> None:
        self.app.open_statement(Choice(str(row["account_id"]), str(row.get("account_name") or ""), row))

    def save_pdf(self, module: Module, row: dict) -> None:
        session = self.session

        def fetch():
            content, name = session.client.get_file(
                module.record_path().format(id=row[module.id_field]), {"accept": "pdf"}, module.product
            )
            path = free_path(session.settings.export_path, name or f"{row.get(module.name_field) or module.single}.pdf")
            path.write_bytes(content)
            return path

        self.job(fetch, lambda path: self.say(t("Gespeichert: {}", path), "good"), t("PDF wird geholt ..."))


SORT = key("s", "sort", "Sortierung", "S")  # Textual takes no bindings from a class that is no widget


class Sortable:
    """Key S, or a click on a heading. The same column once more turns the order around."""

    loaded: Table | None = None  # as it came
    table_: Table | None = None  # as it stands on the screen
    order: tuple[str, bool] | None = None  # the column it is sorted by, True is downwards
    remark = ""  # what one has to know about the order

    def put(self, table: Table) -> None:
        """Show a table, in the order chosen before."""
        self.loaded = table
        if self.order and self.order[0] not in [c.key for c in table.columns]:
            self.order = None  # the months of another period
        self.places = table.ranking(*self.order) if self.order else [*range(len(table.rows))]
        self.table_ = table.arranged(*self.order) if self.order else table
        self.draw()

    def draw(self) -> None:
        fill_table(self.query_one("#table", DataTable), self.table_)

    def unsorted(self) -> Table | None:
        """The table to be sorted, or None after saying why there is nothing to sort."""
        if self.working:
            self.say(t("Bitte warten, es läuft noch eine Abfrage"), "warn")
        elif not self.loaded or not self.loaded.rows:
            self.say(t("Die Liste ist leer"), "warn")
        else:
            return self.loaded
        return None

    def now(self) -> tuple[str, bool] | None:
        """The column the rows are sorted by at the moment, and whether downwards."""
        return self.order

    def sort_by(self, column: Column | None, down: bool = False) -> None:
        self.order = (column.key, down) if column else None
        self.query_one("#table", DataTable).move_cursor(row=0)
        self.put(self.loaded)
        if not self.loaded.notes:  # a warning about the figures is worth more
            self.say_order(column, down)

    def action_sort(self) -> None:
        if (table := self.unsorted()) is None:
            return
        shown = [str(c.key.value) for c in self.query_one("#table", DataTable).ordered_columns]
        headed = replace(table, order=self.now())
        columns = [(c.key, headed.heading(i)) for i, c in enumerate(table.columns) if c.key in shown]
        if self.table_ and self.order:
            columns.append(("", t("Ursprüngliche Reihenfolge")))
        self.app.push_screen(
            MenuDialog(t("Sortieren"), columns), lambda key: self.turn(table, key) if key is not None else None
        )

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        if event.column_key.value != "mark" and (table := self.unsorted()) is not None:
            self.turn(table, str(event.column_key.value))

    def turn(self, table: Table, key: str) -> None:
        column, now = next((c for c in table.columns if c.key == key), None), self.now()
        self.sort_by(column, bool(column) and (not now[1] if now and now[0] == key else falls(column)))

    def say_order(self, column: Column | None, down: bool) -> None:
        if not column:
            self.say(t("Ursprüngliche Reihenfolge"))
            return
        text = t("Sortiert nach {}, absteigend", column.title) if down else t("Sortiert nach {}", column.title)
        self.say(text + self.remark)


class Marking(Sortable):
    """Rows to be marked with X or the space bar. The marks stay with their rows when these are sorted."""

    found: list[dict] = []
    marked: set[int] = set()  # places in found

    def refusal(self, row: dict) -> str:
        """Why this row cannot be marked, or nothing."""
        return ""

    def show_sums(self) -> None:
        """What the marked rows come to."""

    def chosen(self) -> list[dict]:
        return [self.found[i] for i in sorted(self.marked)]

    def draw(self) -> None:
        fill_table(self.query_one("#table", DataTable), self.table_, marks=True)
        for number, place in enumerate(self.places):
            if place in self.marked:
                self.mark(number)
        self.show_sums()

    def mark(self, row: int) -> None:
        text = Text("X" if self.places[row] in self.marked else " ", style="bold yellow")
        self.query_one("#table", DataTable).update_cell(str(row), "mark", text)

    def on_key(self, event) -> None:
        table = self.query_one("#table", DataTable)
        if not table.has_focus or not self.found:
            return
        row = table.cursor_row
        if (event.character or "").upper() == "X" or event.key == "space":
            if problem := self.refusal(self.found[self.places[row]]):
                self.say(problem, "warn")
            else:
                self.marked = self.marked ^ {self.places[row]}
                self.mark(row)
                self.show_sums()
                table.move_cursor(row=min(row + 1, len(self.found) - 1))
            event.stop()

    def mark_all(self) -> None:
        """All of them, or none if all are marked already."""
        every = set(range(len(self.found)))
        self.marked = set() if self.marked == every else every
        for row in every:
            self.mark(row)
        self.show_sums()


class ListScreen(Sortable, RecordActions, BaseScreen):
    """A list of one module with codes in front of its rows."""

    BINDINGS = [
        *key("f5", "reload", "Neu laden", "ctrl+r"),
        *key("f6", "new", "Neu"),
        *key("f7", "query", "Suchen", "ctrl+f"),
        *SORT,
        *key("f8", "more", "Mehr", "ctrl+b"),
        *key("f9", "actions", "Aktionen", "ctrl+a"),
        *key("f10", "receipts", "Belege", "ctrl+t"),
        *key("ctrl+e", "export", "Export"),
    ]

    def __init__(self, module: Module, query: Query | None = None):
        super().__init__()
        self.module, self.query_ = module, query or Query()
        if module.months:
            today = date.today()
            self.query_.start = spans(today, module.months - 1)[0][0].isoformat()
            self.query_.end = today.isoformat()
        self.rows: list[dict] = []
        self.codes: dict[int, str] = {}
        self.last: Listing | None = None  # loaded last, the next rows follow it
        self.more, self.dropped = False, 0
        self.used: list[int] = []
        self.batch = 0  # journals that code N works through

    def headline(self) -> str:
        query, parts = self.query_, [self.module.title]
        if self.module.filters and query.filter_index:
            parts.append(self.module.filters[query.filter_index][0])
        if query.start or query.end:
            parts.append(t("{} bis {}", show_date(query.start) or "...", show_date(query.end) or "..."))
        if query.text:
            parts.append(f'"{query.text}"')
        return " | ".join(parts)

    def body(self) -> list:
        return [
            DataTable(id="table", cursor_type="row", zebra_stripes=True),
            Static(id="sums"),
            Static(self.code_line(), id="codes"),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#table").focus()
        self.action_reload()

    def code_line(self) -> str:
        codes = {code for part in parts_of(self.module) for code, _ in self.action_list(part, {})} & set(CODES)
        enter = {
            "bankaccounts": t("Enter öffnet den Kontoauszug"),
            "banklines": t("Enter ordnet zu, F6 bucht neu"),
        }.get(self.module.key, t("Enter führt aus"))
        words = {**{c: t(CODES[c]) for c in codes}, "8": self.receipt_word()}
        if self.module.key == "purchaseorders":
            words["R"] = t("In Eingangsrechnung umwandeln")
        if self.module.key == "ze_reports":
            words |= {"E": t("Auslagen erstatten"), "V": t("Vorschuss verrechnen")}
        if self.module.key == "ze_advances":
            words["V"] = t("Mit Bericht verrechnen")
        return t("Codes: ") + "  ".join(f"{c} {words[c]}" for c in sorted(codes)) + t("  X Markieren. {}", enter)

    # --- loading ---

    def number_of(self, row: dict) -> str:
        return str(row.get(module_of(self.module, row).id_field) or "")

    def action_reload(self, other: bool = False, booked: str = "") -> None:
        """Load the list again, or another one: then the old rows go, also if Zoho refuses the new ones.

        The bar goes to the record that was just booked, otherwise it stays on the one it is on. Kept in its place it
        would stand on another record as soon as there is a new one above, and the next key would be for that.
        """

        def show_first(listing: Listing) -> None:
            place = self.query_one("#table", DataTable).cursor_row
            was = self.number_of(self.rows[place]) if not other and place < len(self.rows) else ""
            self.rows, self.codes, self.dropped = list(listing.rows), {}, listing.dropped
            self.last, self.more = listing, listing.more
            self.show_rows(place, (booked, was))
            self.refresh_top()
            self.tell()

        # sorted here it needs all rows, of a part of them the order would mislead
        some = load_rest if self.order else load_next
        self.job(lambda: some(self.session, self.module, self.query_), show_first, failed=self.empty if other else None)

    def empty(self, _error: BaseException) -> None:
        self.rows, self.codes, self.last, self.more, self.dropped = [], {}, None, False, 0
        self.show_rows()
        self.show_sums()

    def show_rows(self, place: int = 0, records: tuple[str, ...] = ()) -> None:
        """All rows that are loaded, in the chosen order. Their codes move with them.

        The bar goes to the first of these records that is among them, or to the place.
        """
        table, made = self.query_one("#table", DataTable), from_list(self.module, self.rows)
        if self.order:
            new = made.ranking(*self.order)
            made, self.rows = made.arranged(*self.order), [self.rows[n] for n in new]
            self.codes = {new.index(n): code for n, code in self.codes.items()}
        elif self.query_.sort:
            made.order = self.now()
        text = made.text()
        self.used = [i for i in range(len(made.columns)) if not text or any(row[i] for row in text)]
        fill_table(table, made, marks=True)
        for row, code in self.codes.items():
            self.mark(row, code)
        numbers = [self.number_of(row) for row in self.rows] if any(records) else []
        place = next((numbers.index(one) for one in records if one and one in numbers), place)
        table.move_cursor(row=min(max(place, 0), max(len(self.rows) - 1, 0)))

    def unsorted(self) -> Table | None:
        if self.current() is None:
            return None
        if self.working:
            self.say(t("Bitte warten, es läuft noch eine Abfrage"), "warn")
            return None
        return from_list(self.module, self.rows)

    def now(self) -> tuple[str, bool] | None:
        query, (column, way) = self.query_, self.module.order
        return self.order or ((query.sort, query.descending) if query.sort else (column, way == "D"))

    def sort_by(self, column: Column, down: bool) -> None:
        """While rows are missing, Zoho sorts if it can. Else, or if codes would get lost, the others are loaded.

        What is open is always sorted here: Zoho puts a void one where its whole amount belongs.
        """

        def sort(rest: Listing | None = None) -> None:
            if rest:
                self.rows += rest.rows
                self.last, self.more, self.dropped = rest, False, self.dropped + rest.dropped
            self.order = column.key, down
            self.show_rows()
            self.show_sums()
            self.say_order(column, down)

        if not self.more:
            sort()
        elif column.key in dict(self.module.sorts) and column.key != "balance" and not self.codes:
            self.query_ = replace(self.query_, sort=column.key, descending=down)
            self.query_one("#table", DataTable).move_cursor(row=0)
            self.action_reload()
        else:
            busy = t("Alle Zeilen werden geladen ...")
            self.job(lambda: load_rest(self.session, self.module, self.query_, self.last), sort, busy)

    def action_more(self) -> None:
        if not self.more:
            self.say(t("Es sind schon alle Zeilen geladen"))
            return

        def add(listing: Listing) -> None:
            made = from_list(self.module, listing.rows)
            append_rows(self.query_one("#table", DataTable), made, made.text(), self.used, len(self.rows), True)
            self.rows += listing.rows
            self.last, self.more, self.dropped = listing, listing.more, self.dropped + listing.dropped
            self.tell()

        self.job(lambda: load_next(self.session, self.module, self.query_, self.last), add)

    def tell(self) -> None:
        text = count(len(self.rows), "Zeile", "Zeilen") + (t(", weitere mit F8") if self.more else "")
        hidden = self.dropped if not self.module.where or self.query_.start or self.query_.end else 0
        if hidden:
            text += t(". {} unpassende Zeilen von Zoho weggelassen", hidden)
        elif not self.rows and not self.query_.text and self.module.key == "noreceipt":
            text += t(". Es fehlt kein Beleg")
        elif not self.rows and not self.query_.text and not self.query_.start:
            opened = self.module.whole and not (self.module.key == "banklines" and self.query_.filter_index)
            text += t(". Es ist nichts offen") if opened else t(". Zoho hat nichts geliefert")
        self.say(text)
        self.show_sums()

    def show_sums(self) -> None:
        """Sums of the marked rows, else of all loaded ones, per currency."""
        marked = [self.rows[i] for i, code in self.codes.items() if code == "X"]
        rows, parts = marked or self.rows, []
        head = t("{} markiert. ", len(marked)) if marked else ""
        if self.module.key == "due":
            self.query_one("#sums", Static).update(escape(head + "\n".join(due_sums(self.module, rows))))
            return
        for column in [c for c in self.module.columns if c.key in SUMMED and c.kind == "amount"]:
            shown = sums(rows, column.key)
            if shown and self.module.key != "banktransactions":
                parts.append(f"{column.title}: {shown}")
        self.query_one("#sums", Static).update(escape(head + "   ".join(parts)))

    # --- codes in front of the rows ---

    def on_key(self, event) -> None:
        table = self.query_one("#table", DataTable)
        if not table.has_focus or not self.rows:
            return
        row = table.cursor_row
        if event.character and event.character.upper() in (*CODES, "X"):
            code = event.character.upper()
            self.set_code(row, "" if code == "X" and self.codes.get(row) == "X" else code)
            table.move_cursor(row=min(row + 1, len(self.rows) - 1))
        elif event.key in ("backspace", "delete", "space"):
            self.set_code(row, "")
        else:
            return
        event.stop()

    def set_code(self, row: int, code: str) -> None:
        if code:
            self.codes[row] = code
        else:
            self.codes.pop(row, None)
        self.mark(row, code)
        self.show_sums()

    def mark(self, row: int, code: str) -> None:
        self.query_one("#table", DataTable).update_cell(str(row), "mark", Text(code or " ", style="bold yellow"))

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if not self.rows or self.working:
            return
        if any(code != "X" for code in self.codes.values()):
            self.start_codes()
        elif self.module.key == "bankaccounts":
            self.open_statement(self.rows[event.cursor_row])
        elif self.module.key == "banklines" and is_open(self.rows[event.cursor_row]):
            self.run_code("Z", self.rows[event.cursor_row], self.after_one)
        else:
            self.run_code("5", self.rows[event.cursor_row], self.after_one)

    def start_codes(self) -> None:
        """Journals for another month: it is asked once for all of them, before the first one opens."""
        rows = [self.rows[i] for i, code in self.codes.items() if code == "N"]
        if problem := self.not_free([self.rows[i] for i, code in sorted(self.codes.items()) if code == "B"]):
            self.say(problem, "warn")  # the codes stay, so that only the wrong ones have to go
            return

        def go(month: Month) -> None:
            self.month, self.batch, self.place = month, len(rows), ""
            self.next_code(False)

        if rows and self.module.key == "journals":
            self.ask_month(rows, go)
        else:
            self.next_code(False)

    def next_code(self, changed: bool) -> None:
        """Work through the codes from the top, one record after the other."""
        waiting = sorted(i for i, code in self.codes.items() if code != "X")
        if not waiting:
            self.month, self.place = None, ""
            if changed:
                self.action_reload()
            return
        row = waiting[0]
        code = self.codes[row]
        if code == "B":  # one booking for all of them
            chosen = [i for i in waiting if self.codes[i] == "B"]
            for i in chosen:
                self.set_code(i, "")
            self.into_report(
                [self.rows[i] for i in chosen], lambda result=None: self.next_code(changed or bool(result))
            )
            return
        if code == "N" and self.batch > 1:
            left = sum(1 for i in waiting if self.codes[i] == "N")
            self.place = t("{} von {}", self.batch - left + 1, self.batch)
        self.set_code(row, "")
        self.query_one("#table", DataTable).move_cursor(row=row)
        self.run_code(code, self.rows[row], lambda result=None: self.next_code(changed or bool(result)))

    def after_one(self, result=None) -> None:
        if result:
            self.action_reload(booked=getattr(result, "record_id", ""))

    # --- keys ---

    def current(self) -> dict | None:
        if not self.rows:
            self.say(t("Die Liste ist leer"), "warn")
            return None
        return self.rows[self.query_one("#table", DataTable).cursor_row]

    def action_new(self) -> None:
        if self.module.parts:
            forms = [(part.form, part.single) for part in parts_of(self.module)]
            self.app.push_screen(
                MenuDialog(t("Neu"), forms),
                lambda form: form and self.app.push_screen(form_screen(form), self.after_one),
            )
        elif self.module.key == "banklines":
            if (row := self.current()) is not None and is_open(row):
                self.app.open_line(row, self.after_one, new=True)
        elif self.module.key == "currencies":
            if (row := self.current()) is not None:
                add_rate(self, row, self.after_one)
        elif self.module.form:
            self.app.push_screen(form_screen(self.module.form), self.after_one)
        else:
            self.say(t("{} lassen sich hier nicht erfassen", self.module.title), "warn")

    def action_query(self) -> None:
        def chosen(query: Query | None) -> None:
            if query is not None:
                self.query_ = query
                self.order = ("balance", query.descending) if query.sort == "balance" else None  # see sort_by
                self.query_one("#table", DataTable).move_cursor(row=0)
                self.action_reload(other=True)

        self.app.push_screen(QueryDialog(self.module, self.query_), chosen)

    def action_actions(self) -> None:
        """For the marked rows, else for the one under the bar."""
        marked = sorted(i for i, code in self.codes.items() if code == "X")
        if len(marked) > 1:
            self.open_together([self.rows[i] for i in marked])
            return
        if marked:  # marking moves the bar on, and the row below is not the one that is meant
            self.query_one("#table", DataTable).move_cursor(row=marked[0])
        if (row := self.current()) is not None:
            self.open_actions(row, self.after_one)

    def open_together(self, rows: list[dict]) -> None:
        """What several rows can have done to them with one confirmation."""
        actions, session, module = [], self.session, self.module
        if all(is_open(row) for row in rows):
            actions.append(("exclude", t("Ausschließen")))
        if all(is_excluded(row) for row in rows):
            actions.append(("restore", t("Wieder öffnen")))
        if module.key == "banktransactions" and all(is_linked(row) for row in rows):
            actions.append(("release", t("Zuordnung zum Bankumsatz lösen")))
        if not actions:
            self.say(t("Für die markierten Zeilen zusammen gibt es keine Aktion. Mit X nur eine markieren"), "warn")
            return

        def prepare(code: str) -> Batch:
            if code == "release":
                return release_batch(
                    rows, lambda row: load_record(session, module, row), session.client, session.company
                )
            return move_batch(rows, session.company, code)

        def preview(batch: Batch) -> None:
            self.app.push_screen(BatchPreview(batch), self.after_one)

        def chosen(code: str | None) -> None:
            if code:
                self.job(lambda: prepare(code), preview)

        self.app.push_screen(MenuDialog(t("{} markierte Zeilen", len(rows)), actions), chosen)

    def action_receipts(self) -> None:
        if (row := self.current()) is not None:
            self.run_code("8", row, self.after_one)

    def action_export(self) -> None:
        marked = [self.rows[i] for i, code in sorted(self.codes.items()) if code == "X"]
        session, module, query = self.session, self.module, self.query_

        def make(last: Listing | None = self.last) -> Table:
            rest = [] if marked or not self.more else load_rest(session, module, query, last).rows
            table = from_list(module, [*(marked or self.rows), *rest])
            table.subtitle = f"{session.company.name}, {self.headline()}"
            return table

        export(self, make)


class RecordScreen(RecordActions, BaseScreen):
    """One record: main fields, its tables, and all fields with F11."""

    BINDINGS = [
        *key("f2", "edit", "Ändern", "ctrl+s"),
        *key("f5", "reload", "Neu laden", "ctrl+r"),
        *key("f6", "new", "Neue Auslage"),
        *key("f9", "actions", "Aktionen", "ctrl+a"),
        *key("f10", "receipts", "Belege", "ctrl+t"),
        *key("f11", "all", "Alle Felder", "ctrl+w"),
    ]

    def __init__(self, module: Module, row: dict):
        super().__init__()
        self.module, self.row, self.record = module, row, dict(row)
        self.changed = False
        self.everything = False

    def headline(self) -> str:
        return f"{self.module.single} {show(self.record.get(self.module.name_field))}".strip()

    def body(self) -> list:
        return [
            VerticalScroll(
                Static(id="head"),
                *[
                    part
                    for i, s in enumerate(self.module.sections)
                    for part in (
                        Static(escape(s.title), id=f"title-{i}", classes="section"),
                        DataTable(id=f"section-{i}", cursor_type="row"),
                    )
                ],
                TAccounts(id="record-accounts"),
                Static(id="all-fields"),
                id="record",
            )
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.show_record()
        self.query_one("#record").focus()
        self.action_reload()

    def action_reload(self) -> None:
        session, module = self.session, self.module

        def fetch() -> tuple[dict, str]:
            record = load_record(session, module, self.row)
            if module.key == "projects":
                try:  # the documentation does not say that a project names the people on it
                    return {**record, "users": people_of(record, session.masters)}, ""
                except ApiError as exc:
                    return record, t("Die Mitarbeiter ließen sich nicht laden: {}", exc)
            if module.key == "fixedassets":
                return with_course(record, session.client)
            if module.key == "currencies":
                try:
                    return with_rates(session.client, record), ""
                except ApiError as exc:
                    return record, t("Die Kurse ließen sich nicht laden: {}", exc)
            if module.key == "chartofaccounts":  # only the list names it, and it may have changed since then
                name = record.get("parent_account_name") or ""
                above = session.masters.by_id("accounts", record.get("parent_account_id"), name)
                return {**record, "parent_account_name": above.label if above else ""}, ""
            if not refunded(module, record) or (shown := REFUNDS[module.key].shown) in record:
                return record, ""
            try:  # a credit note does not name them
                return {**record, shown: refunds_of(module, record, session.masters)}, ""
            except ApiError as exc:
                return record, t("Die Erstattungen ließen sich nicht laden: {}", exc)

        def loaded(found: tuple[dict, str]) -> None:
            self.record, problem = found
            self.show_record()
            self.refresh_top()
            if problem:
                self.say(problem, "warn")

        self.job(fetch, loaded)

    def show_record(self) -> None:
        module, record = self.module, self.record
        columns, main = module.head or module.columns, owed(record)
        fields = [(c.title, text) for c in columns if (text := show(dig(main, c.key), c.kind))]
        self.query_one("#head", Static).update(two_columns(fields, self.app.size.width))
        for i, section in enumerate(module.sections):
            rows = record.get(section.key)
            rows = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
            table = self.query_one(f"#section-{i}", DataTable)
            table.display = self.query_one(f"#title-{i}").display = bool(rows) and not self.everything
            if rows:
                fill_table(table, from_records(section.title, section.columns, rows))
        journal = module.key == "journals" and not self.everything
        self.query_one(TAccounts).show(of_record(record) if journal else ())
        view = self.query_one("#all-fields", Static)
        view.display, self.query_one("#head").display = self.everything, not self.everything
        if self.everything:
            view.update("\n".join(f"[dim]{escape(name)}[/] {escape(value)}" for name, value in flat(record)))

    def action_all(self) -> None:
        self.everything = not self.everything
        self.show_record()

    def after(self, result=None) -> None:
        if result:
            self.changed = True
            if getattr(result, "gone", False):
                self.dismiss(True)
            else:
                self.action_reload()

    def action_edit(self) -> None:
        if self.module.form:
            self.run_code("2", self.row, self.after)
        else:
            self.say(t("{} lassen sich hier nicht ändern", self.module.title), "warn")

    def check_action(self, action: str, parameters: tuple) -> bool | None:
        return action != "new" or self.module.key in ("ze_reports", *NEW_BELOW)

    @property
    def active_bindings(self) -> dict:
        """F6 adds what this record is made of."""
        keys = super().active_bindings
        if self.module.key in NEW_BELOW and "f6" in keys:
            name = t(NEW_BELOW[self.module.key])
            keys["f6"] = keys["f6"]._replace(binding=replace(keys["f6"].binding, description=name))
        return keys

    def action_new(self) -> None:
        if self.working:  # its status and its days are still on their way
            self.say(t("Bitte warten, es läuft noch eine Abfrage"), "warn")
        elif self.module.key == "projects":
            add_task(self, self.row, self.after)
        elif self.module.key == "currencies":
            add_rate(self, self.row, self.after)
        else:
            self.enter_expense({**self.row, **self.record}, self.after)

    def action_actions(self) -> None:
        self.open_actions({**self.row, **self.record}, self.after)

    def action_receipts(self) -> None:
        self.run_code("8", self.row, self.after)

    def action_back(self) -> None:
        self.dismiss(self.changed)


def two_columns(fields: list[tuple[str, str]], width: int) -> str:
    """Label . . . : value, in two columns when there is room; long values get a line of their own."""
    half = max(width // 2 - 2, 38)
    label = max((len(name) for name, _ in fields), default=0) + 2
    cells, lines = [], []

    def flush() -> None:
        for i in range(0, len(cells), 2):
            left, right = cells[i], cells[i + 1] if i + 1 < len(cells) else None
            text = f"[dim]{escape(left[0].ljust(label, '.'))}[/] {escape(left[1])}"
            if right:
                gap = " " * max(half - label - 1 - len(left[1]), 1)
                text += f"{gap}[dim]{escape(right[0].ljust(label, '.'))}[/] {escape(right[1])}"
            lines.append(text)
        cells.clear()

    for name, value in fields:
        if width < 90 or label + len(value) + 2 > half:
            flush()
            lines.append(f"[dim]{escape(name.ljust(label, '.'))}[/] {escape(value)}")
        else:
            cells.append((name, value))
    flush()
    return "\n".join(lines)


def flat(node, name: str = "") -> list[tuple[str, str]]:
    """Every field of a record with its path."""
    if isinstance(node, dict):
        return [pair for k, v in sorted(node.items()) for pair in flat(v, f"{name}.{k}" if name else k)]
    if isinstance(node, list):
        return [pair for i, v in enumerate(node, 1) for pair in flat(v, f"{name}[{i}]")]
    return [(name, str(node))] if node not in (None, "") else []


class ReceiptScreen(Sortable, BaseScreen):
    """The files of a record: save them, attach another."""

    BINDINGS = [*key("f6", "attach", "Anhängen"), *key("f5", "reload", "Neu laden", "ctrl+r"), *SORT]

    def __init__(self, module: Module, row: dict):
        super().__init__()
        self.module, self.row = module, row
        self.record: dict = {}
        self.changed = False

    def headline(self) -> str:
        return t("Belege: {} {}", self.module.single, show(self.row.get(self.module.name_field)))

    def body(self) -> list:
        return [
            DataTable(id="table", cursor_type="row"),
            Static(t("Enter speichert die Datei, F6 hängt eine an"), id="codes"),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#table").focus()
        self.action_reload()

    def documents(self) -> list[dict]:
        return [d for d in self.record.get("documents") or [] if isinstance(d, dict)]

    def action_reload(self) -> None:
        def loaded(record: dict) -> None:
            self.record = record
            columns = (Column("file_name", "Datei", 70), Column("file_size_formatted", "Größe", 12, "size"))
            self.put(from_records(t("Belege"), columns, self.documents()))
            self.say(count(len(self.documents()), "Beleg", "Belege"))

        self.job(lambda: load_record(self.session, self.module, self.row), loaded)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        documents, module, session = self.documents(), self.module, self.session
        if not documents:
            return
        if not module.attachment:
            self.say(t("Diese Belege gibt Zoho über die API nicht heraus"), "warn")
            return
        place = self.places[event.cursor_row]
        document, base = documents[place], module.record_path().format(id=self.row[module.id_field])
        # only these have a path per file, the others hand out one file per record
        single = module.key in ("invoices", "creditnotes", "ze_expenses", "ze_advances")
        if not single and place:
            self.say(t("Zoho gibt hier über die API nur die erste Datei heraus"), "warn")
            return
        path = f"{base}/documents/{document.get('document_id')}" if single else f"{base}/{module.attachment}"

        def fetch():
            content, name = session.client.get_file(path, product=module.product)
            target = free_path(session.settings.export_path, str(document.get("file_name") or name or t("Beleg")))
            target.write_bytes(content)
            return target

        self.job(fetch, lambda target: self.say(t("Gespeichert: {}", target), "good"), t("Datei wird geholt ..."))

    def action_attach(self) -> None:
        if not self.module.attachment:
            self.say(t("{} nehmen hier keine Belege an", self.module.title), "warn")
        elif self.record:
            attach(self, self.module, self.record, self.after)

    def after(self, result=None) -> None:
        if result:
            self.changed = True
            self.action_reload()

    def action_back(self) -> None:
        self.dismiss(self.changed)


class SearchScreen(Sortable, BaseScreen):
    """One word in all important lists at once."""

    BINDINGS = SORT
    COLUMNS = (
        Column("module", "Bereich", 20),
        Column("day", "Datum", 10, "date"),
        Column("name", "Nummer oder Name", 30),
        Column("who", "Kontakt", 30),
        Column("status", "Status", 12, "status"),
        Column("currency", "Whg", 4),
        Column("total", "Betrag", 18, "amount"),
    )

    def __init__(self, text: str):
        super().__init__()
        self.text = text
        self.hits: list[tuple[Module, dict]] = []

    def headline(self) -> str:
        return t('Suche "{}"', self.text)

    def body(self) -> list:
        return [DataTable(id="table", cursor_type="row", zebra_stripes=True)]

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#table").focus()
        session, text = self.session, self.text

        def look() -> list[tuple[Module, Listing]]:
            modules = [MODULES[k] for k in GLOBAL_SEARCH]
            # three at a time, Zoho allows few calls at once
            with ThreadPoolExecutor(3) as pool:
                found = pool.map(lambda m: load_page(session, m, Query(text=text)), modules)
                return list(zip(modules, found, strict=True))

        self.job(look, self.found, t("In allen Bereichen wird gesucht ..."))

    def found(self, results: list[tuple[Module, Listing]]) -> None:
        self.hits = [(module, row) for module, listing in results for row in listing.rows]
        rows = [
            [
                module.title,
                row.get("date") or row.get("journal_date"),
                show(row.get(module.name_field)),
                row.get("customer_name") or row.get("vendor_name") or row.get("notes") or row.get("account_type"),
                row.get("status"),
                row.get("currency_code"),
                row.get("total") or row.get("amount"),
            ]
            for module, row in self.hits
        ]
        self.put(Table(t("Suche"), self.COLUMNS, rows))
        more = [module.title for module, listing in results if listing.more]
        self.remark = t(", noch mehr in: {}", ", ".join(more)) if more else ""
        self.say(t("{} Treffer", len(self.hits)) + self.remark)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if self.hits:
            self.app.push_screen(RecordScreen(*self.hits[self.places[event.cursor_row]]))


__all__ = ["Choice", "ListScreen", "RecordScreen", "ReceiptScreen", "SearchScreen", "export"]
