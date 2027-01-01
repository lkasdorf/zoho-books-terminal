"""The gate: nothing without a confirmation, nothing twice, everything in the log."""

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from conftest import TODAY
from zohoterm.api import Reply
from zohoterm.config import READ
from zohoterm.demo.server import Fault
from zohoterm.forms import FORMS, attachment_plan, build, delete_plan, from_estimate, status_plan
from zohoterm.modules import MODULES
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError, differences, judge


def bill(session, number="NEU-1", price="100"):
    form, masters = FORMS["bill"], session.masters
    from zohoterm.forms import read_field

    fields = {f.key: f for f in form.fields}
    values = {
        k: read_field(fields[k], v, masters)
        for k, v in {
            "vendor": "Savanne",
            "bill_number": number,
            "date": "10.06.2026",
            "due_date": "24.06.2026",
            "currency": "TZS",
            "tax_mode": "brutto",
        }.items()
    }
    lines = {f.key: f for f in form.lines}
    line = {
        k: read_field(lines[k], v, masters)
        for k, v in {"account": "2010", "description": "Papier", "quantity": "2", "rate": price, "tax": "VAT"}.items()
    }
    return build(form, values, [line], masters, session.company)


def book(session, plan, typed=None):
    review = session.gate.review(plan)
    return session.gate.execute(plan, review, typed or review.word)


def steps(session):
    return [e["schritt"] for e in session.gate.log.entries()]


def test_a_booking_from_plan_to_read_back(writer, zoho):
    outcome = book(writer, bill(writer))
    assert (outcome.status, outcome.differences, outcome.check) == (BOOKED, [], "zurückgelesen, stimmt überein")
    assert len(zoho.writes()) == 1 and zoho.writes()[0].body["is_inclusive_tax"] is True
    assert outcome.record["total"] == 200 and outcome.record["tax_total"] == 30.51
    assert steps(writer) == ["gesendet", "ergebnis", "zurückgelesen"]
    sent, result, back = writer.gate.log.entries()
    assert sent["anfrage"]["inhalt"]["bill_number"] == "NEU-1" and sent["benutzer"] and sent["rechner"]
    assert result["status"] == "gebucht" and result["id"] == outcome.record_id == back["id"]
    assert sent["vorgang"] == result["vorgang"] == back["vorgang"]


def test_the_start_is_read_only(muster, zoho):
    plan = bill(muster)
    with pytest.raises(GateError, match="Lesemodus"):
        book(muster, plan)
    assert zoho.writes() == [] and muster.gate.log.entries() == []


def test_a_release_for_reading_does_not_write(world, zoho):
    session = world.open("muster", READ)
    with pytest.raises(GateError, match="nicht zum Schreiben freigegeben"):
        session.gate.switch_on()
    session.gate.write_mode = True  # even if somebody flips the switch
    with pytest.raises(GateError):
        book(session, bill(session))
    assert zoho.writes() == []


@pytest.mark.parametrize("typed", ["", "ja", "BEISPIEL", "MUSTE", "MUSTER MUSTER"])
def test_only_the_company_word_confirms(writer, zoho, typed):
    plan = bill(writer)
    with pytest.raises(GateError, match="eintippen"):
        writer.gate.execute(plan, writer.gate.review(plan), typed)
    assert zoho.writes() == []


def test_a_review_is_good_for_one_booking(writer, zoho):
    plan = bill(writer)
    review = writer.gate.review(plan)
    writer.gate.execute(plan, review, "muster")
    with pytest.raises(GateError, match="nie wiederholt"):
        writer.gate.execute(plan, review, "MUSTER")
    assert len(zoho.writes()) == 1


def test_a_changed_plan_needs_a_new_review(writer, zoho):
    review = writer.gate.review(bill(writer))
    with pytest.raises(GateError, match="geändert"):
        writer.gate.execute(bill(writer, price="999"), review, "MUSTER")
    assert zoho.writes() == []


def test_a_plan_stays_in_its_company(writer, world, zoho):
    plan = bill(writer)
    beispiel = world.open("beispiel")
    beispiel.gate.switch_on()
    with pytest.raises(GateError, match="anderen Firma"):
        beispiel.gate.execute(plan, writer.gate.review(plan), "BEISPIEL")
    assert zoho.writes() == []


def test_duplicates_need_another_word(writer, zoho):
    book(writer, bill(writer, "SB 77"))
    review = writer.gate.review(bill(writer, "sb-77", "5"))
    assert len(review.duplicates) == 1 and "SB 77" in review.duplicates[0] and review.word == "MUSTER DOPPELT"
    with pytest.raises(GateError):
        writer.gate.execute(bill(writer, "sb-77", "5"), review, "MUSTER")
    assert len(zoho.writes()) == 1


def test_the_same_plan_again_is_noticed_from_the_log(writer, zoho):
    plan = bill(writer)
    outcome = book(writer, plan)
    zoho.of("muster").delete("books", "bills", outcome.record_id)
    review = writer.gate.review(plan)
    assert not review.duplicates and len(review.earlier) == 1 and review.word == "MUSTER DOPPELT"


# --- when something goes wrong ---


def test_a_refusal_books_nothing_and_says_why(writer, zoho):
    plan = bill(writer, "BN/4101")
    zoho.of("muster").table("books", "bills")
    for row in zoho.of("muster").table("books", "bills").values():
        if row["bill_number"] == "BN/4101":
            row["vendor_id"] = "K011"
    outcome = book(writer, plan, "MUSTER DOPPELT")
    assert outcome.status == REFUSED and "already been used" in outcome.message and outcome.check == "nichts gebucht"
    assert writer.gate.log.bookings()[0]["ergebnis"] == "abgelehnt"
    assert not writer.gate.log.earlier(plan.digest)  # a refused one may be sent again


def test_lost_answer_is_unclear_and_the_booking_is_found(writer, zoho):
    zoho.faults.append(Fault("lost", "POST", "bills"))
    outcome = book(writer, bill(writer))
    assert outcome.status == UNCLEAR and "NEU-1" in outcome.check and "in Zoho gefunden" in outcome.check
    assert len(zoho.writes()) == 1
    assert writer.gate.review(bill(writer)).word == "MUSTER DOPPELT"


@pytest.mark.parametrize("kind", ["drop", "html", "empty", "http_500"])
def test_no_readable_answer_is_unclear_and_nothing_is_found(writer, zoho, kind):
    zoho.faults.append(Fault(kind, "POST", "bills"))
    outcome = book(writer, bill(writer))
    assert outcome.status == UNCLEAR and "nicht gefunden" in outcome.check and len(zoho.writes()) == 1


@pytest.mark.parametrize("kind", ["http_401", "http_429"])
def test_a_plain_no_is_a_refusal(writer, zoho, kind):
    zoho.faults.append(Fault(kind, "POST", "bills"))
    outcome = book(writer, bill(writer))
    assert outcome.status == REFUSED and len(zoho.writes()) == 1


def test_zoho_away_before_the_booking(writer, zoho):
    plan = bill(writer)
    review = writer.gate.review(plan)
    zoho.stop()
    with pytest.raises(GateError, match="ging nichts hinaus"):
        writer.gate.execute(plan, review, "MUSTER")
    assert writer.gate.log.entries() == []


def test_read_back_fails_but_the_booking_stands(writer, zoho):
    plan = bill(writer)
    review = writer.gate.review(plan)
    zoho.faults.append(Fault("http_500", "GET", "bills/", times=9))
    outcome = writer.gate.execute(plan, review, "MUSTER")
    assert outcome.status == BOOKED and "Zurücklesen fehlgeschlagen" in outcome.check


def test_a_strange_record_does_not_hide_the_booking(writer, zoho, monkeypatch):
    plan = bill(writer)
    review = writer.gate.review(plan)
    monkeypatch.setattr(writer.gate, "_read_record", lambda plan, outcome: outcome.record["line_items"][0])
    outcome = writer.gate.execute(plan, review, "MUSTER")
    assert outcome.status == BOOKED and "Zurücklesen fehlgeschlagen" in outcome.check
    assert steps(writer)[-1] == "zurückgelesen" and len(zoho.writes()) == 1


def test_no_log_no_booking(writer, zoho, tmp_path):
    plan = bill(writer)
    review = writer.gate.review(plan)
    blocker = tmp_path / "datei"
    blocker.write_text("x")
    writer.gate.log.folder = blocker / "protokoll"
    with pytest.raises(GateError, match="Ohne Protokoll"):
        writer.gate.execute(plan, review, "MUSTER")
    assert zoho.writes() == []


def test_a_booking_without_a_result_line_counts_as_unclear(writer):
    writer.gate.log.write("gesendet", vorgang="x-1", firma="muster", aktion="Bill anlegen", fingerabdruck="x")
    assert writer.gate.log.bookings()[0]["ergebnis"] == "unklar" and writer.gate.log.earlier("x")


def test_no_secret_in_the_log(writer, zoho):
    book(writer, bill(writer))
    text = "".join(p.read_text(encoding="utf-8") for p in writer.gate.log.folder.iterdir())
    assert "demo-token" not in text and "demo-secret" not in text and "demo-refresh" not in text


def test_differences_are_named(writer, zoho, monkeypatch):
    """The real vendorpayments silently ignored a field. The read-back must show such things."""
    books = zoho.of("muster")
    create = books.create

    def wrong(product, path, body):
        record = create(product, path, body)
        record["total"] = 20.0
        record["vendor_id"] = "K012"
        return record

    monkeypatch.setattr(books, "create", wrong)
    outcome = book(writer, bill(writer))
    assert outcome.status == BOOKED and outcome.check == "weicht ab"
    assert any("Gesamt: 200,00 erwartet, 20,00 gefunden" in d for d in outcome.differences)
    assert any(d.startswith("Lieferant") for d in outcome.differences)
    assert writer.gate.log.bookings()[0]["kontrolle"].startswith("Lieferant")


# --- small actions ---


def record_of(session, key, **wanted):
    module = MODULES[key]
    for row in session.client.pages(module.path, module.list_key, module.params, module.product):
        if all(row.get(k) == v for k, v in wanted.items()):
            return session.client.get(module.record_path().format(id=row[module.id_field]), product=module.product)[
                module.wrapper
            ]
    raise AssertionError(wanted)


def test_delete_keeps_the_record_in_the_log(writer):
    record = record_of(writer, "expenses", reference_number="Q-9001")
    plan = delete_plan(MODULES["expenses"], record, writer.company)
    review = writer.gate.review(plan)
    assert review.word == "MUSTER LÖSCHEN"
    writer.settings.set_word("GO", "muster")
    assert writer.gate.review(plan).word == "GO LÖSCHEN"
    writer.settings.set_word("", "muster")
    with pytest.raises(GateError):
        writer.gate.execute(plan, review, "MUSTER")
    outcome = writer.gate.execute(plan, review, "muster loeschen")
    assert outcome.status == BOOKED and "nicht mehr vorhanden" in outcome.check and not outcome.differences
    assert writer.gate.log.entries()[0]["vorher"]["line_items"] == record["line_items"]


def test_delete_refused_by_zoho(writer):
    record = record_of(writer, "bills", status="paid")
    outcome = book(writer, delete_plan(MODULES["bills"], record, writer.company))
    assert outcome.status == REFUSED and "cannot be deleted" in outcome.message


@pytest.mark.parametrize("key, status, warned", [("bills", "paid", True), ("invoices", "draft", False)])
def test_the_preview_says_what_keeps_a_document_from_being_deleted(writer, key, status, warned):
    record = record_of(writer, key, status=status)
    for change, expected in (({}, warned), ({"status": "void", "balance": 0}, False), ({"balance": None}, False)):
        notes = delete_plan(MODULES[key], {**record, **change}, writer.company).notes
        assert any("bezahlt oder verrechnet" in n for n in notes) is expected


def test_deleting_a_payment_warns_and_reopens_the_bill(writer):
    record = record_of(writer, "vendorpayments", reference_number="AUSG-1")
    plan = delete_plan(MODULES["vendorpayments"], record, writer.company)
    assert any("ganze Zahlung" in n for n in plan.notes)
    assert book(writer, plan).status == BOOKED
    assert record_of(writer, "bills", bill_number=record["bills"][0]["bill_number"])["balance"] > 0


def test_status_change(writer):
    module = MODULES["invoices"]
    record = record_of(writer, "invoices", status="draft")
    outcome = book(writer, status_plan(module, module.actions[0], record, writer.company))
    assert outcome.status == BOOKED and not outcome.differences


def test_an_invoice_marked_as_sent_by_mistake_becomes_a_draft_again(writer):
    module, record = MODULES["invoices"], record_of(writer, "invoices", status="draft")
    for key, status in (("sent", ("sent", "overdue")), ("void", ("void",)), ("draft", ("draft",))):
        (action,) = [a for a in module.actions if a.key == key and a.fits(record)]
        outcome = book(writer, status_plan(module, action, record, writer.company))
        assert outcome.status == BOOKED and not outcome.differences
        record = outcome.record
        assert record["status"] in status


@pytest.mark.parametrize("days, asked", [(40, True), (0, False), (-3, False)])
def test_a_document_dated_ahead_is_asked_about(writer, days, asked):
    """The newest draft stands on top of the list and is easily taken for the one that was just entered."""
    module, record = MODULES["invoices"], record_of(writer, "invoices", status="draft")
    record["date"] = (date.today() + timedelta(days)).isoformat()
    plan = status_plan(module, module.actions[0], record, writer.company)
    assert any("wirklich dieser Beleg" in note for note in plan.notes) is asked


def test_users_are_activated_and_deactivated(writer, zoho):
    module = MODULES["users"]
    on, off = module.actions
    record = record_of(writer, "users", status="inactive")
    assert on.fits(record) and not off.fits(record)
    plan = status_plan(module, on, record, writer.company)
    assert ("Rolle", "Staff") in plan.preview and "anmelden" in plan.notes[0]
    outcome = book(writer, plan)
    assert outcome.status == BOOKED and not outcome.differences
    record = record_of(writer, "users", user_id=record["user_id"])
    assert record["status"] == "active" and off.fits(record)
    assert book(writer, status_plan(module, off, record, writer.company)).status == BOOKED
    assert [w.path for w in zoho.writes()] == ["users/U2/active", "users/U2/inactive"]


def test_the_own_user_stays_active(writer, zoho):
    module = MODULES["users"]
    own = record_of(writer, "users", is_current_user=True)
    assert not any(action.fits(own) for action in module.actions)
    with pytest.raises(InputError, match="das Programm selbst"):
        status_plan(module, module.actions[1], own, writer.company)
    assert zoho.writes() == []


def test_a_record_changed_meanwhile_is_not_overwritten(writer, zoho):
    module = MODULES["bills"]
    record = record_of(writer, "bills", status="open")
    plan = status_plan(module, module.actions[1], record, writer.company)
    review = writer.gate.review(plan)
    zoho.of("muster").set_status("bills", record["bill_id"], "open")
    with pytest.raises(GateError, match="inzwischen geändert"):
        writer.gate.execute(plan, review, "MUSTER")
    assert zoho.writes() == []


def invoice_of_a_quote(session, number):
    record = record_of(session, "estimates", estimate_number=number)
    values, lines = from_estimate(record, [], session.masters)
    return record, build(FORMS["invoice"], values, lines, session.masters, session.company)


ACCEPTED = f"AN-{TODAY.year}-005"


def test_a_quote_changed_meanwhile_is_not_invoiced(writer, zoho):
    record, plan = invoice_of_a_quote(writer, ACCEPTED)
    review = writer.gate.review(plan)
    zoho.of("muster").table("books", "estimates")[record["estimate_id"]]["status"] = "invoiced"
    with pytest.raises(GateError, match=f"Angebot {ACCEPTED} wurde in Zoho inzwischen geändert"):
        writer.gate.execute(plan, review, review.word)
    assert zoho.writes() == []


def test_a_quote_that_stays_open_is_reported(writer, zoho, monkeypatch):
    _, plan = invoice_of_a_quote(writer, ACCEPTED)
    monkeypatch.setattr(type(zoho.of("muster")), "_quote_behind", lambda *_: None)
    outcome = book(writer, plan)
    assert (outcome.status, outcome.check) == (BOOKED, "weicht ab")
    assert outcome.differences == [f"Angebot {ACCEPTED} Status: abgerechnet erwartet, angenommen gefunden"]


@pytest.mark.parametrize("kind, end", [("drop", "zeigt keine Buchung"), ("lost", "zeigt die Buchung")])
def test_the_quote_tells_about_a_lost_answer(writer, zoho, kind, end):
    _, plan = invoice_of_a_quote(writer, ACCEPTED)
    zoho.faults.append(Fault(kind, "POST", "invoices"))
    outcome = book(writer, plan)
    assert outcome.status == UNCLEAR and outcome.check.endswith(f"Angebot {ACCEPTED} {end}")
    assert len(zoho.writes()) == 1


@pytest.mark.parametrize(
    "key, field, path",
    [
        ("bills", "attachment", "attachment"),
        ("expenses", "receipt", "receipt"),
        ("ze_expenses", "attachment", "documents"),
    ],
)
def test_receipt_goes_into_the_right_field(writer, zoho, tmp_path, key, field, path):
    file = tmp_path / "Beleg Ü 1.pdf"
    file.write_bytes(b"%PDF-1.4 Beleg")
    module = MODULES[key]
    outcome = book(writer, attachment_plan(module, record_of(writer, key), file, writer.company))
    assert outcome.status == BOOKED and not outcome.differences, outcome
    sent = zoho.writes()[0]
    assert sent.path.endswith("/" + path) and sent.files[field][1] == b"%PDF-1.4 Beleg"
    logged = writer.gate.log.entries()[0]["anfrage"]["datei"]
    assert logged["name"] == file.name and len(logged["sha256"]) == 64


def test_receipt_that_replaces_another_is_announced(writer, tmp_path):
    module = MODULES["expenses"]
    for name in ("eins.pdf", "zwei.pdf"):
        file = tmp_path / name
        file.write_bytes(b"x")
        plan = attachment_plan(module, record_of(writer, "expenses", reference_number="Q-9001"), file, writer.company)
        outcome = book(writer, plan)
    assert plan.notes == ("Der vorhandene Beleg wird ersetzt: eins.pdf",)
    assert [d["file_name"] for d in outcome.record["documents"]] == ["zwei.pdf"]


# --- the two judges ---


@pytest.mark.parametrize(
    "reply, wanted",
    [
        (Reply(False, error="ConnectionError"), REFUSED),
        (Reply(True, error="ReadTimeout"), UNCLEAR),
        (Reply(True, 201, {"code": 0}), BOOKED),
        (Reply(True, 200, {"code": "0"}), BOOKED),
        (Reply(True, 200, {"code": 1002}), REFUSED),
        (Reply(True, 400, {"code": 4}), REFUSED),
        (Reply(True, 400, None), UNCLEAR),
        (Reply(True, 200, None), UNCLEAR),
        (Reply(True, 200, {}), UNCLEAR),
        (Reply(True, 503, {"code": 1}), UNCLEAR),
        (Reply(True, 302, {"code": 0}), UNCLEAR),
    ],
)
def test_doubt_is_never_called_booked(reply, wanted):
    assert judge(reply)[0] == wanted


def test_differences_compare_only_what_was_planned():
    found = {"total": "10.00", "vendor_id": 7, "extra": 1, "line_items": [{"amount": 3.0}]}
    assert differences({"total": 10, "vendor_id": "7", "line_items": [{"amount": 3}]}, found) == []
    assert differences({"line_items": [{}, {}]}, found) == ["Zeilen: 2 erwartet, 1 gefunden"]
    assert differences({"total": 10.01}, found) == ["Gesamt: 10,01 erwartet, 10,00 gefunden"]


def test_log_survives_a_broken_line(writer):
    book(writer, bill(writer))
    path = next(Path(writer.gate.log.folder).iterdir())
    path.write_text("{kaputt\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
    assert len(writer.gate.log.bookings()) == 1 and json.loads(path.read_text(encoding="utf-8").splitlines()[1])
