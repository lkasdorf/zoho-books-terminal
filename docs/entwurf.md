# Entwurf zoho-terminal

Stand 30.12.2026.

## Ziel

Eine Terminal-Oberfläche für Zoho Books und Zoho Expense, bedient wie [odoo-terminal](https://github.com/mgielissen/odoo-terminal): Menü mit Nummern, Funktionstasten, Auswahlcodes vor den Zeilen, globale Suche, Export, Berichte. Sie läuft unter Windows und Linux.

Nicht Ziel: unbeaufsichtigte Läufe, Einreichen von Expense-Berichten, das Abstimmen des Endsaldos mit dem Kontoauszug.

## Wege, die geprüft wurden

| Weg | Urteil |
|---|---|
| Fork von odoo-terminal | verworfen: Odoo liefert die Masken über den Server, Zoho nur Daten. Dazu nutzt das Vorbild `curses` und läuft nur unter Linux |
| Python mit Textual, Module im Code beschrieben | gewählt |

Aus dem Vorbild kommt nur die Bedienung, kein Code.

## Aufbau

| Teil | Datei | Aufgabe |
|---|---|---|
| Firmen | `config.py` | Firmen aus der lokalen Einstellungsdatei, Freigabestufe je Rechner |
| Logo | `ui/logo.py` | farbiger Text aus einer Datei, nur bei genug Platz. Kein Bildformat, damit keine weitere Abhängigkeit nötig ist |
| Einrichtung | `guide.py` | fragt nach Region, Client und Code, tauscht den Code gegen ein Refresh Token und holt die Firmen aus Zoho |
| Zugangsdaten | `secrets.py` | Passwortspeicher des Rechners (`keyring`) oder Proton Pass. Dort liest es den Eintrag der Firma mit einem Aufruf von `pass-cli`; versteht es die Antwort nicht, fragt es jedes Feld einzeln |
| Token | `token.py` | ein Token je Zugang, Cache mit anderen Programmen teilbar |
| API | `api.py` | GET mit Wiederholung, Schreiben genau einmal |
| Buchungstor | `writes.py` | Plan, Vorschau, Bestätigung, Senden, Zurücklesen |
| Protokoll | `journal.py` | eine JSON-Zeile je Schritt, vor dem Senden auf die Platte |
| Module | `modules.py` | Listen, Spalten, Filter, Aktionen je Zoho-Modul |
| Erfassung | `forms.py` | Masken und Umsetzung in den API-Körper |
| Bankabgleich | `bank.py`, `ui/bank.py` | Bankumsätze zuordnen, verbuchen, ausschließen und wieder lösen |
| T-Konten | `taccounts.py` | zeichnet die Zeilen eines Journals als T-Konten |
| Berichte | `reports.py` | Berichte und ihre Umwandlung in Tabellen |
| Vorladen | `ahead.py` | holt Verbindung und Grafik der freigegebenen Firmen während der Firmenauswahl |
| Cashflow | `cashflow.py`, `ui/cashchart.py` | Bestand je Monatsende und seine Grafik aus Blockzeichen im Hauptmenü |
| Export | `export.py` | Excel und CSV |
| Oberfläche | `ui/` | Textual-Bildschirme |
| Sprache | `i18n.py`, `english.py` | deutscher Text im Code, englischer im Verzeichnis, Umschaltung im laufenden Programm |
| Demo | `demo/` | nachgebauter Zoho-Server mit erfundenen Daten, für `--demo` und die Tests |

## Sprache

Der deutsche Text steht im Code und ist zugleich der Schlüssel für den englischen in `english.py`. `t("… {} …", wert)` gibt den Text in der Sprache des Augenblicks. Beschreibungen in `modules.py`, `forms.py` und `reports.py` nehmen dafür Felder vom Typ `Text`: Sie behalten den deutschen Text und übersetzen erst beim Lesen. So wechselt die Sprache ohne Neustart. `gettext` wurde verworfen, weil es übersetzte Dateien und einen Bauschritt braucht.

Übersetzt wird nur, was jemand liest. Anfragen an Zoho, die Einstellungsdatei sowie Schritte und Ergebnisse im Protokoll sind in beiden Sprachen gleich, damit alte Einträge lesbar bleiben und die Suche nach Dubletten sie findet. Beträge und Daten kommen immer aus `show_amount` und `show_date`. `tests/test_i18n.py` prüft, dass kein englischer Text fehlt und kein Bildschirm deutsche Reste zeigt.

## Schutz der Bücher

1. **Freigabe je Rechner und Firma.** Voreinstellung `gesperrt`: ohne Freigabe wird weder der Zugang gelesen noch Zoho gefragt. Stufen `gesperrt`, `lesen`, `schreiben`, gesetzt mit `zoho-terminal freigabe`. `zoho-terminal einrichten` trägt Firmen ein und sperrt eine Firma wieder, wenn sich ihre Angaben ändern. Mit einer Datei gibt es nie eine frei. Die geführte Einrichtung fragt am Ende nach dem Lesen, auch dort zählt nur das eingetippte Kürzel.
2. **Start immer im Lesemodus**, auch bei Freigabe `schreiben`. Der Schreibmodus wird eingeschaltet, gilt für die laufende Firma und endet mit dem Wechsel oder dem Beenden.
3. **Ein einziger Weg zum Schreiben.** Der API-Client sendet POST, PUT und DELETE nur gegen eine Erlaubnis, die das Buchungstor nach der Bestätigung für genau diesen Plan ausstellt. Sie gilt einmal.
4. **Vorschau und Bestätigung.** Bestätigt wird durch Eintippen des Firmenkürzels, damit eine Buchung nicht in den falschen Büchern landet. Vorher sucht das Programm nach Dubletten.
5. **Nie wiederholen.** Vor dem Senden wird das Token mit einem GET geprüft. Der Schreibaufruf geht genau einmal hinaus, auch bei 401, 429 oder Abbruch der Verbindung.
6. **Drei Ausgänge.** *gebucht*, *abgelehnt* (Zoho hat klar verneint oder es ging nichts hinaus), *unklar* (gesendet, Antwort fehlt oder ist nicht lesbar). Bei *unklar* sucht das Programm lesend nach der Buchung und sagt, was es findet.
7. **Zurücklesen** und Feld für Feld vergleichen; Abweichungen stehen auf dem Ergebnis und im Protokoll.
8. **Protokoll vor dem Senden.** Lässt sich die Zeile nicht schreiben, wird nicht gebucht. Token und Zugangsdaten stehen nie darin.

Braucht ein Vorgang zwei Schreibaufrufe, etwa Rechnung und Beleg, bringt der erste Plan den zweiten mit (`Plan.then`). Er entsteht erst aus dem zurückgelesenen Datensatz und durchläuft alle Punkte noch einmal. Nach *abgelehnt* oder *unklar* gibt es keinen zweiten Schritt.

Die Vorlage aus der letzten Eingangsrechnung lässt Preise und Kurs weg. Ein alter Betrag soll nie aus Versehen gebucht werden, ohne Preis lehnt die Maske ab.

Bei Rechnungen vergleicht das Programm die letzten beiden des Kunden. Was die Maske nicht zeigt, die Zusatzfelder, kommt nur mit, wenn beide darin übereinstimmen: Die Bestellnummer gilt weiter, die Nummer eines Fiskalbelegs gehört zu einer einzigen Rechnung. Was die Maske zeigt, kommt immer mit und lässt sich ändern. War es zuletzt neu und steht unverändert da, nennt es die Vorschau. So braucht es keine Liste von Feldnamen, die bei jeder Firma anders heißen. Verknüpfungen mit erfassten Zeiten und Ausgaben bleiben weg, sie sind mit der alten Rechnung abgerechnet.

Aus einem Angebot wird eine Rechnung in der gewöhnlichen Rechnungsmaske, nicht mit einem eigenen Aufruf ohne Maske. So lässt sich vor dem Buchen alles prüfen und ändern, und die Suche nach Dubletten läuft mit. Zeilen, Preise und Betreff kommen aus dem Angebot, Notiz und Bedingungen aus der letzten Rechnung, denn „Dieses Angebot gilt 30 Tage“ gehört nicht auf eine Rechnung. Der Plan nennt das Angebot als Herkunft (`Plan.source`): Vor dem Senden muss es noch denselben Stand haben, danach muss Zoho es als abgerechnet führen. Bei *unklar* ist dieser Status ein zweiter Hinweis, ob die Rechnung entstanden ist.

Eine Gutschrift und ihre Verrechnung sind zwei Buchungen, weil Zoho dafür zwei Aufrufe hat. Entsteht die Gutschrift aus einer offenen Rechnung, bringt ihr Plan die Verrechnung als zweiten Schritt mit, und nur dann gilt eine Gutschrift für Kunden sofort. In allen anderen Fällen entsteht sie als Entwurf wie eine Rechnung. `OFFSETS` in `forms.py` beschreibt beide Seiten, so gibt es für Kunden und Lieferanten nur einen Ablauf. Die Maske zum Verrechnen füllt leere Beträge sofort aus, statt das Zoho zu überlassen: Was bestätigt wird, steht vorher als Zahl da. Zurückgelesen wird der offene Rest der Gutschrift und der Betrag je Rechnung.

Eine Erstattung ist keine eigene Liste, sie hängt an ihrer Gutschrift und hat dort auch ihre Adresse. Ihr Plan liest deshalb zwei Datensätze zurück: die Erstattung selbst und als Herkunft (`Plan.source`) die Gutschrift, deren offener Rest um genau diesen Betrag kleiner sein muss, beim Löschen größer. `REFUNDS` in `forms.py` beschreibt beide Seiten wie `OFFSETS`. Unmittelbar vor dem Senden müssen Status und offener Betrag der Gutschrift noch stimmen, denn nicht jeder Datensatz nennt die Zeit seiner letzten Änderung. Der offene Betrag steht von Anfang an als Zahl in der Maske, und eine 0 wird abgelehnt statt als „alles“ gelesen. Aus einem Bankumsatz lässt sich keine Erstattung anlegen, obwohl Zoho dafür einen Aufruf hat: Sie entsteht an der Gutschrift und wird danach zugeordnet, so gibt es nur einen Weg. Zurückgezahlte Zahlungen (`vendorpayments/{id}/refunds` und das Gegenstück beim Kunden) kommen nicht vor.

Eine wiederkehrende Buchung ist eine Vorlage, die Belege legt Zoho an. Die Bestätigung gilt deshalb für alles, was daraus noch entsteht, und die Vorschau sagt es: die Wiederholung in Worten, dass Zoho nicht noch einmal fragt und dass ein Beginn, der nicht in der Zukunft liegt, sofort einen Beleg bringen kann. Der Beginn hat keine Vorbelegung. Ein Feld für den Kurs gibt es nicht, weil der von heute für künftige Belege nichts aussagt. Ein vorhandener Kurs geht beim Ändern unverändert zurück, solange die Währung bleibt. Beim Ändern einer angehaltenen Vorlage prüft das Programm zusätzlich, dass sie angehalten bleibt. Den Namen hält Zoho eindeutig, er ist deshalb das Merkmal für die Suche nach Dubletten. Aus einer vorhandenen Rechnung lässt sich hier noch keine Vorlage machen.

Wird eine Zahlung geändert, zählt ihr eigener Anteil an jeder Rechnung wieder als offen (`_paid` in `forms.py`, `_open` in `masters.py`). Sonst stünde eine voll bezahlte Rechnung nicht zur Auswahl, und die Grenze „nicht mehr als offen“ wäre falsch. Zurückgelesen wird je Rechnung die Summe, die Reihenfolge ist egal. Kontakt und Währung bleiben, weil die Rechnungen dem Kontakt gehören.

Welche Maske eine Buchung der Bank ändert, entscheidet ihre Art (`MOVES` in `forms.py`), nicht die Liste. `form_for` sagt an einer Stelle, ob es für einen Datensatz eine Maske gibt, und nennt sonst den Weg dorthin. Danach richten sich auch die Aktionen unter F9, und `build` fragt noch einmal.

Aufrufe zu einem Bankumsatz beantwortet Zoho nur mit einer Meldung, ohne Datensatz und ohne Nummer. Der Plan bringt deshalb zwei Fragen mit (`Plan.trace`): Unmittelbar vor dem Senden muss der Umsatz noch offen und unverändert sein, danach darf er nicht mehr offen sein, und die Buchungen müssen seine Nummer tragen. Aus dieser Nummer ergibt sich auch die neue Buchung, die dann Feld für Feld verglichen wird. Bei *unklar* läuft dieselbe Suche.

Eine neue Buchung aus einem Bankumsatz entsteht in den gewöhnlichen Masken, nur ohne die Felder, die der Umsatz schon festlegt (`Way` in `bank.py`). `build` erzeugt den Plan wie sonst, danach tauscht `booking_plan` den Aufruf aus und lässt nur Felder durch, die Zoho für diesen Pfad dokumentiert. Die Summe muss den Umsatz ergeben. Nur wenn das Bankkonto in der Basiswährung läuft, darf die Buchung eine andere Währung haben, dann folgt der Kurs aus beiden Beträgen. Andere Kombinationen lehnt das Programm ab, weil nicht dokumentiert ist, was Zoho daraus macht. Schlägt Zoho zum Umsatz schon eine passende Buchung vor, nennt sie die Vorschau, denn das häufigste Versehen wäre eine zweite.

Rabatt, Versandkosten und Anpassung rechnet das Programm nicht nach, weil ihre Wirkung auf die Steuer von Einstellungen in Zoho abhängt. Die Vorschau nennt sie, und nur bei einer Rechnung mit unveränderten Zeilen eines Angebots wird die Endsumme verglichen, dort mit der des Angebots.

T-Konten zeigen nur die Beträge des einen Journals. Für die Salden wäre je Konto eine eigene Anfrage nötig, und die Vorschau soll ohne Warten erscheinen. In der Vorschau stehen sie unter den Warnungen, damit viele Konten keinen Hinweis auf eine Dublette aus dem Bild schieben.

Ein Journal für den nächsten Monat behält seine Beträge, weil sich dort viele Zeilen nie ändern und Soll und Haben sonst neu einzutippen wären. Dafür nennt die Vorschau jede Zeile, deren Betrag noch der alte ist. Den Monat in den Texten verschiebt `months.py` nur, wo er eindeutig ist: Ein volles Datum meint einen bestimmten Tag, `11/26` ohne Jahrhundert zählt nur mit Schrägstrich, und Namen wie `April` oder `May` ohne Jahr können Personen sein. Was stehen bleibt und nach einem anderen Monat aussieht, steht in der Vorschau. `November` heißt auf Deutsch und Englisch gleich, die Sprache kommt dann aus den Monatsnamen der übrigen Journale. Die Suche nach Dubletten lässt das Journal aus, aus dem das neue entsteht.

## Zugang für jeden

Wer das Programm für die eigenen Bücher benutzt, braucht einen eigenen Self Client bei Zoho. Ein gemeinsamer Client für alle wurde verworfen: Er bräuchte einen Server für die Rückleitung oder ein Geheimnis im Quelltext.

- Der Self Client liefert einen Code, der wenige Minuten gilt. `guide.py` tauscht ihn genau einmal gegen das Refresh Token. Lehnt Zoho ab, fragt das Programm nach einem neuen Code.
- Jedes Zoho-Konto liegt in einer Region mit eigenen Adressen für Anmeldung und Schnittstelle (`REGIONS` in `config.py`). Die Antwort auf den Code nennt die Adresse der Schnittstelle. Weicht sie von der Tabelle ab, bricht die Einrichtung ab, statt das Token an eine unbekannte Adresse zu schicken.
- Der Zugang steht im Passwortspeicher des Systems, je Firma ein Eintrag unter `zoho-terminal`. Eine Datei gibt es nur nach ausdrücklicher Zustimmung und mit Rechten nur für den Benutzer.
- Zuerst wird der Zugang gespeichert, dann die Firma. Ein Abbruch vorher hinterlässt nichts.

## Eigenheiten der Zoho-API

- Schreiben als JSON-Körper mit `Content-Type: application/json`.
- `vendorpayments` braucht `bills[].amount_applied` und `paid_through_account_id`; mit `amount` oder `account_id` bucht Zoho still daneben.
- Eine Rechnung versendet `POST invoices/{id}/email`. Was die Mail enthielte, sagt vorher ein GET auf denselben Pfad. Betreff, Text, Empfänger und Kopie gehen alle wieder mit hinaus, damit genau das versendet wird, was in der Vorschau stand. Ein leerer Aufruf würde die Vorlage im Augenblick des Sendens nehmen. `send_attachment` steht immer dabei, weil die Voreinstellung nicht dokumentiert ist. Ob der Aufruf das PDF weglassen kann, ist es ebenso wenig, deshalb ist das keine Auswahl.
- Zurückgelesen wird `is_emailed`. War es schon vorher wahr, meldet das Programm „nicht prüfbar“, statt eine Übereinstimmung zu behaupten.
- Ein Angebot heißt in der Schnittstelle `estimate`. Seine Mail läuft über denselben Pfad (`estimates/{id}/email`), aber mit Abweichungen: Die Antwort auf das GET steht laut Dokumentation nicht unter `data`, das Programm nimmt beides an. `send_attachment` gibt es nicht, Belege gehen mit ihren Nummern in `mail_documents` hinaus. `is_emailed` nennt Zoho dort nur in der Liste, nicht im einzelnen Datensatz (so am echten Zoho gesehen). Zurückgelesen wird deshalb bei einem Entwurf allein der Status, sonst meldet das Programm „nicht prüfbar“.
- `subject_content` ist bei Angeboten nicht dokumentiert. Die Maske bietet den Betreff trotzdem an, wie bei Rechnungen, und das Zurücklesen meldet, wenn Zoho ihn übergeht. Das Projekt steht im Angebot unter `project`, gesendet wird `project_id`.
- Eine eigene Rechnungs- oder Angebotsnummer geht nur mit `ignore_auto_number_generation=true` hinaus, sonst zählt Zoho selbst.
- Die Rechnung zu einem Angebot entsteht mit `POST invoices` und `invoiced_estimate_id`. So steht es in der Dokumentation der Schnittstelle, ein Hilfeartikel von Zoho nennt stattdessen `estimate_id`. `invoices/fromestimates` ist aufgeführt, aber nicht beschrieben, und hätte keine Vorschau. Übergeht Zoho das Feld, bleibt das Angebot offen, und das Zurücklesen meldet es.
- Am echten Zoho haben Erfassen mit eigener Nummer, Mail, Annehmen, Umwandeln in eine Rechnung und Löschen eines Angebots geklappt (30.12.2026).
- Gutschriften für Kunden heißen `creditnotes`, die von Lieferanten `vendorcredits`. Nur die ersten kennen `is_draft`, ein Wechsel zurück zum Entwurf (`status/draft`), Mail und Dateien. Einzelne Dateien liegen unter `documents/{id}`, ein GET auf `attachment` ist nicht dokumentiert. Eine eigene Nummer geht bei beiden nur mit `ignore_auto_number_generation=true` hinaus.
- Die Liste der Lieferantengutschriften steht laut Dokumentation unter `vendorcredits`. Das Programm liest `vendor_credits`, so kam sie bisher am echten Zoho. Fehlt der Schlüssel, meldet es einen Fehler, statt eine leere Liste zu zeigen.
- Zu einer einzelnen Kundengutschrift dokumentiert Zoho weder `is_inclusive_tax` noch `sub_total`, `is_emailed` und `last_modified_time`, dafür `updated_time`. Ob jemand sie inzwischen geändert hat, sagen deshalb beide Zeitfelder. Fehlt `is_inclusive_tax`, bleibt das Feld in der Maske leer, und sobald eine Zeile Steuer hat, ist die Angabe Pflicht. Verglichen wird die Gesamtsumme. Bei Nettopreisen mit Steuer darf sie um einen halben Cent je Zeile abweichen, denn Zoho kann die Steuer je Zeile oder für alle zusammen runden.
- Verrechnet wird mit `POST creditnotes/{id}/invoices` oder `POST vendorcredits/{id}/bills`, immer mit `amount_applied`. Gelöst wird mit DELETE auf denselben Pfad und der Nummer des Eintrags. Diese Nummer nennt bei Lieferanten der Datensatz (`bills_credited`), bei Kunden nur ein GET auf den Pfad (`invoices_credited`), dort heißt der Betrag `credited_amount`.
- Die Mail einer Gutschrift kommt beim GET als Liste mit einem Eintrag unter `data`. Belege lassen sich nicht mitsenden. Ob Zoho einen Entwurf mit dem Versand öffnet, ist nicht dokumentiert, die Vorschau sagt es. Als Nachweis dient `creditnotes/{id}/emailhistory`: Eine Nummer, die vorher nicht da war, ist die neue Mail. Lässt sich die Liste nicht lesen, meldet das Programm „nicht prüfbar“.
- Erstattungen liegen unter `creditnotes/{id}/refunds` und `vendorcredits/{id}/refunds`, alle zusammen unter `creditnotes/refunds` und `vendorcredits/refunds`, beide mit dem Filter `customer_id`. Das Konto heißt beim Kunden `from_account_id`, beim Lieferanten `account_id`. Der einzelne Datensatz beim Kunden ist ohne Konto und ohne Kurs dokumentiert. Das Programm vergleicht beide deshalb nur, wenn Zoho sie nennt, fragt beim Ändern nach dem Konto und rechnet den Kurs aus `amount_bcy` und `amount_fcy` der Liste. Ein Feld `amount` hat diese Liste dort nicht.
- Nur der Datensatz einer Lieferantengutschrift nennt seine Erstattungen (`vendor_credit_refunds`). Bei einer Gutschrift für Kunden holt das Programm sie eigens, wenn mehr verbraucht ist, als die Verrechnungen ergeben.
- Eine Gutschrift lässt sich laut Zoho-Hilfe erst löschen, wenn ihre Erstattung gelöscht ist. Für das Stornieren sagt sie nichts, der nachgebaute Server lehnt auch das ab. Wie eine Erstattung in der Liste der Bankbuchungen heißt, ist nicht dokumentiert, `creditnote_refund` und `vendor_credit_refund` sind eine Annahme.
- Was mit den Rechnungen geschieht, wenn eine verrechnete Gutschrift gelöscht oder storniert wird, sagt die Dokumentation nicht. Der nachgebaute Server öffnet sie wieder, das ist eine Annahme.
- Am echten Zoho haben Erfassen und Verrechnen auf beiden Seiten und das Lösen bei einer Kundengutschrift geklappt (30.12.2026). Stornieren und Mail sind nur am nachgebauten Server geprüft.
- Eine Rechnung, auf die eine Gutschrift verrechnet ist, löscht Zoho nicht (HTTP 400, Code 12008), einen Kontakt nicht, solange ein Beleg an ihm hängt (Code 3000). Dazu zählt auch eine Gutschrift, die mit nichts verrechnet ist.
- Wiederkehrende Buchungen heißen `recurringinvoices`, `recurringbills` und `recurringexpenses`, angehalten und fortgesetzt wird mit `status/stop` und `status/resume`. Für eine einzelne wiederkehrende Eingangsrechnung nennt die Dokumentation beim Lesen und Löschen den Pfad `recurring_bills/{id}`, beim Ändern und beim Status `recurringbills/{id}`. Das Programm nimmt überall `recurringbills`. Lässt sich eine am echten Zoho in der Liste 2.7 öffnen, stimmt der Pfad, sonst bliebe jedes Zurücklesen ohne Ergebnis. Auch der Schlüssel der Liste steht dort in einem Wort, `page` in `api.py` nimmt beide Schreibweisen.
- Eine Suche, eine Sortierung und `filter_by` sind für wiederkehrende Eingangsrechnungen nicht dokumentiert, nur ein Feld `status`. Das Programm schickt es mit und prüft den Status jeder Zeile nach. Bei allen dreien ist nicht dokumentiert, welche Werte `sort_column` annimmt, deshalb sortiert dort immer das Programm.
- Der einzelne Datensatz einer wiederkehrenden Rechnung ist ohne Turnus, Abstand, Status, Summe, Zahlungsziel, `is_inclusive_tax` und `last_modified_time` dokumentiert. Turnus, Abstand und Status vergleicht das Programm trotzdem immer: Fehlen sie, soll das auffallen. Summe und Zahlungsziel vergleicht es nur, wenn Zoho sie nennt. Ob die Preise brutto sind, fragt die Maske wie bei Gutschriften, sobald eine Zeile Steuer hat.
- Bei wiederkehrenden Ausgaben stehen `paid_through_account_id`, `vendor_id` und `description` nicht unter den Feldern des Aufrufs. Das Programm schickt sie mit, und das Zurücklesen zeigt, ob Zoho sie angenommen hat. Tage tragen dort eine Uhrzeit, ein fehlendes Ende und `last_modified_time` sind ein Leerzeichen. Ein solcher Zeitstempel zählt nicht, dann vergleicht das Programm vor dem Senden die Felder selbst.
- Ein PUT auf eine wiederkehrende Eingangsrechnung antwortet laut Dokumentation nur mit einer Meldung. Das stört nicht, weil das Programm ohnehin mit einem eigenen GET zurückliest.
- Laut Zoho-Hilfe legt Zoho die Rechnungen am frühen Morgen an, Änderungen gelten nur für künftige, und beim Löschen der Vorlage bleiben die angelegten. Ob sie als Entwurf stehen bleiben oder versendet werden, ist eine Einstellung ohne Feld in der Schnittstelle. Ob Zoho nach dem Fortsetzen verstrichene Termine nachholt, ist nicht dokumentiert.
- Erfassen, Ändern, Anhalten, Fortsetzen und Löschen von wiederkehrenden Buchungen sind am echten Zoho noch nicht ausprobiert, nur am nachgebauten Server. Der legt selbst nie einen Beleg aus einer Vorlage an, er rechnet nur den nächsten Termin aus.
- Eine Erinnerung versendet `POST invoices/{id}/paymentreminder`, den Inhalt nennt vorher ein GET auf denselben Pfad. Zoho nimmt sie nur für offene Rechnungen an. Einen Schalter für die Belege der Rechnung gibt es dort nicht. Zurückgelesen wird `reminders_sent`: Es genügt „mehr als vorher“, weil Zoho zugleich von selbst erinnern kann. Ob von Hand versendete Erinnerungen sofort mitzählen, ist am echten Zoho noch nicht geprüft. Den Sammelversand (`invoices/paymentreminder`) nutzt das Programm nicht, weil er keine Vorschau hat.
- Zoho kann nach eigenen Regeln von selbst erinnern. Den nächsten Termin nennt `next_reminder_date_formatted`. Das Feld steht nicht in der Dokumentation, kommt aber mit der Rechnung.
- Umbuchungen brauchen `currency_id`, sonst liest Zoho den Betrag als Basiswährung.
- Was eine Zahlung begleicht, ändert ein PUT auf dieselbe Zahlung. Bei `vendorpayments` nennt jede Zeile dazu ihre `bill_payment_id`. Ohne sie hält das echte Zoho die Zeile für eine neue Zahlung und lehnt bei einer bezahlten Rechnung ab (Code 28011). Bei `customerpayments` heißt die Nummer `invoice_payment_id`. Sie steht nicht in der Dokumentation, aber im Datensatz. Ohne sie lehnt das echte Zoho einen höheren Betrag ab (Code 24015), wohl weil es die Zeile zur alten dazuzählt. Eine Zeile, die jetzt eine andere Rechnung nennt, geht ohne die alte Nummer hinaus. Einbehaltene Steuer (`tax_amount_withheld`) geht unverändert zurück.
- Zu `customerpayments` dokumentiert Zoho weder `currency_id` noch Kurs. Die Währung kommt dann aus `currency_code`, und fehlt der Kurs, verlangt ihn die Maske.
- PUT auf `banktransactions` nimmt nur Arten an, die keinen eigenen Beleg haben: Umbuchung, Zahlung einer Kreditkarte, Privatentnahme, Einlage und übrige Einnahmen. Ausgaben, Zahlungen und Journale ändert nur ihr eigener Pfad. Buchungen mit mehreren Zeilen (`line_items`) lässt das Programm aus.
- Ein `last_modified_time` ist bei `banktransactions` nicht dokumentiert. Ob jemand die Buchung inzwischen geändert hat, sagt deshalb der Vergleich der Felder, die ersetzt werden sollen, beim Löschen der des ganzen Datensatzes.
- Was aus einem Bankumsatz wird, wenn die Buchung davor geändert oder gelöscht wird, sagt die Dokumentation nicht. Umbuchungen mit Bankumsatz löscht das Programm deshalb nicht: Dafür gibt es `uncategorize` und `unmatch`.
- Zoho Expense ändert mit PUT nur die Felder, die mitkommen, `line_items` ist Pflicht. `reference_number` ist dafür nicht dokumentiert und geht nur mit, wenn sich die Referenz ändert. Eingereichte, genehmigte und erstattete Auslagen lässt das Programm in Ruhe. Zoho dokumentiert das nur für das Löschen.
- Das Ändern von Zahlungen, Umbuchungen und Auslagen ist nur am nachgebauten Server geprüft.
- Jede Zeile einer Lieferantengutschrift braucht einen Text, einen Namen oder einen Artikel, sonst lehnt das echte Zoho ab (Code 12020). Die Maske verlangt deshalb den Text.
- Eine Bill mit Vorsteuer braucht `is_inclusive_tax`, die Maske fragt deshalb immer brutto oder netto.
- PUT auf Journale und Ausgaben ersetzt den Datensatz; alle Zeilen gehen mit `line_id` beziehungsweise `line_item_id` zurück.
- Berichte brauchen `filter_by=TransactionDate.CustomDate`; danach wird der Zeitraum in `page_context` geprüft.
- Die Saldenliste ist die Ausnahme: mit `filter_by` summiert Zoho nur die Bewegungen seit `from_date`, ohne kommen die Salden. Weil Zoho dann den Tag nicht nennt, vergleicht das Programm jedes Konto mit der Bilanz und zeigt die Liste bei Abweichungen nicht.
- Sortiert wird im Programm nur, wenn alle Zeilen da sind. Fehlen welche, stünde sonst oben nicht der größte Betrag, sondern nur der größte der geladenen. Nach den Spalten in `sorts` sortiert dann Zoho, für die anderen werden die fehlenden Zeilen geladen.
- Bei stornierten Belegen nennt Zoho in `balance` weiter den vollen Betrag. `owed` in `values.py` macht daraus 0, bevor eine Liste ihn zeigt oder exportiert, und `sums` lässt Storniertes ganz weg. Nach „Offen“ sortiert deshalb immer das Programm: Bei Zoho stünde eine stornierte Rechnung an der Stelle ihres vollen Betrags. F11 zeigt weiter, was Zoho liefert.
- `Table.groups` sagt, welche Zeilen beim Sortieren die Plätze tauschen dürfen: die Konten eines Abschnitts untereinander, Überschriften, Summen und Bestände nie.
- `reports/salesbycustomer` nennt in `currency_code` die Währung des Kunden, `sales` und `sales_with_tax` stehen aber in der Währung der Bücher. Das Programm zeigt deshalb diese an.
- Der Start wartet auf nichts: Das Menü steht, bevor der Zugang gelesen und Zoho gefragt wird (`LateTokens`). Die Grafik beginnt erst, wenn die Verbindung steht, sonst würde eine falsche Anmeldung mehrmals gleichzeitig versucht. Zoho begrenzt Token-Anfragen.
- Bei der Firmenauswahl lädt `Ahead` schon für jede freigegebene Firma. Wer früh wählt, schließt sich dem laufenden Abruf an, statt einen zweiten zu starten. `pass-cli` wird dabei nacheinander gefragt, Zoho je Firma gleichzeitig, denn die Grenzen gelten je Organisation.
- Für den Verlauf des Geldbestands gibt es keinen Aufruf. Die Grafik fragt `reports/cashflow` einmal je Monat, vier Monate gleichzeitig (Zoho erlaubt fünf Abrufe zugleich, in bezahlten Tarifen zehn), und prüft, ob jeder Monat mit dem Endbestand des vorigen beginnt. Einnahmen und Ausgaben nennt dieser Bericht nicht getrennt.
- Eine gemeinsame Liste (`JOINED` in `modules.py`) kennt Zoho nicht. `load_next` holt von jeder Liste eine Seite und zeigt nur die Tage, zu denen keine der Listen noch etwas nachliefern kann. Der Rest wartet bis zum nächsten F8. So steht jede Zeile an ihrem Tag, und keine fehlt.
- Die Fälligkeiten (`whole` in `modules.py`) lädt das Programm vollständig und wählt selbst aus, was offen ist. Einen dokumentierten Filter für „alles Unbezahlte“ gibt es bei Eingangsrechnungen nicht, und eine übersehene Schuld wäre schlimmer als ein paar Abrufe mehr.
- Ob ein Beleg anhängt, sagt `has_attachment` in jeder Zeile der Listen `bills` und `expenses`. Für Ausgaben nennt die Dokumentation das Feld nicht, dort steht nur `expense_receipt_name`; das Programm nimmt beide. Einen Filter danach gibt es nicht, deshalb lädt 2.10 den ganzen Zeitraum. Fehlen alle diese Felder, meldet das Programm einen Fehler, statt zu raten.
- Die Berichte stehen nicht in der API-Dokumentation, ein Parameter für Spalten je Monat ist nicht bekannt. GuV nach Monaten fragt deshalb `reports/profitandloss` je Monat und einmal für den ganzen Zeitraum. Weil Zoho Konten ohne Buchung im Zeitraum weglässt, werden die Bäume über `account_id` zusammengelegt. Das Blättern tauscht ganze Spalten aus, statt zu schieben, weil ein abgeschnittener Betrag wie ein anderer Betrag aussieht.
- Den Saldo eines Bankkontos nennt Zoho nur für heute (`balance` in `bankaccounts`, in der Währung des Kontos). Der Kontoauszug zieht davon alle Bewegungen seit dem Beginn ab, auch die nach dem Ende. In `banktransactions` ist `debit` ein Eingang und `credit` ein Ausgang, bei Kreditkarten ist `balance` die Schuld und hat das umgekehrte Vorzeichen. Fehlt eine Bewegung, passt der Anfangsbestand nicht zur Bilanz des Vortags, und das Programm sagt es. Konten ohne Saldo lässt Zoho in der Bilanz weg.
- Die Nummer einer Bankbewegung ist bei Ausgaben, Zahlungen und Journalen die Nummer des Belegs, deshalb kann der Kontoauszug ihn öffnen.
- Offene Bankumsätze fehlen in `banktransactions` mit `Status.All`, es gibt sie nur mit `filter_by=Status.Uncategorized`. Das Programm fragt je Bankkonto und prüft den Status jeder Zeile nach. Welche Konten offene haben, sagt `uncategorized_transactions` in `bankaccounts`.
- Auch hier ist `debit` ein Eingang. Vorschläge kommen von `banktransactions/uncategorized/{id}/match`, zugeordnet wird mit POST auf denselben Pfad. Unter den Vorschlägen stehen auch offene Rechnungen, die sich so nicht zuordnen lassen, denn verlangt ist eine Buchung.
- Eine Buchung mit einem Bankumsatz dahinter nennt ihn in `imported_transaction_id`. `uncategorize` und `unmatch` wollen diese Nummer, nicht die der Buchung. `uncategorize` löscht die Buchung, die aus dem Umsatz entstanden ist, `unmatch` lässt sie stehen. Am echten Zoho fehlte die Nummer einmal direkt nach dem Zuordnen und stand kurz danach da. Deshalb liest das Programm die Listen bis zu zweimal neu, bevor es eine Abweichung meldet.
- `categorize` hat eigene Pfade für Ausgaben (`/expenses`), Zahlungsausgänge (`/vendorpayments`) und Zahlungseingänge (`/customerpayments`). Bei den beiden Zahlungen ist `currency_id` nicht dokumentiert, die Währung kommt vom Kontakt. Bei Ausgaben fehlt `payment_mode`. Umbuchung, Privatentnahme und die übrigen Einnahmen gehen über den allgemeinen Pfad mit `transaction_type`.
- Der Bankabgleich ist nur am nachgebauten Server geprüft. Welche Buchungen Zoho vorschlägt und wie es ablehnt, was nicht aufgeht, ist dort eine Annahme. Für das Abstimmen des Endsaldos (`reconciliations`) gibt es keine Dokumentation.
- Für die Kontoübersicht dokumentiert Zoho keinen brauchbaren Aufruf: Bei `contacts/{id}/statements` fehlt der Inhalt der Antwort. Das Programm lädt deshalb den Kontakt und alle seine Rechnungen, Gutschriften, Zahlungen und Ausgaben, rechnet den Saldo selbst und vergleicht ihn mit `outstanding_…_amount` abzüglich `unused_credits_…_amount`. Ausbuchungen und einbehaltene Steuer stehen nur in der einzelnen Rechnung, Erstattungen in einer eigenen Liste und Journale in keiner. Was fehlt, bekommt eine eigene Zeile, statt still zu fehlen. Den Tag einer Ausbuchung nennt auch die Rechnung nicht, nur `write_off_amount`. Er kommt aus `chartofaccounts/transactions` des Kontos „Bad Debt“, auf das Zoho laut Hilfe ausbucht. Der Betrag dort ist nicht verwendet, weil die Dokumentation seine Währung offen lässt. Wie eine solche Zeile ihre Rechnung nennt, ist nicht dokumentiert: Das Programm vergleicht `transaction_id`, `entry_number` und `reference_number` und lässt ohne Treffer die Zeile ohne Datum stehen. Gesucht wird nur, wenn der Saldo abweicht. Für Lieferantengutschriften ist kein Filter nach Lieferant dokumentiert, und einen unbekannten Filter übergeht Zoho ohne Fehler. Deshalb prüft das Programm in jeder Zeile, zu wem sie gehört.
- Für das Zahlungsverhalten genügt die Liste der Rechnungen: `last_payment_date` steht in jeder Zeile. Einen Filter nach diesem Tag gibt es nicht, deshalb lädt das Programm alle Rechnungen. Gezählt wird nach dem Tag der Zahlung, nicht nach dem der Rechnung. Sonst sähen die jüngsten Monate zu gut aus, weil dort die langsamen Kunden noch nicht bezahlt haben. Fehlt das Feld in allen Zeilen, meldet das Programm einen Fehler, statt zu raten.
- Die Liste der Zahlungen nennt keine Währung. Sie kommt aus dem Kontakt, denn Zoho bucht Zahlungen in dessen Währung.
- Kontakte, Artikel, Kontenplan und Währungsanpassungen brauchen ihren `filter_by`, sonst fehlt still etwas.
- TIN, VRN und Tax Number sind Zusatzfelder, erkannt an den Wörtern ihres Namens. Ihre Nummern kommen aus `settings/fields`, für Lieferanten mit `entity=vendor`, für Kunden mit `entity=contact`.
- Die Bankverbindung eines Lieferanten lässt sich über die Schnittstelle nicht anlegen. `POST contacts/{id}/bankaccount` ist laut Dokumentation für den Einzug über einen Zahlungsdienst gedacht und verlangt ihn in `gateway`; ohne ihn lehnt das echte Zoho ab („Invalid value passed for gateway“). Einen Dienst wie `stripe` mitzuschicken, würde das Konto des Lieferanten womöglich für einen Einzug hinterlegen. Die Maske hat deshalb keine Bankfelder, die Ansicht zeigt `bank_accounts` am Kontakt.
- `expenses` mit Datum und `filter_by` zusammen ignoriert das Datum; das Programm schickt nie beides und prüft die Zeilen selbst nach.
- Ein GET mit leerem Körper darf wiederholt werden, ein Schreibaufruf nie.
- Zoho Expense: jede neue Auslage ist erstattungsfähig, liegt in einem Entwurf und wird nie eingereicht.
- Unter 300 verbleibenden Abrufen am Tag hört das Programm auf, damit andere Programme am selben Zugang Luft behalten.
