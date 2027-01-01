import csv
from datetime import date, timedelta

import pytest
from openpyxl import load_workbook

from zohoterm.api import ApiError
from zohoterm.export import free_path, save, to_csv, to_xlsx
from zohoterm.modules import MODULES, Column
from zohoterm.reports import REPORTS, periods, run
from zohoterm.session import Query, load_page
from zohoterm.tables import Table, from_records
from zohoterm.values import show, show_amount

START, END = date(2026, 1, 1), date(2026, 5, 31)
VENDOR, CUSTOMER = ("K013", "Hafenblick Immobilien"), ("K002", "Kilima Handels Ltd")


@pytest.fixture(autouse=True)
def all_booked(zoho):
    """Nothing waits at the bank, or every statement would begin with a warning about it."""
    kept = dict(zoho.of("muster").lines)
    zoho.of("muster").lines.clear()
    return kept


@pytest.mark.parametrize("key", REPORTS)
def test_every_report_has_rows(muster, key):
    who = {"vendoraccount": VENDOR, "customeraccount": CUSTOMER, "payer": CUSTOMER}
    table = run(muster.client, key, START, END, *who.get(key, ("A1001", "1001_Hausbank")))
    assert table.rows and not table.notes and "31.05.2026" in table.subtitle
    assert all(len(row) == len(table.columns) for row in table.rows)


def test_sections_and_sums(muster):
    table = run(muster.client, "profitandloss", START, END)
    names = [row[0] for row in table.rows]
    assert names[0] == "Erlöse" and names[-1] == "Ergebnis" and table.levels[0] == 0 and table.levels[1] == 1
    income, cost, result = (table.rows[names.index(n)][2] for n in ("Summe Erlöse", "Summe Aufwand", "Ergebnis"))
    assert income - cost == result


def test_profit_and_loss_by_month(muster, zoho):
    zoho.seen.clear()
    table = run(muster.client, "profitbymonth", date(2025, 12, 10), END)
    asked = {(s.params["from_date"], s.params["to_date"]) for s in zoho.seen}
    assert len(zoho.seen) == 7 and {("2025-12-10", "2026-05-31"), ("2025-12-10", "2025-12-31")} < asked
    assert ("2026-02-01", "2026-02-28") in asked
    titles = [c.title for c in table.columns]
    assert titles == ["Bezeichnung", "Code", "Dez 25", "Jan 26", "Feb 26", "Mär 26", "Apr 26", "Mai 26", "Gesamt"]
    assert not table.notes and "stimmt" in table.checked

    whole = run(muster.client, "profitandloss", date(2025, 12, 10), END)
    assert [(r[0], r[1], r[-1]) for r in table.rows] == [tuple(r) for r in whole.rows] and table.levels == whole.levels
    for place, month in enumerate(("2026-04", "2026-05"), 6):
        first, last = date.fromisoformat(month + "-01"), date.fromisoformat(month + ("-30" if place == 6 else "-31"))
        alone = {r[0]: r[2] for r in run(muster.client, "profitandloss", first, last).rows}
        assert {r[0]: r[place] for r in table.rows if r[place] is not None} == {k: v for k, v in alone.items() if v}


def tree(*accounts, total=0):
    """A report as Zoho sends it, with one section."""
    rows = [{"name": n, "account_id": n, "account_code": n[:1], "total": v} for n, v in accounts]
    return {"profit_and_loss": [{"name": "Kosten", "total": total, "account_transactions": rows}]}


def by_month(client, monkeypatch, answers, start=date(2026, 1, 1), end=date(2026, 2, 28)):
    def get(path, params):
        span = params["from_date"], params["to_date"]
        month = "whole" if span == (start.isoformat(), end.isoformat()) else span[0][:7]
        return {**answers[month], "page_context": {"from_date": span[0], "to_date": span[1]}}

    monkeypatch.setattr(client, "get", get)
    return run(client, "profitbymonth", start, end)


def test_accounts_missing_in_a_month_keep_their_place(muster, monkeypatch):
    """Zoho leaves out what has no booking. Also an account that comes to nothing over the whole period is shown."""
    answers = {
        "whole": tree(("A", 5), ("C", 7), total=12),
        "2026-01": tree(("A", 5), ("B", 3), total=8),
        "2026-02": tree(("B", -3), ("C", 7), total=4),
    }
    table = by_month(muster.client, monkeypatch, answers)
    assert [[r[0], *r[2:]] for r in table.rows] == [
        ["Kosten", None, None, None],
        ["A", 5, None, 5],
        ["B", 3, -3, None],
        ["C", None, 7, 7],
        ["Summe Kosten", 8, 4, 12],
    ]
    assert not table.notes


def test_months_that_do_not_add_up_are_announced(muster, monkeypatch):
    answers = {"whole": tree(("A", 5)), "2026-01": tree(("A", 5)), "2026-02": tree(("A", 1))}
    assert "zum Beispiel bei A" in by_month(muster.client, monkeypatch, answers).notes[0]


def test_too_many_months_are_refused_before_asking(muster, zoho):
    zoho.seen.clear()
    with pytest.raises(ApiError, match="25 Monate"):
        run(muster.client, "profitbymonth", date(2024, 5, 1), END)
    assert not zoho.seen


def test_whole_amounts_are_only_shown_rounded(tmp_path):
    table = Table("T", (Column("a", "A", 9, "whole"),), [[1234.5], [-0.4], [None]])
    assert table.text() == [["1.235"], ["0"], [""]]
    assert load_workbook(to_xlsx(table, tmp_path / "t.xlsx")).active["A4"].value == 1234.5
    assert "1234,5" in to_csv(table, tmp_path / "t.csv").read_text("utf-8-sig")


def test_balance_adds_up(muster):
    rows = {row[0]: row[2] for row in run(muster.client, "balancesheet", START, END).rows if row[2] is not None}
    assert rows["Summe Vermögen"] == rows["Summe Schulden und Eigenkapital"]


def test_the_trial_balance_shows_closing_balances(muster):
    """Whatever the start: each account has the balance it has in the balance sheet."""
    table = run(muster.client, "trialbalance", date(2026, 5, 1), END)
    assert table.rows == run(muster.client, "trialbalance", START, END).rows and "Stand 31.05.2026" in table.subtitle
    assert (table.rows[0][0], table.rows[-1][0]) == ("Total", "Summe")  # Zoho calls the root "Total", without a label
    sheet = {r[0]: r[2] for r in run(muster.client, "balancesheet", START, END).rows if r[1]}
    listed = {r[0]: abs((r[2] or 0) - (r[3] or 0)) for r in table.rows if r[1]}
    assert len(sheet) > 5 and all(listed[name] == abs(total) for name, total in sheet.items())


def test_the_trial_balance_can_show_the_accounts_without_a_balance(muster, zoho):
    chart = zoho.of("muster").table("books", "chartofaccounts")
    asleep = next(a for a in chart.values() if a["account_type"] == "expense" and a["account_code"])
    first, whole = date(2026, 1, 1), lambda end: run(muster.client, "trialbalance", end, end, whole=True)
    plain, full = run(muster.client, "trialbalance", first, first), whole(first)
    here, there = ({r[0] for r in table.rows if r[1]} for table in (plain, full))
    assert here < there == {a["account_name"] for a in chart.values() if a.get("is_active", True)}
    assert full.rows[-1] == plain.rows[-1] and f"ohne Saldo: {len(there - here)}" in full.checked
    empty = [r for r in full.rows if r[0] in there - here]
    assert all(r[2:] == [0, 0] for r in empty)

    # each in its section, in the order of the codes, and there they can be sorted
    names = [r[0] for r in full.rows]
    places = [names.index(s) for s in ("Assets", "Liabilities", "Equities", "Income", "Expense")]
    assert places == sorted(places) and "Ohne Saldo" not in names
    for place, end in zip(places, [*places[1:], len(names) - 1], strict=True):
        codes = [r[1] for r in full.rows[place + 1 : end]]
        assert codes == sorted(codes) and len(set(full.groups[place + 1 : end])) == 1 and not full.groups[place]

    asleep["is_active"] = False
    left = {r[0] for r in whole(first).rows}
    assert (asleep["account_name"] in left) == (asleep["account_name"] in here)


def test_an_account_of_an_unknown_kind_gets_a_section_of_its_own(muster, zoho):
    chart = zoho.of("muster").table("books", "chartofaccounts")
    chart["new"] = {"account_id": "new", "account_name": "Neu", "account_code": "9999", "account_type": "something"}
    rows = run(muster.client, "trialbalance", START, END, whole=True).rows
    assert [r[0] for r in rows[-3:]] == ["Ohne Saldo", "Neu", "Summe"]


def test_a_trial_balance_of_another_day_is_refused(muster, monkeypatch):
    """Zoho does not name the day here, so only the balance sheet can tell."""
    get = muster.client.get

    def other_day(path, params):
        return get(path, {**params, "to_date": "2026-04-30"} if path.endswith("trialbalance") else params)

    monkeypatch.setattr(muster.client, "get", other_day)
    with pytest.raises(ApiError, match="nicht zur Bilanz passt"):
        run(muster.client, "trialbalance", START, END)
    monkeypatch.setattr(
        muster.client, "get", lambda path, params: {} if path.endswith("trialbalance") else get(path, params)
    )
    assert any("nicht mit der Bilanz" in n for n in run(muster.client, "trialbalance", START, END).notes)


def test_another_period_is_refused(muster, monkeypatch):
    """The real Zoho answers with this month if it does not like the filter."""
    get = muster.client.get
    monkeypatch.setattr(muster.client, "get", lambda path, params: get(path, {**params, "filter_by": "Falsch"}))
    for key in ("profitandloss", "balancesheet"):
        with pytest.raises(ApiError, match="anderen Zeitraum"):
            run(muster.client, key, START, END)


def test_an_unnamed_period_is_announced(muster, monkeypatch):
    monkeypatch.setattr(muster.client, "get", lambda path, params: {"code": 0, "cash_flow": []})
    assert any("nennt den Zeitraum" in n for n in run(muster.client, "cashflow", START, END).notes)


def test_the_account_sheet_names_its_bookings_in_words(muster):
    table = run(muster.client, "account", START, END, "A2070", "2070_Abschreibung")
    assert "Journal" in {show(row[1], table.columns[1].kind) for row in table.rows}
    assert show("fixed_asset_depreciation", table.columns[1].kind) == "Abschreibung"
    assert show("fixed_asset_something", "booking") == "fixed asset something"  # a kind Zoho has not shown us yet


def test_account_sheet(muster):
    table = run(muster.client, "account", START, END, "A1003", "1003_Handkasse")
    days = [row[0] for row in table.rows[:-1]]
    assert (
        days == sorted(days) and all("2026-01-01" <= d <= "2026-05-31" for d in days) and table.rows[-1][4] == "Summe"
    )
    with pytest.raises(ApiError, match="Konto wählen"):
        run(muster.client, "account", START, END)
    with pytest.raises(ApiError, match="vor dem Beginn"):
        run(muster.client, "cashflow", END, START)


# --- statement of a bank account ---


def statement(session, start=START, end=END, account="A1001", name="1001_Hausbank"):
    return run(session.client, "statement", start, end, account, name)


def balances(table):
    """Opening and closing balance."""
    return table.rows[0][5], table.rows[-1][5]


def test_a_statement_runs_from_the_opening_to_the_closing_balance(muster):
    table = statement(muster)
    assert [c.title for c in table.columns[3:6]] == ["Eingang", "Ausgang", "Saldo"]
    first, *moves, last = table.rows
    assert first[:2] == ["2026-01-01", "Anfangsbestand"] and last[:2] == ["2026-05-31", "Endbestand"]
    balance = first[5]
    for row in moves:
        assert (row[3] is None) != (row[4] is None) and row[2]
        balance += (row[3] or 0) - (row[4] or 0)
        assert row[5] == balance
    assert moves and [r[0] for r in moves] == sorted(r[0] for r in moves)
    assert last[5] == balance == first[5] + last[3] - last[4]
    assert "stimmt mit der Bilanz vom 31.12.2025" in table.checked and not table.notes
    assert "TZS" in table.summary and "TZS" in table.subtitle
    assert table.refs[0] is None and table.refs[-1] is None and all(table.refs[1:-1])
    assert len(table.refs) == len(table.rows)


def test_two_periods_join(muster):
    early, late = statement(muster, START, date(2026, 3, 31)), statement(muster, date(2026, 4, 1), END)
    whole = statement(muster)
    assert balances(early)[1] == balances(late)[0]
    assert (balances(early)[0], balances(late)[1]) == balances(whole)
    assert len(early.rows) + len(late.rows) == len(whole.rows) + 2


def test_a_statement_up_to_today_ends_with_the_balance_of_zoho(muster):
    for account in muster.client.get("bankaccounts", {})["bankaccounts"]:
        table = statement(muster, START, date(2026, 6, 30), account["account_id"], account["account_name"])
        owed = -1 if account["account_type"] == "credit_card" else 1
        assert float(balances(table)[1]) == owed * account["balance"], account["account_name"]
        assert ("Schulden" in table.summary) == (owed < 0) and not table.notes


def test_an_account_in_another_currency_is_not_compared(muster):
    table = statement(muster, account="A1002", name="1002_Dollarbank")
    assert "USD" in table.summary and "Fremdwährung" in table.checked and not table.notes


def altered(monkeypatch, client, change):
    """Let Zoho answer with other bank transactions."""
    pages = client.pages

    def fetch(path, key, params=None, *more):
        rows = list(pages(path, key, params, *more))
        return iter(change(rows) if path == "banktransactions" else rows)

    monkeypatch.setattr(client, "pages", fetch)


def test_a_missing_movement_is_noticed(muster, monkeypatch):
    altered(monkeypatch, muster.client, lambda rows: rows[1:])
    table = statement(muster)
    assert "Achtung: Der Auszug beginnt mit" in table.notes[0] and "31.12.2025" in table.notes[0]
    assert "stimmt" not in table.checked


def test_what_the_bank_sent_but_nobody_booked_does_not_count(muster, monkeypatch):
    whole = statement(muster)
    base = {"account_id": "A1001", "date": "2026-02-02", "amount": 7, "debit_or_credit": "debit"}
    extra = [
        {**base, "transaction_id": "1", "status": "uncategorized"},
        {**base, "transaction_id": "2", "status": "excluded"},
        {**base, "transaction_id": "3", "status": "matched", "date": "2025-12-30"},  # before the start
        {**base, "transaction_id": "4", "status": "matched", "account_id": "A1003"},
        {**base, "transaction_id": "5", "status": "manually_added", "amount": 0},  # an adjustment of the rate
    ]
    altered(monkeypatch, muster.client, lambda rows: rows + extra)
    table = statement(muster)
    assert table.rows == whole.rows and "1 Bankumsatz ist in Zoho noch nicht verbucht" in " ".join(table.notes)


def test_the_lines_left_out_by_zoho_are_counted_too(muster, zoho, all_booked):
    whole = statement(muster)
    zoho.of("muster").lines.update(all_booked)
    zoho.seen.clear()
    table = statement(muster, date(2026, 5, 1), date(2026, 6, 10))  # not those of another account or a later day
    assert "5 Bankumsätze sind in Zoho noch nicht verbucht" in table.notes[0]
    assert sum(s.params.get("filter_by") == "Status.Uncategorized" for s in zoho.seen) == 1
    assert statement(muster, START, date(2026, 5, 1)).notes == [] and statement(muster).rows == whole.rows


def test_a_statement_without_the_balance_sheet_says_so(muster, monkeypatch):
    whole, get = statement(muster), muster.client.get

    def refuse(path, *more, **named):
        if "balancesheet" in path:
            raise ApiError("Zoho antwortet nicht")
        return get(path, *more, **named)

    monkeypatch.setattr(muster.client, "get", refuse)
    table = statement(muster)
    assert table.rows == whole.rows
    assert "nicht geprüft" in table.notes[0] and "stimmt" not in table.checked


def test_a_movement_without_a_side_is_refused(muster, monkeypatch):
    altered(monkeypatch, muster.client, lambda rows: [{**rows[0], "debit_or_credit": ""}, *rows[1:]])
    with pytest.raises(ApiError, match="keine Seite"):
        statement(muster)


def test_a_statement_needs_a_bank_account(muster):
    with pytest.raises(ApiError, match="Bankkonto wählen"):
        statement(muster, account="")
    with pytest.raises(ApiError, match="keinen Kontostand"):
        statement(muster, account="A2010", name="2010_Büromaterial")


def test_periods():
    found = dict((name, (a.isoformat(), b.isoformat())) for name, a, b in periods(date(2026, 1, 15)))
    assert found["Letzter Monat"] == ("2025-12-01", "2025-12-31")
    assert found["Letztes Quartal"] == ("2025-10-01", "2025-12-31")
    assert found["Letztes Jahr"] == ("2025-01-01", "2025-12-31") and found["Dieser Monat"] == (
        "2026-01-01",
        "2026-01-15",
    )


# --- export ---

NASTY = Table(
    "Liste: A/B",
    (Column("a", "Text", 10), Column("b", "Betrag", 10, "amount"), Column("c", "Datum", 10, "date")),
    [["=1+1", 1234.5, "2026-06-15"], ["-x", "", None], ['Müller; "Söhne"', -2, "2026-01-02"]],
)


def test_excel_has_numbers_and_dates(tmp_path):
    sheet = load_workbook(to_xlsx(NASTY, tmp_path / "a.xlsx")).active
    rows = list(sheet.iter_rows(min_row=3, values_only=True))
    assert rows[0] == ("Text", "Betrag", "Datum")
    assert rows[1][1] == 1234.5 and rows[1][2].date() == date(2026, 6, 15) and rows[1][0] == "=1+1"
    assert sheet.cell(4, 1).data_type == "s"


def test_csv_for_a_german_excel(tmp_path):
    path = to_csv(NASTY, tmp_path / "a.csv")
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(path.open(encoding="utf-8-sig"), delimiter=";"))
    assert (
        rows[1] == ["'=1+1", "1234,5", "15.06.2026"]
        and rows[2][0] == "'-x"
        and rows[3] == ['Müller; "Söhne"', "-2", "02.01.2026"]
    )


def test_export_never_overwrites(tmp_path):
    first = free_path(tmp_path / "neu", "a.xlsx")
    first.write_text("x")
    assert free_path(tmp_path / "neu", "a.xlsx").name == "a_2.xlsx"
    assert free_path(tmp_path, "../../boese.txt").parent == tmp_path


@pytest.mark.parametrize("kind", ["xlsx", "csv"])
def test_a_list_exports(muster, tmp_path, kind):
    module = MODULES["invoices"]
    rows = load_page(muster, module, Query()).rows
    path = save(from_records(module.title, module.columns, rows), tmp_path, "muster", kind)
    assert path.exists() and "muster_Rechnungen" in path.name


# --- account of a vendor or customer ---

LONG_AGO, TODAY = date(2020, 1, 1), date.today()


def cells(table, key):
    place = [c.key for c in table.columns].index(key)
    return [row[place] for row in table.rows]


def entries(table):
    """The rows between the first and the last balance."""
    keys = [c.key for c in table.columns]
    return [dict(zip(keys, row, strict=True)) for row in table.rows[1:-1]]


def test_the_account_of_a_contact_ends_with_what_is_open(muster):
    contacts = list(muster.client.pages("contacts", "contacts", {}))
    assert len(contacts) == 7
    for c in contacts:
        kind = "payable" if c["contact_type"] == "vendor" else "receivable"
        table = run(muster.client, f"{c['contact_type']}account", LONG_AGO, TODAY, c["contact_id"], c["contact_name"])
        assert float(cells(table, "saldo")[-1]) == c[f"outstanding_{kind}_amount"] - c[f"unused_credits_{kind}_amount"]
        assert not table.notes and "stimmt" in table.checked and c["currency_code"] in table.subtitle
        assert len(table.refs) == len(table.rows) and all(table.refs[1:-1]) and table.refs[0] is table.refs[-1] is None
        balance = cells(table, "saldo")[0]
        assert balance == 0
        for row in entries(table):
            balance += (row["billed"] or 0) - (row["paid"] or 0)
            assert row["saldo"] == balance if row.get("direct") is None else row["saldo"] is None


def test_an_account_begins_with_what_was_open_before(muster):
    middle = date(2026, 3, 1)
    for key, who in (("vendoraccount", VENDOR), ("customeraccount", CUSTOMER)):
        before = run(muster.client, key, LONG_AGO, middle, *who)
        after = run(muster.client, key, middle + timedelta(days=1), TODAY, *who)
        assert cells(after, "saldo")[0] == cells(before, "saldo")[-1] and entries(before) and entries(after)
        assert not before.notes and not after.notes


def test_what_zoho_does_not_list_gets_a_line_of_its_own(muster, zoho):
    """A write-off lowers the balance of an invoice, and no list says so."""
    invoices = zoho.of("muster").table("books", "invoices").values()
    invoice = next(r for r in invoices if r["customer_id"] == CUSTOMER[0] and r["balance"] > 100)
    invoice["balance"] -= 100
    table = run(muster.client, "customeraccount", LONG_AGO, TODAY, *CUSTOMER)
    last = entries(table)[-1]
    assert last["transaction_type"] == "Ohne Datum" and last["date"] is None and table.refs[-2] is None
    assert last["saldo"] == cells(table, "saldo")[-3] - 100 == cells(table, "saldo")[-1]
    assert "-100,00" in table.notes[0] and "stimmt" not in table.checked
    past = run(muster.client, "customeraccount", LONG_AGO, TODAY - timedelta(days=30), *CUSTOMER)
    assert "kann deshalb abweichen" in past.notes[0] and "Ohne Datum" not in cells(past, "transaction_type")


def test_credits_drafts_and_expenses_in_an_account(muster, zoho):
    books = zoho.of("muster")
    day = TODAY.isoformat()
    who = {"vendor_id": VENDOR[0], "vendor_name": VENDOR[1], "date": day, "currency_code": "TZS"}
    was = run(muster.client, "vendoraccount", LONG_AGO, TODAY, *VENDOR)
    books.table("books", "vendorcredits").update(
        {
            "G1": {**who, "vendor_credit_id": "G1", "vendor_credit_number": "GUT-1", "status": "open", "total": 50.0}
            | {"balance": 50.0},
            "G2": {**who, "vendor_credit_id": "G2", "vendor_credit_number": "GUT-2", "status": "void", "total": 7.0}
            | {"balance": 7.0},
            "G3": {
                **who,
                "vendor_id": "K011",
                "vendor_credit_id": "G3",
                "status": "open",
                "total": 9.0,
                "balance": 9.0,
            },
        }
    )
    bill = next(r for r in books.table("books", "bills").values() if r["vendor_id"] == VENDOR[0])
    books.table("books", "bills")["E1"] = {**bill, "bill_id": "E1", "bill_number": "ENTWURF", "status": "draft"}
    expense = next(iter(books.table("books", "expenses").values()))
    books.table("books", "expenses")["X1"] = {
        **expense,
        **who,
        "expense_id": "X1",
        "currency_code": "USD",
        "total": 12.5,
    }
    table = run(muster.client, "vendoraccount", LONG_AGO, TODAY, *VENDOR)
    assert cells(table, "saldo")[-1] == cells(was, "saldo")[-1] - 50 and not table.notes
    assert "GUT-1" in cells(table, "number") and not {"GUT-2", "ENTWURF"} & set(cells(table, "number"))
    assert "Entwürfe nicht enthalten: 1" in table.checked
    bill["currency_code"] = "USD"
    left_out = run(muster.client, "vendoraccount", LONG_AGO, TODAY, *VENDOR).notes[0]
    assert "anderer Währung als TZS fehlen in dieser Übersicht: 1" in left_out
    row = next(r for r in entries(table) if r["direct"] == 12.5)
    assert row["code"] == "USD" and row["saldo"] is None and "12,50 USD" in table.summary


def test_an_ignored_filter_brings_no_foreign_rows(muster, monkeypatch):
    """Zoho leaves out what it does not know without a word."""
    want = run(muster.client, "vendoraccount", LONG_AGO, TODAY, *VENDOR).rows
    pages = muster.client.pages
    monkeypatch.setattr(muster.client, "pages", lambda path, key, params: pages(path, key, {}))
    assert run(muster.client, "vendoraccount", LONG_AGO, TODAY, *VENDOR).rows == want


def test_an_account_without_an_open_amount_is_not_checked(muster, monkeypatch):
    get = muster.client.get

    def silent(path, *rest):
        body = get(path, *rest)
        return {"contact": {"currency_code": "TZS"}} if path.startswith("contacts/") else body

    monkeypatch.setattr(muster.client, "get", silent)
    assert "nicht geprüft" in run(muster.client, "vendoraccount", LONG_AGO, TODAY, *VENDOR).notes[0]
    with pytest.raises(ApiError, match="Lieferanten oder Kunden wählen"):
        run(muster.client, "vendoraccount", LONG_AGO, TODAY)


def test_what_is_overdue_counts_from_the_beginning(muster):
    """Also what is older than the period, as it is part of the balance."""
    whole = run(muster.client, "customeraccount", LONG_AGO, TODAY, *CUSTOMER)
    late = sum(r["open"] or 0 for r in entries(whole))
    assert late and f"davon überfällig {show_amount(late)}" in whole.summary  # by now all of the demo's are overdue
    now = run(muster.client, "customeraccount", TODAY, TODAY, *CUSTOMER)
    assert not entries(now) and f"davon überfällig {show_amount(late)}" in now.summary
    assert "überfällig" not in run(muster.client, "customeraccount", LONG_AGO, date(2026, 6, 1), *CUSTOMER).summary


LESS = ("K003", "Uferwind AG")  # paid a little less, and the rest was written off


def test_a_write_off_has_its_own_line(muster, zoho):
    table = run(muster.client, "customeraccount", LONG_AGO, TODAY, *LESS)
    (row,) = [r for r in entries(table) if r["transaction_type"] == "write_off"]
    (invoice,) = [r for r in zoho.of("muster").table("books", "invoices").values() if r.get("write_off_amount")]
    assert (row["number"], row["date"]) == (invoice["invoice_number"], invoice["write_off_day"])
    assert row["paid"] == 15 and ("invoices", invoice["invoice_id"]) in table.refs  # in the currency of the invoice
    assert "Ausbuchungen 15,00" in table.summary and not table.notes and "stimmt" in table.checked
    begins = date.fromisoformat(row["date"])
    later = run(muster.client, "customeraccount", begins + timedelta(days=1), TODAY, *LESS)
    before = run(muster.client, "customeraccount", LONG_AGO, begins - timedelta(days=1), *LESS)
    assert cells(before, "saldo")[-1] - cells(later, "saldo")[0] == 15 and not before.notes and not later.notes


def test_write_offs_are_only_looked_up_if_something_is_missing(muster, zoho):
    def asked(who):
        zoho.seen.clear()
        run(muster.client, "customeraccount", LONG_AGO, TODAY, *who)
        return [r.path for r in zoho.seen]

    assert not [p for p in asked(CUSTOMER) if "chartofaccounts" in p]
    more = asked(LESS)
    assert [p for p in more if "chartofaccounts" in p] == ["chartofaccounts", "chartofaccounts/transactions"]
    assert len([p for p in more if p.startswith("invoices/")]) == 1


def test_what_is_left_after_the_write_offs(muster, zoho):
    books = zoho.of("muster")
    mine = [r for r in books.table("books", "invoices").values() if r["customer_id"] == LESS[0]]
    next(r for r in mine if r["balance"] > 100)["balance"] -= 4
    table = run(muster.client, "customeraccount", LONG_AGO, TODAY, *LESS)
    kinds = cells(table, "transaction_type")
    assert "write_off" in kinds and kinds[-2] == "Ohne Datum" and "-4,00" in table.notes[0]


def test_a_write_off_that_cannot_be_found_stays_without_a_date(muster, zoho):
    account = zoho.of("muster").table("books", "chartofaccounts")["A2096"]
    account["account_name"] = "Verluste"
    table = run(muster.client, "customeraccount", LONG_AGO, TODAY, *LESS)
    assert "write_off" not in cells(table, "transaction_type") and "-15,00" in table.notes[0]


def test_a_cancelled_write_off_is_not_shown(muster, zoho, monkeypatch):
    """Its lines stay in the ledger, but the invoice no longer has an amount."""
    books = zoho.of("muster")
    ledger = books.postings()
    (invoice,) = [r for r in books.table("books", "invoices").values() if r.get("write_off_amount")]
    invoice.update(write_off_amount=0.0, balance=11.0)
    monkeypatch.setattr(books, "postings", lambda: ledger)
    table = run(muster.client, "customeraccount", LONG_AGO, TODAY, *LESS)
    assert "write_off" not in cells(table, "transaction_type") and "-4,00" in table.notes[0]


# --- how long customers take to pay ---

LATE = ("K001", "Nordlicht Beratung GmbH")


def payers(session, start=LONG_AGO, end=TODAY, *who):
    table = run(session.client, "payer" if who else "payers", start, end, *who)
    keys = [c.key for c in table.columns]
    return table, [dict(zip(keys, row, strict=True)) for row in table.rows]


def test_the_latest_payer_stands_first(muster):
    table, rows = payers(muster)
    assert [r["name"] for r in rows] == ["Nordlicht Beratung GmbH", "Kilima Handels Ltd", "Uferwind AG"]
    late, prompt, early = rows
    assert (late["count"], late["in_time"], late["most"]) == (3, 0, 20)
    assert [str(late[k]) for k in ("days", "late")] == ["24.7", "10.7"] and late["last"] is None
    assert (prompt["in_time"], prompt["most"]) == (100, 0) and early["late"] < 0
    assert table.refs[0] == ("customers", "K001") and not table.notes
    assert "9 Rechnungen bezahlt, im Schnitt 2 Tage nach Fälligkeit, 67 % pünktlich" in table.summary
    assert table.summary.count("USD") == 2 and table.summary.count("TZS") == 2  # never added up


def test_one_payer_has_a_line_for_each_invoice(muster):
    table, rows = payers(muster, LONG_AGO, TODAY, *LATE)
    paid = [r for r in rows if r["paid"]]
    assert [r["late"] for r in paid] == [3, 9, 20] and [r["days"] for r in paid] == [17, 23, 34]
    waiting = [r for r in rows if r["open"]]
    assert len(rows) == len(paid) + len(waiting) and all(r["days"] is None for r in waiting)
    due = date.fromisoformat(waiting[0]["due"])
    assert waiting[0]["late"] == (TODAY - due).days > 0
    whole = next(r for r in payers(muster)[1] if r["name"] == LATE[1])
    assert whole["open"] == sum(r["open"] for r in waiting) and table.refs[0][0] == "invoices"
    with pytest.raises(ApiError, match="einen Kunden wählen"):
        run(muster.client, "payer", START, END)


def test_an_invoice_counts_on_the_day_it_was_paid(muster):
    paid = [r["paid"] for r in payers(muster, LONG_AGO, TODAY, *LATE)[1] if r["paid"]]
    day = date.fromisoformat(paid[1])
    table, rows = payers(muster, day, day)
    assert [r["count"] for r in rows if r["name"] == LATE[1]] == [1]
    assert all(r["open"] for r in rows)  # the others are only there for what they owe
    assert [r["late"] for r in rows if not r["count"]] == [None] * (len(rows) - 1)
    assert "1 Rechnung bezahlt, im Schnitt 9 Tage nach Fälligkeit" in table.summary
    none = payers(muster, date(2020, 1, 1), date(2020, 1, 31))[0]
    assert "keine Rechnung bezahlt" in none.summary and "überfällig" in none.summary


def test_the_last_three_show_where_it_is_going(muster, zoho):
    more = [r for r in zoho.of("muster").table("books", "invoices").values() if r["customer_id"] == "K001"]
    for record in more:
        if record["status"] not in ("paid", "draft"):
            later = date.fromisoformat(record["due_date"]) + timedelta(days=1)
            record.update(status="paid", balance=0.0, last_payment_date=later.isoformat())
    row = next(r for r in payers(muster)[1] if r["name"] == LATE[1])
    assert row["count"] == 5 and str(row["last"]) == "7.3" and row["open"] is None  # 20, 1 and 1


def test_what_does_not_count_for_the_payers(muster, zoho):
    invoices = list(zoho.of("muster").table("books", "invoices").values())
    drafts = [r["invoice_number"] for r in invoices if r["status"] == "draft"]
    paid = [r for r in invoices if r["status"] == "paid"]
    open_ = next(r for r in invoices if r["status"] == "overdue" and r["customer_id"] == "K001")
    open_["status"] = "void"
    not_due = next(r for r in invoices if r["status"] == "overdue" and r["customer_id"] == "K002")
    not_due["due_date"] = (TODAY + timedelta(days=5)).isoformat()
    paid[0]["last_payment_date"] = ""
    table, rows = payers(muster)
    assert "fehlt der Zahlungstag, sie sind hier nicht enthalten: 1." in table.notes[0]
    row = next(r for r in rows if r["name"] == LATE[1])
    numbers = [r["number"] for r in payers(muster, LONG_AGO, TODAY, *LATE)[1]]
    assert row["count"] == 2 and drafts and not {*drafts, open_["invoice_number"]} & set(numbers)
    row = next(r for r in rows if r["name"] == CUSTOMER[1])
    assert row["open"] - (row["overdue"] or 0) == round(not_due["balance"], 2)
    for record in invoices:
        record.pop("last_payment_date", None)
    with pytest.raises(ApiError, match="keinen Zahlungstag"):
        payers(muster)


def test_days_and_percent_in_an_export(muster, tmp_path):
    table = payers(muster)[0]
    sheet = load_workbook(to_xlsx(table, tmp_path / "a.xlsx")).active
    head = next(r for r in sheet.iter_rows() if r[0].value == "Kunde")
    cells = sheet[head[0].row + 1]
    assert [c.value for c in cells[1:4]] == [3, 24.7, 10.7] and cells[1].number_format == "General"
    assert table.text()[0][2:4] == ["25", "11"]


def test_sales_are_in_the_currency_of_the_books(muster, zoho):
    table = run(muster.client, "salesbycustomer", LONG_AGO, TODAY)
    keys = [c.key for c in table.columns]
    *rows, total = [dict(zip(keys, row, strict=True)) for row in table.rows]
    late = next(r for r in rows if r["customer_name"] == LATE[1])
    sent = [
        r
        for r in zoho.of("muster").table("books", "invoices").values()
        if r["customer_id"] == LATE[0] and r["status"] not in ("draft", "void")
    ]
    assert {r["currency_code"] for r in sent} == {"USD"} and {r["code"] for r in (*rows, total)} == {"TZS"}
    assert float(late["sales"]) == round(sum(r["sub_total"] * r["exchange_rate"] for r in sent), 2)
    assert total["customer_name"] == "Summe" and total["count"] == sum(r["count"] for r in rows)
    assert float(total["sales"]) == sum(float(r["sales"]) for r in rows)
    empty = run(muster.client, "salesbycustomer", date(2020, 1, 1), date(2020, 1, 31))
    assert not empty.rows and "leer" in empty.notes[0]
