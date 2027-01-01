"""The exchange rates of a currency: new ones, changed ones and deleted ones."""

from datetime import date
from decimal import Decimal

import pytest
from textual.widgets import Input

from test_expense_reports import at, choose, confirm
from test_forms import book, fixed_day, plan  # noqa: F401, the day of the invented books
from test_ui import ui, writing  # noqa: F401
from zohoterm import rates
from zohoterm.demo.server import Fault
from zohoterm.modules import MODULES
from zohoterm.rates import exact, rate_plan, rate_undo_plan, rate_values, rates_of, with_rates
from zohoterm.session import Query, load_page, load_record
from zohoterm.ui.booking import PreviewScreen
from zohoterm.ui.dialogs import ChoiceDialog
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.ui.rates import RateScreen
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

CURRENCIES = MODULES["currencies"]
BELOW = "settings/currencies/C-USD/exchangerates"


@pytest.fixture(autouse=True)
def june_of_rates(monkeypatch):
    class Day(date):
        @classmethod
        def today(cls):
            return cls(2026, 6, 15)

    monkeypatch.setattr(rates, "date", Day)


def currency(session, number="C-USD"):
    return with_rates(session.client, load_record(session, CURRENCIES, {"currency_id": number}))


def new(session, day, rate, old=None, number="C-USD"):
    values = {"effective_date": date.fromisoformat(day), "rate": Decimal(rate)}
    return rate_plan(currency(session, number), values, "TZS", session.company, old)


def usd(session):
    rows = load_page(session, CURRENCIES, Query()).rows
    return next((r["exchange_rate"], r["effective_date"]) for r in rows if r["currency_code"] == "USD")


def test_a_currency_with_its_rates(writer):
    found = currency(writer)
    assert [(r["effective_date"], r["rate"]) for r in found["rates"]] == [
        ("2026-05-16", 2500.0),
        ("2026-04-15", 2462.5),
        ("2026-03-15", 2425.0),
    ]
    assert (found["exchange_rate"], found["effective_date"]) == (2500.0, "2026-05-16") == usd(writer)


def test_a_new_rate(writer, zoho):
    made = new(writer, "2026-06-15", "2580.5")
    assert (made.request.method, made.request.path) == ("POST", BELOW)
    assert made.request.body == {"effective_date": "2026-06-15", "rate": 2580.5}
    assert dict(made.preview) == {
        "Währung": "USD US Dollar",
        "Gültig ab": "15.06.2026",
        "Kurs": "1 USD = 2.580,50 TZS",
        "Kurs davor": "1 USD = 2.500,00 TZS ab 16.05.2026",
    }
    assert any("behalten ihren Kurs" in note for note in made.notes) and not any("Achtung" in n for n in made.notes)
    outcome = book(writer, made)
    assert (outcome.status, outcome.differences) == (BOOKED, []) and "stimmt überein" in outcome.check
    assert usd(writer) == (2580.5, "2026-06-15") and len(zoho.writes()) == 1


def test_an_invoice_takes_the_new_rate(writer):
    book(writer, new(writer, "2026-06-15", "2600"))
    writer.masters.reload()
    made = plan(writer, "invoice", {"customer": "Nordlicht", "date": "15.6.26"}, [{"description": "x", "rate": "1"}])
    assert made.request.body["exchange_rate"] == 2600


@pytest.mark.parametrize("rate", ["0.0004", "3000", "2200"])
def test_a_rate_far_from_the_one_before_gets_a_word(writer, rate):
    notes = new(writer, "2026-06-15", rate).notes
    assert "weit neben dem davor (2.500,00)" in notes[0] and "was 1 USD in TZS kostet" in notes[0]


def test_a_rate_in_the_past_says_how_long_it_counts(writer):
    made = new(writer, "2026-04-20", "2470")
    assert any("bis am 16.05.2026 der nächste beginnt" in note for note in made.notes)
    assert dict(made.preview)["Kurs davor"].endswith("2.462,50 TZS ab 15.04.2026")
    assert book(writer, made).status == BOOKED and usd(writer) == (2500.0, "2026-05-16")


@pytest.mark.parametrize(
    "day, rate, problem",
    [
        ("2026-06-15", "0", "Kurs muss größer als 0 sein"),
        ("2026-06-15", "-5", "Kurs muss größer als 0 sein"),
        ("2026-05-16", "2510", r"Für den 16.05.2026 steht schon der Kurs 2.500,00. Ändern geht mit F9"),
    ],
)
def test_what_a_rate_needs(writer, day, rate, problem):
    with pytest.raises(InputError, match=problem):
        new(writer, day, rate)


def test_the_base_currency_has_no_rate(writer, zoho):
    assert currency(writer, "C-TZS")["rates"] == []
    assert not any("exchangerates" in s.path for s in zoho.seen)
    with pytest.raises(InputError, match="TZS ist die Basiswährung"):
        new(writer, "2026-06-15", "1", number="C-TZS")


def test_a_small_rate_keeps_its_decimals(writer):
    typed = Decimal(1) / Decimal(2590)
    made = new(writer, "2026-06-15", str(typed))
    assert made.request.body["rate"] == 0.0003861003861 and "0,0003861003861" in dict(made.preview)["Kurs"]
    assert (exact(2500), exact("0.5"), exact(1234.56789)) == ("2.500,00", "0,50", "1.234,56789")


def test_a_changed_rate(writer, zoho):
    old = currency(writer)["rates"][0]
    made = new(writer, "2026-05-16", "2510", old)
    assert (made.request.method, made.request.path) == ("PUT", f"{BELOW}/{old['exchange_rate_id']}")
    shown = dict(made.preview)
    assert made.action == "Kurs ändern" and shown["Kurs bisher"] == "2.500,00" and "Gültig ab bisher" not in shown
    outcome = book(writer, made)
    assert (outcome.status, outcome.differences) == (BOOKED, []) and usd(writer) == (2510.0, "2026-05-16")
    with pytest.raises(InputError, match="Für den 15.04.2026 steht schon"):
        new(writer, "2026-04-15", "2510", currency(writer)["rates"][0])


def test_a_deleted_rate(writer, zoho):
    found = currency(writer)
    made = rate_undo_plan(found, found["rates"][0], "TZS", writer.company)
    assert dict(made.preview)["Danach gilt wieder"] == "1 USD = 2.462,50 TZS ab 15.04.2026"
    assert writer.gate.review(made).word == "MUSTER LÖSCHEN"
    outcome = book(writer, made)
    assert outcome.status == BOOKED and "nicht mehr vorhanden" in outcome.check and usd(writer)[0] == 2462.5
    last = rate_undo_plan(found, found["rates"][2], "TZS", writer.company)
    assert any("Davor gibt es keinen Kurs für USD" in note for note in last.notes)


def test_the_last_rate_can_go_and_a_first_one_come(writer, zoho):
    """Without any rate Zoho says that the list does not exist."""
    del zoho.of("muster").rates["C-USD"][1:]
    found = currency(writer)
    outcome = book(writer, rate_undo_plan(found, found["rates"][0], "TZS", writer.company))
    assert outcome.status == BOOKED and "nicht mehr vorhanden" in outcome.check
    assert currency(writer)["rates"] == [] and rates.about(currency(writer), "TZS") == "USD US Dollar, noch ohne Kurs"
    outcome = book(writer, new(writer, "2026-06-15", "2600"))
    assert outcome.status == BOOKED and "stimmt überein" in outcome.check and usd(writer) == (2600.0, "2026-06-15")


def test_somebody_else_was_faster(writer, zoho):
    books = zoho.of("muster")
    table, old = books.table("books", "settings/currencies")["C-USD"], currency(writer)["rates"][0]
    added, edited = new(writer, "2026-06-15", "2580"), new(writer, "2026-05-16", "2510", old)
    gone = rate_undo_plan(currency(writer), old, "TZS", writer.company)
    books.exchange_rate(table, {"effective_date": "2026-06-15", "rate": 2590})
    with pytest.raises(GateError, match="Für den 15.06.2026 steht in Zoho inzwischen ein Kurs"):
        book(writer, added)
    books.exchange_rate(table, {"effective_date": "2026-05-16", "rate": 2505}, books.rates["C-USD"][2])
    for made in (edited, gone):
        with pytest.raises(GateError, match="Der Kurs wurde in Zoho inzwischen geändert"):
            book(writer, made)
    assert zoho.writes() == []


def test_a_rate_that_zoho_stores_differently_is_noticed(writer, zoho, monkeypatch):
    books = zoho.of("muster")
    store = books.exchange_rate
    monkeypatch.setattr(books, "exchange_rate", lambda c, body, old=None: store(c, {**body, "rate": 2500}, old))
    outcome = book(writer, new(writer, "2026-06-15", "2580"))
    assert outcome.differences == ["Kurs: 2.580,00 erwartet, 2.500,00 gefunden"]


def test_a_rate_that_zoho_ignores_is_noticed(writer, zoho, monkeypatch):
    writer.client.pause = 0
    monkeypatch.setattr(zoho.of("muster"), "exchange_rate", lambda *_: None)
    outcome = book(writer, new(writer, "2026-06-15", "2580"))
    assert outcome.status == BOOKED and outcome.differences == ["In Zoho steht für den 15.06.2026 kein Kurs"]


def test_a_lost_answer_to_a_rate_is_looked_up(writer, zoho):
    zoho.faults.append(Fault("lost", "POST", "exchangerates"))
    outcome = book(writer, new(writer, "2026-06-15", "2580"))
    assert outcome.status == UNCLEAR and "stimmt überein" in outcome.check and len(zoho.writes()) == 1


def test_a_refusal_is_told(writer, zoho):
    zoho.faults.append(Fault("http_429", "POST", "exchangerates"))
    assert book(writer, new(writer, "2026-06-15", "2580")).status == REFUSED and len(rates_of_usd(writer)) == 3


def rates_of_usd(session):
    return rates_of(session.client, {"currency_id": "C-USD"})


def test_the_form_gets_the_values_of_a_rate(writer):
    assert rate_values(currency(writer)["rates"][0]) == {"effective_date": date(2026, 5, 16), "rate": Decimal("2500.0")}


@pytest.fixture
def fetched(writer, zoho):
    """A company that lets Zoho fetch the rates. Its list of currencies says 0, or a rate entered all the same."""
    books = zoho.of("muster")
    books.fetched, books.entered = {"C-USD": 2590.5, "C-EUR": 2800.25}, {"C-EUR"}
    writer.masters.reload("currencies")
    return zoho


def asked(zoho):
    return sum("exchangerates" in s.path for s in zoho.seen)


def test_the_list_names_the_rates_that_zoho_fetches(writer, fetched):
    rows = {r["currency_code"]: r["exchange_rate"] for r in load_page(writer, CURRENCIES, Query()).rows}
    assert (rows["USD"], rows["EUR"], rows["TZS"]) == (2590.5, 2800.25, None)


def test_a_form_takes_the_rate_that_zoho_fetches(writer, fetched):
    found = {c.label: c.data["exchange_rate"] for c in writer.masters.choices("currencies")}
    assert found["USD"] == 2590.5 and asked(fetched) == 2
    writer.masters.reload()
    assert writer.masters.find("currencies", "EUR").data["exchange_rate"] == 2800.25 and asked(fetched) == 2
    writer.masters.reload("currencies")
    assert writer.masters.choices("currencies") and asked(fetched) == 4


def test_without_an_answer_the_form_asks_for_the_rate(writer, fetched):
    fetched.faults.append(Fault("http_500", "GET", "exchangerates", times=20))
    writer.client.pause = 0
    assert [c.data.get("exchange_rate") for c in writer.masters.choices("currencies")] == [None, None, None]


def test_a_rate_that_zoho_fetches_has_no_day(writer, fetched):
    found = currency(writer)
    assert rates.about(found, "TZS") == "USD US Dollar, 1 USD = 2.590,50 TZS, von Zoho geholt"
    assert found["exchange_rate"] == 2590.5


@pytest.mark.parametrize("told", [True, None])
def test_where_zoho_fetches_the_rates_nobody_enters_one(writer, fetched, told):
    """Zoho would take it, but it lists it nowhere, so nobody could get rid of it again."""
    found = {**currency(writer), "auto_exchange_rate_enabled": told}
    with pytest.raises(InputError, match="Die Kurse für USD holt Zoho selbst"):
        rate_plan(found, {"effective_date": date(2026, 6, 15), "rate": Decimal(2580)}, "TZS", writer.company)


def test_the_setting_is_asked_once(writer, zoho):
    writer.masters.choices("currencies")
    writer.masters.reload()
    writer.masters.choices("currencies")
    assert sum(s.path.startswith("settings/currencies/") for s in zoho.seen) == 1 and asked(zoho) == 0


# --- on the screen ---


@pytest.mark.parametrize("way", ["Neuer Kurs", "Kurs ändern", "Kurs löschen"])
async def test_a_rate_that_zoho_fetches_cannot_be_changed(writing, zoho, way):  # noqa: F811
    ui = writing  # noqa: F811
    zoho.of("muster").fetched = {"C-USD": 2590.5, "C-EUR": 2800.25}
    await ui.go("4.5")
    at(ui, "2.590,50")
    await ui.keys("f9")
    await choose(ui, way)
    assert isinstance(ui.screen, ListScreen) and "Die Kurse für USD holt Zoho selbst" in ui.message()


async def test_rates_from_the_list_and_the_currency(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("4.5")
    at(ui, "TZS")
    await ui.keys("f6")
    assert isinstance(ui.screen, ListScreen) and "TZS ist die Basiswährung" in ui.message()
    at(ui, "USD")
    await ui.keys("f6")
    assert isinstance(ui.screen, RateScreen), ui.message()
    assert ui.shown("#facts") == "USD US Dollar, 1 USD = 2.500,00 TZS ab 16.05.2026"
    ui.screen.query_one("#f-effective_date", Input).focus()
    await ui.type("15.6.26", "tab")
    await ui.type("2580", "f2")
    await confirm(ui)
    assert isinstance(ui.screen, ListScreen)
    row = ui.rows()[ui.screen.query_one("#table").cursor_row]
    assert "USD" in row and "2.580,00" in row and "15.06.2026" in row
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and "Neuer Kurs" in str(ui.screen.active_bindings)
    assert ui.rows("#section-0")[0] == ["15.06.2026", "2.580,00"] and "2.580,00" in ui.shown("#head")
    await ui.keys("f9")
    await choose(ui, "Kurs ändern")
    assert isinstance(ui.screen, ChoiceDialog)
    await ui.type("15.06.2026", "enter")
    ui.screen.query_one("#f-rate", Input).focus()
    await ui.type("2585", "f2")
    await confirm(ui)
    assert isinstance(ui.screen, RecordScreen) and "2.585,00" in ui.shown("#head")
    await ui.keys("f9")
    await choose(ui, "Kurs löschen")
    await ui.type("15.06.2026", "enter")
    assert isinstance(ui.screen, PreviewScreen) and "Danach gilt wieder" in ui.shown("#fields-view")
    await ui.type("muster löschen", "enter")
    assert "in Zoho nicht mehr vorhanden" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, RecordScreen) and ui.rows("#section-0")[0] == ["16.05.2026", "2.500,00"]
    assert "2.500,00" in ui.shown("#head") and "2.585,00" not in ui.shown("#head")


async def test_a_rate_straight_from_the_menu(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("4.5+")
    assert isinstance(ui.screen, ChoiceDialog) and [c.label for c in ui.screen.choices] == ["USD US Dollar", "EUR Euro"]
    await ui.type("EUR", "enter")
    assert isinstance(ui.screen, RateScreen) and "EUR: neuer Kurs" in str(ui.screen.headline())
    ui.screen.query_one("#f-rate", Input).focus()
    await ui.type("2800", "f2")
    await confirm(ui)
    (sent,) = zoho.writes()
    assert sent.path == "settings/currencies/C-EUR/exchangerates" and sent.body["rate"] == 2800


async def test_a_currency_without_a_rate(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    zoho.of("muster").rates["C-EUR"].clear()
    await ui.go("4.5")
    at(ui, "EUR")
    await ui.keys("f9")
    await choose(ui, "Kurs löschen")
    assert isinstance(ui.screen, ListScreen) and "EUR Euro, noch ohne Kurs" in ui.message()
