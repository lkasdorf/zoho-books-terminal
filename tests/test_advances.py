"""Advances of Zoho Expense: entered, handed in, decided, set off against a report and given back."""

import json
from datetime import date

import pytest
from textual.widgets import Input

from test_expense_reports import at, choose, confirm, done, report
from test_forms import CASES, book, fixed_day, plan  # noqa: F401, the day of the invented books
from test_projects import changed
from test_ui import ui, writing  # noqa: F401
from zohoterm import advances
from zohoterm import expense_reports as reports
from zohoterm.demo.server import Fault, Refusal
from zohoterm.forms import FORMS, build, delete_plan, form_for, load, read_field, status_plan
from zohoterm.modules import MODULES
from zohoterm.session import Query, load_page, load_record
from zohoterm.ui.booking import FormScreen, PreviewScreen, StepScreen
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.values import InputError, owed
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

ADVANCES = MODULES["ze_advances"]
FREE, DRAFT, WAITING = "V1", "V2", "V3"


def advance(session, number=FREE):
    return load_record(session, ADVANCES, {"advance_payment_id": number})


def stored(zoho, number=FREE):
    return zoho.of("muster").table("expense", "advancepayments")[number]


def typed(session, form, **words):
    fields = {f.key: f for f in form.fields}
    return {key: read_field(fields[key], text, session.masters) for key, text in words.items()}


def submit(session, number=DRAFT, **words):
    return advances.submit_plan(advance(session, number), typed(session, advances.SUBMIT, **words), session.company)


def apply(session, *numbers, into="R2"):
    record = report(session, into)
    found = {c.id: c for c in session.masters.choices("open_advances", {"_report": record})}
    return advances.apply_plan(record, [{"advance": found[n]} for n in numbers], session.company)


def give_back(session, number=FREE, **words):
    values = {"date": "12.6.26", "account": "1003", "refund_notes": "Reise fällt aus", **words}
    return advances.give_back_plan(
        advance(session, number), typed(session, advances.GIVE_BACK, **values), session.company
    )


def another(zoho, number="V4", **change):
    """One more advance, like the one that is free."""
    zoho.of("muster").table("expense", "advancepayments")[number] = {
        **stored(zoho),
        "advance_payment_id": number,
        "reference_number": number,
        **change,
    }


# --- the advance itself ---


def test_an_advance_names_person_account_and_trip(writer, zoho):
    made = plan(writer, "ze_advance", *CASES["ze_advance"])
    assert (made.request.method, made.request.path, made.request.product) == ("POST", "advancepayments", "expense")
    assert made.request.body == {
        "user_id": "U3",
        "date": "2026-06-12",
        "amount": 60000,
        "currency_id": "C-TZS",
        "account_id": "A1003",
        "trip_id": "TR3",
        "reference_number": "VOR-9",
        "notes": "Fähre und Hotel",
    }
    assert any("überweist nichts" in n for n in made.notes) and any("in 3.6 zuordnen" in n for n in made.notes)
    record = done(writer, made)
    assert (record["status"], record["user_name"], record["trip_name"]) == ("draft", "Max Muster", "Montage in Dodoma")


def test_what_is_left_open_is_not_sent(writer):
    made = plan(writer, "ze_advance", {"date": "12.06.2026", "employee": "Demo", "amount": "5000", "currency": "TZS"})
    assert set(made.request.body) == {"user_id", "date", "amount", "currency_id"}
    assert not any("überweist" in n for n in made.notes)
    assert any("Ohne Konto setzt Zoho selbst eines ein" in n for n in made.notes)
    assert done(writer, made)["account_name"]  # which is no surprise for the read-back


def test_an_advance_in_a_foreign_currency_takes_its_rate(writer):
    values = {"date": "12.06.2026", "employee": "Demo", "amount": "100", "currency": "USD", "exchange_rate": "2500"}
    made = plan(writer, "ze_advance", {**values, "paid_through": "1003"})
    assert made.request.body["exchange_rate"] == 2500 and dict(made.preview)["Entspricht"].startswith("250.000,00 TZS")
    assert any("Das Konto läuft in TZS, der Vorschuss in USD" in n for n in made.notes)
    done(writer, made)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"amount": "0"}, "größer als null"),
        ({"notes": "x" * 256}, "Notiz"),
        ({"reference_number": "x" * 51}, "Referenz"),
        ({"employee": ""}, "Für wen"),
    ],
)
def test_what_an_advance_refuses(writer, change, message):
    with pytest.raises(InputError, match=message):
        plan(writer, "ze_advance", {**CASES["ze_advance"][0], **change})


def test_an_advance_that_nobody_has_to_approve_can_be_changed_and_deleted(writer, zoho):
    zoho.of("muster").approves_advances = False
    made = plan(writer, "ze_advance", CASES["ze_advance"][0])
    assert "Verlangt die Firma keine Genehmigung, genehmigt Zoho ihn sofort" in " ".join(made.notes)
    number = done(writer, made)["advance_payment_id"]
    record = advance(writer, number)
    assert record["status"] == "approved" and record["can_edit"] is True
    done(writer, changed(writer, ADVANCES, record, amount="600"))
    assert stored(zoho, number)["amount"] == 600 and stored(zoho, number)["status"] == "approved"
    with pytest.raises(InputError, match="solange er nicht eingereicht ist"):
        submit(writer, number)  # there is nobody to hand it to
    gone = delete_plan(ADVANCES, advance(writer, number), writer.company)
    assert any("nur, wenn die Firma keine Genehmigung verlangt" in n for n in gone.notes)
    assert book(writer, gone).status == BOOKED

    # one that somebody has approved stays as it is, and so does one in a report
    for other in (advance(writer), {**record, "advance_status": "reported"}):
        with pytest.raises(InputError, match="solange er nicht eingereicht ist"):
            form_for(ADVANCES, other)
        with pytest.raises(InputError, match="solange er nicht eingereicht ist"):
            delete_plan(ADVANCES, other, writer.company)


def test_the_same_advance_twice_is_noticed(writer):
    values = {"date": "3.6.26", "employee": "Demo", "amount": "30000", "currency": "TZS"}
    review = writer.gate.review(plan(writer, "ze_advance", values))
    assert len(review.duplicates) == 1 and "VOR-1" in review.duplicates[0]
    assert not writer.gate.review(plan(writer, "ze_advance", {**values, "employee": "Max"})).duplicates
    assert not writer.gate.review(plan(writer, "ze_advance", {**values, "date": "20.6.26"})).duplicates


def test_a_change_empties_a_field_and_keeps_the_rest(writer, zoho):
    stored(zoho, DRAFT).update(customer_id="K001", trip_id="TR1", account_id="A1003", account_name="Bank")
    old = advance(writer, DRAFT)
    values, lines = load(FORMS["ze_advance"], old, writer.masters)
    assert values["employee"].id == "U1" and values["paid_through"].id == "A1003" and values["trip"].id == "TR1"
    values |= {"notes": "", "paid_through": None, "amount": values["amount"] + 1}
    made = build(FORMS["ze_advance"], values, lines, writer.masters, writer.company, old)
    assert made.request.body["account_id"] == "" and made.request.body["notes"] == ""
    assert made.request.body["trip_id"] == "TR1" and made.request.body["customer_id"] == "K001"
    record = done(writer, made)
    assert record["amount"] == 150001 and record["account_id"] == "" and record["customer_id"] == "K001"


def test_changing_a_rejected_advance_warns_of_an_approval(writer, zoho):
    stored(zoho, DRAFT)["status"] = "rejected"
    old = advance(writer, DRAFT)
    values, lines = load(FORMS["ze_advance"], old, writer.masters)
    made = build(FORMS["ze_advance"], values | {"notes": "x"}, lines, writer.masters, writer.company, old)
    assert any("sofort wieder genehmigen" in n for n in made.notes)


def test_only_what_is_still_in_hand_is_changed_or_deleted(writer, zoho):
    for number, word in ((FREE, "genehmigt"), (WAITING, "eingereicht")):
        record = advance(writer, number)
        for act in (lambda r: form_for(ADVANCES, r), lambda r: delete_plan(ADVANCES, r, writer.company)):
            with pytest.raises(InputError, match=f"Der Vorschuss ist {word}"):
                act(record)
        assert form_for(ADVANCES, record, copy=True).key == "ze_advance"
    outcome = book(writer, delete_plan(ADVANCES, advance(writer, DRAFT), writer.company))
    assert outcome.status == BOOKED and DRAFT not in zoho.of("muster").table("expense", "advancepayments")


def test_a_copy_belongs_to_no_trip(writer):
    values, _ = load(FORMS["ze_advance"], advance(writer), writer.masters, copy=True)
    assert "trip" not in values and values["employee"].id == "U1"


def test_the_list_can_be_filtered(writer):
    def found(name, **more):
        query = Query(filter_index=next(i for i, (title, _) in enumerate(ADVANCES.filters) if title == name), **more)
        return [r["advance_payment_id"] for r in load_page(writer, ADVANCES, query).rows]

    assert sorted(found("Alle")) == [FREE, DRAFT, WAITING]
    assert found("Entwurf") == [DRAFT] and found("Genehmigt") == [FREE]
    assert found("Von mir zu genehmigen") == [WAITING]
    assert found("Alle", text="Kunden") == [WAITING]
    assert sorted(found("Nicht verrechnet")) == [FREE, DRAFT, WAITING]
    done(writer, apply(writer, FREE))
    assert sorted(found("Nicht verrechnet")) == [DRAFT, WAITING]


# --- handed in and decided ---


def test_an_advance_is_submitted_taken_back_and_submitted_again(writer, zoho):
    made = submit(writer, approver="Frieda")
    assert (made.request.path, made.request.params) == ("advancepayments/V2/submit", {"approver_id": "U4"})
    assert made.request.body is None and dict(made.preview)["Genehmigt von"] == "Frieda Freigabe"
    assert done(writer, made)["approver_name"] == "Frieda Freigabe"
    with pytest.raises(InputError, match="Der Vorschuss ist eingereicht"):
        submit(writer)
    recall = next(a for a in ADVANCES.actions if a.key == "recall")
    assert done(writer, status_plan(ADVANCES, recall, advance(writer, DRAFT), writer.company))["status"] == "recalled"
    made = submit(writer)
    assert made.request.params == {} and any("bestimmt Zoho" in n for n in made.notes)
    done(writer, made)
    assert [s.path.rpartition("/")[2] for s in zoho.writes()] == ["submit", "recall", "submit"]


def test_an_advance_of_a_colleague_is_approved_or_rejected(writer, zoho):
    made = advances.reject_plan(
        advance(writer, WAITING), {"comments": "Bitte aufteilen"}, writer.masters, writer.company
    )
    assert made.request.params == {"comments": "Bitte aufteilen"} and made.request.body is None
    assert done(writer, made)["status"] == "rejected"
    assert zoho.of("muster").mails[-1] == {
        "advance_id": WAITING,
        "action": "reject",
        "comments": "Bitte aufteilen",
    }
    made = advances.approve_plan(advance(writer, WAITING), writer.masters, writer.company)
    assert made.notes == ("Zoho benachrichtigt die Person, die den Vorschuss eingereicht hat.",)
    assert done(writer, made)["status"] == "approved"


def test_who_decides_about_an_advance_is_told(writer, zoho):
    stored(zoho, WAITING).update(approver_id="U4", approver_name="Frieda Freigabe", user_email="demo@terminal.example")
    made = advances.approve_plan(advance(writer, WAITING), writer.masters, writer.company)
    assert any("Vorgesehen ist Frieda Freigabe" in n for n in made.notes)
    assert any("Das ist ein eigener Vorschuss" in n for n in made.notes)
    assert book(writer, made).status == REFUSED


def test_what_cannot_be_decided(writer, zoho):
    with pytest.raises(InputError, match="Der Vorschuss ist Entwurf"):
        advances.approve_plan(advance(writer, DRAFT), writer.masters, writer.company)
    with pytest.raises(InputError, match="Grund"):
        advances.reject_plan(advance(writer, WAITING), {"comments": ""}, writer.masters, writer.company)
    with pytest.raises(InputError, match="Grund"):
        advances.reject_plan(advance(writer, WAITING), {"comments": "x" * 501}, writer.masters, writer.company)
    made = advances.reject_plan(advance(writer), {"comments": "Doch nicht"}, writer.masters, writer.company)
    assert any("kommt dadurch nicht zurück" in n for n in made.notes)
    done(writer, apply(writer, FREE))
    with pytest.raises(InputError, match="Zuerst vom Bericht lösen"):
        advances.reject_plan(advance(writer), {"comments": "Doch nicht"}, writer.masters, writer.company)


# --- the money comes back ---


def test_a_whole_advance_is_given_back(writer, zoho):
    made = give_back(writer, refund_reference_number="BAR-7")
    assert (made.request.path, made.request.form) == ("advancepayments/V1/void", False)
    assert made.request.body == {
        "date": "2026-06-12",
        "account_id": "A1003",
        "refund_notes": "Reise fällt aus",
        "refund_reference_number": "BAR-7",
    }
    assert dict(made.preview)["Zurück kommen"] == "30.000,00 TZS" and any("nicht zurücknehmen" in n for n in made.notes)
    record = done(writer, made)
    assert (record["status"], record["refund_date"]) == ("void", "2026-06-12")
    (row,) = [
        p
        for p in zoho.of("muster").postings()
        if p["transaction_type"] == "employee_advance_refund" and p["debit_amount"]
    ]
    assert (row["account_id"], row["debit_amount"]) == ("A1003", 30000.0)
    assert record["advance_status"] == "unreported" and owed(record)["advance_status"] is None
    assert dict(made.preview)["Zurückgezahlt am"] == "12.06.2026"
    still = Query(filter_index=next(i for i, (title, _) in enumerate(ADVANCES.filters) if title == "Nicht verrechnet"))
    assert FREE not in [r["advance_payment_id"] for r in load_page(writer, ADVANCES, still).rows]
    with pytest.raises(InputError, match="Der Vorschuss ist storniert"):
        give_back(writer)


def test_only_a_free_advance_is_given_back(writer):
    with pytest.raises(InputError, match="Zurückzahlen lässt sich nur ein genehmigter"):
        give_back(writer, DRAFT)
    with pytest.raises(InputError, match="Grund"):
        give_back(writer, refund_notes="")
    done(writer, apply(writer, FREE))
    with pytest.raises(InputError, match="Zuerst vom Bericht lösen"):
        give_back(writer)


def test_money_that_has_already_come_in_is_noticed(writer):
    values = {"date": "11.6.26", "from_account": "3010", "to_account": "1003", "currency": "TZS", "amount": "30000"}
    done(writer, plan(writer, "transfer", values))  # somebody has booked it in Books by hand
    review = writer.gate.review(give_back(writer))
    assert len(review.duplicates) == 1 and "DOPPELT" in review.word
    assert not writer.gate.review(give_back(writer, account="1001")).duplicates


# --- advance and report ---


def test_an_advance_is_set_off_and_only_the_rest_is_paid(writer, zoho):
    made = apply(writer, FREE)
    assert (made.request.path, made.request.form) == ("expensereports/R2/advance", True)
    assert json.loads(made.request.body["JSONString"]) == {
        "advances": [{"advance_payment_id": "V1", "amount": 30000.0}]
    }
    assert dict(made.preview)["Wird verrechnet"] == "30.000,00 TZS" and len(made.table) == 2
    assert any("Dokumentation der Schnittstelle beschreibt diesen Schritt nicht" in n for n in made.notes)
    record = done(writer, made)
    assert [r["advance_payment_id"] for r in record["advance_payments"]] == ["V1"] and record["advance_total"] == 30000
    assert advance(writer)["expense_reports"][0]["report_number"] == "ER-00002"
    assert writer.masters.choices("open_advances", {"_report": record}) == []
    zoho.of("muster").table("expense", "expensereports")["R2"]["status"] = "approved"
    record = report(writer, "R2")
    assert reports.to_pay(record) == 13500
    account = read_field(reports.REIMBURSE.fields[1], "1003", writer.masters)
    values = reports.reimburse_values(record, writer.masters) | {"account": account, "date": date(2026, 6, 10)}
    made = reports.reimburse_plan(record, values, writer.masters, writer.company)
    assert made.request.body["amount"] == 13500 and dict(made.preview)["Verrechneter Vorschuss"] == "30.000,00 TZS"
    assert done(writer, made)["status"] == "reimbursed"


def test_an_advance_that_covers_the_report_leaves_nothing_to_pay(writer, zoho):
    stored(zoho)["amount"] = 100000.0
    made = apply(writer, FREE)
    assert any("56.500,00 TZS mehr, als der Bericht noch erstattet" in n for n in made.notes)
    done(writer, made)
    zoho.of("muster").table("expense", "expensereports")["R2"]["status"] = "approved"
    record = report(writer, "R2")
    assert advances.advanced(record) == 43500
    with pytest.raises(InputError, match="Vorschuss deckt diesen Bericht"):
        reports.to_pay(record)
    assert record["amount_to_be_reimbursed"] == -56500  # Zoho's way to say that the person owes this
    shown = owed(record)
    assert shown["amount_to_be_reimbursed"] is None and shown["amount_to_be_refunded"] == 56500
    shown = owed(report(writer, "R3"))
    assert shown["amount_to_be_reimbursed"] == 63000 and shown["amount_to_be_refunded"] is None


def test_an_advance_comes_out_of_the_report_again(writer, zoho):
    another(zoho, notes="Zweiter")
    record = done(writer, apply(writer, FREE, "V4"))
    assert len(record["advance_payments"]) == 2
    made = advances.release_plan(record, advances.rows_in(record)[0], writer.company)
    assert (made.request.path, made.request.form) == ("expensereports/R2/removeadvancepayment", True)
    assert made.request.body == {"advance_payment_ids": "V1"}
    record = done(writer, made)
    assert [r["advance_payment_id"] for r in record["advance_payments"]] == ["V4"]
    assert advance(writer)["advance_status"] == "unreported"


def test_a_refusal_hidden_in_a_success_is_found(writer, zoho):
    made = apply(writer, FREE)
    stored(zoho)["status"] = "void"  # somebody was faster
    outcome = book(writer, made)
    assert outcome.status == UNCLEAR and "cannot be used" in outcome.message
    assert "nicht verrechnet" in " ".join(outcome.differences) or "nicht verrechnet" in outcome.check
    assert len(zoho.writes()) == 1


def test_a_lost_answer_is_looked_up_and_not_sent_again(writer, zoho):
    zoho.faults.append(Fault("lost", "POST", "expensereports/R2/advance"))
    outcome = book(writer, apply(writer, FREE))
    assert outcome.status == UNCLEAR and "stimmt überein" in outcome.check and len(zoho.writes()) == 1


def test_a_report_offers_only_what_fits_it(writer, zoho):
    another(zoho, "V4", currency_code="USD", currency_id="C-USD")
    another(zoho, "V5", user_id="U3", user_name="Max Muster")
    offered = writer.masters.choices("open_advances", {"_report": report(writer, "R2")})
    assert [c.id for c in offered] == ["V1"] and "VOR-1" in offered[0].label


def test_what_cannot_be_set_off(writer, zoho):
    record = report(writer, "R2")
    (free,) = writer.masters.choices("open_advances", {"_report": record})

    def refused(message, lines, into=record):
        with pytest.raises(InputError, match=message):
            advances.apply_plan(into, lines, writer.company)

    refused("Mindestens einen Vorschuss", [])
    refused("steht schon in Zeile 1", [{"advance": free}, {"advance": free}])
    refused("Der Bericht ist eingereicht", [{"advance": free}], report(writer, "R3"))
    free.data["currency_code"] = "USD"
    refused("Vorschuss in USD, Bericht in TZS", [{"advance": free}])
    free.data["status"] = "void"
    refused("nur ein genehmigter Vorschuss", [{"advance": free}])


def test_a_report_changed_by_somebody_else_stays(writer, zoho):
    made = apply(writer, FREE)
    zoho.of("muster").table("expense", "expensereports")["R2"]["last_modified_time"] = "2026-06-14T10:00:00+0300"
    with pytest.raises(GateError):
        book(writer, made)
    assert zoho.writes() == []


def test_the_demo_keeps_to_the_rules(zoho):
    books = zoho.of("muster")
    with pytest.raises(Refusal, match="cannot be edited"):
        books.change("expense", "advancepayments", FREE, {"amount": 5})
    with pytest.raises(Refusal, match="cannot be deleted"):
        books.delete("expense", "advancepayments", WAITING)
    with pytest.raises(Refusal, match="Invalid URL"):
        books.handle_step("advancepayments", stored(zoho), "close", {}, {}, False)


# --- on the screen ---


async def test_an_advance_is_entered_for_oneself_and_handed_in(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.5+")
    assert isinstance(ui.screen, FormScreen), ui.message()
    assert ui.screen.query_one("#f-employee", Input).value == "Demo Nutzer"
    ui.screen.query_one("#f-amount", Input).value = "70000"
    await ui.keys("f2")
    await confirm(ui)
    await ui.go("7.5")
    at(ui, "70.000,00")
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen)
    await ui.keys("f9")
    assert {"submit", "V"} & {key for key, _ in ui.screen.actions} == {"submit"}
    await choose(ui, "Einreichen")
    assert isinstance(ui.screen, StepScreen) and "70.000,00 TZS" in ui.shown("#facts")
    assert ui.screen.query_one("#f-approver", Input).value == "Frieda Freigabe"
    await ui.keys("f2")
    await confirm(ui)
    assert "eingereicht" in ui.shown("#head")
    assert [s.path.rpartition("/")[2] for s in june.writes()] == ["advancepayments", "submit"]


async def test_code_v_sets_an_advance_off_from_both_sides(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.2")
    at(ui, "ER-00003")
    await ui.keys("v", "enter")
    assert isinstance(ui.screen, ListScreen) and "nicht eingereicht" in ui.message()
    await ui.keys("space")
    at(ui, "ER-00002")
    await ui.keys("v", "enter")
    assert isinstance(ui.screen, StepScreen) and len(ui.rows("#lines")) == 1, ui.message()
    assert "Summe der Zeilen 30.000,00" in ui.shown("#sums")
    await ui.keys("f2")
    await confirm(ui)
    at(ui, "ER-00002")
    await ui.keys("f9")  # the list does not say that there is one, it is offered all the same
    await choose(ui, "Vorschuss lösen")
    await confirm(ui)
    await ui.keys("f12")
    await ui.go("7.5")
    at(ui, "VOR-2")
    await ui.keys("v", "enter")
    assert isinstance(ui.screen, ListScreen) and "nur genehmigte Vorschüsse" in ui.message()
    await ui.keys("space")
    at(ui, "VOR-1")
    await ui.keys("v", "enter")  # only one report fits, so nobody has to choose
    assert isinstance(ui.screen, PreviewScreen), ui.message()
    await confirm(ui, "muster doppelt")  # the same has been booked before, and taken back
    at(ui, "VOR-1")
    await ui.keys("enter")
    assert "im Bericht" in ui.shown("#head") and any("ER-00002" in cells for cells in ui.rows("#section-0"))
    await ui.keys("f9")
    assert "back" not in {key for key, _ in ui.screen.actions}
    await choose(ui, "Vom Bericht lösen")
    await confirm(ui, "muster doppelt")
    steps = ["advance", "removeadvancepayment", "advance", "removeadvancepayment"]
    assert [s.path.rpartition("/")[2] for s in june.writes()] == steps


async def test_an_advance_is_given_back_with_f9(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("7.5")
    at(ui, "VOR-1")
    await ui.keys("enter", "f9")
    await choose(ui, "Rückzahlung erfassen")
    assert isinstance(ui.screen, StepScreen), ui.message()
    ui.screen.query_one("#f-account", Input).value = "1003"
    ui.screen.query_one("#f-refund_notes", Input).value = "Reise fällt aus"
    await ui.keys("f2")
    await confirm(ui)
    assert "storniert" in ui.shown("#head") and len(june.writes()) == 1


async def test_a_report_without_a_fitting_advance_says_so(writing, june):  # noqa: F811
    ui = writing  # noqa: F811
    stored(june)["user_name"] = "Max Muster"
    await ui.go("7.2")
    at(ui, "ER-00002")
    await ui.keys("v", "enter")
    assert isinstance(ui.screen, ListScreen) and "Kein offener Vorschuss von Demo Nutzer in TZS" in ui.message()
