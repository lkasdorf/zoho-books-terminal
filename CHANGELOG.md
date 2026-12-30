# Changelog

Alle erwähnenswerten Änderungen an diesem Projekt stehen in dieser Datei.

Das Format folgt [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), die Versionsnummern folgen [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `zoho-terminal einrichten` ohne Datei führt durch den eigenen Zoho-Zugang: Region, Self Client, Code, Firma und Freigabe zum Lesen. Der Zugang liegt danach im Passwortspeicher des Rechners, Proton Pass ist nicht mehr nötig.
- Bücher aus allen Regionen von Zoho lassen sich öffnen, nicht nur aus `zoho.com` (`region` in der Einstellungsdatei).
- Das Programm steht unter der MIT-Lizenz.
- `zoho-terminal einrichten <datei>` übernimmt Firmen aus einer Datei. Die Vorlage dafür ist `firmen.beispiel.toml`.
- Jede Firma kann ein Logo haben (`logo` in der Einstellungsdatei). Es erscheint beim Start und im Hauptmenü, wenn das Fenster groß genug ist.
- Die Lieferantenmaske hat Felder für TIN, VRN, Zahlungsziel und Bankverbindung. TIN und VRN landen in den gleichnamigen Zusatzfeldern in Zoho. Die Bankverbindung wird nach dem Lieferanten als zweiter Schritt gebucht, mit eigener Vorschau und Bestätigung.
- Auch die Kundenmaske hat Felder für TIN und VRN.
- Kunden- und Lieferantenmaske haben ein Feld für das Zusatzfeld „Tax Number“, in freier Form für Steuernummern aus dem Ausland.
- Eine neue Eingangsrechnung übernimmt Konten, Texte, Mengen, Steuer und Währung aus der letzten Rechnung des Lieferanten. Die Preise bleiben leer.
- Bei Eingangsrechnungen kommt die Fälligkeit aus dem Zahlungsziel des Lieferanten und wandert mit dem Datum mit.
- Die Eingangsrechnung hat ein Feld für den Beleg. Er wird nach der Rechnung als zweiter Schritt angehängt, mit eigener Vorschau und Bestätigung.
- Das Hauptmenü zeigt den Cashflow der letzten 12 Monate als Grafik, wenn das Fenster groß genug ist. F5 lädt sie neu.
- Zahlungseingänge und Zahlungsausgänge zeigen in der Liste die Währung.
- Die Liste 2.9 Geldausgänge zeigt Ausgaben und Zahlungsausgänge zusammen, nach Datum. Anzeigen, Ändern, Löschen, Belege, Suche, Zeitraum und Export gehen dort wie in den einzelnen Listen.
- Die Liste 3.4 Fälligkeiten zeigt alle offenen Eingangsrechnungen und Rechnungen nach Fälligkeit, mit Summen je Währung für überfällig, die nächsten 7 Tage und später. Mit F9 lässt sich die Zahlung gleich erfassen.
- Die Liste 2.10 Fehlende Belege zeigt alle Ausgaben und Eingangsrechnungen ohne Beleg, zuerst die der letzten 12 Monate. F10 oder der Code 8 hängt den Beleg gleich an, danach verschwindet die Zeile.
- Der Bericht 6.8 GuV nach Monaten zeigt Gewinn und Verlust mit einer Spalte je Monat und der Summe, zuerst die letzten 12 Monate. Links und Rechts blättern, wenn nicht alle Monate ins Fenster passen. Die Summe der Monate wird mit dem Bericht über den ganzen Zeitraum verglichen.
- Der Kontoauszug (3.5, oder Enter in der Liste der Bankkonten) zeigt alle Bewegungen eines Bankkontos mit Anfangsbestand, laufendem Saldo und Endbestand, in der Währung des Kontos. Enter öffnet die Buchung. Der Anfangsbestand wird mit der Bilanz des Vortags verglichen.
- Die Kontoübersicht (1.7 für Kunden, 2.11 für Lieferanten, oder Code 6 in den Listen der Kunden und Lieferanten) zeigt Rechnungen, Gutschriften und Zahlungen eines Kontakts mit laufendem Saldo, offenen Beträgen und Fälligkeit. Direkt bezahlte Ausgaben stehen in einer eigenen Spalte. Der Saldo wird mit dem offenen Betrag in Zoho verglichen. Ausbuchungen bei Kunden stehen einzeln mit Datum da, was Zoho nicht nennt, steht in einer eigenen Zeile.
- Alle Listen und Berichte lassen sich nach jeder Spalte sortieren, mit der Taste S oder einem Klick auf die Überschrift. Dieselbe Spalte noch einmal dreht die Reihenfolge um. Summen bleiben an ihrem Platz, in Berichten mit Abschnitten werden die Konten innerhalb ihres Abschnitts sortiert.
- Der Bericht 1.8 Zahlungsverhalten zeigt für jeden Kunden, wie viele Tage er im Durchschnitt zum Zahlen braucht, wie weit er über der Fälligkeit liegt, welcher Anteil pünktlich kommt und was offen und überfällig ist. Enter zeigt die einzelnen Rechnungen des Kunden.
- Rechnungen lassen sich per Mail versenden, mit dem Code 7 in der Liste 1.1 oder mit F9. Empfänger, Kopie, Betreff und die Belege im Anhang sind wählbar, der Text kommt aus der Vorlage in Zoho. Vor dem Versand kommt eine Vorschau der ganzen Mail, bestätigt wird mit einem eigenen Wort (`MUSTER SENDEN`). Die Ansicht einer Rechnung zeigt, ob sie per Mail versendet ist.
- Zahlungserinnerungen lassen sich per Mail versenden, mit dem Code 9 in den Listen 3.4 und 1.1 oder mit F9. Die Vorschau zeigt die ganze Mail, den offenen Betrag und die bisherigen Erinnerungen und warnt, wenn die letzte noch keine Woche her ist oder Zoho von selbst wieder erinnert. Die Liste 3.4 und die Ansicht einer Rechnung nennen den Tag der letzten Erinnerung.
- Eine neue Rechnung übernimmt Positionen, Währung, Betreff, Notiz, Bedingungen, PDF-Vorlage und gleichbleibende Zusatzfelder aus der letzten Rechnung des Kunden. Preise bleiben leer. Die Vorschau nennt, was nicht mitkam und was noch zu ändern sein könnte.
- Bei Rechnungen kommt die Fälligkeit aus dem Zahlungsziel und wandert mit dem Datum mit.
- Journale lassen sich für den nächsten Monat anlegen, mit dem Code N in der Liste 4.1 oder mit F9. Mehrere gehen nacheinander, jedes mit eigener Vorschau. Datum und Monat in den Texten rücken mit, die Beträge bleiben und lassen sich ändern. Die Vorschau nennt, was noch wie im alten Journal ist.
- Die Vorschau eines Journals zeigt Tags und Kontakt der Zeilen, wenn es welche gibt.
- Die Rechnungsmaske hat Felder für das Projekt je Zeile und für die Bedingungen.
- F4 öffnet bei Notiz, Bedingungen und Zeilentexten ein Feld mit mehreren Zeilen.
- Die Oberfläche gibt es auf Englisch und Deutsch. F2 in der Firmenauswahl oder im Hauptmenü und der Menüpunkt 8.6 stellen um, die Wahl wird gespeichert. Beträge, Daten, Bestätigungswörter und CSV-Dateien folgen der Sprache.
- `setup`, `release` und die Stufen `locked`, `read` und `write` gelten neben den deutschen Befehlen.
- Beim Datum gelten auch `y` und `yesterday` für gestern und `today` für heute.
- Benutzer lassen sich in der Liste 5.3 mit F9 aktivieren und deaktivieren, mit Vorschau und Bestätigung. Der Benutzer, mit dem das Programm selbst arbeitet, lässt sich nicht deaktivieren.
- Die Benutzerliste lässt sich nach Status filtern.
- Kunden und Lieferanten zeigen in der Anzeige ihre Zusatzfelder, Lieferanten auch die Bankverbindung.
- Der Ort des Token-Caches ist einstellbar (`[token]`, `cache`), damit sich andere Programme mit demselben Zoho-Zugang das Token teilen können.

### Changed

- Die Vorschau zeigt lange Texte vollständig über mehrere Zeilen, die Liste der Positionen kürzt sie. Der Preis bleibt so im Bild.
- Das Programm startet auf Englisch, solange niemand Deutsch gewählt hat.
- Bei Zahlungsausgängen heißen die bezahlten Belege jetzt „Eingangsrechnungen“ statt „Rechnungen“.
- Firmen stehen in der lokalen Einstellungsdatei und nicht mehr im Code. Jeder Rechner braucht deshalb einmal `zoho-terminal einrichten`, erst danach lässt sich eine Firma freigeben.
- Ohne eigene Angabe liegt der Token-Cache jetzt im Ordner `zoho-terminal`.
- Die Vorführung mit `--demo` zeigt erfundene Firmen.
- Das Hauptmenü erscheint sofort. Zugangsdaten und Verbindung zu Zoho kommen im Hintergrund, die Zeile unten zeigt den Stand. Klappt die Verbindung nicht, versucht F5 es noch einmal.
- Während der Firmenauswahl lädt das Programm schon Verbindung und Cashflow-Grafik aller freigegebenen Firmen. Wer mit einer Firma startet (`zoho-terminal muster`), lädt nur diese.
- Die Zugangsdaten kommen mit einem Aufruf von `pass-cli` statt mit dreien.
- Die Cashflow-Grafik fragt vier Monate gleichzeitig ab und ist dadurch schneller da.

### Fixed

- Umsatz nach Kunden (6.6) zeigte Beträge in der Währung der Bücher, schrieb aber die Währung des Kunden daneben. Jetzt steht die richtige Währung da, und am Ende kommt eine Summe.
- Stornierte Rechnungen zählten in den Listen als offen, weil Zoho ihren vollen Betrag weiter als offen nennt. Jetzt steht bei ihnen in der Spalte „Offen“ 0,00, auch in der Einzelansicht und im Export, und sie fehlen in den Summen „Gesamt“ und „Offen“. Dasselbe gilt für stornierte Eingangsrechnungen und Gutschriften.
- Wer das Datum änderte und sofort F2 drückte, behielt die alte Fälligkeit. Sie wandert jetzt auch dann mit.
- Auf einem ausgelasteten Rechner konnte das Programm beim Öffnen einer Maske abbrechen.
- Die Saldenliste zeigte nur die Bewegungen seit Jahresbeginn statt der Salden. Jetzt zeigt sie die Salden zum Stichtag, und das Programm vergleicht sie vorher mit der Bilanz.
- Auf Windows-Rechnern mit wenigen Prozessorkernen blieben Abfragen an Zoho hängen.
- Der Hinweis zur Freigabe steht nur noch da, wenn eine Firma gesperrt ist.
- Unter WSL zeigt das Programm im Windows Terminal alle Farben statt nur 256.
- Unter WSL lassen sich Belege auch mit einem Windows-Pfad wie `C:\Belege\a.pdf` anhängen.

### Security

- Zeigt eine freigegebene Firma nach `einrichten` auf andere Bücher oder einen anderen Zugang, ist sie wieder gesperrt.
- Kürzel und Organisationsnummer dürfen nicht doppelt vorkommen, damit eine Bestätigung nie in den falschen Büchern landet.

## 0.1.0 - 2026-12-28

### Added

- Terminal-Oberfläche für Zoho Books und Zoho Expense unter Windows und Linux, mit Menünummern, Funktionstasten und Auswahlcodes vor den Zeilen.
- Listen und Datensätze für Verkauf, Einkauf, Bank, Buchhaltung, Stammdaten und Expense, mit Filter, Sortierung und Suche über alle Bereiche.
- Erfassen, Ändern und Löschen von Rechnungen, Eingangsrechnungen, Ausgaben, Journalen, Kunden und Lieferanten. Erfassen von Zahlungen, Umbuchungen und Auslagen.
- Belege ansehen, speichern und anhängen.
- Berichte: Gewinn und Verlust, Bilanz, Saldenliste, Kapitalfluss, Kontoblatt, Umsatz nach Kunden, Steuerübersicht.
- Export nach Excel und CSV.
- Vorführung mit erfundenen Daten: `zoho-terminal --demo`.

### Security

- Jede Firma ist auf jedem Rechner zuerst gesperrt und wird von Hand freigegeben: `zoho-terminal freigabe`.
- Start im Lesemodus. Vor jeder Buchung kommen Vorschau, Suche nach Dubletten und eine eingetippte Bestätigung. Gesendet wird genau einmal, danach wird zurückgelesen und alles protokolliert.
- Zugangsdaten kommen nur aus Proton Pass und werden nie gespeichert.

[Unreleased]: https://github.com/lkasdorf/zoho-books-terminal/commits/main
