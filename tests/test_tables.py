"""Sorting a table."""

from decimal import Decimal

import pytest

from zohoterm.modules import MODULES, Column
from zohoterm.tables import Table, falls, from_list
from zohoterm.ui.lists import sums

COLUMNS = (
    Column("name", "Name", 20),
    Column("total", "Betrag", 12, "amount"),
    Column("day", "Datum", 10, "date"),
    Column("left", "Frist", 10, "days"),
    Column("status", "Status", 10, "status"),
)
ROWS = [
    ["RE-10", "9.5", "2026-02-01", 3, "paid"],
    ["RE-9", Decimal("10"), "2026-01-31T08:00", -2, "draft"],
    ["Öl", "", "", None, "overdue"],
    ["ofen", -100, "2025-12-31", 0, ""],
]


def made(**more):
    return Table("Probe", COLUMNS, [list(r) for r in ROWS], **more)


@pytest.mark.parametrize(
    ("key", "down", "names"),
    [
        ("name", False, ["ofen", "Öl", "RE-9", "RE-10"]),
        ("name", True, ["RE-10", "RE-9", "Öl", "ofen"]),
        ("total", True, ["RE-9", "RE-10", "ofen", "Öl"]),  # by value, and nothing is no zero
        ("total", False, ["ofen", "RE-10", "RE-9", "Öl"]),
        ("day", True, ["RE-10", "RE-9", "ofen", "Öl"]),
        ("left", False, ["RE-9", "ofen", "RE-10", "Öl"]),
        ("status", False, ["RE-10", "RE-9", "Öl", "ofen"]),  # by the word on the screen: bezahlt, Entwurf, überfällig
    ],
)
def test_sorted_by_what_a_column_means(key, down, names):
    table = made().arranged(key, down)
    assert [r[0] for r in table.rows] == names and table.order == (key, down)


def test_sums_stay_at_the_end_and_records_with_their_rows():
    refs = [("invoices", str(n)) for n in range(4)]
    table = made(refs=[*refs, None], groups=[1, 1, 1, 1, 0])
    table.rows.append(["Summe", "1000", None, None, ""])
    new = table.arranged("total", True)
    assert new.rows[-1][0] == "Summe" and new.refs == [refs[1], refs[0], refs[3], refs[2], None]
    assert [r[0] for r in table.rows][0] == "RE-10"  # the old one is left alone
    assert [new.heading(i) for i in range(2)] == ["Name", "Betrag ▼"]
    assert new.arranged("name", False).heading(0) == "Name ▲"
    assert Table("leer", COLUMNS, []).arranged("name", False).rows == []


def test_each_section_is_sorted_for_itself():
    names = ["Erlöse", "b", "a", "Miete", "Büro", "Summe Miete", "c", "Summe Erlöse", "z", "y"]
    table = Table("Probe", COLUMNS, [[name, "", "", None, ""] for name in names])
    table.groups = [0, 1, 1, 0, 2, 0, 1, 0, 3, 3]
    new = [r[0] for r in table.arranged("name", False).rows]
    assert new == ["Erlöse", "a", "b", "Miete", "Büro", "Summe Miete", "c", "Summe Erlöse", "y", "z"]


def test_sizes_of_files():
    column = Column("size", "Größe", 10, "size")
    table = Table("Belege", (column,), [["900 KB"], ["1.5 MB"], [""], ["21 B"]])
    assert [r[0] for r in table.arranged("size", True).rows] == ["1.5 MB", "900 KB", "21 B", ""] and falls(column)


def test_equal_rows_keep_their_order():
    table = Table("Probe", COLUMNS, [[name, "5", "", None, ""] for name in "cab"])
    assert all([r[0] for r in table.arranged("total", down).rows] == ["c", "a", "b"] for down in (True, False))


def test_the_largest_and_the_latest_come_first():
    assert [falls(c) for c in COLUMNS] == [False, True, True, False, False]


@pytest.mark.parametrize("key", ["invoices", "bills", "creditnotes", "vendorcredits"])
def test_nothing_is_open_on_a_void_record(key):
    """Zoho goes on naming the whole amount in its balance."""
    rows = [
        {"status": "void", "currency_code": "TZS", "total": 700.0, "balance": 700.0},
        {"status": "overdue", "currency_code": "TZS", "total": 90.0, "balance": 40.0},
        {"status": "void", "currency_code": "USD", "total": 5.0, "balance": 5.0},
    ]
    table = from_list(MODULES[key], rows)
    at = [c.key for c in table.columns].index("balance")
    assert [r[at] for r in table.rows] == [0, 40.0, 0] and rows[0]["balance"] == 700.0
    assert (sums(rows, "total"), sums(rows, "balance")) == ("90,00 TZS", "40,00 TZS")
