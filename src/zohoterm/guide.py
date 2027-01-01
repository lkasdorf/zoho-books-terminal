"""The guided setup: from a Zoho login of one's own to a company that can be opened.

The person creates a self client in the API console of Zoho and pastes three things. The program
trades the code for a refresh token, asks Zoho for the companies and keeps the login on this computer.
Nothing is saved before Zoho has answered, and a company is released only by typing its word.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from getpass import getpass

import requests

from .config import (
    OWN,
    REGIONS,
    RESERVED,
    Company,
    Settings,
    add_companies,
    load_settings,
    save_settings,
    valid_word,
)
from .i18n import t
from .secrets import Credentials, keep_in_file, keep_in_store

CONSOLE = "https://api-console.zoho.com"
SCOPES = {"books": "ZohoBooks.fullaccess.all", "expense": "ZohoExpense.fullaccess.ALL"}
TIMEOUT = 30


class GuideError(RuntimeError):
    """Zoho said no, or the answer makes no sense. The person may try again."""


# --- Zoho ---


def trade(region: str, client_id: str, client_secret: str, code: str) -> tuple[Credentials, str]:
    """The code for a refresh token, and an access token to go on with."""
    _, accounts, api = REGIONS[region]
    body = _answer(
        requests.post,
        f"{accounts}/oauth/v2/token",
        data={
            "grant_type": "authorization_code",
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
        },
    )
    if error := body.get("error"):
        hint = {
            "invalid_code": t("Der Code ist abgelaufen, schon benutzt oder aus einer anderen Region."),
            "invalid_client": t("Client ID und Region passen nicht zusammen."),
            "invalid_client_secret": t("Das Client Secret stimmt nicht."),
        }.get(error, "")
        raise GuideError(t("Zoho lehnt ab: {}. {}", error, hint).strip())
    if not body.get("refresh_token") or not body.get("access_token"):
        raise GuideError(t("Zoho hat kein Refresh Token geschickt. Bitte einen neuen Code erzeugen."))
    if body.get("api_domain", api).rstrip("/") != api:
        raise GuideError(t("Zoho nennt {} als Adresse der Schnittstelle, erwartet war {}.", body["api_domain"], api))
    return Credentials(client_id, client_secret, body["refresh_token"]), body["access_token"]


def organizations(region: str, token: str) -> list[dict]:
    body = _answer(
        requests.get,
        f"{REGIONS[region][2]}/books/v3/organizations",
        headers={"Authorization": f"Zoho-oauthtoken {token}"},
    )
    if body.get("code"):
        raise GuideError(t("Zoho lehnt ab: {}. {}", body.get("message", ""), t("Stimmt der Scope?")))
    found = [o for o in body.get("organizations") or [] if str(o.get("organization_id", "")).isdigit()]
    if not found:
        raise GuideError(t("Zu diesem Zugang gehört keine Firma in Zoho Books."))
    return found


def _answer(send: Callable, url: str, **options) -> dict:
    try:
        body = send(url, timeout=TIMEOUT, **options).json()
    except requests.RequestException as exc:  # also an answer that is no JSON
        raise GuideError(t("Zoho nicht erreichbar ({})", type(exc).__name__)) from exc
    return body if isinstance(body, dict) else {}


# --- names ---

PLAIN = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue"})


def suggest(name: str, taken: set[str]) -> str:
    """A short word for a company: its first word, with a number if another company has it."""
    words = re.findall(r"[A-Za-z0-9]+", name.translate(PLAIN))
    word = next((w for w in words if len(w) > 1), "FIRMA").upper()[:18]
    if word.lower() in RESERVED:
        word += "1"
    number, found = 1, word
    while found in taken:
        number += 1
        found = f"{word}{number}"
    return found


def build(org: dict, word: str, region: str, expense: bool, known: Settings) -> Company:
    """The company for the settings. Books that are set up already keep their key and logo."""
    number = str(org["organization_id"])
    old = next((c for c in known.companies.values() if c.org_id == number), None)
    name = " ".join(str(org.get("name") or word).split())
    return Company(
        old.key if old else word.lower(),
        name if name.isprintable() else word,
        word,
        number,
        str(org.get("currency_code") or "").upper(),
        "",
        "",
        ("books", "expense") if expense else ("books",),
        old.logo if old else "",
        region,
        OWN,
    )


# --- the conversation ---


def _choice(prompt: str, highest: int) -> int:
    while True:
        text = input(prompt).strip()
        if text.isdigit() and 1 <= int(text) <= highest:
            return int(text)
        print(t("Bitte eine Zahl von 1 bis {}.", highest))


def _yes(prompt: str) -> bool:
    return input(prompt).strip().lower() in ("j", "ja", "y", "yes")


def _filled(prompt: str, hidden: bool = False) -> str:
    while not (text := (getpass if hidden else input)(prompt).strip()):
        print(t("Hier fehlt noch etwas."))
    return text


def _some(orgs: list[dict]) -> list[dict]:
    """The companies the person wants, all of them if nothing is typed."""
    if len(orgs) == 1:
        return orgs
    for number, org in enumerate(orgs, 1):
        print(f"  {number}  {org.get('name')}")
    while True:
        text = input(t("Welche? Nummern mit Komma, Enter für alle: "))
        numbers = [int(n) for n in re.findall(r"\d+", text)]
        if not text.strip():
            return orgs
        if numbers and all(1 <= n <= len(orgs) for n in numbers):
            return [org for number, org in enumerate(orgs, 1) if number in numbers]


def _word(org: dict, known: Settings, taken: set[str]) -> str:
    old = next((c for c in known.companies.values() if c.org_id == str(org["organization_id"])), None)
    offer = old.word if old and old.word not in taken else suggest(str(org.get("name") or ""), taken)
    while True:
        word = input(t("Kürzel für {}, für Start und Freigabe [{}]: ", org.get("name"), offer)).strip().upper()
        word = word or offer
        if valid_word(word) and word not in taken and word.lower() not in RESERVED:
            return word
        print(t("2 bis 20 Buchstaben oder Ziffern, und kein Kürzel zweimal."))


def _confirming(company: Company, known: Settings) -> str:
    """What is typed to confirm a booking, the short word if nothing else is chosen."""
    offer = known.word(company)
    while True:
        word = input(t("Wort zum Bestätigen von Buchungen [{}]: ", offer)).strip().upper() or offer
        if valid_word(word):
            return word
        print(t("2 bis 20 Buchstaben oder Ziffern."))


def _login(region: str, products: tuple[str, ...]) -> tuple[Credentials, list[dict]]:
    """Client, code and the first answers of Zoho, until they fit together."""
    print()
    print(t("Jetzt braucht das Programm einen eigenen API-Zugang. Den gibt Zoho kostenlos:"))
    print(t("  1. {} öffnen und mit dem Zoho-Konto anmelden", CONSOLE))
    print(t("  2. „Self Client“ wählen und anlegen"))
    print(t("  3. Reiter „Client Secret“: Client ID und Client Secret hierher kopieren"))
    client_id = _filled("Client ID: ")
    client_secret = _filled(t("Client Secret (bleibt beim Einfügen unsichtbar): "), hidden=True)
    while True:
        print()
        print(t("  4. Reiter „Generate Code“, als Scope diese Zeile einfügen:"))
        print(f"     {','.join(SCOPES[p] for p in products)}")
        print(t("  5. Dauer 10 Minuten, eine beliebige Beschreibung, dann „Create“ und den Code hierher kopieren"))
        code = _filled("Code: ")
        try:
            creds, token = trade(region, client_id, client_secret, code)
            return creds, organizations(region, token)
        except GuideError as exc:
            print(f"\n{exc}")
            if _yes(t("Client ID und Secret neu eingeben? (j/N) ")):
                client_id = _filled("Client ID: ")
                client_secret = _filled(t("Client Secret (bleibt beim Einfügen unsichtbar): "), hidden=True)


def _keep(company: Company, creds: Credentials) -> bool:
    if keep_in_store(company.key, creds):
        print(t("{}: Zugang im Passwortspeicher dieses Rechners gespeichert", company.name))
        return True
    print(t("Dieser Rechner hat keinen Passwortspeicher, den das Programm benutzen kann."))
    if not _yes(t("Den Zugang unverschlüsselt in einer Datei ablegen, die nur dieser Benutzer lesen darf? (j/N) ")):
        return False
    print(t("{}: Zugang gespeichert in {}", company.name, keep_in_file(company.key, creds)))
    return True


def run() -> list[str]:
    """Ask, save and give back the keys of the companies. They are locked until somebody releases them."""
    print(t("Einrichtung: Zoho Books in diesem Terminal öffnen. Abbrechen geht jederzeit mit Strg+C."))
    print()
    print(t("Wie endet die Adresse von Zoho Books im Browser?"))
    for number, (ending, *_) in enumerate(REGIONS.values(), 1):
        print(f"  {number}  {ending}")
    region = list(REGIONS)[_choice(t("Nummer: "), len(REGIONS)) - 1]
    expense = _yes(t("Auch Zoho Expense benutzen? (j/N) "))
    creds, orgs = _login(region, ("books", "expense") if expense else ("books",))

    known = load_settings()
    print()
    print(t("Verbindung steht."))
    chosen = _some(orgs)
    numbers = {str(o["organization_id"]) for o in chosen}
    others = [c for c in known.companies.values() if c.org_id not in numbers]
    taken = {c.word for c in others} | {c.key.upper() for c in others}  # the word becomes the key
    new, words = {}, {}
    for org in chosen:
        word = _word(org, known, taken)
        taken.add(word)
        with_expense = expense and (
            len(chosen) == 1 or _yes(t("Benutzt {} auch Zoho Expense? (j/N) ", org.get("name")))
        )
        company = build(org, word, region, with_expense, known)
        new[company.key] = company
        words[company.key] = _confirming(company, known)
    settings, _ = add_companies(known, new)  # checks all details before anything is written
    for key, word in words.items():
        settings.set_word(word, key)
    if not all(_keep(company, creds) for company in new.values()):
        print(t("Nichts eingerichtet."))
        return []
    for key in new:  # another login, so it has to be released again
        settings.access.pop(key, None)
    print(t("Gespeichert in {}", save_settings(settings)))
    return list(new)
