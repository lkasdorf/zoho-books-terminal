"""Invoices, quotes, sales orders, credit notes, purchase orders and reminders by mail.

Zoho writes and sends it, here it is only read, checked and released.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from .api import ApiError, Request, ZohoClient
from .config import Company
from .forms import FormField, FormSpec, is_billed, is_invoiced, need, target_of, write_field
from .i18n import t
from .modules import Module
from .values import (
    InputError,
    dated_ahead,
    days_until,
    find_mails,
    is_void,
    show,
    show_amount,
    show_date,
    show_days,
    unpaid,
)
from .writes import Plan, Search

MAIL = FormSpec(
    "mail",
    "Mail",
    "invoices",
    (
        FormField("to", "An", "mails", True, hint="F4 Auswahl, mehrere mit Komma"),
        FormField("cc", "Kopie an", "mails", hint="F4 Auswahl, mehrere mit Komma"),
        FormField("subject", "Betreff", required=True),
        FormField("files", "Belege mitsenden", "choice", True, choices=(("true", "ja"), ("false", "nein"))),
    ),
)
BARE_MAIL = FormSpec("mail", "Mail", "invoices", MAIL.fields[:3])  # without receipts there is nothing to ask about
REMINDER = FormSpec("reminder", "Zahlungserinnerung", "invoices", MAIL.fields[:3])
CREDIT_MAIL = FormSpec("credit_mail", "Mail", "creditnotes", MAIL.fields[:3])
LETTERS = {form.key: form for form in (MAIL, REMINDER, CREDIT_MAIL)}
# under the record, to read as well as to send
PATHS = {"mail": "email", "reminder": "paymentreminder", "credit_mail": "email"}
HISTORY = "email_history"
RECENT = 7  # days in which a second reminder is worth a warning


class _Plain(HTMLParser):
    BREAKS = {"br", "p", "div", "tr", "table", "ul", "ol", "li", "hr", "h1", "h2", "h3", "h4", "h5", "h6"}
    HIDDEN = {"style", "script", "title"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.hidden, self.link = 0, ""
        self.ended = False  # the last thing seen was the end of a tag

    def handle_starttag(self, tag, attrs):
        if self.ended:  # </span><span>: the mail sets them apart by its style, here only a space can
            self.parts.append(" ")
        if tag in self.HIDDEN:
            self.hidden += 1
        elif tag in self.BREAKS:
            self.parts.append("\n")
        elif tag == "td":
            self.parts.append(" ")
        elif tag == "a":
            self.link = dict(attrs).get("href") or ""

    def handle_endtag(self, tag):
        if tag in self.HIDDEN:
            self.hidden = max(self.hidden - 1, 0)
        elif tag in self.BREAKS:
            self.parts.append("\n")
        elif tag == "a":
            if self.link.startswith("http"):
                self.parts.append(f" [{urlsplit(self.link).netloc}]")
            self.link = ""
        self.ended = True

    def handle_data(self, data):
        self.ended = False
        if not self.hidden:
            self.parts.append(re.sub(r"\s+", " ", data))


def plain(html: str) -> str:
    """The mail as text to read, with the host behind each link."""
    parser = _Plain()
    parser.feed(html)
    parser.close()
    lines = [" ".join(line.split()) for line in "".join(parser.parts).split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def draft_in(answer: dict) -> dict:
    """The mail in Zoho's answer.

    For invoices it is under "data", for credit notes that is a list, for quotes it is documented without.
    """
    data = answer.get("data") or answer
    return data[0] if isinstance(data, list) else data


def _history(client: ZohoClient, path: str) -> list[dict] | None:
    """The mails that went out for a record, None if Zoho does not tell."""
    try:
        return list(client.pages(path, HISTORY))
    except ApiError:
        return None


def fetch_draft(client: ZohoClient, module: Module, record_id: str, form: FormSpec) -> dict:
    """The mail as Zoho has prepared it. For a credit note also what went out before, its record does not say."""
    base = f"{module.path}/{record_id}"
    draft = draft_in(client.get(f"{base}/{PATHS[form.key]}", product=module.product))
    if form is CREDIT_MAIL:
        draft = {**draft, HISTORY: _history(client, f"{base}/emailhistory")}
    return draft


def _sendable(record: dict) -> list[dict]:
    return [d for d in record.get("documents") or [] if d.get("can_send_in_mail", True) is not False]


def files_of(record: dict) -> list[str]:
    """The files of the record that Zoho may send along."""
    return [str(d.get("file_name")) for d in _sendable(record)]


def people(draft: dict) -> list[tuple[str, str]]:
    """Addresses that Zoho offers for this mail, with their names."""
    found = {}
    for person in [*(draft.get("to_contacts") or []), *(draft.get("cc_mails_list") or [])]:
        if mail := person.get("email"):
            name = person.get("user_name") or f"{person.get('first_name') or ''} {person.get('last_name') or ''}"
            found.setdefault(mail, " ".join(name.split()))
    return list(found.items())


def start(record: dict, draft: dict) -> dict:
    """The fields as Zoho would send the mail."""
    chosen = [p["email"] for p in draft.get("to_contacts") or [] if p.get("selected") and p.get("email")]
    return {
        "to": tuple(chosen) or find_mails(draft.get("to_mails_str")),
        "cc": find_mails(draft.get("cc_mails_str")),
        "subject": str(draft.get("subject") or ""),
        "files": "true" if files_of(record) and record.get("can_send_in_mail") else "false",
    }


def _sender(draft: dict) -> str:
    chosen = next((p for p in draft.get("from_emails") or [] if p.get("selected")), {})
    return str(chosen.get("email") or draft.get("from_email") or draft.get("from_address") or t("nennt Zoho nicht"))


def _letter(form: FormSpec, module: Module, record: dict, draft: dict, values: dict, company: Company, **parts) -> Plan:
    """What was read in the preview is what goes out: subject, text and recipients are all sent along."""
    record_id = str(record[module.id_field])
    hidden = draft.get("bcc_mails_str") or ", ".join(map(str, draft.get("bcc_mails") or []))
    preview = [
        *((f.label, write_field(f, values.get(f.key))) for f in form.fields if f.key != "files" and values.get(f.key)),
        (t("Absender"), _sender(draft)),
        *([(t("Blindkopie laut Zoho"), str(hidden))] if hidden else []),
        (t("Anhänge"), ", ".join(parts["attached"]) or t("keine")),
        (module.single, f"{record.get(module.name_field)}, {record.get('customer_name') or record.get('vendor_name')}"),
        *parts["facts"],
    ]
    return Plan(
        company.key,
        parts["action"],
        Request(
            "POST",
            f"{module.path}/{record_id}/{PATHS[form.key]}",
            module.product,
            parts.get("params", {}),
            {
                "to_mail_ids": list(values["to"]),
                "cc_mail_ids": list(values.get("cc") or ()),
                "subject": values["subject"],
                "body": draft["body"],
                **parts.get("body", {}),
            },
        ),
        tuple(preview),
        target=target_of(module),
        record_id=record_id,
        expect=parts.get("expect", {}),
        before=record,
        search=parts.get("search"),
        notes=(*(str(e) for e in draft.get("error_list") or []), *parts["notes"]),
        text=plain(draft["body"]),
        sends=True,
    )


def _pdf(draft: dict) -> list[str]:
    return [str(draft.get("file_name") or "PDF")] if draft.get("attach_pdf", True) else []


def _money(record: dict, name: str) -> str:
    return f"{show_amount(record.get(name))} {record.get('currency_code') or ''}".strip()


def letter_plan(form: FormSpec, *what) -> Plan:
    return {"reminder": reminder_plan, "credit_mail": credit_mail_plan}.get(form.key, mail_plan)(*what)


def mail_plan(module: Module, record: dict, draft: dict, values: dict, company: Company) -> Plan:
    quote, order, sold = (module.key == key for key in ("estimates", "purchaseorders", "salesorders"))
    if is_void(record):
        what = t("Eine stornierte Bestellung wird nicht versendet") if order else ""
        what = t("Ein stornierter Auftrag wird nicht versendet") if sold else what
        raise InputError(what or t("Eine stornierte Rechnung wird nicht versendet"))
    if not draft.get("body"):
        raise InputError(t("Zoho hat keinen Mailtext geliefert"))
    names, values = files_of(record), {"files": "false", **values}
    need(MAIL, values, [])
    with_files = values["files"] == "true"
    if with_files and not names:
        raise InputError(t("Hier hängen keine Belege zum Mitsenden"))
    before, attached, notes = bool(record.get("is_emailed")), _pdf(draft), []
    if not attached:
        notes.append(t("Nach der Einstellung in Zoho hängt kein PDF an dieser Mail."))
    waiting = record.get("status") == "draft"
    if waiting and quote:
        notes.append(t("Das Angebot ist noch ein Entwurf. Mit dem Versand gilt es als versendet."))
    elif waiting and order:
        notes.append(t("Die Bestellung ist noch ein Entwurf. Mit dem Versand ist sie offen."))
    elif waiting and sold:
        notes.append(t("Der Auftrag ist noch ein Entwurf. Mit dem Versand ist er offen."))
    elif waiting:
        notes.append(t("Die Rechnung ist noch ein Entwurf. Mit dem Versand wird sie gültig und zählt in den Büchern."))
    if ahead := dated_ahead(record):
        notes.append(ahead)
    if quote and (days_until(record.get("expiry_date")) or 0) < 0:
        notes.append(t("Das Angebot galt nur bis {}.", show_date(record["expiry_date"])))
    if quote and record.get("status") in ("accepted", "declined", "invoiced"):
        notes.append(t("Der Status des Angebots ist schon: {}", show(record["status"], "status")))
    if order and is_billed(record):
        notes.append(t("Zu dieser Bestellung gibt es schon eine Eingangsrechnung."))
    if sold and is_invoiced(record):
        notes.append(t("Zu diesem Auftrag gibt es schon eine Rechnung."))
    if before:
        notes.append(t("{} {} ging schon einmal per Mail hinaus.", module.single, record.get(module.name_field)))

    def released(found) -> str:
        return t("noch ein Entwurf") if found == "draft" else ""

    # after an earlier mail the record says the same whether this one went out or not
    expect = {} if before else {"is_emailed": True, "status": released}
    if quote:  # only the list of quotes says is_emailed, the record read back does not
        expect = {"status": released} if waiting else {}
        ids = [str(d["document_id"]) for d in _sendable(record) if d.get("document_id")]
        files = {"body": {"mail_documents": ids if with_files else []}}
        until = record.get("expiry_date")
        limit = [(t("Gültig bis"), show_date(until))] if until else []
    elif order or sold:
        files = {"params": {"send_attachment": values["files"]}}
        until = record.get("delivery_date" if order else "shipment_date")
        limit = [(t("Liefertermin"), show_date(until))] if until else []
    else:
        files = {"params": {"send_attachment": values["files"]}}
        limit = [(t("Fällig"), show_date(record.get("due_date")))]
    return _letter(
        MAIL,
        module,
        record,
        draft,
        values,
        company,
        action=t("{} per Mail senden", module.single),
        attached=attached + (names if with_files else []),
        facts=((t("Gesamt"), _money(record, "total")), *limit),
        expect=expect,
        notes=notes,
        **files,
    )


def credit_mail_plan(module: Module, record: dict, draft: dict, values: dict, company: Company) -> Plan:
    """The record of a credit note says nothing about mails, but Zoho keeps a list of those that went out."""
    if record.get("status") == "void":
        raise InputError(t("Eine stornierte Gutschrift wird nicht versendet"))
    if not draft.get("body"):
        raise InputError(t("Zoho hat keinen Mailtext geliefert"))
    need(CREDIT_MAIL, values, [])
    earlier, attached, notes = draft.get(HISTORY), _pdf(draft), []
    if not attached:
        notes.append(t("Nach der Einstellung in Zoho hängt kein PDF an dieser Mail."))
    if record.get("status") == "draft":
        notes.append(t("Die Gutschrift ist noch ein Entwurf. Ob Zoho sie mit dem Versand öffnet, ist ungewiss."))
    if earlier:
        notes.append(t("{} {} ging schon einmal per Mail hinaus.", module.single, record.get(module.name_field)))
    if earlier is None:
        notes.append(t("Zoho nennt die versendeten Mails nicht. Ob diese hinausging, zeigt danach nur Zoho selbst."))
    known = {str(mail.get("mailhistory_id")) for mail in earlier or []}
    sent = Search(
        f"{module.path}/{record[module.id_field]}/emailhistory",
        HISTORY,
        {},
        lambda mail: str(mail.get("mailhistory_id")) not in known,
        lambda mail: t(
            "Mail vom {} an {}: {}", show_date(mail.get("date")), mail.get("to_mail_ids"), mail.get("subject")
        ),
    )
    return _letter(
        CREDIT_MAIL,
        module,
        record,
        draft,
        values,
        company,
        action=t("{} per Mail senden", module.single),
        attached=attached,
        facts=((t("Gesamt"), _money(record, "total")), (t("Offen"), _money(record, "balance"))),
        notes=notes,
        search=None if earlier is None else sent,
    )


def no_reminder(record: dict) -> str:
    """Why this invoice cannot be reminded of, or nothing."""
    if unpaid(record):
        return ""
    if record.get("status") == "draft":
        return t("Diese Rechnung ist noch ein Entwurf: erst senden (Code 7) oder mit F9 als versendet markieren")
    return t("Erinnern lässt sich nur an offene Rechnungen")


def reminder_plan(module: Module, record: dict, draft: dict, values: dict, company: Company) -> Plan:
    """Zoho counts the reminders of an invoice, so one more shows that this one went out."""
    if why_not := no_reminder(record):
        raise InputError(why_not)
    if not draft.get("body"):
        raise InputError(t("Zoho hat keinen Mailtext geliefert"))
    need(REMINDER, values, [])
    left, due = days_until(record.get("due_date")), show_date(record.get("due_date"))
    sent, last = record.get("reminders_sent"), record.get("last_reminder_sent_date")
    notes = []
    if left is not None and left >= 0:
        notes.append(t("Diese Rechnung ist noch nicht überfällig."))
    if last and (days_until(last) or 0) > -RECENT:
        notes.append(t("Die letzte Erinnerung ging erst am {} hinaus.", show_date(last)))
    if planned := record.get("next_reminder_date_formatted"):
        notes.append(t("Zoho erinnert auch von selbst, am {}.", planned))

    def counted(found) -> str:
        return "" if int(found or 0) > int(sent) else t("Zoho zählt keine neue Erinnerung")

    earlier = t("noch nie") if not sent else t("{} Mal, zuletzt am {}", sent, show_date(last) or "?")
    return _letter(
        REMINDER,
        module,
        record,
        draft,
        values,
        company,
        action=t("Zahlungserinnerung senden"),
        attached=_pdf(draft),
        facts=(
            (t("Offen"), _money(record, "balance")),
            (t("Fällig"), due if left is None else f"{due}, {show_days(left)}"),
            (t("Bisher erinnert"), t("nennt Zoho nicht") if sent is None else earlier),
        ),
        expect={} if sent is None else {"reminders_sent": counted},
        notes=notes,
    )
