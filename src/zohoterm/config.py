"""Companies, folders and the access level per machine, all from the settings file.

The access level is the lock in front of the real books: without an entry in the
settings file a company is "gesperrt", and neither its login nor Zoho is asked.
"""

from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

from .i18n import LANGUAGES, t

LOCKED, READ, WRITE = "gesperrt", "lesen", "schreiben"
LEVELS = (LOCKED, READ, WRITE)

# Zoho keeps every account in one region: ending of the address, sign-in, API
REGIONS = {
    "com": ("zoho.com", "https://accounts.zoho.com", "https://www.zohoapis.com"),
    "eu": ("zoho.eu", "https://accounts.zoho.eu", "https://www.zohoapis.eu"),
    "in": ("zoho.in", "https://accounts.zoho.in", "https://www.zohoapis.in"),
    "au": ("zoho.com.au", "https://accounts.zoho.com.au", "https://www.zohoapis.com.au"),
    "jp": ("zoho.jp", "https://accounts.zoho.jp", "https://www.zohoapis.jp"),
    "ca": ("zohocloud.ca", "https://accounts.zohocloud.ca", "https://www.zohoapis.ca"),
    "sa": ("zoho.sa", "https://accounts.zoho.sa", "https://www.zohoapis.sa"),
    "uk": ("zoho.uk", "https://accounts.zoho.uk", "https://www.zohoapis.uk"),
}
ACCOUNTS_DOMAIN, API_DOMAIN = REGIONS["com"][1:]
# where the login of a company comes from
PROTON, OWN = "proton", "rechner"
LOGINS = (PROTON, OWN)
# the main menu in a large window: roomy with the work beside it, or narrow with key figures and more lists
ROOMY, OVERVIEW = "menue", "uebersicht"
VIEWS = (ROOMY, OVERVIEW)


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Company:
    key: str
    name: str
    word: str  # typed to release the company, and to confirm a booking unless another word is chosen
    org_id: str
    currency: str
    vault: str  # Proton Pass vault and item, empty with a login of this computer
    item: str
    products: tuple[str, ...]
    logo: str = field(default="", compare=False)  # a picture never decides which books these are
    region: str = "com"
    login: str = PROTON

    @property
    def accounts(self) -> str:
        return REGIONS[self.region][1]

    @property
    def api(self) -> str:
        return REGIONS[self.region][2]


def _home(kind: str) -> Path:
    """Folder for settings ("config") or data ("state"); ZOHOTERM_HOME overrides both."""
    override = os.environ.get("ZOHOTERM_HOME")
    if override:
        return Path(override)
    if os.name == "nt":
        base = os.environ.get("APPDATA" if kind == "config" else "LOCALAPPDATA")
        return Path(base or Path.home()) / "zoho-terminal"
    if kind == "config":
        return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "zoho-terminal"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "zoho-terminal"


def settings_file() -> Path:
    return _home("config") / "config.toml"


def folder_file() -> Path:
    """Names the folder the last receipt was taken from. Apart from the settings, which also hold the releases."""
    return _home("state") / "belegordner.txt"


@dataclass
class Settings:
    access: dict[str, str] = field(default_factory=dict)
    export_dir: str = ""
    log_dir: str = ""
    companies: dict[str, Company] = field(default_factory=dict)
    token_cache: str = ""
    language: str = ""  # empty: nobody has chosen one, then it is STANDARD
    view: str = ""  # empty: the same, then it is ROOMY
    receipt_dir: str = ""  # empty: the search for a receipt starts where the last one came from
    receipt_dirs: dict[str, str] = field(default_factory=dict)  # of single companies, before the one for all
    words: dict[str, str] = field(default_factory=dict)  # chosen to confirm bookings, before the one of the company

    def level(self, company: str) -> str:
        return self.access.get(company, LOCKED)

    def word(self, company: Company) -> str:
        """What is typed to confirm a booking of this company."""
        return self.words.get(company.key) or company.word

    def set_word(self, word: str, company: str) -> None:
        """An empty word takes the choice back, and so does the word of the company itself."""
        known = self.companies.get(company)
        chosen = {**self.words, company: "" if known and word == known.word else word}
        self.words = {name: text for name, text in chosen.items() if text}

    def receipts(self, company: str) -> str:
        """The folder in which the search for a receipt starts, empty if nobody has chosen one."""
        return self.receipt_dirs.get(company) or self.receipt_dir

    def set_receipts(self, folder: str, company: str = "") -> None:
        """For one company or for all. An empty folder takes the choice back."""
        if company:
            chosen = {**self.receipt_dirs, company: folder}
            self.receipt_dirs = {name: place for name, place in chosen.items() if place}
        else:
            self.receipt_dir = folder

    @property
    def export_path(self) -> Path:
        return Path(self.export_dir).expanduser() if self.export_dir else Path.home() / "Downloads"

    @property
    def log_path(self) -> Path:
        return Path(self.log_dir).expanduser() if self.log_dir else _home("state") / "protokoll"

    @property
    def token_path(self) -> Path:
        """The token cache; a relative path counts from the folder for local data of this user."""
        base = os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share"
        return Path(base) / Path(self.token_cache or "zoho-terminal/zoho_token.json").expanduser()


# --- companies in the file ---

TEXTS = {
    "name": "name",
    "kuerzel": "word",
    "organisation": "org_id",
    "waehrung": "currency",
}
PLACE = {"tresor": "vault", "eintrag": "item"}  # only for Proton Pass
RESERVED = ("freigabe", "einrichten", "release", "setup")


def valid_word(word: str) -> bool:
    return bool(re.fullmatch(r"[A-Z0-9]{2,20}", word))


def _company(key: str, raw) -> Company:
    where = f"firmen.{key}"
    if not re.fullmatch(r"[a-z0-9_-]+", key) or key in RESERVED:
        raise ConfigError(t("{}: Der Schlüssel darf nur aus Kleinbuchstaben, Ziffern, _ und - bestehen", where))
    if not isinstance(raw, dict):
        raise ConfigError(t("{} ist kein Abschnitt", where))
    if unknown := set(raw) - {*TEXTS, *PLACE, "expense", "logo", "region", "zugang"}:
        raise ConfigError(t("{}: unbekannt {}", where, ", ".join(sorted(unknown))))
    region, login = raw.get("region", "com"), raw.get("zugang", PROTON)
    for name, value, known in (("region", region, tuple(REGIONS)), ("zugang", login, LOGINS)):
        if value not in known:
            raise ConfigError(t("{}.{}: möglich sind {}", where, name, ", ".join(known)))
    found = dict.fromkeys(PLACE.values(), "")
    for german, name in {**TEXTS, **(PLACE if login == PROTON else {})}.items():
        value = raw.get(german)
        if not isinstance(value, str) or not value.strip() or not value.isprintable():
            raise ConfigError(t("{}.{} fehlt oder ist kein Text", where, german))
        found[name] = value.strip()
    if not valid_word(found["word"]):
        raise ConfigError(t("{}: 2 bis 20 Großbuchstaben oder Ziffern", f"{where}.kuerzel"))
    if not found["org_id"].isdigit():
        raise ConfigError(t("{}.organisation: nur Ziffern", where))
    if not re.fullmatch(r"[A-Z]{3}", found["currency"]):
        raise ConfigError(t("{}.waehrung: drei Großbuchstaben, zum Beispiel EUR", where))
    expense = raw.get("expense", False)
    if not isinstance(expense, bool):
        raise ConfigError(t("{}.expense: true oder false", where))
    logo = raw.get("logo", "")
    if not isinstance(logo, str) or not logo.isprintable():
        raise ConfigError(t("{}.logo ist kein Text", where))
    products = ("books", "expense") if expense else ("books",)
    return Company(key, **found, products=products, logo=logo, region=region, login=login)


def _companies(raw) -> dict[str, Company]:
    if not isinstance(raw, dict):
        raise ConfigError(t("firmen ist kein Abschnitt"))
    found = {key: _company(key, value) for key, value in raw.items()}
    for name, text in (("word", "kuerzel"), ("org_id", "organisation")):
        values = [getattr(c, name) for c in found.values()]
        if len(set(values)) != len(values):  # the typed word must tell the books apart
            raise ConfigError(t("firmen: {} kommt doppelt vor", text))
    return found


def _read(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(t("Einstellungen nicht lesbar: {}: {}", path, exc)) from exc


def _by_company(raw: dict, name: str, companies: dict[str, Company]) -> dict:
    """A section with one entry for each company that has a choice of its own."""
    found = raw.get(name) or {}
    if not isinstance(found, dict):
        raise ConfigError(t("{} ist kein Abschnitt", name))
    if unknown := set(found) - set(companies):
        raise ConfigError(t("{}: Diese Firma ist nicht eingerichtet: {}", name, ", ".join(sorted(unknown))))
    return found


def _parse(raw: dict) -> Settings:
    folders, token = raw.get("ordner") or {}, raw.get("token") or {}
    if (language := raw.get("sprache", "")) not in ("", *LANGUAGES):
        raise ConfigError(t("sprache: möglich sind {}", ", ".join(LANGUAGES)))
    if (view := raw.get("ansicht", "")) not in ("", *VIEWS):
        raise ConfigError(t("ansicht: möglich sind {}", ", ".join(VIEWS)))
    companies = _companies(raw.get("firmen") or {})
    receipts, words = (_by_company(raw, name, companies) for name in ("belegordner", "bestaetigung"))
    for key, word in words.items():
        if word and not (isinstance(word, str) and valid_word(word)):
            raise ConfigError(t("{}: 2 bis 20 Großbuchstaben oder Ziffern", f"bestaetigung.{key}"))
    return Settings(
        {},
        str(folders.get("export") or ""),
        str(folders.get("protokoll") or ""),
        companies,
        str(token.get("cache") or ""),
        language,
        view,
        str(folders.get("belege") or ""),
        {key: str(folder) for key, folder in receipts.items() if folder},
        {key: word for key, word in words.items() if word},
    )


def load_settings(path: Path | None = None) -> Settings:
    path = path or settings_file()
    if not path.exists():
        return Settings()
    raw = _read(path)
    try:
        settings = _parse(raw)
    except ConfigError as exc:
        raise ConfigError(f"{path}: {exc}") from exc
    for company, level in (raw.get("zugriff") or {}).items():
        if company not in settings.companies or level not in LEVELS:
            raise ConfigError(t("{}: zugriff.{} = {!r} ist ungültig", path, company, level))
        settings.access[company] = level
    return settings


def set_up(source: Path) -> tuple[Settings, list[str]]:
    """Take companies, folders and token cache from a file. Never a release: that is given by hand.

    A company that now points to other books or another login loses its release.
    """
    old, new = load_settings(), _parse(_read(source))
    if not new.companies:
        raise ConfigError(t("{}: Es ist keine Firma beschrieben", source))
    for key, company in new.companies.items():
        if company.logo:
            logo = source.absolute().parent / Path(company.logo).expanduser()
            if not logo.is_file():
                raise ConfigError(t("firmen.{}.logo: Datei nicht gefunden: {}", key, logo))
            new.companies[key] = replace(company, logo=str(logo))
    merged, locked = add_companies(old, new.companies)
    merged.export_dir = new.export_dir or old.export_dir
    merged.log_dir = new.log_dir or old.log_dir
    merged.token_cache = new.token_cache or old.token_cache
    merged.language = new.language or old.language
    merged.view = new.view or old.view
    merged.receipt_dir = new.receipt_dir or old.receipt_dir
    merged.receipt_dirs = {**old.receipt_dirs, **new.receipt_dirs}
    merged.words = {**old.words, **new.words}
    return merged, locked


def add_companies(old: Settings, new: dict[str, Company]) -> tuple[Settings, list[str]]:
    """The settings with these companies, and the names of those that lost their release."""
    access, locked = dict(old.access), []
    for key, company in new.items():
        if key in old.companies and old.companies[key] != company and access.pop(key, LOCKED) != LOCKED:
            locked.append(company.name)
    companies = _companies({key: _raw(c) for key, c in {**old.companies, **new}.items()})
    return replace(old, access=access, companies=companies), locked


def _raw(company: Company) -> dict:
    """The section of a company in the settings file. What is not the usual case stands there only if it is needed."""
    raw = {german: getattr(company, name) for german, name in TEXTS.items()}
    if company.login == PROTON:
        raw |= {german: getattr(company, name) for german, name in PLACE.items()}
    else:
        raw["zugang"] = company.login
    raw["expense"] = "expense" in company.products
    if company.region != "com":
        raw["region"] = company.region
    return {**raw, "logo": company.logo} if company.logo else raw


def save_settings(settings: Settings, path: Path | None = None) -> Path:
    path = path or settings_file()

    def quoted(value) -> str:
        if isinstance(value, bool):
            return str(value).lower()
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'

    lines = [
        "# Einstellungen von zoho-terminal",
        "",
        *([f"sprache = {quoted(settings.language)}", ""] if settings.language else []),
        *([f"ansicht = {quoted(settings.view)}", ""] if settings.view else []),
        "# gesperrt, lesen oder schreiben; ohne Eintrag gilt gesperrt",
        "[zugriff]",
    ]
    lines += [f"{key} = {quoted(settings.level(key))}" for key in settings.companies]
    for key, company in settings.companies.items():
        lines += ["", f"[firmen.{key}]", *(f"{name} = {quoted(value)}" for name, value in _raw(company).items())]
    lines += ["", "[ordner]", f"export = {quoted(settings.export_dir)}", f"protokoll = {quoted(settings.log_dir)}"]
    lines += [f"belege = {quoted(settings.receipt_dir)}"]
    for name, chosen in (("belegordner", settings.receipt_dirs), ("bestaetigung", settings.words)):
        if own := [key for key in settings.companies if chosen.get(key)]:
            lines += ["", f"[{name}]", *(f"{key} = {quoted(chosen[key])}" for key in own)]
    lines += ["", "[token]", f"cache = {quoted(settings.token_cache)}", ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def save_language(language: str) -> Path:
    """Only the language changes: the rest is read again, someone may have locked a company meanwhile."""
    return save_settings(replace(load_settings(), language=language))


def save_view(view: str) -> Path:
    """The same for the view of the main menu."""
    return save_settings(replace(load_settings(), view=view))


def save_export(folder: str) -> Path:
    """The same for the folder of the exports."""
    return save_settings(replace(load_settings(), export_dir=folder))


def save_receipts(folder: str, company: str = "") -> Path:
    """The same for the folder of the receipts, of one company or for all."""
    settings = load_settings()
    settings.set_receipts(folder, company)
    return save_settings(settings)


def save_word(word: str, company: str) -> Path:
    """The same for the word that confirms the bookings of a company."""
    settings = load_settings()
    settings.set_word(word, company)
    return save_settings(settings)
