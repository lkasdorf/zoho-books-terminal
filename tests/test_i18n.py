"""Both languages: no text without an English one, and nothing but texts changes with the language."""

import ast
import dataclasses
import re
import string
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from textual.widgets import DataTable, Input, Label, OptionList, Static
from textual.widgets._footer import FooterKey

from test_ui import LISTS, Driver, cash, fetched
from test_writes import bill, book, record_of
from zohoterm import __main__ as cli
from zohoterm import (
    advances,
    assets,
    bank,
    cashflow,
    expense_reports,
    i18n,
    modules,
    projects,
    reports,
    statements,
    times,
    trips,
    values,
    work,
    writes,
)
from zohoterm.config import ConfigError, Settings, load_settings, save_language, save_settings, settings_file
from zohoterm.english import ENGLISH, MANY
from zohoterm.export import save
from zohoterm.forms import (
    CHARGES,
    FORMS,
    HOURS_NOTE,
    OFFSETS,
    ORDER_NOTE,
    REFUNDED_NOTE,
    REFUNDS,
    ROW_LABELS,
    SET_OFF_NOTE,
    SETTLED_NOTE,
    VOID_HOURS_NOTE,
    VOID_ORDER_NOTE,
    FormSpec,
    delete_plan,
    read_field,
)
from zohoterm.hours import WAYS
from zohoterm.mail import LETTERS
from zohoterm.modules import LISTS as MODULES_AND_LISTS
from zohoterm.modules import MENU, Column
from zohoterm.tables import Table
from zohoterm.ui import app as screens
from zohoterm.ui import bank as bank_screens
from zohoterm.ui import booking, lists, statement
from zohoterm.ui.app import CompanyScreen, MenuScreen, ZohoTerminal
from zohoterm.ui.booking import FormScreen, PreviewScreen
from zohoterm.ui.dialogs import TextView

SOURCE = Path(i18n.__file__).parent


# --- the texts ---


def declared() -> set[str]:
    """The texts in the descriptions of lists, forms and reports."""
    found, seen = set(), set()

    def walk(thing) -> None:
        if id(thing) in seen:
            return
        seen.add(id(thing))
        if dataclasses.is_dataclass(thing) and not isinstance(thing, type):
            for field in dataclasses.fields(thing):
                raw, text = vars(thing)[field.name], type(thing).__dict__.get(field.name)
                if not isinstance(text, i18n.Text):
                    walk(raw)
                elif isinstance(raw, str):
                    found.add(raw)
                else:
                    position = {i18n.firsts: 0, i18n.seconds: 1}.get(text.read)
                    found.update(raw if position is None else (pair[position] for pair in raw))
        elif isinstance(thing, dict):
            for value in thing.values():
                walk(value)
        elif isinstance(thing, (tuple, list)):
            for value in thing:
                walk(value)

    described = (MODULES_AND_LISTS, MENU, FORMS, OFFSETS, REFUNDS, bank.OUT, bank.IN, LETTERS, reports.REPORTS)
    described += (expense_reports.ADD, expense_reports.SUBMIT, expense_reports.REJECT, expense_reports.REIMBURSE)
    described += (expense_reports.CANCEL, trips.SUBMIT, trips.REJECT, trips.CANCEL)
    described += (advances.SUBMIT, advances.REJECT, advances.GIVE_BACK, advances.APPLY)
    described += (work.TASKS, projects.ONE_TASK, projects.PEOPLE, assets.WRITE_OFF, assets.SALE)
    tables = (screens.LogScreen, lists.SearchScreen, bank_screens.MatchScreen)
    tables += (statement.ImportScreen, statement.ReconciliationsScreen, statement.ReconcileScreen)
    for thing in (*described, *tables):
        walk(getattr(thing, "COLUMNS", thing))
    found.update(title for title, _ in MENU)
    for texts in (writes.LABELS, *values.WORDS.values(), booking.LOOKUPS, lists.CODES, CHARGES, WAYS, ROW_LABELS):
        found.update(texts.values())
    found.update(cashflow.MONTHS)
    found.update((*bank.COLUMNS, *statements.FIELDS.values(), *statements.STATES))
    found.update((*times.DAYS, times.NEW, times.CHANGED, times.DELETED, booking.HELD))
    found.update((booking.UNSURE, booking.UNSENT, SET_OFF_NOTE, SETTLED_NOTE, REFUNDED_NOTE, HOURS_NOTE, ORDER_NOTE))
    found.update((VOID_HOURS_NOTE, VOID_ORDER_NOTE))
    return found - {""}


def written() -> set[str]:
    """The texts in the code: arguments of t(), names of keys, titles of screens, words that are counted."""
    found = set()

    def constants(node) -> set[str]:
        return {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)}

    for path in SOURCE.rglob("*.py"):
        if "demo" in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", getattr(node.func, "attr", ""))
                if name == "t" and node.args and not isinstance(node.args[0], (ast.Call, ast.Subscript)):
                    found |= constants(node.args[0])
                elif name == "count":
                    found |= set().union(*(constants(a) for a in node.args[1:] if isinstance(a, ast.Constant)))
                elif name in ("Binding", "key") and len(node.args) > 2:
                    found |= constants(node.args[2])
                elif name in ("Column", "_c") and len(node.args) > 2:
                    found |= constants(node.args[1])
            elif isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "TITLE":
                found |= constants(node.value)
    return {text for text in found if any(ch.isalpha() for ch in text)}


def places(text: str) -> list[str]:
    return [
        f"{name}{spec}{conversion}" for _, name, spec, conversion in string.Formatter().parse(text) if name is not None
    ]


def test_every_text_has_an_english_one():
    assert sorted((declared() | written()) - set(ENGLISH)) == []


def test_both_texts_take_the_same_values():
    assert [text for text, english in ENGLISH.items() if places(text) != places(english)] == []


def test_no_german_is_left_in_the_english_texts():
    allowed = {"English"}  # names the other language in that language
    german = re.compile(r"[äöüßÄÖÜ]|\b(der|die|das|und|oder|nicht|ist|wird|bitte|kein\w*|für|mit|von|vom|bis|noch)\b")
    assert [
        e for text, e in ENGLISH.items() if text not in allowed and text != "Switch to English" and german.search(e)
    ] == []
    assert set(MANY) <= set(ENGLISH)


def test_the_language_does_not_depend_on_when_a_module_is_read():
    """The descriptions may be read after the language is set; they still have to follow a later change."""
    code = (
        "from zohoterm import i18n; i18n.use('en')\n"
        "from zohoterm.modules import MENU, LISTS; from zohoterm.forms import FORMS\n"
        "print(MENU[1][1][0].title, LISTS['bills'].single, FORMS['bill'].fields[0].label)\n"
        "i18n.use('de'); print(MENU[1][1][0].title, LISTS['bills'].single, FORMS['bill'].fields[0].label)\n"
    )
    out = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True, text=True, encoding="utf-8")
    assert out.stdout.splitlines() == ["Bills Bill Vendor", "Eingangsrechnungen Eingangsrechnung Lieferant"], out.stderr


def test_one_and_many():
    i18n.use("en")
    assert (i18n.t("Artikel"), i18n.many("Artikel"), i18n.many("Kunden")) == ("Item", "Items", "Customers")
    i18n.use("xx")
    assert i18n.language() == i18n.STANDARD == "en"


# --- how numbers and dates look ---


def test_english_formats(tmp_path):
    i18n.use("en")
    assert values.show_amount(Decimal("-1234567.5")) == "-1,234,567.50"
    assert values.show_date("2026-06-05T10:00") == "2026-06-05"
    assert (values.show("PARTIALLY_PAID", "status"), values.show(-1, "days")) == ("partially paid", "1 day ago")
    assert values.show("write_off", "status") == "written off"
    assert values.show("fixed_asset_sale", "booking") == "Sale"
    assert values.parse_date("-1", date(2026, 6, 15)) == values.parse_date("yesterday", date(2026, 6, 15))
    assert values.parse_date("05/06/2026") == date(2026, 6, 5)  # the day comes first in both languages
    with pytest.raises(values.InputError, match="can mean two things"):
        values.parse_number("1,234")
    table = Table(
        "Bills", (Column("a", "Datum", 10, "date"), Column("b", "Betrag", 10, "amount")), [["2026-06-05", 1.5]]
    )
    text = save(table, tmp_path, "muster", "csv").read_text(encoding="utf-8-sig").splitlines()
    assert text[0] == "Date,Amount" and "," in text[1] and "1.5" in text[1] and ";" not in text[1]


DAY = date(2028, 2, 15)  # in a leap year
SAME = {"t": DAY, "today": DAY, "heute": DAY, "g": date(2028, 2, 14), "+": date(2028, 2, 16), "-": date(2028, 2, 14)}
FIRST, LAST, NEW_YEAR, NEW_YEARS_EVE = date(2028, 2, 1), date(2028, 2, 29), date(2028, 1, 1), date(2028, 12, 31)


@pytest.mark.parametrize(
    "language, own, refused",
    [
        ("en", {"m": FIRST, "h": LAST, "y": NEW_YEAR, "r": NEW_YEARS_EVE, "H": LAST}, "ej"),
        ("de", {"m": FIRST, "e": LAST, "j": NEW_YEAR, "r": NEW_YEARS_EVE, "h": DAY}, "y"),
    ],
)
def test_letters_for_days(language, own, refused):
    i18n.use(language)
    for text, wanted in {**SAME, **own}.items():
        assert values.parse_date(text, DAY) == wanted, text
    for text in refused:  # it means another day in the other language
        with pytest.raises(values.InputError):
            values.parse_date(text, DAY)


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_forms_start_with_today(language):
    """What the code fills in must not depend on what a letter means in the language of the moment."""
    i18n.use(language)
    days = [f for form in FORMS.values() for f in (*form.fields, *form.lines) if f.kind == "date" and f.default]
    assert len(days) > 10 and {read_field(f, f.default, None) for f in days} == {date.today()}


# --- the setting ---


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_no_label_reaches_its_field(language):
    """A longer one is cut off, and one that just fits has no space before the value."""
    i18n.use(language)
    style = (Path(i18n.__file__).parent / "ui" / "terminal.tcss").read_text(encoding="utf-8")
    wide = int(re.search(r"\.label \{ width: (\d+);", style)[1])
    parts = (advances, assets, bank, expense_reports, projects, times, trips)
    more = [spec for part in parts for spec in vars(part).values() if isinstance(spec, FormSpec)]
    labels = [f.label + " *" * f.required for spec in (*FORMS.values(), *more) for f in (*spec.fields, *spec.lines)]
    assert assets.SALE in more and not [text for text in labels if len(text) >= wide]


def test_english_unless_somebody_chose_german(companies, capsys):
    save_settings(Settings(companies=companies))
    assert "sprache" not in settings_file().read_text(encoding="utf-8")
    assert cli.main(["release"]) == 0 and capsys.readouterr().out.count("locked") == 2
    save_language("de")
    assert cli.main(["release"]) == 0 and capsys.readouterr().out.count("gesperrt") == 2


def test_saving_the_language_changes_nothing_else(companies):
    save_settings(Settings(companies=companies, access={"muster": "lesen"}, language="de"))
    before = settings_file().read_text(encoding="utf-8")
    save_language("en")
    after = settings_file().read_text(encoding="utf-8")
    assert after == before.replace('sprache = "de"', 'sprache = "en"') != before
    assert load_settings().level("muster") == "lesen" and load_settings().level("beispiel") == "gesperrt"


def test_an_unknown_language_is_explained(companies):
    path = settings_file()
    path.write_text(path.read_text(encoding="utf-8").replace('"de"', '"fr"'), encoding="utf-8")
    with pytest.raises(ConfigError, match="en, de"):
        load_settings()


def test_the_release_takes_both_spellings(companies, monkeypatch):
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda prompt: "muster")
    for words, level in (
        (["release", "muster", "write"], "schreiben"),
        (["release", "muster", "locked"], "gesperrt"),
        (["freigabe", "muster", "read"], "lesen"),
    ):
        assert cli.main(words) == 0 and load_settings().level("muster") == level


# --- a booking is the same in both ---


def test_the_language_changes_neither_the_request_nor_the_log(writer, zoho):
    german = bill(writer)
    i18n.use("en")
    form = FORMS["bill"]
    assert form.title == "Bill"
    with pytest.raises(values.InputError):
        bill(writer)  # "brutto" is called "incl. tax" now
    i18n.use("de")
    plan = bill(writer)
    i18n.use("en")
    assert plan.digest == german.digest
    outcome = book(writer, plan)
    assert (outcome.status, outcome.check, outcome.differences) == ("gebucht", "read back, matches", [])
    assert [e["schritt"] for e in writer.gate.log.entries()] == ["gesendet", "ergebnis", "zurückgelesen"]
    assert zoho.writes()[0].body["is_inclusive_tax"] is True


def test_the_words_to_type_follow_the_language(writer):
    record = record_of(writer, "expenses", reference_number="Q-9001")

    def words():
        return writer.gate.review(delete_plan(modules.MODULES["expenses"], record, writer.company)).word

    assert words() == "MUSTER LÖSCHEN"
    i18n.use("en")
    assert words() == "MUSTER DELETE"


# --- the screens ---


@pytest.fixture
async def english(world, companies):
    i18n.use("en")
    app = ZohoTerminal(Settings(), world, "muster")
    async with app.run_test(size=(140, 40)) as pilot:
        driver = Driver(pilot)
        await driver.settle()
        yield driver


GERMAN = {text.strip() for text, e in ENGLISH.items() if text.strip() != e.strip()} - set(ENGLISH.values())
WORDS = re.compile(
    r"\b(der|die|das|und|oder|nicht|ist|sind|wird|bitte|keine?|mit|vom|bis|noch|heute|Zeilen?|Enter öffnet|zurück|"
    r"Auswahl|Vorschau|Summe|Offen|Lesemodus|Stand|Belege|markiert|Nummer|Suche)\b"
)


def left_over(screen) -> list[str]:
    """German words of ours on this screen. The invented records are German, so cells do not count."""
    labels = [str(w.content) for w in screen.query(Static).results(Static) if w.display]
    labels += [str(w.content) for w in screen.query(Label).results(Label)]
    labels += [w.description for w in screen.query(FooterKey).results(FooterKey)]
    labels += [w.placeholder for w in screen.query(Input).results(Input)]
    labels += [str(c.label) for w in screen.query(DataTable).results(DataTable) for c in w.columns.values()]
    parts = [part.strip(" :*") for text in labels for part in re.split(r"\n|\s{2,}", re.sub(r"\[/?[^\]]*\]", "", text))]
    return [part for part in parts if part in GERMAN or WORDS.search(part)]


@pytest.mark.parametrize("group", range(1, 8))
async def test_no_screen_shows_german(english, group):
    ui = english
    assert left_over(ui.screen) == []
    for number, what in [x for x in LISTS if x[0].startswith(f"{group}.")]:
        await ui.go(number)
        if what in ("report:account", "report:statement"):
            await ui.type("Hausbank", "enter")
        elif what in ("report:vendoraccount", "report:customeraccount"):
            assert left_over(ui.screen) == [], f"{number} choice"
            await ui.keys("enter")
        assert left_over(ui.screen) == [], number
        if what.startswith("list:"):
            await ui.keys("f7")
            assert left_over(ui.screen) == [], f"{number} search"
            await ui.keys("f12")
            if ui.rows():
                await ui.keys(*(["5"] if number == "3.1" else []), "enter", "f9")
                assert left_over(ui.screen) == [], f"{number} actions"
                await ui.keys("f12", "f10")
                assert left_over(ui.screen) == [], f"{number} receipts"
        await ui.keys("f3")
        assert isinstance(ui.screen, MenuScreen)


async def test_no_form_shows_german(english):
    ui = english
    for number in ("1.1+", "1.4+", "1.6+", "2.1+", "2.2+", "2.3+", "2.4+", "2.5+", "3.3", "4.1+", "7.1+", "7.2+"):
        await ui.go(number)
        assert isinstance(ui.screen, FormScreen) and left_over(ui.screen) == [], number
        await ui.keys("f2")
        assert left_over(ui.screen) == [], f"{number} incomplete"
        while not isinstance(ui.screen, MenuScreen):  # once more if something was typed
            await ui.keys("f12")


async def test_a_transfer_in_english(english, zoho):
    ui = english
    await ui.go("8.2")
    assert "WRITE" in ui.top()
    await ui.go("3.2 BAR")
    await ui.keys("3", "enter", "f2")
    assert isinstance(ui.screen, PreviewScreen) and left_over(ui.screen) == []
    await ui.type(ui.screen.review.word.lower(), "enter")
    assert "BOOKED" in ui.shown("#warnings") and "read back, matches" in ui.shown("#warnings")
    assert left_over(ui.screen) == [] and len(zoho.writes()) == 1
    while not isinstance(ui.screen, MenuScreen):
        await ui.keys("f12")
    await ui.go("8.3")
    assert "booked" in ui.rows()[0] and left_over(ui.screen) == []


async def test_the_timesheet_in_english(english, zoho):
    ui = english
    await ui.go("8.2")
    await ui.go("5.4 10.06.2026")
    assert "Timesheet week 24" in ui.top() and left_over(ui.screen) == []
    await ui.type("8.5", "f4")
    assert left_over(ui.screen) == []
    await ui.keys("f12", "f9")
    assert "Another week" in [text for _, text in ui.screen.actions] and left_over(ui.screen) == []
    await ui.keys("f12", "f6")
    assert left_over(ui.screen) == []
    await ui.keys("f12", "f2")
    assert left_over(ui.screen) == []
    await ui.type("muster", "enter")
    assert ui.rows("#plan-lines")[0][0] == "booked" and left_over(ui.screen) == [] and len(zoho.writes()) == 1
    await ui.keys("f12")
    assert "1 of 1 entries booked" in ui.message() and left_over(ui.screen) == []


async def test_the_actions_of_an_invoice_in_english(english):
    ui = english
    await ui.go("1.1")
    await ui.keys("f9")
    assert "Save PDF" in [text for _, text in ui.screen.actions] and left_over(ui.screen) == []


@pytest.mark.parametrize("way", ["f2", "8.6"])
async def test_the_switch_is_kept(english, companies, zoho, way):
    ui = english
    assert "Change" in await cash(ui)  # the chart loads on its own, on a slow machine after the menu
    asked = fetched(zoho)
    assert "1 Sales" in str(ui.screen.query(".group").first(Static).content)
    await (ui.keys("f2") if way == "f2" else ui.go("8.6"))
    assert i18n.language() == "de" and load_settings().language == "de"
    assert "1 Verkauf" in str(ui.screen.query(".group").first(Static).content) and "Hauptmenü" in ui.top()
    assert "Zurück" not in str(ui.app.screen_stack) and "Veränderung" in ui.shown("#cash")
    assert "English" in [w.description for w in ui.screen.query(FooterKey).results(FooterKey)]
    assert fetched(zoho) == asked  # the chart is painted again, not fetched again
    await ui.go("2.1")
    assert "Eingangsrechnungen" in ui.top() and "Lieferant" in [
        str(c.label) for c in ui.screen.query_one(DataTable).columns.values()
    ]
    await ui.keys("f3", "f2")
    assert i18n.language() == "en" and load_settings().language == "en" and left_over(ui.screen) == []


async def test_the_company_screen_switches_too(world, companies):
    i18n.use("en")
    async with ZohoTerminal(Settings(), world).run_test(size=(140, 40)) as pilot:
        ui = Driver(pilot)
        await ui.settle()
        assert isinstance(ui.screen, CompanyScreen) and left_over(ui.screen) == []
        await ui.keys("f2")
        options = ui.screen.query_one("#companies", OptionList)
        assert "schreiben" in str(options.get_option_at_index(0).prompt) and "Firma wählen" in ui.top()
        await ui.keys("1")
        assert isinstance(ui.screen, MenuScreen) and "Hauptmenü" in ui.top()
        await ui.keys("f2", "f12")
        assert isinstance(ui.screen, CompanyScreen) and "Choose a company" in ui.top()
        assert "write" in str(options.get_option_at_index(0).prompt) and left_over(ui.screen) == []


async def test_a_switch_that_cannot_be_saved_still_counts(english, monkeypatch):
    def broken(language):
        raise OSError("voll")

    monkeypatch.setattr(screens, "save_language", broken)
    await english.keys("f2")
    assert i18n.language() == "de" and "nur für diesen Lauf" in english.message()


async def test_help_in_both_languages(english):
    for word in ("Keys", "Tasten"):
        await english.keys("f1")
        assert isinstance(english.screen, TextView)
        assert any(word in str(w.content) for w in english.screen.query(Static).results(Static))
        await english.keys("f12", "f2")
