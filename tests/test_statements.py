"""The statement of the bank: what is read from its file, what goes to Zoho, and taking it back."""

import json
from datetime import date
from decimal import Decimal

import pytest

from zohoterm.api import ApiError
from zohoterm.bank import match_plan, suggestions
from zohoterm.demo.server import Fault
from zohoterm.statements import (
    Columns,
    clean,
    compare,
    guess,
    import_plan,
    known_lines,
    last_import,
    read_file,
    read_lines,
    undo_import_plan,
)
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

ACCOUNT = {"account_id": "A1001", "account_name": "1001_Hausbank", "currency_code": "TZS"}
ENGLISH = """\
Date,Withdrawals,Deposits,Payee,Description,Reference Number
2026-06-10,2.50,,Vendor One,Paper,R-1
2026-06-11,,"1,800.00",Client Two,Invoice 7,R-2
2026-06-12,1.10,,Bank,Fee,R-3
"""


def read(tmp_path, text, encoding="utf-8", columns=None):
    """The file as the program understands it on its own."""
    file = tmp_path / "bank.csv"
    file.write_bytes(text.encode(encoding))
    sheet = read_file(str(file))
    return read_lines(sheet, columns or guess(sheet))


def short(found):
    return [(line["date"], line["amount"]) for line in found.lines]


def plan_for(session, lines, notes=()):
    known = known_lines(session.client, "A1001", min(line["date"] for line in lines))
    return import_plan(ACCOUNT, lines, known, "bank.csv", session.company, notes)


def run(session, plan):
    return session.gate.execute(plan, session.gate.review(plan), session.gate.review(plan).word)


def new_lines(**about):
    usual = {"payee": "", "description": "Probe", "reference_number": ""}
    return [
        {"date": "2026-06-10", "amount": Decimal("120.50"), **usual, **about},
        {"date": "2026-06-12", "amount": Decimal("-7.25"), **usual, **about},
    ]


# --- the file ---


def test_a_file_with_a_column_for_each_way(tmp_path):
    found = read(tmp_path, ENGLISH)
    assert short(found) == [
        ("2026-06-10", Decimal("-2.50")),
        ("2026-06-11", Decimal("1800.00")),
        ("2026-06-12", Decimal("-1.10")),
    ]
    assert found.lines[1] == {
        "date": "2026-06-11",
        "amount": Decimal("1800.00"),
        "payee": "Client Two",
        "description": "Invoice 7",
        "reference_number": "R-2",
    }
    assert not found.skipped and not found.unsure


def test_a_german_file_with_a_preamble_and_a_total(tmp_path):
    text = (
        "Kontonummer;12 345\nZeitraum;01.06.2026 bis 30.06.2026\n\n"
        "Buchungstag;Wertstellung;Auftraggeber/Empfänger;Verwendungszweck;Betrag (€);Saldo\n"
        "10.06.26;10.06.26;Müller & Söhne;Rechnung 4711/26;-1.234,50;8.765,50\n"
        "11.06.26;12.06.26;Kundin Ä;Zahlung;+20,00;8.785,50\n"
        "Summe;;;;-1.214,50;\n"
    )
    found = read(tmp_path, text, "cp1252")
    assert short(found) == [("2026-06-10", Decimal("-1234.50")), ("2026-06-11", Decimal("20.00"))]
    assert found.lines[0]["payee"] == "Mueller Soehne"
    assert found.lines[0]["description"] == "Rechnung 4711-26"
    assert found.lines[1]["payee"] == "Kundin Ae"
    assert found.skipped == ("Summe, -1.214,50",)


@pytest.mark.parametrize(
    ("days", "expected", "unsure"),
    [
        (("06/13/2026", "06/14/2026"), ("2026-06-13", "2026-06-14"), False),  # there is no month 13
        (("13/06/2026", "14/06/2026"), ("2026-06-13", "2026-06-14"), False),
        (("01/06/2026", "09/06/2026"), ("2026-06-01", "2026-06-09"), True),  # the shorter period is meant
        (("06/01/2026", "06/09/2026"), ("2026-06-01", "2026-06-09"), True),
        (("06/07/2026", "06/07/2026"), ("2026-07-06", "2026-07-06"), True),  # the day first, as in the forms
        (("1 Jun 2026", "02-Jun-26"), ("2026-06-01", "2026-06-02"), False),
        (("Jun 3, 2026", "June 4, 2026"), ("2026-06-03", "2026-06-04"), False),
        (("5. März 2026", "6. Okt 2026"), ("2026-03-05", "2026-10-06"), False),
        (("20260607", "2026-06-08T10:22:00Z"), ("2026-06-07", "2026-06-08"), False),
        (("07.06.2026 08:15", "08.06.2026 09:00:12"), ("2026-06-07", "2026-06-08"), False),
    ],
)
def test_days_in_every_notation(tmp_path, days, expected, unsure):
    text = "Date;Amount\n" + "".join(f"{day};1.00\n" for day in days)
    found = read(tmp_path, text)
    assert tuple(line["date"] for line in found.lines) == expected
    assert found.unsure is unsure


@pytest.mark.parametrize(
    ("cells", "expected"),
    [
        (("1.234,56", "-7,00"), ("1234.56", "-7.00")),
        (("1,234.56", "(7.00)"), ("1234.56", "-7.00")),
        (("1.234", "-1.000.000"), ("1234", "-1000000")),  # a whole amount, for money has two places
        (("1,234", "12.50"), ("1234", "12.50")),
        (("TZS 1,000.00 CR", "TZS 250.00 DR"), ("1000.00", "-250.00")),
        (("12.00-", "\u2212 3.5"), ("-12.00", "-3.5")),
        (("1 234,50 €", "1'000,00"), ("1234.50", "1000.00")),
        ((".50", "-.25"), ("0.50", "-0.25")),
        (("100.0000", "-1,234.5000"), ("100", "-1234.5")),
    ],
)
def test_amounts_in_every_notation(tmp_path, cells, expected):
    found = read(tmp_path, "Date;Amount\n" + "".join(f"2026-06-10;{cell}\n" for cell in cells))
    assert [line["amount"] for line in found.lines] == [Decimal(amount) for amount in expected]


def test_a_column_that_says_the_way(tmp_path):
    text = "Datum\tBetrag\tSoll/Haben\n10.06.2026\t5,00\tS\n11.06.2026\t6,00\tH\n"
    assert [a for _, a in short(read(tmp_path, text))] == [Decimal("-5.00"), Decimal("6.00")]
    text = "Date,Amount,Type\n2026-06-10,5.00,Debit\n2026-06-11,6.00,Credit\n"
    assert [a for _, a in short(read(tmp_path, text))] == [Decimal("-5.00"), Decimal("6.00")]
    with pytest.raises(InputError, match="Soll oder Haben"):
        sheet_columns = Columns((("date", 0), ("amount", 1), ("way", 2)))
        read(tmp_path, "Date,Amount,Kind\n2026-06-10,5.00,Card\n", columns=sheet_columns)


def test_other_columns_named_type_do_not_disturb(tmp_path):
    text = "Date,Amount,Type,Description\n2026-06-10,-5.00,Card,Lunch\n"
    found = read(tmp_path, text)
    assert short(found) == [("2026-06-10", Decimal("-5.00"))] and found.lines[0]["description"] == "Lunch"


def test_titles_with_amount_in_both_ways(tmp_path):
    text = "Trans Date,Debit Amount,Credit Amount,Balance\n10 Jun 2026,5.00,0.00,95.00\n11 Jun 2026,,6.00,101.00\n"
    assert [a for _, a in short(read(tmp_path, text))] == [Decimal("-5.00"), Decimal("6.00")]


def test_a_card_that_reports_what_was_spent_without_a_sign(tmp_path):
    columns = Columns((("date", 0), ("amount", 1)), turned=True)
    found = read(tmp_path, "Date,Amount\n2026-06-10,5.00\n2026-06-11,-6.00\n", columns=columns)
    assert [a for _, a in short(found)] == [Decimal("-5.00"), Decimal("6.00")]


def test_without_titles_the_person_says_what_is_what(tmp_path):
    text = "2026-06-10,Paper,-5.00\n2026-06-11,Fee,-1.00\n"
    with pytest.raises(InputError, match="Welche Spalte enthält das Datum"):
        read(tmp_path, text)
    found = read(tmp_path, text, columns=Columns((("date", 0), ("description", 1), ("amount", 2))))
    assert short(found) == [("2026-06-10", Decimal("-5.00")), ("2026-06-11", Decimal("-1.00"))]


def test_what_cannot_be_read_is_said(tmp_path):
    with pytest.raises(InputError, match="Kein Betrag am 10.06.2026: viel"):
        read(tmp_path, "Date,Amount\n2026-06-10,viel\n")
    with pytest.raises(InputError, match="lassen sich nicht lesen"):
        read(tmp_path, 'Date;Amount\n2026-06-10;"1.234,50"\n2026-06-10;"1,234.50"\n')
    with pytest.raises(InputError, match="kein Umsatz"):
        read(tmp_path, "Date,Amount\nTotal,5.00\n")
    with pytest.raises(InputError, match="keine Umsätze"):
        read(tmp_path, "")
    with pytest.raises(InputError, match="als CSV"):
        read_file(str(tmp_path / "bank.xlsx"))
    with pytest.raises(InputError, match="nicht beides"):
        read(tmp_path, ENGLISH, columns=Columns((("date", 0), ("amount", 1), ("in", 2))))


def test_texts_are_cut_down_to_what_zoho_takes():
    assert clean("A/B & C <x> _y_  zu\tviel") == "A-B C x -y- zu viel"
    assert clean("Größe: Éclair, 5€") == "Groesse: Eclair, 5"
    assert len(clean("x" * 300)) == 100


# --- compared with Zoho ---


def test_lines_that_zoho_has_are_found(muster):
    known = known_lines(muster.client, "A1001", "2026-06-01")
    assert {one.state for one in known} == {"offen", "ausgeschlossen"}
    out = next(one for one in known if one.number == "9005")  # the cash machine
    same = {"date": out.day, "amount": out.amount}
    assert compare([same, same], known)[0].number == "9005"
    assert compare([same, same], known)[1] is None  # a second one like it is another one
    assert compare([{**same, "amount": -out.amount}], known) == [None]
    assert compare([{**same, "date": "2026-06-08"}], known) == [None]  # an open line has exactly the day of the bank


def test_a_booked_line_is_known_by_what_stands_behind_it(writer):
    line = next(r for r in load_open(writer) if r["transaction_id"] == "9002")  # one line, two bookings
    rows = [r for r in suggestions(writer.client, line) if r["reference_number"] in ("Q-9022", "Q-9025")]
    assert run(writer, match_plan(line, rows, writer.company)).status == BOOKED
    known = next(one for one in known_lines(writer.client, "A1001", "2026-05-01") if one.number == "9002")
    assert known.state == "verbucht" and known.amount == -Decimal(str(line["amount"]))
    assert compare([{"date": line["date"], "amount": known.amount}], [known]) == [known]


def load_open(session):
    params = {"account_id": "A1001", "filter_by": "Status.Uncategorized"}
    return list(session.client.pages("banktransactions", "banktransactions", params))


# --- import ---


def test_a_statement_is_imported_and_read_back(writer, zoho):
    plan = plan_for(writer, new_lines())
    assert plan.request.path == "bankstatements" and plan.request.method == "POST"
    outcome = run(writer, plan)
    assert (outcome.status, outcome.check, outcome.differences) == (BOOKED, "Bankumsätze stehen in Zoho: 2", [])
    sent = next(s for s in zoho.seen if s.path == "bankstatements").body
    assert sent["start_date"] == "2026-06-10" and sent["end_date"] == "2026-06-12"
    # the bank calls money that comes in a credit, Zoho lists it as a debit
    assert [part["debit_or_credit"] for part in sent["transactions"]] == ["credit", "debit"]
    assert [part["amount"] for part in sent["transactions"]] == [120.5, 7.25]
    assert "payee" not in sent["transactions"][0]
    fresh = [r for r in load_open(writer) if r["description"] == "Probe"]
    assert {(r["date"], r["debit_or_credit"]) for r in fresh} == {("2026-06-10", "debit"), ("2026-06-12", "credit")}


def test_nothing_is_imported_in_read_mode(muster, zoho):
    plan = plan_for(muster, new_lines())
    with pytest.raises(GateError, match="Lesemodus"):
        muster.gate.execute(plan, muster.gate.review(plan), "MUSTER")
    assert not [s for s in zoho.seen if s.method == "POST"]


def test_without_marked_lines_there_is_no_plan(muster):
    with pytest.raises(InputError, match="kein Umsatz markiert"):
        import_plan(ACCOUNT, [], [], "bank.csv", muster.company)


def test_somebody_else_was_faster(writer, zoho):
    first, second = plan_for(writer, new_lines()), plan_for(writer, new_lines())
    assert run(writer, first).status == BOOKED
    with pytest.raises(GateError, match="2 dieser Umsätze stehen inzwischen in Zoho"):
        run(writer, second)
    assert len([s for s in zoho.seen if s.path == "bankstatements"]) == 1


def test_a_lost_answer_is_unclear_and_looked_up(writer, zoho):
    plan = plan_for(writer, new_lines())
    zoho.faults.append(Fault("lost", "POST", "bankstatements"))
    outcome = run(writer, plan)
    assert (outcome.status, outcome.check) == (UNCLEAR, "Bankumsätze stehen in Zoho: 2")
    zoho.faults.append(Fault("drop", "POST", "bankstatements"))
    outcome = run(writer, plan_for(writer, new_lines(description="Noch eine")))
    assert outcome.status == UNCLEAR and outcome.check == "In Zoho fehlen Bankumsätze: 2 von 2"


def test_a_refusal_is_told(writer):
    lines = new_lines(description="A > B")  # past clean(), as the real one would see it
    outcome = run(writer, plan_for(writer, lines))
    assert outcome.status == REFUSED and "description" in outcome.message and outcome.check == "nichts gebucht"


def test_mixed_up_ways_do_not_pass(writer, zoho, monkeypatch):
    books = zoho.of("muster")
    real = books.import_statement

    def other(body):
        turn = {"credit": "debit", "debit": "credit"}
        for part in body["transactions"]:
            part["debit_or_credit"] = turn[part["debit_or_credit"]]
        real(body)

    monkeypatch.setattr(books, "import_statement", other)
    outcome = run(writer, plan_for(writer, new_lines()))
    assert outcome.status == BOOKED and "vertauscht" in outcome.differences[0]


def test_a_day_in_the_future_is_said(muster):
    lines = [{**new_lines()[0], "date": date.max.isoformat()}]
    plan = import_plan(ACCOUNT, lines, [], "bank.csv", muster.company, ("Vorher",))
    assert plan.notes[0] == "Vorher" and "Zukunft" in plan.notes[1]


# --- take back ---


def test_the_last_statement_is_taken_back(writer, zoho):
    before = {r["transaction_id"] for r in load_open(writer)}
    run(writer, plan_for(writer, new_lines()))
    plan = undo_import_plan(ACCOUNT, writer.client, writer.company)
    assert plan.request.method == "DELETE" and len(plan.table) == 3 and len(plan.notes) == 1
    assert all(row[2] for row in plan.table[1:])  # the description, which Zoho leaves out of the statement
    assert writer.gate.review(plan).word == "MUSTER LÖSCHEN"
    outcome = run(writer, plan)
    assert (outcome.status, outcome.check, outcome.gone) == (BOOKED, "Kontoauszug ist zurückgenommen", True)
    assert {r["transaction_id"] for r in load_open(writer)} == before


def test_booked_lines_are_warned_about(writer):
    line = next(r for r in load_open(writer) if r["transaction_id"] == "9001")
    rows = [r for r in suggestions(writer.client, line) if r["reference_number"] == "Q-9028"]
    run(writer, match_plan(line, rows, writer.company))
    plan = undo_import_plan(ACCOUNT, writer.client, writer.company)
    assert "2 von 8 sind nicht mehr offen" in plan.notes[1]  # this one and the excluded one


def test_only_the_statement_from_the_preview_is_deleted(writer, zoho):
    plan = undo_import_plan(ACCOUNT, writer.client, writer.company)
    run(writer, plan_for(writer, new_lines()))
    with pytest.raises(GateError, match="anderer Kontoauszug"):
        run(writer, plan)
    assert not [s for s in zoho.seen if s.method == "DELETE"]


def test_an_account_without_a_statement(muster, monkeypatch):
    cash = {"account_id": "A1003", "account_name": "1003_Barkasse"}
    assert last_import(muster.client, "A1003") is None
    with pytest.raises(InputError, match="kein Kontoauszug eingelesen"):
        undo_import_plan(cash, muster.client, muster.company)
    # the documentation shows a list where the real one sends an object
    row = {"statement_id": "1", "transactions": []}
    monkeypatch.setattr(muster.client, "get", lambda path: {"statement": [row]})
    assert last_import(muster.client, "A1001") == row

    def refuse(path):
        raise ApiError("no", 500)

    monkeypatch.setattr(muster.client, "get", refuse)
    with pytest.raises(ApiError):  # an answer that fails says nothing about statements
        last_import(muster.client, "A1001")


def test_the_import_is_in_the_log_before_it_goes_out(writer):
    run(writer, plan_for(writer, new_lines()))
    files = sorted(writer.gate.log.folder.glob("*.jsonl"))
    steps = [json.loads(line) for file in files for line in file.read_text(encoding="utf-8").splitlines()]
    assert [s["schritt"] for s in steps[-3:]] == ["gesendet", "ergebnis", "zurückgelesen"]
    assert len(steps[-3]["anfrage"]["inhalt"]["transactions"]) == 2
