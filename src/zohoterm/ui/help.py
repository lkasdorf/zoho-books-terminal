"""The help behind F1, in both languages."""

HELP = {
    "de": """\
[b]Menü[/b]
  2.1            öffnet Eingangsrechnungen
  2.1 Hafen      öffnet sie mit dem Suchwort Hafen
  2.1+           erfasst eine neue
  Konten         öffnet den passenden Menüpunkt
  Müller         sucht das Wort überall, wenn kein Menüpunkt passt

[b]Tasten[/b]
  F1  Hilfe             F2  Buchen, Vorschau, Anwenden (Strg+S)
  F3  Menü              F4  Auswahl zum Feld, im Menü die andere Ansicht
  F5  Neu laden (R)     F6  Neu, neue Zeile, Beleg anhängen
  F7  Suchen (F)        F8  Mehr Zeilen, Zeile weg (B)
  F9  Aktionen (A)      F10 Belege (T), in Masken die Zwischenablage
  F11 Alle Felder (W)   F12 Zurück, auch Esc
  S   Sortieren in allen Listen und Berichten, noch einmal dieselbe Spalte dreht um
  F6  in der Saldenliste (6.3): auch die Konten ohne Saldo
  Strg+G Suche überall  Strg+E Export  Strg+Q Ende
  Buchstaben in Klammern gehen mit Strg, falls das Terminal eine F-Taste selbst braucht.
  F2 in der Firmenauswahl oder im Menü stellt die Sprache um, ebenso 8.6.
  F4 im Menü oder 8.7 wechselt die Ansicht des Menüs, wenn das Fenster groß genug ist.
  8.8 zeigt die Einstellungen, auch den Ordner, in dem die Auswahl für Belege beginnt, und das
  Wort, das Buchungen bestätigt.
  8.3 zeigt das Buchungsprotokoll. Enter öffnet die Schritte einer Buchung, F10 (C) kopiert sie.

[b]Codes vor den Zeilen[/b]
  2 Ändern  3 Kopieren  4 Löschen  5 Anzeigen  8 Belege  X Markieren
  6 Kontoübersicht, nur bei Kunden und Lieferanten
  7 Mail senden, nur bei Rechnungen, Angeboten, Aufträgen, Bestellungen und Gutschriften für Kunden
  9 Erinnern, nur bei offenen Rechnungen
  A In Auftrag umwandeln, nur bei Angeboten
  B In Bericht legen, nur bei Auslagen in Zoho Expense (7.1)
  E Erstattung erfassen, nur bei offenen Gutschriften
  N Für den nächsten Monat anlegen, nur bei Journalen
  R In Rechnung umwandeln, bei Angeboten, Aufträgen und Bestellungen (Eingangsrechnung)
  V Mit Rechnungen verrechnen, nur bei offenen Gutschriften
  Z Zuordnen, nur bei offenen Bankumsätzen (3.6). Dort markiert X die passenden Buchungen
  Mehrere Zeilen lassen sich vorbelegen, Enter arbeitet sie von oben ab.
  Export und Summen nehmen nur die markierten Zeilen, wenn es welche gibt.
  F9 ebenso, sonst die Zeile unter dem Balken. Bankumsätze (3.2, 3.6) gehen so auch zu mehreren.

[b]Eingaben[/b]
  Datum    h heute, g gestern, +7, -3, 25, 2512, 25.12.26
           m und e Anfang und Ende des Monats, j und r Anfang und Ende des Jahres
           + und - gehen von dem Tag im Feld einen Tag weiter oder zurück
  Betrag   1.234,56 oder 1234.56, auch 700*0,95
           1.234 wird abgelehnt, weil es zwei Bedeutungen hat
  Auswahl  Kontonummer, Anfang oder Teil des Namens, oder F4
  Texte    ↵ steht für eine neue Zeile, F4 öffnet ein Feld mit mehreren Zeilen
  Beleg    F4 zeigt die Dateien, die neueste zuerst. F10 nimmt ein Bildschirmfoto oder eine
           kopierte Datei aus der Zwischenablage, in der Maske und bei der Frage nach der Datei

[b]Zeiterfassung (5.4)[/b]
  8  8:30  8,5   Stunden des Tages, Enter übernimmt und geht zum nächsten Tag, Entf leert ihn
  F4  Notiz zum Tag     F6  Weitere Aufgabe     F7  Vorwoche     F8  Folgewoche
  F9  Andere Woche, abrechenbar, eine Notiz für alle Tage, anderer Benutzer
  F2 bucht alles, was gelb ist, mit einer Vorschau und einer Bestätigung. Grau ist abgerechnet.
  5.4 25.12. im Menü öffnet die Woche mit diesem Tag.
  5.5 macht aus offenen Stunden eine Rechnung, ebenso F9 an einem Kunden oder Projekt.

[b]Kontoauszug (3.6 bis 3.8)[/b]
  3.7 liest die CSV-Datei der Bank ein, 3.6 verbucht ihre Umsätze, 3.8 stimmt den Endsaldo ab.
  X markiert eine Zeile, F8 alle oder keine. F7 ordnet in 3.7 die Spalten der Datei zu und
  ändert in 3.8 Zeitraum und Endsaldo. F9 an einem Konto (3.1) bietet beides ebenso an und
  nimmt den letzten Kontoauszug zurück, F8 in der Liste der Abstimmungen die letzte davon.

[b]Buchen[/b]
  Das Programm startet im Lesemodus. 8.2 schaltet den Schreibmodus ein, wenn die Firma auf diesem
  Rechner zum Schreiben freigegeben ist. Vor jeder Buchung kommt eine Vorschau mit Suche nach
  Dubletten. Gebucht wird erst, wenn das Kürzel der Firma oder dein Wort aus 8.8 eingetippt ist.
  Danach liest das Programm den Datensatz zurück und vergleicht ihn. Es sendet nie ein zweites Mal.
  Steht als Ergebnis UNKLAR, zuerst in Zoho nachsehen und nicht noch einmal buchen.""",
    "en": """\
[b]Menu[/b]
  2.1            opens the bills
  2.1 Harbour    opens them with the search word Harbour
  2.1+           enters a new one
  Accounts       opens the menu entry that fits
  Miller         searches the word everywhere if no menu entry fits

[b]Keys[/b]
  F1  Help              F2  Book, preview, apply (Ctrl+S)
  F3  Menu              F4  Choices for the field, in the menu the other view
  F5  Reload (R)        F6  New, new line, attach a receipt
  F7  Search (F)        F8  More rows, remove line (B)
  F9  Actions (A)       F10 Receipts (T), in forms the clipboard
  F11 All fields (W)    F12 Back, also Esc
  S   Sort any list or report, the same column once more turns it around
  F6  in the trial balance (6.3): also the accounts without a balance
  Ctrl+G Search all     Ctrl+E Export  Ctrl+Q Quit
  Letters in brackets work with Ctrl, in case the terminal keeps an F key to itself.
  F2 on the company screen or in the menu changes the language, and so does 8.6.
  F4 in the menu or 8.7 switches the view of the menu if the window is large enough.
  8.8 shows the settings, also the folder in which the list of files for receipts starts, and the
  word that confirms bookings.
  8.3 shows the booking log. Enter opens the steps of a booking, F10 (C) copies them.

[b]Codes in front of the rows[/b]
  2 Edit  3 Copy  4 Delete  5 Show  8 Receipts  X Mark
  6 Account overview, only for customers and vendors
  7 Send email, only for invoices, quotes, sales orders, purchase orders and credit notes
  9 Remind, only for open invoices
  A Convert to sales order, only for quotes
  B Put into a report, only for employee expenses (7.1)
  E Enter a refund, only for open credits
  N Enter for the next month, only for journals
  R Convert to invoice, for quotes, sales orders and purchase orders (bill)
  V Apply to invoices or bills, only for open credits
  Z Match, only for open statement lines (3.6). There X marks the bookings that belong to it
  Several rows can be given a code, Enter works through them from the top.
  Export and totals take only the marked rows if there are any.
  So does F9, else the row under the bar. Statement lines (3.2, 3.6) can be done several at once.

[b]Input[/b]
  Date     t today, -1 yesterday, +7, -3, 25, 2512, 25/12/26 (day first), 2026-12-25
           m and h first and last day of the month, y and r first and last day of the year
           + and - move the day in the field by one
  Amount   1,234.56 or 1234.56, also 700*0.95
           1,234 is refused because it can mean two things
  Choice   account code, beginning or part of the name, or F4
  Texts    ↵ stands for a new line, F4 opens a field with several lines
  Receipt  F4 lists the files, the newest first. F10 takes a screenshot or a copied file
           from the clipboard, in the form and where the program asks for the file

[b]Timesheet (5.4)[/b]
  8  8:30  8.5   hours of the day, Enter takes them and goes to the next day, Del empties it
  F4  Note for the day  F6  Another task        F7  Week before  F8  Next week
  F9  Another week, billable, one note for all days, another user
  F2 books everything that is yellow, with one preview and one confirmation. Grey is invoiced.
  5.4 25.12. in the menu opens the week with that day.
  5.5 turns open hours into an invoice, and so does F9 on a customer or a project.

[b]Bank statement (3.6 to 3.8)[/b]
  3.7 imports the CSV file of the bank, 3.6 books its lines, 3.8 reconciles the closing balance.
  X marks a row, F8 all or none. F7 says in 3.7 what each column of the file holds, and changes
  period and closing balance in 3.8. F9 on an account (3.1) offers both as well and takes the
  last statement back, F8 in the list of reconciliations does so with the last of them.

[b]Booking[/b]
  The program starts in read mode. 8.2 turns on write mode if the company is released for writing
  on this computer. Every booking is shown in a preview first, with a search for duplicates.
  Nothing is booked until the short word of the company, or your own word from 8.8, is typed in.
  Then the program reads the record back and compares it. It never sends a second time.
  If the result says UNCLEAR, look in Zoho first and do not book again.""",
}
