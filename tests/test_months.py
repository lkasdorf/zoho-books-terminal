"""The month a text names, moved to another one. Whatever is not surely that month stays as it is."""

from datetime import date

import pytest

from zohoterm.months import Month, move, spoken, strays

NOV, DEC, JAN = Month(2026, 11), Month(2026, 12), Month(2027, 1)


@pytest.mark.parametrize(
    "text, moved",
    [
        ("Löhne November 26 Büro", "Löhne Dezember 26 Büro"),
        ("Löhne November26", "Löhne Dezember26"),
        ("Löhne November 2026", "Löhne Dezember 2026"),
        ("Löhne November", "Löhne Dezember"),
        ("LÖHNE NOV. 2026", "LÖHNE DEZ. 2026"),
        ("Löhne_November_2026", "Löhne_Dezember_2026"),
        ("Miete 11/26", "Miete 12/26"),
        ("Miete 11/2026: Lager (37%) an 2061/4080", "Miete 12/2026: Lager (37%) an 2061/4080"),
        ("ND_11_2026", "ND_12_2026"),
        ("AB-2026-11", "AB-2026-12"),
        ("AB202611", "AB202612"),
        ("Nov 26, dann 11/2026", "Dez 26, dann 12/2026"),
    ],
)
def test_the_month_moves(text, moved):
    assert move(text, NOV, DEC, "de") == moved and not strays(moved, DEC, NOV)


@pytest.mark.parametrize(
    "text, hint",
    [
        ("Liste vom 15/11/2026", True),  # a full date means one certain day
        ("Stand 2026-11-30", True),
        ("Bescheid vom 19. November 2026", True),
        ("November 26, 2026", True),
        ("Nov 5", True),
        ("November 2025", True),  # another year
        ("Oktober 2026", True),
        ("Rechnung 2026-11-001", False),
        ("Betrag 1.111/26 und 11.26", False),
        ("Novembermiete", False),
        ("im november", False),
        ("Anteil 111/2026", False),
    ],
)
def test_what_may_mean_something_else_stays(text, hint):
    assert move(text, NOV, DEC, "de") == text
    assert strays(text, DEC, NOV) is hint


def test_the_year_moves_along():
    for text, moved in (
        ("Dezember 26", "Januar 27"),
        ("12/2026", "01/2027"),
        ("2026-12", "2027-01"),
        ("12/26", "01/27"),
    ):
        assert move(text, DEC, JAN, "de") == moved and not strays(moved, JAN, DEC)
    assert strays("Umlage 2026", JAN, DEC) and not strays("Umlage 2026", DEC, NOV)


def test_a_month_without_a_leading_zero():
    aug, sep, oct_ = Month(2026, 8), Month(2026, 9), Month(2026, 10)
    assert move("Miete 8/2026", aug, sep, "de") == "Miete 9/2026"
    assert move("Miete 08/2026", aug, sep, "de") == "Miete 09/2026"
    assert move("Miete 9/2026", sep, oct_, "de") == "Miete 10/2026"


def test_names_of_people_are_no_months():
    may, june = Month(2026, 5), Month(2026, 6)
    assert move("Lohn April May", may, june, "en") == "Lohn April May"
    assert strays("Lohn May", june, may)  # but it could be the month, so the preview asks
    assert not strays("Lohn April", june, may)
    assert move("Payroll May 26", may, june, "en") == "Payroll June 26"
    assert move("Jan 26", Month(2026, 1), Month(2026, 2), "de") == "Feb 26"


def test_the_language_of_the_names():
    assert spoken(["Payroll November 26", "Payroll October 26"]) == "en"
    assert spoken(["Löhne November", "Löhne Oktober"]) == "de"
    assert spoken(["November 26", "April", "nichts"]) == ""
    assert move("November 26", NOV, DEC, "en") == "December 26"
    assert move("Sept 26", Month(2026, 9), Month(2026, 10), "en") == "Oct 26"
    # a name that only one language has decides for itself
    assert move("October 26", Month(2026, 10), DEC, "de") == "December 26"


def test_the_day_in_the_new_month():
    assert DEC.day_like(date(2026, 11, 30)) == date(2026, 12, 31)
    assert DEC.day_like(date(2026, 11, 28)) == date(2026, 12, 28)
    assert Month(2027, 2).day_like(date(2027, 1, 30)) == date(2027, 2, 28)
    assert Month(2027, 3).day_like(date(2027, 2, 28)) == date(2027, 3, 31)
    assert NOV.plus(1) == DEC and NOV.plus(2) == JAN and NOV < DEC < JAN
