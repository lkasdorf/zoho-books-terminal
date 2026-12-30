"""Command line: start the terminal, set up companies, or release one on this machine."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .config import LEVELS, LOCKED, READ, WRITE, ConfigError, load_settings, save_settings, set_up, settings_file
from .guide import run as run_guide
from .i18n import STANDARD, language, t, use

USAGE = {
    "de": """\
zoho-terminal [firma]                    starten, auf Wunsch gleich mit einer Firma
zoho-terminal --demo                     erfundene Daten, ohne Verbindung zu Zoho
zoho-terminal einrichten                 führt durch den eigenen Zoho-Zugang
zoho-terminal einrichten <datei>         Firmen aus einer Datei übernehmen, Vorlage: firmen.beispiel.toml
zoho-terminal freigabe                   zeigt, was dieser Rechner darf
zoho-terminal freigabe <firma> <stufe>   Stufen: gesperrt, lesen, schreiben""",
    "en": """\
zoho-terminal [company]                  start, with a company if you name one
zoho-terminal --demo                     invented data, no connection to Zoho
zoho-terminal setup                      guides you through your own Zoho login
zoho-terminal setup <file>               take companies from a file, template: firmen.beispiel.toml
zoho-terminal release                    shows what this computer may do
zoho-terminal release <company> <level>  levels: locked, read, write""",
}
# both spellings work, whatever the language is; the settings file keeps the German words
ENGLISH_WORDS = {"release": "freigabe", "setup": "einrichten"}
ENGLISH_LEVELS = {"locked": LOCKED, "read": READ, "write": WRITE}


def show() -> int:
    settings = load_settings()
    for name, info in settings.companies.items():
        print(f"{name:<12} {info.name:<30} {t(settings.level(name))}")
    if not settings.companies:
        print(t("Noch keine Firma eingerichtet: zoho-terminal einrichten"))
    print(t("Einstellungen: {}", settings_file()))
    return 0


def release(company: str, level: str) -> int:
    """Change what this machine may do with the real books."""
    settings = load_settings()
    if company not in settings.companies:
        raise ConfigError(
            t("Firma {!r} ist nicht eingerichtet. Bekannt: {}", company, ", ".join(settings.companies) or t("keine"))
        )
    if level not in LEVELS:
        raise ConfigError(t("Stufe {!r} gibt es nicht. Möglich: {}", level, ", ".join(map(t, LEVELS))))
    info = settings.companies[company]
    if level != LOCKED:
        what = (
            t("die echten Bücher lesen") if level == READ else t("die echten Bücher lesen und nach Bestätigung ändern")
        )
        print(t("{}: Das Programm darf dann auf diesem Rechner {}.", info.name, what))
        if not sys.stdin.isatty():
            print(t("Die Freigabe braucht eine Eingabe von Hand."), file=sys.stderr)
            return 2
        if input(t("Zur Bestätigung {} eintippen: ", info.word)).strip().upper() != info.word:
            print(t("Nicht geändert."))
            return 1
    settings.access[company] = level
    print(t("{}: {}, gespeichert in {}", info.name, t(level), save_settings(settings)))
    return 0


def take_over(source: str) -> int:
    settings, locked = set_up(Path(source).expanduser())
    path = save_settings(settings)
    use(settings.language or STANDARD)
    for name in locked:
        print(t("{}: Angaben geändert, deshalb wieder gesperrt", name))
    print(t("Gespeichert in {}", path))
    return show()


def guided() -> int:
    """Set up one's own login by questions, then offer to release the companies for reading."""
    if not sys.stdin.isatty():
        print(t("Die Einrichtung stellt Fragen und braucht eine Konsole."), file=sys.stderr)
        return 2
    try:
        keys, released = run_guide(), []
        for key in keys:
            print()
            if release(key, READ) == 0:
                released.append(key)
    except (KeyboardInterrupt, EOFError):
        print()
        print(t("Abgebrochen."))
        return 1
    if not keys:
        return 1
    print()
    if released:
        print(t("Fertig. Start mit: zoho-terminal"))
        print(t("Buchen ist noch gesperrt. Freigabe: zoho-terminal freigabe {} schreiben", released[0]))
    else:
        print(t("Eingerichtet, aber noch gesperrt. Freigabe: zoho-terminal freigabe {} lesen", keys[0]))
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        use(load_settings().language or STANDARD)
    except ConfigError:
        use(STANDARD)  # the mistake itself is told below
    parser = argparse.ArgumentParser(
        prog="zoho-terminal", usage=USAGE[language()], description=t("Terminal für Zoho Books und Zoho Expense")
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--demo", action="store_true", help=t("erfundene Daten, ohne Verbindung zu Zoho"))
    parser.add_argument("befehl", nargs="*", help=t("firma, einrichten oder freigabe"))
    args = parser.parse_args(argv)
    words = [ENGLISH_WORDS.get(word, word) if i == 0 else word for i, word in enumerate(args.befehl)]
    from .session import DemoWorld

    world = None
    try:
        match words:
            case ["freigabe"]:
                return show()
            case ["freigabe", company, level]:
                return release(company, ENGLISH_LEVELS.get(level, level))
            case ["einrichten"]:
                return guided()
            case ["einrichten", source]:
                return take_over(source)
            case ["freigabe" | "einrichten", *_]:
                parser.error(t("Angaben fehlen oder sind zu viel"))
            case [] | [_]:
                settings = load_settings()
            case _:
                parser.error(t("Angaben nicht verstanden"))
        first = words[0] if words else ""
        world = DemoWorld() if args.demo else None
        known = world.companies if world else settings.companies
        if first and first not in known:
            raise ConfigError(
                t("Firma {!r} ist nicht eingerichtet. Bekannt: {}", first, ", ".join(known) or t("keine"))
            )
        if os.environ.get("WT_SESSION"):  # Windows Terminal shows all colours, but WSL does not say so
            os.environ.setdefault("COLORTERM", "truecolor")
        from .ui.app import ZohoTerminal

        ZohoTerminal(settings, world, first).run()
    except ConfigError as exc:
        print(exc, file=sys.stderr)
        return 2
    finally:
        if world:
            world.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
