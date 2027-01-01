"""The chart of accounts: new accounts, changed ones, and those that are made inactive or deleted."""

import pytest
from textual.widgets import Input

from test_expense_reports import at, choose, confirm
from test_forms import CASES, book, plan
from test_projects import changed, done
from test_ui import ui, writing  # noqa: F401
from zohoterm.demo.server import Fault
from zohoterm.forms import delete_plan, form_for, load, status_plan
from zohoterm.modules import MODULES
from zohoterm.session import load_record
from zohoterm.ui.booking import FormScreen, PreviewScreen
from zohoterm.ui.dialogs import ChoiceDialog
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

CHART = MODULES["chartofaccounts"]
RENT = {"account_name": "2055_Lagermiete", "account_type": "aufwand"}


def account(session, number="A2050"):
    return load_record(session, CHART, {"account_id": number})


def step(session, name, number):
    action = next(a for a in CHART.actions if a.key == name)
    return status_plan(CHART, action, account(session, number), session.company)


def test_a_new_account(writer, zoho):
    typed = {**RENT, "account_code": "2055", "parent": "2050_Miete", "description": "Halle 3"}
    made = plan(writer, "account", typed)
    assert (made.request.method, made.request.path) == ("POST", "chartofaccounts")
    assert made.request.body == {
        "account_name": "2055_Lagermiete",
        "account_type": "expense",
        "account_code": "2055",
        "description": "Halle 3",
        "parent_account_id": "A2050",
    }
    shown = dict(made.preview)
    assert shown["Art"] == "Aufwand" and shown["Übergeordnet"] == "2050_Miete" and not made.notes
    record = done(writer, made).record
    assert record["is_active"] is True and record["account_id"] in zoho.of("muster").table("books", "chartofaccounts")
    writer.masters.reload()
    assert writer.masters.find("accounts", "2055").label == "2055_Lagermiete"


def test_only_what_the_balance_sheet_shows_has_a_currency(writer):
    bank = {"account_name": "1005_Eurobank", "account_type": "bank", "currency": "EUR"}
    made = plan(writer, "account", bank)
    assert made.request.body["currency_id"] == "C-EUR" and "parent_account_id" not in made.request.body
    done(writer, made)
    own = plan(writer, "account", {**bank, "account_name": "1006_Zweitbank", "currency": "TZS"})
    assert "currency_id" not in own.request.body and dict(own.preview)["Währung"] == "TZS"
    income = plan(writer, "account", {**bank, "account_name": "4020_Mieten", "account_type": "ertrag"})
    assert "currency_id" not in income.request.body and "Währung" not in dict(income.preview)


@pytest.mark.parametrize(
    "typed, problem",
    [
        ({"account_name": ""}, "Name fehlt"),
        ({"account_type": ""}, "Art fehlt"),
        ({"account_type": "bank"}, "Währung fehlt"),
        ({"account_type": "sonst"}, "Art: möglich sind "),
        ({"account_code": "1" * 51}, "Code: Zoho nimmt höchstens 50 Zeichen, das sind 1 zu viel"),
        ({"parent": "9999"}, "'9999' nicht gefunden"),
    ],
)
def test_what_an_account_needs(writer, typed, problem):
    with pytest.raises(InputError, match=problem):
        plan(writer, "account", {**RENT, **typed})


def test_accounts_of_the_same_kind_are_offered_as_parent(writer):
    offered = writer.masters.choices("parent_accounts", {"account_type": "equity"})
    assert [c.label for c in offered] == ["3500_Gezeichnetes Kapital"]
    made = plan(writer, "account", {**RENT, "parent": "3500"})  # typed all the same
    assert any("andere Art (Eigenkapital)" in note for note in made.notes)


def test_a_changed_account_keeps_what_the_form_does_not_show(writer, zoho):
    zoho.of("muster").table("books", "chartofaccounts")["A2050"].update(description="Büro", parent_account_id="A2010")
    made = changed(writer, CHART, account(writer), account_name="2050_Büromiete", description="")
    assert (made.request.method, made.request.path) == ("PUT", "chartofaccounts/A2050")
    assert made.request.body == {
        "can_show_in_ze": True,
        "account_name": "2050_Büromiete",
        "account_type": "expense",
        "account_code": "2050",
        "description": "",  # taken away and not just left out
        "parent_account_id": "A2010",
    }
    shown = dict(made.preview)
    assert shown["Name bisher"] == "2050_Miete" and shown["Beschreibung bisher"] == "Büro"
    done(writer, made)
    alone = changed(writer, CHART, account(writer), parent="")
    assert alone.request.body["parent_account_id"] == "" and done(writer, alone).record["description"] == ""


def test_the_currency_of_an_account_goes_back_with_it(writer):
    made = changed(writer, CHART, account(writer, "A1002"), account_name="1002_Dollarkonto")
    assert made.request.body["currency_id"] == "C-USD"
    done(writer, made)


def test_a_kind_that_is_not_known_here_stays(writer, zoho):
    row = zoho.of("muster").table("books", "chartofaccounts")["A3020"]
    row.update(account_type="output_tax", parent_account_id="A3010", currency_id="C-TZS")
    body = changed(writer, CHART, account(writer, "A3020"), account_name="3020_Umsatzsteuer").request.body
    assert (body["account_type"], body["parent_account_id"], body["currency_id"]) == ("output_tax", "A3010", "C-TZS")


def test_an_account_is_never_its_own_parent(writer):
    with pytest.raises(InputError, match="nicht sich selbst"):
        changed(writer, CHART, account(writer), parent="2050")


@pytest.mark.parametrize("number, word", [("A2050", "schon gebucht"), ("A1200", "hat Zoho selbst angelegt")])
def test_the_kind_of_an_account_in_use_stays(writer, zoho, number, word):
    made = changed(writer, CHART, account(writer, number), account_type="sonstiger aufwand", currency="TZS")
    assert any(word in note for note in made.notes)
    assert book(writer, made).status == REFUSED  # Zoho decides, the program only says so beforehand


def test_somebody_else_changed_the_account(writer, zoho):
    made = changed(writer, CHART, account(writer), account_name="Neu")
    zoho.of("muster").table("books", "chartofaccounts")["A2050"].update(
        account_name="Anders", last_modified_time="2026-06-15T10:00:00+0300"
    )
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, made)
    assert zoho.writes() == []


def test_the_same_name_or_code_twice_is_found(writer):
    for typed in ({**RENT, "account_name": "2095_Altes Konto"}, {**RENT, "account_code": "2095"}):
        review = writer.gate.review(plan(writer, "account", typed))
        assert review.duplicates == ["2095 2095_Altes Konto, Aufwand, stillgelegt"] and "DOPPELT" in review.word


def test_a_copy_of_an_account_has_neither_name_nor_code(writer):
    values, _ = load(form_for(CHART, account(writer), True), account(writer), writer.masters, copy=True)
    assert values["account_type"] == "expense" and not {"account_name", "account_code"} & set(values)


def test_an_account_is_made_inactive_and_active_again(writer, zoho):
    made = step(writer, "inactive", "A2050")
    assert made.request.path == "chartofaccounts/A2050/inactive" and made.action == "Konto: Stilllegen"
    assert any("Saldo von" in note for note in made.notes)
    assert done(writer, made).record["is_active"] is False
    writer.masters.reload()
    with pytest.raises(InputError, match="nicht gefunden"):
        writer.masters.find("accounts", "2050")
    assert done(writer, step(writer, "active", "A2050")).record["is_active"] is True
    assert [s.path for s in zoho.writes()] == ["chartofaccounts/A2050/inactive", "chartofaccounts/A2050/active"]


def test_only_the_step_that_fits_is_offered(writer):
    for number, name in (("A2050", "inactive"), ("A2095", "active")):
        assert [a.key for a in CHART.actions if a.fits(account(writer, number))] == [name]


def test_an_inactive_account_that_stays_active_is_noticed(writer, monkeypatch, zoho):
    monkeypatch.setattr(zoho.of("muster"), "set_status", lambda *_: None)
    outcome = book(writer, step(writer, "inactive", "A2050"))
    assert outcome.status == BOOKED and outcome.differences == ["Aktiv: nein erwartet, ja gefunden"]


def test_what_zoho_made_itself_stays(writer, zoho):
    made = step(writer, "inactive", "A1200")
    assert any("weder stilllegen noch löschen" in note for note in made.notes)
    outcome = book(writer, made)
    assert outcome.status == REFUSED and "Default accounts" in outcome.message
    assert any(
        "weder stilllegen noch löschen" in n for n in delete_plan(CHART, account(writer, "A1200"), writer.company).notes
    )


def test_only_an_account_without_bookings_can_go(writer, zoho):
    refused = book(writer, delete_plan(CHART, account(writer), writer.company))
    assert refused.status == REFUSED and "associated in any transaction" in refused.message
    fresh = done(writer, plan(writer, "account", RENT)).record_id
    made = delete_plan(CHART, account(writer, fresh), writer.company)
    assert any("Dann hilft Stilllegen" in note for note in made.notes)
    outcome = book(writer, made)
    assert outcome.gone and outcome.status == BOOKED and outcome.differences == []


def test_a_lost_answer_to_an_account_is_looked_up(writer, zoho):
    zoho.faults.append(Fault("lost", "POST", "chartofaccounts"))
    outcome = book(writer, plan(writer, "account", RENT))
    assert outcome.status == UNCLEAR and "in Zoho gefunden: 2055_Lagermiete, Aufwand" in outcome.check
    assert len(zoho.writes()) == 1


def test_the_case_of_test_forms_names_everything():
    assert set(CASES["account"][0]) == {
        "account_name",
        "account_type",
        "account_code",
        "parent",
        "currency",
        "description",
    }


# --- on the screen ---


async def test_an_account_is_entered_from_the_menu(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("4.2+")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == "account", ui.message()
    field = {f.spec.key: f for f in ui.screen.query(Input) if hasattr(f, "spec")}
    await ui.type("1030_Kaution", "tab")
    await ui.type("bank", "tab")
    assert field["currency"].parent.display and not field["parent"].parent.display
    field["account_type"].focus()
    await ui.type("aufwand", "tab")
    assert field["parent"].parent.display and not field["currency"].parent.display, ui.message()
    field["parent"].focus()
    await ui.keys("f4")
    assert isinstance(ui.screen, ChoiceDialog) and {c.data["account_type"] for c in ui.screen.choices} == {"expense"}
    await ui.type("Miete", "enter")
    assert field["parent"].value == "2050_Miete"
    await ui.keys("f2")
    await confirm(ui)
    (sent,) = zoho.writes()
    assert sent.body == {"account_name": "1030_Kaution", "account_type": "expense", "parent_account_id": "A2050"}


async def test_an_account_is_changed_and_made_inactive(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("4.2")
    at(ui, "2050_Miete")
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen)
    head = ui.shown("#head")
    assert "Aufwand" in head and "Saldo" in head and "Schon bebucht" in head, head
    await ui.keys("f2")
    ui.screen.query_one("#f-parent", Input).focus()
    await ui.type("2010", "f2")
    await confirm(ui)
    assert isinstance(ui.screen, RecordScreen) and "2010_Büromaterial" in ui.shown("#head")
    await ui.keys("f9")
    await choose(ui, "Stilllegen")
    assert isinstance(ui.screen, PreviewScreen) and "nicht mehr zur Auswahl" in ui.shown("#warnings")
    await confirm(ui)
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen)
    row = next(cells for cells in ui.rows() if "2050_Miete" in cells)
    assert row[-3:] == ["2010_Büromaterial", "TZS", "nein"], row
    at(ui, "2050_Miete")
    await ui.keys("f9")
    await choose(ui, "Aktivieren")
    await confirm(ui)
    assert [s.method for s in zoho.writes()] == ["PUT", "POST", "POST"]
