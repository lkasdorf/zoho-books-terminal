from datetime import date
from decimal import Decimal

import pytest

from zohoterm.values import InputError, parse_amount, parse_date, parse_number, show, show_amount, show_rate

DAY = date(2026, 6, 15)


@pytest.mark.parametrize(
    "text, wanted",
    [
        ("h", DAY),
        ("T", DAY),
        ("g", date(2026, 6, 14)),
        ("+7", date(2026, 6, 22)),
        ("-15", date(2026, 5, 31)),
        ("3", date(2026, 6, 3)),
        ("2512", date(2026, 12, 25)),
        ("251225", date(2025, 12, 25)),
        ("25.12.", date(2026, 12, 25)),
        ("25.12.25", date(2025, 12, 25)),
        ("1.2.2027", date(2027, 2, 1)),
        ("25/12/2026", date(2026, 12, 25)),
        ("2026-02-28", date(2026, 2, 28)),
    ],
)
def test_dates(text, wanted):
    assert parse_date(text, DAY) == wanted


@pytest.mark.parametrize("text", ["31", "3002", "2026-02-30", "morgen", "", "1.2.3.4", "99"])
def test_bad_dates(text):
    with pytest.raises(InputError):
        parse_date(text, DAY)


@pytest.mark.parametrize(
    "text, wanted",
    [
        ("1234,5", "1234.50"),
        ("1234.5", "1234.50"),
        ("1.234,56", "1234.56"),
        ("1,234.56", "1234.56"),
        ("1.234.567", "1234567.00"),
        ("1,234,567", "1234567.00"),
        ("4 500 000", "4500000.00"),
        ("700*0,95", "665.00"),
        ("(12+8)/2", "10.00"),
        ("100-1,5-2", "96.50"),
        ("2,345*1000", None),
        ("0,125", "0.13"),
        ("-3,10", "-3.10"),
        ("10/3", "3.33"),
        ("0.005", "0.01"),
    ],
)
def test_amounts(text, wanted):
    if wanted is None:
        with pytest.raises(InputError):
            parse_amount(text)
    else:
        assert parse_amount(text) == Decimal(wanted)


@pytest.mark.parametrize("text", ["1.234", "1,234", "12.345"])
def test_thousand_or_fraction_is_refused(text):
    """1.234 is 1234 in German and 1.234 in English. In a booking nobody may guess."""
    with pytest.raises(InputError, match="mehrdeutig"):
        parse_number(text)


@pytest.mark.parametrize(
    "text", ["", "abc", "1..2", "12,34,5", "1.23,456.7", "5/0", "2*", "(3", "3)", "1e5", "__import__"]
)
def test_bad_numbers(text):
    with pytest.raises(InputError):
        parse_number(text)


def test_output():
    assert show_amount(1234567.891) == "1.234.567,89" and show_amount("-0.5") == "-0,50"
    assert show_rate(2500) == "2.500,00" and show_rate("0.0004") == "0,0004"
    assert show("2026-06-15", "date") == "15.06.2026" and show("partially_paid", "status") == "teilbezahlt"
    assert show(True) == "ja" and show(None) == "" and show("a\n  b") == "a b" and show("neu", "status") == "neu"


def test_what_is_shown_can_be_typed_again():
    for value in ("0.01", "999.99", "1000.00", "1234567.89"):
        assert parse_amount(show_amount(value)) == Decimal(value)


def test_an_address_leaves_out_its_number():
    assert show({"address_id": "AD001", "address": "Musterweg 1", "city": "Musterstadt", "zip": ""}) == (
        "Musterweg 1, Musterstadt"
    )
    assert show({"address_id": "AD001", "address": "", "city": ""}) == ""
