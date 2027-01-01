# zoho-terminal

Terminal-Oberfläche für Zoho Books und Zoho Expense. Bedienung: `README.md` (englisch) und `README.de.md` (deutsch), Aufbau und Gründe: `docs/entwurf.md`.

## Regeln

- **Echte Bücher nur nach dem ausdrücklichen Wort des Nutzers**, auch lesend. Nie `zoho-terminal freigabe` für ihn ausführen, nie ohne `--demo` starten, wenn er es nicht verlangt hat.
- **Dieses Repo ist öffentlich.** Keine echten Firmen, Namen, Beträge, IDs, Rechnernamen oder privaten Pfade in Code, Tests, Bildern, Commits, Branchnamen, Pull Requests oder Kommentaren. Commits tragen die noreply-Adresse von GitHub, nie eine private Mailadresse: vor dem ersten Commit in einem Klon `git config user.email` prüfen.
- Tests laufen nur gegen `src/zohoterm/demo/server.py` mit erfundenen Daten. `tests/conftest.py` sperrt jedes andere Ziel. Eigenes gehört nach `lokal/`, das bleibt aus dem Repo.
- Geschrieben wird ausschließlich über `Gate` in `writes.py`. Kein zweiter Weg, keine Wiederholung eines Schreibaufrufs, kein Abschalten von Protokoll, Bestätigung oder Zurücklesen.
- Den Token-Cache können andere Programme mitbenutzen. Format, Sperrdatei und Grenzwerte in `token.py` nicht einseitig ändern.
- Zugangsdaten kommen aus dem Passwortspeicher des Rechners oder über `pass-cli` aus Proton Pass. Geschrieben werden sie nur in `secrets.py`, nach der geführten Einrichtung. Nie ausgeben, protokollieren oder in die Einstellungsdatei schreiben.
- Oberfläche in Deutsch und Englisch, Standard Englisch: deutscher Text im Code mit `t("…")` oder als Feld vom Typ `Text`, der englische dazu in `english.py`. Nie übersetzen: Anfragen an Zoho, die Wörter der Einstellungsdatei, Schritte und Ergebnisse im Protokoll. README, Changelog und Code-Kommentare englisch. `README.de.md` ist die deutsche Anleitung und ändert sich im selben Commit wie `README.md`. `docs/entwurf.md` und diese Datei sind deutsch.
- Jede Änderung, die ein Nutzer merkt, kommt im selben Commit nach `CHANGELOG.md` unter `Unreleased` ([Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/)). Mit einer neuen Version wird daraus ein Abschnitt mit Nummer und Datum, gleiche Nummer in `pyproject.toml` und `src/zohoterm/__init__.py`. Das Tag heißt `v` plus Nummer. Sobald das Release dazu auf GitHub erscheint, lädt `release.yml` das Paket nach PyPI, und eine Nummer lässt sich dort nur einmal vergeben. Links in `README.md` sind vollständige Adressen, weil PyPI die Datei auch zeigt.
- `site/` ist die Webseite <https://lkasdorf.github.io/zoho-books-terminal/>, englisch in `index.html`, deutsch in `de/index.html`. Was ein Nutzer merkt, kommt im selben Commit auch dort in beide Sprachen, sobald es einen Satz auf der Seite ändert oder einen neuen verdient. Mit einer neuen Version wird der Abschnitt „Neu in Version“ aus dem Changelog neu geschrieben, vorher schlägt `tests/test_site.py` an. Menüpunkte, Versionsangabe für Suchmaschinen und die Bilder aus `docs/bilder` setzt `site/build.py` ein. `pages.yml` veröffentlicht jeden Stand von `main`.

## Arbeiten

```
.venv\Scripts\python -m pytest -n 6
.venv\Scripts\python -m ruff check src tests site
.venv\Scripts\python -m ruff format src tests site
.venv\Scripts\zoho-terminal --demo
.venv\Scripts\python site\build.py _site
```

Ein neues Zoho-Modul: Eintrag in `modules.py`, erfundene Daten in `demo/data.py`, Menüpunkt in `MENU`. Eine neue Maske: `FormSpec` und Umsetzung in `forms.py`, Fall in `tests/test_forms.py`. Zu jedem neuen Text gehört der englische in `english.py`, sonst schlägt `tests/test_i18n.py` an.
