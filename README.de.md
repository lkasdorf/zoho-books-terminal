# zoho-terminal: Terminal-Oberfläche für Zoho Books und Zoho Expense

[Webseite](https://lkasdorf.github.io/zoho-books-terminal/de/) · [English](README.md)

[![PyPI](https://img.shields.io/pypi/v/zoho-terminal)](https://pypi.org/project/zoho-terminal/)
[![Tests](https://github.com/lkasdorf/zoho-books-terminal/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/lkasdorf/zoho-books-terminal/actions/workflows/tests.yml)

zoho-terminal ist eine Terminal-Oberfläche (TUI) für die Buchhaltung in Zoho Books und die Mitarbeiterauslagen in Zoho Expense, für eine oder mehrere Firmen und ganz mit der Tastatur bedienbar. Damit lassen sich Angebote, Aufträge, Rechnungen, Bestellungen, Eingangsrechnungen, Ausgaben, Zahlungen und Journale erfassen und ändern, Projekte mit Aufgaben und Sätzen anlegen, Arbeitszeiten wochenweise eintragen und als Rechnung abrechnen, Artikel pflegen, den Kontoauszug der Bank einlesen, seine Umsätze zuordnen, den Endsaldo abstimmen und Berichte wie Gewinn und Verlust, Bilanz und Kapitalfluss lesen. Ohne Vorschau und Bestätigung wird nichts gebucht.

Bedient wird sie mit Menünummern, Funktionstasten und Auswahlcodes vor den Zeilen, nach dem Vorbild von [odoo-terminal](https://github.com/mgielissen/odoo-terminal). Sie ist in Python mit [Textual](https://textual.textualize.io/) geschrieben, nutzt die offizielle API von Zoho, läuft unter Windows und Linux und spricht Deutsch und Englisch. Sie ist ein Programm für Menschen an der Tastatur, kein Befehlszeilenwerkzeug (CLI) für Skripte. Eine [Demo mit erfundenen Daten](#demo-ohne-zoho-konto-ausprobieren) läuft ohne Zoho-Konto.

![Hauptmenü von zoho-terminal, einer Terminal-Oberfläche für Zoho Books, mit Verlauf von Bank und Kasse](docs/bilder/menue.de.png)

Ein privates Projekt, das nicht zu Zoho gehört und von Zoho weder geprüft noch unterstützt wird. Zoho, Zoho Books und Zoho Expense sind Marken der Zoho Corporation.

## Installieren

Am einfachsten geht es mit [uv](https://docs.astral.sh/uv/getting-started/installation/), das auch ein passendes Python mitbringt:

```
uv tool install zoho-terminal
```

Mit einem eigenen Python ab 3.11 geht es auch mit `pipx install zoho-terminal`. Eine neuere Version holt `uv tool upgrade zoho-terminal` oder `pipx upgrade zoho-terminal`. Was sich geändert hat, steht unter [Releases](https://github.com/lkasdorf/zoho-books-terminal/releases).

## Demo ohne Zoho-Konto ausprobieren

```
zoho-terminal --demo
```

Das startet einen nachgebauten Zoho-Server auf dem eigenen Rechner mit erfundenen Daten. Alles lässt sich gefahrlos ausprobieren, auch das Buchen. Ein Zoho-Konto ist dafür nicht nötig. Mit uv geht es sogar ohne Installation: `uvx zoho-terminal --demo`.

Das Programm startet auf Englisch. F2 in der Firmenauswahl oder im Hauptmenü stellt es auf Deutsch um. Texte und Bilder in dieser Anleitung zeigen die deutsche Oberfläche.

## Mit dem eigenen Zoho Books verbinden

Dafür braucht es ein Konto bei Zoho Books und einen eigenen API-Zugang. Den Zugang gibt Zoho kostenlos, das Einrichten dauert ein paar Minuten:

```
zoho-terminal setup
```

Der Befehl führt durch alle Schritte und sagt jeweils, was einzugeben ist:

1. **Region:** die Endung der Adresse, unter der Zoho Books im Browser läuft, zum Beispiel `zoho.eu`.
2. **API-Zugang anlegen:** in der [API Console von Zoho](https://api-console.zoho.com) einen „Self Client“ erstellen. Unter „Client Secret“ stehen Client ID und Client Secret, beides kommt ins Terminal.
3. **Code erzeugen:** im selben Self Client unter „Generate Code“ den Scope einfügen, den das Programm nennt, und den Code ins Terminal kopieren. Der Scope lautet `ZohoBooks.fullaccess.all`, mit Zoho Expense zusätzlich `ZohoExpense.fullaccess.ALL`. Der Code gilt nur wenige Minuten.
4. **Firma wählen:** Name, Organisationsnummer und Währung holt das Programm selbst. Danach fragt es nach zwei Wörtern:
   - **Kürzel:** steht für die Firma beim Start und bei der Freigabe. Das Programm schlägt das erste Wort des Firmennamens vor, zum Beispiel `MUSTER`.
   - **Wort zum Bestätigen von Buchungen:** wird bei jeder Buchung eingetippt. Enter übernimmt das Kürzel, es kann aber auch ein anderes sein, zum Beispiel `GO`. Später lässt es sich in den Einstellungen (8.8) ändern.
5. **Lesen freigeben:** das Kürzel einmal eintippen. Danach öffnet `zoho-terminal` die eigenen Bücher.

Der Zugang landet im Passwortspeicher des Rechners: Anmeldeinformationsverwaltung unter Windows, Secret Service (GNOME-Schlüsselbund, KWallet) unter Linux. Gibt es keinen, etwa in WSL oder auf einem Server, fragt das Programm, ob es ihn unverschlüsselt in eine Datei legen darf, die nur der eigene Benutzer lesen kann. Verschickt wird er nur an Zoho.

Wer den Zugang wieder loswerden will, löscht den Self Client in der API Console.

### Freigabe je Rechner

Jede Firma ist zuerst gesperrt. Solange sie es ist, liest das Programm weder den Zugang noch fragt es Zoho.

```
zoho-terminal release muster read
zoho-terminal release muster write
zoho-terminal release muster locked
zoho-terminal release
```

Die letzte Zeile zeigt den Stand. Zum Freigeben ist das Firmenkürzel einzutippen. Dieselben Befehle gibt es auf Deutsch: `einrichten`, `freigabe` und die Stufen `gesperrt`, `lesen` und `schreiben`. Beide Schreibweisen gelten in jeder Sprache.

### Zugang aus Proton Pass

Statt im Passwortspeicher kann der Zugang auch in [Proton Pass](https://proton.me/pass) liegen, zum Beispiel für mehrere Personen mit einem gemeinsamen Tresor. Das Programm liest ihn dann bei jedem Start über `pass-cli` und speichert ihn nicht.

1. `pass-cli` installieren und einmal mit `pass-cli login` anmelden. Auf einem Linux-Rechner ohne Schlüsselbund hilft `PROTON_PASS_KEY_PROVIDER=fs`.
2. Je Firma einen Eintrag mit den Feldern `Client ID`, `Secret` und `Refresh Token` anlegen.
3. [firmen.beispiel.toml](firmen.beispiel.toml) kopieren, Organisationsnummer, Kürzel, Region, Tresor und Eintrag ausfüllen und übernehmen:

   ```
   zoho-terminal setup meine-firmen.toml
   ```

Geheimnisse gehören nicht in diese Datei. Dieser Befehl gibt nie eine Firma frei. Zeigt eine schon freigegebene Firma danach auf andere Bücher oder einen anderen Zugang, ist sie wieder gesperrt.

### Logo

Mit `logo = "muster.ans"` in dieser Datei oder bei der Firma in `config.toml` zeigt das Programm beim Start und im Hauptmenü ein Logo, wenn das Fenster groß genug dafür ist. Die Bilddatei enthält Text mit ANSI-Farben. In der Vorlage zählt ihr Pfad ab der Vorlage, in `config.toml` steht er vollständig. [chafa](https://hpjansson.org/chafa/) macht sie aus einem Bild:

```
chafa -f symbols --symbols half -s 48x24 logo.png > muster.ans
```

## Bedienung

| Eingabe im Menü | Wirkung |
|---|---|
| `2.1` | öffnet Eingangsrechnungen |
| `2.1 Hafen` | öffnet sie mit dem Suchwort |
| `2.1+` | erfasst eine neue |
| `Kontenplan` | öffnet den passenden Menüpunkt |
| anderes Wort | sucht in allen wichtigen Bereichen |

| Taste | Ersatz | Wirkung |
|---|---|---|
| F1 | | Hilfe |
| F2 | Strg+S | Vorschau, Übernehmen, Ändern |
| F3 | | Menü |
| F4 | | Auswahl zum Feld, Dateien für einen Beleg, Notiz in der Zeiterfassung, Ansicht des Hauptmenüs |
| F5 | Strg+R | neu laden |
| F6 | | neuer Datensatz, neue Zeile, neue Aufgabe eines Projekts, neuer Kurs einer Währung, Beleg anhängen |
| F7 | Strg+F | suchen, filtern, sortieren, Zeitraum, Vorwoche in der Zeiterfassung |
| S | | nach einer Spalte sortieren, in Listen und Berichten |
| F8 | Strg+B | weitere Zeilen laden, Zeile entfernen, alle markieren, Folgewoche in der Zeiterfassung |
| F9 | Strg+A | Aktionen zum Datensatz |
| F10 | Strg+T | Belege, in Masken die Zwischenablage |
| F11 | Strg+W | alle Felder, technische Ansicht |
| F12 | Esc | zurück |
| Strg+G | | Suche überall |
| Strg+E | | Export nach Excel oder CSV |
| Strg+Q | | Ende |

Die Ersatztasten sind für Terminals gedacht, die eine Funktionstaste selbst brauchen. Windows Terminal schaltet zum Beispiel mit F11 auf Vollbild, deshalb steht dort Strg+W in der Fußzeile.

**Codes vor den Zeilen:** `2` Ändern, `3` Kopieren, `4` Löschen, `5` Anzeigen, `6` Kontoübersicht (nur bei Kunden und Lieferanten), `7` Mail senden (nur bei Rechnungen, Angeboten, Aufträgen, Gutschriften für Kunden und Bestellungen), `8` Belege, `9` Erinnern (nur bei offenen Rechnungen), `A` in einen Auftrag umwandeln (nur bei Angeboten), `B` In Bericht legen (nur bei Auslagen in Zoho Expense), `E` Erstatten (nur bei offenen Gutschriften und genehmigten Expense-Berichten), `N` für den nächsten Monat anlegen (nur bei Journalen), `R` in eine Rechnung (Angebote und Aufträge) oder Eingangsrechnung (Bestellungen) umwandeln, `V` Verrechnen (nur bei offenen Gutschriften, Vorschüssen und Expense-Berichten), `Z` Zuordnen (nur bei offenen Bankumsätzen), `X` Markieren. Mehrere Zeilen lassen sich vorbelegen, Enter arbeitet sie von oben ab. Summen und Export nehmen nur die markierten Zeilen, wenn es welche gibt. Stornierte Belege zählen in den Summen nicht mit.

**Eingaben:** Datum als `h` (heute), `g` (gestern), `+7`, `-3`, `25`, `2512` oder `25.12.26`. `m` und `e` sind der erste und der letzte Tag des Monats, `j` und `r` die des Jahres. Wie in QuickBooks gehen `+` und `-` von dem Tag im Feld einen Tag weiter oder zurück, `m` und danach `-` ergibt also den letzten Tag des Vormonats. `+7` und `-3` zählen ab heute. Beträge als `1.234,56` oder `1234.56`, auch als Rechnung (`700*0,95`). `1.234` wird abgelehnt, weil es zwei Bedeutungen hat.

### Sprache

F2 in der Firmenauswahl oder im Hauptmenü wechselt zwischen Englisch und Deutsch, ebenso der Menüpunkt 8.6. Die Wahl wird gespeichert (`sprache = "de"` oder `"en"` in `config.toml`). Ohne Angabe ist es Englisch.

| | Englisch | Deutsch |
|---|---|---|
| Datum | `2026-12-25` | `25.12.2026` |
| Buchstaben für heute, gestern | `t`, keiner (`-1`) | `h`, `g` |
| Buchstaben für Anfang und Ende des Monats | `m`, `h` | `m`, `e` |
| Buchstaben für Anfang und Ende des Jahres | `y`, `r` | `j`, `r` |
| Betrag | `1,234.56` | `1.234,56` |
| Löschen bestätigen | `MUSTER DELETE` | `MUSTER LÖSCHEN` |
| Trotz Dublette buchen | `MUSTER DUPLICATE` | `MUSTER DOPPELT` |
| Mail senden | `MUSTER SEND` | `MUSTER SENDEN` |
| CSV | Komma, Dezimalpunkt | Strichpunkt, Dezimalkomma |

Davon abgesehen gehen Eingaben in beiden Sprachen gleich, bei `05/06/26` steht immer der Tag vorn. Namen und Texte aus Zoho bleiben, wie sie dort stehen, ebenso die Schlüsselwörter in der Einstellungsdatei und im Buchungsprotokoll.

### Einstellungen

Der Menüpunkt 8.8 zeigt die Einstellungen des Programms. Die Nummer oder Enter ändert eine, und die Änderung gilt sofort und beim nächsten Start.

| Einstellung | Wirkung |
|---|---|
| Ordner für Belege | hier beginnt die Dateiauswahl, wenn du einen Beleg anhängst, für alle Firmen oder mit einem eigenen Ordner je Firma |
| Ordner für Exporte | hier landen Exporte, gespeicherte Belege, PDF und Bilder aus der Zwischenablage |
| Sprache | Englisch oder Deutsch, wie F2 im Hauptmenü |
| Ansicht des Hauptmenüs | welche der beiden Ansichten ein großes Fenster zeigt, wie F4 im Hauptmenü |
| Bestätigungswort | das Wort, das Buchungen bestätigt, eines je Firma, zum Beispiel `GO`. Ohne Wahl ist es das Kürzel der Firma |

Bei einem Ordner öffnet Enter die Ordner der Liste, und F2 nimmt den geöffneten. Auch ein Pfad lässt sich eintippen oder einfügen. Entf nimmt die Wahl zurück: Belege beginnen dann wieder im zuletzt benutzten Ordner, Exporte gehen in die Downloads. Bei einem Wort gilt nach Entf oder mit einem leeren Feld wieder das Kürzel. Der Bildschirm nennt auch die Einstellungsdatei, den Ordner des Buchungsprotokolls und die Freigaben. Diese ändern sich nur in `config.toml` und mit `zoho-terminal freigabe`. In der Vorführung wird die Wahl eines Ordners oder Wortes nicht gespeichert.

Das Kürzel schützt davor, in der falschen Firma zu buchen. Wählst du für mehrere Firmen dasselbe Wort, weist das Programm darauf hin, und die Vorschau nennt vor dem Wort die Firma. `LÖSCHEN`, `DOPPELT` und `SENDEN` kommen weiter zu deinem Wort dazu, und die Freigabe in der Konsole fragt weiter nach dem Kürzel.

## Was geht und was nicht

| Bereich | Ansehen | Erfassen | Ändern | Löschen |
|---|---|---|---|---|
| Rechnungen, Angebote, Aufträge, Gutschriften, Bestellungen, Eingangsrechnungen, Lieferantengutschriften, Ausgaben, Journale | ja | ja | ja | ja |
| Wiederkehrende Rechnungen, Eingangsrechnungen und Ausgaben | ja | ja | ja, auch anhalten und fortsetzen | ja |
| Kunden, Lieferanten | ja | ja | ja | ja |
| Zahlungseingänge und Zahlungsausgänge | ja | ja | ja, Kontakt und Währung bleiben | ja |
| Umbuchungen, Privatentnahmen und andere Einnahmen | ja | ja | ja | ja |
| Bankumsätze | ja | aus einer Datei einlesen, zuordnen, verbuchen, ausschließen | Zuordnung lösen | nur den letzten Kontoauszug als Ganzes |
| Abstimmungen eines Kontos | ja | ja | nein | nur die letzte |
| Auslagen in Zoho Expense | ja | ja, in einen Bericht, der nicht eingereicht ist | ja, bis der Bericht eingereicht ist | nein, in Zoho selbst |
| Berichte in Zoho Expense | ja | ja, auch einreichen, zurückholen, genehmigen, zurückweisen und erstatten | ja, bis der Bericht eingereicht ist | ja, bis der Bericht eingereicht ist |
| Vorschüsse in Zoho Expense | ja | ja, auch einreichen, zurückholen, genehmigen, zurückweisen, mit einem Bericht verrechnen und die Rückzahlung erfassen | ja, bis der Vorschuss eingereicht ist | ja, bis der Vorschuss eingereicht ist |
| Reisen in Zoho Expense | ja | ja, auch einreichen, zurückholen, genehmigen, zurückweisen, abschließen und stornieren | ja, bis die Reise eingereicht ist | ja, bis die Reise eingereicht ist |
| Projekte mit ihren Aufgaben und Mitarbeitern | ja | ja | ja, auch stilllegen und aktivieren | ja, solange keine Stunden gebucht sind |
| Artikel | ja | ja | ja, auch stilllegen und aktivieren, ohne Lagerartikel, Varianten und Kombiartikel | ja, wenn sie auf keinem Beleg stehen |
| Anlagen | ja | ja, auch Abschreibung starten, verkaufen, ausbuchen und stornieren | ja, solange sie Entwürfe sind | ja, Entwürfe und stornierte |
| Anlagenarten | ja | ja | ja | ja, wenn es keine Anlagen dieser Art gibt |
| Konten im Kontenplan | ja | ja | ja, auch stilllegen und aktivieren | ja, solange nichts darauf gebucht ist |
| Wechselkurse einer Währung | ja | ja | ja | ja |
| Steuersätze | ja | ja | ja, ohne Steuergruppen | ja, wenn sie auf keinem Beleg stehen |
| Stunden in der Zeiterfassung | ja | ja, auch als Rechnung | ja, bis sie abgerechnet sind | ja, bis sie abgerechnet sind |
| Benutzer | ja | nein, in Zoho selbst | nur aktivieren und deaktivieren | nein, in Zoho selbst |
| Alles andere im Menü | ja | nein | nein | nein |

**Sortieren:** `S` zeigt die Spalten zur Auswahl, ein Klick auf die Überschrift geht auch. Das gilt für alle Listen und Berichte, auch für Suche, Belege und Protokoll. Beträge und Daten beginnen mit dem größten und neuesten, Texte mit A. Dieselbe Spalte noch einmal dreht die Reihenfolge um, der Pfeil in der Überschrift zeigt sie an. Leere Felder stehen unten, Summen, Anfangs- und Endbestand bleiben an ihrem Platz. Der Export hat dieselbe Reihenfolge.

- In Berichten mit Abschnitten, zum Beispiel Gewinn und Verlust oder Bilanz, werden die Konten innerhalb ihres Abschnitts sortiert.
- Im Kontoauszug und in der Kontoübersicht ist der Saldo auch nach dem Sortieren der Stand nach der jeweiligen Buchung.
- „Ursprüngliche Reihenfolge“ am Ende der Auswahl stellt einen Bericht wieder her.
- Hat eine Liste weitere Zeilen (F8), sortiert Zoho nach Datum, Name oder Betrag. Für alle anderen Spalten, auch „Offen“, lädt das Programm erst die fehlenden Zeilen, das dauert bei langen Listen etwas.

**Fälligkeiten (3.4):** alle offenen Eingangsrechnungen („Zu zahlen“) und Rechnungen („Zu erhalten“) nach Fälligkeit, Entwürfe nicht. F9 erfasst die Zahlung, der Code `9` erinnert den Kunden, F7 wählt eine Seite oder einen Zeitraum der Fälligkeit. Die Spalte „Erinnert“ nennt den Tag der letzten Erinnerung. Die Liste lädt immer alle Belege beider Seiten, das ist je 200 Belege ein Zoho-Abruf.

**Kontoauszug (3.5):** alle Bewegungen eines Bankkontos, einer Kasse oder Kreditkarte mit laufendem Saldo, also auch Gehälter und Umbuchungen. Enter in der Liste der Bankkonten (3.1) öffnet ihn ebenso. Er beginnt mit dem Vormonat, F7 ändert den Zeitraum, F4 das Konto, Enter öffnet die Buchung. Zoho nennt nur den heutigen Stand, das Programm rechnet von dort zurück und vergleicht den Anfangsbestand mit der Bilanz des Vortags. Bei Konten in Fremdwährung geht dieser Vergleich nicht. Bei Kreditkarten heißt ein Minus Schulden. Kursanpassungen ohne Betrag stehen nicht im Auszug. Bankumsätze, die in Zoho noch nicht verbucht sind, fehlen ebenfalls, das Programm nennt ihre Zahl. Die Liste 3.6 zeigt sie.

**Bankabgleich (3.6):** was die Bank an Zoho gemeldet hat (über die Bankverbindung oder einen eingelesenen Kontoauszug) und noch niemand verbucht hat, aus allen Konten, das Älteste oben. F7 sucht, wählt einen Zeitraum und zeigt auch die ausgeschlossenen Umsätze. In der Liste 3.1 zeigt F9 „Offene Bankumsätze“ die eines Kontos. Das Öffnen kostet einen Zoho-Abruf für die Konten und einen je Konto mit offenen Umsätzen.

- **Zuordnen:** Enter oder der Code `Z` zeigt die Buchungen, die Zoho zum Umsatz vorschlägt, mit dem Cursor auf der passenden. Enter ordnet sie zu. Gehört ein Umsatz zu mehreren Buchungen, markierst du sie mit `X`. Das Programm nimmt nur an, was zusammen den Umsatz ergibt. F8 zeigt statt der Vorschläge alle Buchungen des Kontos.
- **Offene Rechnung:** Auch die schlägt Zoho vor, sie braucht aber erst eine Zahlung. Enter öffnet die Maske dafür, Rechnung, Datum, Betrag und Referenz sind ausgefüllt.
- **Neue Buchung:** F6 fragt, was der Umsatz ist. Ein Ausgang wird Ausgabe, Zahlungsausgang, Umbuchung oder Privatentnahme, ein Eingang wird Zahlungseingang, Umbuchung oder andere Einnahme, zum Beispiel Zinsen. Konto, Datum, Betrag und Referenz kommen aus dem Umsatz. Eine Ausgabe lässt sich auf mehrere Positionen verteilen. Hat die Bank von einem Eingang Gebühren einbehalten, gehören sie in das Feld Bankgebühr.
- **Ausschließen:** F9 nimmt einen Umsatz aus den offenen heraus, ohne etwas zu buchen, zum Beispiel wenn die Bank ihn doppelt gemeldet hat. F7 mit dem Status „ausgeschlossen“ zeigt ihn, F9 öffnet ihn wieder.
- **Lösen:** F9 „Zuordnung zum Bankumsatz lösen“ in der Liste 3.2. Buchungen, die es vorher schon gab, bleiben stehen, und der Umsatz ist wieder offen. Eine Buchung, die aus dem Umsatz entstanden ist, löscht Zoho dabei, die Bestätigung lautet deshalb `MUSTER LÖSCHEN`. Mit `X` markierst du mehrere Buchungen, F9 löst sie dann mit einer Vorschau und einer Bestätigung. Das Programm sendet sie einzeln, liest jede zurück und hält bei der ersten an, die nicht sauber durchgeht.

Eine neue Buchung muss genau das ergeben, was die Bank bewegt hat. Zahlt ein Konto in der Währung der Bücher eine Fremdwährung oder nimmt es sie ein, gibst du den Betrag in dieser Währung an, der Kurs ergibt sich aus dem Umsatz. Die Vorschau warnt, wenn er weit von dem in Zoho entfernt ist. Auf einem Konto in Fremdwährung gehen hier nur Buchungen in dessen Währung. Zoho beantwortet diese Aufrufe ohne Datensatz. Das Programm prüft deshalb unmittelbar vor dem Senden, ob der Umsatz noch offen ist, und sucht danach, was aus ihm geworden ist.

**Kontoauszug einlesen (3.7, oder F9 an einem Konto in der Liste 3.1):** liest die CSV-Datei, die die Bank zum Herunterladen anbietet, und bringt ihre Umsätze nach Zoho. Dort warten sie in 3.6. Zuerst wählst du das Konto, dann die Datei. Spalten, Reihenfolge von Tag und Monat und Dezimalzeichen findet das Programm selbst. F7 zeigt, was es genommen hat, und ändert es, zum Beispiel wenn eine Karte ihre Ausgaben ohne Minus aufführt. Zeilen ohne Datum oder Betrag, etwa eine Summe, bleiben weg, und das Programm sagt es. Dateien von Excel und PDF lassen sich nicht lesen.

- **Schon vorhanden:** Jeder Umsatz wird mit dem verglichen, was Zoho zu diesem Konto hat, ob offen, ausgeschlossen oder verbucht. Was schon da ist, ist nicht markiert und bleibt draußen. Eine Buchung zählt, wenn der Betrag derselbe ist und der Tag höchstens 5 Tage abweicht. `X` markiert einen Umsatz oder nimmt ihn heraus, F8 markiert alle oder keinen. Der Vergleich kostet drei Zoho-Abrufe, bei einem Konto mit vielen Bewegungen mehr.
- **Einlesen:** Enter oder F2 öffnet die Vorschau, und ein Aufruf sendet alle markierten Umsätze. Zoho lehnt manche Zeichen ab, deshalb gehen die Texte ohne Sonderzeichen hinaus (aus `ü` wird `ue`) und mit höchstens 100 Zeichen. Zoho antwortet ohne die Umsätze. Das Programm prüft deshalb unmittelbar vor dem Senden, dass inzwischen keiner davon angekommen ist, und danach, dass alle da sind und Eingang und Ausgang stimmen.
- **Zurücknehmen:** F9 „Letzten Kontoauszug zurücknehmen“ in der Liste 3.1 löscht den letzten eingelesenen Kontoauszug eines Kontos, mit `MUSTER LÖSCHEN`. Sind Umsätze daraus schon zugeordnet oder verbucht, nennt die Vorschau ihre Zahl, denn Zoho dokumentiert nicht, was aus diesen Buchungen wird. Besser vorher in 3.2 die Zuordnung lösen.

**Konto abstimmen (3.8, oder F9 an einem Konto in der Liste 3.1):** vergleicht die Buchungen in Zoho mit dem Endsaldo des Kontoauszugs, Zeitraum für Zeitraum. Der Bildschirm zeigt, was bisher abgestimmt ist. F6 beginnt den nächsten Zeitraum. Er fängt am Tag nach dem letzten an, und du gibst seinen letzten Tag und den Endsaldo des Kontoauszugs ein, bei einer Kreditkarte den Betrag, der geschuldet wird.

- **Buchungen:** Die Liste zeigt alle Buchungen bis zu diesem Tag, die noch nicht abgestimmt sind. Das Programm markiert die, mit denen der Endsaldo aufgeht, zuerst solche mit einem Bankumsatz dahinter. `X` und F8 ändern die Auswahl, und die Zeile darunter nennt die Differenz. Die Vorschau öffnet erst, wenn nichts mehr fehlt, denn etwas anderes nimmt Zoho nicht an.
- **Warnungen:** Dass es aufgeht, beweist noch nicht, dass das Konto stimmt. Die Vorschau nennt deshalb Bankumsätze, die noch nicht verbucht sind, Buchungen, die offen bleiben, und einen Saldo in Zoho, der nicht zum Kontoauszug passt.
- **Zurücknehmen:** F8 nimmt die letzte Abstimmung zurück, mit `MUSTER LÖSCHEN`. Ihre Buchungen bleiben und sind wieder offen. Zoho macht das nur bei der letzten, frühere folgen also eine nach der anderen.

Das Öffnen kostet etwa vier Zoho-Abrufe, mehr bei über 200 Bewegungen seit der letzten Abstimmung. Die Vorschau kostet einen weiteren je Zahlung, weil Zoho Zahlungen unter der Nummer der Rechnung haben will, die sie bezahlen.

**Kontoübersicht (1.7 für einen Kunden, 2.11 für einen Lieferanten):** Rechnungen, Gutschriften und Zahlungen eines Kontakts nach Datum, mit dem Betrag, der nach jeder Buchung offen war. „Offen“ und „Fällig“ stehen bei Rechnungen, die heute noch nicht ganz bezahlt sind. In den Listen 1.6 und 2.4 öffnet der Code `6` die Übersicht, sonst F9. Sie beginnt mit den letzten 12 Monaten, F7 ändert den Zeitraum, F4 den Kontakt, Enter öffnet die Buchung. Ausgaben an einen Lieferanten sind sofort bezahlt und stehen in einer eigenen Spalte, sie ändern den Saldo nicht. Die Spalte „Ausgleich“ enthält alles, was eine Schuld mindert, die Zeile darunter nennt Zahlungen, Gutschriften, Erstattungen und Ausbuchungen getrennt. Entwürfe und Stornos zählen nicht.

Das Programm vergleicht den Saldo mit dem offenen Betrag in Zoho. Weicht er ab, sucht es die Erstattungen der Gutschriften und zeigt jede mit Datum und Nummer der Gutschrift. Weicht er bei einem Kunden dann noch ab, sucht es die Ausbuchungen und zeigt jede mit Datum und Rechnungsnummer. Das Datum kommt vom Konto „Bad Debt“, der Betrag aus der Rechnung. Heißt das Konto anders, findet das Programm sie nicht. Abzüge, Journale und zurückgezahlte Zahlungen nennt Zoho in seinen Listen nicht: Was dann noch fehlt, steht in einer Zeile „Ohne Datum“ vor dem Endbestand, dazu eine Warnung. Die Übersicht kostet bei einem Kunden vier, bei einem Lieferanten fünf Zoho-Abrufe, bei mehr als 200 Belegen einer Art mehr. Die Suche nach Erstattungen kostet einen weiteren, die nach Ausbuchungen zwei und einen je ausgebuchter Rechnung.

**Zahlungsverhalten (1.8):** wie lange jeder Kunde zum Zahlen braucht, der langsamste oben. „Dauer“ zählt die Tage ab Rechnungsdatum, „Verzug“ die ab der Fälligkeit, beides im Durchschnitt; ein Minus heißt, dass er früher zahlt. „Letzte 3“ steht da, wenn es mehr als drei bezahlte Rechnungen gibt, und zeigt, ob es besser oder schlechter wird. „Höchster“ ist der längste Verzug, „Pünktlich %“ der Anteil, der bis zur Fälligkeit bezahlt war. Enter zeigt die einzelnen Rechnungen eines Kunden, noch einmal Enter öffnet die Rechnung.

Es zählen die Rechnungen, deren letzte Zahlung im Zeitraum liegt, zuerst die letzten 12 Monate, F7 ändert ihn. Bei Teilzahlungen gilt also der Tag der letzten, ein ausgebuchter Rest ändert daran nichts. Offene Rechnungen gehen nicht in den Durchschnitt ein: Wer gar nicht zahlt, fällt nur in den Spalten „Offen“ und „Überfällig“ auf, und die gelten immer für heute. Der Bericht kostet je 200 Rechnungen einen Zoho-Abruf.

**Geldausgänge (2.9):** Ausgaben und Zahlungsausgänge in einer Liste, nach Datum. Beim Öffnen sind das zwei Zoho-Abrufe. Was nur als Journal oder direkt in der Bank gebucht ist, etwa Gehälter oder Umbuchungen, steht dort nicht.

**Fehlende Belege (2.10):** alle Ausgaben und Eingangsrechnungen, an denen in Zoho keine Datei hängt, das Neueste oben. Stornierte Rechnungen fehlen. Die Liste beginnt mit den letzten 12 Monaten, F7 ändert den Zeitraum, wählt eine Seite oder sortiert nach Konto. F10 oder der Code `8` fragt gleich nach der Datei, danach verschwindet die Zeile. Ist inzwischen ein Beleg da, zeigt das Programm ihn, statt nach einem neuen zu fragen. Ob eine Buchung überhaupt einen Beleg braucht, etwa eine Bankgebühr, weiß das Programm nicht. Journale, Zahlungen und Auslagen aus Zoho Expense stehen nicht in der Liste. Sie kostet je 200 Buchungen des Zeitraums einen Zoho-Abruf.

F9 zeigt zu jedem Datensatz, was mit ihm möglich ist. Es gilt für die mit `X` markierte Zeile, ohne Markierung für die unter dem Balken. Mehrere markierte Zeilen auf einmal gehen bei Bankumsätzen: die Zuordnung lösen in 3.2, ausschließen und wieder öffnen in 3.6. Dazu gehören Statuswechsel (zum Beispiel Stornieren, ein Angebot als angenommen markieren, einen Auftrag öffnen, eine Bestellung stornieren oder eine wiederkehrende Rechnung anhalten), die Zahlung zu einer offenen Rechnung, die Umwandlung eines Angebots in einen Auftrag oder eine Rechnung, eines Auftrags in eine Rechnung oder einer Bestellung in eine Eingangsrechnung, die Gutschrift zu einer Rechnung oder Eingangsrechnung, das Verrechnen und Erstatten einer Gutschrift und der Weg zurück, Belege, das PDF einer Rechnung, eines Angebots, eines Auftrags, einer Gutschrift oder einer Bestellung, der Versand per Mail und die Zahlungserinnerung.

Wurde eine Rechnung versehentlich als versendet markiert, machen „Stornieren“ und danach „Storno aufheben, wieder Entwurf“ sie wieder zum Entwurf. Trägt eine Rechnung oder ein Angebot ein Datum in der Zukunft, fragt die Vorschau vor dem Markieren als versendet nach.

**Rechnung per Mail (Code `7` in der Liste 1.1, oder F9):** Zoho bereitet die Mail nach seiner Vorlage vor und versendet sie auch. Das Programm zeigt Empfänger, Kopie, Betreff und Text. Empfänger, Kopie und Betreff lassen sich ändern, F4 bietet die Ansprechpartner des Kunden an. Der Text kommt immer aus der Vorlage in Zoho. „Belege mitsenden“ schickt die Dateien mit, die an der Rechnung hängen, vorbelegt mit der Einstellung der Rechnung in Zoho. Hängt keine daran, fehlt die Zeile. Die Vorschau nennt auch Absender und Anhänge, das Bestätigungswort ist `MUSTER SENDEN`. Im Lesemodus geht alles bis zur Vorschau. Ein Entwurf wird mit dem Versand gültig, die Vorschau warnt davor. Danach prüft das Programm, ob Zoho die Rechnung als versendet führt. Ging sie schon früher per Mail hinaus, beweist das nichts, dann zählt nur die Antwort von Zoho.

**Angebot per Mail (Code `7` in der Liste 1.2, oder F9):** läuft wie der Versand einer Rechnung. Ein Entwurf gilt danach als versendet, gebucht wird nichts. Die Vorschau nennt den letzten Tag des Angebots und warnt, wenn er vorbei ist oder das Angebot schon angenommen, abgelehnt oder abgerechnet ist.

**Auftrag per Mail (Code `7` in der Liste 1.9, oder F9):** läuft wie der Versand einer Rechnung. Ein Entwurf ist danach offen, gebucht wird nichts. Die Vorschau nennt den Liefertermin und warnt, wenn er vorbei ist oder es zu dem Auftrag schon eine Rechnung gibt. Ein stornierter Auftrag wird nicht versendet.

**Gutschrift per Mail (Code `7` in der Liste 1.4, oder F9):** läuft wie der Versand einer Rechnung, aber ohne Belege. Zoho führt zu jeder Gutschrift eine Liste der versendeten Mails. Das Programm warnt, wenn schon eine hinausging, und sucht danach die neue in dieser Liste. Für Lieferantengutschriften kennt Zoho keine Mail.

**Bestellung per Mail (Code `7` in der Liste 2.6, oder F9):** läuft wie der Versand einer Rechnung und geht an den Lieferanten, F4 bietet seine Ansprechpartner an. Ein Entwurf ist danach offen, gebucht wird nichts. Die Vorschau nennt den Liefertermin und warnt, wenn es zu der Bestellung schon eine Rechnung gibt. Eine stornierte Bestellung wird nicht versendet.

**Zahlungserinnerung (Code `9` in den Listen 3.4 und 1.1, oder F9):** geht nur bei offenen Rechnungen und läuft wie der Versand einer Rechnung, mit eigener Vorlage in Zoho, Vorschau und dem Wort `MUSTER SENDEN`. Mehrere Rechnungen lassen sich mit `9` vorbelegen, jede bekommt ihre eigene Vorschau. Die Vorschau nennt den offenen Betrag, die Tage seit der Fälligkeit und wie oft schon erinnert wurde. Sie warnt, wenn die Rechnung noch nicht überfällig ist, wenn die letzte Erinnerung weniger als eine Woche her ist und wenn Zoho von selbst wieder erinnern wird. Danach prüft das Programm, ob Zoho eine Erinnerung mehr zählt.

**Zahlung ändern (Code `2` in den Listen 1.3 und 2.3, oder F9):** Die Maske öffnet sich mit den Rechnungen, die mit der Zahlung beglichen sind. Jeder Betrag lässt sich ändern, Rechnungen lassen sich herausnehmen und mit F6 andere dazunehmen. Was die Zahlung bisher beglichen hat, zählt in der Maske wieder als offen. Die Vorschau zeigt neben jeder Rechnung den bisherigen Betrag und nennt die, die nicht mehr bezahlt sind. Was übrig ist, bleibt als Guthaben des Kontakts stehen. Kontakt und Währung lassen sich nicht ändern, dafür die Zahlung löschen und neu erfassen. Ist ein Teil zurückgezahlt, muss mindestens so viel ohne Rechnung bleiben.

**Umbuchung ändern und löschen (Codes `2` und `4` in der Liste 3.2, oder F9):** geht bei Umbuchungen, Zahlungen einer Kreditkarte, Privatentnahmen und anderen Einnahmen, etwa Zinsen oder Einlagen. Ausgaben, Zahlungen und Journale stehen auch in dieser Liste, werden aber in ihrer eigenen geändert, und das Programm nennt sie. Löschen geht nur, wenn hinter der Buchung kein Bankumsatz steht. Gibt es einen, zuerst mit F9 die Zuordnung lösen. Ändern sich Betrag oder Konto einer Buchung mit Bankumsatz, bittet die Vorschau darum, danach im Bankabgleich nachzusehen, denn Zoho dokumentiert nicht, was aus dem Umsatz wird.

**Auslage ändern (Code `2` in der Liste 7.1, oder F9):** geht, bis der Bericht eingereicht ist. Berechenbar, Kunde, Projekt, Teilnehmer und andere Zusatzfelder bleiben, wie sie sind. Fahrten nach Kilometern werden in Zoho selbst erfasst und geändert.

**Wer eine Auslage bezahlt hat:** Das Feld „Erstattungsfähig“ beginnt mit „ja“, jemand hat privat bezahlt und bekommt das Geld zurück. Bei „nein“ hat die Firma selbst bezahlt. Dann erscheint das Feld „Bezahlt über“ und fragt nach ihrem Bank-, Kassen- oder Kartenkonto, und der Bericht zählt den Betrag nicht unter „Zu erstatten“. Bei einer erstattungsfähigen Auslage wählt Zoho das Konto selbst. Wird eine Auslage wieder erstattungsfähig, nimmt das Programm das Konto der letzten erstattungsfähigen Auslage, und die Vorschau nennt es.

**Expense-Berichte (Liste 7.2):** F6 erfasst einen neuen Bericht mit Name, Zeitraum und den Auslagen darin. Deine Auslagen aus diesen Tagen, die noch in keinem Bericht liegen, sind schon eingetragen und folgen dem Zeitraum, bis du eine Zeile änderst. F6 nimmt andere dazu, F8 nimmt eine heraus. Der neue Bericht ist ein Entwurf und bekommt seine Nummer von Zoho. Der Code `2` ändert Name, Zeitraum und Zweck, die Auslagen bleiben darin.

- **Neue Auslage:** F6 im geöffneten Bericht oder F9 daran erfasst eine Auslage, die gleich in diesen Bericht kommt. Der Bericht ist schon eingetragen, und das heutige Datum auch, wenn es in seinen Zeitraum fällt.
- **Auslagen hinzufügen:** F9 am Bericht oder der Code `B` vor den Auslagen in der Liste 7.1. `B` fragt einmal, welcher Bericht es sein soll, oder beginnt einen neuen, und legt alle mit einer Buchung hinein.
- **Auslage herausnehmen:** F9 am Bericht oder an der Auslage. Die Auslage bleibt in Zoho und kann in einen anderen Bericht.
- **Einreichen:** F9 „Einreichen“ fragt, wer den Bericht genehmigt und wer eine Kopie bekommt. Die übliche Person ist eingetragen, bei leerem Feld bestimmt Zoho sie. Die Vorschau zeigt die Auslagen und nennt, was laut Zoho gegen die Richtlinie der Firma verstößt, zum Beispiel ein fehlender Beleg. Danach sind Bericht und Auslagen gesperrt.
- **Zurückholen:** F9 „Zurückholen“, solange niemand den Bericht genehmigt hat. Danach lässt er sich ändern und neu einreichen.
- **Genehmigen:** F9 „Genehmigen“ an einem eingereichten Bericht. Die Vorschau zeigt die Auslagen, nennt die ohne Beleg und sagt, wenn Zoho auf jemand anderen wartet. Muss noch eine zweite Person genehmigen, geht der Bericht an sie weiter. F7 mit „Von mir zu genehmigen“ zeigt nur die Berichte, die auf dich warten.
- **Zurückweisen:** F9 „Zurückweisen“ fragt nach dem Grund und schickt den Bericht zurück. Zoho benachrichtigt die Person, die ihn eingereicht hat.
- **Erstatten:** Der Code `E` oder F9 an einem genehmigten Bericht fragt nach dem Tag und dem Konto, von dem das Geld kam. Der Betrag ist der des Berichts, abzüglich verrechneter Vorschüsse. Das Programm überweist nichts, es hält in Zoho nur fest, dass das Geld gezahlt ist. Ging derselbe Betrag in einem Abstand von höchstens 7 Tagen schon von diesem Konto ab, weist die Vorschau darauf hin. Sind Expense und Books verbunden, steht die Zahlung danach auch in Books. Der Umsatz der Bank gehört ihr dann in 3.6 zugeordnet und nicht neu gebucht.
- **Erstattung zurücknehmen:** F9 an einem erstatteten Bericht fragt nach dem Grund, den Zoho verlangt, und löscht diese Buchung. Der Bericht ist danach wieder genehmigt.
- **Löschen:** Der Code `4` löscht nur den Bericht, seine Auslagen bleiben.

Auf Auslagen aus anderen Tagen als denen des Berichts weist die Vorschau hin, abgelehnt werden sie nicht. Einige dieser Schritte dokumentiert Zoho nur für Entwürfe. Bei einem zurückgeholten oder zurückgewiesenen Bericht sagt die Vorschau deshalb, wo Zoho ablehnen kann. Teilerstattungen und das Zurückweisen einzelner Auslagen bleiben in Zoho selbst.

**Vorschüsse (Liste 7.5):** F6 erfasst einen Vorschuss: für wen, wie viel, von welchem Konto und für welche Reise. Du selbst bist schon eingetragen, und ein Beleg lässt sich gleich anhängen. Das Programm überweist nichts, es hält nur fest, dass das Geld gezahlt ist. F7 mit „Nicht verrechnet“ zeigt, was noch offen ist.

- **Einreichen und entscheiden:** F9 „Einreichen“, „Zurückholen“, „Genehmigen“ und „Zurückweisen“ gehen wie bei Berichten. Ändern und löschen lässt sich ein Vorschuss, bis er eingereicht ist. Genehmigt Zoho einen neuen Vorschuss sofort, etwa weil Vorschüsse keine Genehmigung brauchen, geht das, bis er mit einem Bericht verrechnet ist. Ohne Konto setzt Zoho selbst eines ein, zum Beispiel Petty Cash.
- **Mit einem Bericht verrechnen:** Der Code `V` oder F9 an einem Bericht, der nicht eingereicht ist, bietet die offenen Vorschüsse derselben Person in derselben Währung an. Von der anderen Seite fragt `V` an einem Vorschuss in der Liste 7.5 nach dem Bericht. Zoho nimmt immer den ganzen Vorschuss. Ist er größer als der Bericht, sagt die Vorschau, um wie viel. Erstattet wird danach nur noch der Rest.
- **Vom Bericht lösen:** F9 am Bericht oder am Vorschuss, solange der Bericht nicht eingereicht ist. Der Vorschuss ist danach wieder offen.
- **Rückzahlung erfassen:** F9 an einem genehmigten Vorschuss, der nicht verrechnet ist, fragt nach Tag, Konto und Grund. Zoho kennt nur die Rückzahlung des ganzen Vorschusses. Er ist danach storniert, und das lässt sich nicht zurücknehmen.

**Reisen (Liste 7.6):** F6 erfasst eine Reise mit Zweck und Budget, ins Ausland auch mit Zielland und der Angabe, ob ein Visum nötig ist. F6 in den Zeilen fügt die Abschnitte hinzu: Flug, Hotel, Auto, Zug, Bus oder Fähre, jeder mit den Feldern, die dazugehören. Flughäfen verlangt Zoho mit drei Buchstaben, Länder mit zwei. F9 reicht eine Reise ein, holt sie zurück, genehmigt sie, weist sie zurück, schließt sie ab, öffnet sie wieder, storniert sie und erfasst einen Vorschuss dazu. Ändern und löschen lässt sie sich, bis sie eingereicht ist. Nimmst du einen Abschnitt heraus, löscht Zoho ihn, und die Vorschau nennt ihn. Code 3 kopiert eine Reise mit ihren Abschnitten, die Tage trägst du neu ein. Beim Stornieren bleiben die Vorschüsse zur Reise stehen, und Zoho zeigt danach den Tag des Stornierens als Beginn und Ende. Die Abschnitte bleiben als „Stornierte Abschnitte“ sichtbar, und eine Kopie übernimmt sie.

Zoho dokumentiert davon nicht alles. Das Verrechnen eines Vorschusses, das Einreichen, Zurückholen und Wiederöffnen einer Reise und die Abschnitte einer neuen Reise gehen so hinaus, wie Zohos eigene Webseite sie schickt. In einer Testfirma hat das geklappt, nur das Zurückholen einer Reise ist nicht ausprobiert. Das Programm liest nach jedem Schritt zurück und sagt, wenn etwas nicht angekommen ist.

Eine neue Eingangsrechnung beginnt mit den Zeilen der letzten Rechnung des Lieferanten. Nur die Preise sind einzutragen, die Zeile über den Positionen nennt die Vorlage. Die Fälligkeit kommt aus dem Zahlungsziel.

Eine neue Rechnung beginnt genauso mit der letzten des Kunden: Positionen mit Projekt und Tags, Währung, Betreff, Notiz, Bedingungen und PDF-Vorlage. Preise und Kurs der alten Rechnung bleiben weg. Zusatzfelder kommen nur mit, wenn sie auf den letzten beiden Rechnungen gleich waren, eine Prüfnummer also nicht. Die Vorschau nennt, was nicht übernommen wurde, und auch, was noch wie in der letzten Rechnung dasteht, obwohl es dort neu war, etwa der Monat im Betreff. Für erfasste Zeiten gibt es den Menüpunkt 5.5.

**Belege:** Eingangsrechnungen, Bestellungen, Aufträge, Rechnungen, Ausgaben, Auslagen und Vorschüsse haben das Feld „Beleg“. Die Vorschau nennt die Datei, und deine Bestätigung gilt für beides: Erst geht die Buchung hinaus, dann wird die Datei angehängt. Lehnt Zoho die Buchung ab oder weicht das Gespeicherte ab, geht die Datei nicht mit. Bei allen anderen Datensätzen und nachträglich hängen F10 oder der Code `8` eine Datei an. Im Feld und bei dieser Frage gibt es drei Wege zur Datei:

- **F4** zeigt Ordner und Dateien, der Cursor steht auf der neuesten Datei. Enter öffnet einen Ordner oder nimmt eine Datei, die Rücktaste geht einen Ordner höher. Tippen grenzt die Liste nach Name oder Datum ein, auch ein Pfad lässt sich eintippen. Die Liste beginnt in dem Ordner aus den Einstellungen (8.8). Ohne Angabe ist es der Ordner, aus dem der letzte Beleg kam, beim ersten Mal die Downloads. In WSL sind das die Downloads von Windows.
- **F10** nimmt ein Bildschirmfoto oder ein anderes Bild aus der Zwischenablage, oder eine einzelne Datei, die im Explorer kopiert wurde. Ein Bild wird als PNG-Datei im Exportordner gespeichert und bleibt dort. Unter Windows und in WSL geht das ohne Weiteres, unter Linux braucht es `wl-clipboard` (Wayland) oder `xclip` (X11).
- **Der Pfad**, getippt oder eingefügt. In WSL gilt auch ein Windows-Pfad.

**Angebote (Liste 1.2):** Ein neues Angebot entsteht als Entwurf. Bleibt die Nummer leer, vergibt Zoho sie, ohne „Gültig bis“ hat das Angebot keine Frist. Wird ein Angebot geändert, das kein Entwurf mehr ist, erinnert die Vorschau daran, dass der Kunde den bisherigen Stand vielleicht kennt. Sind in Zoho Rabatt, Versandkosten oder eine Anpassung eingetragen, zeigt die Vorschau die Summe der Zeilen und überlässt die Endsumme Zoho. Diese Werte bleiben beim Ändern erhalten, ändern lassen sie sich nur in Zoho selbst. Das gilt auch für Rechnungen.

**Vom Angebot zur Rechnung (Code `R` in der Liste 1.2, oder F9):** öffnet die Rechnungsmaske mit Zeilen, Preisen, Währung und Betreff des Angebots und dem heutigen Datum. Die Referenz ist die des Angebots, ohne eine solche seine Nummer. Notiz, Bedingungen, PDF-Vorlage und gleich gebliebene Zusatzfelder kommen aus der letzten Rechnung des Kunden. Hat er noch keine, kommen Notiz und Bedingungen aus dem Angebot, und die Vorschau sagt es. Vor dem Buchen lässt sich alles ändern, nur der Kunde nicht. Die Vorschau warnt, wenn das Angebot nicht als angenommen markiert ist und wenn die Zeilen davon abweichen. Zoho legt die Rechnung als Entwurf an und führt das ganze Angebot als abgerechnet, auch wenn nur ein Teil davon berechnet wird. Danach prüft das Programm beides. Umwandeln lässt sich ein Angebot nur einmal.

**Aufträge (Liste 1.9):** F6 erfasst, was ein Kunde bestellt hat, mit Liefertermin und Positionen. Der Auftrag entsteht als Entwurf, gebucht wird erst mit der Rechnung. Bleibt die Nummer leer, vergibt Zoho sie. Wird ein Auftrag geändert, der kein Entwurf mehr ist, erinnert die Vorschau daran, dass der Kunde den bisherigen Stand vielleicht kennt, und sagt es, wenn es schon eine Rechnung dazu gibt. F9 öffnet einen Entwurf ohne Mail oder storniert einen offenen Auftrag. Ist ein Auftrag abgerechnet, schließt Zoho ihn selbst und löscht ihn nicht mehr. Aufträge gibt es in Zoho ab dem Tarif Professional, und dort müssen sie in den Einstellungen unter „Allgemein“ eingeschaltet sein. Sind sie ausgeschaltet, nimmt Zoho Aufträge aus diesem Programm womöglich trotzdem an, zeigt sie aber im Browser nicht.

**Vom Angebot zum Auftrag (Code `A` in der Liste 1.2, oder F9):** öffnet die Maske des Auftrags mit Zeilen, Preisen, Währung, Rabatt und Zuschlägen des Angebots und dem heutigen Datum. Notiz und Bedingungen kommen aus dem letzten Auftrag des Kunden, ohne einen solchen aus dem Angebot, und die Vorschau nennt sie. Vor dem Buchen lässt sich alles ändern, nur der Kunde nicht. Zoho nimmt dafür nur ein angenommenes Angebot, F9 markiert es so. Die Vorschau warnt, wenn die Zeilen davon abweichen. Danach prüft das Programm, ob Zoho den Auftrag mit dem Angebot verknüpft hat. Von da an wird der Auftrag abgerechnet und nicht mehr das Angebot, sonst steht dasselbe auf zwei Rechnungen.

**Vom Auftrag zur Rechnung (Code `R` in der Liste 1.9, oder F9):** öffnet die Rechnungsmaske mit allem, was am Auftrag noch offen ist, und dem heutigen Datum. Alles Weitere läuft wie bei einem Angebot. Soll nur ein Teil auf die Rechnung, werden Mengen verringert oder Zeilen gelöscht: Der Auftrag bleibt für den Rest offen, und der Code `R` bietet ihn beim nächsten Mal an. Zeilen lassen sich ergänzen, mindestens eine muss aus dem Auftrag stammen. Nennt Zoho die schon berechneten Mengen einer Zeile nicht, sagt es die Vorschau, und jede Menge ist zu prüfen. Auch eine Rechnung im Entwurf zählt schon. Zuschläge mit festem Betrag gehen nur mit der ersten Rechnung mit. Ein Entwurf ist vorher zu senden oder zu öffnen. Danach prüft das Programm, ob jede Zeile der Rechnung mit dem Auftrag verknüpft ist. Wird eine solche Rechnung gelöscht, sind ihre Mengen am Auftrag wieder offen. Eine stornierte zählt dort weiter mit, sie ist also zu löschen, bevor der Auftrag neu abgerechnet wird.

**Bestellungen (Liste 2.6):** F6 erfasst eine neue Bestellung an einen Lieferanten mit Liefertermin und Positionen. Sie entsteht als Entwurf, gebucht wird erst mit der Eingangsrechnung. Bleibt die Nummer leer, vergibt Zoho sie. Jede Zeile braucht ein Konto und eine Bezeichnung oder einen Text. Wer einen Artikel wählt, bekommt dessen Namen in die Zeile, dazu Einkaufspreis, Einkaufskonto und Einkaufstext, soweit Zoho sie nennt. Den Verkaufspreis nimmt das Programm nie. Wird eine Bestellung geändert, die kein Entwurf mehr ist, erinnert die Vorschau daran, dass der Lieferant den bisherigen Stand vielleicht kennt. F9 öffnet einen Entwurf ohne Mail, markiert eine offene Bestellung als berechnet, wenn ihre Rechnung ohne sie erfasst wurde, oder storniert sie. Eine stornierte Bestellung lässt sich in Zoho nicht wieder öffnen.

**Von der Bestellung zur Eingangsrechnung (Code `R` in der Liste 2.6, oder F9):** öffnet die Maske der Eingangsrechnung mit allem, was an der Bestellung noch offen ist, dem heutigen Datum und der Bestellnummer als Referenz. Einzutragen ist die Rechnungsnummer des Lieferanten, Mengen und Preise sind zu vergleichen. Kam nur ein Teil, werden Mengen verringert oder Zeilen gelöscht: Der Rest der Bestellung bleibt offen, und der Code `R` bietet ihn beim nächsten Mal an. Zeilen für Fracht und Ähnliches lassen sich ergänzen. Der Lieferant muss bleiben, und mindestens eine Zeile muss aus der Bestellung stammen. Bei fremder Währung gilt der Kurs von heute, nicht der aus der Bestellung. Die Vorschau nennt Rabatte, Zuschläge und Zusatzfelder, die nicht übernommen sind, und warnt, wenn mehr berechnet wird als bestellt. Unmittelbar vor dem Senden muss die Bestellung unverändert sein, danach prüft das Programm, ob Zoho sie mit der Rechnung verknüpft hat und als berechnet führt. Ein Entwurf ist vorher zu senden oder zu öffnen. Die Ansicht einer Eingangsrechnung nennt ihre Bestellung.

**Gutschriften für Kunden (Liste 1.4):** Eine neue Gutschrift entsteht als Entwurf. Erst nach dem Öffnen mit F9 zählt sie in den Büchern und lässt sich verrechnen. Eine stornierte lässt sich wieder zum Entwurf machen. Bleibt die Nummer leer, vergibt Zoho sie. Beim Ändern einer Gutschrift mit Steuer fragt die Maske unter Umständen noch einmal, ob die Preise brutto oder netto sind, weil Zoho das bei Gutschriften nicht nennt.

**Lieferantengutschriften (Liste 2.5):** Sie haben die Zeilen einer Eingangsrechnung und sind sofort gebucht, einen Entwurf legt Zoho hier nicht an. Dateien nimmt Zoho dafür über die API nicht an, Belege lassen sich nur in Zoho selbst anhängen.

**Gutschrift zu einer Rechnung (F9 „Gutschrift dazu erfassen“):** geht bei Rechnungen und Eingangsrechnungen und öffnet die Maske mit deren Zeilen, Preisen, Währung und Kurs, dem heutigen Datum und der Rechnungsnummer als Referenz. Was nicht gutgeschrieben werden soll, wird gelöscht oder verringert. Kontakt und Währung müssen bleiben. Die Vorschau warnt, wenn die Gutschrift höher ist als die Rechnung, und nennt Rabatte und Zuschläge, die nicht übernommen sind. Ist auf der Rechnung noch etwas offen, gilt die Gutschrift sofort, und das Verrechnen folgt als zweiter Schritt mit eigener Vorschau und Bestätigung. Wer den zweiten Schritt auslässt, behält den Betrag als Guthaben.

**Verrechnen (Code `V` in den Listen 1.4 und 2.5, oder F9):** rechnet eine offene Gutschrift mit offenen Rechnungen des Kunden oder offenen Eingangsrechnungen des Lieferanten in derselben Währung auf. Die Rechnung aus der Referenz oder die einzige offene steht schon in der Maske, F6 nimmt weitere dazu. Ein leerer Betrag nimmt so viel wie möglich. Mehr, als auf einer der beiden Seiten offen ist, lehnt das Programm ab. Danach vergleicht es den Rest der Gutschrift und die Liste der verrechneten Rechnungen. F9 „Verrechnung lösen“ nimmt eine Rechnung wieder heraus.

**Erstatten (Code `E` in den Listen 1.4 und 2.5, oder F9):** erfasst das Geld, das für eine offene Gutschrift an den Kunden zurückgeht oder vom Lieferanten zurückkommt. Das Programm bucht es nur, überwiesen wird damit nichts. Die Maske öffnet mit allem, was noch offen ist, und dem Kurs der Gutschrift. Datum, Konto, Zahlart, Betrag und Referenz lassen sich ändern, bei einem kleineren Betrag bleibt der Rest offen. Mehr, als offen ist, lehnt das Programm ab. Danach vergleicht es die Erstattung und den Rest der Gutschrift. Die Ansicht einer Gutschrift zeigt ihre Erstattungen, F9 ändert und löscht sie auch. Bei einer Gutschrift für Kunden nennt Zoho das Konto der Erstattung nicht, beim Ändern ist es deshalb neu zu wählen. Zoho löscht eine Gutschrift erst, wenn ihre Erstattung gelöscht ist. Den Bankumsatz dazu ordnest du der Erstattung in der Liste 3.6 zu.

**Wiederkehrende Rechnungen, Eingangsrechnungen und Ausgaben (Listen 1.5, 2.7 und 2.8):** die Vorlagen, aus denen Zoho von selbst Belege anlegt. F6 erfasst eine neue mit Name, Beginn und Wiederholung: „Abstand“ 3 beim Turnus „Monate“ heißt alle drei Monate. Ohne Ende läuft sie weiter. Jeden Namen nimmt Zoho nur einmal an, das Programm sucht ihn vor dem Buchen. Die Vorschau nennt die Wiederholung in Worten. Zoho legt die Belege an, ohne noch einmal zu fragen, und liegt der Beginn nicht in der Zukunft, kann der erste sofort kommen. Ob Rechnungen Entwürfe bleiben oder gleich an den Kunden gehen, bestimmen die Einstellungen in Zoho, die Schnittstelle nennt sie nicht. Bei Fremdwährung setzt Zoho den Kurs selbst. F7 zeigt nur die aktiven, angehaltenen oder abgelaufenen.

F9 „Anhalten“ unterbricht eine Vorlage, „Fortsetzen“ lässt sie weiterlaufen. Ob Zoho verstrichene Termine dann nachholt, ist nicht dokumentiert, ein Blick auf die Spalte „Nächste“ zeigt es. Eine Änderung gilt für künftige Belege, schon angelegte bleiben, wie sie sind, und eine angehaltene Vorlage bleibt angehalten. Beim Ändern einer wiederkehrenden Rechnung mit Steuer fragt die Maske unter Umständen noch einmal, ob die Preise brutto oder netto sind, weil Zoho das hier nicht nennt. Eine Kopie braucht einen eigenen Namen und Beginn. Gelöscht wird nur die Vorlage. Wiederkehrende Ausgaben mit mehreren Zeilen werden in Zoho selbst bearbeitet.

**Projekte (5.1):** F6 erfasst ein neues Projekt mit Kunde, Abrechnung, Budget und Aufgaben. Ohne Aufgabe lassen sich in 5.4 keine Stunden darauf erfassen.

- **Abrechnung:** ein Festpreis, ein Stundensatz für das ganze Projekt, einer je Aufgabe oder einer je Mitarbeiter. Die Maske fragt nur nach den Preisen, die zur gewählten Abrechnung gehören. Sie gelten in der Währung des Kunden.
- **Budget:** ein Betrag oder Stunden für das ganze Projekt, oder Stunden je Aufgabe oder Mitarbeiter. Es gehen nur ganze Stunden, weil Zoho nicht dokumentiert, wie es Minuten haben will.
- **Aufgaben:** Jede hat einen Namen, einen Text und die Angabe, ob sie abrechenbar ist, dazu Satz und Budget, wo sie zählen. F6 im geöffneten Projekt legt eine an, F9 ändert oder löscht eine. Zwei Aufgaben eines Projekts können nicht gleich heißen.
- **Mitarbeiter:** Ein neues Projekt beginnt mit einer Person, vorbelegt bist du selbst. F9 „Mitarbeiter und Sätze“ nimmt weitere dazu, nimmt jemanden heraus und setzt Sätze und Budgets.
- **Ändern, kopieren, stilllegen:** Der Code `2` ändert das Projekt selbst, Aufgaben und Mitarbeiter gehen unverändert an Zoho zurück. Eine Kopie nimmt die Aufgaben mit und braucht einen eigenen Namen. F9 „Stilllegen“ nimmt ein fertiges Projekt aus der Auswahl, seine Stunden bleiben.

Sind Stunden auf ein Projekt gebucht, bleibt sein Kunde, und es lässt sich nur noch stilllegen. Auch eine Aufgabe mit Stunden wird nicht gelöscht, weil Zoho nicht dokumentiert, was aus den Stunden wird. Ändert sich die Abrechnung, weist die Vorschau darauf hin, dass 5.5 offene Stunden zum neuen Preis abrechnet. Zoho ersetzt bei jeder Änderung das ganze Projekt. Das Programm prüft deshalb unmittelbar vor dem Senden, dass niemand sonst das Projekt oder seine Mitarbeiter geändert hat, und vergleicht danach jede Aufgabe und jede Person.

**Artikel (5.2):** F6 erfasst einen neuen Artikel mit Name, Art (Ware oder Dienstleistung) und Verwendung (Verkauf, Einkauf oder beides). Danach fragt die Maske nach Preis, Konto und Text für den Verkauf, den Einkauf oder beides. Einheit, Artikelnummer, Steuer und Lieferant sind freiwillig. Danach steht der Artikel in Rechnungen, Angeboten, Aufträgen und Bestellungen zur Auswahl. Der Code `2` ändert ihn, der Code `3` kopiert ihn unter neuem Namen, F9 legt ihn still. Einen Artikel, der auf einem Beleg steht, löscht Zoho nicht. Preise gelten in der Währung der Bücher. Lagerartikel, Varianten und Kombiartikel werden in Zoho selbst bearbeitet.

**Steuersätze (4.4):** F6 erfasst einen neuen mit Name, Prozentsatz und Art, also einfach oder zusammengesetzt. Der Code `2` ändert ihn, der Code `3` kopiert ihn unter neuem Namen, der Code `4` löscht ihn. Einen Steuersatz, der auf einem Beleg steht, löscht Zoho nicht. Beim Ändern legt das Feld „Umstellen“ fest, ob Entwürfe, Wiederkehrendes, Projekte und Abos den neuen Satz übernehmen. Zoho macht das erst einige Minuten danach, im Versuch auch bei einem Angebot. Ohne Auswahl behalten sie den bisherigen. Steht der Satz auf einem Beleg, legt Zoho dafür einen neuen an und nennt den alten in der Liste nicht mehr. Das Ergebnis sagt es dann. Belege mit dem alten Satz behalten ihn, ein neuer Beleg nimmt nur einen aktiven an. Zoho dokumentiert keinen Weg, einen Steuersatz von außen stillzulegen oder zu aktivieren. Das und Steuergruppen gehen deshalb nur in Zoho selbst. Ist die Umsatzsteuer in den Einstellungen von Zoho ausgeschaltet, lehnt Zoho neue Steuersätze ab.

**Anlagen (4.3):** F6 erfasst eine neue. Die Anlagenart füllt aus, wie sie abgeschrieben wird, und alles davon lässt sich ändern. Zoho führt eine neue Anlage als Entwurf und bucht noch nichts. Auch der Kauf wird hier nicht gebucht, er steht auf der Eingangsrechnung oder in einem Journal. Steht dort eine Zeile auf einem Anlagekonto, hat Zoho dafür schon einen Entwurf angelegt. Dann ist dieser zu ändern, statt eine zweite Anlage zu erfassen. Eine Anlage, die schon anderswo abgeschrieben wurde, beginnt mit ihrem Restbuchwert als „Startwert“ und mit dem Tag, ab dem Zoho übernimmt. Zusatzfelder der Firma stehen am Ende der Maske. Ändern lassen sich nur Entwürfe, der Code `3` kopiert jede Anlage.

- **Abschreibung starten (F9):** Danach schreibt Zoho die Anlage von selbst ab. Liegt ihr erster Tag in der Vergangenheit, bucht Zoho sofort alles bis heute, auch in früheren Jahren. Die Vorschau sagt es.
- **Verkaufen (F9):** Der Verkauf braucht eine Rechnung mit einer Position auf dem Anlagekonto, die kein Entwurf mehr ist. Sie ist vorher in 1.1 zu erfassen. Das Programm sucht solche Rechnungen, du wählst die Position und das Konto für Gewinn oder Verlust. Die Vorschau rechnet beides aus. Als Tag des Verkaufs nimmt Zoho das Datum der Rechnung, und diese Rechnung lässt sich danach nicht mehr ändern.
- **Ausbuchen (F9):** für eine Anlage, die verloren oder wertlos ist. Einzugeben sind Tag, Konto und Grund. Zoho löscht die Abschreibungen nach diesem Tag und bucht den Rest als Aufwand.
- **Stornieren (F9):** der einzige Weg zurück. Zoho löscht dabei alle Abschreibungen der Anlage, auch die aus früheren Jahren, und die Buchung eines Verkaufs oder einer Ausbuchung. Die Rechnung eines Verkaufs bleibt. Danach lässt sie sich wieder zum Entwurf machen oder löschen.

Die Ansicht einer Anlage zeigt ihren Verlauf und die künftige Abschreibung nach Jahren. Eine einzelne Abschreibung von Hand buchen, die Nummer einer Anlage wählen oder eine Anlage ohne Abschreibung erfassen: Dafür bietet Zoho von außen keinen Weg. Das geht nur in Zoho selbst, ebenso das Anlagenverzeichnis. Anlagen gibt es in Zoho ab dem Tarif Premium, und eine neue Firma muss sie erst in den Einstellungen von Zoho unter „General“ einschalten.

**Anlagenarten (4.6):** womit neue Anlagen beginnen, also Methode, Dauer und Konten. F6 erfasst eine, der Code `2` ändert sie, der Code `4` löscht sie. Anlagen, die es schon gibt, behalten ihre eigenen Angaben. Turnus, Dauer und Berechnung nennt Zoho nur beim einzelnen Datensatz, Enter zeigt sie. Arten ohne Abschreibung oder mit einer Dauer in Tagen bitte in Zoho selbst bearbeiten.

**Zeiterfassung (5.4):** eine Woche von Montag bis Sonntag als Tabelle, wie die Wochenansicht in Zoho Books. Jedes Projekt mit seiner Aufgabe hat eine Zeile, jeder Tag eine Spalte, dazu kommen die Summen.

![Zeiterfassung einer Woche im Terminal mit Stunden, die noch nicht gebucht sind](docs/bilder/woche.de.png)

- **Stunden:** direkt in den Tag eintippen, als `8`, `8:30` oder `8,5`. Enter übernimmt sie und geht zum nächsten Tag. `8.30` wird abgelehnt, weil es 8:30 oder 8,3 Stunden heißen kann. Entf leert den Tag.
- **Notiz:** F4 öffnet die Notiz zum Tag, auch gleich nach dem Eintippen der Stunden. Mit F9 kommt eine Notiz an alle Tage der Zeile.
- **Zeilen:** Die Aufgaben der letzten vier Wochen stehen bereit. F6 fügt eine weitere hinzu, auch eine zweite Zeile zur selben Aufgabe. F9 macht eine Zeile abrechenbar oder nicht abrechenbar.
- **Wochen:** F7 und F8 blättern in die Vorwoche und die Folgewoche. `5.4 25.12.` im Menü öffnet die Woche mit diesem Tag, später geht das auch mit F9. F9 zeigt außerdem die Stunden eines anderen Benutzers.

Beim Eintippen wird nichts gesendet, und was noch nicht gebucht ist, steht in Gelb. F2 zeigt alle Änderungen der Woche in einer Vorschau, mit den Stunden vorher und nachher. Eine Bestätigung bucht sie zusammen: `MUSTER`, oder `MUSTER LÖSCHEN`, wenn ein geleerter Eintrag dabei ist. Danach sendet das Programm je Eintrag einen Aufruf und liest jeden zurück. Beim ersten, der nicht genau wie geplant gebucht ist, hält es an, und der Rest bleibt ungesendet in der Woche stehen. Ein neuer Eintrag kostet zwei Zoho-Abrufe, ein geänderter oder gelöschter vier, dazu kommen bis zu zwei für alle zusammen.

Abgerechnete Stunden sind grau und gesperrt. Hat ein Eintrag in Zoho Beginn und Ende, treten neue Stunden an deren Stelle, und die Vorschau sagt es. Die Stoppuhr und das Genehmigen von Stunden bleiben in Zoho selbst.

**Stunden abrechnen (5.5):** macht aus den offenen Stunden eines Kunden die Zeilen einer Rechnung. Der Menüpunkt zeigt zuerst die Kunden mit offenen Stunden, F9 an einem Kunden (1.6) oder Projekt (5.1) führt direkt zu dessen Stunden. Danach wählst du die Tage und wie die Stunden aufgeteilt werden: eine Zeile je Aufgabe, Mitarbeiter, Projekt oder Eintrag. Darunter steht sofort, wie viele Stunden, Einträge und Zeilen das sind und welche Summe sie ergeben. Die Rechnungsmaske öffnet mit diesen Zeilen. Ändern lässt sich darin alles außer dem Kunden und dem Projekt einer Zeile.

- **Preis:** der Satz, den das Projekt in Zoho hat, für seine Stunden, die Aufgabe oder den Mitarbeiter. Stunden mit verschiedenen Sätzen stehen nie in derselben Zeile. Nennt Zoho keinen Satz, bleibt der Preis leer und ist einzutragen. Ein Projekt mit Festpreis wird eine Zeile ohne Preis, weil Zoho nicht sagt, wie viel davon schon berechnet ist.
- **Text:** Die Zeile nennt das Projekt mit der Aufgabe oder dem Mitarbeiter und den ersten und letzten Tag, in der Sprache des Programms. Die Notizen der Einträge kommen nur auf Wunsch dazu, weil sie oft nicht für den Kunden gedacht sind.
- **Alles andere** kommt wie bei jeder neuen Rechnung aus der letzten des Kunden. Konto, Steuer und Tags werden übernommen, wenn deren Zeilen darin übereinstimmen.

Es zählen die Stunden aller Benutzer, aber keine, die als nicht abrechenbar markiert sind oder bei denen noch die Stoppuhr läuft. Die Vorschau nennt die Stunden jeder Zeile und weist darauf hin, wenn die Menge geändert ist, Stunden weggelassen sind oder eine Steuer fehlt. Kurz vor dem Senden prüft das Programm, dass kein Eintrag inzwischen geändert oder abgerechnet ist. Danach prüft es, dass Zoho jeden als abgerechnet führt. Wird die Rechnung storniert, führt Zoho ihre Stunden weiter als abgerechnet, und 5.5 bietet sie nicht noch einmal an. Was beim Löschen der Rechnung aus ihnen wird, ist nicht dokumentiert, dann bitte in 5.5 nachsehen.

Bis zur Maske kostet das einen Zoho-Abruf je 200 offene Einträge, einen je Projekt und bis zu drei für die letzten Rechnungen. Die beiden Prüfungen brauchen je einen.

**T-Konten:** Unter seinen Zeilen zeigt ein Journal für jedes Konto ein T, Soll links und Haben rechts, beim Erfassen, in der Vorschau und in der Ansicht eines gebuchten Journals. Darin stehen nur die Beträge dieses Journals, keine Salden der Konten.

**Journale für den nächsten Monat (Code `N` in der Liste 4.1, oder F9):** `N` vor alle Journale setzen, die im neuen Monat wieder gebucht werden, dann Enter. Das Programm fragt einmal nach dem Monat und öffnet danach jedes Journal ausgefüllt, mit eigener Vorschau und Bestätigung. F12 lässt eines aus und geht zum nächsten. Das Monatsende bleibt Monatsende, sonst bleibt der Tag. In Referenz, Notiz und Zeilentexten rückt der Monat mit, etwa `November 26`, `11/2026` oder `2026-11`. Volle Daten und andere Monate bleiben stehen, die Vorschau nennt die Felder, in denen noch einer vorkommt.

Anders als bei Rechnungen bleiben die Beträge stehen. Die Vorschau sagt, welche Zeilen noch den alten Betrag haben. Kontakt, Projekt und Tags der Zeilen kommen mit. Zusatzfelder, Steuer und Belege kommen nicht mit, bei Fremdwährung gilt der heutige Kurs aus Zoho. Gibt es im neuen Monat schon ein Journal mit derselben Referenz, meldet das Programm eine Dublette.

**Kontenplan (4.2):** F6 erfasst ein neues Konto mit Name und Art, zum Beispiel „Aufwand“ oder „Anlagevermögen“. Code, übergeordnetes Konto und Beschreibung sind freiwillig. Das übergeordnete Konto muss dieselbe Art haben, und ein Konto der Bilanz kann in einer anderen Währung geführt werden. Danach steht das Konto in allen Masken zur Auswahl. Der Code `2` ändert es, der Code `3` kopiert es unter neuem Namen, F9 legt es still oder aktiviert es wieder. Ein stillgelegtes Konto behält seine Buchungen, steht in den Masken aber nicht mehr zur Auswahl. Ein bebuchtes Konto löscht Zoho nicht, und auch seine Art bleibt. Konten, die Zoho selbst angelegt hat, lassen sich weder löschen noch stilllegen. Die Vorschau weist darauf hin.

**Wechselkurse (4.5):** Die Ansicht einer Währung zeigt ihre Kurse, den neuesten oben. F6 trägt einen neuen ein, mit dem Tag, ab dem er gilt. Gefragt ist, was eine Einheit der Währung in der Basiswährung kostet, auch als Rechnung wie `1/2590`. Ein Kurs gilt ab seinem Tag, bis der nächste beginnt, und schon gebuchte Belege behalten ihren. Weicht er um mehr als 10 % von dem davor ab, warnt die Vorschau, denn dann ist er oft verkehrt herum eingetippt. F9 ändert oder löscht einen Kurs. Holt Zoho die Kurse für deine Firma selbst, zeigt und nimmt das Programm den von heute und lehnt eigene ab, denn Zoho würde sie annehmen, aber nie wieder anzeigen. Umstellen lässt sich das nur in Zoho, und auch neue Währungen legst du dort an.

Notiz, Bedingungen und die Texte der Zeilen können mehrere Zeilen haben. In der Maske steht `↵` für eine neue Zeile, F4 öffnet ein größeres Feld.

Ein Lieferant bekommt TIN, VRN, Tax Number und Zahlungsziel in derselben Maske, ein Kunde TIN, VRN und Tax Number. Jede Nummer braucht in Zoho ein Zusatzfeld, dessen Name `TIN`, `VRN` oder `Tax Number` enthält, bei Kunden und Lieferanten je ein eigenes. Eine neue TIN oder VRN muss das tansanische Format haben, Tax Number nimmt jede Form. Vorhandene Nummern bleiben beim Ändern anderer Felder, wie sie sind. Die Bankverbindung eines Lieferanten trägst du in Zoho selbst ein, denn die Schnittstelle von Zoho nimmt nur Konten an, von denen Geld eingezogen wird. Das Programm zeigt sie in der Ansicht des Lieferanten.

Berichte: Gewinn und Verlust, Bilanz, Saldenliste, Kapitalfluss, Kontoblatt, Umsatz nach Kunden, Steuerübersicht, Gewinn und Verlust nach Monaten. Nennt Zoho einen anderen Zeitraum als den verlangten, zeigt das Programm den Bericht nicht. Die Saldenliste erscheint nur, wenn ihre Konten mit der Bilanz desselben Tages übereinstimmen. Zoho nennt darin nur Konten mit Saldo, `F6` nimmt alle übrigen aktiven Konten des Kontenplans dazu. Umsatz nach Kunden steht in der Währung der Bücher, auch bei Kunden mit Fremdwährung.

Gewinn und Verlust nach Monaten (6.8) beginnt mit den letzten 12 Monaten, möglich sind 24. Zu sehen sind immer ganze Monate und die Summe, Links und Rechts blättern. Der Bericht ist auf ganze Beträge gerundet, im Export stehen die Cent. Er kostet einen Zoho-Abruf je Monat und einen für den ganzen Zeitraum: Ergeben die Monate zusammen etwas anderes, steht unten eine Warnung.

Das Hauptmenü zeigt den Bestand von Bank und Kasse an jedem Monatsende der letzten 12 Monate als Grafik. Sie braucht ein Fenster mit etwa 120 mal 40 Zeichen und kostet 13 Zoho-Abrufe. F5 lädt sie neu. Nach einer Buchung steht dort, dass sie älter ist.

**Großes Fenster:** Ab etwa 180 mal 47 Zeichen zeigt das Hauptmenü auch, was zu erledigen ist: überfällige Rechnungen und Eingangsrechnungen, Eingangsrechnungen der nächsten 14 Tage, offene Bankumsätze und fehlende Belege, jeweils mit Anzahl, Summe je Währung und ältestem Datum. Ein Klick öffnet die Liste mit diesen Zeilen. Es gibt zwei Ansichten, F4 oder der Menüpunkt 8.7 wechselt zwischen ihnen:

- Die erste hat das Menü in zwei Spalten, eine Tabelle mit allen Zahlen, die Fälligkeiten und die Grafik, in einem breiten Fenster auch die offenen Bankumsätze. Ist das Fenster sehr hoch, trennt eine Leerzeile die Menüpunkte.
- Die zweite hat das Menü in einer schmalen Spalte, die Zahlen in großen Ziffern, zwei oder drei Listen und die Grafik. Sie braucht etwa 200 mal 81 Zeichen. Ist das Fenster dafür zu klein, erscheint die erste.

Die Wahl wird gespeichert (`ansicht = "menue"` oder `"uebersicht"` in `config.toml`). Eine kleinere Schrift im Terminal, meist mit Strg und Minus, schafft Platz für mehr, eine größere macht das Menü besser lesbar. Die Zahlen kosten bei jedem Öffnen weitere Zoho-Abrufe, mit den Büchern der Vorführung 8, bei vielen Bankkonten oder Belegen mehr. Nach einer Buchung werden sie neu geladen.

![Hauptmenü von zoho-terminal in einem großen Fenster mit überfälligen Rechnungen und Eingangsrechnungen, offenen Bankumsätzen und dem Verlauf von Bank und Kasse](docs/bilder/uebersicht.de.png)

Solange die Firmenauswahl offen ist, lädt das Programm Verbindung und Grafik schon für alle freigegebenen Firmen, je Firma 14 Abrufe, in einem großen Fenster auch diese Zahlen. Für eine gesperrte Firma fragt es nichts. Geladenes gilt zehn Minuten und nur für das erste Öffnen.

Unbeaufsichtigte Läufe sind nicht vorgesehen.

## Buchen

![Vorschau einer Eingangsrechnung im Terminal, bevor sie in Zoho Books gebucht wird](docs/bilder/vorschau.de.png)

1. Das Programm startet immer im Lesemodus. `8.2` schaltet den Schreibmodus ein, die Kopfzeile wird rot. Er endet mit dem Wechsel der Firma und mit dem Programm.
2. Vor jeder Buchung kommt eine Vorschau. Dabei sucht das Programm in Zoho und im eigenen Protokoll nach Dubletten.
3. Gebucht wird erst, wenn das Kürzel der Firma eingetippt ist, zum Beispiel `MUSTER`, oder das Wort, das du in den Einstellungen (8.8) gewählt hast. Jede Buchung braucht ihre eigene Bestätigung, nur die Zeiterfassung hat eine für alle Einträge ihrer Vorschau. Bei einer möglichen Dublette lautet das Wort `MUSTER DOPPELT`, beim Löschen `MUSTER LÖSCHEN`, bei einer Mail `MUSTER SENDEN`.
4. Der Aufruf geht genau einmal hinaus und wird nie wiederholt.
5. Danach liest das Programm den Datensatz zurück und nennt jede Abweichung.

| Ergebnis | Bedeutung |
|---|---|
| gebucht | Zoho hat bestätigt |
| abgelehnt | Zoho hat verneint oder es ging nichts hinaus, die Bücher sind unverändert |
| **unklar** | gesendet, aber ohne lesbare Antwort. **Erst in Zoho nachsehen, nicht noch einmal buchen** |

In Zoho erscheint jede Buchung unter dem Benutzer, dem der API-Zugang gehört. Die Kopfzeile des Hauptmenüs nennt ihn, neben der Version des Programms. Wer am Rechner saß, steht nur im Protokoll dieses Programms.

`8.3` zeigt das Protokoll. Enter auf einer Buchung öffnet ihre Schritte: was gesendet wurde, den Datensatz davor und was Zoho geantwortet hat. F10 oder Strg+C kopiert sie in die Zwischenablage, oder nur den mit der Maus markierten Teil. Das Terminal muss das zulassen, das Windows-Terminal tut es.

## Wo was liegt

| Was | Windows | Linux |
|---|---|---|
| Firmen, Freigaben, Sprache, Ansicht, Ordner und Bestätigungswörter | `%APPDATA%\zoho-terminal\config.toml` | `~/.config/zoho-terminal/config.toml` |
| Zugang, nur ohne Passwortspeicher | `%APPDATA%\zoho-terminal\zugang.json` | `~/.config/zoho-terminal/zugang.json` |
| Buchungsprotokoll | `%LOCALAPPDATA%\zoho-terminal\protokoll` | `~/.local/state/zoho-terminal/protokoll` |
| Export, gespeicherte Belege, Bilder aus der Zwischenablage | `Downloads` | `~/Downloads` |

Den Ordner für Exporte ändern die Einstellungen (8.8). In `config.toml` steht er als `export` unter `[ordner]`, neben `belege` für die Belege aller Firmen und `protokoll` für das Protokoll. Ordner für die Belege einzelner Firmen stehen unter `[belegordner]`, Wörter zum Bestätigen von Buchungen unter `[bestaetigung]`. Das Protokoll enthält Buchungsdaten, aber nie Token oder Zugangsdaten.

Das Zugriffstoken liegt in `%LOCALAPPDATA%\zoho-terminal\zoho_token.json` oder `~/.local/share/zoho-terminal/zoho_token.json`. Benutzen noch andere Programme denselben API-Zugang, können sie sich die Datei teilen (`[token]`, `cache`). So bleiben alle zusammen unter der Grenze von Zoho für Token-Anfragen.

## Grenzen dieses Stands

Geprüft ist alles gegen den nachgebauten Server. Am echten Zoho laufen Anmeldung und Lesen im Alltag, und die geführte Einrichtung ist für Zoho Books einmal erfolgreich durchlaufen, bisher nur in der Region `zoho.com`. Das Schreiben ist dort in Zoho Books einmal ausprobiert, am 30.12.2026 mit je einer kleinen Buchung: Kontakte, Eingangsrechnungen, Ausgaben, Belege, Angebote, Rechnungen, Gutschriften, Zahlungen, ein Journal und eine Umbuchung, dazu der Mailversand von Angeboten und Rechnungen, das Verrechnen und Erstatten von Gutschriften, das Ändern von Zahlungen und einer Umbuchung und das Löschen. Wiederkehrende Rechnungen, Eingangsrechnungen und Ausgaben sind erfasst und gelöscht worden, eine Eingangsrechnung auch geändert, angehalten und fortgesetzt. Der Bankabgleich (3.6) ist mit einem eigenen Konto und einem eingelesenen Kontoauszug ausprobiert: zuordnen, aus einem Umsatz verbuchen, ausschließen, wieder öffnen und lösen. Am 31.12.2026 kamen ein Eintrag in der Zeiterfassung und eine Auslage im Entwurf eines Berichts in Zoho Expense dazu. Am 01.01.2027 folgten Bestellungen und die Eingangsrechnungen daraus, Artikel, Projekte und ihre Aufgaben, das Ändern, Abrechnen und Löschen von Zeiten, das Ändern und Anhalten von wiederkehrenden Rechnungen und Ausgaben, das Einlesen eines Kontoauszugs (3.7), Privatentnahmen und Zahlungsausgänge direkt aus einem Bankumsatz, das Abstimmen eines Kontos (3.8), Stornieren, Erinnerungen und die Mail einer Gutschrift. In Zoho Expense sind Auslagen mit Beleg erfasst, geändert und von der Firma bezahlt worden, Berichte angelegt, gefüllt, eingereicht, genehmigt, zurückgewiesen, erstattet, die Erstattung zurückgenommen und Berichte gelöscht. Bis zum 02.01.2027 kamen das Lösen mehrerer Umsätze auf einmal, Aufträge (1.9) mit dem Weg vom Angebot und zur Rechnung, Konten und Wechselkurse dazu, in einer Testfirma auch Steuersätze, Anlagen und ihre Arten, Vorschüsse und Reisen. Noch nicht ausprobiert sind dort das Stornieren von Lieferantengutschriften, das Zurückholen eines Berichts oder einer Reise, das Verwalten von Benutzern, die geführte Einrichtung mit Zoho Expense und die anderen Regionen.

Wer damit bucht, prüft das Ergebnis in Zoho selbst nach. Das Programm kommt ohne Gewähr, siehe [Lizenz](LICENSE).

Zoho begrenzt die Abrufe je Tag nach Tarif, im kostenlosen sind es 1.000. Unter 300 verbleibenden Abrufen hört das Programm auf, damit andere Programme am selben Zugang weiterlaufen.

Der Aufbau und die Gründe stehen in [docs/entwurf.md](docs/entwurf.md), die Änderungen je Version im [Changelog](CHANGELOG.md) (englisch).

## Entwickeln

```
git clone https://github.com/lkasdorf/zoho-books-terminal.git
cd zoho-books-terminal
python -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest -n auto
.venv/bin/python -m ruff check src tests
```

Unter Windows heißt der Pfad `.venv\Scripts\python`.

Die Tests laufen nur gegen den nachgebauten Server. Verbindungen zu anderen Rechnern sind dabei gesperrt.

## Lizenz

[MIT](LICENSE)
