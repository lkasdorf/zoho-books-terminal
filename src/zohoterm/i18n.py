"""The language of the interface.

The code holds the German texts, english.py the English ones. t() gives a text in the language
of the moment. What stays the same in both: the settings file, the steps and results in the
booking log, and everything that is sent to Zoho. Titles and messages in the log are texts.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import MISSING

from .english import ENGLISH, MANY

LANGUAGES = ("en", "de")
STANDARD = "en"

_language = "de"  # that of the code, until the program has read its settings


def use(language: str) -> None:
    global _language
    _language = language if language in LANGUAGES else STANDARD


def language() -> str:
    return _language


def other() -> str:
    return "de" if _language == "en" else "en"


def t(text: str, *values) -> str:
    """The text in the language of the moment, with the values in place of its {}."""
    found = ENGLISH.get(text, text) if _language == "en" else text
    return found.format(*values) if values else found


def many(text: str) -> str:
    """The same for a word that names several things."""
    return MANY[text] if _language == "en" and text in MANY else t(text)


class Text:
    """A field of a dataclass that holds a text: read in the language of the moment, kept as written."""

    def __init__(self, default=MISSING, read: Callable = t):
        self.default, self.read = default, read

    def __set_name__(self, owner, name: str) -> None:
        self.name = name

    def __get__(self, obj, owner=None):
        if obj is not None:
            return self.read(vars(obj)[self.name])
        if self.default is MISSING:
            raise AttributeError(self.name)  # tells dataclass that there is no default
        return self.default

    def __set__(self, obj, value) -> None:
        vars(obj)[self.name] = value


def firsts(pairs: tuple) -> tuple:
    return tuple((t(text), value) for text, value in pairs)


def seconds(pairs: tuple) -> tuple:
    return tuple((value, t(text)) for value, text in pairs)


def each(texts: tuple) -> tuple:
    return tuple(map(t, texts))
