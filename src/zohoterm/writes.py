"""The gate: the only way from a form to a booking in Zoho.

Plan (what would be sent) -> review (duplicates, earlier bookings) -> confirmation typed by
the person -> log -> one request -> verdict -> read back and compare -> log.

A Batch shows several plans in one preview and takes one confirmation for all of them. From there on
every plan goes the same way on its own, and the first one that is not simply booked ends it.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal

from .api import _ISSUER, ApiError, Permit, Reply, Request, Upload, ZohoClient
from .config import WRITE
from .i18n import t
from .journal import BookingLog, LogError
from .taccounts import Entry
from .token import TokenError
from .values import show_amount, to_decimal

BOOKED, REFUSED, UNCLEAR = "gebucht", "abgelehnt", "unklar"
STAMPS = ("last_modified_time", "updated_time")  # credit notes are documented with the second
LATE = (2, 4)  # seconds before the lists are read once more

LABELS = {
    "date": "Datum",
    "journal_date": "Datum",
    "due_date": "Fällig",
    "expiry_date": "Gültig bis",
    "delivery_date": "Liefertermin",
    "shipment_date": "Liefertermin",
    "total": "Gesamt",
    "amount": "Betrag",
    "vendor_id": "Lieferant",
    "customer_id": "Kunde",
    "balance": "Offen",
    "account_id": "Konto",
    "bill_number": "Rechnungsnummer",
    "estimate_number": "Nummer",
    "salesorder_number": "Nummer",
    "estimate_id": "Angebot",
    "salesorder_item_id": "Zeile des Auftrags",
    "purchaseorder_number": "Nummer",
    "purchaseorder_ids": "Bestellungen",
    "creditnote_number": "Nummer",
    "vendor_credit_number": "Nummer",
    "subject_content": "Betreff",
    "paid_through_account_id": "Bezahlt über",
    "currency_id": "Währung",
    "currency_code": "Währung",
    "exchange_rate": "Kurs",
    "reference_number": "Referenz",
    "line_items": "Zeilen",
    "bills": "Eingangsrechnungen",
    "invoices": "Rechnungen",
    "bills_credited": "Eingangsrechnungen",
    "reimbursements": "Erstattet",
    "amount_applied": "Angerechnet",
    "tax_id": "Steuer",
    "description": "Beschreibung",
    "status": "Status",
    "contact_name": "Name",
    "payment_terms": "Zahlungsziel",
    "custom_fields": "Zusatzfelder",
    "documents": "Belege",
    "debit_or_credit": "Soll/Haben",
    "report_id": "Bericht",
    "report_name": "Name",
    "expenses": "Auslagen",
    "approver_id": "Genehmigt von",
    "advance_payments": "Vorschüsse",
    "trip_id": "Reise",
    "trip_name": "Name",
    "travel_type": "Art",
    "destination_country_code": "Zielland",
    "is_visa_required": "Visum nötig",
    "business_purpose": "Zweck",
    "budget": "Budget",
    "itineraries": "Abschnitte",
    "cancelled_itineraries": "Stornierte Abschnitte",
    "refund_date": "Zurückgezahlt am",
    "merchant_id": "Händler",
    "category_id": "Kategorie",
    "rate": "Preis",
    "quantity": "Menge",
    "from_account_id": "Von Konto",
    "to_account_id": "Nach Konto",
    "is_reimbursable": "Erstattungsfähig",
    "notes": "Notiz",
    "payment_mode": "Zahlart",
    "refund_mode": "Zahlart",
    "contact_type": "Art",
    "item_total": "Zeilenbetrag",
    "project_id": "Projekt",
    "terms": "Bedingungen",
    "is_emailed": "Per Mail versendet",
    "reminders_sent": "Erinnerungen",
    "recurrence_name": "Name",
    "recurrence_frequency": "Turnus",
    "repeat_every": "Abstand",
    "start_date": "Beginn",
    "end_date": "Endet am",
    "task_id": "Aufgabe",
    "user_id": "Benutzer",
    "transactions": "Buchungen",
    "log_date": "Tag",
    "log_time": "Stunden",
    "is_billable": "Abrechenbar",
    "timesheet_custom_fields": "Zusatzfelder",
    "time_entry_ids": "Erfasste Zeiten",
    "name": "Name",
    "product_type": "Art",
    "item_type": "Verwendung",
    "unit": "Einheit",
    "sku": "Artikelnummer",
    "purchase_rate": "Einkaufspreis",
    "purchase_account_id": "Aufwandskonto",
    "purchase_description": "Einkaufstext",
    "project_name": "Name",
    "billing_type": "Abrechnung",
    "budget_type": "Budget",
    "budget_amount": "Budget als Betrag",
    "budget_hours": "Budget in Stunden",
    "tasks": "Aufgaben",
    "users": "Mitarbeiter im Projekt",
    "task_name": "Name",
    "account_name": "Name",
    "account_code": "Code",
    "account_type": "Art",
    "parent_account_id": "Übergeordnet",
    "is_active": "Aktiv",
    "tax_name": "Name",
    "tax_percentage": "Prozent",
    "tax_type": "Art",
    "asset_name": "Name",
    "fixed_asset_type_id": "Anlagenart",
    "fixed_asset_type_name": "Name",
    "asset_account_id": "Anlagekonto",
    "asset_cost": "Anschaffungskosten",
    "asset_purchase_date": "Gekauft am",
    "current_asset_value": "Buchwert",
    "depreciation_method": "Abschreibung",
    "depreciation_percentage": "Satz in Prozent",
    "depreciation_frequency": "Turnus",
    "total_life": "Nutzungsdauer",
    "total_life_basis": "Nutzungsdauer gezählt in",
    "computation_type": "Berechnung",
    "depreciation_start_date": "Abschreibung ab",
    "dep_start_value": "Startwert",
    "salvage_value": "Restwert",
    "expense_account_id": "Aufwand auf",
    "depreciation_account_id": "Wertberichtigung",
    "serial_no": "Seriennummer",
    "warranty_expiry_date": "Garantie bis",
    "associated_transactions": "Belege",
}


class GateError(RuntimeError):
    """The gate refuses; nothing was sent."""


@dataclass(frozen=True)
class Target:
    """Where the booked record can be read: path with {id}, the key around it, its id field."""

    path: str
    wrapper: str  # "a|b" where Zoho uses two names
    id_field: str
    product: str = "books"


@dataclass(frozen=True)
class Search:
    """A read-only look for records that say the same as the plan."""

    path: str
    key: str
    params: dict
    match: Callable[[dict], bool]
    describe: Callable[[dict], str]
    product: str = "books"
    within: str = ""  # the rows stand in a record with this name, such as the tasks of a project


@dataclass(frozen=True)
class Source:
    """The record a new one is made from, such as the quote behind an invoice or the credit behind a refund.

    It must still be the same right before sending, and afterwards it has to show what became of it. Where the
    documentation does not say what that is, `expect` is empty and the new record alone has to tell.
    """

    target: Target
    before: dict
    expect: dict
    name: str

    @property
    def record_id(self) -> str:
        return str(self.before[self.target.id_field])


@dataclass(frozen=True)
class Taken:
    """Many records that a new one uses up, such as the hours on an invoice. None of them may be used twice."""

    name: str
    ready: Callable[[ZohoClient], str]  # asked right before sending: what speaks against it, or ""
    look: Callable[[ZohoClient, str], str]  # asked afterwards with the new id: which do not show it, or ""


@dataclass(frozen=True)
class Traced:
    """What Zoho shows of a request whose answer names no record."""

    done: bool
    text: str
    record_id: str = ""  # of the record it left behind


@dataclass(frozen=True)
class Trace:
    """For requests that Zoho answers with a message only, such as those about a line of the bank."""

    ready: Callable[[ZohoClient], str]  # asked right before sending: what speaks against it, or ""
    look: Callable[[ZohoClient], Traced]  # asked afterwards
    doubtful: bool = False  # Zoho may say no and leave something behind all the same


@dataclass(frozen=True)
class Receipt:
    """A file that goes to the new record right after the booking, shown in its preview and confirmed with it."""

    upload: Upload
    plan: Callable[[dict], Plan]  # made from the record that was read back


@dataclass(frozen=True)
class Plan:
    company: str  # key of the company the plan was made for
    action: str  # "Bill anlegen"
    request: Request
    preview: tuple[tuple[str, str], ...]  # label and value, as the person reads it
    table: tuple[tuple[str, ...], ...] = ()  # line items, first row is the head
    target: Target | None = None
    record_id: str = ""  # known for changes, empty for a new record
    expect: dict = field(default_factory=dict)  # what the read-back must show
    before: dict | None = None  # the record as it was, kept in the log
    search: Search | None = None
    notes: tuple[str, ...] = ()  # shown in the preview as a warning
    deletes: bool = False
    sends: bool = False  # a mail leaves the house
    text: str = ""  # the mail to read in the preview
    # the next booking, made from the record this one left; it gets its own preview and confirmation
    then: Callable[[dict], Plan] | None = None
    receipt: Receipt | None = None
    source: Source | None = None  # what the new record is made from
    taken: Taken | None = None  # what it uses up
    entries: tuple[Entry, ...] = ()  # of a journal, shown as T accounts
    trace: Trace | None = None
    # for what goes back with the record but is not named in it: what has changed there meanwhile, or ""
    beside: Callable[[], str] | None = None

    @property
    def digest(self) -> str:
        req = self.request
        content = [self.company, req.method, req.product, req.path, req.params, req.body]
        if req.form:
            content.append("form")
        if req.upload:
            content += [req.upload.name, hashlib.sha256(req.upload.content).hexdigest()]
        text = json.dumps(content, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(text.encode()).hexdigest()

    @property
    def seal(self) -> str:
        """What a confirmation is for: the booking and the receipt. The log knows a booking by its digest alone."""
        if not self.receipt:
            return self.digest
        file = self.receipt.upload
        parts = (self.digest, file.field, file.name, hashlib.sha256(file.content).hexdigest())
        return hashlib.sha256("\n".join(parts).encode()).hexdigest()


@dataclass(frozen=True)
class Batch:
    """Several bookings, such as the hours of a week or marked rows: one preview, one confirmation."""

    action: str
    plans: tuple[Plan, ...]
    preview: tuple[tuple[str, str], ...] = ()
    table: tuple[tuple[str, ...], ...] = ()  # one row for each plan below the head, in the order of sending
    notes: tuple[str, ...] = ()
    text: str = ""
    entries: tuple[Entry, ...] = ()
    sends: bool = False

    @property
    def digest(self) -> str:
        return hashlib.sha256("".join(plan.digest for plan in self.plans).encode()).hexdigest()


@dataclass
class Review:
    digest: str
    word: str  # what must be typed
    duplicates: list[str]
    earlier: list[str]
    spent: bool = False
    parts: list[Review] = field(default_factory=list)  # of a batch: one for each plan


@dataclass
class Outcome:
    status: str
    message: str
    record_id: str = ""
    record: dict | None = None
    differences: list[str] = field(default_factory=list)
    check: str = ""  # what the read-back found
    gone: bool = False  # deleted, or no longer in the list it was opened from
    number: str = ""  # number of the booking in the log
    next_plan: Plan | None = None  # what plan.then made of the record
    receipt: Outcome | None = None  # what became of the receipt that was confirmed with it


def normalise(typed: str) -> str:
    return " ".join(typed.upper().replace("Ö", "OE").split())


def differences(expected, found, label: str = "") -> list[str]:
    """What the record says differently from the plan. Only fields named in the plan are compared."""
    if callable(expected):
        problem = expected(found)
        return [f"{label}: {problem}"] if problem else []
    if isinstance(expected, dict):
        if not isinstance(found, dict):
            return [t("{} fehlt", label or t("Datensatz"))]
        out = []
        for key, value in expected.items():
            name = t(LABELS.get(key, key))
            out += differences(value, found.get(key), f"{label} {name}".strip())
        return out
    if isinstance(expected, (list, tuple)):
        rows = found if isinstance(found, list) else []
        if len(rows) != len(expected):
            return [t("{}: {} erwartet, {} gefunden", label, len(expected), len(rows))]
        out = []
        for number, (want, have) in enumerate(zip(expected, rows, strict=True), 1):
            out += differences(want, have, f"{label} {number}")
        return out
    if isinstance(expected, bool):
        return [] if bool(found) is expected else [t("{}: {} erwartet, {} gefunden", label, expected, found)]
    if isinstance(expected, (int, float, Decimal)):
        have = to_decimal(found)
        # half a cent, and a relative part for exchange rates that Zoho rounds
        if have is not None and abs(have - Decimal(str(expected))) <= Decimal("0.005"):
            return []
        shown = show_amount(found) if have is not None else (found or t("leer"))
        return [t("{}: {} erwartet, {} gefunden", label, show_amount(expected), shown)]
    want, have = " ".join(str(expected or "").split()), " ".join(str(found or "").split())
    return [] if want == have else [t("{}: '{}' erwartet, '{}' gefunden", label, want, have or t("leer"))]


def judge(reply: Reply) -> tuple[str, str]:
    """Booked, refused or unclear, and why. Doubt always means unclear."""
    if not reply.sent:
        return REFUSED, t("Keine Verbindung zu Zoho ({}). Es ging nichts hinaus.", reply.error)
    if reply.error:
        return UNCLEAR, t("Gesendet, aber keine Antwort erhalten ({}).", reply.error)
    body = reply.body
    if body is None or "code" not in body:
        return UNCLEAR, t("HTTP {} ohne lesbare Antwort.", reply.status)
    text = t("{} (HTTP {}, Code {})", body.get("message") or t("ohne Meldung"), reply.status, body["code"])
    if reply.status >= 500 or 300 <= reply.status < 400:
        return UNCLEAR, text
    if 200 <= reply.status < 300 and str(body["code"]) == "0":
        if wrong := complaints(body):  # then only the record shows what has become of it
            return UNCLEAR, f"{text} {'; '.join(wrong)}"
        return BOOKED, text
    return REFUSED, text


def complaints(body: dict) -> list[str]:
    """What Zoho Expense has to say against a request that it calls a success. Its web page looks there too."""
    data = body.get("data")
    if isinstance(data, dict):  # a summary can come as words alone
        found = data.get("error_summary")
        rows = found if isinstance(found, list) else [found]
    else:
        rows = [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []
    said = [row.get("message") if isinstance(row, dict) else row for row in rows]
    return [" ".join(text.split()) for text in said if isinstance(text, str) and text.strip()]


def booked_record(body: dict | None, target: Target) -> dict:
    """The record in the answer; Zoho Expense wraps a new expense in a list."""
    for key in (name + end for name in target.wrapper.split("|") for end in ("", "s")):
        node = (body or {}).get(key)
        if isinstance(node, list) and len(node) == 1:
            node = node[0]
        if isinstance(node, dict):
            return node
    # a single account is documented without the key around it
    return body if body and target.id_field in body else {}


class Gate:
    def __init__(
        self, client: ZohoClient, log: BookingLog, level: Callable[[], str], word: Callable[[], str] | None = None
    ):
        self.client, self.log, self._level = client, log, level
        self._word = word or (lambda: client.company.word)  # it can be changed while the company is open
        self.write_mode = False

    # --- the switch ---

    def switch_on(self) -> None:
        if self._level() != WRITE:
            raise GateError(t("{} ist auf diesem Rechner nicht zum Schreiben freigegeben.", self.client.company.name))
        self.write_mode = True

    def switch_off(self) -> None:
        self.write_mode = False

    def _check_open(self, plan: Plan) -> None:
        if not self.write_mode or self._level() != WRITE:
            raise GateError(t("Lesemodus: Es wird nichts gebucht."))
        if plan.company != self.client.company.key:
            raise GateError(t("Der Plan gehört zu einer anderen Firma."))

    # --- before ---

    def _look(self, search: Search, kept: dict | None = None) -> list[dict]:
        """What fits the search. With `kept`, searches that ask the same share one answer."""
        kept, asked = {} if kept is None else kept, repr((search.product, search.path, search.key, search.params))
        if asked not in kept:
            kept[asked] = list(self._rows(search))
        return [row for row in kept[asked] if search.match(row)]

    def _rows(self, search: Search) -> Iterable[dict]:
        if not search.within:
            return self.client.pages(search.path, search.key, search.params, search.product)
        record = self.client.get(search.path, search.params, search.product).get(search.within)
        if not isinstance(record, dict):
            raise ApiError(t("{}: Antwort ohne '{}'", search.path, search.within))
        return record.get(search.key) or []

    def review_all(self, batch: Batch) -> Review:
        """The same look for every plan of a batch, and one confirmation that names the worst of it."""
        kept: dict = {}
        parts = [self.review(plan, kept) for plan in batch.plans]
        duplicates = [text for part in parts for text in part.duplicates]
        earlier = [text for part in parts for text in part.earlier]
        word = self._word()
        if any(plan.deletes for plan in batch.plans):
            word += t(" LÖSCHEN")
        if duplicates or earlier:
            word += t(" DOPPELT")
        return Review(batch.digest, word, duplicates, earlier, parts=parts)

    def review(self, plan: Plan, kept: dict | None = None) -> Review:
        """Look for the same booking in Zoho and in the log. Reads only."""
        found = self._look(plan.search, kept) if plan.search else []
        duplicates = [plan.search.describe(row) for row in found]
        earlier = [
            f"{row['zeit'][:16].replace('T', ' ')} {row['aktion']}: {t(row['ergebnis'])}"
            for row in self.log.earlier(plan.digest)
        ]
        word = self._word()
        if plan.deletes:
            word += t(" LÖSCHEN")
        elif duplicates or earlier:
            word += t(" DOPPELT")
        elif plan.sends:
            word += t(" SENDEN")
        return Review(plan.seal, word, duplicates, earlier)

    # --- the booking ---

    def execute(self, plan: Plan, review: Review, typed: str) -> Outcome:
        self._check_open(plan)
        self._confirm(plan.seal, review, typed)
        outcome = self._book(plan, review)
        if plan.receipt and outcome.status == BOOKED and outcome.record and not outcome.differences:
            outcome.receipt = self._attach(plan, outcome)
            if outcome.receipt and outcome.receipt.record:
                outcome.record = outcome.receipt.record
        return outcome

    def _attach(self, plan: Plan, booked: Outcome) -> Outcome | None:
        """The receipt that was confirmed with this booking. None if that needs a look of its own first."""
        try:
            step = plan.receipt.plan(booked.record)
            to = (step.target, step.record_id, step.request.method, step.deletes, step.sends)
            if step.request.upload != plan.receipt.upload or to != (
                plan.target,
                booked.record_id,
                "POST",
                False,
                False,
            ):
                return None  # only this file, and only to this record
            if set(step.notes) - set(plan.notes) or self.log.earlier(step.digest):
                return None  # a warning that was not in the preview
            self._check_open(step)
            return self._book(step, Review(step.seal, "", [], [], spent=True), again=True)
        except (GateError, LogError) as exc:
            return Outcome(REFUSED, str(exc), booked.record_id, check=t("nichts gebucht"))
        except Exception as exc:  # the booking is done, and its result must not get lost
            text = str(exc) or type(exc).__name__
            return Outcome(UNCLEAR, text, booked.record_id, check=t("nicht prüfbar, bitte in Zoho nachsehen"))

    def execute_all(self, batch: Batch, review: Review, typed: str) -> list[Outcome]:
        """Book what was shown and confirmed together, one after the other.

        Anything but a booking that reads back as planned ends it, so the list can be shorter than the batch.
        """
        for plan in batch.plans:
            self._check_open(plan)
        self._confirm(batch.digest, review, typed)
        outcomes: list[Outcome] = []
        ours: list[str] = []  # what this confirmation has booked is no answer to where a lost request went
        for plan, part in zip(batch.plans, review.parts, strict=True):
            try:
                self._check_open(plan)
                outcome = self._book(plan, part, tuple(ours), again=bool(outcomes))
            except GateError as exc:
                outcome = Outcome(REFUSED, str(exc), plan.record_id, check=t("nichts gebucht"))
            except Exception as exc:  # those before it are booked, and their results must not get lost
                outcome = Outcome(UNCLEAR, str(exc) or type(exc).__name__, plan.record_id)
                outcome.check = t("nicht prüfbar, bitte in Zoho nachsehen")
            outcomes.append(outcome)
            if outcome.status != BOOKED or outcome.differences or not (outcome.record or outcome.gone):
                break
            if plan.search:
                ours.append(plan.search.describe(outcome.record))
        return outcomes

    @staticmethod
    def _confirm(digest: str, review: Review, typed: str) -> None:
        if review.digest != digest:
            raise GateError(t("Der Plan hat sich seit der Vorschau geändert."))
        if review.spent:
            raise GateError(t("Diese Vorschau ist verbraucht. Eine Buchung wird nie wiederholt."))
        if normalise(typed) != normalise(review.word):
            raise GateError(t("Zur Bestätigung bitte {} eintippen.", review.word))
        review.spent = True

    def _book(self, plan: Plan, review: Review, ours: tuple[str, ...] = (), again: bool = False) -> Outcome:
        try:
            # right after another booking the token needs no test of its own, that one was just read back with it
            token = self.client.tokens.current() if again else self.client.prepare()
            self._still_the_same(plan)
        except (ApiError, TokenError) as exc:
            raise GateError(t("Vor dem Senden abgebrochen, es ging nichts hinaus: {}", exc)) from exc

        req = plan.request
        number = f"{plan.digest[:8]}-{self._next_number(plan.digest)}"
        common = {"vorgang": number, "firma": plan.company, "aktion": plan.action, "fingerabdruck": plan.digest}
        upload = None
        if req.upload:
            upload = {
                "name": req.upload.name,
                "bytes": len(req.upload.content),
                "sha256": hashlib.sha256(req.upload.content).hexdigest(),
            }
        try:
            self.log.write(
                "gesendet",
                **common,
                anfrage={
                    "methode": req.method,
                    "produkt": req.product,
                    "pfad": req.path,
                    "parameter": req.params,
                    "inhalt": req.body,
                    **({"formular": True} if req.form else {}),
                    "datei": upload,
                },
                vorher=plan.before,
                hinweise=review.duplicates + review.earlier,
            )
        except LogError as exc:
            raise GateError(t("{}. Ohne Protokoll wird nicht gebucht.", exc)) from exc

        reply = self.client.transmit(Permit(_ISSUER, req), token)
        status, message = judge(reply)
        outcome = Outcome(status, message, plan.record_id, number=number)
        if status == BOOKED and plan.target and not outcome.record_id:
            outcome.record_id = str(booked_record(reply.body, plan.target).get(plan.target.id_field) or "")
        self._log_after(
            "ergebnis", outcome, **common, status=status, meldung=message, http=reply.status, id=outcome.record_id
        )
        self._read_back(plan, outcome, (*review.duplicates, *ours))
        self._log_after(
            "zurückgelesen",
            outcome,
            **common,
            id=outcome.record_id,
            kontrolle=outcome.check,
            abweichungen=outcome.differences,
        )
        return outcome

    def _next_number(self, digest: str) -> int:
        return 1 + sum(1 for row in self.log.bookings() if row.get("fingerabdruck") == digest)

    def _log_after(self, step: str, outcome: Outcome, **fields) -> None:
        # the booking has happened: a full disk must not hide its result
        try:
            self.log.write(step, **fields)
        except LogError as exc:
            outcome.message += t(" ACHTUNG: {}", exc)

    def _still_the_same(self, plan: Plan) -> None:
        """A change replaces the whole record, so nobody else may have touched it meanwhile."""
        if plan.before and plan.target and plan.record_id:
            if self._moved_on(plan, self._fetch(plan.target, plan.record_id)):
                raise GateError(t("Der Datensatz wurde in Zoho inzwischen geändert. Bitte neu laden."))
        if source := plan.source:
            now, before = self._fetch(source.target, source.record_id), source.before
            # not every record names the time of its last change, then what is open has to tell
            known = [key for key in STAMPS if before.get(key) and now.get(key)]
            known += [key for key in ("balance",) if key in before and key in now]
            if any(now.get(key) != before.get(key) for key in ("status", *known)):
                raise GateError(t("{} wurde in Zoho inzwischen geändert. Bitte neu laden.", source.name))
        for asked in (plan.taken, plan.trace):
            if asked and (problem := asked.ready(self.client)):
                raise GateError(problem)
        if plan.beside and (problem := plan.beside()):
            raise GateError(problem)

    @staticmethod
    def _moved_on(plan: Plan, now: dict) -> bool:
        # that of a recurring expense is documented as a blank, which says nothing
        known = [key for key in STAMPS if all(str(row.get(key) or "").strip() for row in (plan.before, now))]
        if not known and plan.request.method in ("PUT", "DELETE"):
            # bookings of the bank are documented with neither, then all that is about to be replaced counts
            wanted = plan.request.body or now
            known = [key for key in wanted if key in plan.before and key in now]
        if not known:  # an asset names no time of its last change, but Zoho goes on writing it down
            known = [key for key in ("status", "current_asset_value") if key in plan.before and key in now]
        # an invoice may have taken up the hours without touching the time of their last change
        known += [key for key in ("billed_status",) if key in plan.before and key in now]
        return any(plan.before[key] != now[key] for key in known)

    def _fetch(self, target: Target, record_id: str) -> dict:
        body = self.client.get(target.path.format(id=record_id), product=target.product, essential=True)
        return booked_record(body, target)

    def _read_back(self, plan: Plan, outcome: Outcome, known: tuple[str, ...]) -> None:
        if outcome.status == REFUSED and not (plan.trace and plan.trace.doubtful):
            outcome.check = t("nichts gebucht")
            return
        try:
            if outcome.status == REFUSED:
                if (traced := plan.trace.look(self.client)).done:
                    outcome.status, outcome.record_id = UNCLEAR, traced.record_id
                    outcome.check = t("abgelehnt, und trotzdem: {}", traced.text)
                else:
                    outcome.check = t("nichts gebucht")
            elif plan.trace:
                self._read_trace(plan, outcome)
            elif plan.target and outcome.record_id and (plan.expect or not plan.sends):
                self._read_record(plan, outcome)
            elif plan.search:
                fresh = [text for text in map(plan.search.describe, self._look(plan.search)) if text not in known]
                missing = (
                    t("in Zoho noch nicht verzeichnet, bitte dort nachsehen, bevor noch einmal gesendet wird")
                    if plan.sends
                    else t("in Zoho nicht gefunden, bitte dort nachsehen, bevor neu gebucht wird")
                )
                outcome.check = t("in Zoho gefunden: ") + "; ".join(fresh) if fresh else missing
            else:
                outcome.check = t("nicht prüfbar, bitte in Zoho nachsehen")
            if plan.source and plan.source.expect:
                self._read_source(plan.source, outcome)
            if plan.taken:
                self._read_taken(plan.taken, outcome)
        except Exception as exc:  # the request is out: whatever Zoho answers now must not hide its result
            outcome.check = t("Zurücklesen fehlgeschlagen: {}", exc or type(exc).__name__)

    def _read_trace(self, plan: Plan, outcome: Outcome) -> None:
        """The same check without an id in the answer: the lists of Zoho say what has become of the request."""
        traced = plan.trace.look(self.client)
        for seconds in LATE:  # Zoho has said yes, but its lists can be a moment behind
            if traced.done or outcome.status != BOOKED:
                break
            time.sleep(self.client.pause * seconds)
            traced = plan.trace.look(self.client)
        # a record that was changed in its place is still where it was opened
        stays = bool(plan.record_id) and traced.record_id == plan.record_id
        outcome.check, outcome.gone = traced.text, traced.done and not stays
        if not traced.done:
            if outcome.status == BOOKED:
                outcome.differences, outcome.check = [traced.text], t("weicht ab")
        elif traced.record_id:
            outcome.record_id = traced.record_id
            if plan.target:
                self._read_record(plan, outcome)
                outcome.check = f"{traced.text}, {outcome.check}"

    def _read_record(self, plan: Plan, outcome: Outcome) -> None:
        try:
            outcome.record = self._fetch(plan.target, outcome.record_id)
        except ApiError as exc:
            gone = exc.status in (400, 404)
            if plan.deletes and gone:
                outcome.check, outcome.gone = t("gelöscht, in Zoho nicht mehr vorhanden"), True
                return
            raise
        if plan.deletes:
            outcome.check = t("in Zoho noch vorhanden")
            if outcome.status == BOOKED:
                outcome.differences = [t("Datensatz ist noch vorhanden")]
            return
        outcome.differences = differences(plan.expect, outcome.record)
        outcome.check = t("weicht ab") if outcome.differences else t("zurückgelesen, stimmt überein")

    def _read_source(self, source: Source, outcome: Outcome) -> None:
        """Whether the record behind the new one says what became of it. After a lost answer that is a hint too."""
        found = differences(source.expect, self._fetch(source.target, source.record_id), source.name)
        if outcome.status == BOOKED:
            outcome.differences += found
            if found:
                outcome.check = t("weicht ab")
        else:
            outcome.check += "; " + (
                t("{} zeigt keine Buchung", source.name) if found else t("{} zeigt die Buchung", source.name)
            )

    def _read_taken(self, taken: Taken, outcome: Outcome) -> None:
        """Whether everything the new record uses up says so. After a lost answer that is a hint too."""
        problem = taken.look(self.client, outcome.record_id)
        if outcome.status != BOOKED:
            outcome.check += "; " + (problem or t("{} zeigen die Buchung", taken.name))
            return
        for seconds in LATE:  # Zoho has said yes, but its lists can be a moment behind
            if not problem:
                return
            time.sleep(self.client.pause * seconds)
            problem = taken.look(self.client, outcome.record_id)
        if problem:
            outcome.differences.append(problem)
            outcome.check = t("weicht ab")


_SPACES = re.compile(r"[\s\-_/.]+")


def same_text(left, right) -> bool:
    """Document numbers compared without spaces, dashes, dots and case."""
    a, b = (_SPACES.sub("", str(v or "")).casefold() for v in (left, right))
    return bool(a) and a == b
