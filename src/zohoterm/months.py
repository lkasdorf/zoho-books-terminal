"""Months, and moving the month that a text names: "Löhne November 26", "Miete 11/2026", "2026-11"."""

from __future__ import annotations

import calendar
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from .i18n import language

NAMES = {
    "en": "January February March April May June July August September October November December".split(),
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(),
}
SHORT = {code: [name[:3] for name in names] for code, names in NAMES.items()}
# also names of people: they count as a month only with a year behind them
PEOPLE = {"april", "may", "june", "august", "jan"}

_WORDS: dict[str, dict[str, tuple[int, bool]]] = {
    code: {
        **{word.casefold(): (i, True) for i, word in enumerate(SHORT[code], 1)},
        "sept": (9, True),
        **{word.casefold(): (i, False) for i, word in enumerate(NAMES[code], 1)},
    }
    for code in NAMES
}
_ALL = sorted({word for words in _WORDS.values() for word in words}, key=len, reverse=True)
# a day in front, the name, what may stand between it and its year, a number, and what follows that
_NAMED = re.compile(
    rf"(?P<day>\d(?:\.|st|nd|rd|th)?[ ./_-]?)?(?<![^\W\d_])(?P<name>{'|'.join(_ALL)})(?![^\W\d_])"
    r"(?:(?P<gap>\.?[ /'_-]?)(?P<number>\d+)(?P<rest>(?:st|nd|rd|th|\.)?,? ?\d{4}(?!\d))?)?",
    re.IGNORECASE,
)
_SEP = r"[/._-]"
_ALONE = rf"(?<!\d)(?<!\d{_SEP})", rf"(?!\d)(?!{_SEP}\d)"  # not a part of a full date or a longer number
_NUMBERS = (
    re.compile(rf"{_ALONE[0]}(?P<month>\d\d?)(?P<sep>{_SEP})(?P<year>20\d\d){_ALONE[1]}"),
    re.compile(rf"{_ALONE[0]}(?P<year>20\d\d)(?P<sep>{_SEP}?)(?P<month>\d\d){_ALONE[1]}"),
    re.compile(rf"{_ALONE[0]}(?P<month>\d\d?)(?P<sep>/)(?P<year>\d\d){_ALONE[1]}"),
)
_DATES = (
    re.compile(rf"(?<!\d)\d\d?{_SEP}(?P<month>\d\d?){_SEP}(?P<year>20\d\d)(?!\d)"),
    re.compile(rf"(?<!\d)(?P<year>20\d\d){_SEP}(?P<month>\d\d?){_SEP}\d\d?(?!\d)"),
)


@dataclass(frozen=True, order=True)
class Month:
    year: int
    number: int

    @classmethod
    def of(cls, day: date | str) -> Month:
        day = date.fromisoformat(str(day)[:10])
        return cls(day.year, day.month)

    def plus(self, months: int) -> Month:
        year, number = divmod(self.year * 12 + self.number - 1 + months, 12)
        return Month(year, number + 1)

    def day_like(self, day: date) -> date:
        """The same day of this month. The last day of a month stays the last one."""
        last = calendar.monthrange(self.year, self.number)[1]
        if day.day == calendar.monthrange(day.year, day.month)[1]:
            return date(self.year, self.number, last)
        return date(self.year, self.number, min(day.day, last))

    @property
    def title(self) -> str:
        return f"{NAMES[language()][self.number - 1]} {self.year}"


def spoken(texts: Iterable[str]) -> str:
    """The language the months are written in. Empty if every name is the same in both."""
    votes = {code: 0 for code in _WORDS}
    for text in texts:
        for match in _NAMED.finditer(text):
            word = match["name"].casefold()
            known = [code for code, words in _WORDS.items() if word in words]
            if len(known) == 1:
                votes[known[0]] += 1
    best = max(votes, key=votes.get)
    return best if votes[best] > min(votes.values()) else ""


def _month_of(match: re.Match) -> Month | None:
    year, number = int(match["year"]), int(match["month"])
    return Month(year + 2000 if year < 100 else year, number) if 1 <= number <= 12 else None


def _named(match: re.Match) -> tuple[int, int | None] | None:
    """Month and year a name stands for. None if it is part of a date or not a month at all."""
    name, number = match["name"], match["number"]
    if match["day"] or match["rest"] or not name[0].isupper():
        return None
    month = next(words[name.casefold()][0] for words in _WORDS.values() if name.casefold() in words)
    if number is None:
        return None if name.casefold() in PEOPLE else (month, None)
    if len(number) == 4 or len(number) == 2:
        return month, int(number) if len(number) == 4 else 2000 + int(number)
    return None


def move(text: str, old: Month, new: Month, code: str) -> str:
    """The text with the new month wherever it names the old one. Full dates stay: they mean one certain day."""

    def number(match: re.Match) -> str:
        if _month_of(match) != old:
            return match[0]
        month = str(new.number) if match["month"] == str(old.number) and old.number < 10 else f"{new.number:02}"
        year = str(new.year)[-len(match["year"]) :]
        first, second = (month, year) if match.start("month") < match.start("year") else (year, month)
        return first + match["sep"] + second

    def name(match: re.Match) -> str:
        found = _named(match)
        if found is None or found[0] != old.number or found[1] not in (None, old.year):
            return match[0]
        word = match["name"].casefold()
        known = [c for c, words in _WORDS.items() if word in words]
        lang = known[0] if len(known) == 1 else code
        short = _WORDS[lang][word][1]
        fresh = (SHORT if short else NAMES)[lang][new.number - 1]
        if match["name"].isupper():
            fresh = fresh.upper()
        if match["number"] is None:
            return fresh
        return fresh + match["gap"] + str(new.year)[-len(match["number"]) :]

    for pattern in _NUMBERS:
        text = pattern.sub(number, text)
    return _NAMED.sub(name, text)


def strays(text: str, new: Month, old: Month) -> bool:
    """Whether the text still names a month other than the new one, or the year that has ended."""
    for pattern in (*_NUMBERS, *_DATES):
        if any((found := _month_of(m)) and found != new for m in pattern.finditer(text)):
            return True
    for match in _NAMED.finditer(text):
        name = match["name"]
        if not name[0].isupper():
            continue
        month = next(words[name.casefold()][0] for words in _WORDS.values() if name.casefold() in words)
        alone = match["number"] is None and not match["day"] and name.casefold() in PEOPLE
        if month != new.number and (month == old.number or not alone):
            return True
        found = _named(match)
        if found and found[1] not in (None, new.year):
            return True
    return old.year != new.year and bool(re.search(rf"(?<!\d){old.year}(?!\d)", text))
