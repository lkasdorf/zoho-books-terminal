"""What Zoho has, described in code: lists, columns, filters, sections and actions per module.

Paths, list keys, id fields and field names are those of the Zoho Books v3 and Zoho Expense v1 API.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from .i18n import Text, each, firsts, many, seconds, t
from .values import unpaid, without_receipt


@dataclass(frozen=True)
class Column:
    key: str
    title: str = Text()
    width: int
    kind: str = "text"      # text, amount, whole (amount shown without cents), rate, date, days, status, cycle


@dataclass(frozen=True)
class Section:
    """A table inside a record, such as its lines or its payments."""
    key: str
    title: str = Text()
    columns: tuple[Column, ...]


@dataclass(frozen=True)
class StatusAction:
    key: str
    title: str = Text()
    path: str               # behind {path}/{id}/
    result: dict            # what the read-back must show
    when: tuple             # offered for these statuses
    note: str = Text("")    # a warning in the preview
    never: str = ""         # not offered if this field of the record is true

    @property
    def says(self) -> str:
        """The field that tells what a record is. Accounts have no status, only is_active."""
        return next(iter(self.result))

    def fits(self, record: dict) -> bool:
        return record.get(self.says) in self.when and not (self.never and record.get(self.never))


@dataclass(frozen=True)
class Module:
    key: str
    title: str = Text(read=many)  # plural, for lists
    single: str = Text()
    path: str
    list_key: str
    wrapper: str
    id_field: str
    name_field: str
    columns: tuple[Column, ...]
    head: tuple[Column, ...] = ()       # main fields of the record view, else the columns
    sections: tuple[Section, ...] = ()
    product: str = "books"
    params: dict = field(default_factory=dict)          # always sent
    filters: tuple[tuple[str, dict], ...] = Text((), firsts)    # choices of the status filter
    where: Callable[[dict], bool] | None = None         # checked again on every row
    dates: str = ""                     # field that date_start and date_end work on
    dates_exclude_filter: bool = False  # Zoho drops the dates if filter_by comes along
    search: str = "search_text"         # "" if the list has no search: then the loaded rows are searched
    sorts: tuple[tuple[str, str], ...] = Text((), seconds)
    order: tuple[str, str] = ("", "")   # default sort column and A or D
    party: str = ""                     # contact whose currency counts, for lists that do not name one
    form: str = ""                      # form for F6, 2 and 3
    attachment: str = ""                # "attachment", "receipt" or "documents"
    pdf: bool = False
    mail: bool = False                  # Zoho sends it by mail
    deletable: bool = False
    actions: tuple[StatusAction, ...] = ()
    detail: bool = True                 # False: the list row is all there is
    parts: tuple[str, ...] = ()         # a joined list: the modules its rows come from
    labels: tuple[str, ...] = Text((), each)    # what the rows of each part are called there
    whole: bool = False                 # fetched completely, chosen from and sorted here
    months: int = 0                     # opens with this many months up to today, 0 is everything

    def record_path(self) -> str:
        return self.path + "/{id}"


def _c(key: str, title: str, width: int, kind: str = "text") -> Column:
    return Column(key, title, width, kind)


def _status(*values: str) -> tuple[tuple[str, dict], ...]:
    names = {"All": "Alle", "Draft": "Entwurf", "Sent": "Versendet", "OverDue": "Überfällig", "Overdue": "Überfällig",
             "Paid": "Bezahlt", "PartiallyPaid": "Teilbezahlt", "Void": "Storniert", "Unpaid": "Offen", "Open": "Offen",
             "Active": "Aktiv", "Inactive": "Inaktiv", "Stopped": "Angehalten", "Invited": "Eingeladen", "Invoiced": "Abgerechnet", "Accepted": "Angenommen",
             "Declined": "Abgelehnt", "Expired": "Abgelaufen", "Billable": "Berechenbar",
             "Nonbillable": "Nicht berechenbar", "Reimbursed": "Erstattet", "Submitted": "Eingereicht",
             "Approved": "Genehmigt", "Rejected": "Zurückgewiesen", "TakenBack": "Zurückgeholt", "Uncategorized": "Nicht kategorisiert",
             "Categorized": "Kategorisiert", "ManuallyAdded": "Manuell", "Matched": "Zugeordnet",
             "Excluded": "Ausgeschlossen", "PartiallyInvoiced": "Teils abgerechnet", "Closed": "Geschlossen", "Billed": "Berechnet", "Cancelled": "Stornierte",
             "Cancel": "Stornierte", "FullyDepreciated": "Abgeschrieben", "WriteOff": "Ausgebucht", "Sold": "Verkauft"}
    return tuple((names[v], {"filter_by": f"Status.{v}"}) for v in values)


ALL = {"filter_by": "Status.All"}

LEGS = (
    _c("travel_mode", "Art", 8, "leg"),
    _c("flight.departure_airport_code|hotel.city|car.pick_up_location|train.departure_city|bus.departure_city"
       "|ferry.departure_city", "Von oder Ort", 24),
    _c("flight.arrival_airport_code|car.drop_off_location|train.arrival_city|bus.arrival_city|ferry.arrival_city",
       "Nach", 24),
    _c("flight.departure_date|hotel.check_in_date|car.pick_up_date|train.departure_date|bus.departure_date"
       "|ferry.departure_date", "Beginn", 10, "date"),
    _c("hotel.check_out_date|car.drop_off_date", "Letzter Tag", 11, "date"), _c("description", "Text", 36),
)
SALES_LINES = Section("line_items", "Positionen", (
    _c("name", "Bezeichnung", 22), _c("description", "Beschreibung", 34), _c("account_name", "Konto", 22),
    _c("quantity", "Menge", 9, "rate"), _c("rate", "Preis", 14, "amount"), _c("tax_name", "Steuer", 12),
    _c("item_total", "Betrag", 16, "amount")))
# no account is documented for these, and how much is invoiced only for the inventory of Zoho
ORDERED_LINES = Section("line_items", "Positionen", (
    _c("name", "Bezeichnung", 22), _c("description", "Beschreibung", 34), _c("quantity", "Menge", 9, "rate"),
    _c("quantity_invoiced", "Abgerechnet", 11, "rate"), _c("rate", "Preis", 14, "amount"), _c("tax_name", "Steuer", 12),
    _c("item_total", "Betrag", 16, "amount")))
BILL_LINES = Section("line_items", "Positionen", (
    _c("account_name", "Konto", 28), _c("description", "Beschreibung", 38), _c("quantity", "Menge", 9, "rate"),
    _c("rate", "Preis", 14, "amount"), _c("tax_name", "Steuer", 12), _c("item_total", "Betrag", 16, "amount")))
EXPENSE_LINES = Section("line_items", "Positionen", (
    _c("account_name", "Konto", 28), _c("description", "Beschreibung", 38), _c("tax_name", "Steuer", 12),
    _c("amount", "Betrag", 16, "amount")))
JOURNAL_LINES = Section("line_items", "Buchungszeilen", (
    _c("account_name", "Konto", 32), _c("description", "Beschreibung", 38), _c("debit_or_credit", "S/H", 7),
    _c("amount", "Betrag", 16, "amount"), _c("customer_name", "Kontakt", 20)))
REFUND_COLUMNS = (
    _c("date", "Datum", 10, "date"), _c("refund_mode", "Zahlart", 16), _c("reference_number", "Referenz", 20),
    _c("description", "Beschreibung", 30), _c("amount_fcy|amount", "Betrag", 16, "amount"))
RHYTHM = (_c("repeat_every", "Abstand", 7, "number"), _c("recurrence_frequency", "Turnus", 9, "cycle"))
PROFILE = (_c("status", "Status", 0, "status"), _c("repeat_every", "Abstand", 0, "number"),
           _c("recurrence_frequency", "Turnus", 0, "cycle"), _c("start_date", "Beginn", 0, "date"),
           _c("end_date", "Endet am", 0, "date"))
PROFILE_ACTIONS = (
    StatusAction("stop", "Anhalten", "status/stop", {"status": "stopped"}, ("active",),
                 "Zoho legt danach nichts mehr an, bis es hier oder dort fortgesetzt wird. Schon angelegte Belege bleiben."),
    StatusAction("resume", "Fortsetzen", "status/resume", {"status": "active"}, ("stopped",),
                 "Ob Zoho verstrichene Termine nachholt, ist nicht dokumentiert. Bitte danach in der Liste nachsehen, "
                 "was als Nächstes kommt."))
# for master data that is no longer needed but stands on old documents
PUT_BY = (StatusAction("active", "Aktivieren", "active", {"status": "active"}, ("inactive",)),
          StatusAction("inactive", "Stilllegen", "inactive", {"status": "inactive"}, ("active",)))
CANCELLED = ("cancelled", "cancel", "canceled")  # an asset says the first, which is not documented
IN_USE = ("active", "fully_depreciated")  # an asset that can still be sold or written off
OPENED = ("open", "issued")  # what an order says that has gone to the vendor, the second with the inventory of Zoho
DOCUMENTS = Section("documents", "Belege", (_c("file_name", "Datei", 60), _c("file_size_formatted", "Größe", 10)))

MODULES: dict[str, Module] = {m.key: m for m in (
    # --- sales ---
    Module("invoices", "Rechnungen", "Rechnung", "invoices", "invoices", "invoice", "invoice_id", "invoice_number",
           (_c("date", "Datum", 10, "date"), _c("invoice_number", "Nummer", 16), _c("customer_name", "Kunde", 30),
            _c("reference_number", "Referenz", 16), _c("due_date", "Fällig", 10, "date"),
            _c("status", "Status", 12, "status"), _c("currency_code", "Whg", 4),
            _c("total", "Gesamt", 16, "amount"), _c("balance", "Offen", 16, "amount")),
           head=(_c("invoice_number", "Nummer", 0), _c("customer_name", "Kunde", 0), _c("date", "Datum", 0, "date"),
                 _c("due_date", "Fällig", 0, "date"), _c("status", "Status", 0, "status"),
                 _c("reference_number", "Referenz", 0), _c("currency_code", "Währung", 0),
                 _c("exchange_rate", "Kurs", 0, "rate"), _c("sub_total", "Netto", 0, "amount"),
                 _c("tax_total", "Steuer", 0, "amount"), _c("total", "Gesamt", 0, "amount"),
                 _c("balance", "Offen", 0, "amount"), _c("is_emailed", "Per Mail versendet", 0),
                 _c("reminders_sent", "Erinnerungen", 0), _c("last_reminder_sent_date", "Zuletzt erinnert", 0, "date"),
                 _c("subject_content", "Betreff", 0), _c("notes", "Notiz", 0)),
           sections=(SALES_LINES, Section("salesorders", "Aufträge", (
               _c("salesorder_number", "Nummer", 20), _c("salesorder_order_status", "Status", 18, "status"))), DOCUMENTS),
           filters=_status("All", "Draft", "Sent", "Unpaid", "OverDue", "PartiallyPaid", "Paid", "Void"),
           dates="date", sorts=(("date", "Datum"), ("invoice_number", "Nummer"), ("customer_name", "Kunde"),
                                ("due_date", "Fällig"), ("total", "Gesamt"), ("balance", "Offen")),
           order=("date", "D"), form="invoice", attachment="attachment", pdf=True, mail=True, deletable=True,
           actions=(StatusAction("sent", "Als versendet markieren (ohne Mail)", "status/sent", {"status": "sent"}, ("draft",)),
                    StatusAction("void", "Stornieren", "status/void", {"status": "void"}, ("sent", "overdue", "unpaid")),
                    StatusAction("draft", "Storno aufheben, wieder Entwurf", "status/draft", {"status": "draft"}, ("void",)))),
    Module("estimates", "Angebote", "Angebot", "estimates", "estimates", "estimate", "estimate_id", "estimate_number",
           (_c("date", "Datum", 10, "date"), _c("estimate_number", "Nummer", 16), _c("customer_name", "Kunde", 30),
            _c("reference_number", "Referenz", 16), _c("expiry_date", "Gültig bis", 11, "date"),
            _c("status", "Status", 12, "status"), _c("currency_code", "Whg", 4), _c("total", "Gesamt", 16, "amount")),
           head=(_c("estimate_number", "Nummer", 0), _c("customer_name", "Kunde", 0), _c("date", "Datum", 0, "date"),
                 _c("expiry_date", "Gültig bis", 0, "date"), _c("status", "Status", 0, "status"),
                 _c("reference_number", "Referenz", 0), _c("currency_code", "Währung", 0),
                 _c("exchange_rate", "Kurs", 0, "rate"), _c("sub_total", "Netto", 0, "amount"),
                 _c("tax_total", "Steuer", 0, "amount"), _c("total", "Gesamt", 0, "amount"),
                 _c("is_emailed", "Per Mail versendet", 0), _c("subject_content", "Betreff", 0), _c("notes", "Notiz", 0)),
           sections=(SALES_LINES, DOCUMENTS), filters=_status("All", "Draft", "Sent", "Accepted", "Declined", "Invoiced", "Expired"),
           dates="date", sorts=(("date", "Datum"), ("estimate_number", "Nummer"), ("customer_name", "Kunde"), ("total", "Gesamt")),
           order=("date", "D"), form="estimate", pdf=True, mail=True, deletable=True,
           actions=(StatusAction("sent", "Als versendet markieren (ohne Mail)", "status/sent", {"status": "sent"}, ("draft",)),
                    StatusAction("accepted", "Als angenommen markieren", "status/accepted", {"status": "accepted"}, ("sent",)),
                    StatusAction("declined", "Als abgelehnt markieren", "status/declined", {"status": "declined"}, ("sent",)))),
    # Zoho closes an order by itself once it is invoiced, there is no action for that
    Module("salesorders", "Aufträge", "Auftrag", "salesorders", "salesorders", "salesorder", "salesorder_id", "salesorder_number",
           (_c("date", "Datum", 10, "date"), _c("salesorder_number", "Nummer", 18), _c("customer_name", "Kunde", 30),
            _c("reference_number", "Referenz", 14), _c("shipment_date", "Lieferung", 10, "date"),
            _c("status", "Status", 18, "status"), _c("currency_code", "Whg", 4), _c("total", "Gesamt", 16, "amount")),
           head=(_c("salesorder_number", "Nummer", 0), _c("customer_name", "Kunde", 0), _c("date", "Datum", 0, "date"),
                 _c("shipment_date", "Liefertermin", 0, "date"), _c("status", "Status", 0, "status"),
                 _c("reference_number", "Referenz", 0), _c("currency_code", "Währung", 0),
                 _c("exchange_rate", "Kurs", 0, "rate"), _c("is_inclusive_tax", "Preise brutto", 0),
                 _c("sub_total", "Netto", 0, "amount"), _c("tax_total", "Steuer", 0, "amount"),
                 _c("total", "Gesamt", 0, "amount"), _c("is_emailed", "Per Mail versendet", 0),
                 _c("delivery_method", "Versandart", 0), _c("notes", "Notiz", 0), _c("terms", "Bedingungen", 0)),
           sections=(ORDERED_LINES, Section("invoices", "Rechnungen", (
               _c("invoice_number", "Nummer", 20), _c("date", "Datum", 10, "date"), _c("status", "Status", 16, "status"),
               _c("total", "Gesamt", 16, "amount"), _c("balance", "Offen", 16, "amount"))), DOCUMENTS),
           filters=_status("All", "Draft", "Open", "OverDue", "PartiallyInvoiced", "Invoiced", "Closed", "Void"),
           dates="date", sorts=(("date", "Datum"), ("salesorder_number", "Nummer"), ("customer_name", "Kunde"),
                                ("shipment_date", "Lieferung"), ("total", "Gesamt")),
           order=("date", "D"), form="salesorder", attachment="attachment", pdf=True, mail=True, deletable=True,
           actions=(StatusAction("open", "Öffnen (ohne Mail)", "status/open", {"status": "open"}, ("draft",),
                                 "Der Auftrag geht damit nicht hinaus. Der Kunde erfährt davon nichts."),
                    StatusAction("void", "Stornieren", "status/void", {"status": "void"}, ("open", "overdue"),
                                 "Ob sich ein stornierter Auftrag in Zoho wieder öffnen lässt, ist nicht dokumentiert. Der "
                                 "Kunde erfährt davon nichts."))),
    Module("customerpayments", "Zahlungseingänge", "Zahlungseingang", "customerpayments", "customerpayments", "payment",
           "payment_id", "payment_number",
           (_c("date", "Datum", 10, "date"), _c("payment_number", "Nummer", 14), _c("customer_name", "Kunde", 30),
            _c("reference_number", "Referenz", 20), _c("payment_mode", "Zahlart", 14), _c("invoice_numbers", "Rechnungen", 20),
            _c("currency_code", "Whg", 4), _c("amount", "Betrag", 16, "amount"), _c("unused_amount", "Übrig", 14, "amount")),
           head=(_c("payment_number", "Nummer", 0), _c("customer_name", "Kunde", 0), _c("date", "Datum", 0, "date"),
                 _c("amount", "Betrag", 0, "amount"), _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("bank_charges", "Bankgebühr", 0, "amount"), _c("account_name", "Eingang auf", 0),
                 _c("payment_mode", "Zahlart", 0), _c("reference_number", "Referenz", 0), _c("description", "Beschreibung", 0)),
           sections=(Section("invoices", "Rechnungen", (
               _c("invoice_number", "Nummer", 16), _c("total", "Gesamt", 16, "amount"),
               _c("amount_applied", "Angerechnet", 16, "amount"), _c("balance", "Offen", 16, "amount"))), DOCUMENTS),
           dates="date", order=("date", "D"), sorts=(("date", "Datum"),), party="customer_id", form="customerpayment",
           deletable=True),
    Module("creditnotes", "Gutschriften", "Gutschrift", "creditnotes", "creditnotes", "creditnote", "creditnote_id",
           "creditnote_number",
           (_c("date", "Datum", 10, "date"), _c("creditnote_number", "Nummer", 16), _c("customer_name", "Kunde", 30),
            _c("reference_number", "Referenz", 16), _c("status", "Status", 12, "status"), _c("currency_code", "Whg", 4),
            _c("total", "Gesamt", 16, "amount"), _c("balance", "Offen", 16, "amount")),
           head=(_c("creditnote_number", "Nummer", 0), _c("customer_name", "Kunde", 0), _c("date", "Datum", 0, "date"),
                 _c("status", "Status", 0, "status"), _c("reference_number", "Referenz", 0),
                 _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("sub_total", "Netto", 0, "amount"), _c("tax_total", "Steuer", 0, "amount"),
                 _c("total", "Gesamt", 0, "amount"), _c("balance", "Offen", 0, "amount"), _c("notes", "Notiz", 0)),
           sections=(SALES_LINES, Section("invoices", "Verrechnet mit", (
               _c("invoice_number", "Rechnung", 20), _c("amount", "Betrag", 16, "amount"))),
               Section("creditnote_refunds", "Erstattungen", REFUND_COLUMNS), DOCUMENTS),
           params=ALL, filters=_status("All", "Draft", "Open", "Closed", "Void"), dates="date",
           sorts=(("date", "Datum"), ("creditnote_number", "Nummer"), ("customer_name", "Kunde"), ("total", "Gesamt"),
                  ("balance", "Offen")),
           order=("date", "D"), form="creditnote", attachment="attachment", pdf=True, mail=True, deletable=True,
           actions=(StatusAction("open", "Öffnen (zählt in den Büchern)", "status/open", {"status": "open"}, ("draft",)),
                    StatusAction("void", "Stornieren", "status/void", {"status": "void"}, ("open",)),
                    StatusAction("draft", "Storno aufheben, wieder Entwurf", "status/draft", {"status": "draft"}, ("void",)))),
    # no order for the lists of recurring ones: what Zoho takes as sort_column is documented for expenses only
    Module("recurringinvoices", "Wiederkehrende Rechnungen", "Wiederkehrende Rechnung", "recurringinvoices",
           "recurring_invoices", "recurring_invoice", "recurring_invoice_id", "recurrence_name",
           (_c("recurrence_name", "Name", 28), _c("customer_name", "Kunde", 28), *RHYTHM,
            _c("next_invoice_date", "Nächste", 10, "date"), _c("end_date", "Endet am", 10, "date"),
            _c("status", "Status", 12, "status"), _c("currency_code", "Whg", 4), _c("total", "Gesamt", 16, "amount")),
           head=(_c("recurrence_name", "Name", 0), _c("customer_name", "Kunde", 0), *PROFILE,
                 _c("last_sent_date", "Zuletzt", 0, "date"), _c("next_invoice_date", "Nächste", 0, "date"),
                 _c("payment_terms_label", "Zahlungsziel", 0), _c("reference_number", "Referenz", 0),
                 _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("sub_total", "Netto", 0, "amount"), _c("tax_total", "Steuer", 0, "amount"),
                 _c("total", "Gesamt", 0, "amount"), _c("notes", "Notiz", 0)),
           sections=(SALES_LINES,), filters=_status("All", "Active", "Stopped", "Expired"), form="recurringinvoice",
           deletable=True, actions=PROFILE_ACTIONS),
    Module("customers", "Kunden", "Kunde", "contacts", "contacts", "contact", "contact_id", "contact_name",
           (_c("contact_name", "Name", 34), _c("company_name", "Firma", 28), _c("email", "Mail", 28),
            _c("phone", "Telefon", 18), _c("status", "Status", 9, "status"), _c("currency_code", "Whg", 4),
            _c("outstanding_receivable_amount", "Offen", 16, "amount")),
           head=(_c("contact_name", "Name", 0), _c("company_name", "Firma", 0), _c("email", "Mail", 0),
                 _c("phone", "Telefon", 0), _c("mobile", "Mobil", 0), _c("website", "Internet", 0),
                 _c("currency_code", "Währung", 0), _c("payment_terms_label", "Zahlungsziel", 0),
                 _c("status", "Status", 0, "status"), _c("outstanding_receivable_amount", "Offen", 0, "amount"),
                 _c("billing_address", "Anschrift", 0), _c("notes", "Notiz", 0)),
           sections=(Section("contact_persons", "Ansprechpartner", (
               _c("first_name", "Vorname", 18), _c("last_name", "Nachname", 20), _c("email", "Mail", 32),
               _c("phone", "Telefon", 18))),
               Section("custom_fields", "Zusatzfelder", (_c("label", "Feld", 24), _c("value", "Wert", 40)))),
           params={"contact_type": "customer"}, filters=_status("All", "Active", "Inactive"),
           where=lambda r: r.get("contact_type", "customer") == "customer",
           sorts=(("contact_name", "Name"), ("outstanding_receivable_amount", "Offen"), ("created_time", "Angelegt")),
           order=("contact_name", "A"), form="customer", deletable=True,
           actions=PUT_BY),
    # --- purchases ---
    Module("bills", "Eingangsrechnungen", "Eingangsrechnung", "bills", "bills", "bill", "bill_id", "bill_number",
           (_c("date", "Datum", 10, "date"), _c("bill_number", "Nummer", 20), _c("vendor_name", "Lieferant", 30),
            _c("reference_number", "Referenz", 14), _c("due_date", "Fällig", 10, "date"), _c("status", "Status", 12, "status"),
            _c("currency_code", "Whg", 4), _c("total", "Gesamt", 16, "amount"), _c("balance", "Offen", 16, "amount")),
           head=(_c("bill_number", "Nummer", 0), _c("vendor_name", "Lieferant", 0), _c("date", "Datum", 0, "date"),
                 _c("due_date", "Fällig", 0, "date"), _c("status", "Status", 0, "status"),
                 _c("reference_number", "Referenz", 0), _c("currency_code", "Währung", 0),
                 _c("exchange_rate", "Kurs", 0, "rate"), _c("is_inclusive_tax", "Preise brutto", 0),
                 _c("sub_total", "Netto", 0, "amount"), _c("tax_total", "Steuer", 0, "amount"),
                 _c("total", "Gesamt", 0, "amount"), _c("balance", "Offen", 0, "amount"), _c("notes", "Notiz", 0)),
           sections=(BILL_LINES, Section("payments", "Zahlungen", (
               _c("date", "Datum", 10, "date"), _c("payment_mode", "Zahlart", 16),
               _c("paid_through_account_name", "Bezahlt über", 32), _c("amount", "Betrag", 16, "amount"))),
               Section("purchaseorders", "Bestellungen", (
                   _c("purchaseorder_number", "Nummer", 20), _c("purchaseorder_date", "Datum", 12),
                   _c("purchaseorder_status", "Status", 16, "status"))), DOCUMENTS),
           filters=_status("All", "Open", "Overdue", "PartiallyPaid", "Paid", "Void"), dates="date",
           sorts=(("date", "Datum"), ("bill_number", "Nummer"), ("vendor_name", "Lieferant"), ("due_date", "Fällig"),
                  ("total", "Gesamt"), ("balance", "Offen")),
           order=("date", "D"), form="bill", attachment="attachment", deletable=True,
           actions=(StatusAction("open", "Entwurf öffnen", "status/open", {"status": "open"}, ("draft", "void")),
                    StatusAction("void", "Stornieren", "status/void", {"status": "void"}, ("open", "overdue")))),
    Module("expenses", "Ausgaben", "Ausgabe", "expenses", "expenses", "expense", "expense_id", "reference_number",
           (_c("date", "Datum", 10, "date"), _c("account_name", "Konto", 28), _c("vendor_name", "Lieferant", 22),
            _c("reference_number", "Referenz", 18), _c("description", "Beschreibung", 30),
            _c("paid_through_account_name", "Bezahlt über", 22), _c("currency_code", "Whg", 4),
            _c("total", "Betrag", 16, "amount")),
           head=(_c("date", "Datum", 0, "date"), _c("account_name", "Konto", 0), _c("vendor_name", "Lieferant", 0),
                 _c("merchant_name", "Händler", 0), _c("paid_through_account_name", "Bezahlt über", 0),
                 _c("payment_mode", "Zahlart", 0), _c("reference_number", "Referenz", 0),
                 _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("is_inclusive_tax", "Betrag brutto", 0), _c("tax_name", "Steuer", 0),
                 _c("tax_amount", "Steuerbetrag", 0, "amount"), _c("total", "Betrag", 0, "amount"),
                 _c("status", "Status", 0, "status"), _c("description", "Beschreibung", 0)),
           sections=(EXPENSE_LINES, DOCUMENTS), filters=_status("All", "Billable", "Nonbillable", "Reimbursed", "Invoiced"),
           dates="date", dates_exclude_filter=True,
           sorts=(("date", "Datum"), ("account_name", "Konto"), ("total", "Betrag"), ("reference_number", "Referenz")),
           order=("date", "D"), form="expense", attachment="receipt", deletable=True),
    Module("vendorpayments", "Zahlungsausgänge", "Zahlungsausgang", "vendorpayments", "vendorpayments", "vendorpayment",
           "payment_id", "payment_number",
           (_c("date", "Datum", 10, "date"), _c("payment_number", "Nummer", 14), _c("vendor_name", "Lieferant", 30),
            _c("bill_numbers", "Eingangsrechnungen", 24), _c("reference_number", "Referenz", 18), _c("payment_mode", "Zahlart", 14),
            _c("paid_through_account_name", "Bezahlt über", 24), _c("currency_code", "Whg", 4),
            _c("amount", "Betrag", 16, "amount"), _c("balance", "Übrig", 14, "amount")),
           head=(_c("payment_number", "Nummer", 0), _c("vendor_name", "Lieferant", 0), _c("date", "Datum", 0, "date"),
                 _c("amount", "Betrag", 0, "amount"), _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("balance", "Nicht angerechnet", 0, "amount"), _c("paid_through_account_name", "Bezahlt über", 0),
                 _c("payment_mode", "Zahlart", 0), _c("reference_number", "Referenz", 0), _c("description", "Beschreibung", 0)),
           sections=(Section("bills", "Eingangsrechnungen", (
               _c("bill_number", "Nummer", 20), _c("total", "Gesamt", 16, "amount"),
               _c("amount_applied", "Angerechnet", 16, "amount"), _c("balance", "Offen", 16, "amount"))), DOCUMENTS),
           dates="date", sorts=(("date", "Datum"), ("vendor_name", "Lieferant"), ("amount", "Betrag")), order=("date", "D"),
           party="vendor_id", form="vendorpayment", attachment="attachment", deletable=True),
    Module("vendors", "Lieferanten", "Lieferant", "contacts", "contacts", "contact", "contact_id", "contact_name",
           (_c("contact_name", "Name", 34), _c("company_name", "Firma", 28), _c("email", "Mail", 28),
            _c("phone", "Telefon", 18), _c("status", "Status", 9, "status"), _c("currency_code", "Whg", 4),
            _c("outstanding_payable_amount", "Offen", 16, "amount")),
           head=(_c("contact_name", "Name", 0), _c("company_name", "Firma", 0), _c("email", "Mail", 0),
                 _c("phone", "Telefon", 0), _c("mobile", "Mobil", 0), _c("website", "Internet", 0),
                 _c("currency_code", "Währung", 0), _c("payment_terms_label", "Zahlungsziel", 0),
                 _c("status", "Status", 0, "status"), _c("outstanding_payable_amount", "Offen", 0, "amount"),
                 _c("billing_address", "Anschrift", 0), _c("notes", "Notiz", 0)),
           sections=(Section("contact_persons", "Ansprechpartner", (
               _c("first_name", "Vorname", 18), _c("last_name", "Nachname", 20), _c("email", "Mail", 32),
               _c("phone", "Telefon", 18))),
               Section("custom_fields", "Zusatzfelder", (_c("label", "Feld", 24), _c("value", "Wert", 40))),
               Section("bank_accounts", "Bankverbindung", (
                   _c("bank_name", "Bank", 28), _c("account_number", "Kontonummer", 26),
                   _c("beneficiary_name", "Kontoinhaber", 30), _c("routing_number", "SWIFT/Bankcode", 16)))),
           params={"contact_type": "vendor"}, filters=_status("All", "Active", "Inactive"),
           where=lambda r: r.get("contact_type", "vendor") == "vendor",
           sorts=(("contact_name", "Name"), ("created_time", "Angelegt")), order=("contact_name", "A"),
           form="vendor", deletable=True,
           actions=PUT_BY),
    Module("vendorcredits", "Lieferantengutschriften", "Lieferantengutschrift", "vendorcredits", "vendor_credits",
           "vendor_credit", "vendor_credit_id", "vendor_credit_number",
           (_c("date", "Datum", 10, "date"), _c("vendor_credit_number", "Nummer", 18), _c("vendor_name", "Lieferant", 30),
            _c("reference_number", "Referenz", 16), _c("status", "Status", 12, "status"), _c("currency_code", "Whg", 4),
            _c("total", "Gesamt", 16, "amount"), _c("balance", "Offen", 16, "amount")),
           head=(_c("vendor_credit_number", "Nummer", 0), _c("vendor_name", "Lieferant", 0), _c("date", "Datum", 0, "date"),
                 _c("status", "Status", 0, "status"), _c("reference_number", "Referenz", 0),
                 _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("is_inclusive_tax", "Preise brutto", 0), _c("sub_total", "Netto", 0, "amount"),
                 _c("tax_total", "Steuer", 0, "amount"), _c("total", "Gesamt", 0, "amount"),
                 _c("balance", "Offen", 0, "amount"), _c("notes", "Notiz", 0)),
           sections=(BILL_LINES, Section("bills_credited", "Verrechnet mit", (
               _c("date", "Datum", 10, "date"), _c("bill_number", "Eingangsrechnung", 20),
               _c("amount", "Betrag", 16, "amount"))),
               Section("vendor_credit_refunds", "Erstattungen", REFUND_COLUMNS), DOCUMENTS),
           params=ALL, filters=_status("All", "Draft", "Open", "Closed", "Void"), dates="date",
           sorts=(("date", "Datum"), ("vendor_credit_number", "Nummer"), ("vendor_name", "Lieferant"),
                  ("total", "Gesamt"), ("balance", "Offen")),
           order=("date", "D"), form="vendorcredit", pdf=True, deletable=True,
           actions=(StatusAction("open", "Öffnen (zählt in den Büchern)", "status/open", {"status": "open"}, ("draft",)),
                    StatusAction("void", "Stornieren", "status/void", {"status": "void"}, ("open",)))),
    Module("purchaseorders", "Bestellungen", "Bestellung", "purchaseorders", "purchaseorders", "purchaseorder",
           "purchaseorder_id", "purchaseorder_number",
           (_c("date", "Datum", 10, "date"), _c("purchaseorder_number", "Nummer", 18), _c("vendor_name", "Lieferant", 30),
            _c("reference_number", "Referenz", 14), _c("delivery_date", "Lieferung", 10, "date"),
            _c("status", "Status", 16, "status"), _c("currency_code", "Whg", 4), _c("total", "Gesamt", 16, "amount")),
           head=(_c("purchaseorder_number", "Nummer", 0), _c("vendor_name", "Lieferant", 0), _c("date", "Datum", 0, "date"),
                 _c("delivery_date", "Liefertermin", 0, "date"), _c("status", "Status", 0, "status"),
                 _c("reference_number", "Referenz", 0), _c("currency_code", "Währung", 0),
                 _c("exchange_rate", "Kurs", 0, "rate"), _c("is_inclusive_tax", "Preise brutto", 0),
                 _c("sub_total", "Netto", 0, "amount"), _c("tax_total", "Steuer", 0, "amount"),
                 _c("total", "Gesamt", 0, "amount"), _c("is_emailed", "Per Mail versendet", 0),
                 _c("ship_via", "Versandart", 0), _c("attention", "Zu Händen", 0),
                 _c("notes", "Notiz", 0), _c("terms", "Bedingungen", 0)),
           sections=(SALES_LINES, DOCUMENTS), filters=_status("All", "Draft", "Open", "Billed", "Cancelled"), dates="date",
           sorts=(("date", "Datum"), ("purchaseorder_number", "Nummer"), ("vendor_name", "Lieferant"),
                  ("delivery_date", "Lieferung"), ("total", "Gesamt")),
           order=("date", "D"), form="purchaseorder", attachment="attachment", pdf=True, mail=True, deletable=True,
           actions=(StatusAction("open", "Öffnen (ohne Mail)", "status/open", {"status": "open"}, ("draft",),
                                 "Die Bestellung geht damit nicht hinaus. Der Lieferant muss sie auf anderem Weg bekommen."),
                    StatusAction("billed", "Als berechnet markieren (ohne Rechnung)", "status/billed", {"status": "billed"},
                                 (*OPENED, "partially_billed"),
                                 "Das legt keine Eingangsrechnung an. Dafür gibt es R in der Liste."),
                    StatusAction("cancelled", "Endgültig stornieren", "status/cancelled", {"status": "cancelled"}, OPENED,
                                 "Eine stornierte Bestellung lässt sich in Zoho nicht wieder öffnen. Der Lieferant erfährt "
                                 "davon nichts."))),
    # neither a search nor filter_by is documented for these, only status
    Module("recurringbills", "Wiederkehrende Eingangsrechnungen", "Wiederkehrende Eingangsrechnung", "recurringbills",
           "recurring_bills", "recurring_bill", "recurring_bill_id", "recurrence_name",
           (_c("recurrence_name", "Name", 28), _c("vendor_name", "Lieferant", 28), *RHYTHM,
            _c("next_bill_date", "Nächste", 10, "date"), _c("end_date", "Endet am", 10, "date"),
            _c("status", "Status", 12, "status"), _c("currency_code", "Whg", 4), _c("total", "Gesamt", 16, "amount")),
           head=(_c("recurrence_name", "Name", 0), _c("vendor_name", "Lieferant", 0), *PROFILE,
                 _c("next_bill_date", "Nächste", 0, "date"), _c("payment_terms_label", "Zahlungsziel", 0),
                 _c("currency_code", "Währung", 0), _c("is_inclusive_tax", "Preise brutto", 0),
                 _c("total", "Gesamt", 0, "amount"), _c("notes", "Notiz", 0)),
           sections=(BILL_LINES,), search="", filters=(("Alle", {}), *(
               (name, {"status": value}) for name, value in (("Aktiv", "active"), ("Angehalten", "stopped"), ("Abgelaufen", "expired")))),
           form="recurringbill", deletable=True, actions=PROFILE_ACTIONS),
    Module("recurringexpenses", "Wiederkehrende Ausgaben", "Wiederkehrende Ausgabe", "recurringexpenses",
           "recurring_expenses", "recurring_expense", "recurring_expense_id", "recurrence_name",
           (_c("recurrence_name", "Name", 28), _c("account_name", "Konto", 28), *RHYTHM,
            _c("next_expense_date", "Nächste", 10, "date"), _c("end_date", "Endet am", 10, "date"),
            _c("status", "Status", 12, "status"), _c("currency_code", "Whg", 4), _c("total", "Betrag", 16, "amount")),
           head=(_c("recurrence_name", "Name", 0), _c("account_name", "Konto", 0), *PROFILE,
                 _c("last_created_date", "Zuletzt", 0, "date"), _c("next_expense_date", "Nächste", 0, "date"),
                 _c("paid_through_account_name", "Bezahlt über", 0), _c("vendor_name", "Lieferant", 0),
                 _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("is_inclusive_tax", "Betrag brutto", 0), _c("tax_name", "Steuer", 0),
                 _c("total", "Betrag", 0, "amount"), _c("description", "Beschreibung", 0)),
           sections=(EXPENSE_LINES,), filters=_status("All", "Active", "Stopped", "Expired"), form="recurringexpense",
           deletable=True, actions=PROFILE_ACTIONS),
    # --- bank ---
    Module("bankaccounts", "Bankkonten", "Bankkonto", "bankaccounts", "bankaccounts", "bankaccount", "account_id",
           "account_name",
           (_c("account_name", "Konto", 38), _c("account_code", "Code", 8), _c("account_type", "Art", 12),
            _c("currency_code", "Whg", 4), _c("balance", "Saldo", 18, "amount"), _c("bcy_balance", "Saldo Basis", 18, "amount"),
            _c("uncategorized_transactions", "Offen", 7)), params=ALL, search="", detail=False),
    Module("banktransactions", "Bankbuchungen", "Bankbuchung", "banktransactions", "banktransactions", "banktransaction",
           "transaction_id", "reference_number",
           (_c("date", "Datum", 10, "date"), _c("account_name", "Konto", 28), _c("transaction_type", "Art", 20, "booking"),
            _c("payee", "Kontakt", 22), _c("description", "Beschreibung", 30), _c("reference_number", "Referenz", 16),
            _c("status", "Status", 16, "status"), _c("debit_or_credit", "S/H", 7), _c("currency_code", "Whg", 4),
            _c("amount", "Betrag", 16, "amount")),
           head=(_c("date", "Datum", 0, "date"), _c("transaction_type", "Art", 0, "booking"), _c("account_name", "Konto", 0),
                 _c("from_account_name", "Von Konto", 0), _c("to_account_name", "Nach Konto", 0), _c("payee", "Kontakt", 0),
                 _c("description", "Beschreibung", 0), _c("reference_number", "Referenz", 0), _c("status", "Status", 0, "status"),
                 _c("debit_or_credit", "S/H", 0), _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("amount", "Betrag", 0, "amount")),
           filters=_status("All", "Categorized", "ManuallyAdded", "Matched"), dates="date",  # the others are in banklines
           sorts=(("date", "Datum"),), order=("date", "D"), form="transfer", deletable=True),
    # --- accounting ---
    Module("journals", "Journale", "Journal", "journals", "journals", "journal", "journal_id", "entry_number",
           (_c("journal_date", "Datum", 10, "date"), _c("entry_number", "Nummer", 10), _c("reference_number", "Referenz", 34),
            _c("notes", "Notiz", 40), _c("status", "Status", 10, "status"), _c("total", "Betrag", 16, "amount")),
           head=(_c("entry_number", "Nummer", 0), _c("journal_date", "Datum", 0, "date"), _c("reference_number", "Referenz", 0),
                 _c("status", "Status", 0, "status"), _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("total", "Betrag", 0, "amount"), _c("notes", "Notiz", 0)),
           sections=(JOURNAL_LINES, DOCUMENTS), dates="journal_date",
           sorts=(("journal_date", "Datum"), ("entry_number", "Nummer"), ("reference_number", "Referenz"), ("total", "Betrag")),
           order=("journal_date", "D"), form="journal", attachment="attachment", deletable=True),
    Module("chartofaccounts", "Kontenplan", "Konto", "chartofaccounts", "chartofaccounts", "chart_of_account", "account_id",
           "account_name",
           (_c("account_code", "Code", 8), _c("account_name", "Konto", 42), _c("account_type", "Art", 33, "account"),
            _c("parent_account_name", "Übergeordnet", 28), _c("currency_code", "Whg", 4), _c("is_active", "Aktiv", 6)),
           head=(_c("account_name", "Name", 0), _c("account_code", "Code", 0), _c("account_type", "Art", 0, "account"),
                 _c("parent_account_name", "Übergeordnet", 0), _c("currency_code", "Währung", 0), _c("is_active", "Aktiv", 0),
                 _c("closing_balance", "Saldo", 0, "amount"), _c("is_involved_in_transaction", "Schon bebucht", 0),
                 _c("is_system_account", "Konto von Zoho", 0), _c("description", "Beschreibung", 0)),
           filters=tuple((n, {"filter_by": f"AccountType.{v}"}) for n, v in (
               ("Alle", "All"), ("Aktiv", "Active"), ("Inaktiv", "Inactive"), ("Vermögen", "Asset"),
               ("Verbindlichkeiten", "Liability"), ("Eigenkapital", "Equity"), ("Ertrag", "Income"), ("Aufwand", "Expense"))),
           sorts=(("account_name", "Name"), ("account_code", "Code"), ("account_type", "Art")), order=("account_name", "A"),
           form="account", deletable=True,
           actions=(StatusAction("active", "Aktivieren", "active", {"is_active": True}, (False,)),
                    StatusAction("inactive", "Stilllegen", "inactive", {"is_active": False}, (True,),
                                 "Die Buchungen auf dem Konto bleiben. In den Masken steht es danach nicht mehr zur Auswahl."))),
    Module("taxes", "Steuersätze", "Steuersatz", "settings/taxes", "taxes", "tax", "tax_id", "tax_name",
           (_c("tax_name", "Name", 30), _c("tax_percentage", "Prozent", 10, "rate"), _c("tax_type", "Art", 16, "tax"),
            _c("status", "Status", 10, "status")), search="", form="tax", deletable=True),
    Module("currencies", "Währungen", "Währung", "settings/currencies", "currencies", "currency", "currency_id",
           "currency_code",
           (_c("currency_code", "Code", 6), _c("currency_name", "Name", 34), _c("exchange_rate", "Kurs", 16, "rate"),
            _c("effective_date", "Gültig ab", 10, "date"), _c("is_base_currency", "Basis", 6)),
           sections=(Section("rates", "Kurse", (_c("effective_date", "Gültig ab", 12, "date"), _c("rate", "Kurs", 18, "rate"))),),
           search=""),
    Module("fixedassets", "Anlagen", "Anlage", "fixedassets", "fixedassets", "fixed_asset", "fixed_asset_id", "asset_name",
           (_c("asset_number", "Nummer", 12), _c("asset_name", "Anlage", 34), _c("fixed_asset_type_name", "Art", 22),
            _c("asset_purchase_date", "Gekauft", 10, "date"), _c("status", "Status", 17, "status"),
            _c("asset_cost", "Anschaffung", 16, "amount"), _c("current_asset_value", "Buchwert", 16, "amount")),
           head=(_c("asset_number", "Nummer", 0), _c("asset_name", "Name", 0), _c("fixed_asset_type_name", "Anlagenart", 0),
                 _c("status", "Status", 0, "status"), _c("asset_purchase_date", "Gekauft", 0, "date"),
                 _c("asset_cost", "Anschaffung", 0, "amount"), _c("current_asset_value", "Buchwert", 0, "amount"),
                 _c("accumulated_dep_value", "Abgeschrieben bisher", 0, "amount"),
                 _c("dep_start_value", "Startwert", 0, "amount"), _c("salvage_value", "Restwert", 0, "amount"),
                 _c("depreciation_method", "Abschreibung", 0, "method"), _c("depreciation_percentage", "Satz in Prozent", 0, "rate"),
                 _c("depreciation_frequency", "Turnus", 0, "pace"), _c("total_life", "Nutzungsdauer", 0, "number"),
                 _c("total_life_basis", "Gezählt in", 0, "span"),
                 _c("computation_type", "Berechnung", 0, "share"), _c("depreciation_start_date", "Abschreibung ab", 0, "date"),
                 _c("last_depreciation_date", "Zuletzt abgeschrieben", 0, "date"), _c("asset_account_name", "Anlagekonto", 0),
                 _c("expense_account_name", "Aufwand auf", 0), _c("depreciation_account_name", "Wertberichtigung", 0),
                 _c("serial_no", "Seriennummer", 0), _c("warranty_expiry_date", "Garantie bis", 0, "date"),
                 _c("description", "Beschreibung", 0), _c("notes", "Notiz", 0)),
           sections=(Section("associated_transactions", "Belege", (
               _c("transaction_date", "Datum", 10, "date"), _c("transaction_number", "Nummer", 20),
               # for a sale Zoho names the book value that left, not the amount of the invoice
               _c("type", "Vorgang", 14, "course"), _c("amount", "Wert der Anlage", 16, "amount"),
               _c("status", "Status", 12, "status"))),
                     Section("custom_fields", "Zusatzfelder", (_c("label", "Feld", 24), _c("value", "Wert", 40))),
                     # the last two are lists of their own in Zoho
                     Section("asset_forecast", "Künftige Abschreibung nach Jahren", (
                         _c("year", "Jahr", 6), _c("depreciated_value", "Abschreibung", 16, "amount"),
                         _c("current_value", "Buchwert danach", 16, "amount"))),
                     Section("asset_history", "Verlauf", (
                         _c("valuation_date", "Datum", 10, "date"), _c("type", "Vorgang", 14, "course"),
                         _c("revise_value", "Änderung", 16, "amount"), _c("current_value", "Buchwert danach", 16, "amount"),
                         _c("accumulated_value", "Abgeschrieben bisher", 20, "amount"), _c("description", "Beschreibung", 30)))),
           filters=_status("All", "Draft", "Active", "FullyDepreciated", "WriteOff", "Sold", "Cancel"), search="",
           sorts=(("asset_name", "Anlage"), ("asset_number", "Nummer"), ("asset_cost", "Anschaffung"),
                  ("current_asset_value", "Buchwert"), ("created_time", "Angelegt")),
           form="fixedasset", deletable=True,
           actions=(StatusAction("active", "Abschreibung starten", "status/active", {"status": "active"}, ("draft",)),
                    StatusAction("cancel", "Stornieren", "status/cancel", {"status": CANCELLED[0]},
                                 (*IN_USE, "write_off", "sold")),
                    StatusAction("draft", "Storno aufheben, wieder Entwurf", "status/draft", {"status": "draft"}, CANCELLED))),
    # Zoho documents no request for a single one, see asset_type() in masters.py. The list leaves out most of it.
    Module("assettypes", "Anlagenarten", "Anlagenart", "fixedassettypes", "fixed_asset_types", "fixed_asset_type",
           "fixed_asset_type_id", "fixed_asset_type_name",
           (_c("fixed_asset_type_name", "Name", 28), _c("depreciation_method", "Abschreibung", 20, "method"),
            _c("expense_account_name", "Aufwand auf", 32), _c("depreciation_account_name", "Wertberichtigung", 32)),
           head=(_c("fixed_asset_type_name", "Name", 0), _c("depreciation_method", "Abschreibung", 0, "method"),
                 _c("depreciation_percentage", "Satz in Prozent", 0, "rate"), _c("depreciation_frequency", "Turnus", 0, "pace"),
                 _c("total_life", "Nutzungsdauer", 0, "number"), _c("total_life_basis", "Gezählt in", 0, "span"),
                 _c("computation_type", "Berechnung", 0, "share"), _c("expense_account_name", "Aufwand auf", 0),
                 _c("depreciation_account_name", "Wertberichtigung", 0)),
           search="", form="assettype", deletable=True, detail=False),
    # --- master data ---
    Module("projects", "Projekte", "Projekt", "projects", "projects", "project", "project_id", "project_name",
           (_c("project_name", "Projekt", 34), _c("customer_name", "Kunde", 30), _c("billing_type", "Abrechnung", 26, "billing"),
            _c("status", "Status", 10, "status"), _c("total_hours", "Stunden", 10), _c("rate", "Satz", 12, "amount")),
           head=(_c("project_name", "Name", 0), _c("customer_name", "Kunde", 0), _c("status", "Status", 0, "status"),
                 _c("billing_type", "Abrechnung", 0, "billing"), _c("rate", "Satz", 0, "amount"), _c("currency_code", "Währung", 0),
                 _c("budget_type", "Budget", 0, "budget"), _c("budget_amount", "Budget als Betrag", 0, "amount"),
                 _c("budget_hours", "Budget in Stunden", 0), _c("total_hours", "Stunden", 0),
                 _c("un_billed_hours", "Davon offen", 0), _c("billed_hours", "Davon abgerechnet", 0),
                 _c("description", "Beschreibung", 0)),
           sections=(Section("tasks", "Aufgaben", (
               _c("task_name", "Aufgabe", 30), _c("description", "Beschreibung", 38), _c("is_billable", "Abrechenbar", 11),
               _c("rate", "Satz", 12, "amount"), _c("budget_hours", "Budget", 8), _c("total_hours", "Stunden", 10),
               _c("status", "Status", 9, "status"))),
                     Section("users", "Mitarbeiter im Projekt", (
                         _c("user_name", "Name", 30), _c("email", "Mail", 34), _c("rate", "Satz", 12, "amount"),
                         _c("budget_hours", "Budget", 8), _c("total_hours", "Stunden", 10)))),
           filters=_status("All", "Active", "Inactive"),
           sorts=(("project_name", "Projekt"), ("customer_name", "Kunde"), ("rate", "Satz"), ("created_time", "Angelegt")),
           form="project", deletable=True, actions=PUT_BY),
    Module("items", "Artikel", "Artikel", "items", "items", "item", "item_id", "name",
           (_c("name", "Name", 34), _c("description", "Beschreibung", 38), _c("unit", "Einheit", 8),
            _c("status", "Status", 9, "status"), _c("rate", "Preis", 16, "amount")),
           head=(_c("name", "Name", 0), _c("sku", "Artikelnummer", 0), _c("product_type", "Art", 0, "product"),
                 _c("item_type", "Verwendung", 0, "item_use"), _c("status", "Status", 0, "status"), _c("unit", "Einheit", 0),
                 _c("rate", "Verkaufspreis", 0, "rate"), _c("account_name", "Erlöskonto", 0), _c("description", "Beschreibung", 0),
                 _c("purchase_rate", "Einkaufspreis", 0, "rate"), _c("purchase_account_name", "Aufwandskonto", 0),
                 _c("purchase_description", "Einkaufstext", 0), _c("vendor_name", "Lieferant", 0), _c("tax_name", "Steuer", 0)),
           filters=_status("All", "Active", "Inactive"), sorts=(("name", "Name"), ("rate", "Preis")), order=("name", "A"),
           form="item", deletable=True, actions=PUT_BY),
    Module("users", "Benutzer", "Benutzer", "users", "users", "user", "user_id", "name",
           (_c("name", "Name", 30), _c("email", "Mail", 34), _c("user_role", "Rolle", 18), _c("status", "Status", 10, "status")),
           filters=_status("All", "Active", "Inactive", "Invited"), search="",
           actions=(StatusAction("active", "Aktivieren", "active", {"status": "active"}, ("inactive",),
                                 "Der Benutzer kann sich danach mit seiner Rolle in Zoho anmelden."),
                    # nobody locks out the user this program works with
                    StatusAction("inactive", "Deaktivieren", "inactive", {"status": "inactive"}, ("active",),
                                 "Der Benutzer kommt danach nicht mehr in diese Firma in Zoho.", "is_current_user"))),
    # --- Zoho Expense ---
    Module("ze_expenses", "Auslagen", "Auslage", "expenses", "expenses", "expense", "expense_id", "merchant_name",
           (_c("date", "Datum", 10, "date"), _c("merchant_name", "Händler", 24), _c("category_name", "Kategorie", 24),
            _c("payment_mode", "Zahlart", 14), _c("reference_number", "Referenz", 18), _c("description", "Text", 30),
            _c("report_name", "Bericht", 40), _c("status", "Status", 12, "status"), _c("currency_code", "Whg", 4),
            _c("total", "Betrag", 16, "amount")),
           head=(_c("date", "Datum", 0, "date"), _c("merchant_name", "Händler", 0), _c("category_name", "Kategorie", 0),
                 _c("total", "Betrag", 0, "amount"), _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("payment_mode", "Zahlart", 0), _c("is_reimbursable", "Erstattungsfähig", 0),
                 _c("paid_through_account_name", "Bezahlt über", 0), _c("reference_number", "Referenz", 0),
                 _c("report_number", "Bericht", 0), _c("report_name", "Berichtsname", 0), _c("status", "Status", 0, "status"),
                 _c("description", "Beschreibung", 0)),
           sections=(Section("line_items", "Positionen", (
               _c("category_name", "Kategorie", 28), _c("description", "Beschreibung", 38), _c("tax_name", "Steuer", 12),
               _c("amount", "Betrag", 16, "amount"))), DOCUMENTS),
           product="expense", dates="date", search="", form="ze_expense", attachment="documents"),
    Module("ze_reports", "Expense-Berichte", "Expense-Bericht", "expensereports", "expense_reports", "expense_report",
           "report_id", "report_name",
           (_c("report_number", "Nummer", 14), _c("report_name", "Name", 34), _c("start_date", "Von", 10, "date"),
            _c("end_date", "Bis", 10, "date"), _c("submitter_name", "Von wem", 20), _c("status", "Status", 12, "status"),
            _c("currency_code", "Whg", 4), _c("total", "Gesamt", 16, "amount"),
            _c("reimbursable_total", "Erstattungsfähig", 16, "amount")),
           head=(_c("report_number", "Nummer", 0), _c("report_name", "Name", 0), _c("start_date", "Von", 0, "date"),
                 _c("end_date", "Bis", 0, "date"), _c("status", "Status", 0, "status"), _c("submitter_name", "Von wem", 0),
                 _c("submitted_date", "Eingereicht am", 0, "date"), _c("approver_name", "Genehmigt von", 0),
                 _c("currency_code", "Währung", 0), _c("total", "Gesamt", 0, "amount"),
                 _c("reimbursable_total", "Erstattungsfähig", 0, "amount"), _c("advance_total", "Vorschuss", 0, "amount"),
                 _c("amount_to_be_reimbursed", "Noch zu erstatten", 0, "amount"),
                 _c("amount_to_be_refunded", "Von der Person zurück", 0, "amount"), _c("description", "Zweck", 0)),
           sections=(Section("expenses", "Auslagen", (
               _c("date", "Datum", 10, "date"), _c("merchant_name", "Händler", 26), _c("category_name", "Kategorie", 26),
               _c("payment_mode", "Zahlart", 14), _c("reference_number", "Referenz", 18), _c("description", "Text", 30),
               _c("is_reimbursable", "Erstattungsfähig", 16), _c("total", "Betrag", 16, "amount"))),
                     Section("reimbursements", "Erstattet", (
                         _c("date", "Datum", 10, "date"), _c("currency_code", "Whg", 4), _c("amount", "Betrag", 16, "amount"),
                         _c("notes", "Notiz", 50))),
                     Section("advance_payments", "Verrechnete Vorschüsse", (
                         _c("date", "Datum", 10, "date"), _c("reference_number", "Referenz", 20), _c("notes", "Notiz", 36),
                         _c("currency_code", "Whg", 4), _c("amount", "Betrag", 16, "amount"),
                         _c("applied_amount", "Verrechnet", 16, "amount")))),
           product="expense",
           filters=(*_status("All", "Draft", "Submitted", "TakenBack", "Approved", "Rejected", "Reimbursed"),
                    ("Von mir zu genehmigen", {"filter_by": "Type.Approval,Status.Submitted"})),
           sorts=(("start_date", "Beginn"), ("report_number", "Nummer"), ("total", "Gesamt")), order=("start_date", "D"),
           form="ze_report", deletable=True, actions=(
               StatusAction("takeback", "Zurückholen", "takeback", {"status": "recalled"}, ("submitted",),
                            "Danach lässt sich der Bericht wieder ändern und neu einreichen. Zoho benachrichtigt die "
                            "Person, die genehmigt."),)),
    Module("ze_merchants", "Händler", "Händler", "merchants", "merchants", "merchant", "merchant_id", "merchant_name",
           (_c("merchant_name", "Name", 50), _c("status", "Status", 10, "status")), product="expense", search="", detail=False),
    Module("ze_categories", "Kategorien", "Kategorie", "expensecategories", "expense_accounts", "expense_account",
           "category_id", "category_name",
           (_c("category_name", "Name", 50), _c("status", "Status", 10, "status")), product="expense", search="", detail=False),
    # the first names are those of the documentation, the others those of Zoho's own web page
    Module("ze_advances", "Vorschüsse", "Vorschuss", "advancepayments", "advance_payments|advances",
           "advance_payment|employee_advance|advance", "advance_payment_id", "reference_number",
           (_c("date", "Datum", 10, "date"), _c("user_name", "Wer", 24), _c("reference_number", "Referenz", 20),
            _c("notes", "Notiz", 30), _c("trip_number", "Reise", 12), _c("status", "Status", 12, "status"),
            _c("advance_status", "Ausgleich", 16, "status"), _c("currency_code", "Whg", 4),
            _c("amount", "Betrag", 16, "amount")),
           head=(_c("date", "Datum", 0, "date"), _c("user_name", "Wer", 0), _c("amount", "Betrag", 0, "amount"),
                 _c("currency_code", "Währung", 0), _c("exchange_rate", "Kurs", 0, "rate"),
                 _c("account_name", "Bezahlt über", 0), _c("reference_number", "Referenz", 0),
                 _c("status", "Status", 0, "status"), _c("advance_status", "Ausgleich", 0, "status"),
                 _c("submitted_date", "Eingereicht am", 0, "date"), _c("approver_name", "Genehmigt von", 0),
                 _c("trip_number", "Reise", 0), _c("trip_name", "Name der Reise", 0),
                 _c("refund_date", "Zurückgezahlt am", 0, "date"), _c("refund_reference_number", "Referenz der Rückzahlung", 0),
                 _c("refund_notes", "Grund der Rückzahlung", 0), _c("notes", "Notiz", 0)),
           sections=(Section("expense_reports", "Verrechnet mit", (
               _c("report_number", "Nummer", 14), _c("report_name", "Bericht", 40), _c("report_status", "Status", 14, "status"),
               _c("amount", "Betrag", 16, "amount"))), DOCUMENTS),
           product="expense",
           filters=(*_status("All", "Draft", "Submitted", "Approved", "Rejected", "Void"),
                    ("Nicht verrechnet", {"status": "unapplied"}),
                    ("Von mir zu genehmigen", {"status": "submitted", "type": "myapproval"})),
           sorts=(("date", "Datum"), ("user_name", "Wer"), ("amount", "Betrag")), order=("date", "D"),
           form="ze_advance", attachment="documents", deletable=True, actions=(
               StatusAction("recall", "Zurückholen", "recall", {"status": "recalled"}, ("submitted",),
                            "Danach lässt sich der Vorschuss wieder ändern und neu einreichen."),)),
    Module("ze_trips", "Reisen", "Reise", "trips", "trips", "trip", "trip_id", "trip_number",
           (_c("trip_number", "Nummer", 14), _c("trip_name", "Name", 34), _c("user_name|submitter_name", "Wer", 24),
            _c("travel_type", "Art", 8, "travel"), _c("start_date", "Von", 10, "date"), _c("end_date", "Bis", 10, "date"),
            _c("business_purpose", "Zweck", 30), _c("status", "Status", 12, "status")),
           head=(_c("trip_number", "Nummer", 0), _c("trip_name", "Name", 0), _c("user_name|submitter_name", "Wer", 0),
                 _c("status", "Status", 0, "status"), _c("travel_type", "Art", 0, "travel"),
                 _c("destination_country_code", "Zielland", 0), _c("is_visa_required", "Visum nötig", 0),
                 _c("start_date", "Von", 0, "date"), _c("end_date", "Bis", 0, "date"),
                 _c("budget.amount", "Budget", 0, "amount"), _c("budget.currency_code", "Währung", 0),
                 _c("submitted_date", "Eingereicht am", 0, "date"), _c("approver_name", "Genehmigt von", 0),
                 _c("business_purpose", "Zweck", 0),
                 _c("unrefunded_advance_count", "Vorschüsse, nicht zurückgezahlt", 0)),
           sections=(Section("itineraries", "Abschnitte", LEGS),
                     Section("cancelled_itineraries", "Stornierte Abschnitte", LEGS)),
           product="expense", search="",
           filters=(("Alle", {}), *((name, {"filter_by": f"Type.Trip,{asked['filter_by']}"}) for name, asked in _status(
               "Submitted", "Approved", "Rejected", "Closed", "Cancelled"))),
           form="ze_trip", deletable=True, actions=(
               StatusAction("recall", "Zurückholen", "recall", {"status": "recalled"}, ("submitted",),
                            "Danach lässt sich die Reise wieder ändern und neu einreichen."),
               StatusAction("close", "Abschließen", "close", {"status": "closed"}, ("approved",),
                            "Die Reise ist danach geschlossen. Mit F9 lässt sie sich wieder öffnen."),
               StatusAction("reopen", "Wieder öffnen", "reopen", {"status": "approved"}, ("closed",)))),
)}

# lists Zoho does not have, most of them rows of several modules by date. "a|b" is a when it is there, else b
JOINED: dict[str, Module] = {
    "moneyout": Module(
        "moneyout", "Geldausgänge", "Geldausgang", "", "", "", "", "",
        (_c("date", "Datum", 10, "date"), _c("kind", "Art", 15), _c("vendor_name|merchant_name", "Empfänger", 28),
         _c("account_name|bill_numbers", "Konto oder Rechnungen", 28), _c("reference_number|payment_number", "Referenz", 18),
         _c("paid_through_account_name", "Bezahlt über", 22), _c("currency_code", "Whg", 4),
         _c("total|amount", "Betrag", 16, "amount"), _c("description", "Beschreibung", 30)),
        dates="date", sorts=(("date", "Datum"),), order=("date", "D"), parts=("expenses", "vendorpayments")),
    "due": Module(
        "due", "Fälligkeiten", "Fälligkeit", "", "", "", "", "",
        (_c("due_date", "Fällig", 10, "date"), _c("days", "Tage", 14, "days"), _c("kind", "Art", 12),
         _c("vendor_name|customer_name", "Kontakt", 34), _c("bill_number|invoice_number", "Nummer", 20),
         _c("currency_code", "Whg", 4), _c("total", "Gesamt", 16, "amount"), _c("balance", "Offen", 16, "amount"),
         _c("last_reminder_sent_date", "Erinnert", 10, "date")),
        filters=(("Alles", {}), ("Zu zahlen", {"part": "bills"}), ("Zu erhalten", {"part": "invoices"})),
        where=unpaid, dates="due_date", search="",
        sorts=(("due_date", "Fällig"), ("vendor_name|customer_name", "Kontakt")), order=("due_date", "A"),
        parts=("bills", "invoices"), labels=("Zu zahlen", "Zu erhalten"), whole=True),
    "noreceipt": Module(
        "noreceipt", "Fehlende Belege", "Fehlender Beleg", "", "", "", "", "",
        (_c("date", "Datum", 10, "date"), _c("kind", "Art", 16), _c("vendor_name|merchant_name", "Empfänger", 28),
         _c("account_name", "Konto", 26), _c("bill_number|reference_number", "Referenz", 18),
         _c("currency_code", "Whg", 4), _c("total", "Betrag", 16, "amount"), _c("description", "Beschreibung", 30),
         _c("paid_through_account_name", "Bezahlt über", 22)),
        filters=(("Alles", {}), ("Ausgaben", {"part": "expenses"}), ("Eingangsrechnungen", {"part": "bills"})),
        where=without_receipt, dates="date", search="",
        sorts=(("date", "Datum"), ("account_name", "Konto"), ("vendor_name|merchant_name", "Empfänger")),
        order=("date", "D"), parts=("expenses", "bills"), whole=True, months=12),
    # what the bank reports, before it is booked: rows of banktransactions, asked for account by account
    "banklines": Module(
        "banklines", "Bankabgleich", "Bankumsatz", "banktransactions", "banktransactions", "banktransaction",
        "transaction_id", "reference_number",
        (_c("date", "Datum", 10, "date"), _c("account_name", "Konto", 24), _c("payee", "Kontakt", 24),
         _c("description", "Beschreibung", 40), _c("reference_number", "Referenz", 18), _c("currency_code", "Whg", 4),
         _c("in", "Eingang", 16, "amount"), _c("out", "Ausgang", 16, "amount")),
        filters=(("Offen", {"filter_by": "Status.Uncategorized"}), ("Ausgeschlossen", {"filter_by": "Status.Excluded"})),
        dates="date", search="", sorts=(("date", "Datum"), ("account_name", "Konto")), order=("date", "A"),
        detail=False, whole=True),
}
LISTS = {**MODULES, **JOINED}
# the record behind a movement of an account has the same id, everything else opens as a booking of the bank
SOURCES = {
    "expense": "expenses",
    "vendor_payment": "vendorpayments",
    "customer_payment": "customerpayments",
    "journal": "journals",
}


def parts_of(module: Module) -> list[Module]:
    return [MODULES[key] for key in module.parts] or [module]


def label_of(module: Module, row: dict) -> str:
    """What a row of a joined list is called."""
    part = module_of(module, row)
    return module.labels[module.parts.index(part.key)] if module.labels else part.single


def module_of(module: Module, row: dict) -> Module:
    """The module a row of this list belongs to. In a joined list its id tells."""
    return next((part for part in parts_of(module) if part.id_field in row), module)


@dataclass(frozen=True)
class Entry:
    """A line in the menu. what: list:<module>, report:<key>, form:<key> or do:<action>."""
    number: str
    title: str = Text(read=many)
    what: str
    product: str = "books"


def _numbered(group: int, entries: list[tuple[str, str]], product: str = "books") -> tuple[Entry, ...]:
    return tuple(Entry(f"{group}.{i}", title, what, product) for i, (title, what) in enumerate(entries, 1))


def _lists(*keys: str) -> list[tuple[str, str]]:
    # vars: the text as written, whatever the language is when this is read
    return [(vars(LISTS[k])["title"].replace("Wiederkehrende", "Wiederk."), f"list:{k}") for k in keys]


MENU: tuple[tuple[str, tuple[Entry, ...]], ...] = (
    ("1 Verkauf", _numbered(1, _lists("invoices", "estimates", "customerpayments", "creditnotes", "recurringinvoices",
                                      "customers") + [("Kontoübersicht", "report:customeraccount"),
                                                      ("Zahlungsverhalten", "report:payers"),
                                                      *_lists("salesorders")])),
    ("2 Einkauf", _numbered(2, _lists("bills", "expenses", "vendorpayments", "vendors", "vendorcredits", "purchaseorders",
                                      "recurringbills", "recurringexpenses", "moneyout", "noreceipt")
                            + [("Kontoübersicht", "report:vendoraccount")])),
    ("3 Bank", _numbered(3, [*_lists("bankaccounts", "banktransactions"), ("Umbuchung erfassen", "form:transfer"),
                              *_lists("due"), ("Kontoauszug", "report:statement"), *_lists("banklines"),
                              ("Kontoauszug einlesen", "do:import"), ("Konto abstimmen", "do:reconcile")])),
    ("4 Buchhaltung", _numbered(4, _lists("journals", "chartofaccounts", "fixedassets", "taxes", "currencies",
                                          "assettypes"))),
    ("5 Zeiten und Stammdaten", _numbered(5, _lists("projects", "items", "users")
                                          + [("Zeiterfassung", "do:times"), ("Stunden abrechnen", "do:bill")])),
    ("6 Berichte", _numbered(6, [
        ("Gewinn und Verlust", "report:profitandloss"), ("Bilanz", "report:balancesheet"),
        ("Saldenliste", "report:trialbalance"), ("Kapitalfluss", "report:cashflow"),
        ("Kontoblatt", "report:account"), ("Umsatz nach Kunden", "report:salesbycustomer"),
        ("Steuerübersicht", "report:taxsummary"), ("GuV nach Monaten", "report:profitbymonth")])),
    ("7 Expense", _numbered(7, _lists("ze_expenses", "ze_reports", "ze_merchants", "ze_categories", "ze_advances",
                                      "ze_trips"), "expense")),
    ("8 System", _numbered(8, [
        ("Firma wechseln", "do:company"), ("Schreibmodus ein oder aus", "do:mode"), ("Buchungsprotokoll", "do:log"),
        ("Verbindung prüfen", "do:check"), ("Hilfe", "do:help"),
        ("Switch to English", "do:language"), ("Andere Ansicht", "do:view"), ("Einstellungen", "do:settings")], "")),
)


def menu_for(products: tuple[str, ...]) -> tuple[tuple[str, tuple[Entry, ...]], ...]:
    """The menu without what the company does not use."""
    out = []
    for title, entries in MENU:
        kept = tuple(e for e in entries if not e.product or e.product in products)
        if kept:
            out.append((t(title), kept))
    return tuple(out)


# searched together by the global search
GLOBAL_SEARCH = ("invoices", "bills", "expenses", "customers", "vendors", "journals", "customerpayments",
                 "vendorpayments", "chartofaccounts")
