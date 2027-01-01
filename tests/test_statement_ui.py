"""The screens for the statement: from the file to Zoho, and from there to the reconciliation."""

from dataclasses import replace
from datetime import date, timedelta

import pytest
from textual.widgets import DataTable, Input, Select

from test_ui import Driver, ui, writing  # noqa: F401
from zohoterm.config import Settings
from zohoterm.ui.app import MenuScreen, ZohoTerminal
from zohoterm.ui.booking import PreviewScreen
from zohoterm.ui.dialogs import ChoiceDialog, FileDialog, MenuDialog
from zohoterm.ui.lists import ListScreen
from zohoterm.ui.statement import BalanceDialog, ColumnsDialog, ImportScreen, ReconcileScreen, ReconciliationsScreen

FILE = """\
Date;Money out;Money in;Payee;Description;Reference
10.06.2026;150.000,00;;;Barabhebung;ATM 118
11.06.2026;;75.000,00;Neue Kundin;Zahlung;TT 1
12.06.2026;1.250,00;;Hausbank;Gebühr;
Summe;151.250,00;75.000,00;;;
"""


@pytest.fixture
def file(tmp_path):
    path = tmp_path / "juni.csv"
    path.write_text(FILE, encoding="utf-8")
    return path


async def open_file(ui, path):  # noqa: F811
    await ui.go("3.7")
    assert isinstance(ui.screen, ChoiceDialog)
    await ui.type("1001", "enter")
    assert isinstance(ui.screen, FileDialog)
    ui.screen.query_one("#needle", Input).value = str(path)
    await ui.keys("enter")


async def action(ui, code):  # noqa: F811
    """The first account of 3.1 and one of its actions."""
    await ui.go("3.1")
    await ui.keys("f9")
    assert isinstance(ui.screen, MenuDialog)
    await ui.keys(str([key for key, _ in ui.screen.actions].index(code) + 1))


async def test_a_file_is_imported_from_the_menu(writing, zoho, file):  # noqa: F811
    ui = writing  # noqa: F811
    await open_file(ui, file)
    assert isinstance(ui.screen, ImportScreen) and "3 Bankumsätze, 10.06.2026 bis 12.06.2026" in ui.shown("#facts")
    assert "übergangen: 1 Zeile, zum Beispiel Summe" in ui.shown("#facts")
    # the one Zoho has already is not marked
    assert [row[0] for row in ui.rows()] == [" ", "X", "X"] and "offen, 10.06.2026" in ui.rows()[0]
    assert ui.message() == "1 davon hat Zoho schon"
    assert ui.shown("#sums") == "Markiert 2 von 3   Eingang 75.000,00   Ausgang 1.250,00"
    await ui.keys("s", "5")  # by what came in: the marks move along
    assert next(row for row in ui.rows() if "ATM 118" in row)[0] == " "
    await ui.keys("f8")
    assert all(row[0] == "X" for row in ui.rows())
    await ui.keys("f8")
    assert ui.shown("#sums").startswith("Markiert 0 von 3")
    await ui.keys("f2")
    assert isinstance(ui.screen, ImportScreen) and "kein Umsatz markiert" in ui.message()
    await ui.keys("f5", "f2")
    assert isinstance(ui.screen, PreviewScreen) and len(ui.screen.plan.request.body["transactions"]) == 2
    await ui.type("muster", "enter")
    assert "Bankumsätze stehen in Zoho: 2" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen)
    await open_file(ui, file)
    assert [row[0] for row in ui.rows()] == [" ", " ", " "] and ui.message() == "3 davon hat Zoho schon"
    assert len(zoho.writes()) == 1


async def test_the_columns_are_asked_for_if_the_titles_say_nothing(ui, tmp_path):  # noqa: F811
    path = tmp_path / "bank.csv"
    path.write_text("10.06.2026;Papier;5,00\n11.06.2026;Toner;6,00\n", encoding="utf-8")
    await open_file(ui, path)
    assert isinstance(ui.screen, ColumnsDialog) and "Welche Spalte enthält das Datum" in ui.shown("#worth")
    await ui.keys("f2")
    assert isinstance(ui.screen, ColumnsDialog)
    ui.screen.query_one("#c-date", Select).value = 0
    ui.screen.query_one("#c-amount", Select).value = 2
    ui.screen.query_one("#c-description", Select).value = 1
    await ui.settle()
    assert "2 Bankumsätze" in ui.shown("#worth") and "Eingang 11,00" in ui.shown("#worth")
    ui.screen.query_one("#turned").value = True
    await ui.settle()
    assert "Ausgang 11,00" in ui.shown("#worth")
    await ui.keys("f2")
    assert isinstance(ui.screen, ImportScreen) and [row[2] for row in ui.rows()] == ["Papier", "Toner"]
    await ui.keys("f7")
    assert ui.screen.query_one("#c-description", Select).value == 1
    await ui.keys("f12", "f12")
    assert isinstance(ui.screen, MenuScreen)


async def test_another_file_without_a_way_out(ui, file, tmp_path):  # noqa: F811
    await open_file(ui, file)
    other = tmp_path / "leer.csv"
    other.write_text("nichts\n", encoding="utf-8")
    await ui.keys("f4")
    assert isinstance(ui.screen, FileDialog)
    ui.screen.query_one("#needle", Input).value = str(other)
    await ui.keys("enter")
    assert isinstance(ui.screen, ImportScreen) and "stehen keine Umsätze" in ui.message()
    await ui.keys("f2")
    assert isinstance(ui.screen, ImportScreen)


async def test_the_last_statement_is_taken_back_from_the_account(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await action(ui, "unimport")
    assert isinstance(ui.screen, PreviewScreen) and "Kontoauszug zurücknehmen" in ui.top()
    await ui.type("muster löschen", "enter")
    assert "zurückgenommen" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, ListScreen) and zoho.writes()[0].method == "DELETE"


async def test_an_account_is_reconciled_from_the_menu(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("3.8")
    await ui.type("1001", "enter")
    assert isinstance(ui.screen, ReconciliationsScreen) and len(ui.rows()) == 1
    assert ui.shown("#sums").startswith("Nächster Zeitraum ab 01.05.2026   Anfangssaldo 35.154.500,00 TZS")
    await ui.keys("f6")
    assert isinstance(ui.screen, BalanceDialog) and ui.screen.query_one("#start", Input).disabled
    assert ui.screen.query_one("#end", Input).value == "31.05.2026"
    ui.screen.query_one("#end", Input).focus()
    await ui.type("-")
    assert "Saldo in Zoho am 30.05.2026" in ui.shown("#worth")
    await ui.type("+")
    assert "Saldo in Zoho am 31.05.2026: 35.028.250,00" in ui.shown("#worth")
    ui.screen.query_one("#closing", Input).focus()
    await ui.keys("enter")
    assert isinstance(ui.screen, BalanceDialog) and "Keine Zahl" in ui.shown(".hint")
    await ui.type("35028250", "enter")
    assert isinstance(ui.screen, ReconcileScreen) and "geht auf" in ui.shown("#sums") and "Vorschlag" in ui.message()
    assert [row[0] for row in ui.rows()] == ["X", "X"]
    await ui.keys("x", "f2")
    assert isinstance(ui.screen, ReconcileScreen) and "Es fehlen noch" in ui.message()
    assert "Differenz -100.000,00" in ui.shown("#sums")
    ui.screen.query_one("#table", DataTable).move_cursor(row=0)
    await ui.keys("x", "enter")
    assert isinstance(ui.screen, PreviewScreen)
    # everything is marked, so nothing stays open and the balance fits: only the line of 3.6 is left to tell
    warned = ui.shown("#warnings")
    assert "noch nicht verbuchte Bankumsätze: 1" in warned and "offen" not in warned and "Saldo" not in warned
    await ui.type("muster", "enter")
    assert "Abstimmung steht in Zoho" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, ReconciliationsScreen) and len(ui.rows()) == 2
    assert ui.rows()[0][:2] == ["01.05.2026", "31.05.2026"]
    await ui.keys("f8")
    await ui.type("muster löschen", "enter")
    assert "Abstimmung ist zurückgenommen" in ui.shown("#warnings")
    await ui.keys("f12")
    assert len(ui.rows()) == 1 and [s.method for s in zoho.writes()] == ["POST", "DELETE"]


async def test_the_period_can_be_changed(ui):  # noqa: F811
    await action(ui, "reconcile")
    await ui.keys("enter")
    await ui.type("35028250", "enter")
    assert len(ui.rows()) == 2
    await ui.keys("f7")
    assert ui.screen.query_one("#closing", Input).value == "35.028.250,00"
    ui.screen.query_one("#end", Input).value = "10.05.2026"
    ui.screen.query_one("#closing", Input).value = "1"
    await ui.keys("f2")
    assert isinstance(ui.screen, ReconcileScreen) and len(ui.rows()) == 1 and "geht noch nicht auf" in ui.message()
    assert "01.05.2026 bis 10.05.2026" in ui.shown("#facts")
    await ui.keys("f5")
    assert len(ui.rows()) == 1
    await ui.keys("f12", "f12")
    assert isinstance(ui.screen, ListScreen)


async def test_a_card_asks_for_what_is_owed(ui):  # noqa: F811
    await ui.go("3.8")
    await ui.type("1004", "enter")
    await ui.keys("f6")
    assert "der geschuldet wird" in ui.shown(".hint") and not ui.screen.query_one("#start", Input).disabled
    ui.screen.query_one("#end", Input).value = "32.05.2026"
    await ui.settle()
    assert "Kein gültiges Datum" in ui.shown("#worth")


@pytest.mark.parametrize("account, said", [("1004", "Die erste Buchung ist auf den"), ("1001", "bis heute abgestimmt")])
async def test_a_period_that_has_not_begun(ui, account, said):  # noqa: F811
    await ui.go("3.8")
    await ui.type(account, "enter")
    books, tomorrow = ui.screen.books, (date.today() + timedelta(1)).isoformat()
    done = [{**row, "end_date": date.today().isoformat()} for row in books.done]
    ui.screen.books = replace(books, done=done, rows=[{**row, "date": tomorrow} for row in books.rows])
    await ui.keys("f6")
    assert isinstance(ui.screen, ReconciliationsScreen) and said in ui.message()


async def test_the_screens_fit_into_a_small_window(world, file):
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(80, 24)) as pilot:
        ui = Driver(pilot)  # noqa: F811
        await ui.settle()
        await open_file(ui, file)
        await ui.keys("f7")
        box = ui.screen.query_one(".box")
        assert box.region.bottom <= 24 and ui.screen.query_one("#worth").region.bottom <= 24
