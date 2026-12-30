"""The lines of a journal as T accounts."""

from decimal import Decimal

from rich.text import Text

from zohoterm.masters import Choice
from zohoterm.taccounts import Entry, draw, of_lines, of_record


def entry(account, side, amount, name=""):
    return Entry(account, name or account, side, Decimal(amount))


def drawn(entries, width=100):
    return Text.from_markup(draw(tuple(entries), width)).plain.split("\n")


def test_debit_is_left_and_credit_is_right():
    assert drawn([entry("Rent", "debit", "1200.5"), entry("Cash", "credit", "1200.5")]) == [
        "           Rent                         Cash          ",
        "    Soll    │   Haben            Soll    │   Haben    ",
        "────────────┼────────────    ────────────┼────────────",
        "   1.200,50 │                            │   1.200,50 ",
    ]


def test_one_account_gets_one_t():
    lines = drawn(
        [entry("A", "debit", "1"), entry("B", "credit", "3"), entry("A", "debit", "2"), entry("A", "credit", "4")]
    )
    assert len(lines) == 5 and lines[0].split() == ["A", "B"]
    assert [line.replace("│", " ").split() for line in lines[3:]] == [["1,00", "4,00", "3,00"], ["2,00"]]


def test_accounts_of_the_same_name_stay_apart():
    same = [Entry("1", "Other", "debit", Decimal(1)), Entry("2", "Other", "credit", Decimal(1))]
    assert drawn(same)[0].split() == ["Other", "Other"]


def test_the_width_decides_how_many_stand_side_by_side():
    entries = [entry(name, "debit", "1") for name in "ABC"]
    assert [len(drawn(entries, width)) for width in (83, 82, 54, 53, 10)] == [4, 9, 9, 14, 14]
    assert max(map(len, drawn(entries, 54))) == 54


def test_long_names_and_amounts():
    lines = drawn([entry("X" * 60, "debit", "1"), entry("[b]Y", "credit", "123456789012345678")], 118)
    assert lines[0].split() == ["X" * 56 + "…", "[b]Y"] and "123.456.789.012.345.678,00" in lines[3]
    assert drawn([entry("X" * 60, "debit", "1")])[0] == "X" * 40 + "…"


def test_nothing_to_draw():
    assert draw((), 80) == ""


def test_unfinished_lines_are_left_out():
    rent = Choice("1", "Rent")
    full = {"account": rent, "side": "debit", "amount": Decimal(5)}
    assert of_lines([full, {**full, "amount": None}, {**full, "side": None}, {"amount": Decimal(1)}]) == (
        Entry("1", "Rent", "debit", Decimal(5)),
    )


def test_a_journal_from_zoho():
    row = {"account_id": "1", "account_name": "Rent", "debit_or_credit": "debit", "amount": 5.1}
    assert of_record({"line_items": [row, {**row, "debit_or_credit": ""}, {**row, "amount": None}]}) == (
        Entry("1", "Rent", "debit", Decimal("5.1")),
    )
    assert of_record({}) == of_record({"line_items": ""}) == ()
