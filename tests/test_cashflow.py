from datetime import date
from decimal import Decimal

import pytest

from conftest import TODAY
from zohoterm.api import ApiError
from zohoterm.cashflow import CashMonth, cash_history, draw, fits_together, spans


def months(*balances):
    """Months that begin with what the one before left."""
    days = spans(TODAY, len(balances) - 2)
    return [CashMonth(a, b, Decimal(x), Decimal(y)) for (a, b), x, y in zip(days, balances, balances[1:], strict=False)]


def test_spans_end_today():
    found = spans(date(2026, 3, 31))
    assert len(found) == 13 and found[0] == (date(2025, 3, 1), date(2025, 3, 31))
    assert found[-2] == (date(2026, 2, 1), date(2026, 2, 28)) and found[-1] == (date(2026, 3, 1), date(2026, 3, 31))


def test_history_follows_the_books(muster, zoho):
    history = list(cash_history(muster.client, TODAY))
    assert len(history) == 13 and history[-1].end == TODAY and fits_together(history)
    money = {
        a["account_id"]
        for a in zoho.of("muster").table("books", "chartofaccounts").values()
        if a["account_type"] in ("bank", "cash", "credit_card")
    }
    for month in history:
        booked = sum(
            p["debit_amount"] - p["credit_amount"]
            for p in zoho.of("muster").postings()
            if p["account_id"] in money and p["transaction_date"] <= month.end.isoformat()
        )
        assert month.after == round(Decimal(booked), 2)
    assert history[-1].after > 0


def test_a_gap_between_months_is_seen():
    good = months(10, 20, 30)
    assert fits_together(good)
    assert not fits_together([good[0], CashMonth(good[1].start, good[1].end, Decimal(25), Decimal(30))])


def test_a_report_without_balance_is_an_error(muster, monkeypatch):
    get = muster.client.get
    monkeypatch.setattr(muster.client, "get", lambda path, params: {**get(path, params), "cash_flow": []})
    with pytest.raises(ApiError, match="keinen Kassenbestand"):
        list(cash_history(muster.client, TODAY))


@pytest.mark.parametrize(
    "balances",
    [
        (0, 0, 0),
        (5, 5, 5),
        (0, 1, 2),
        (-300, 200, 900),
        (-5, -9, -2),
        (12e6, 48e6, 3e6, 31e6),
        (1e9, 2.4e9, 2e9),
        (0.2, 0.9, 0.4),
    ],
)
@pytest.mark.parametrize("width", [60, 101, 200])
def test_drawing_keeps_its_size(balances, width):
    lines = draw(months(*balances), width, 9)
    assert len(lines) == 10 and all(len(line) <= width for line in lines)
    assert {len(line) for line in lines[:-1]} == {width}
    assert ["┤" in line for line in lines[:-1]] == [True, False] * 4 + [True] and lines[-1].rstrip().endswith("Jun")


def test_drawing_rises_and_falls():
    rising, falling = draw(months(0, 50, 100), 60, 9), draw(months(100, 50, 0), 60, 9)
    assert rising[1][-1] == "█" and rising[8].split("┤")[1][0] == " " and rising[8].startswith("  0 ┤")
    assert falling[1][-1] == " " and falling[1].split("│")[1][0] == "█" and falling[0].startswith("100 ┤")


@pytest.mark.parametrize(
    "top, labels",
    [
        (42_100_000, "60 Mio|45 Mio|30 Mio|15 Mio|0"),
        (17_800, "20 Tsd|15 Tsd|10 Tsd|5 Tsd|0"),
        (999, "1000|750|500|250|0"),
    ],
)
def test_scale_has_round_even_steps(top, labels):
    lines = draw(months(0, top), 60, 9)
    assert [line.split("┤")[0].strip() for line in lines if "┤" in line] == labels.split("|")
