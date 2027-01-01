"""Entry form, preview with confirmation, and the result."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from rich.markup import escape
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.coordinate import Coordinate
from textual.message import Message
from textual.widget import AwaitMount
from textual.widgets import DataTable, Input, Label, Static

from .. import clipboard
from ..api import Request
from ..expense_reports import (
    ADD,
    CANCEL,
    REIMBURSE,
    REJECT,
    SUBMIT,
    about,
    add_plan,
    cancel_plan,
    in_period,
    mine,
    own,
    reimburse_plan,
    reject_plan,
    rows_of,
    submit_plan,
)
from ..forms import (
    FORMS,
    OF_TYPE,
    OFFSETS,
    REFUNDS,
    TEXTS,
    FormField,
    FormSpec,
    asked,
    attachment_plan,
    build,
    follow_up,
    own_fields,
    read_field,
    refund_plan,
    set_off_plan,
    spread,
    target_of,
    template,
    worth,
    write_field,
)
from ..i18n import many, t
from ..mail import BARE_MAIL, MAIL, REMINDER, files_of, letter_plan, people, plain, start
from ..masters import Choice, Prepared
from ..modules import MODULES, Module
from ..taccounts import of_lines
from ..values import InputError, clean_path, show, show_amount, show_date, to_decimal
from ..writes import BOOKED, REFUSED, Batch, Outcome, Plan, Review
from .base import BaseScreen, DateInput, Dialog, TAccounts, key
from .dialogs import ChoiceDialog, FileDialog, LongTextDialog, ReceiptDialog

LOOKUPS = {
    "vendors": "Lieferanten",
    "customers": "Kunden",
    "accounts": "Konten",
    "sales_accounts": "Konten, Erlöse zuerst",
    "source_accounts": "Konten zur Art",
    "parent_accounts": "Konten zur Art",
    "money": "Geldkonten",
    "taxes": "Steuersätze",
    "ze_taxes": "Steuersätze",
    "currencies": "Währungen",
    "items": "Artikel",
    "bought_items": "Artikel",
    "projects": "Projekte",
    "users": "Aktive Benutzer",
    "merchants": "Händler",
    "categories": "Kategorien",
    "draft_reports": "Berichte im Entwurf",
    "open_expenses": "Auslagen ohne Bericht",
    "approvers": "Wer genehmigen kann",
    "expense_users": "Benutzer",
    "trips": "Reisen",
    "open_advances": "Offene Vorschüsse",
    "open_bills": "Offene Eingangsrechnungen",
    "open_invoices": "Offene Rechnungen",
    "asset_types": "Anlagenarten",
    "asset_accounts": "Anlagekonten",
    "cost_accounts": "Aufwandskonten",
    "result_accounts": "Konten für Gewinn und Verlust",
}

# after a lost answer
UNSURE = "Es ist nicht sicher, ob gebucht wurde. Erst in Zoho nachsehen, nicht noch einmal buchen."
HELD = "nicht gesendet"  # of a batch: the booking before it was not clean
UNSENT = "Es ist nicht sicher, ob die Mail hinausging. Erst in Zoho nachsehen, nicht noch einmal senden."


BREAK = "↵"  # a new line, in fields and tables that show only one


def one_line(text: str) -> str:
    return BREAK.join(text.splitlines())


class FieldInput(DateInput):
    """The input of one form field."""

    class Left(Message):
        def __init__(self, field: FormField):
            super().__init__()
            self.field = field

    def __init__(self, spec: FormField, value: str = ""):
        usual = {"date": t("TT.MM.JJJJ, h, +7, 2512"), "lookup": t("F4 Auswahl"), "choice": t("F4 Auswahl")}
        hint = spec.hint or (t("F4 für mehrere Zeilen") if spec.long else usual.get(spec.kind, ""))
        super().__init__(value, placeholder=hint, id=f"f-{spec.key}", compact=True, select_on_focus=True)
        self.spec, self.dated = spec, spec.kind == "date"

    def on_focus(self) -> None:
        # one key press must not wipe out a text of several lines
        self.select_on_focus = BREAK not in self.value

    def on_blur(self) -> None:
        self.post_message(self.Left(self.spec))


class FieldSet:
    """Fields with their values; shared by the form and the box for one line."""

    def __init__(self, form: FormSpec, fields: tuple[FormField, ...], values: dict, masters, outer: dict | None = None):
        self.form, self.fields, self.values, self.masters = form, fields, dict(values), masters
        self.outer = outer  # the head of the form, for lookups that depend on it
        # filled in here, they may move with what they come from: the date, the contact, the first day of a report
        self.by_terms: dict[str, object] = {}

    def asks(self, spec: FormField, values: dict | None = None) -> bool:
        """Whether this field is asked for. For a line, the head of the form can decide that."""
        return asked(spec, {**(self.outer or {}), **(self.values if values is None else values)})

    def text(self, spec: FormField) -> str:
        text = write_field(spec, self.values.get(spec.key))
        return one_line(text) if spec.long else text

    def take(self, spec: FormField, text: str) -> bool:
        """Read what was typed. True if the value changed."""
        if text.strip() == self.text(spec).strip():
            return False
        if spec.long:
            text = text.replace(BREAK, "\n")
        value = read_field(spec, text, self.masters, self.outer or self.values)
        self.set(spec, value)
        return True

    def set(self, spec: FormField, value) -> None:
        old = self.values.get(spec.key)
        self.values[spec.key] = value
        if spec.key == "currency" and value != old and isinstance(old, Choice):
            self.values.pop("exchange_rate", None)  # the rate belonged to the old currency
        if spec.key == "customer" and value != old:
            for name in ("_terms", "_standing", "project"):  # taken from the old customer
                self.values.pop(name, None)
        self.follow(spec.key)

    def follow(self, key: str) -> None:
        """Fill in what this field decides."""
        moving = {
            "due_date": ("vendor", "customer", "date"),
            "payment_terms": ("vendor", "customer"),
            "end_date": ("start_date",),
        }
        if self.form.key == "fixedasset":
            moving |= {"depreciation_start_date": ("asset_purchase_date",), **dict.fromkeys(OF_TYPE, ("type",))}
        for name, movers in moving.items():
            if key in movers and self.values.get(name) == self.by_terms.get(name):
                self.values.pop(name, None)
        for name, filled in follow_up(self.form, key, self.values, self.masters).items():
            if any(f.key == name for f in self.fields):
                self.values[name] = filled
                if name in moving:
                    self.by_terms[name] = filled


class FieldsMixin:
    """Reading and lookup for screens with FieldInputs. Needs self.set_ (FieldSet) and self.note()."""

    set_: FieldSet

    def rows(self) -> list[Horizontal]:
        out = []
        for s in self.set_.fields:
            label = Label(escape(f"{s.label}{' *' if s.required else ''}"), classes="label")
            row = Horizontal(label, FieldInput(s, self.set_.text(s)), classes="row")
            row.display = self.set_.asks(s)
            out.append(row)
        return out

    def inputs(self) -> list[FieldInput]:
        """The fields on the screen, without those that the others leave no question for."""
        return [field for field in self.query(FieldInput) if field.parent.display]

    def show_asked(self, values: dict | None = None) -> None:
        for field in self.query(FieldInput):
            if field.spec.only:
                field.parent.display = self.set_.asks(field.spec, values)

    def refresh_inputs(self) -> None:
        self.show_asked()
        for field in self.inputs():
            text = self.set_.text(field.spec)
            if field.value != text and not (field.has_focus and field.spec.key not in self.set_.values):
                field.value = text

    def on_field_input_left(self, event: FieldInput.Left) -> None:
        event.stop()
        if not self.is_attached:
            return
        field = self.query_one(f"#f-{event.field.key}", FieldInput)
        if self.leaving(field):
            self.refresh_inputs()

    def leaving(self, field: FieldInput) -> bool:
        """Take over one field; a mistake is shown and marks the field."""
        was_wrong = field.has_class("wrong")
        try:
            changed = self.set_.take(field.spec, field.value)
        except InputError as exc:
            field.add_class("wrong")
            self.note(str(exc), "error")
            return False
        field.remove_class("wrong")
        if changed or was_wrong:  # back to what it was before is no change, but the mistake is gone
            self.note("")
        return changed

    def typed(self) -> list[FieldInput]:
        """Fields that say something new. The others may move with them, as the due date does with the date."""
        return [f for f in self.inputs() if f.value.strip() != self.set_.text(f.spec).strip()]

    def take_all(self) -> bool:
        """All fields at once, before the form is used. The first mistake gets the cursor."""
        typed = self.typed()
        for field in self.inputs():
            if field not in typed:
                field.remove_class("wrong")
                continue
            try:
                self.set_.take(field.spec, field.value)
                field.remove_class("wrong")
            except InputError as exc:
                field.add_class("wrong")
                field.focus()
                self.note(str(exc), "error")
                return False
        self.refresh_inputs()
        return True

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if isinstance(event.input, FieldInput):
            fields = self.inputs()
            index = fields.index(event.input)
            if index + 1 < len(fields):
                fields[index + 1].focus()
            else:
                self.last_field_done()

    def on_input_changed(self, event: Input.Changed) -> None:
        spec = getattr(event.input, "spec", None)
        if self.set_ is None or not any(f.only and spec and f.only[0] == spec.key for f in self.set_.fields):
            return
        try:  # at once, so that Tab and Enter already go to the new field
            self.show_asked({**self.set_.values, spec.key: read_field(spec, event.value, self.set_.masters)})
        except InputError:
            pass  # not finished yet

    def last_field_done(self) -> None:
        pass

    def edit_text(self, field: FieldInput) -> None:
        def done(text: str | None) -> None:
            if text is not None:
                field.value = one_line(text)
                self.leaving(field)

        self.app.push_screen(LongTextDialog(field.spec.label, field.value.replace(BREAK, "\n")), done)

    def action_lookup(self) -> None:
        field = self.focused
        if isinstance(field, FieldInput) and field.spec.long:
            self.edit_text(field)
            return
        if isinstance(field, FieldInput) and field.spec.kind == "file":
            dialog = FileDialog(self.session.receipts)
            self.app.push_screen(dialog, lambda path: path and self.take_file(field, path))
            return
        if not isinstance(field, FieldInput) or field.spec.kind not in ("lookup", "choice"):
            self.note(t("Für dieses Feld gibt es keine Auswahl"), "warn")
            return
        spec = field.spec
        if spec.kind == "choice":
            choices = [Choice(value, label) for value, label in spec.choices]
        else:
            try:
                for other in self.typed():  # the vendor decides which bills are open
                    if other is not field:
                        self.set_.take(other.spec, other.value)
                choices = self.set_.masters.choices(spec.lookup, self.set_.outer or self.set_.values)
            except InputError as exc:
                self.note(str(exc), "error")
                return
        typed = field.value if field.value != self.set_.text(spec) else ""

        def chosen(choice: Choice | None) -> None:
            if choice is not None:
                self.set_.set(spec, choice.id if spec.kind == "choice" else choice)
                field.value = self.set_.text(spec)
                field.remove_class("wrong")
                self.refresh_inputs()
                self.note("")

        self.app.push_screen(ChoiceDialog(many(LOOKUPS.get(spec.lookup, spec.label)), choices, typed), chosen)

    def take_file(self, field: FieldInput, path: str) -> None:
        self.set_.set(field.spec, path)
        field.value = self.set_.text(field.spec)
        field.remove_class("wrong")
        self.note("")


class LineDialog(FieldsMixin, Dialog):
    """One line item."""

    BINDINGS = [*key("f2", "done", "Übernehmen", "ctrl+s"), *key("f4", "lookup", "Auswahl")]

    def __init__(self, form: FormSpec, line: dict, masters, outer: dict, title: str):
        super().__init__()
        self.set_ = FieldSet(form, form.lines, line, masters, outer)
        self.title_text = title

    def compose(self) -> ComposeResult:
        with Vertical(classes="box"):
            yield Label(escape(self.title_text), classes="box-title")
            yield from self.rows()
            yield Static(t("F4 Auswahl, F2 oder Enter im letzten Feld übernimmt, F12 bricht ab"), classes="hint")

    def on_mount(self) -> None:
        fields = self.inputs()
        started = any(f.value and not f.spec.default for f in fields)
        missing = [f for f in fields if f.spec.required and not f.value]
        if started and missing and missing[0] is not fields[0]:
            # a line from a template has everything but its price, only the text in front of that may differ
            ahead = fields[: fields.index(missing[0])]
            next((f for f in ahead if f.spec.key == "description"), missing[0]).focus()
        else:
            fields[0].focus()

    def note(self, text: str, _kind: str = "") -> None:
        self.query_one(".hint", Static).update(escape(text or t("F4 Auswahl, F2 übernimmt, F12 bricht ab")))

    def last_field_done(self) -> None:
        self.action_done()

    def action_done(self) -> None:
        if not self.take_all():
            return
        for spec in self.set_.fields:
            if spec.required and self.set_.asks(spec) and self.set_.values.get(spec.key) in (None, ""):
                self.note(t("{} fehlt", spec.label))
                self.query_one(f"#f-{spec.key}", FieldInput).focus()
                return
        self.dismiss(self.set_.values)


class FormScreen(FieldsMixin, BaseScreen):
    """An entry form with its lines."""

    BINDINGS = [
        *key("f2", "preview", "Vorschau", "ctrl+s"),
        *key("f4", "lookup", "Auswahl"),
        *key("f6", "add_line", "Neue Zeile"),
        *key("f8", "delete_line", "Zeile weg", "ctrl+b"),
        *key("f10", "clipboard", "Zwischenablage", "ctrl+t"),
    ]

    def __init__(
        self,
        form: str | FormSpec,
        values: dict | None = None,
        lines: list[dict] | None = None,
        old: dict | None = None,
        origin: str = "",
        place: str = "",
    ):
        super().__init__()
        self.form = form if isinstance(form, FormSpec) else FORMS[form]
        self.start, self.lines, self.old = values or {}, lines or [], old
        self.set_: FieldSet | None = None
        self.at_start: tuple = ()
        self.template: list[dict] = []  # the lines as the last bill or invoice of the contact gave them
        self.template_for = ""  # id of that contact
        self.filled: dict[str, str] = {}  # texts in the head that came with it
        self.origin = origin  # where the lines come from, for the title above them
        self.place = place  # "2 von 3" when several are entered one after the other
        self.leave = False  # F12 was pressed once with unsaved input

    def headline(self) -> str:
        text = t("{} ändern", self.form.title) if self.old else t("{} erfassen", self.form.title)
        return f"{text}, {self.place}" if self.place else text

    def body(self) -> list:
        return [
            VerticalScroll(id="fields", can_focus=False),  # Tab would stop there without a trace
            Static(id="line-title"),
            DataTable(id="lines", cursor_type="row"),
            *([VerticalScroll(TAccounts(id="accounts"), id="t-room", can_focus=False)] if self.is_journal else []),
            Static(id="sums"),
        ]

    @property
    def unsaved(self) -> bool:
        return True  # what is typed here is gone with the form

    @property
    def is_journal(self) -> bool:
        return self.form.key == "journal"

    def on_mount(self) -> None:
        super().on_mount()
        self.set_class(self.is_journal, "journal")
        self.query_one("#lines").display = bool(self.form.lines)
        masters = self.session.masters
        lists = {
            f.lookup for f in (*self.form.fields, *self.form.lines) if f.lookup and not f.lookup.startswith("open_")
        }

        def load() -> dict:
            if self.form.key == "fixedasset":
                self.form = own_fields(self.form, masters)
            masters.reload("draft_reports")  # somebody may just have created or submitted one
            for name in sorted(lists):
                masters.choices(name)
            values = dict(self.start)
            for spec in self.form.fields:
                if spec.default and spec.key not in values and not self.old:  # an old one keeps its gaps
                    values[spec.key] = read_field(spec, spec.default, masters)
            if (
                not values.get("currency")
                and any(f.key == "currency" for f in self.form.fields)
                and not any(f.key in ("vendor", "customer", "from_account") for f in self.form.fields)
            ):
                values["currency"] = masters.base_currency()
            if not self.old and "user" not in values and any(f.key == "user" for f in self.form.fields):
                values["user"] = next((c for c in masters.choices("users") if c.data.get("is_current_user")), None)
            if not self.old and "employee" not in values and any(f.key == "employee" for f in self.form.fields):
                people = masters.choices("expense_users")
                values["employee"] = next((c for c in people if c.data.get("is_current_user")), None)
            return values

        self.job(load, self.ready, t("Auswahllisten werden geladen ..."))

    def ready(self, values: dict) -> None:
        self.set_ = FieldSet(self.form, self.form.fields, values, self.session.masters)
        if not self.old:
            self.set_.follow("date")
            self.set_.follow("start_date")
        fields = self.query_one("#fields", VerticalScroll).mount_all(self.rows())
        self.show_lines()
        self.working = True
        self.call_next(self.begin, fields)

    async def begin(self, fields: AwaitMount) -> None:
        """Start typing once the fields are there. A busy machine takes its time for that."""
        await fields
        self.working = False
        if not self.is_attached:  # left meanwhile
            return
        self.at_start = self.state()
        if fields := self.inputs():
            fields[0].focus()
        elif self.lines:
            self.query_one("#lines").focus()
        else:
            self.action_add_line()
        self.note("")

    def note(self, text: str, kind: str = "") -> None:
        more = t("F6 neue Zeile, ") if self.form.lines else ""
        if self.lines:
            more = t("Tab zu den Zeilen, Enter öffnet eine, ") + more
        hint = t("* Pflichtfeld. F4 Auswahl, {}F2 Vorschau", more)
        self.say(text or hint, kind)

    def check_action(self, action: str, parameters: tuple) -> bool | None:
        return action != "clipboard" or any(f.kind == "file" for f in self.form.fields)

    def action_clipboard(self) -> None:
        """The receipt from the clipboard, wherever the cursor is."""
        field = next((f for f in self.inputs() if f.spec.kind == "file"), None)
        if field is None:
            return
        folder = self.session.settings.export_path

        def taken(path: Path) -> None:
            self.take_file(field, str(path))
            self.note(t("Beleg aus der Zwischenablage: {}", path), "good")

        self.job(lambda: clipboard.take(folder), taken, t("Die Zwischenablage wird gelesen ..."))

    # --- the last bill or invoice of the contact as a template ---

    def refresh_inputs(self) -> None:
        super().refresh_inputs()
        if any(f.only for f in self.form.lines):
            self.show_lines()  # the head has decided what they are asked for
        self.fetch_template()

    def fetch_template(self) -> None:
        """Once per contact, and only while there are no lines the person entered."""
        doc = self.form.key if self.form.key in ("bill", "invoice") and not self.old else ""
        if {"_estimate", "_order", "_sold", "_hours"} & set(
            self.set_.values
        ):  # the lines have come from somewhere else
            return
        who = self.set_.values.get("vendor" if doc == "bill" else "customer") if doc else None
        if who is None or who.id == self.template_for or self.working:
            return
        self.forget_texts()
        if self.lines and self.lines != self.template:
            return
        self.template_for = who.id
        masters, before = self.session.masters, dict(self.set_.values)

        def load() -> tuple:
            records = masters.last(doc, who.id, 2 if doc == "invoice" else 1)
            if records:
                return records[0], *template(self.form, records, masters)
            own = masters.by_id("currencies", who.data.get("currency_id"), who.data.get("currency_code") or "")
            return None, {"currency": own} if own else {}, []

        self.job(load, lambda found: self.take_template(who, before, *found), t("Die letzte Rechnung wird gesucht ..."))

    def forget_texts(self) -> None:
        """The texts of another customer must not stay."""
        for field in self.inputs():
            key = field.spec.key
            if key in self.filled and field.value == self.filled[key]:
                self.set_.values.pop(key, None)
                field.value = ""
        self.filled = {}

    def take_template(self, who: Choice, before: dict, record: dict | None, head: dict, lines: list[dict]) -> None:
        values = self.set_.values
        if who not in (values.get("vendor"), values.get("customer")):  # changed again while Zoho was asked
            self.fetch_template()
            return
        if self.lines and self.lines != self.template:
            return
        self.lines, self.template = lines, [dict(line) for line in lines]
        for spec in self.form.fields:
            untouched = values.get(spec.key) == before.get(spec.key)
            if spec.key in head and untouched and not (spec.key in TEXTS and values.get(spec.key)):
                self.set_.set(spec, head[spec.key])
                if spec.key in TEXTS:
                    self.filled[spec.key] = head[spec.key]
        values.update({key: value for key, value in head.items() if key.startswith("_") and value is not None})
        self.set_.follow("date")
        for field in self.inputs():
            if field.spec.key in ("currency", "exchange_rate", "tax_mode", "due_date", *TEXTS) and not field.has_focus:
                field.value = self.set_.text(field.spec)
        if record:
            self.origin = t(
                "nach {} vom {} über {} {}",
                record.get("bill_number") or record.get("invoice_number"),
                show_date(record.get("date")),
                show_amount(record.get("total")),
                record.get("currency_code") or "",
            )
        elif self.form.key == "bill":
            self.origin = t("noch keine Rechnung dieses Lieferanten")
        else:
            self.origin = t("noch keine Rechnung dieses Kunden")
        self.show_lines()
        self.note("")

    # --- lines ---

    def missing(self, line: dict) -> list[str]:
        head = self.set_.values
        return [
            f.key
            for f in self.form.lines
            if f.required and asked(f, {**head, **line}) and line.get(f.key) in (None, "")
        ]

    def next_open_line(self, start: int = 0) -> int | None:
        return next((i for i, line in enumerate(self.lines) if i >= start and self.missing(line)), None)

    @staticmethod
    def cell(spec: FormField, value) -> str:
        """Long texts are cut here, so that the price stays in sight. The preview shows them in full."""
        text = write_field(spec, value)
        if spec.long:
            text = one_line(text)
            return text if len(text) <= 32 else text[:31] + "…"
        return text

    def show_lines(self) -> None:
        if not self.form.lines:
            return
        title = f"{self.form.line_title} ({len(self.lines)})" + (f", {self.origin}" if self.origin else "")
        if self.template and self.next_open_line() is not None:
            title += t(", bitte Preis eintragen")
        self.query_one("#line-title", Static).update(escape(title))
        table = self.query_one("#lines", DataTable)
        row = table.cursor_row
        table.clear(columns=True)
        # some are asked for because of the head, and some because of the line itself
        heads = [{}, *self.lines]
        rows, columns = [], [f for f in self.form.lines if any(asked(f, {**self.set_.values, **ln}) for ln in heads)]
        for line in self.lines:
            gaps = self.missing(line)
            rows.append([None if f.key in gaps else self.cell(f, line.get(f.key)) for f in columns])
        missing = t("fehlt")
        for i, spec in enumerate(columns):
            # Set here, because the table may draw the rows before it has measured them, and then cuts them off.
            width = max(len(spec.label), *(len(missing if row[i] is None else row[i]) for row in rows), 1)
            table.add_column(spec.label, key=spec.key, width=width)
        for row_text in rows:
            table.add_row(*[f"[bold red]{missing}[/]" if text is None else escape(text) for text in row_text])
        if self.lines:
            table.move_cursor(row=min(row, len(self.lines) - 1))
        self.query_one("#sums", Static).update(self.sums())
        if self.is_journal:
            self.query_one(TAccounts).show(of_lines(self.lines))

    def sums(self) -> str:
        zero = Decimal(0)
        if self.is_journal:
            debit, credit = (
                sum((ln.get("amount") or zero for ln in self.lines if ln.get("side") == s), zero)
                for s in ("debit", "credit")
            )
            rest = debit - credit
            return t("Soll {}   Haben {}   ", show_amount(debit), show_amount(credit)) + (
                t("Differenz {}", show_amount(rest)) if rest else t("geht auf")
            )
        if any(f.key == "expense" for f in self.form.lines):
            return f"{self.form.line_title}: {worth([ln['expense'].data for ln in self.lines if ln.get('expense')])}"
        if self.form.module in ("projects", "ze_trips"):  # prices of an hour do not add up to anything
            return ""
        if any(f.key == "advance" for f in self.form.lines):
            amounts = [to_decimal(ln["advance"].data.get("amount")) or zero for ln in self.lines if ln.get("advance")]
            return t("Summe der Zeilen {}", show_amount(sum(amounts, zero)))
        total = sum(
            (
                (
                    ln["quantity"] * ln["rate"]
                    if ln.get("rate") is not None and ln.get("quantity") is not None
                    else ln.get("amount") or ln.get("amount_applied") or zero
                )
                for ln in self.lines
            ),
            zero,
        )
        return t("Summe der Zeilen {}", show_amount(total))

    def edit_line(self, index: int | None) -> None:
        if not self.form.lines or self.set_ is None or not self.take_all():
            return
        if self.working:  # the template is on its way and brings lines of its own
            self.say(t("Bitte warten, die letzte Rechnung wird noch gesucht"), "warn")
            return
        masters, head = self.session.masters, dict(self.set_.values)
        waiting = [f.lookup for f in self.form.lines if f.lookup.startswith("open_")]
        if waiting:  # open bills depend on the vendor and are always fetched fresh
            self.job(
                lambda: Prepared(masters, {name: masters.choices(name, head) for name in waiting}),
                lambda ready: self.open_line(index, ready),
            )
        else:
            self.open_line(index, masters)

    def open_line(self, index: int | None, masters) -> None:
        line = (
            self.lines[index]
            if index is not None
            else {f.key: read_field(f, f.default, masters) for f in self.form.lines if f.default}
        )

        def done(values: dict | None) -> None:
            if values is None:
                return
            if index is None:
                self.lines.append(values)
            else:
                self.lines[index] = values
            self.show_lines()
            self.note("")  # with the first line the hint says how to get back into it
            table = self.query_one("#lines", DataTable)
            table.move_cursor(row=len(self.lines) - 1 if index is None else index)
            table.focus()
            if index is not None and (following := self.next_open_line(index + 1)) is not None:
                self.edit_line(following)

        title = t("{}, Zeile {}", self.form.title, len(self.lines) + 1 if index is None else index + 1)
        self.app.push_screen(LineDialog(self.form, line, masters, self.set_.values, title), done)

    def action_add_line(self) -> None:
        self.edit_line(None)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        self.edit_line(event.cursor_row)

    def action_delete_line(self) -> None:
        table = self.query_one("#lines", DataTable)
        if self.lines and table.has_focus:
            del self.lines[table.cursor_row]
            self.show_lines()
        else:
            self.say(t("Zuerst mit Tab in die Zeilen gehen"), "warn")

    def last_field_done(self) -> None:
        if self.form.lines and not self.lines:
            self.action_add_line()
        elif (waiting := self.next_open_line()) is not None:
            self.edit_line(waiting)
        elif self.form.lines:
            self.query_one("#lines").focus()
        else:
            self.action_preview()

    # --- on to the preview ---

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return build(self.form, values, lines, self.session.masters, self.session.company, self.old)

    def action_preview(self) -> None:
        if self.set_ is None or self.working or not self.take_all():
            return
        if self.template and (place := self.next_open_line()) is not None:
            # most likely a line of the last invoice that is not wanted this time
            table, gap = self.query_one("#lines", DataTable), self.missing(self.lines[place])[0]
            table.focus()
            table.move_cursor(row=place)
            label = next(f.label for f in self.form.lines if f.key == gap)
            self.say(t("Zeile {}: {} fehlt. Enter öffnet die Zeile, F8 entfernt sie", place + 1, label), "error")
            return
        values, lines = dict(self.set_.values), [dict(line) for line in self.lines]

        def ready(plan: Plan) -> None:
            self.app.push_screen(PreviewScreen(plan, MODULES[self.form.module]), self.after)

        self.job(
            lambda: self.make_plan(values, lines),
            ready,
            t("Plan wird erstellt ..."),
        )

    def after(self, outcome: Outcome | None) -> None:
        """Booked or unclear: the form is done. Refused: it stays, so it can be corrected."""
        if outcome is None or outcome.status == REFUSED:
            return
        if outcome.next_plan is None:
            self.dismiss(outcome)
            return
        # the first step is done, so the form closes whatever becomes of the second
        self.app.push_screen(
            PreviewScreen(outcome.next_plan, MODULES[self.form.module]), lambda _second: self.dismiss(outcome)
        )

    def state(self) -> tuple:
        """Everything typed so far, to notice unsaved input."""
        return [f.value for f in self.inputs()], [dict(line) for line in self.lines]

    def on_input_changed(self, _event: Input.Changed) -> None:
        self.leave = False  # what the fields make of it stands in FieldsMixin, and Textual calls both

    def action_back(self) -> None:
        if self.set_ is not None and self.at_start and self.state() != self.at_start and not self.leave:
            self.leave = True
            self.say(t("Die Eingaben sind nicht gebucht. F12 noch einmal verwirft sie"), "warn")
            return
        self.dismiss(None)


class MailScreen(FormScreen):
    """Recipients and subject of a mail, below them the text that Zoho has written."""

    def __init__(self, module: Module, record: dict, draft: dict, form: FormSpec = MAIL):
        super().__init__(BARE_MAIL if form is MAIL and not files_of(record) else form, start(record, draft))
        self.module, self.record, self.draft = module, record, draft

    def headline(self) -> str:
        number = show(self.record.get(self.module.name_field))
        if self.form is REMINDER:
            return t("Zahlungserinnerung zu {} senden", number)
        return t("{} {} per Mail senden", self.module.single, number)

    def body(self) -> list:
        text = Static(escape(plain(str(self.draft.get("body") or ""))), id="mail-text")
        return [*super().body(), VerticalScroll(text, id="mail")]

    def note(self, text: str, kind: str = "") -> None:
        self.say(text or t("* Pflichtfeld. F4 Auswahl, F2 Vorschau. Der Text kommt aus der Vorlage in Zoho"), kind)

    def check_action(self, action: str, parameters: tuple) -> bool | None:
        return action not in ("add_line", "delete_line") and super().check_action(action, parameters)

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return letter_plan(self.form, self.module, self.record, self.draft, values, self.session.company)

    def action_lookup(self) -> None:
        """An address from the contact is added to those already there."""
        field = self.focused
        if not isinstance(field, FieldInput) or field.spec.kind != "mails":
            super().action_lookup()
            return
        choices = [Choice(mail, f"{name} <{mail}>" if name else mail) for mail, name in people(self.draft)]

        def chosen(choice: Choice | None) -> None:
            if choice is not None and choice.id not in field.value:
                field.value = ", ".join(part for part in (field.value.strip(" ,;"), choice.id) if part)

        self.app.push_screen(ChoiceDialog(t("Mailadressen"), choices), chosen)


def about_credit(module: Module, record: dict, party: str) -> Static:
    """Whose credit it is and what is left of it, above the fields."""
    code, name = record.get("currency_code") or "", record.get(f"{party}_name")
    total, free = show_amount(record.get("total")), show_amount(record.get("balance"))
    facts = t("{}, {} über {} {}, davon offen {}", name, module.single, total, code, free)
    return Static(escape(facts), id="facts")


class SetOffScreen(FormScreen):
    """Open invoices or bills that a credit is set off against."""

    def __init__(self, module: Module, record: dict, line: dict | None = None):
        self.module, self.record, self.against = module, record, OFFSETS[module.key]
        party = self.against.party
        who = Choice(str(record[f"{party}_id"]), str(record.get(f"{party}_name") or ""))
        super().__init__(self.against.form, {party: who}, [line] if line else [])

    @property
    def free(self) -> Decimal:
        return to_decimal(self.record.get("balance")) or Decimal(0)

    def headline(self) -> str:
        return t("{} {} verrechnen", self.module.single, show(self.record.get(self.module.name_field)))

    def body(self) -> list:
        return [about_credit(self.module, self.record, self.against.party), *super().body()]

    def show_lines(self) -> None:
        """An empty amount shows right away what it stands for."""
        self.lines = spread(self.lines, self.against.doc, self.free)
        super().show_lines()

    def sums(self) -> str:
        used = sum((line.get("amount_applied") or Decimal(0) for line in self.lines), Decimal(0))
        return t("Verrechnet {}   Bleibt offen {}", show_amount(used), show_amount(self.free - used))

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return set_off_plan(self.module, self.record, lines, self.session.company)


class RefundScreen(FormScreen):
    """Money for what is left of a credit: it goes to the customer, or comes from the vendor."""

    def __init__(self, module: Module, record: dict, values: dict, old: dict | None = None):
        super().__init__(REFUNDS[module.key].form, values, old=old)
        self.module, self.record = module, record

    def headline(self) -> str:
        number = show(self.record.get(self.module.name_field))
        if self.old:
            return t("{} {}: Erstattung ändern", self.module.single, number)
        return t("{} {} erstatten", self.module.single, number)

    def body(self) -> list:
        return [about_credit(self.module, self.record, REFUNDS[self.module.key].party), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        session = self.session
        return refund_plan(self.module, self.record, values, session.masters, session.company, self.old)


class ExpenseReportScreen(FormScreen):
    """A new report of Zoho Expense. One's own expenses from its days that are in none yet are already in it."""

    def __init__(self, values: dict | None = None, lines: list[dict] | None = None):
        super().__init__("ze_report", values, lines)
        self.free: list[Choice] | None = None  # one's own expenses in no report
        self.proposed: list[dict] | None = None if lines else []  # None: the person has chosen them in the list

    async def begin(self, fields: AwaitMount) -> None:
        await super().begin(fields)
        if self.is_attached and self.proposed is not None:
            masters = self.session.masters
            self.job(lambda: mine(masters), self.loaded, t("Auslagen ohne Bericht werden gesucht ..."))

    def loaded(self, free: list[Choice]) -> None:
        self.free, untouched = free, self.state() == self.at_start
        self.propose()
        if untouched:
            self.at_start = self.state()
        self.note("")

    def refresh_inputs(self) -> None:
        super().refresh_inputs()
        self.propose()

    def propose(self) -> None:
        """The lines follow the period, until the person changes one of them."""
        values = self.set_.values
        start, end = values.get("start_date"), values.get("end_date")
        if self.free is None or self.lines != self.proposed or not start or not end:
            return
        lines = [{"expense": c} for c in in_period(self.free, start.isoformat(), end.isoformat())]
        if lines != self.lines:
            self.lines, self.proposed = lines, [dict(line) for line in lines]
            self.show_lines()

    def edit_line(self, index: int | None) -> None:
        if self.working:
            self.say(t("Bitte warten, es läuft noch eine Abfrage"), "warn")
        else:
            super().edit_line(index)


def form_screen(form: str, *args, **kwargs) -> FormScreen:
    """The screen for a form of this name."""
    return ExpenseReportScreen(*args) if form == "ze_report" else FormScreen(form, *args, **kwargs)


def about_report(report: dict) -> Static:
    facts = [text for _, text in about(report)]
    return Static(escape(", ".join([*facts, t("im Bericht: {}", worth(rows_of(report)))])), id="facts")


class AddExpensesScreen(FormScreen):
    """Expenses that go into a report. Those of the same person from its days are already there."""

    def __init__(self, report: dict, free: list[Choice]):
        self.report = report
        days = [str(report.get(key) or "")[:10] for key in ("start_date", "end_date")]
        found = in_period(own(free, report.get("submitter_name") or ""), *days)
        super().__init__(ADD, {}, [{"expense": c} for c in found])

    def headline(self) -> str:
        return t("{}: Auslagen hinzufügen", show(self.report.get("report_name")))

    def body(self) -> list:
        return [about_report(self.report), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return add_plan(self.report, lines, self.session.company)


class SubmitScreen(FormScreen):
    """Who gets the report, and who gets a copy."""

    def __init__(self, report: dict, values: dict):
        super().__init__(SUBMIT, values)
        self.report = report

    def headline(self) -> str:
        return t("{} einreichen", show(self.report.get("report_name")))

    def body(self) -> list:
        return [about_report(self.report), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return submit_plan(self.report, values, self.session.client, self.session.company)


class RejectScreen(FormScreen):
    """Why a report goes back."""

    def __init__(self, report: dict):
        super().__init__(REJECT)
        self.report = report

    def headline(self) -> str:
        return t("{} zurückweisen", show(self.report.get("report_name")))

    def body(self) -> list:
        return [about_report(self.report), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return reject_plan(self.report, values, self.session.masters, self.session.company)


class CancelScreen(FormScreen):
    """Why a recorded reimbursement is taken back."""

    def __init__(self, report: dict):
        super().__init__(CANCEL)
        self.report = report

    def headline(self) -> str:
        return t("{}: Erstattung zurücknehmen", show(self.report.get("report_name")))

    def body(self) -> list:
        return [about_report(self.report), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return cancel_plan(self.report, values, self.session.company)


class ReimburseScreen(FormScreen):
    """When and from which account the person got the money back. The sum is that of the report."""

    def __init__(self, report: dict, values: dict):
        super().__init__(REIMBURSE, values)
        self.report = report

    def headline(self) -> str:
        return t("{} erstatten", show(self.report.get("report_name")))

    def body(self) -> list:
        return [about_report(self.report), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return reimburse_plan(self.report, values, self.session.masters, self.session.company)


class StepScreen(FormScreen):
    """A step of an advance or a trip, or an advance for a report: a few more words, above them what it is about."""

    def __init__(
        self,
        form: FormSpec,
        title: str,
        facts: tuple[tuple[str, str], ...],
        make: Callable[[dict, list[dict]], Plan],
        values: dict | None = None,
        lines: list[dict] | None = None,
    ):
        super().__init__(form, values, lines)
        self.heading, self.facts, self.make = title, facts, make

    def headline(self) -> str:
        return self.heading

    def body(self) -> list:
        text = ", ".join(f"{name}: {value}" for name, value in self.facts if value)
        return [Static(escape(text), id="facts"), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return self.make(values, lines)


def fields(values: dict) -> str:
    return "&".join(f"{key}={value}" for key, value in values.items())


def in_address(request: Request) -> str:
    """What a request carries in its address."""
    return f"?{fields(request.params)}" if request.params else ""


class PreviewScreen(BaseScreen):
    """What would be booked, the confirmation, and afterwards what became of it."""

    BINDINGS = [*key("f11", "body", "Technisch", "ctrl+w"), *key("f10", "receipt", "Beleg anhängen", "ctrl+t")]

    def __init__(self, plan: Plan, module: Module):
        super().__init__()
        self.plan, self.module = plan, module
        self.review: Review | None = None
        self.outcome: Outcome | None = None
        self.booking = False

    def headline(self) -> str:
        return f"{t('Ergebnis') if self.outcome else t('Vorschau')}: {self.plan.action}"

    @property
    def active_bindings(self) -> dict:
        """With a second step to come, F12 leads on to it and not back."""
        keys = super().active_bindings
        if getattr(self.outcome, "next_plan", None) and "f12" in keys:
            keys["f12"] = keys["f12"]._replace(binding=replace(keys["f12"].binding, description=t("Weiter")))
        return keys

    def body(self) -> list:
        return [
            VerticalScroll(
                Static(id="fields-view"),
                DataTable(id="plan-lines", cursor_type="none"),
                Static(id="warnings"),
                TAccounts(id="plan-accounts"),  # below the warnings, or many accounts would push them out of sight
                Static(escape(self.plan.text), id="plan-text"),
                Static(id="technical"),
                id="plan",
            ),
            Horizontal(Label(id="ask"), Input(id="word", compact=True, disabled=True), id="confirm"),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        plan = self.plan
        width = max((len(label) for label, _ in plan.preview), default=0) + 2
        below = "\n" + " " * (width + 1)  # further lines of a text stand under the first
        self.query_one("#fields-view", Static).update(
            "\n".join(
                f"[dim]{escape(label.ljust(width, '.'))}[/] {escape(below.join(value.splitlines()))}"
                for label, value in plan.preview
            )
        )
        self.show_table(plan.table)
        self.query_one(TAccounts).show(plan.entries)
        self.query_one("#plan-text").display = bool(plan.text)
        self.query_one("#technical").display = False
        self.show_warnings()
        if not self.session.gate.write_mode:
            self.query_one("#ask", Label).update(t("Lesemodus: Es wird nichts gebucht. Einschalten im Menü mit 8.2"))
            self.say(t("Vorschau ohne Buchung"), "warn")
            return
        self.job(self.look, self.reviewed, t("Es wird nach Dubletten gesucht ..."))

    def show_table(self, rows: tuple[tuple[str, ...], ...]) -> None:
        table = self.query_one("#plan-lines", DataTable)
        table.clear(columns=True).display = bool(rows)
        for i, head in enumerate(rows[0] if rows else ()):
            longest = max(len(part) for row in rows for part in [head, *row[i].splitlines()])
            table.add_column(escape(head), width=min(longest, 40))
        for row in rows[1:]:
            table.add_row(*[escape(cell) for cell in row], height=None)  # long texts take several lines

    def look(self) -> Review:
        return self.session.gate.review(self.plan)

    def send(self, review: Review, typed: str):
        return self.session.gate.execute(self.plan, review, typed)

    def show_warnings(self) -> None:
        lines = [f"[yellow]{escape(n)}[/]" for n in self.plan.notes]
        if self.review:
            lines += [f"[bold red]{t('Gibt es schon in Zoho: {}', escape(d))}[/]" for d in self.review.duplicates]
            earlier = t("Schon einmal gesendet: {}") if self.plan.sends else t("Schon einmal gebucht: {}")
            lines += [f"[bold red]{earlier.format(escape(e))}[/]" for e in self.review.earlier]
        self.query_one("#warnings", Static).update("\n".join(lines))
        self.query_one("#warnings").display = bool(lines)

    def reviewed(self, review: Review) -> None:
        self.review = review
        self.show_warnings()
        sends = self.plan.sends
        ask = t("Zum Senden [bold]{}[/] eintippen ===>") if sends else t("Zum Buchen [bold]{}[/] eintippen ===>")
        ask = ask.format(escape(review.word))
        company = self.session.company
        if self.session.settings.word(company) != company.word:  # this one does not say which books these are
            ask = f"{escape(company.name)}: {ask}"
        self.query_one("#ask", Label).update(ask)
        word = self.query_one("#word", Input)
        word.disabled = False
        word.focus()
        if review.duplicates or review.earlier:
            self.say(t("Dubletten gefunden, bitte genau prüfen"), "warn")
        elif sends:
            self.say(t("Eine Mail lässt sich nicht zurückholen. F12 bricht ab"))
        else:
            self.say(t("Keine Dublette gefunden. F12 bricht ab"))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if self.outcome or self.booking or self.review is None:
            return
        review, typed = self.review, event.value
        self.booking = self.app.booking = True

        def failed(_error: BaseException) -> None:
            self.booking = self.app.booking = False
            if review.spent:  # nothing went out, but this preview may not be used again
                self.query_one("#word", Input).disabled = True
                self.query_one("#ask", Label).update(t("Nichts gebucht. F12 zurück, dann neue Vorschau"))

        busy = t("Wird gesendet, bitte warten ...") if self.plan.sends else t("Wird gebucht, bitte warten ...")
        if not self.job(lambda: self.send(review, typed), self.booked, busy, failed):
            self.booking = self.app.booking = False

    def booked(self, outcome: Outcome) -> None:
        self.booking = self.app.booking = False
        self.outcome = outcome
        self.query_one("#word").display = False
        color = {BOOKED: "green", REFUSED: "red"}.get(outcome.status, "yellow")
        sent = self.plan.sends and outcome.status == BOOKED
        lines = [
            f"[bold {color}]{(t('gesendet') if sent else t(outcome.status)).upper()}[/]  {escape(outcome.message)}"
        ]
        # the receipt was confirmed with it, and only what stands in the way asks for a step of its own
        then = self.plan.receipt.plan if self.plan.receipt else self.plan.then
        if outcome.record_id:
            lines.append(t("Zoho-ID {}", escape(outcome.record_id)))
        lines.append(t("Kontrolle: {}", escape(outcome.check)))
        lines += [f"[bold red]{t('Abweichung: {}', escape(d))}[/]" for d in outcome.differences]
        if outcome.status not in (BOOKED, REFUSED):
            lines.append(f"[bold yellow]{t(UNSENT if self.plan.sends else UNSURE)}[/]")
        if outcome.receipt:
            lines += ["", *self.became_of_receipt(outcome.receipt)]
            then = self.plan.then
        if then and outcome.status == BOOKED:
            problem = t("Die Buchung ließ sich nicht zurücklesen")
            try:
                if outcome.record:
                    outcome.next_plan = then(outcome.record)
            except InputError as exc:
                problem = str(exc)
            if outcome.next_plan is None:
                lines.append(
                    "[bold yellow]"
                    + t(
                        "Der zweite Schritt ist nicht möglich. {}. Bitte später am Datensatz nachholen.",
                        escape(problem),
                    )
                    + "[/]"
                )
        lines.append(f"[dim]{t('Protokoll {}', escape(outcome.number))}[/]")
        self.query_one("#warnings", Static).update("\n".join(lines))
        self.query_one("#warnings").display = True
        leave = (
            t("Zweiter Schritt offen. F12 weiter zu: {}", outcome.next_plan.action)
            if outcome.next_plan
            else t("F12 zurück")
        )
        self.query_one("#ask", Label).update(escape(leave) + (t(", F10 Beleg anhängen") if self.can_attach() else ""))
        self.refresh_top()
        self.refresh_bindings()
        self.query_one("#plan").focus()
        self.query_one("#warnings").scroll_visible(animate=False)
        if outcome.status == BOOKED:
            self.session.masters.reload()

    def became_of_receipt(self, outcome: Outcome) -> list[str]:
        name, done = self.plan.receipt.upload.name, outcome.status == BOOKED
        color = "green" if done and not outcome.differences else "red" if outcome.status == REFUSED else "yellow"
        what = t("Beleg {} angehängt", name) if done else t("Beleg {}: {}", name, t(outcome.status))
        lines = [f"[bold {color}]{escape(what)}[/]  {escape(outcome.message)}"]
        lines.append(t("Kontrolle: {}", escape(outcome.check)))
        lines += [f"[bold red]{t('Abweichung: {}', escape(d))}[/]" for d in outcome.differences]
        if outcome.status == REFUSED:
            lines.append(f"[bold yellow]{t('Die Buchung steht ohne den Beleg. F10 hängt ihn an.')}[/]")
        elif not done:
            lines.append(f"[bold yellow]{t('Bitte in Zoho nachsehen, ob der Beleg dort hängt.')}[/]")
        if outcome.number:
            lines.append(f"[dim]{t('Protokoll {}', escape(outcome.number))}[/]")
        return lines

    def can_attach(self) -> bool:
        return bool(
            self.outcome
            and self.outcome.status == BOOKED
            and self.outcome.record
            and self.outcome.next_plan is None  # that is the receipt already
            and not (self.outcome.receipt and self.outcome.receipt.status not in (BOOKED, REFUSED))
            and self.module.attachment
            and self.plan.target == target_of(self.module)  # and not something below it, such as a refund
            and not self.plan.deletes
            and not self.plan.sends
        )

    def action_receipt(self) -> None:
        if not self.can_attach():
            self.say(t("Ein Beleg lässt sich erst nach der Buchung anhängen"), "warn")
            return
        attach(self, self.module, self.outcome.record)

    def check_action(self, action: str, parameters: tuple) -> bool | None:
        return action != "receipt" or self.can_attach()

    def action_body(self) -> None:
        view, req = self.query_one("#technical", Static), self.plan.request
        text = f"{req.method} {req.product}/{req.path}{in_address(req)}"
        if req.form:
            text += "\n" + t("Als Formular: {}", fields(req.body))
        elif req.body is not None:
            text += "\n" + json.dumps(req.body, indent=1, ensure_ascii=False)
        if file := req.upload or (self.plan.receipt and self.plan.receipt.upload):
            text += t("\nDatei {}, Feld {}, {} Bytes", file.name, file.field, len(file.content))
        view.update(escape(text))
        view.display = not view.display

    def action_back(self) -> None:
        if self.booking:
            self.say(t("Die Buchung läuft, bitte warten"), "warn")
            return
        self.dismiss(self.outcome)


def attach(screen: BaseScreen, module: Module, record: dict, done=None) -> None:
    """Ask for a file, then preview and confirm its upload."""

    def chosen(text: str | None) -> None:
        if not text:
            if done:
                done(None)
            return
        try:
            plan = attachment_plan(module, record, Path(clean_path(text)), screen.session.company)
        except InputError as exc:
            screen.say(str(exc), "error")
            return
        screen.app.push_screen(PreviewScreen(plan, module), done)

    session = screen.session
    screen.app.push_screen(ReceiptDialog(session.settings.export_path, session.receipts), chosen)


class BatchPreview(PreviewScreen):
    """Several bookings in one table with one confirmation, and afterwards what became of each of them."""

    def __init__(self, batch: Batch):
        super().__init__(batch, None)

    def look(self) -> Review:
        return self.session.gate.review_all(self.plan)

    def send(self, review: Review, typed: str) -> list[Outcome]:
        return self.session.gate.execute_all(self.plan, review, typed)

    def can_attach(self) -> bool:
        return False

    def rest(self) -> str:
        """What is said about those that were not sent."""
        return t("Danach wurde angehalten. Der Rest ist nicht gesendet.")

    def booked(self, outcomes: list[Outcome]) -> None:
        self.booking = self.app.booking = False
        self.outcome = outcomes
        self.query_one("#word").display = False
        plans = self.plan.plans
        became = [outcome.status for outcome in outcomes] + [HELD] * (len(plans) - len(outcomes))
        head, *rows = self.plan.table
        table = ((t("Ergebnis"), *head), *((t(status), *row) for status, row in zip(became, rows, strict=True)))
        self.show_table(table)
        for i, status in enumerate(became):
            color = {BOOKED: "green", REFUSED: "red"}.get(status, "yellow")
            cell = Text(t(status), style=f"bold {color}")
            self.query_one("#plan-lines", DataTable).update_cell_at(Coordinate(i, 0), cell)
        done = sum(outcome.status == BOOKED for outcome in outcomes)
        color = "green" if done == len(plans) and not any(o.differences for o in outcomes) else "yellow"
        lines = [f"[bold {color}]{t('{} von {} Einträgen gebucht', done, len(plans))}[/]"]
        if len(outcomes) < len(plans):
            lines.append(self.rest())
        end = outcomes[-1]  # only the last one can be anything but booked as planned
        if end.status != BOOKED or end.differences or not (end.record or end.gone):
            where = ", ".join(self.plan.table[len(outcomes)][:3])
            lines.append(f"[bold]{escape(where)}[/]: {escape(end.message)}")
            lines.append(t("Kontrolle: {}", escape(end.check)))
            lines += [f"[bold red]{t('Abweichung: {}', escape(d))}[/]" for d in end.differences]
            if end.status not in (BOOKED, REFUSED):
                lines.append(f"[bold yellow]{t(UNSURE)}[/]")
        elif done:
            lines.append(t("Kontrolle: {}", t("jeder Eintrag zurückgelesen, alles stimmt überein")))
        numbers = [outcome.number for outcome in outcomes if outcome.number]
        if numbers:
            span = numbers[0] if len(numbers) == 1 else f"{numbers[0]} {t('bis')} {numbers[-1]}"
            lines.append(f"[dim]{t('Protokoll {}', escape(span))}[/]")
        self.query_one("#warnings", Static).update("\n".join(lines))
        self.query_one("#warnings").display = True
        self.query_one("#ask", Label).update(escape(t("F12 zurück")))
        self.refresh_top()
        self.refresh_bindings()
        self.query_one("#plan").focus()
        self.query_one("#warnings").scroll_visible(animate=False)

    def action_body(self) -> None:
        view = self.query_one("#technical", Static)
        requests = (plan.request for plan in self.plan.plans)
        view.update(
            escape(
                "\n".join(
                    f"{r.method} {r.product}/{r.path}{in_address(r)} "
                    + (json.dumps(r.body, ensure_ascii=False) if r.body else "")
                    for r in requests
                )
            )
        )
        view.display = not view.display
