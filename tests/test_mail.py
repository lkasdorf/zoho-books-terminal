"""Invoices, quotes and reminders by mail: what the preview shows is what goes out, once, and only after the word."""

from datetime import date, timedelta

import pytest

from test_writes import book, record_of
from zohoterm.demo.server import Fault
from zohoterm.forms import FormField, read_field
from zohoterm.mail import REMINDER, draft_in, files_of, letter_plan, mail_plan, people, plain, start
from zohoterm.modules import MODULES
from zohoterm.session import load_record
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, UNCLEAR, GateError

INVOICES = MODULES["invoices"]


def mail(session, change=None, **wanted):
    """Plan for the invoice, with the fields as Zoho fills them except for the changed ones."""
    record = record_of(session, "invoices", **wanted)
    draft = session.client.get(f"invoices/{record['invoice_id']}/email")["data"]
    return mail_plan(INVOICES, record, draft, {**start(record, draft), **(change or {})}, session.company)


# --- the text ---


def test_a_mail_as_plain_text():
    html = (
        "<html><head><title>x</title><style>p {a: b}</style></head><body><p>Dear&nbsp;<b>Ms</b> Ä &amp; B,</p>"
        "<br><br><br><div>Total:\n  <span>5</span></div><table><tr><td>Due</td><td>today</td></tr></table>"
        '<a href="https://pay.example/very/long?x=1">Pay</a> <a href="#top">up</a><script>bad()</script></body></html>'
    )
    assert plain(html) == "Dear Ms Ä & B,\n\nTotal: 5\n\nDue today\n\nPay [pay.example] up"


def test_words_side_by_side_do_not_stick_together():
    html = "<div><span>Quote No</span><span><b>AN-1</b></span></div><p>Dear <b>Ms</b>, 2<sup>nd</sup> try</p>"
    assert plain(html) == "Quote No AN-1\n\nDear Ms, 2nd try"


def test_typed_addresses(muster):
    field = FormField("to", "An", "mails")
    assert read_field(field, "a@b.example; c@d.example,a@b.example", muster.masters) == ("a@b.example", "c@d.example")
    for wrong in ("a@b", "Nele Nord", "a@@b.example", "a@b.example c", "<a@b.example>"):
        with pytest.raises(InputError, match="Mailadresse"):
            read_field(field, wrong, muster.masters)


# --- what Zoho prepares ---


def test_the_fields_start_as_zoho_has_them(muster):
    record = record_of(muster, "invoices", customer_id="K001")
    draft = muster.client.get(f"invoices/{record['invoice_id']}/email")["data"]
    values = start(record, draft)
    assert values["to"] == ("rechnung@nordlicht.example",) and values["cc"] == ()
    assert values["subject"].startswith("Invoice RE-") and values["files"] == "false"
    assert ("ole@nordlicht.example", "Ole Nord") in people(draft)
    # without a list of contacts the plain text counts
    assert start(record, {"to_mails_str": "x@y.example, z@y.example"})["to"] == ("x@y.example", "z@y.example")


def test_files_are_sent_along_only_if_zoho_would():
    documents = [{"file_name": "a.pdf"}, {"file_name": "b.pdf", "can_send_in_mail": False}]
    assert files_of({"documents": documents}) == ["a.pdf"]
    assert start({"documents": documents, "can_send_in_mail": True}, {})["files"] == "true"
    assert start({"documents": documents, "can_send_in_mail": False}, {})["files"] == "false"
    assert start({"documents": [], "can_send_in_mail": True}, {})["files"] == "false"


# --- sending ---


def test_what_the_preview_shows_goes_out(writer, zoho):
    change = {"to": ("a@b.example", "c@d.example"), "cc": ("e@f.example",), "subject": "Unsere Rechnung"}
    plan = mail(writer, change, customer_id="K002", status="overdue")
    assert not plan.notes and "Dear Asha Muster" in plan.text and "[portal.terminal.example]" in plan.text
    shown = dict(plan.preview)
    assert shown["An"] == "a@b.example, c@d.example" and shown["Kopie an"] == "e@f.example"
    assert shown["Betreff"] == "Unsere Rechnung" and shown["Absender"] == "demo@terminal.example"
    outcome = book(writer, plan)
    assert (outcome.status, outcome.check) == (BOOKED, "zurückgelesen, stimmt überein")
    (sent,) = zoho.writes()
    assert sent.path.endswith("/email") and sent.params["send_attachment"] == "false"
    assert sent.body["to_mail_ids"] == ["a@b.example", "c@d.example"] and sent.body["cc_mail_ids"] == ["e@f.example"]
    assert plain(sent.body["body"]) == plan.text
    (gone,) = zoho.of("muster").mails
    assert gone["subject"] == "Unsere Rechnung" and gone["files"] == []
    assert outcome.record["is_emailed"] is True


def test_the_files_of_the_invoice(writer, zoho):
    record = record_of(writer, "invoices", status="overdue")
    stored = zoho.of("muster").table("books", "invoices")[record["invoice_id"]]
    stored.update(documents=[{"document_id": "D1", "file_name": "Lieferschein.pdf"}], can_send_in_mail=True)
    plan = mail(writer, invoice_number=record["invoice_number"])
    assert dict(plan.preview)["Anhänge"] == f"{record['invoice_number']}.pdf, Lieferschein.pdf"
    book(writer, plan)
    assert zoho.of("muster").mails[0]["files"] == ["Lieferschein.pdf"]
    alone = mail(writer, {"files": "false"}, invoice_number=record["invoice_number"])
    assert dict(alone.preview)["Anhänge"] == f"{record['invoice_number']}.pdf"


@pytest.mark.parametrize("typed", ["MUSTER", "MUSTER DOPPELT", "SENDEN", ""])
def test_a_mail_needs_its_own_word(writer, zoho, typed):
    with pytest.raises(GateError, match="MUSTER SENDEN"):
        plan = mail(writer, status="overdue")
        writer.gate.execute(plan, writer.gate.review(plan), typed)
    assert zoho.writes() == [] and zoho.of("muster").mails == []


def test_nothing_is_sent_while_reading_only(muster, zoho):
    plan = mail(muster, status="overdue")
    with pytest.raises(GateError, match="Lesemodus"):
        book(muster, plan)
    assert zoho.of("muster").mails == []


def test_a_draft_becomes_valid_with_its_mail(writer):
    plan = mail(writer, status="draft")
    assert "Entwurf" in plan.notes[0] and "zählt in den Büchern" in plan.notes[0]
    outcome = book(writer, plan)
    assert outcome.status == BOOKED and not outcome.differences and outcome.record["status"] != "draft"


def test_a_second_mail_is_announced_and_cannot_be_proved(writer, zoho):
    number = record_of(writer, "invoices", status="overdue")["invoice_number"]
    assert book(writer, mail(writer, invoice_number=number)).status == BOOKED
    again = mail(writer, invoice_number=number)
    assert "schon einmal per Mail" in again.notes[0]
    review = writer.gate.review(again)
    assert review.word == "MUSTER DOPPELT" and review.earlier
    outcome = writer.gate.execute(again, review, review.word)
    # is_emailed was true before, so it says nothing about this mail
    assert outcome.status == BOOKED and outcome.check == "nicht prüfbar, bitte in Zoho nachsehen"
    other = mail(writer, {"to": ("neu@b.example",)}, invoice_number=number)
    assert writer.gate.review(other).word == "MUSTER SENDEN"


@pytest.mark.parametrize("kind, found", [("drop", ["Per Mail versendet: True erwartet, False gefunden"]), ("lost", [])])
def test_a_lost_answer_is_looked_up_and_not_sent_again(writer, zoho, kind, found):
    plan = mail(writer, status="overdue")
    zoho.faults.append(Fault(kind, "POST", "email"))
    outcome = book(writer, plan)
    assert (outcome.status, outcome.differences) == (UNCLEAR, found) and len(zoho.writes()) == 1


@pytest.mark.parametrize(
    "change, text",
    [
        ({"to": None}, "An fehlt"),
        ({"subject": None}, "Betreff fehlt"),
        ({"files": "true"}, "keine Belege"),
    ],
)
def test_what_cannot_be_sent(muster, change, text):
    with pytest.raises(InputError, match=text):
        mail(muster, change, customer_id="K002", status="overdue")


def test_a_void_invoice_and_an_empty_mail_are_refused(muster):
    record = record_of(muster, "invoices", status="overdue")
    draft = {"to_mails_str": "a@b.example", "subject": "x", "body": "<p>x</p>"}
    with pytest.raises(InputError, match="stornierte"):
        mail_plan(INVOICES, {**record, "status": "void"}, draft, start(record, draft), muster.company)
    with pytest.raises(InputError, match="keinen Mailtext"):
        mail_plan(INVOICES, record, {**draft, "body": ""}, start(record, draft), muster.company)


def test_settings_of_zoho_that_change_the_mail_are_named(muster):
    record = record_of(muster, "invoices", status="overdue")
    draft = {"to_mails_str": "a@b.example", "subject": "x", "body": "<p>x</p>", "attach_pdf": False}
    draft |= {"bcc_mails": ["chef@b.example"], "error_list": ["Placeholder missing"]}
    plan = mail_plan(INVOICES, record, draft, start(record, draft), muster.company)
    shown = dict(plan.preview)
    assert shown["Blindkopie laut Zoho"] == "chef@b.example" and shown["Anhänge"] == "keine"
    assert plan.notes[0] == "Placeholder missing" and "kein PDF" in plan.notes[1]


# --- quotes ---


def offer(session, zoho, status, change=None, **stored):
    """Plan for the mail of a quote with this status, after these changes on the side of Zoho."""
    found = next(r for r in zoho.of("muster").table("books", "estimates").values() if r["status"] == status)
    found.update(stored)
    module = MODULES["estimates"]
    rows = session.client.pages(module.path, module.list_key, module.params, module.product)
    row = next(r for r in rows if r["estimate_id"] == found["estimate_id"])
    record = load_record(session, module, row)  # as on the screen, with what only the list says
    draft = draft_in(session.client.get(f"estimates/{record['estimate_id']}/email"))
    values = {**start(record, draft), **(change or {})}
    return mail_plan(module, record, draft, values, session.company)


def test_a_quote_goes_out_and_counts_as_sent(writer, zoho):
    plan = offer(writer, zoho, "draft", {"cc": ("e@f.example",)}, expiry_date="2099-12-31")
    assert plan.notes == ("Das Angebot ist noch ein Entwurf. Mit dem Versand gilt es als versendet.",)
    shown = dict(plan.preview)
    assert "Dear Uwe Ufer" in plan.text and shown["An"] == "buchhaltung@uferwind.example" and "Fällig" not in shown
    assert shown["Gesamt"] == "5.400,00 USD" and shown["Gültig bis"] and shown["Anhänge"].endswith("-007.pdf")
    review = writer.gate.review(plan)
    assert review.word == "MUSTER SENDEN"
    outcome = writer.gate.execute(plan, review, review.word)
    assert (outcome.status, outcome.check) == (BOOKED, "zurückgelesen, stimmt überein")
    assert outcome.record["status"] == "sent"
    (sent,) = zoho.writes()
    assert (
        sent.path.endswith("/email")
        and sent.path.startswith("estimates/")
        and sent.params.keys() == {"organization_id"}
    )
    assert sent.body["mail_documents"] == [] and sent.body["cc_mail_ids"] == ["e@f.example"]
    assert plain(sent.body["body"]) == plan.text


def test_the_files_of_a_quote_are_named_one_by_one(writer, zoho):
    files = [
        {"document_id": "D1", "file_name": "Plan.pdf"},
        {"document_id": "D2", "file_name": "Intern.pdf", "can_send_in_mail": False},
    ]
    plan = offer(writer, zoho, "draft", documents=files, can_send_in_mail=True)
    assert dict(plan.preview)["Anhänge"].endswith(".pdf, Plan.pdf") and "Intern" not in str(plan.preview)
    book(writer, plan)
    assert zoho.writes()[0].body["mail_documents"] == ["D1"] and zoho.of("muster").mails[0]["files"] == ["Plan.pdf"]


@pytest.mark.parametrize(
    "status, stored, text",
    [
        ("sent", {"expiry_date": "2026-01-31"}, "galt nur bis 31.01.2026"),
        ("accepted", {}, "ist schon: angenommen"),
        ("declined", {}, "ist schon: abgelehnt"),
        ("invoiced", {}, "ist schon: abgerechnet"),
    ],
)
def test_what_speaks_against_the_mail_of_a_quote_is_said(muster, zoho, status, stored, text):
    ahead = {"expiry_date": "2099-12-31", "is_emailed": False}
    (note,) = offer(muster, zoho, status, **{**ahead, **stored}).notes
    assert text in note


def test_a_quote_is_checked_by_its_status_alone(writer, zoho):
    again = offer(writer, zoho, "sent", expiry_date="2099-12-31")
    assert [n.startswith("Angebot AN-") and "schon einmal" in n for n in again.notes] == [True]
    assert book(writer, again).check == "nicht prüfbar, bitte in Zoho nachsehen"
    # the list says is_emailed, the record read back does not: the status of a draft proves the mail
    first = offer(writer, zoho, "draft", is_emailed=False)
    assert first.before["is_emailed"] is False and list(first.expect) == ["status"]
    outcome = book(writer, first)
    assert "is_emailed" not in outcome.record and outcome.check == "zurückgelesen, stimmt überein"
    # marked as sent by hand before: nothing in the record would tell whether the mail went out
    assert book(writer, offer(writer, zoho, "sent", is_emailed=False)).check == "nicht prüfbar, bitte in Zoho nachsehen"


@pytest.mark.parametrize("kind, found", [("drop", ["Status: noch ein Entwurf"]), ("lost", [])])
def test_a_lost_quote_is_looked_up_and_not_sent_again(writer, zoho, kind, found):
    plan = offer(writer, zoho, "draft")
    zoho.faults.append(Fault(kind, "POST", "email"))
    outcome = book(writer, plan)
    assert outcome.status == UNCLEAR and len(zoho.writes()) == 1
    assert [d for d in outcome.differences if d.startswith("Status")] == found


# --- reminders ---


def reminder(session, change=None, **wanted):
    record = record_of(session, "invoices", **wanted)
    draft = session.client.get(f"invoices/{record['invoice_id']}/paymentreminder")["data"]
    return letter_plan(REMINDER, INVOICES, record, draft, {**start(record, draft), **(change or {})}, session.company)


def overdue(zoho, **changes) -> dict:
    """An overdue invoice as the server keeps it."""
    found = next(r for r in zoho.of("muster").table("books", "invoices").values() if r["status"] == "overdue")
    found.update(changes)
    return found


def test_a_reminder_goes_out_and_is_counted(writer, zoho):
    stored = overdue(
        zoho, reminders_sent=2, last_reminder_sent_date="2026-01-05", next_reminder_date_formatted="",
        due_date=(date.today() - timedelta(12)).isoformat(),
    )  # fmt: skip
    plan = reminder(writer, {"cc": ("e@f.example",)}, invoice_number=stored["invoice_number"])
    shown = dict(plan.preview)
    assert not plan.notes and "missed the payment date" in plan.text and shown["Kopie an"] == "e@f.example"
    assert shown["Fällig"].endswith("seit 12 Tagen") and shown["Bisher erinnert"] == "2 Mal, zuletzt am 05.01.2026"
    assert "Gesamt" not in shown and shown["Offen"].endswith(stored["currency_code"])
    review = writer.gate.review(plan)
    assert review.word == "MUSTER SENDEN"
    outcome = writer.gate.execute(plan, review, review.word)
    assert (outcome.status, outcome.check) == (BOOKED, "zurückgelesen, stimmt überein")
    (sent,) = zoho.writes()
    assert sent.path.endswith("/paymentreminder") and "send_attachment" not in sent.params
    assert plain(sent.body["body"]) == plan.text and sent.body["cc_mail_ids"] == ["e@f.example"]
    assert outcome.record["reminders_sent"] == 3 and zoho.of("muster").mails[0]["reminder"]


@pytest.mark.parametrize(
    "changes, text",
    [
        ({"due_date": date.today().isoformat()}, "noch nicht überfällig"),
        ({"last_reminder_sent_date": (date.today() - timedelta(6)).isoformat(), "reminders_sent": 1}, "erst am"),
        ({"next_reminder_date_formatted": "24.12.2026"}, "von selbst, am 24.12.2026"),
    ],
)
def test_what_speaks_against_a_reminder_is_said(muster, zoho, changes, text):
    quiet = {"next_reminder_date_formatted": "", "last_reminder_sent_date": "", "reminders_sent": 0}
    stored = overdue(zoho, **{**quiet, **changes})
    (note,) = reminder(muster, invoice_number=stored["invoice_number"]).notes
    assert text in note


@pytest.mark.parametrize("status, problem", [("draft", "noch ein Entwurf"), ("paid", "nur an offene Rechnungen")])
def test_only_open_invoices_are_reminded_of(muster, status, problem):
    record = record_of(muster, "invoices", status=status)
    draft = {"to_mails_str": "a@b.example", "subject": "x", "body": "<p>x</p>"}
    with pytest.raises(InputError, match=problem):
        letter_plan(REMINDER, INVOICES, record, draft, start(record, draft), muster.company)


@pytest.mark.parametrize("kind, found", [("drop", ["Erinnerungen: Zoho zählt keine neue Erinnerung"]), ("lost", [])])
def test_a_lost_reminder_is_looked_up_and_not_sent_again(writer, zoho, kind, found):
    stored = overdue(zoho, reminders_sent=0)
    plan = reminder(writer, invoice_number=stored["invoice_number"])
    zoho.faults.append(Fault(kind, "POST", "paymentreminder"))
    outcome = book(writer, plan)
    assert (outcome.status, outcome.differences) == (UNCLEAR, found) and len(zoho.writes()) == 1


def test_a_count_that_zoho_does_not_name_proves_nothing(writer, zoho):
    stored = overdue(zoho)
    record = record_of(writer, "invoices", invoice_number=stored["invoice_number"])
    draft = writer.client.get(f"invoices/{record['invoice_id']}/paymentreminder")["data"]
    del record["reminders_sent"]
    plan = letter_plan(REMINDER, INVOICES, record, draft, start(record, draft), writer.company)
    assert dict(plan.preview)["Bisher erinnert"] == "nennt Zoho nicht"
    assert book(writer, plan).check == "nicht prüfbar, bitte in Zoho nachsehen"
