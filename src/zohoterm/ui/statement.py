"""The statement of a bank account: read from a file into Zoho, and the account reconciled with it."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path

from rich.markup import escape
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Checkbox, DataTable, Input, Label, Select, Static

from ..bank import CENT, ZERO, signed
from ..i18n import t
from ..masters import Choice
from ..modules import MODULES, Column
from ..reconcile import (
    Books,
    check_period,
    closing_of,
    load,
    propose,
    reconcile_plan,
    undo_plan,
    usual_end,
)
from ..statements import (
    FIELDS,
    Columns,
    Found,
    Known,
    Sheet,
    compare,
    guess,
    import_plan,
    known_lines,
    read_file,
    read_lines,
    sides,
    title_of,
    undo_import_plan,
)
from ..tables import from_records
from ..values import InputError, clean_path, parse_amount, parse_date, show_amount, show_date
from ..writes import REFUSED, Outcome, Plan
from .base import BaseScreen, DateInput, Dialog, Jobs, count, key
from .booking import PreviewScreen
from .dialogs import ChoiceDialog, FileDialog
from .lists import SORT, Marking, Sortable, export

NONE = -1  # no column of the file


def choose_account(screen: Jobs, task: str) -> None:
    """From the menu: which account, then the same as from its row in the list."""

    def chosen(choice: Choice | None) -> None:
        if choice:
            account = {"account_name": choice.label, **choice.data, "account_id": choice.id}
            TASKS[task](screen, account, lambda _=None: None)

    session = screen.app.session
    screen.job(
        lambda: session.masters.choices("banks"),
        lambda rows: screen.app.push_screen(ChoiceDialog(t("Konto"), rows), chosen),
        t("Kontenplan wird geladen ..."),
    )


def start_import(screen: Jobs, account: dict, after: Callable) -> None:
    def chosen(path: str | None) -> None:
        if path:
            screen.app.push_screen(ImportScreen(account, path), after)
        else:
            after(None)

    screen.app.push_screen(FileDialog(), chosen)


def start_undo(screen: Jobs, account: dict, after: Callable) -> None:
    session = screen.app.session
    screen.job(
        lambda: undo_import_plan(account, session.client, session.company),
        lambda plan: screen.app.push_screen(PreviewScreen(plan, MODULES["banktransactions"]), after),
    )


def start_reconciling(screen: Jobs, account: dict, after: Callable) -> None:
    screen.app.push_screen(ReconciliationsScreen(account), after)


TASKS = {"import": start_import, "unimport": start_undo, "reconcile": start_reconciling}


# --- import ------------------------------------------------------------------------


class ColumnsDialog(Dialog):
    """Which column of the file holds what. What comes out of that stands below while it is chosen."""

    BINDINGS = [*key("f2", "apply", "Übernehmen", "ctrl+s")]

    def __init__(self, sheet: Sheet, columns: Columns):
        super().__init__()
        self.sheet, self.columns = sheet, columns

    def compose(self) -> ComposeResult:
        wide = max(map(len, (self.sheet.head, *self.sheet.rows[:1])), default=0)
        options = [(t("(keine)"), NONE), *((title_of(self.sheet, i), i) for i in range(wide))]
        with Vertical(classes="box"):
            yield Label(escape(t("{}: Spalten", self.sheet.name)), classes="box-title")
            for name, title in FIELDS.items():
                place = self.columns[name]
                with Horizontal(classes="row"):
                    yield Label(t(title), classes="label")
                    yield Select(
                        [(escape(text), i) for text, i in options],
                        value=NONE if place is None else place,
                        allow_blank=False,
                        id=f"c-{name}",
                        compact=True,
                    )
            yield Checkbox(t("Vorzeichen umkehren"), self.columns.turned, id="turned", compact=True)
            yield Static(id="worth")
            yield Static(t("F2 übernimmt, F12 bricht ab"), classes="hint")

    def on_mount(self) -> None:
        self.show()

    def on_select_changed(self) -> None:
        self.show()

    def on_checkbox_changed(self) -> None:
        self.show()

    def picked(self) -> Columns:
        places = {name: int(self.query_one(f"#c-{name}", Select).value) for name in FIELDS}
        kept = tuple((name, place) for name, place in places.items() if place != NONE)
        return Columns(kept, self.query_one("#turned", Checkbox).value)

    def show(self) -> None:
        try:
            text = told(read_lines(self.sheet, self.picked()))
        except InputError as exc:
            text = str(exc)
        self.query_one("#worth", Static).update(escape(text))

    def action_apply(self) -> None:
        try:
            read_lines(self.sheet, self.picked())
        except InputError:  # stands there already
            return
        self.dismiss(self.picked())


def told(found: Found) -> str:
    """What was read, in a few words."""
    days = sorted(line["date"] for line in found.lines)
    incoming, outgoing = sides(found.lines)
    return ", ".join(
        [
            count(len(found.lines), "Bankumsatz", "Bankumsätze"),
            t("{} bis {}", show_date(days[0]), show_date(days[-1])),
            t("Eingang {}", show_amount(sum(incoming, ZERO))),
            t("Ausgang {}", show_amount(-sum(outgoing, ZERO))),
        ]
    )


class ImportScreen(Marking, BaseScreen):
    """The lines of the file next to what Zoho has already. The marked ones are imported."""

    BINDINGS = [
        *key("f2", "preview", "Vorschau", "ctrl+s"),
        *key("f4", "file", "Andere Datei"),
        *key("f5", "reload", "Neu laden", "ctrl+r"),
        *key("f7", "columns", "Spalten", "ctrl+f"),
        *SORT,
        *key("f8", "all", "Alle an oder aus", "ctrl+b"),
    ]
    COLUMNS = (
        Column("date", "Datum", 10, "date"),
        Column("payee", "Kontakt", 26),
        Column("description", "Beschreibung", 44),
        Column("reference_number", "Referenz", 20),
        Column("in", "Eingang", 16, "amount"),
        Column("out", "Ausgang", 16, "amount"),
        Column("state", "In Zoho", 26),
    )

    def __init__(self, account: dict, path: str):
        super().__init__()
        self.account, self.path = account, path
        self.sheet: Sheet | None = None
        self.columns: Columns | None = None
        self.read: Found | None = None
        self.known: list[Known] = []

    @property
    def file(self) -> str:
        return Path(clean_path(self.path)).name

    def headline(self) -> str:
        return f"{t('Kontoauszug einlesen')} | {self.account.get('account_name') or ''}"

    def body(self) -> list:
        return [
            Static(id="facts"),
            DataTable(id="table", cursor_type="row", zebra_stripes=True),
            Static(id="sums"),
            Static(
                t("X markiert, F2 oder Enter zeigt die Vorschau. Was Zoho schon hat, ist nicht markiert"), id="codes"
            ),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#table").focus()
        self.action_reload()

    def action_reload(self) -> None:
        client, account_id = self.session.client, str(self.account["account_id"])

        def work() -> tuple:
            sheet = read_file(self.path)
            same = self.sheet is not None and self.columns is not None and sheet.head == self.sheet.head
            columns = self.columns if same else guess(sheet)
            try:
                found = read_lines(sheet, columns)
            except InputError:
                return sheet, columns, None, [], []
            known = known_lines(client, account_id, min(line["date"] for line in found.lines))
            return sheet, columns, found, known, compare(found.lines, known)

        self.job(work, lambda made: self.show(*made), t("Die Datei wird gelesen und mit Zoho verglichen ..."))

    def show(self, sheet: Sheet, columns: Columns, read: Found | None, known: list, states: list) -> None:
        self.sheet, self.columns, self.read, self.known = sheet, columns, read, known
        if read is None:
            self.action_columns()
            return
        self.found = [
            {
                **line,
                "in" if line["amount"] > 0 else "out": abs(line["amount"]),
                "state": f"{t(one.state)}, {show_date(one.day)}" if one else "",
            }
            for line, one in zip(read.lines, states, strict=True)
        ]
        self.marked = {i for i, one in enumerate(states) if one is None}
        self.query_one("#facts", Static).update(escape("\n".join([f"{self.file}: {told(read)}", *self.doubts()])))
        self.put(from_records(self.headline(), self.COLUMNS, self.found))
        there = len(states) - len(self.marked)
        self.say(t("{} davon hat Zoho schon", there) if there else t("Zoho hat noch keinen dieser Umsätze"))

    def doubts(self) -> list[str]:
        out = []
        if self.read.unsure:
            out.append(t("Achtung: Tag und Monat sind in dieser Datei nicht eindeutig. Stimmt der Zeitraum?"))
        if self.read.skipped:
            number = count(len(self.read.skipped), "Zeile", "Zeilen")
            out.append(t("Ohne Datum oder Betrag übergangen: {}, zum Beispiel {}", number, self.read.skipped[0]))
        return out

    def show_sums(self) -> None:
        incoming, outgoing = sides(self.chosen())
        self.query_one("#sums", Static).update(
            t(
                "Markiert {} von {}   Eingang {}   Ausgang {}",
                len(self.marked),
                len(self.found),
                show_amount(sum(incoming, ZERO)),
                show_amount(-sum(outgoing, ZERO)),
            )
        )

    def action_all(self) -> None:
        if self.found and not self.working:
            self.mark_all()

    def action_file(self) -> None:
        def chosen(path: str | None) -> None:
            if path:  # nothing of the old one may stay, also if the new one cannot be read
                self.path, self.sheet, self.columns, self.read = path, None, None, None
                self.found, self.marked = [], set()
                self.query_one("#facts", Static).update("")
                self.put(from_records(self.headline(), self.COLUMNS, []))
                self.action_reload()

        if not self.working:
            self.app.push_screen(FileDialog(), chosen)

    def action_columns(self) -> None:
        def chosen(columns: Columns | None) -> None:
            if columns:
                self.columns = columns
                self.action_reload()
            elif self.read is None:
                self.say(t("F7 ordnet die Spalten zu"), "warn")

        if self.sheet is not None and not self.working:
            self.app.push_screen(ColumnsDialog(self.sheet, self.columns), chosen)

    def on_data_table_row_selected(self) -> None:
        self.action_preview()

    def action_preview(self) -> None:
        if self.working or self.read is None:
            return
        try:
            plan = import_plan(
                self.account, self.chosen(), self.known, self.file, self.session.company, tuple(self.doubts())
            )
        except InputError as exc:
            self.say(str(exc), "warn")
            return
        self.app.push_screen(PreviewScreen(plan, MODULES["banktransactions"]), self.after)

    def after(self, outcome: Outcome | None) -> None:
        """Done or unclear: this file must not go out once more. Refused: it stays here."""
        if outcome is not None and outcome.status != REFUSED:
            self.dismiss(outcome)

    def action_back(self) -> None:
        self.dismiss(None)


# --- reconcile -----------------------------------------------------------------------


class ReconciliationsScreen(Sortable, BaseScreen):
    """What has been reconciled of an account. From here the next period is, or the last one is taken back."""

    BINDINGS = [
        *key("f5", "reload", "Neu laden", "ctrl+r"),
        *key("f6", "new", "Abstimmen"),
        *SORT,
        *key("f8", "undo", "Letzte zurücknehmen", "ctrl+b"),
        *key("ctrl+e", "export", "Export"),
    ]
    COLUMNS = (
        Column("start_date", "Von", 10, "date"),
        Column("end_date", "Bis", 10, "date"),
        Column("closing", "Endsaldo", 18, "amount"),
        Column("status", "Status", 14, "status"),
    )

    def __init__(self, account: dict):
        super().__init__()
        self.account = account
        self.books: Books | None = None
        self.changed = False

    def headline(self) -> str:
        return f"{t('Abstimmungen')} | {self.account.get('account_name') or ''}"

    def body(self) -> list:
        return [
            DataTable(id="table", cursor_type="row", zebra_stripes=True),
            Static(id="sums"),
            Static(t("F6 oder Enter stimmt den nächsten Zeitraum ab, F8 nimmt die letzte zurück"), id="codes"),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#table").focus()
        self.action_reload()

    def action_reload(self) -> None:
        def show(books: Books) -> None:
            self.books = books
            rows = [{**r, "closing": closing_or_none(r)} for r in books.done]
            self.put(from_records(self.headline(), self.COLUMNS, rows))
            code = books.account.get("currency_code") or ""
            waiting = len(books.waiting(date.today()))
            self.query_one("#sums", Static).update(
                escape(
                    t(
                        "Nächster Zeitraum ab {}   Anfangssaldo {} {}   {} noch nicht abgestimmt",
                        show_date(books.start.isoformat()),
                        show_amount(books.opening),
                        code,
                        count(waiting, "Buchung", "Buchungen"),
                    )
                )
            )
            self.say(count(len(rows), "Abstimmung", "Abstimmungen"))

        session, number = self.session, str(self.account["account_id"])
        self.job(lambda: load(session.client, number), show)

    def on_data_table_row_selected(self) -> None:
        self.action_new()

    def action_new(self) -> None:
        def chosen(asked: tuple[date, date, Decimal] | None) -> None:
            if asked:
                self.app.push_screen(ReconcileScreen(self.books, *asked), self.after)

        if self.books and not self.working:
            if self.books.start > date.today():
                first = show_date(self.books.start.isoformat())
                ahead = t("Die erste Buchung ist auf den {} datiert, abstimmen lässt sich erst ab diesem Tag", first)
                self.say(t("Das Konto ist bis heute abgestimmt") if self.books.last else ahead, "warn")
            else:
                self.app.push_screen(BalanceDialog(self.books), chosen)

    def action_undo(self) -> None:
        session = self.session
        self.job(
            lambda: undo_plan(self.books.account if self.books else self.account, session.client, session.company),
            lambda plan: self.app.push_screen(PreviewScreen(plan, MODULES["banktransactions"]), self.after),
        )

    def action_export(self) -> None:
        if table := self.table_:
            export(self, lambda: table)

    def after(self, outcome: Outcome | None) -> None:
        if outcome is not None and outcome.status != REFUSED:
            self.changed = True
            self.action_reload()

    def action_back(self) -> None:
        self.dismiss(self.changed)


def closing_or_none(record: dict) -> Decimal | None:
    try:
        return closing_of(record)
    except InputError:
        return None


class BalanceDialog(Dialog):
    """The period, and the closing balance as the statement says it."""

    BINDINGS = [*key("f2", "apply", "Weiter", "ctrl+s")]

    def __init__(self, books: Books, asked: tuple[date, date, Decimal] | None = None):
        super().__init__()
        self.books = books
        self.start, self.end, self.closing = asked or (books.start, usual_end(books.start), None)

    def compose(self) -> ComposeResult:
        rows = (
            ("start", t("Von"), show_date(self.start.isoformat())),
            ("end", t("Bis"), show_date(self.end.isoformat())),
            ("closing", t("Endsaldo"), "" if self.closing is None else show_amount(self.closing)),
        )
        with Vertical(classes="box"):
            yield Label(escape(t("{}: Zeitraum", self.books.account.get("account_name"))), classes="box-title")
            for name, text, value in rows:
                with Horizontal(classes="row"):
                    yield Label(text, classes="label")
                    field = Input if name == "closing" else DateInput
                    # the last reconciliation decides where this one begins
                    yield field(value, id=name, compact=True, disabled=name == "start" and bool(self.books.last))
            yield Static(id="worth")
            yield Static(classes="hint")

    def on_mount(self) -> None:
        self.query_one("#closing").focus()
        self.show()
        self.note("")

    def note(self, text: str) -> None:
        if self.books.is_card:
            usual = t("Endsaldo laut Kontoauszug, als Betrag, der geschuldet wird. F2 weiter, F12 bricht ab")
        else:
            usual = t("Endsaldo laut Kontoauszug am letzten Tag des Zeitraums. F2 weiter, F12 bricht ab")
        self.query_one(".hint", Static).update(escape(text or usual))

    def on_input_changed(self) -> None:
        self.show()

    def show(self) -> None:
        """What Zoho has on that day, to compare it with the paper."""
        worth = self.query_one("#worth", Static)
        try:
            end = parse_date(self.query_one("#end", Input).value)
        except InputError as exc:
            worth.update(escape(str(exc)))
            return
        balance, day = self.books.balance(end), show_date(end.isoformat())
        out = [t("Anfangssaldo {}", show_amount(self.books.opening))]
        if balance is not None:
            out.append(t("Saldo in Zoho am {}: {}", day, show_amount(balance)))
        out.append(t("offen bis dahin: {}", count(len(self.books.waiting(end)), "Buchung", "Buchungen")))
        worth.update(escape(", ".join(out)))

    def on_input_submitted(self) -> None:
        self.action_apply()

    def action_apply(self) -> None:
        try:
            start, end = (parse_date(self.query_one(f"#{name}", Input).value) for name in ("start", "end"))
            check_period(self.books, start, end)
            closing = parse_amount(self.query_one("#closing", Input).value)
        except InputError as exc:
            self.note(str(exc))
            return
        self.dismiss((start, end, closing))


class ReconcileScreen(Marking, BaseScreen):
    """The bookings that no reconciliation holds yet. The marked ones have to lead to the closing balance."""

    BINDINGS = [
        *key("f2", "preview", "Vorschau", "ctrl+s"),
        *key("f5", "reload", "Neu laden", "ctrl+r"),
        *key("f7", "period", "Zeitraum und Saldo", "ctrl+f"),
        *SORT,
        *key("f8", "all", "Alle an oder aus", "ctrl+b"),
    ]
    COLUMNS = (
        Column("date", "Datum", 10, "date"),
        Column("transaction_type", "Art", 20, "booking"),
        Column("payee|offset_account_name", "Kontakt", 28),
        Column("description", "Beschreibung", 34),
        Column("reference_number", "Referenz", 18),
        Column("status", "Status", 16, "status"),
        Column("in", "Eingang", 16, "amount"),
        Column("out", "Ausgang", 16, "amount"),
    )

    def __init__(self, books: Books, start: date, end: date, closing: Decimal):
        super().__init__()
        self.books, self.start, self.end, self.closing = books, start, end, closing

    def headline(self) -> str:
        return f"{t('Konto abstimmen')} | {self.books.account.get('account_name') or ''}"

    def body(self) -> list:
        return [
            Static(id="facts"),
            DataTable(id="table", cursor_type="row", zebra_stripes=True),
            Static(id="sums"),
            Static(
                t("X markiert, was auf dem Kontoauszug steht. F2 oder Enter zeigt die Vorschau, wenn es aufgeht"),
                id="codes",
            ),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#table").focus()
        self.show()

    def show(self) -> None:
        """The bookings, with those marked that probably belong to the period."""
        chosen, fits = propose(self.books, self.start, self.end, self.closing)
        taken = {id(row) for row in chosen}
        rows = self.books.waiting(self.end)
        self.found = [{**r, "in" if signed(r) > 0 else "out": r.get("amount")} for r in rows]
        self.marked = {i for i, row in enumerate(rows) if id(row) in taken}
        self.put(from_records(self.headline(), self.COLUMNS, self.found))
        self.query_one("#facts", Static).update(
            escape(
                t(
                    "Zeitraum {} bis {}   Anfangssaldo {}   Endsaldo {} {}",
                    show_date(self.start.isoformat()),
                    show_date(self.end.isoformat()),
                    show_amount(self.books.opening),
                    show_amount(self.closing),
                    self.books.account.get("currency_code") or "",
                )
            )
        )
        waiting = sum(1 for r in self.books.lines if str(r.get("date"))[:10] <= self.end.isoformat())
        if fits:
            self.say(t("Der Vorschlag geht auf, F2 zeigt die Vorschau"), "good")
        elif waiting:
            self.say(t("Noch nicht verbuchte Bankumsätze: {}, siehe 3.6. Erst danach geht es auf", waiting), "warn")
        else:
            self.say(t("Es geht noch nicht auf. X nimmt Buchungen hinzu oder heraus"), "warn")

    @property
    def gap(self) -> Decimal:
        return self.closing - self.books.opening - self.books.moved(self.chosen())

    def show_sums(self) -> None:
        amounts = [signed(row) for row in self.chosen()]
        rest = t("geht auf") if abs(self.gap) <= CENT else t("Differenz {}", show_amount(self.gap))
        self.query_one("#sums", Static).update(
            escape(
                t(
                    "Markiert {} von {}   Eingang {}   Ausgang {}   {}",
                    len(self.marked),
                    len(self.found),
                    show_amount(sum((a for a in amounts if a > 0), ZERO)),
                    show_amount(-sum((a for a in amounts if a < 0), ZERO)),
                    rest,
                )
            )
        )

    def action_all(self) -> None:
        if self.found and not self.working:
            self.mark_all()

    def action_reload(self) -> None:
        session, number = self.session, str(self.books.account["account_id"])

        def loaded(books: Books) -> None:
            self.books = books
            if books.last and books.start != self.start:
                self.say(t("Die Abstimmungen dieses Kontos haben sich in Zoho geändert. Bitte neu laden."), "error")
                return
            self.show()

        self.job(lambda: load(session.client, number), loaded)

    def action_period(self) -> None:
        def chosen(asked: tuple[date, date, Decimal] | None) -> None:
            if asked:
                self.start, self.end, self.closing = asked
                self.show()

        if not self.working:
            self.app.push_screen(BalanceDialog(self.books, (self.start, self.end, self.closing)), chosen)

    def on_data_table_row_selected(self) -> None:
        self.action_preview()

    def action_preview(self) -> None:
        session, chosen = self.session, self.chosen()

        def make() -> Plan:
            return reconcile_plan(
                self.books, self.start, self.end, self.closing, chosen, session.client, session.company
            )

        self.job(make, lambda plan: self.app.push_screen(PreviewScreen(plan, MODULES["banktransactions"]), self.after))

    def after(self, outcome: Outcome | None) -> None:
        if outcome is not None and outcome.status != REFUSED:
            self.dismiss(outcome)

    def action_back(self) -> None:
        self.dismiss(None)
