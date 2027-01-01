"""The English texts. The key is the German text as it stands in the code, {} is where a value goes."""

ENGLISH: dict[str, str] = {
    # lists and records
    "Rechnungen": "Invoices",
    "Rechnung": "Invoice",
    "Angebote": "Quotes",
    "Angebot": "Quote",
    "Aufträge": "Sales orders",
    "Auftrag": "Sales order",
    "Zahlungseingänge": "Payments received",
    "Zahlungseingang": "Payment received",
    "Gutschriften": "Credit notes",
    "Gutschrift": "Credit note",
    "Wiederkehrende Rechnungen": "Recurring invoices",
    "Wiederkehrende Rechnung": "Recurring invoice",
    "Kunden": "Customers",
    "Kunde": "Customer",
    "Eingangsrechnungen": "Bills",
    "Eingangsrechnung": "Bill",
    "Ausgaben": "Expenses",
    "Ausgabe": "Expense",
    "Zahlungsausgänge": "Payments made",
    "Zahlungsausgang": "Payment made",
    "Lieferanten": "Vendors",
    "Lieferant": "Vendor",
    "Lieferantengutschriften": "Vendor credits",
    "Lieferantengutschrift": "Vendor credit",
    "Bestellungen": "Purchase orders",
    "Bestellung": "Purchase order",
    "Wiederkehrende Eingangsrechnungen": "Recurring bills",
    "Wiederkehrende Eingangsrechnung": "Recurring bill",
    "Wiederkehrende Ausgaben": "Recurring expenses",
    "Wiederkehrende Ausgabe": "Recurring expense",
    "Bankkonten": "Bank accounts",
    "Bankkonto": "Bank account",
    "Bankbuchungen": "Bank transactions",
    "Bankbuchung": "Bank transaction",
    "Journale": "Journals",
    "Journal": "Journal",
    "Kontenplan": "Chart of accounts",
    "Steuersätze": "Tax rates",
    "Steuersatz": "Tax rate",
    "Währungen": "Currencies",
    "Währung": "Currency",
    "Anlagen": "Fixed assets",
    "Anlage": "Fixed asset",
    "Projekte": "Projects",
    "Projekt": "Project",
    "Tags": "Tags",
    "Bedingungen": "Terms",
    "PDF-Vorlage": "PDF template",
    "leer, Zoho setzt seine Vorgabe ein, falls es eine gibt": "empty, Zoho puts in its default if there is one",
    "Text in Zeile {}": "text in line {}",
    "Steuer in Zeile {}": "tax in line {}",
    "Journal {} vom {}": "journal {} of {}",
    "{} hat noch nicht begonnen": "{} has not begun yet",
    "Referenz wie in {}": "Reference as in {}",
    "Alle Beträge wie in {}": "All amounts as in {}",
    "Beträge wie in {}: Zeile {}": "Amounts as in {}: line {}",
    "Nennt noch einen anderen Monat: {}": "Still names another month: {}",
    "Nicht übernommen: {}": "Not taken over: {}",
    "Menge in Zeile {}": "quantity in line {}",
    "Steht noch wie in {}: {}": "Still as in {}: {}",
    "Steht noch wie in {}, war dort aber neu: {}": "Still as in {}, but was new there: {}",
    "F4 für mehrere Zeilen": "F4 for several lines",
    "Enter beginnt eine neue Zeile, F2 übernimmt, F12 bricht ab": "Enter starts a new line, F2 applies, F12 cancels",
    "Nicht übernommen, es gibt nur eine Rechnung zum Vergleich: {}": "Not taken over, there is only one invoice to "
    "compare with: {}",
    "Nicht übernommen, weil es sich zuletzt geändert hat: {}": "Not taken over because it changed last time: {}",
    "{} rechnete erfasste Zeiten ab. Diese hier tut das nicht, dafür gibt es 5.5 im Menü.": "{} billed recorded time. "
    "This one does not, that is what 5.5 in the menu is for.",
    "noch keine Rechnung dieses Kunden": "no invoice of this customer yet",
    "Artikel": "Item",
    "Benutzer": "User",
    "Auslagen": "Employee expenses",
    "Auslage": "Employee expense",
    "Expense-Berichte": "Expense reports",
    "Expense-Bericht": "Expense report",
    "Händler": "Merchant",
    "Kategorien": "Categories",
    "Kategorie": "Category",
    "Vorschüsse": "Advances",
    "Vorschuss": "Advance",
    "Reisen": "Trips",
    "Reise": "Trip",
    "Geldausgänge": "Money out",
    "Geldausgang": "Money out",
    "Fälligkeiten": "Due dates",
    "Fälligkeit": "Due date",
    "Fehlende Belege": "Missing receipts",
    "GuV nach Monaten": "P&L by month",
    "Zahlungsverhalten": "Payment behaviour",
    "Dauer": "Days",
    "Verzug": "Late",
    "Letzte 3": "Last 3",
    "Höchster": "Highest",
    "Pünktlich %": "On time %",
    "Bezahlt am": "Paid on",
    "Bitte einen Kunden wählen": "Please choose a customer",
    "Zoho nennt in der Liste der Rechnungen keinen Zahlungstag": "Zoho's list of invoices names no day of payment",
    "Achtung: Bei bezahlten Rechnungen fehlt der Zahlungstag, sie sind hier nicht enthalten: {}.": "Note: paid "
    "invoices without a day of payment are not included here: {}.",
    "Bezahlt vom {} bis {}, offen Stand heute": "Paid from {} to {}, open as of today",
    "Offen {}": "Open {}",
    "Im Zeitraum wurde keine Rechnung bezahlt": "No invoice was paid in the period",
    "am Tag der Fälligkeit": "on the due date",
    "1 Tag nach Fälligkeit": "1 day late",
    "{} Tage nach Fälligkeit": "{} days late",
    "1 Tag vor Fälligkeit": "1 day early",
    "{} Tage vor Fälligkeit": "{} days early",
    "1 Rechnung bezahlt": "1 invoice paid",
    "{} Rechnungen bezahlt": "{} invoices paid",
    "{}, im Schnitt {}, {} % pünktlich": "{}, on average {}, {} % on time",
    "Dauer in Tagen ab Rechnungsdatum, Verzug ab Fälligkeit, Minus heißt früher. "
    "Enter zeigt die Rechnungen des Kunden": "Days from the invoice date, late from the due date, minus means early. "
    "Enter shows the invoices of the customer",
    "Dauer in Tagen ab Rechnungsdatum, Verzug ab Fälligkeit, bei offenen bis heute. "
    "Enter öffnet die Rechnung": "Days from the invoice date, late from the due date, for open ones up to today. "
    "Enter opens the invoice",
    "Kontoübersicht": "Account overview",
    "Mehrere Menüpunkte heißen so: {}": "Several menu entries have this name: {}",
    "F4 wählt den Kontakt": "F4 chooses the contact",
    "Achtung: Belege in anderer Währung als {} fehlen in dieser Übersicht: {}.": (
        "Attention: Documents in a currency other than {} are missing from this overview: {}."
    ),
    "Direkt bezahlt": "Paid directly",
    "Ausgleich": "Settled",
    "Anlagenverkauf": "Sale",
    "Wert der Anlage": "Asset value",
    "Ausbuchung": "Write-off",
    "Gutschriften {}": "Credits {}",
    "Ausbuchungen {}": "Written off {}",
    "Erstattungen {}": "Refunds {}",
    "Ohne Datum": "Undated",
    "Offen {} {}": "Open {} {}",
    "davon überfällig {}": "overdue {}",
    "Rechnungen {}": "Billed {}",
    "Zahlungen {}": "Paid {}",
    "Direkt bezahlt {}": "Paid directly {}",
    "Minus heißt Guthaben": "Minus means credit",
    "Entwürfe nicht enthalten: {}": "Drafts left out: {}",
    "Kontakte werden geladen ...": "Loading contacts ...",
    "Für die Kontoübersicht bitte einen Lieferanten oder Kunden wählen": (
        "Please choose a vendor or customer for the account overview"
    ),
    "Eine Kontoübersicht gibt es nur bei Lieferanten und Kunden": (
        "Only vendors and customers have an account overview"
    ),
    "Enter öffnet die Buchung, F7 ändert den Zeitraum, F4 wählt einen anderen Kontakt": (
        "Enter opens the entry, F7 changes the period, F4 chooses another contact"
    ),
    "Zoho nennt bei einer Buchung vom {} keinen Betrag": "Zoho does not name the amount of an entry of {}",
    "Achtung: Zoho nennt den offenen Betrag nicht, der Saldo ist nicht geprüft.": (
        "Attention: Zoho does not name the open amount, the balance is not checked."
    ),
    "Der Saldo stimmt mit dem offenen Betrag in Zoho überein": "The balance agrees with the open amount in Zoho",
    "Ausbuchungen, Erstattungen, Abzüge oder Journale": "Write-offs, refunds, deductions or journals",
    "Achtung: Bis heute fehlen hier {} {} aus Ausbuchungen, Erstattungen, Abzügen oder Journalen. "
    "Zoho nennt sie nicht einzeln, der Saldo kann deshalb abweichen.": (
        "Attention: Up to today {} {} from write-offs, refunds, deductions or journals are missing here. "
        "Zoho does not list them, so the balance may be off."
    ),
    "Achtung: {} {} nennt Zoho nicht einzeln, siehe die Zeile ohne Datum. Die Salden davor enthalten sie nicht.": (
        "Attention: Zoho does not list {} {}, see the undated line. The balances above do not include it."
    ),
    "Enter auf einem Konto öffnet das Kontoblatt. Cent und Kontonummern stehen im Export": (
        "Enter on an account opens its transactions. Cents and account codes are in the export"
    ),
    "{} bis {}, {} von {} Monaten. Links und Rechts blättern": "{} to {}, {} of {} months. Left and Right turn",
    "Das sind {} Monate, möglich sind höchstens {}": "That is {} months, the most is {}",
    "Achtung: Die Monate ergeben zusammen nicht den ganzen Zeitraum, zum Beispiel bei {}.": (
        "Attention: The months do not add up to the whole period, for example for {}."
    ),
    "Die Summe der Monate stimmt mit dem Bericht über den ganzen Zeitraum überein": (
        "The months add up to the report for the whole period"
    ),
    "Fehlender Beleg": "Missing receipt",
    ". Es fehlt kein Beleg": ". No receipt is missing",
    "Zoho nennt in dieser Liste nicht, ob ein Beleg anhängt": "Zoho does not say here whether a receipt is attached",
    # columns and fields
    "Datum": "Date",
    "Nummer": "Number",
    "Referenz": "Reference",
    "Fällig": "Due",
    "Status": "Status",
    "Whg": "Cur",
    "Gesamt": "Total",
    "Offen": "Open",
    "Kurs": "Exchange rate",
    "Netto": "Net",
    "Steuer": "Tax",
    "Betreff": "Subject",
    "Per Mail versendet": "Sent by email",
    "Mail senden": "Send email",
    "Erinnern": "Remind",
    "Nächster Monat": "Next month",
    "Für den nächsten Monat anlegen": "Enter for the next month",
    "Für den nächsten Monat anlegen lassen sich nur Journale": "Only journals can be entered for the next month",
    "Für welchen Monat anlegen?": "Enter for which month?",
    "{} von {}": "{} of {}",
    "Erinnert": "Reminded",
    "Erinnerungen": "Reminders",
    "Zuletzt erinnert": "Last reminded",
    "Bisher erinnert": "Reminded so far",
    "noch nie": "never",
    "{} Mal, zuletzt am {}": "{}x, last on {}",
    "Zahlungserinnerung": "Payment reminder",
    "Zahlungserinnerung senden": "Send payment reminder",
    "Zahlungserinnerung zu {} senden": "Send payment reminder for {}",
    "Erinnern lässt sich nur an offene Rechnungen": "Only open invoices can be reminded of",
    "Diese Rechnung ist noch ein Entwurf: erst senden (Code 7) oder mit F9 als versendet markieren": (
        "This invoice is still a draft: send it first (code 7), or mark it as sent with F9"
    ),
    "Datiert erst auf den {}: Ist wirklich dieser Beleg gemeint?": "Dated only {}: is this really the one you mean?",
    "Diese Rechnung ist noch nicht überfällig.": "This invoice is not overdue yet.",
    "Die letzte Erinnerung ging erst am {} hinaus.": "The last reminder was sent only on {}.",
    "Zoho zählt keine neue Erinnerung": "Zoho counts no new reminder",
    "Zoho erinnert auch von selbst, am {}.": "Zoho will also send a reminder by itself, on {}.",
    "An": "To",
    "Kopie an": "Copy to",
    "F4 Auswahl, mehrere mit Komma": "F4 choice, several with commas",
    "Belege mitsenden": "Send receipts along",
    "Absender": "Sender",
    "Blindkopie laut Zoho": "Blind copy by Zoho",
    "Anhänge": "Attachments",
    "nennt Zoho nicht": "not named by Zoho",
    "Keine gültige Mailadresse: {}": "Not a valid email address: {}",
    "Eine stornierte Rechnung wird nicht versendet": "A void invoice is not sent",
    "Zoho hat keinen Mailtext geliefert": "Zoho has not returned a text for the email",
    "Hier hängen keine Belege zum Mitsenden": "There are no receipts here to send along",
    "Nach der Einstellung in Zoho hängt kein PDF an dieser Mail.": "By the setting in Zoho this email has no PDF.",
    "Die Rechnung ist noch ein Entwurf. Mit dem Versand wird sie gültig und zählt in den Büchern.": "The invoice is "
    "still a draft. Sending it makes it valid, and it counts in the books.",
    "Das Angebot ist noch ein Entwurf. Mit dem Versand gilt es als versendet.": "The quote is still a draft. "
    "Sending it marks it as sent.",
    "Das Angebot galt nur bis {}.": "The quote was valid only until {}.",
    "Der Status des Angebots ist schon: {}": "The quote already has the status: {}",
    "{} {} ging schon einmal per Mail hinaus.": "{} {} has been sent by email before.",
    "noch ein Entwurf": "still a draft",
    "{} per Mail senden": "Send {} by email",
    "{} {} per Mail senden": "Send {} {} by email",
    "Per Mail gehen von hier nur Rechnungen, Angebote, Aufträge, Gutschriften und Bestellungen hinaus": (
        "Only invoices, quotes, sales orders, credit notes and purchase orders can be sent by email from here"
    ),
    "In Rechnung umwandeln": "Convert to invoice",
    "In eine Rechnung umwandeln lassen sich nur Angebote, Aufträge und Bestellungen": (
        "Only quotes, sales orders and purchase orders can be converted to an invoice or a bill"
    ),
    "Zoho bereitet die Mail vor ...": "Zoho prepares the email ...",
    "* Pflichtfeld. F4 Auswahl, F2 Vorschau. Der Text kommt aus der Vorlage in Zoho": "* required. F4 choice, "
    "F2 preview. The text comes from the template in Zoho",
    "Mailadressen": "Email addresses",
    "Zum Senden [bold]{}[/] eintippen ===>": "To send, type [bold]{}[/] ===>",
    "Eine Mail lässt sich nicht zurückholen. F12 bricht ab": "An email cannot be called back. F12 cancels",
    "Wird gesendet, bitte warten ...": "Sending, please wait ...",
    "gesendet": "sent",
    "Schon einmal gesendet: {}": "Sent before: {}",
    "Es ist nicht sicher, ob die Mail hinausging. Erst in Zoho nachsehen, nicht noch einmal senden.": "It is not "
    "certain that the email went out. Look in Zoho first, do not send again.",
    "Notiz": "Note",
    "Positionen": "Line items",
    "Bezeichnung": "Name",
    "Beschreibung": "Description",
    "Konto": "Account",
    "Menge": "Quantity",
    "Preis": "Price",
    "Betrag": "Amount",
    "Belege": "Receipts",
    "Beleg": "Receipt",
    "Datei": "File",
    "Größe": "Size",
    "Gültig bis": "Valid until",
    "Zahlart": "Payment mode",
    "Übrig": "Unused",
    "Bankgebühr": "Bank charges",
    "Eingang auf": "Deposited to",
    "Angerechnet": "Applied",
    "Name": "Name",
    "Turnus": "Frequency",
    "Nächste": "Next",
    "Firma": "Company",
    "Mail": "Email",
    "Telefon": "Phone",
    "Mobil": "Mobile",
    "Internet": "Website",
    "Zahlungsziel": "Payment terms",
    "Anschrift": "Address",
    "Ansprechpartner": "Contact persons",
    "Vorname": "First name",
    "Nachname": "Last name",
    "Zusatzfelder": "Custom fields",
    "Feld": "Field",
    "Wert": "Value",
    "Angelegt": "Created",
    "Preise brutto": "Prices incl. tax",
    "Zahlungen": "Payments",
    "Bezahlt über": "Paid through",
    "Betrag brutto": "Amount incl. tax",
    "Steuerbetrag": "Tax amount",
    "Nicht angerechnet": "Not applied",
    "Bankverbindung": "Bank details",
    "Bank": "Bank",
    "Kontonummer": "Account number",
    "Kontoinhaber": "Account holder",
    "SWIFT/Bankcode": "SWIFT/bank code",
    "Code": "Code",
    "Art": "Type",
    "Saldo": "Balance",
    "Saldo Basis": "Base balance",
    "Kontakt": "Contact",
    "S/H": "D/C",
    "Buchungszeilen": "Journal lines",
    "Übergeordnet": "Parent",
    "Prozent": "Percent",
    "Gültig ab": "Valid from",
    "Basis": "Base",
    "Gekauft": "Purchased",
    "Anschaffung": "Cost",
    "Buchwert": "Book value",
    "Abrechnung": "Billing",
    "Stunden": "Hours",
    "Satz": "Rate",
    "Einheit": "Unit",
    "Rolle": "Role",
    "Bericht": "Report",
    "Erstattungsfähig": "Reimbursable",
    "Berichtsname": "Report name",
    "Von": "From",
    "Bis": "To",
    "Von wem": "Submitted by",
    "Beginn": "Start",
    "Wer": "Who",
    "Empfänger": "Recipient",
    "Konto oder Rechnungen": "Account or bills",
    "Tage": "Days",
    "Gegenkonto": "Offset account",
    "Kontakt oder Text": "Contact or text",
    "Eingang": "In",
    "Ausgang": "Out",
    "Anzahl": "Count",
    "Umsatz netto": "Sales excl. tax",
    "Umsatz brutto": "Sales incl. tax",
    "Umsatz": "Sales",
    "Zeit": "Time",
    "Aktion": "Action",
    "Ergebnis": "Result",
    "Kontrolle": "Check",
    "Zoho-ID": "Zoho ID",
    "Meldung": "Message",
    "Bereich": "Area",
    "Nummer oder Name": "Number or name",
    "Rechnungsnummer": "Bill number",
    "Zeilen": "Lines",
    "Zeilenbetrag": "Line amount",
    # choices and actions
    "Alle": "All",
    "Alles": "All",
    "Entwurf": "Draft",
    "Versendet": "Sent",
    "Überfällig": "Overdue",
    "Teilbezahlt": "Partially paid",
    "Bezahlt": "Paid",
    "Storniert": "Void",
    "Angenommen": "Accepted",
    "Abgelehnt": "Declined",
    "Abgerechnet": "Invoiced",
    "Teils abgerechnet": "Partially invoiced",
    "Abgelaufen": "Expired",
    "Aktiv": "Active",
    "Inaktiv": "Inactive",
    "Eingeladen": "Invited",
    "Berechenbar": "Billable",
    "Nicht berechenbar": "Non-billable",
    "Erstattet": "Reimbursed",
    "Nicht kategorisiert": "Uncategorized",
    "Kategorisiert": "Categorized",
    "Manuell": "Manually added",
    "Zugeordnet": "Matched",
    "Ausgeschlossen": "Excluded",
    "Vermögen": "Assets",
    "Verbindlichkeiten": "Liabilities",
    "Eigenkapital": "Equity",
    "Ertrag": "Income",
    "Aufwand": "Expenses",
    "Eingereicht": "Submitted",
    "Genehmigt": "Approved",
    "Zurückgewiesen": "Rejected",
    "Zu zahlen": "To pay",
    "Zu erhalten": "To receive",
    "Als versendet markieren (ohne Mail)": "Mark as sent (no email)",
    "Stornieren": "Void",
    "Als angenommen markieren": "Mark as accepted",
    "Als abgelehnt markieren": "Mark as declined",
    "Aktivieren": "Activate",
    "Deaktivieren": "Deactivate",
    "Stilllegen": "Make inactive",
    "Entwurf öffnen": "Convert to open",
    "Der Benutzer kann sich danach mit seiner Rolle in Zoho anmelden.": "The user can then sign in to Zoho with their "
    "role.",
    "Der Benutzer kommt danach nicht mehr in diese Firma in Zoho.": "The user can then no longer open this company in "
    "Zoho.",
    # menu
    "1 Verkauf": "1 Sales",
    "2 Einkauf": "2 Purchases",
    "3 Bank": "3 Banking",
    "4 Buchhaltung": "4 Accounting",
    "5 Zeiten und Stammdaten": "5 Time and master data",
    "6 Berichte": "6 Reports",
    "7 Expense": "7 Expense",
    "8 System": "8 System",
    "Wiederk. Rechnungen": "Recurring invoices",
    "Wiederk. Eingangsrechnungen": "Recurring bills",
    "Wiederk. Ausgaben": "Recurring expenses",
    "Umbuchung erfassen": "New transfer",
    "Kontoauszug": "Statement",
    "Gewinn und Verlust": "Profit and loss",
    "Bilanz": "Balance sheet",
    "Saldenliste": "Trial balance",
    "Kapitalfluss": "Cash flow statement",
    "Kontoblatt": "Account transactions",
    "Umsatz nach Kunden": "Sales by customer",
    "Steuerübersicht": "Tax summary",
    "Firma wechseln": "Change company",
    "Schreibmodus ein oder aus": "Write mode on or off",
    "Buchungsprotokoll": "Booking log",
    "Verbindung prüfen": "Check connection",
    "Hilfe": "Help",
    # the entry names the other language, in that language
    "Switch to English": "Auf Deutsch umstellen",
    "English": "Deutsch",
    # forms
    "TIN": "TIN",
    "9 Ziffern": "9 digits",
    "VRN": "VRN",
    "8 Ziffern und Buchstabe": "8 digits and a letter",
    "Tax Number": "Tax Number",
    "Steuernummer in freier Form, zum Beispiel aus dem Ausland": "tax number in any form, for example from abroad",
    "Straße": "Street",
    "Ort": "City",
    "Land": "Country",
    "Tage, 0 = sofort fällig": "days, 0 = due on receipt",
    "Bank Transfer": "Bank Transfer",
    "Cash": "Cash",
    "Credit Card": "Credit Card",
    "M-Pesa": "M-Pesa",
    "Cheque": "Cheque",
    "Bank Remittance": "Bank Remittance",
    "Basiswährung je Einheit, bei Basiswährung leer": "base currency per unit, empty for the base currency",
    "Preise sind": "Prices are",
    "brutto": "incl. tax",
    "netto": "excl. tax",
    "Pflicht, sobald eine Zeile Steuer über 0 % hat": "required as soon as a line has tax above 0 %",
    "Text": "Text",
    "leer: sofort": "empty: on receipt",
    "F4 Dateiauswahl, F10 Zwischenablage, angehängt nach der Buchung": (
        "F4 choose a file, F10 clipboard, attached after the booking"
    ),
    "leer: Summe der Rechnungen": "empty: total of the lines",
    "leer: offener Betrag": "empty: open amount",
    "leer: Zoho vergibt sie": "empty: Zoho assigns it",
    "Soll/Haben": "Debit/credit",
    "Soll": "Debit",
    "Haben": "Credit",
    "Umbuchung": "Transfer",
    "Von Konto": "From account",
    "Nach Konto": "To account",
    "Bericht (Entwurf)": "Report (draft)",
    "Kontrollnummer": "Control number",
    "Feld Control Number, von der EFD-Quittung": "field Control Number, from the EFD receipt",
    "ja: privat bezahlt, nein: von der Firma bezahlt": "yes: paid privately, no: paid by the company",
    "Konto der Firma, das bezahlt hat, F4 Auswahl": "account of the company that paid, F4 choices",
    "Konten": "Accounts",
    "Konten, Erlöse zuerst": "Accounts, income first",
    "Konten zur Art": "Accounts for this type",
    "Alle Konten": "All accounts",
    "Nur mit Saldo": "With a balance only",
    "Ohne Saldo": "Without a balance",
    "Mit allen aktiven Konten, davon ohne Saldo: {}": "With all active accounts, of these without a balance: {}",
    "Enter auf einem Konto öffnet das Kontoblatt, F6 zeigt auch Konten ohne Saldo": (
        "Enter on an account opens its transactions, F6 also shows accounts without a balance"
    ),
    "Geldkonten": "Bank and cash accounts",
    "Berichte im Entwurf": "Draft reports",
    "Offene Eingangsrechnungen": "Open bills",
    "Offene Rechnungen": "Open invoices",
    # kinds of bookings
    "Erstattung Ausgabe": "Expense refund",
    "Rückzahlung": "Refund",
    "Erstattung": "Refund",
    "Sonstige Einnahme": "Other income",
    "Zinsen": "Interest",
    "Einzahlung": "Deposit",
    "Privatentnahme": "Owner drawing",
    "Zahlung Kreditkarte": "Card payment",
    "Verkauf ohne Rechnung": "Sale without invoice",
    "Rückgabe": "Sales return",
    "Währungsanpassung": "Currency adjustment",
    "Einlage": "Owner contribution",
    "Eröffnung": "Opening balance",
    # what one can do with a row
    "Ändern": "Edit",
    "Kopieren": "Copy",
    "Löschen": "Delete",
    "Anzeigen": "Show",
    "Zahlung erfassen": "Enter payment",
    # months and large numbers in the chart
    "Jan": "Jan",
    "Feb": "Feb",
    "Mär": "Mar",
    "Apr": "Apr",
    "Mai": "May",
    "Jun": "Jun",
    "Jul": "Jul",
    "Aug": "Aug",
    "Sep": "Sep",
    "Okt": "Oct",
    "Nov": "Nov",
    "Dez": "Dec",
    " Mrd": " bn",
    " Mio": " M",
    " Tsd": " k",
    # results and levels
    "gebucht": "booked",
    "abgelehnt": "refused",
    "unklar": "unclear",
    "gesperrt": "locked",
    "lesen": "read",
    "schreiben": "write",
    "Es ist nicht sicher, ob gebucht wurde. Erst in Zoho nachsehen, nicht noch einmal buchen.": "It is not certain "
    "whether this was booked. Look in Zoho first, do not book again.",
    # command line
    "Einstellungen: {}": "Settings: {}",
    "{}: {}, gespeichert in {}": "{}: {}, saved in {}",
    "Gespeichert in {}": "Saved in {}",
    "Noch keine Firma eingerichtet: zoho-terminal einrichten": "No company set up yet: zoho-terminal setup",
    "Firma {!r} ist nicht eingerichtet. Bekannt: {}": "Company {!r} is not set up. Known: {}",
    "Stufe {!r} gibt es nicht. Möglich: {}": "There is no level {!r}. Possible: {}",
    "die echten Bücher lesen": "read the real books",
    "die echten Bücher lesen und nach Bestätigung ändern": "read the real books and change them after confirmation",
    "{}: Das Programm darf dann auf diesem Rechner {}.": "{}: On this computer the program may then {}.",
    "{}: Angaben geändert, deshalb wieder gesperrt": "{}: details changed, therefore locked again",
    "Terminal für Zoho Books und Zoho Expense": "Terminal for Zoho Books and Zoho Expense",
    "erfundene Daten, ohne Verbindung zu Zoho": "invented data, no connection to Zoho",
    "firma, einrichten oder freigabe": "company, setup or release",
    "Die Freigabe braucht eine Eingabe von Hand.": "A release has to be typed in by hand.",
    "Nicht geändert.": "Not changed.",
    "keine": "none",
    "Angaben fehlen oder sind zu viel": "words are missing or too many",
    "Angaben nicht verstanden": "words not understood",
    "Zur Bestätigung {} eintippen: ": "Type {} to confirm: ",
    # guided setup
    "Die Einrichtung stellt Fragen und braucht eine Konsole.": "The setup asks questions and needs a console.",
    "Abgebrochen.": "Cancelled.",
    "Fertig. Start mit: zoho-terminal": "Done. Start with: zoho-terminal",
    "Buchen ist noch gesperrt. Freigabe: zoho-terminal freigabe {} schreiben": "Booking is still locked. To release "
    "it: zoho-terminal release {} write",
    "Eingerichtet, aber noch gesperrt. Freigabe: zoho-terminal freigabe {} lesen": "Set up, but still locked. To "
    "release it: zoho-terminal release {} read",
    "Einrichtung: Zoho Books in diesem Terminal öffnen. Abbrechen geht jederzeit mit Strg+C.": "Setup: open Zoho Books "
    "in this terminal. Ctrl+C cancels at any time.",
    "Wie endet die Adresse von Zoho Books im Browser?": "How does the address of Zoho Books in your browser end?",
    "Nummer: ": "Number: ",
    "Bitte eine Zahl von 1 bis {}.": "Please type a number from 1 to {}.",
    "Auch Zoho Expense benutzen? (j/N) ": "Use Zoho Expense as well? (y/N) ",
    "Jetzt braucht das Programm einen eigenen API-Zugang. Den gibt Zoho kostenlos:": "Now the program needs an API "
    "login of your own. Zoho gives it for free:",
    "  1. {} öffnen und mit dem Zoho-Konto anmelden": "  1. Open {} and sign in with your Zoho account",
    "  2. „Self Client“ wählen und anlegen": "  2. Choose “Self Client” and create it",
    "  3. Reiter „Client Secret“: Client ID und Client Secret hierher kopieren": "  3. Tab “Client Secret”: copy "
    "Client ID and Client Secret to here",
    "Client Secret (bleibt beim Einfügen unsichtbar): ": "Client Secret (stays invisible when you paste it): ",
    "  4. Reiter „Generate Code“, als Scope diese Zeile einfügen:": "  4. Tab “Generate Code”, paste this line as "
    "the scope:",
    "  5. Dauer 10 Minuten, eine beliebige Beschreibung, dann „Create“ und den Code hierher kopieren": "  5. Duration "
    "10 minutes, any description, then “Create”, and copy the code to here",
    "Client ID und Secret neu eingeben? (j/N) ": "Type Client ID and Secret again? (y/N) ",
    "Hier fehlt noch etwas.": "Something is missing here.",
    "Verbindung steht.": "Connected.",
    "Welche? Nummern mit Komma, Enter für alle: ": "Which ones? Numbers with commas, Enter for all: ",
    "Kürzel für {}, für Start und Freigabe [{}]: ": "Short word for {}, for the start and the release [{}]: ",
    "Wort zum Bestätigen von Buchungen [{}]: ": "Word that confirms bookings [{}]: ",
    "2 bis 20 Buchstaben oder Ziffern.": "2 to 20 letters or digits.",
    "2 bis 20 Buchstaben oder Ziffern, und kein Kürzel zweimal.": "2 to 20 letters or digits, and no word twice.",
    "Benutzt {} auch Zoho Expense? (j/N) ": "Does {} use Zoho Expense as well? (y/N) ",
    "{}: Zugang im Passwortspeicher dieses Rechners gespeichert": "{}: login saved in the password store of this "
    "computer",
    "Dieser Rechner hat keinen Passwortspeicher, den das Programm benutzen kann.": "This computer has no password "
    "store that the program can use.",
    "Den Zugang unverschlüsselt in einer Datei ablegen, die nur dieser Benutzer lesen darf? (j/N) ": "Keep the login "
    "unencrypted in a file that only this user may read? (y/N) ",
    "{}: Zugang gespeichert in {}": "{}: login saved in {}",
    "Nichts eingerichtet.": "Nothing was set up.",
    "Zoho lehnt ab: {}. {}": "Zoho refuses: {}. {}",
    "Der Code ist abgelaufen, schon benutzt oder aus einer anderen Region.": "The code has expired, was used before or "
    "is from another region.",
    "Client ID und Region passen nicht zusammen.": "Client ID and region do not fit together.",
    "Das Client Secret stimmt nicht.": "The Client Secret is wrong.",
    "Zoho hat kein Refresh Token geschickt. Bitte einen neuen Code erzeugen.": "Zoho sent no refresh token. Please "
    "generate a new code.",
    "Zoho nennt {} als Adresse der Schnittstelle, erwartet war {}.": "Zoho names {} as the address of its API, "
    "expected was {}.",
    "Stimmt der Scope?": "Is the scope right?",
    "Zu diesem Zugang gehört keine Firma in Zoho Books.": "No company in Zoho Books belongs to this login.",
    # settings
    "{}: Der Schlüssel darf nur aus Kleinbuchstaben, Ziffern, _ und - bestehen": "{}: the key may only have small "
    "letters, digits, _ and -",
    "{} ist kein Abschnitt": "{} is not a section",
    "{}: unbekannt {}": "{}: unknown {}",
    "{}.{} fehlt oder ist kein Text": "{}.{} is missing or not a text",
    "{}: 2 bis 20 Großbuchstaben oder Ziffern": "{}: 2 to 20 capital letters or digits",
    "{}.organisation: nur Ziffern": "{}.organisation: digits only",
    "{}.waehrung: drei Großbuchstaben, zum Beispiel EUR": "{}.waehrung: three capital letters, for example EUR",
    "{}.expense: true oder false": "{}.expense: true or false",
    "{}.{}: möglich sind {}": "{}.{}: possible are {}",
    "{}.logo ist kein Text": "{}.logo is not a text",
    "firmen ist kein Abschnitt": "firmen is not a section",
    "firmen: {} kommt doppelt vor": "firmen: {} is there twice",
    "firmen.{}.logo: Datei nicht gefunden: {}": "firmen.{}.logo: file not found: {}",
    "sprache: möglich sind {}": "sprache: possible are {}",
    "Einstellungen nicht lesbar: {}: {}": "Settings not readable: {}: {}",
    "{}: zugriff.{} = {!r} ist ungültig": "{}: zugriff.{} = {!r} is not valid",
    "{}: Es ist keine Firma beschrieben": "{}: no company is described",
    # Zoho, the login and the token
    "Eine Erlaubnis stellt nur das Buchungstor aus": "Only the booking gate gives out a permit",
    "Diese Erlaubnis ist verbraucht, eine Buchung wird nie wiederholt": "This permit is used up, a booking is never "
    "repeated",
    "{} nutzt Zoho {} nicht": "{} does not use Zoho {}",
    "Nur noch {} Zoho-Abrufe heute. Der Rest bleibt für andere Programme.": "Only {} Zoho calls left today. "
    "They are kept for other programs.",
    "Zoho nicht erreichbar ({})": "Zoho cannot be reached ({})",
    "Zoho bremst (zu viele Abrufe je Minute)": "Zoho is throttling (too many calls per minute)",
    "Zoho meldet HTTP {}": "Zoho reports HTTP {}",
    "Zoho hat leer geantwortet": "Zoho sent an empty answer",
    "{}: HTTP {} ohne lesbare Antwort": "{}: HTTP {} without a readable answer",
    "Fehler": "error",
    "{}: {} (HTTP {}, Code {})": "{}: {} (HTTP {}, code {})",
    "{}: keine Datei erhalten (HTTP {})": "{}: no file received (HTTP {})",
    "{}: Antwort ohne '{}'": "{}: answer without '{}'",
    "Der Passwortspeicher dieses Rechners antwortet nicht: {}": "The password store of this computer does not "
    "answer: {}",
    "Auf diesem Rechner ist kein Zugang für {} gespeichert: zoho-terminal einrichten": "No login for {} is saved on "
    "this computer: zoho-terminal setup",
    "pass-cli nicht gefunden. Gesucht: ": "pass-cli not found. Looked in: ",
    " und PATH.": " and PATH.",
    "pass-cli lässt sich nicht ausführen: {}": "pass-cli cannot be run: {}",
    "leere Antwort": "empty answer",
    "pass-cli konnte '{}' aus '{}' (Tresor '{}') nicht lesen: {}. Angemeldet? Sonst: pass-cli login": "pass-cli could "
    "not read '{}' from '{}' (vault '{}'): {}. Signed in? If not: pass-cli login",
    "{} ist auf diesem Rechner gesperrt. Freigabe: zoho-terminal freigabe {} lesen": "{} is locked on this computer. "
    "To release it: zoho-terminal release {} read",
    "Token-Cache seit {} s gesperrt: {}.lock": "Token cache locked for {} s: {}.lock",
    "Zoho hat zu viele Token-Anfragen gemeldet. Es ging keine Anfrage hinaus, wieder ab {}.": "Zoho reported too many "
    "token requests. Nothing was sent, next try from {}.",
    "{} Token-Anfragen von diesem Rechner in zehn Minuten. Es ging keine weitere hinaus, wieder ab {}.": "{} token "
    "requests from this computer in ten minutes. No further one was sent, next try from {}.",
    "Zoho-Anmeldung nicht erreichbar: {}": "Zoho sign-in cannot be reached: {}",
    "Zoho lehnt die Token-Anfrage ab ({}). Pause bis {}.": "Zoho refuses the token request ({}). Pause until {}.",
    "Zoho-Anmeldung fehlgeschlagen: HTTP {} {}": "Zoho sign-in failed: HTTP {} {}",
    # input
    "Kein gültiges Datum: {}": "Not a valid date: {}",
    "Keine gültige Zahl: {}": "Not a valid number: {}",
    "{} ist mehrdeutig: {}{} oder {},{}0 schreiben": "{} can mean two things: write {}{} or {}.{}0",
    "Keine Zahl angegeben": "No number given",
    "Rechnung unvollständig: {}": "Calculation incomplete: {}",
    "Klammer fehlt: {}": "Bracket missing: {}",
    "Nicht berechenbar: {}": "Cannot be calculated: {}",
    "Datei nicht gefunden": "File not found",
    "ja": "yes",
    "nein": "no",
    "heute": "today",
    "in 1 Tag": "in 1 day",
    "in {} Tagen": "in {} days",
    "seit 1 Tag": "1 day ago",
    "seit {} Tagen": "{} days ago",
    "{} Einträge": "{} entries",
    "'{}' ist nicht eindeutig ({} Treffer), F4 zeigt die Auswahl": "'{}' fits more than one ({} hits), F4 shows the "
    "choices",
    "'{}' nicht gefunden, F4 zeigt die Auswahl": "'{}' not found, F4 shows the choices",
    "gibt es mehrfach": "exists more than once",
    "gibt es bei dieser Firma in Zoho nicht": "does not exist in Zoho for this company",
    "Das Zusatzfeld {} {} ({})": "The custom field {} {} ({})",
    "{} {} ({} bis {}, {})": "{} {} ({} to {}, {})",
    "ohne Namen": "no name",
    "Zuerst den Lieferanten wählen": "Choose the vendor first",
    "Zuerst den Kunden wählen": "Choose the customer first",
    "{} vom {}, offen {} {}": "{} of {}, open {} {}",
    # checks of the forms
    "Fahrten nach Kilometern bitte in Zoho selbst erfassen und ändern": "Please enter and change trips by distance in "
    "Zoho itself",
    "Die Auslage ist {}. Ändern geht nur, solange ihr Bericht ein Entwurf ist": "The expense is {}. It can be changed "
    "only while its report is a draft",
    "Das ist ein Bankumsatz und noch keine Buchung. Er wird im Bankabgleich verbucht": "This is a statement line and "
    "not a booking yet. It is booked in Bank matching",
    "{} bitte in der Liste {} öffnen": "{}: please open it in the list {}",
    "{} bitte in Zoho selbst bearbeiten": "{}: please edit it in Zoho itself",
    "Diese Buchung": "This booking",
    "Diese Buchung hat mehrere Zeilen, bitte in Zoho selbst bearbeiten": "This booking has several lines, please edit "
    "it in Zoho itself",
    "Eine Zahlung bleibt bei ihrem Kontakt, sonst löschen und neu erfassen": "A payment stays with its contact, "
    "otherwise delete it and enter it again",
    "Eine Zahlung bleibt in ihrer Währung, sonst löschen und neu erfassen": "A payment stays in its currency, "
    "otherwise delete it and enter it again",
    "Davon sind {} schon zurückgezahlt, so viel muss ohne Rechnung bleiben": "{} of it has been refunded, that much "
    "has to stay without a document",
    "{}: bitte ganze Tage eingeben, 0 = sofort fällig": "{}: please enter whole days, 0 = due on receipt",
    "{}: möglich sind ": "{}: possible are ",
    "Eine TIN hat 9 Ziffern": "A TIN has 9 digits",
    "Eine VRN hat 8 Ziffern und einen Buchstaben": "A VRN has 8 digits and a letter",
    "{} fehlt": "{} is missing",
    "fehlt": "missing",
    "Zeile {}: {} fehlt": "Line {}: {} is missing",
    "Zeile {}: {} fehlt. Enter öffnet die Zeile, F8 entfernt sie": (
        "Line {}: {} is missing. Enter opens the line, F8 removes it"
    ),
    "{} hat zu viele Stellen": "{} has too many digits",
    "Kurs für {} fehlt": "Exchange rate for {} is missing",
    "Preise sind brutto oder netto? Bei Zeilen mit Steuer ist die Angabe Pflicht": "Prices are incl. or excl. tax? "
    "Lines with tax need this",
    "Mindestens eine Position erfassen": "Enter at least one line item",
    "Beträge müssen größer als null sein": "Amounts have to be greater than zero",
    "Konto und Bezahlt über sind dasselbe Konto": "Account and Paid through are the same account",
    "Fällig liegt vor dem Datum": "The due date is before the date",
    "Die Summe muss größer als null sein": "The total has to be greater than zero",
    "Fällig ist leer und gilt als sofort. Das Zahlungsziel des Lieferanten ist: {}": "Due is empty and counts as due "
    "on receipt. The payment terms of the vendor are: {}",
    "Jede Position braucht Artikel, Bezeichnung oder Text": "Every line needs an item, a name or a text",
    "Jede Position braucht einen Text": "Every line needs a text",
    "Zeile {}: Betrag fehlt": "Line {}: amount is missing",
    "Zeile {}: {} ist mehr als offen ({})": "Line {}: {} is more than what is open ({})",
    "Zeile {}: Rechnung in {}, Zahlung in {}": "Line {}: document in {}, payment in {}",
    "Eine Rechnung steht doppelt in den Zeilen": "The same document is in the lines twice",
    "Betrag oder Rechnung angeben": "Enter an amount or a line",
    "Angerechnet sind {}, gezahlt nur {}": "{} is applied, but only {} is paid",
    "Ein Journal braucht mindestens zwei Zeilen": "A journal needs at least two lines",
    "Soll {} und Haben {} gehen nicht auf": "Debit {} and credit {} do not balance",
    "Von Konto und Nach Konto sind gleich": "From account and To account are the same",
    "Der Betrag muss größer als null sein": "The amount has to be greater than zero",
    "{} liegt nicht im Bericht ({} bis {})": "{} is not within the report ({} to {})",
    "Feld Control Number nicht gefunden: keine der letzten Auslagen hat es": "Field Control Number not found: none of "
    "the latest expenses has it",
    "{} werden hier nicht gelöscht": "{} cannot be deleted here",
    "{} geht hier nicht: Mit diesem {} arbeitet das Programm selbst": "{} is not possible here: the program itself "
    "works with this {}",
    "Datei nicht lesbar: {}": "File not readable: {}",
    "Datei ist leer: {}": "File is empty: {}",
    "{} nehmen hier keine Belege an": "{} take no receipts here",
    # preview
    "{} erfassen": "New: {}",
    "{} ändern": "Edit: {}",
    "{} anlegen": "Create: {}",
    "{} löschen": "Delete: {}",
    "{} bisher": "{} before",
    "{}: Beleg anhängen": "{}: attach receipt",
    "leer": "empty",
    "keiner": "none",
    "Entspricht": "Equals",
    "{} {} zum Kurs {}": "{} {} at the rate {}",
    "{} vom {} über {} {} ({})": "{} of {} for {} {} ({})",
    "Zahlung {} vom {} über {} {}": "Payment {} of {} for {} {}",
    "Journal {} vom {} über {}, {}": "Journal {} of {} for {}, {}",
    "ohne Referenz": "no reference",
    "{} {} {} {} in {}": "{} {} {} {} in {}",
    "keinem Bericht": "no report",
    "{} ({} Bytes)": "{} ({} bytes)",
    "Die Rechnung wird als Entwurf angelegt und nicht verschickt.": "The invoice is created as a draft and not sent.",
    "Das Angebot wird als Entwurf angelegt und nicht verschickt.": "The quote is created as a draft and not sent.",
    "Der Kunde kennt vielleicht den bisherigen Stand: {}": "The customer may know the quote as it was: {}",
    "Gültig bis liegt vor dem Datum": "Valid until is before the date",
    "leer: ohne Frist": "empty: no limit",
    "Rabatt": "Discount",
    "Versandkosten": "Shipping charge",
    "Anpassung": "Adjustment",
    "Rabatt in Zeile {}": "Discount in line {}",
    "Summe der Zeilen": "Sum of the lines",
    "Die Endsumme rechnet Zoho, hier fehlt noch: {}": "Zoho works out the total, still missing here: {}",
    # a quote becomes an invoice
    "Angebot {}": "Quote {}",
    "Angebot {} ist schon abgerechnet": "Quote {} has already been invoiced",
    "Angebot {} gehört zu {}, der Kunde muss bleiben": "Quote {} belongs to {}, the customer has to stay",
    "Nur ein angenommenes Angebot wird zum Auftrag, {} ist {}. F9 ändert es": (
        "Only an accepted quote becomes a sales order, {} is {}. F9 changes that"
    ),
    "Angebot {} ist nicht als angenommen markiert, sein Status: {}": "Quote {} is not marked as accepted, status: {}",
    "Die Positionen weichen von Angebot {} über {} ab": "The lines differ from quote {} for {}",
    "{} wurde in Zoho inzwischen geändert. Bitte neu laden.": "{} has been changed in Zoho meanwhile. Please reload.",
    "{} zeigt keine Buchung": "{} shows no booking",
    "{} zeigt die Buchung": "{} shows the booking",
    "{} {} sind keiner Rechnung zugeordnet und bleiben als Guthaben stehen.": "{} {} is not applied to any document "
    "and stays as a credit.",
    "Ein Journal ist sofort gebucht, Zoho legt keinen Entwurf an.": "A journal is booked at once, Zoho makes no draft.",
    "Erstattungsfähig, landet im Entwurf. Der Bericht wird nicht eingereicht.": "Reimbursable, goes into the draft. "
    "The report is not submitted.",
    "Nicht erstattungsfähig, von der Firma bezahlt. Der Betrag zählt im Bericht nicht unter „Zu erstatten“.": "Not "
    "reimbursable, paid by the company. The report does not count the amount under “To reimburse”.",
    "Jetzt erstattungsfähig, der Betrag zählt im Bericht unter „Zu erstatten“.": "Now reimbursable, the report counts "
    "the amount under “To reimburse”.",
    "Landet im Entwurf. Der Bericht wird nicht eingereicht.": "Goes into the draft. The report is not submitted.",
    "Das Konto für Erstattungen ist nicht bekannt. Bitte in Zoho auf erstattungsfähig umstellen": "The account for "
    "reimbursements is not known. Please change it to reimbursable in Zoho",
    "Neue Auslage": "New expense",
    "Der Bericht ist eingereicht und nimmt keine Auslagen mehr auf": "The report is submitted and takes no more "
    "expenses",
    "{} ({} Bytes), wird gleich nach der Buchung angehängt": "{} ({} bytes), attached right after the booking",
    "Beleg {} angehängt": "Receipt {} attached",
    "Beleg {}: {}": "Receipt {}: {}",
    "Die Buchung steht ohne den Beleg. F10 hängt ihn an.": (
        "The booking is there without the receipt. F10 attaches it."
    ),
    "Bitte in Zoho nachsehen, ob der Beleg dort hängt.": "Please look in Zoho whether the receipt is attached there.",
    "Die Änderung ersetzt den ganzen Datensatz in Zoho.": "The change replaces the whole record in Zoho.",
    "Nicht mehr damit bezahlt und danach wieder offen: {}": "No longer paid with it and open again afterwards: {}",
    "Bisher": "Before",
    "Hinter dieser Buchung steht ein Bankumsatz. Was daraus wird, ist nicht dokumentiert: bitte danach im Bankabgleich "
    "nachsehen.": "There is a statement line behind this booking. What becomes of it is not documented: please check "
    "Bank matching afterwards.",
    "Hinter dieser Buchung steht ein Bankumsatz. Bitte zuerst mit F9 die Zuordnung lösen": "There is a statement line "
    "behind this booking. Please unmatch it with F9 first",
    "Löschen lässt sich in Zoho nicht zurücknehmen. Der Datensatz bleibt im Protokoll.": "Deleting cannot be undone in "
    "Zoho. The record stays in the log.",
    "Die ganze Zahlung verschwindet, die Rechnungen sind danach wieder offen.": "The whole payment disappears, what it "
    "paid is open again.",
    "Der vorhandene Beleg wird ersetzt: {}": "The receipt that is there will be replaced: {}",
    "Ein Beleg mit diesem Namen hängt schon dran: {}": "A receipt with this name is already attached: {}",
    # orders from customers and the invoices for them
    "Auftrag {}": "Sales order {}",
    "Zeile des Auftrags": "Line of the order",
    "steht auf dem Auftrag, F4 für mehrere Zeilen": "shown on the order, F4 for several lines",
    "Der Auftrag wird als Entwurf angelegt und nicht verschickt.": (
        "The sales order is created as a draft and not sent."
    ),
    "Zu diesem Auftrag gibt es schon eine Rechnung.": "There is already an invoice for this sales order.",
    "Zu diesem Auftrag gibt es schon eine Rechnung. Sie ändert sich nicht mit.": (
        "There is already an invoice for this sales order. It does not change along."
    ),
    "Zu diesem Auftrag gibt es schon eine Rechnung. Abgerechnete Aufträge löscht Zoho nicht.": (
        "There is already an invoice for this sales order. Zoho does not delete invoiced orders."
    ),
    "Der Auftrag geht damit nicht hinaus. Der Kunde erfährt davon nichts.": (
        "This does not send the order. The customer is not told."
    ),
    "Ob sich ein stornierter Auftrag in Zoho wieder öffnen lässt, ist nicht dokumentiert. Der Kunde erfährt davon "
    "nichts.": "Whether a voided sales order can be opened again in Zoho is not documented. The customer is not told.",
    "Ein stornierter Auftrag wird nicht versendet": "A voided sales order is not sent",
    "Der Auftrag ist noch ein Entwurf. Mit dem Versand ist er offen.": (
        "The sales order is still a draft. Sending it opens it."
    ),
    "In Auftrag umwandeln": "Convert to sales order",
    "In einen Auftrag umwandeln lassen sich nur Angebote": "Only quotes can be converted to a sales order",
    "Auftrag {} ist noch ein Entwurf. Bitte zuerst per Mail senden oder mit F9 öffnen": (
        "Sales order {} is still a draft. Please send it by email or open it with F9 first"
    ),
    "Auftrag {} ist schon abgerechnet": "Sales order {} has already been invoiced",
    "Zu Auftrag {} gibt es keine Rechnung, sein Status: {}": "No invoice can be made for sales order {}, status: {}",
    "Zoho nennt zu Auftrag {} keine offenen Positionen": "Zoho names no open lines for sales order {}",
    "Auftrag {} gehört zu {}, der Kunde muss bleiben": "Sales order {} belongs to {}, the customer has to stay",
    "Keine Position stammt noch aus Auftrag {}, so gehört die Rechnung nicht zu ihm": (
        "No line comes from sales order {} any more, so the invoice does not belong to it"
    ),
    "Zeile {}: mehr, als an Auftrag {} noch offen ist. Zoho kann das ablehnen": (
        "Line {}: more than is still open on sales order {}. Zoho may refuse this"
    ),
    "Auftrag {} ist schon teilweise abgerechnet, hier steht der Rest laut Zoho.": (
        "Sales order {} has already been invoiced in part, this is the rest according to Zoho."
    ),
    "Auftrag {} ist schon teilweise abgerechnet, und Zoho nennt die Mengen nicht. Bitte jede prüfen.": (
        "Sales order {} has already been invoiced in part, and Zoho does not name the quantities. Please check them."
    ),
    "Zu Auftrag {} gibt es schon: {}": "For sales order {} there is already: {}",
    "Der Rest von Auftrag {} bleibt offen.": "The rest of sales order {} stays open.",
    "Die Positionen weichen von Auftrag {} über {} ab": "The lines differ from sales order {} for {}",
    "Nicht übernommen, weil vielleicht schon abgerechnet: {}": "Not taken over, as it may be invoiced already: {}",
    "Diese Rechnung gehört zu einem Auftrag. Ihre Mengen sind dort danach wieder offen.": (
        "This invoice belongs to a sales order. Its quantities are open there again afterwards."
    ),
    "Diese Rechnung gehört zu einem Auftrag. Zoho zählt ihre Mengen dort auch nach dem Stornieren als abgerechnet, "
    "frei werden sie erst mit dem Löschen der Rechnung.": (
        "This invoice belongs to a sales order. Zoho keeps counting its quantities there as invoiced after voiding, "
        "only deleting the invoice frees them."
    ),
    # orders to vendors and the bills for them
    "Bestellung {}": "Purchase order {}",
    "Liefertermin": "Delivery date",
    "Lieferung": "Delivery",
    "leer: ohne Termin": "empty: no date",
    "steht auf der Bestellung, F4 für mehrere Zeilen": "shown on the order, F4 for several lines",
    "Versandart": "Shipping method",
    "Zu Händen": "Attention",
    "Berechnet": "Billed",
    "Stornierte": "Cancelled",
    "Der Liefertermin liegt vor dem Datum": "The delivery date is before the date",
    "Die Bestellung wird als Entwurf angelegt und nicht verschickt.": (
        "The purchase order is created as a draft and not sent."
    ),
    "Der Lieferant kennt vielleicht den bisherigen Stand: {}": "The vendor may know it as it was: {}",
    "Zu dieser Bestellung gibt es schon eine Eingangsrechnung.": "There is already a bill for this purchase order.",
    "Zu dieser Bestellung gibt es schon eine Eingangsrechnung. Sie ändert sich nicht mit.": (
        "There is already a bill for this purchase order. It does not change along."
    ),
    "Zu dieser Bestellung gibt es schon eine Eingangsrechnung, Zoho kann das Löschen ablehnen.": (
        "There is already a bill for this purchase order, Zoho may refuse to delete it."
    ),
    "Öffnen (ohne Mail)": "Mark as open (without email)",
    "Die Bestellung geht damit nicht hinaus. Der Lieferant muss sie auf anderem Weg bekommen.": (
        "This does not send the order. The vendor has to get it another way."
    ),
    "Als berechnet markieren (ohne Rechnung)": "Mark as billed (without a bill)",
    "Das legt keine Eingangsrechnung an. Dafür gibt es R in der Liste.": (
        "This does not create a bill. Code R in the list does that."
    ),
    "Endgültig stornieren": "Cancel for good",
    "Eine stornierte Bestellung lässt sich in Zoho nicht wieder öffnen. Der Lieferant erfährt davon nichts.": (
        "A cancelled purchase order cannot be opened again in Zoho. The vendor is not told."
    ),
    "Eine stornierte Bestellung wird nicht versendet": "A cancelled purchase order is not sent",
    "Die Bestellung ist noch ein Entwurf. Mit dem Versand ist sie offen.": (
        "The purchase order is still a draft. Sending it opens it."
    ),
    "In Eingangsrechnung umwandeln": "Convert to bill",
    "Bestellung {} ist noch ein Entwurf. Bitte zuerst per Mail senden oder mit F9 öffnen": (
        "Purchase order {} is still a draft. Please send it by email or open it with F9 first"
    ),
    "Bestellung {} ist schon berechnet": "Purchase order {} has already been billed",
    "Zu Bestellung {} gibt es keine Rechnung, ihr Status: {}": "No bill can be made for purchase order {}, status: {}",
    "Zoho nennt zu Bestellung {} keine offenen Positionen": "Zoho names no open lines for purchase order {}",
    "Bestellung {} gehört zu {}, der Lieferant muss bleiben": (
        "Purchase order {} belongs to {}, the vendor has to stay"
    ),
    "Keine Position stammt noch aus Bestellung {}, so gehört die Rechnung nicht zu ihr": (
        "No line comes from purchase order {} any more, so the bill does not belong to it"
    ),
    "Zeile {}: mehr, als an Bestellung {} noch offen ist. Zoho kann das ablehnen": (
        "Line {}: more than is still open on purchase order {}. Zoho may refuse this"
    ),
    "Bestellung {} ist schon teilweise berechnet, hier steht der Rest laut Zoho.": (
        "Purchase order {} has already been billed in part, this is the rest according to Zoho."
    ),
    "Zoho nennt nicht alle Positionen von Bestellung {} als offen, bitte vergleichen": (
        "Zoho does not name all lines of purchase order {} as open, please compare"
    ),
    "Der Rest von Bestellung {} bleibt offen.": "The rest of purchase order {} stays open.",
    "Die Positionen weichen von Bestellung {} über {} ab": "The lines differ from purchase order {} for {}",
    "Diese Rechnung gehört zu einer Bestellung. Zoho führt die Bestellung wieder als offen, sobald keine Rechnung dazu "
    "mehr da ist.": (
        "This bill belongs to a purchase order. Zoho lists the order as open again as soon as no bill for it is left."
    ),
    "Die Bestellung zu dieser Rechnung gilt in Zoho auch nach dem Stornieren als berechnet.": (
        "In Zoho the purchase order of this bill counts as billed even after the bill is voided."
    ),
    # credits
    "Gutschrift dazu erfassen": "Enter a credit for it",
    "Verrechnen": "Apply credit",
    "Verrechnung": "Applying credit",
    "Verrechnung lösen": "Undo applied credit",
    "Welche Verrechnung lösen?": "Which one should be undone?",
    "Verrechnen lassen sich nur offene Gutschriften": "Only open credits can be applied",
    "Diese Gutschrift ist mit keiner Rechnung verrechnet": "This credit is not applied to any document",
    "{} hat keine offene Rechnung in {}": "{} has no open document in {}",
    "Öffnen (zählt in den Büchern)": "Open (counts in the books)",
    "Storno aufheben, wieder Entwurf": "Undo void, back to draft",
    "Geschlossen": "Closed",
    "Verrechnet mit": "Applied to",
    "Verrechnet": "Applied",
    "leer: so viel wie möglich": "empty: as much as possible",
    "Offen bisher": "Open before",
    "Bleibt offen": "Stays open",
    "Danach offen": "Open afterwards",
    "Verrechnet {}   Bleibt offen {}": "Applied {}   Stays open {}",
    "{} verrechnen": "Apply: {}",
    "{} {} verrechnen": "Apply: {} {}",
    "{}: Verrechnung lösen": "{}: undo applied credit",
    "{}, {} über {} {}, davon offen {}": "{}, {} for {} {}, of which open {}",
    "{} über {} {}, offen {}": "{} for {} {}, open {}",
    "Die Gutschrift wird als Entwurf angelegt. Erst nach dem Öffnen zählt sie in den Büchern.": "The credit note is "
    "created as a draft. It counts in the books only once it is opened.",
    "Die Gutschrift gilt sofort und zählt in den Büchern.": "The credit note is valid at once and counts in the books.",
    "Die Gutschrift ist sofort gebucht, einen Entwurf legt Zoho hier nicht an.": "The credit is booked at once, Zoho "
    "makes no draft here.",
    "Die Gutschrift ist höher als {} über {} {}": "The credit is higher than {} for {} {}",
    "Die Verrechnung mit {} folgt danach als zweiter Schritt und bekommt eine eigene Vorschau.": "Applying it to {} "
    "follows as a second step with its own preview.",
    "Die Gutschrift ist schon verrechnet. Fällt sie weg, sind die Rechnungen wieder offen.": "The credit is already "
    "applied. Without it, what it covered is open again.",
    "Darauf ist schon etwas bezahlt oder verrechnet. Zoho löscht den Beleg erst, wenn die Zahlungen gelöscht "
    "und die Gutschriften gelöst sind.": "Something is already paid or applied here. Zoho deletes the document only "
    "after its payments are deleted and its credits are undone.",
    "{} ist schon bezahlt. Die Gutschrift bleibt als Guthaben stehen.": "{} is already paid. The amount stays as a "
    "credit.",
    "Der Betrag ist danach in der Gutschrift und in der Rechnung wieder offen.": "The amount is open again "
    "afterwards, in the credit as well as in the document.",
    "{} {} ist nicht gültig, dazu gibt es keine Gutschrift": "{} {} is not valid, there is no credit for it",
    "{} gehört zu {}, der Kontakt muss bleiben": "{} belongs to {}, the contact has to stay",
    "{} ist in {}, die Währung muss bleiben": "{} is in {}, the currency has to stay",
    "{} ist noch ein Entwurf. Zuerst mit F9 öffnen": "{} is still a draft. Open it with F9 first",
    "{} hat nichts mehr zu verrechnen": "{} has nothing left to apply",
    "{} ist mit den Zeilen davor schon aufgebraucht": "{} is used up by the lines before",
    "Mindestens eine Rechnung angeben": "Enter at least one document",
    "Zeile {}: Rechnung in {}, Gutschrift in {}": "Line {}: document in {}, credit in {}",
    "Verrechnet würden {}, offen sind nur {}": "{} would be applied, but only {} is open",
    "nicht wie gewünscht verrechnet: {}": "not applied as wanted: {}",
    "Zoho nennt diese Verrechnung nicht vollständig, bitte dort lösen": "Zoho does not name all of this entry, please "
    "undo it there",
    # refunding a credit
    "Erstatten": "Refund",
    "Erstattungen": "Refunds",
    "Erstattung erfassen": "Enter refund",
    "Erstattung ändern": "Edit refund",
    "Erstattung löschen": "Delete refund",
    "Welche Erstattung ändern?": "Which refund should be edited?",
    "Welche Erstattung löschen?": "Which refund should be deleted?",
    "Erstatten lassen sich nur offene Gutschriften und genehmigte Expense-Berichte": "Only open credits can be "
    "refunded and only approved expense reports reimbursed",
    "Von dieser Gutschrift ist nichts erstattet": "Nothing of this credit is refunded",
    "Die Erstattungen ließen sich nicht laden: {}": "The refunds could not be loaded: {}",
    "{} {} erstatten": "Refund: {} {}",
    "{} {}: Erstattung ändern": "{} {}: edit refund",
    "{}: Erstattung erfassen": "{}: enter refund",
    "{}: Erstattung ändern": "{}: edit refund",
    "{}: Erstattung löschen": "{}: delete refund",
    "leer: alles, was offen ist": "empty: all that is open",
    "Offen ohne diese Erstattung": "Open without this refund",
    "{} hat nichts mehr zu erstatten": "{} has nothing left to refund",
    "Erstattet würden {}, offen sind nur {}": "{} would be refunded, but only {} is open",
    "Erstattung vom {} über {} {}": "Refund of {} for {} {}",
    "Zoho nennt das bisherige Konto dieser Erstattung nicht. Gebucht wird das hier gewählte.": "Zoho does not say "
    "which account this refund had before. The one chosen here is booked.",
    "Gelöscht wird nur die Buchung in Zoho. Geld, das schon geflossen ist, kommt dadurch nicht zurück.": "Only the "
    "booking in Zoho is deleted. Money that has already moved does not come back by it.",
    "Von dieser Gutschrift ist schon Geld erstattet. Bitte zuerst mit F9 die Erstattung löschen.": "Money of this "
    "credit is already refunded. Please delete the refund first with F9.",
    "Eine stornierte Gutschrift wird nicht versendet": "A void credit note is not sent",
    "Die Gutschrift ist noch ein Entwurf. Ob Zoho sie mit dem Versand öffnet, ist ungewiss.": "The credit note is "
    "still a draft. Whether Zoho opens it by sending is uncertain.",
    "Zoho nennt die versendeten Mails nicht. Ob diese hinausging, zeigt danach nur Zoho selbst.": "Zoho does not name "
    "the emails sent. Whether this one went out can be seen only in Zoho itself.",
    "Mail vom {} an {}: {}": "Email of {} to {}: {}",
    "in Zoho noch nicht verzeichnet, bitte dort nachsehen, bevor noch einmal gesendet wird": "not listed in Zoho yet, "
    "please look there before sending again",
    # what comes back by itself
    "Abstand": "Every",
    "Endet am": "Ends on",
    "Zuletzt": "Last",
    "Wochen": "Weeks",
    "Monate": "Months",
    "Jahre": "Years",
    "Wiederholung": "Repeats",
    "Angehalten": "Stopped",
    "Anhalten": "Stop",
    "Fortsetzen": "Resume",
    "Zoho legt danach nichts mehr an, bis es hier oder dort fortgesetzt wird. Schon angelegte Belege bleiben.": "Zoho "
    "then creates nothing more until it is resumed here or there. Documents already created stay.",
    "Ob Zoho verstrichene Termine nachholt, ist nicht dokumentiert. Bitte danach in der Liste nachsehen, was als "
    "Nächstes kommt.": "Whether Zoho makes up for missed dates is not documented. Please check in the list "
    "afterwards what comes next.",
    "gibt es in Zoho nur einmal": "can exist only once in Zoho",
    "3 bei Monaten heißt alle 3 Monate": "3 with months means every 3 months",
    "leer: ohne Ende": "empty: no end",
    "{}: bitte eine ganze Zahl ab 1 eingeben": "{}: please enter a whole number from 1",
    "Diese Ausgabe hat mehrere Zeilen, bitte in Zoho selbst bearbeiten": "This expense has several lines, please "
    "edit it in Zoho itself",
    "Der Name darf höchstens 100 Zeichen haben": "The name can have 100 characters at most",
    "Den Kurs für {} setzt Zoho selbst.": "Zoho sets the exchange rate for {} itself.",
    "Das Ende ist schon vorbei, Zoho legt nichts mehr an.": "The end has passed, Zoho creates nothing more.",
    "Angehalten bleibt angehalten. Weiter geht es erst mit F9 und Fortsetzen.": "It is stopped and stays so. It goes "
    "on only after F9 and Resume.",
    "Der Beginn liegt nicht in der Zukunft: Den ersten Beleg kann Zoho gleich anlegen. Für Tage vor heute legt es "
    "laut Dokumentation nichts an.": "The start is not in the future: Zoho may create the first document right away. "
    "For days before today it creates nothing, according to its documentation.",
    "Die Änderung gilt für künftige Belege. Schon angelegte bleiben, wie sie sind.": "The change counts for "
    "documents to come. Those already created stay as they are.",
    "Zoho legt die Rechnungen an jedem Termin selbst an. Ob sie Entwürfe bleiben oder gleich an den Kunden gehen, "
    "bestimmen die Einstellungen in Zoho. Die Schnittstelle nennt sie nicht.": "Zoho creates the invoices by itself "
    "on every date. Whether they stay drafts or go to the customer right away is decided by the settings in Zoho. "
    "The API does not name them.",
    "Zoho nennt das Zahlungsziel dieser Vorlage nicht. Ob es ohne Angabe bleibt, ist nicht dokumentiert.": "Zoho does "
    "not name the payment terms of this template. Whether they stay when left empty is not documented.",
    "Zoho legt die Belege an jedem Termin selbst an, ohne noch einmal zu fragen.": "Zoho creates the documents by "
    "itself on every date, without asking again.",
    "jeden Tag": "every day",
    "jede Woche": "every week",
    "jeden Monat": "every month",
    "jedes Jahr": "every year",
    "alle {} Tage": "every {} days",
    "alle {} Wochen": "every {} weeks",
    "alle {} Monate": "every {} months",
    "alle {} Jahre": "every {} years",
    "{} ab {} bis {}": "{} from {} to {}",
    "{} ab {}, ohne Ende": "{} from {}, no end",
    "Gelöscht wird nur die Vorlage. Belege, die Zoho daraus schon angelegt hat, bleiben.": "Only the template is "
    "deleted. Documents that Zoho has already created from it stay.",
    # lines of the bank
    "Bankabgleich": "Bank matching",
    "Bankumsatz": "Statement line",
    "Offene Bankumsätze": "Open statement lines",
    "Andere Einnahme": "Other money in",
    "Zuordnen": "Match",
    "Ausschließen": "Exclude",
    "Wieder öffnen": "Open again",
    "Neue Buchung": "New booking",
    "Neue Buchung dazu": "New booking for it",
    "Alle Buchungen": "All bookings",
    "Vorschlag": "suggestion",
    "Vorschläge": "suggestions",
    "Eingang {}": "In {}",
    "Ausgang {}": "Out {}",
    "Enter ordnet zu, F6 bucht neu": "Enter matches, F6 books anew",
    "Zuordnen lassen sich nur offene Bankumsätze": "Only open statement lines can be matched",
    "Bankumsatz zuordnen": "Match statement line",
    "Bankumsatz ausschließen": "Exclude statement line",
    "Bankumsatz wieder öffnen": "Open statement line again",
    "Zuordnung zum Bankumsatz lösen": "Unmatch the statement line",
    "Buchung zum Bankumsatz löschen": "Delete the booking made from the statement line",
    "Zwei markierte Zeilen gehören zusammen, bitte nur eine davon markieren: {}": (
        "Two of the marked rows belong together, please mark only one of them: {}"
    ),
    "Buchung dazu": "Its booking",
    "löschen": "delete",
    "behalten": "keep",
    "Zoho löscht dabei die Buchungen, die aus einem Bankumsatz entstanden sind, ohne Weg zurück: {}.": (
        "Zoho deletes the bookings that were made from a statement line, and there is no way back: {}."
    ),
    "Achtung: In Zoho schon mit dem Kontoauszug abgestimmt: {}.": (
        "Attention: already reconciled with the statement in Zoho: {}."
    ),
    "Zoho zählt sie dann nicht mehr als offen. F7 mit Status Ausgeschlossen zeigt sie wieder.": (
        "Zoho then no longer counts them as open. F7 with status Excluded shows them again."
    ),
    "Was ist dieser Bankumsatz?": "What is this statement line?",
    "{} zum Bankumsatz": "{} from a statement line",
    "{} zum Bankumsatz anlegen": "Create from a statement line: {}",
    "leer: der ganze Bankumsatz": "empty: the whole statement line",
    "X markiert, Enter oder F2 ordnet zu. Auf einer offenen Rechnung erfasst Enter die Zahlung": "X marks, Enter or "
    "F2 matches. On an open invoice or bill Enter enters its payment",
    "Vorschlag gefunden, Enter ordnet ihn zu": "Found a suggestion, Enter matches it",
    "{}, F8 zeigt alle": "{}, F8 shows all",
    "Zoho schlägt nichts vor. F6 legt eine Buchung an, F8 zeigt alle": "Zoho suggests nothing. F6 makes a booking, "
    "F8 shows all",
    "Bankumsatz {}   Markiert {}   {}": "Statement line {}   Marked {}   {}",
    "Es ist keine Buchung markiert": "No booking is marked",
    "Eine offene Rechnung braucht erst ihre Zahlung. Enter auf der Rechnung erfasst sie": "An open invoice or bill "
    "needs its payment first. Enter on it enters one",
    "Eine offene Gutschrift braucht erst ihre Erstattung, in der Liste {} mit Code E": "An open credit needs its "
    "refund first, in the list {} with code E",
    "Markiert sind {}, der Bankumsatz ist {}. Es muss aufgehen": "Marked are {}, the statement line is {}. They "
    "have to be the same",
    "Die Buchung ergibt {}, der Bankumsatz ist {}": "The booking comes to {}, the statement line is {}",
    "{} (dann besser zuordnen)": "{} (then better match it)",
    "Zoho zählt ihn dann nicht mehr als offen. F7 mit Status Ausgeschlossen zeigt ihn wieder.": "Zoho then no "
    "longer counts it as open. F7 with status Excluded shows it again.",
    "Zoho löscht dabei die Buchung, die aus dem Bankumsatz entstanden ist, ohne Weg zurück.": "Zoho deletes the "
    "booking that was made from the statement line, with no way back.",
    "Die Buchungen bleiben stehen, nur der Bankumsatz ist danach wieder offen.": "The bookings stay, only the "
    "statement line is open again afterwards.",
    "Achtung: In Zoho ist diese Buchung schon mit dem Kontoauszug abgestimmt.": "Attention: in Zoho this booking is "
    "already reconciled with the bank statement.",
    "Hinter dieser Buchung steht kein Bankumsatz": "There is no statement line behind this booking",
    "Bankumsatz ist zugeordnet": "statement line is matched",
    "Bankumsatz ist verbucht": "statement line is booked",
    "Bankumsatz ist ausgeschlossen": "statement line is excluded",
    "Bankumsatz ist wieder offen": "statement line is open again",
    "Der Bankumsatz ist in Zoho noch offen": "the statement line is still open in Zoho",
    "Der Bankumsatz ist noch zugeordnet": "the statement line is still matched",
    "Der Bankumsatz hat seinen Status in Zoho nicht gewechselt": "the statement line has not changed its status in "
    "Zoho",
    "Der Bankumsatz ist nicht mehr offen, aber {} von {} Buchungen fehlen": "the statement line is no longer open, "
    "but {} of {} bookings are missing",
    "Der Bankumsatz ist nicht mehr offen, aber die Buchung dazu ist nicht zu finden": "the statement line is no "
    "longer open, but its booking cannot be found",
    "Die Zuordnung ist gelöst, aber der Bankumsatz steht nicht unter den offenen": "unmatched, but the statement "
    "line is not among the open ones",
    "Der Bankumsatz ist in Zoho nicht mehr offen. Bitte neu laden.": "The statement line is no longer open in Zoho. "
    "Please reload.",
    "Der Bankumsatz ist in Zoho nicht mehr ausgeschlossen. Bitte neu laden.": "The statement line is no longer "
    "excluded in Zoho. Please reload.",
    "Der Bankumsatz wurde in Zoho inzwischen geändert. Bitte neu laden.": "The statement line has been changed in "
    "Zoho meanwhile. Please reload.",
    "Die Zuordnung hat sich in Zoho geändert. Bitte neu laden.": "The match has changed in Zoho. Please reload.",
    "Das andere Konto läuft in {}. Bitte dessen Währung und Betrag angeben": "The other account is kept in {}. "
    "Please enter its currency and amount",
    "Zwischen {} und {} bitte in Zoho selbst umbuchen": "Please transfer between {} and {} in Zoho itself",
    "Das Bankkonto läuft in {}, dort geht eine Buchung in {} nur in Zoho selbst": "The bank account is kept in {}, "
    "a booking in {} there is possible only in Zoho itself",
    "Bitte den Betrag in {} angeben, der Kurs ergibt sich dann von selbst": "Please enter the amount in {}, the "
    "rate then follows by itself",
    "Achtung: Zoho hat dazu schon eine passende Buchung, dann besser zuordnen: {}": "Attention: Zoho already has a "
    "booking that fits, then better match it: {}",
    "Kurs {} ergibt sich aus Betrag und Bankumsatz.": "Rate {} follows from the amount and the statement line.",
    "Achtung: In Zoho steht für {} der Kurs {}. Stimmt der Betrag?": "Attention: Zoho has for {} the rate {}. Is the "
    "amount right?",
    "{} wird in {} geführt, die Zahlung geht nur in dieser Währung": "{} is kept in {}, the payment is possible "
    "only in that currency",
    # booking and reading back
    " LÖSCHEN": " DELETE",
    " DOPPELT": " DUPLICATE",
    " SENDEN": " SEND",
    "{} erwartet, {} gefunden": "{} expected, {} found",
    "{} {} erwartet, {} gefunden": "{} {} expected, {} found",
    "{}: {} erwartet, {} gefunden": "{}: {} expected, {} found",
    "{}: '{}' erwartet, '{}' gefunden": "{}: '{}' expected, '{}' found",
    "Datensatz": "Record",
    "Keine Verbindung zu Zoho ({}). Es ging nichts hinaus.": "No connection to Zoho ({}). Nothing was sent.",
    "Gesendet, aber keine Antwort erhalten ({}).": "Sent, but no answer received ({}).",
    "HTTP {} ohne lesbare Antwort.": "HTTP {} without a readable answer.",
    "ohne Meldung": "no message",
    "{} (HTTP {}, Code {})": "{} (HTTP {}, code {})",
    "{} ist auf diesem Rechner nicht zum Schreiben freigegeben.": "{} is not released for writing on this computer.",
    "Lesemodus: Es wird nichts gebucht.": "Read mode: nothing is booked.",
    "Der Plan gehört zu einer anderen Firma.": "The plan belongs to another company.",
    "Der Plan hat sich seit der Vorschau geändert.": "The plan has changed since the preview.",
    "Diese Vorschau ist verbraucht. Eine Buchung wird nie wiederholt.": "This preview is used up. A booking is never "
    "repeated.",
    "Zur Bestätigung bitte {} eintippen.": "Please type {} to confirm.",
    "Vor dem Senden abgebrochen, es ging nichts hinaus: {}": "Stopped before sending, nothing was sent: {}",
    "{}. Ohne Protokoll wird nicht gebucht.": "{}. Nothing is booked without a log.",
    "Protokoll nicht schreibbar: {}: {}": "Log cannot be written: {}: {}",
    " ACHTUNG: {}": " ATTENTION: {}",
    "Der Datensatz wurde in Zoho inzwischen geändert. Bitte neu laden.": "The record was changed in Zoho meanwhile. "
    "Please reload.",
    "nichts gebucht": "nothing booked",
    "in Zoho gefunden: ": "found in Zoho: ",
    "in Zoho nicht gefunden, bitte dort nachsehen, bevor neu gebucht wird": "not found in Zoho, please look there "
    "before booking again",
    "nicht prüfbar, bitte in Zoho nachsehen": "cannot be checked, please look in Zoho",
    "Zurücklesen fehlgeschlagen: {}": "Reading back failed: {}",
    "gelöscht, in Zoho nicht mehr vorhanden": "deleted, no longer in Zoho",
    "in Zoho noch vorhanden": "still in Zoho",
    "Datensatz ist noch vorhanden": "The record is still there",
    "weicht ab": "differs",
    "zurückgelesen, stimmt überein": "read back, matches",
    # reports
    "Zoho nennt im Kapitalfluss keinen Kassenbestand": "Zoho names no cash balance in the cash flow statement",
    "Dieses Jahr": "This year",
    "Dieser Monat": "This month",
    "Letzter Monat": "Last month",
    "Dieses Quartal": "This quarter",
    "Letztes Quartal": "Last quarter",
    "Letztes Jahr": "Last year",
    "Stand {}": "As of {}",
    "{} bis {}": "{} to {}",
    "Summe": "Total",
    "Summe {}": "Total {}",
    "Zoho hat einen anderen Zeitraum geliefert: {} bis {}": "Zoho sent a different period: {} to {}",
    "Achtung: Zoho nennt den Zeitraum der Antwort nicht.": "Attention: Zoho does not name the period of its answer.",
    "Zoho liefert für den {} eine Saldenliste, die nicht zur Bilanz passt ({} von {} Konten weichen ab). "
    "Die Bilanz stimmt, die Saldenliste bleibt zu": "For {} Zoho sends a trial balance that does not fit the balance "
    "sheet ({} of {} accounts differ). The balance sheet is right, the trial balance stays closed",
    "Achtung: Die Saldenliste ließ sich nicht mit der Bilanz vergleichen.": "Attention: The trial balance could not be "
    "compared with the balance sheet.",
    "Das Ende liegt vor dem Beginn": "The end is before the start",
    "Der Bericht ist leer.": "The report is empty.",
    "Für das Kontoblatt bitte ein Konto wählen": "Please choose an account for the account transactions",
    "Kontoblatt {}": "Account transactions {}",
    "Rückzahlung Vorschuss": "Advance refund",
    "Ein Kontoblatt gibt es nur zu einem Konto": "Only an account has account transactions",
    "Zu {} gibt es kein Kontoblatt": "There are no account transactions for {}",
    "{} Zeilen außerhalb des Zeitraums weggelassen.": "{} rows outside the period left out.",
    "Keine Buchungen im Zeitraum.": "No transactions in the period.",
    "Für den Kontoauszug bitte ein Bankkonto wählen": "Please choose a bank account for the statement",
    "Zoho nennt für {} keinen Kontostand": "Zoho names no balance for {}",
    "dieses Konto": "this account",
    "Kontoauszug {}": "Statement {}",
    "Anfangsbestand": "Opening balance",
    "Endbestand": "Closing balance",
    "Anfangsbestand {} | Eingänge {} | Ausgänge {} | Endbestand {} {}": "Opening balance {} | In {} | Out {} | Closing "
    "balance {} {}",
    " | Minus heißt Schulden": " | Minus means debt",
    "1 Bankumsatz ist": "1 bank transaction is",
    "{} Bankumsätze sind": "{} bank transactions are",
    "Achtung: {} in Zoho noch nicht verbucht und in diesem Auszug nicht enthalten.": "Attention: {} not yet booked in "
    "Zoho and not in this statement.",
    "Buchung": "booking",
    "Buchungen": "bookings",
    "Der Anfangsbestand lässt sich bei Fremdwährung nicht mit der Bilanz vergleichen": "In a foreign currency the "
    "opening balance cannot be compared with the balance sheet",
    "Der Anfangsbestand ist nicht geprüft, die Bilanz vom {} fehlt: {}": "The opening balance is not checked, the "
    "balance sheet of {} is missing: {}",
    "Achtung: Der Auszug beginnt mit {}, die Bilanz vom {} nennt {}.": "Attention: The statement begins with {}, the "
    "balance sheet of {} says {}.",
    "Der Anfangsbestand stimmt mit der Bilanz vom {} überein": "The opening balance matches the balance sheet of {}",
    "Zoho nennt bei einer Buchung vom {} keinen Betrag oder keine Seite": "Zoho names no amount or no side for a "
    "transaction of {}",
    # keys
    "Zurück": "Back",
    "Menü": "Menu",
    "Suche": "Search",
    "Ende": "Quit",
    "Neu laden": "Reload",
    "Zeitraum": "Period",
    "Export": "Export",
    "Übernehmen": "Done",
    "Auswahl": "Choices",
    "Vorschau": "Preview",
    "Neue Zeile": "New line",
    "Zeile weg": "Remove line",
    "Technisch": "Technical",
    "Beleg anhängen": "Attach receipt",
    "Anwenden": "Apply",
    "Neu": "New",
    "Suchen": "Search",
    "Mehr": "More",
    "Aktionen": "Actions",
    "Alle Felder": "All fields",
    "Anhängen": "Attach",
    "Strg+{}": "Ctrl+{}",
    # start and menu
    "Firma wählen": "Choose a company",
    "Hauptmenü": "Main menu",
    "Buchungsprotokoll dieses Rechners": "Booking log of this computer",
    "zoho-terminal": "zoho-terminal",
    "LESEN": "READ",
    "SCHREIBEN": "WRITE",
    "Books und Expense": "Books and Expense",
    "Nummer oder Enter öffnet die Firma.": "Number or Enter opens the company.",
    "Vorführung mit erfundenen Daten, ohne Verbindung zu Zoho.": "Demo with invented data, no connection to Zoho.",
    "Vorführung mit erfundenen Daten. ": "Demo with invented data. ",
    "Noch keine Firma eingerichtet: zoho-terminal einrichten, zum Ansehen zoho-terminal --demo": "No company set up "
    "yet: zoho-terminal setup, to have a look: zoho-terminal --demo",
    "gesperrt: Freigabe in einer Konsole mit zoho-terminal freigabe <firma> lesen": "locked: release it in a console "
    "with zoho-terminal release <company> read",
    "Die Daten werden schon geladen ...": "The data is already being loaded ...",
    "Die Daten sind geladen": "The data is loaded",
    "{} wird geöffnet ...": "Opening {} ...",
    "Auswahl oder Suchwort ===>": "Choice or search word ===>",
    "Verbindung zu Zoho wird aufgebaut ...": "Connecting to Zoho ...",
    "keine Verbindung zu Zoho": "no connection to Zoho",
    "{}. F5 versucht es noch einmal": "{}. F5 tries again",
    "Lesemodus": "Read mode",
    "Schreibmodus": "Write mode",
    ", 8.2 schaltet um. F1 Hilfe": ", 8.2 switches. F1 Help",
    ". Noch {} Zoho-Abrufe heute": ". {} Zoho calls left today",
    "Menüpunkt {} gibt es nicht": "There is no menu entry {}",
    "{} Freigabe: zoho-terminal freigabe {} schreiben": "{} To release it: zoho-terminal release {} write",
    "Schreibmodus für {}. Jede Buchung braucht noch Vorschau und Bestätigung": "Write mode for {}. Every booking still "
    "needs a preview and a confirmation",
    "Verbindung steht: {}. Token noch {} Minuten gültig, {} Token-Anfragen in zehn Minuten, noch {} Abrufe heute. "
    "Protokoll: {}": "Connected: {}. Token valid for {} more minutes, {} token requests in ten minutes, {} calls left "
    "today. Log: {}",
    "Dieser Zugang kennt die Organisation {} ({}) nicht": "This login does not belong to the organization {} ({})",
    "Die Sprache gilt nur für diesen Lauf, sie ließ sich nicht speichern: {}": "The language is only for this run, it "
    "could not be saved: {}",
    "Eine Erfassung ist offen. Mit F12 verlassen, dann F3": "A form is open. Leave it with F12, then F3",
    "Suche in allen Bereichen": "Search in all areas",
    "Die Buchung läuft, bitte warten": "The booking is running, please wait",
    "Bitte warten, es läuft noch eine Abfrage": "Please wait, a request is still running",
    "Zoho wird gefragt ...": "Asking Zoho ...",
    "W": "C",  # the column for the codes
    # chart
    "Cashflow": "Cash flow",
    "wird geladen, {} von {} Monaten": "loading, {} of {} months",
    "  nicht geladen: {}. F5 versucht es noch einmal": "  not loaded: {}. F5 tries again",
    "Bank und Kasse in {}, Monatsende, letzte 12 Monate": "Bank and cash in {}, end of month, last 12 months",
    "Stand vor der letzten Buchung, F5 lädt neu": "From before the last booking, F5 reloads",
    "{}: {}   Veränderung: {}{}   {}: {}": "{}: {}   Change: {}{}   {}: {}",
    "   Achtung: Die Monate schließen nicht aneinander an": "   Attention: The months do not follow on from each other",
    # reports and log on the screen
    "Kontenplan wird geladen ...": "Loading the chart of accounts ...",
    "Protokoll wird gelesen ...": "Reading the log ...",
    "F4 wählt das Konto": "F4 chooses the account",
    "Dieser Bericht gilt für alle Konten": "This report is for all accounts",
    "Es ist noch kein Bericht geladen": "No report is loaded yet",
    "Enter auf einem Konto öffnet das Kontoblatt": "Enter on an account opens its transactions",
    "Enter öffnet die Buchung, F7 ändert den Zeitraum, F4 das Konto": "Enter opens the booking, F7 changes the period, "
    "F4 the account",
    "Enter zeigt alle Schritte": "Enter shows all steps",
    "Schritte dieser Buchung": "Steps of this booking",
    "{} in {}": "{} in {}",
    "Zeile": "row",
    # form on the screen
    "TT.MM.JJJJ, h, +7, 2512": "YYYY-MM-DD, t, +7, 2512",
    "TT.MM.JJJJ, h, -30, 0106": "YYYY-MM-DD, t, -30, 0106",
    "F4 Auswahl": "F4 choices",
    "* Pflichtfeld. F4 Auswahl, {}F2 Vorschau": "* required. F4 choices, {}F2 preview",
    "Tab zu den Zeilen, Enter öffnet eine, ": "Tab to the lines, Enter opens one, ",
    "F6 neue Zeile, ": "F6 new line, ",
    "{}, Zeile {}": "{}, line {}",
    "Summe der Zeilen {}": "Total of the lines {}",
    "Soll {}   Haben {}   ": "Debit {}   Credit {}   ",
    "Differenz {}": "Difference {}",
    "geht auf": "balances",
    "Auswahllisten werden geladen ...": "Loading the choices ...",
    "Die letzte Rechnung wird gesucht ...": "Looking for the last bill ...",
    "Bitte warten, die letzte Rechnung wird noch gesucht": "Please wait, still looking for the last bill",
    "nach {} vom {} über {} {}": "from {} of {} for {} {}",
    "noch keine Rechnung dieses Lieferanten": "no bill of this vendor yet",
    ", bitte Preis eintragen": ", please enter the price",
    "Für dieses Feld gibt es keine Auswahl": "This field has no choices",
    "F4 Auswahl, F2 oder Enter im letzten Feld übernimmt, F12 bricht ab": "F4 choices, F2 or Enter in the last field "
    "takes it over, F12 cancels",
    "F4 Auswahl, F2 übernimmt, F12 bricht ab": "F4 choices, F2 takes it over, F12 cancels",
    "Zuerst mit Tab in die Zeilen gehen": "First go to the lines with Tab",
    "Die Eingaben sind nicht gebucht. F12 noch einmal verwirft sie": "Your input is not booked. F12 again discards it",
    "Plan wird erstellt ...": "Making the plan ...",
    # preview on the screen
    "Es wird nach Dubletten gesucht ...": "Looking for duplicates ...",
    "Gibt es schon in Zoho: {}": "Already in Zoho: {}",
    "Schon einmal gebucht: {}": "Booked before: {}",
    "Dubletten gefunden, bitte genau prüfen": "Duplicates found, please check carefully",
    "Keine Dublette gefunden. F12 bricht ab": "No duplicate found. F12 cancels",
    "Zum Buchen [bold]{}[/] eintippen ===>": "To book, type [bold]{}[/] ===>",
    "Lesemodus: Es wird nichts gebucht. Einschalten im Menü mit 8.2": "Read mode: nothing is booked. Switch in the "
    "menu with 8.2",
    "Vorschau ohne Buchung": "Preview without booking",
    "Nichts gebucht. F12 zurück, dann neue Vorschau": "Nothing booked. F12 back, then a new preview",
    "Wird gebucht, bitte warten ...": "Booking, please wait ...",
    "Zoho-ID {}": "Zoho ID {}",
    "Kontrolle: {}": "Check: {}",
    "Abweichung: {}": "Difference: {}",
    "Protokoll {}": "Log {}",
    "Die Buchung ließ sich nicht zurücklesen": "The booking could not be read back",
    "Der zweite Schritt ist nicht möglich. {}. Bitte später am Datensatz nachholen.": "The second step is not "
    "possible. {}. Please do it later on the record.",
    "Zweiter Schritt offen. F12 weiter zu: {}": "Second step still open. F12 continue with: {}",
    "Weiter": "Continue",
    "F12 zurück": "F12 back",
    ", F10 Beleg anhängen": ", F10 attach receipt",
    "Ein Beleg lässt sich erst nach der Buchung anhängen": "A receipt can only be attached after the booking",
    "Beleg anhängen: Pfad der Datei": "Attach receipt: path of the file",
    "F4 Dateiauswahl, F10 Bild oder Datei aus der Zwischenablage, F12 bricht ab": (
        "F4 choose a file, F10 picture or file from the clipboard, F12 cancels"
    ),
    "Datei wählen": "Choose a file",
    "Suchwort oder Pfad": "Search word or path",
    "Enter öffnet oder wählt, Rücktaste geht einen Ordner höher, F12 bricht ab": (
        "Enter opens or chooses, Backspace goes up one folder, F12 cancels"
    ),
    "Ordner": "Folder",
    "Laufwerke": "Drives",
    "Ordner wird gelesen ...": "Reading the folder ...",
    "Ordner nicht lesbar: {}": "Folder not readable: {}",
    "Zwischenablage": "Clipboard",
    "Die Zwischenablage wird gelesen ...": "Reading the clipboard ...",
    "Die Zwischenablage lässt sich nicht lesen: {}": "The clipboard cannot be read: {}",
    "Beleg aus der Zwischenablage: {}": "Receipt from the clipboard: {}",
    "Dafür braucht es unter Linux wl-clipboard (Wayland) oder xclip (X11)": (
        "On Linux this needs wl-clipboard (Wayland) or xclip (X11)"
    ),
    "In der Zwischenablage sind {} Dateien, hier geht nur eine": (
        "The clipboard holds {} files, only one can be attached here"
    ),
    "In der Zwischenablage ist weder ein Bild noch eine Datei": "The clipboard holds neither a picture nor a file",
    "Keine lesbare Datei: {}": "Not a readable file: {}",
    "\nDatei {}, Feld {}, {} Bytes": "\nFile {}, field {}, {} bytes",
    # dialogs
    "Suchwort": "Search word",
    "Sortieren": "Sort by",
    "Sortierung": "Sort",
    "Sortiert nach {}": "Sorted by {}",
    "Sortiert nach {}, absteigend": "Sorted by {}, descending",
    "Ursprüngliche Reihenfolge": "Original order",
    "Alle Zeilen werden geladen ...": "Loading all rows ...",
    ". Die Abschnitte bleiben stehen": ". The sections stay where they are",
    ". Der Saldo ist immer der Stand nach der jeweiligen Buchung": ". The balance is always the one after that booking",
    "absteigend": "descending",
    "{}: Suchen, filtern, sortieren": "{}: search, filter, sort",
    "{}: Zeitraum": "{}: period",
    "Bis liegt vor Von": "To is before From",
    "Enter wählt, F12 bricht ab": "Enter chooses, F12 cancels",
    "Nummer oder Enter wählt, F12 bricht ab": "Number or Enter chooses, F12 cancels",
    "Enter übernimmt, F12 bricht ab": "Enter takes it over, F12 cancels",
    "F2 oder Enter wendet an, F12 bricht ab": "F2 or Enter applies, F12 cancels",
    "Enter wählt, F2 nimmt Von und Bis, F12 bricht ab": "Enter chooses, F2 takes From and To, F12 cancels",
    "F12 schließt": "F12 closes",
    "F10 kopiert alles oder nur das Markierte, F12 schließt": "F10 copies all or only what is marked, F12 closes",
    "In die Zwischenablage kopiert, F12 schließt": "Copied to the clipboard, F12 closes",
    # lists on the screen
    "{} lassen sich hier nicht erfassen": "{} cannot be entered here",
    "{} lassen sich hier nicht ändern": "{} cannot be changed here",
    "Codes: ": "Codes: ",
    "Enter führt aus": "Enter runs them",
    "Enter öffnet den Kontoauszug": "Enter opens the statement",
    "  X Markieren. {}": "  X Mark. {}",
    "{} markiert. ": "{} marked. ",
    ", weitere mit F8": ", more with F8",
    "Es sind schon alle Zeilen geladen": "All rows are loaded already",
    ". {} unpassende Zeilen von Zoho weggelassen": ". {} rows from Zoho that do not fit left out",
    ". Es ist nichts offen": ". Nothing is open",
    ". Zoho hat nichts geliefert": ". Zoho sent nothing",
    "Die Liste ist leer": "The list is empty",
    "{} markierte Zeilen": "{} marked rows",
    "Für die markierten Zeilen zusammen gibt es keine Aktion. Mit X nur eine markieren": (
        "There is no action for the marked rows together. Mark only one with X"
    ),
    "überfällig": "overdue",
    "nächste {} Tage": "next {} days",
    "später": "later",
    "zusammen {}": "together {}",
    "Diese Rechnung ist nicht offen": "This one is not open",
    "Export läuft ...": "Exporting ...",
    "Gespeichert: {}": "Saved: {}",
    "PDF speichern": "Save PDF",
    "PDF wird geholt ...": "Fetching the PDF ...",
    "Datei wird geholt ...": "Fetching the file ...",
    "Belege: {} {}": "Receipts: {} {}",
    "Enter speichert die Datei, F6 hängt eine an": "Enter saves the file, F6 attaches one",
    "Diese Belege gibt Zoho über die API nicht heraus": "Zoho does not hand out these receipts through the API",
    "Zoho gibt hier über die API nur die erste Datei heraus": "Here Zoho hands out only the first file through the API",
    'Suche "{}"': 'Search "{}"',
    "In allen Bereichen wird gesucht ...": "Searching in all areas ...",
    "{} Treffer": "{} hits",
    ", noch mehr in: {}": ", more in: {}",
    # reports of Zoho Expense
    "Zweck": "Purpose",
    "Eingereicht am": "Submitted on",
    "Genehmigt von": "Approver",
    "Zurückgeholt": "Recalled",
    "Zurückholen": "Recall",
    "Danach lässt sich der Bericht wieder ändern und neu einreichen. Zoho benachrichtigt die Person, die genehmigt.": (
        "After that the report can be changed and submitted again. Zoho notifies the approver."
    ),
    "Auslagen ohne Bericht": "Expenses without a report",
    "Auslagen ohne Bericht werden gesucht ...": "Looking for expenses without a report ...",
    "Es gibt keine Auslage ohne Bericht": "There is no expense without a report",
    "Wer genehmigen kann": "Who can approve",
    "In Bericht legen": "Add to report",
    "In einen Bericht legen lassen sich nur Auslagen": "Only employee expenses can be added to a report",
    "Schon in einem Bericht: {}": "Already in a report: {}",
    "In welchen Bericht?": "Which report?",
    "Neuer Bericht": "New report",
    "Auslagen hinzufügen": "Add expenses",
    "{}: Auslagen hinzufügen": "{}: add expenses",
    "Auslage herausnehmen": "Remove an expense",
    "Welche Auslage herausnehmen?": "Which expense to remove?",
    "Aus dem Bericht nehmen": "Remove from its report",
    "Auslagen in den Bericht legen": "Add expenses to the report",
    "Auslage aus dem Bericht nehmen": "Remove an expense from the report",
    "Mindestens eine Auslage angeben": "Enter at least one expense",
    "Zeile {}: Diese Auslage steht schon in Zeile {}": "Line {}: this expense is already in line {}",
    "Zoho nimmt höchstens {} Auslagen auf einmal": "Zoho takes at most {} expenses at once",
    "{}, zusammen {}": "{}, together {}",
    "im Bericht: {}": "in the report: {}",
    "Bisher im Bericht": "In the report so far",
    "Kommen dazu": "To be added",
    "Danach im Bericht": "In the report after that",
    "Nicht im Zeitraum des Berichts: {}": "Not within the period of the report: {}",
    "{} von {} fehlen im Bericht": "{} of {} missing in the report",
    "Zoho hat den Bericht '{}' genannt. In den Einstellungen von Zoho Expense ist wohl eingestellt, dass Namen "
    "automatisch entstehen": (
        "Zoho named the report '{}'. Zoho Expense is probably set to generate the names of reports automatically"
    ),
    "{} noch im Bericht": "{} still in the report",
    "Die Auslage bleibt in Zoho und gehört danach zu keinem Bericht mehr.": "The expense stays in Zoho and belongs to "
    "no report after that.",
    "Die Auslagen bleiben in Zoho und gehören danach zu keinem Bericht mehr.": "The expenses stay in Zoho and belong "
    "to no report after that.",
    "Der Bericht ist danach ein Entwurf. Eingereicht wird er erst mit F9 und Einreichen.": "The report is a draft "
    "after that. It is submitted only with F9 and Submit.",
    "Der Bericht ist {}. Das geht nur, solange er nicht eingereicht ist": "The report is {}. This works only as long "
    "as it is not submitted",
    "Der Bericht ist {}. Dokumentiert ist dieser Schritt nur für: {}. Zoho kann ablehnen.": "The report is {}. This "
    "step is documented only for: {}. Zoho may refuse it.",
    "Einreichen": "Submit",
    "{} einreichen": "Submit {}",
    "Expense-Bericht einreichen": "Submit expense report",
    "Mailadressen, mit Komma getrennt": "Email addresses, separated by commas",
    "leer: Zoho bestimmt die Person": "empty: Zoho decides who it is",
    "Der Bericht hat keine Auslagen": "The report has no expenses",
    "Der Bericht hat keine Auslagen. Zoho nimmt ihn so nicht an": "The report has no expenses. Zoho does not take it "
    "like that",
    "Wer den Bericht genehmigt, bestimmt Zoho nach seinen Einstellungen.": "Zoho decides by its settings who approves "
    "the report.",
    "Zoho benachrichtigt die Person, die genehmigt.": "Zoho notifies the approver.",
    "Bericht und Auslagen sind danach gesperrt, bis er zurückgeholt oder zurückgewiesen wird.": "Report and expenses "
    "are locked after that, until it is recalled or rejected.",
    "Zoho hat den Bericht nicht vorab geprüft: {}": "Zoho has not checked the report beforehand: {}",
    "Verstoß gegen die Richtlinie: {}": "Violates the policy: {}",
    "Laut Zoho verstößt der Bericht gegen die Richtlinie, einen Grund nennt es nicht.": "Zoho says that the report "
    "violates the policy, but gives no reason.",
    "andere Person als gewählt": "not the person chosen",
    # approved, rejected and paid back
    "Genehmigen": "Approve",
    "Expense-Bericht genehmigen": "Approve expense report",
    "Zurückweisen": "Reject",
    "{} zurückweisen": "Reject {}",
    "Expense-Bericht zurückweisen": "Reject expense report",
    "Grund": "Reason",
    "steht am Bericht, für die Person, die ihn eingereicht hat": "shown on the report, for its submitter",
    "Zoho verlangt ihn": "Zoho insists on it",
    "Als Formular: {}": "As a form: {}",
    "{}: Erstattung zurücknehmen": "{}: undo the reimbursement",
    "Von mir zu genehmigen": "Waiting for my approval",
    "Der Bericht ist {}. Das geht nur, solange er eingereicht ist": "The report is {}. This works only while it is "
    "submitted",
    "Vorgesehen ist {}, angemeldet ist {}. Zoho kann ablehnen.": "The approver is {}, signed in is {}. Zoho may "
    "refuse it.",
    "Das ist ein eigener Bericht. Mit Admin-Rechten ließ Zoho das zu, ohne ist es nicht ausprobiert.": "This is your "
    "own report. Zoho allowed that for an administrator, without these rights it has not been tried.",
    "Laut Zoho verstößt der Bericht gegen die Richtlinie der Firma.": "Zoho says that the report violates the policy "
    "of the company.",
    "Ohne Beleg: {}": "Without a receipt: {}",
    "Danach geht der Bericht weiter an {}.": "After that the report goes on to {}.",
    "Zoho benachrichtigt die Person, die den Bericht eingereicht hat.": "Zoho notifies the submitter.",
    "Der Bericht geht zurück an die Person, die ihn eingereicht hat. Zoho benachrichtigt sie.": "The report goes back "
    "to the submitter. Zoho notifies them.",
    "Auslagen erstatten": "Reimburse",
    "{} erstatten": "Reimburse {}",
    "Expense-Bericht erstatten": "Reimburse expense report",
    "Basiswährung je Einheit": "base currency per unit",
    "Der Bericht ist {}. Erstatten lässt sich nur ein genehmigter": "The report is {}. Only an approved one can be "
    "reimbursed",
    "An diesem Bericht steht schon eine Erstattung. Bitte in Zoho selbst nachsehen": "This report already names a "
    "reimbursement. Please check in Zoho itself",
    "In diesem Bericht ist nichts zu erstatten": "There is nothing to reimburse in this report",
    "Das Konto läuft in {}, der Bericht in {}. Was Zoho dann bucht, ist nicht dokumentiert": "The account is in {}, "
    "the report in {}. What Zoho books then is not documented",
    "Zoho nennt als noch zu erstatten {} {}. Bitte vorher klären, warum.": "Zoho says that {} {} is still to be "
    "reimbursed. Please find out why first.",
    "Das Programm überweist nichts. Es hält nur fest, dass das Geld gezahlt ist.": "This program transfers no money. "
    "It only records that it has been paid.",
    "Sind Expense und Books verbunden, steht die Erstattung danach auch in Books auf diesem Konto. Den Umsatz der Bank "
    "dann in 3.6 zuordnen, nicht neu buchen.": "If Expense and Books are connected, the reimbursement is then also in "
    "Books on this account. Match the line of the bank to it in 3.6, do not book it again.",
    "Erstattung zurücknehmen": "Undo the reimbursement",
    "Expense-Bericht: Erstattung zurücknehmen": "Expense report: undo the reimbursement",
    "Der Bericht ist {}, nicht erstattet": "The report is {}, not reimbursed",
    "noch da: {}": "still there: {}",
    "Der Bericht ist danach wieder genehmigt und lässt sich neu erstatten.": "The report is approved again after that "
    "and can be reimbursed anew.",
    "Was dabei aus einem zugeordneten Bankumsatz in Books wird, ist nicht dokumentiert. Bitte danach in 3.6 "
    "nachsehen.": "What becomes of a matched line of the bank in Books is not documented. Please check in 3.6 after "
    "that.",
    # the timesheet
    "Zeiterfassung": "Timesheet",
    "Zeiterfassung KW {}": "Timesheet week {}",
    "KW {}": "week {}",
    "KW {}, {} bis {}, Benutzer {}": "Week {}, {} to {}, user {}",
    "Mo": "Mo",
    "Di": "Tu",
    "Mi": "We",
    "Do": "Th",
    "Fr": "Fr",
    "Sa": "Sa",
    "So": "Su",
    "bis": "to",
    "neu": "new",
    "geändert": "changed",
    "gelöscht": "deleted",
    "nicht gesendet": "not sent",
    "Tag": "Day",
    "Woche": "Week",
    "Einträge": "Entries",
    "Aufgabe": "Task",
    "Aufgabe in {}": "Task in {}",
    "Abr.": "Bill",
    "Abrechenbar": "Billable",
    "abrechenbar": "billable",
    "nicht abrechenbar": "not billable",
    "davon abrechenbar {}": "of these billable {}",
    "Änderung": "Change",
    "Vorwoche": "Week before",
    "Folgewoche": "Next week",
    "Andere Woche": "Another week",
    "Woche mit diesem Tag": "Week with this day",
    "Anderer Benutzer": "Another user",
    "Zeile abrechnen": "Make the row billable",
    "Zeile nicht abrechnen": "Make the row not billable",
    "Eine Notiz für alle Tage der Zeile": "One note for all days of the row",
    "Notiz für {}, {}": "Note for {}, {}",
    "Notiz für alle Tage, {}": "Note for all days, {}",
    "Die Woche wird geladen ...": "Loading the week ...",
    "In dieser Woche und den vier davor steht nichts. F6 wählt Projekt und Aufgabe": (
        "Nothing in this week and the four before it. F6 chooses project and task"
    ),
    "In Zoho gibt es kein aktives Projekt": "There is no active project in Zoho",
    "Das Projekt {} hat in Zoho keine offene Aufgabe": "The project {} has no open task in Zoho",
    "Stunden eintippen: 8, 8:30 oder 8,5. Enter öffnet die Notiz, Entf leert den Tag": (
        "Type the hours: 8, 8:30 or 8.5. Enter opens the note, Del empties the day"
    ),
    "Enter übernimmt und geht zum nächsten Tag, F4 öffnet die Notiz dazu, Esc verwirft": (
        "Enter takes it and goes to the next day, F4 opens the note for it, Esc drops it"
    ),
    "Keine gültige Zeit: {}. Stunden als 8, 8:30 oder 8,5 eintippen": (
        "Not a valid time: {}. Type hours as 8, 8:30 or 8.5"
    ),
    "{} kann {} oder {} heißen. Bitte mit Doppelpunkt eintippen": ("{} can mean {} or {}. Please type it with a colon"),
    "{} ist mehr als ein Tag": "{} is more than a day",
    "Zuerst die Stunden eintippen, dann die Notiz": "Type the hours first, then the note",
    "Zoho nimmt höchstens {} Zeichen, das sind {} zu viel": "Zoho takes {} characters at most, this is {} too many",
    "keine Zeit": "no time",
    "noch nicht gebucht": "not booked yet",
    ", in Zoho {}": ", in Zoho {}",
    "{} noch nicht gebucht, F2 bucht": "{} not booked yet, F2 books",
    "Was Zoho hier gespeichert hat, ist nicht geklärt. F5 lädt die Woche neu": (
        "It is not clear what Zoho has saved here. F5 reloads the week"
    ),
    "Diese Zeit ist schon abgerechnet und lässt sich nicht mehr ändern": (
        "This time is already invoiced and cannot be changed any more"
    ),
    "Hier läuft in Zoho eine Stoppuhr. Bitte dort zuerst anhalten": (
        "A timer is running here in Zoho. Please stop it there first"
    ),
    "In dieser Zeile gibt es keine Zeit, die sich ändern lässt": "This row has no time that can be changed",
    "In dieser Zeile steht eine Zeit, die sich nicht mehr ändern lässt. F6 legt eine neue an": (
        "This row has a time that cannot be changed any more. F6 adds a new one"
    ),
    "Die Zeiten dieser Woche sind nicht gebucht. Noch einmal dieselbe Taste verwirft sie": (
        "The hours of this week are not booked. The same key once more drops them"
    ),
    "Die Zeit vom {} wurde in Zoho inzwischen geändert. F5 lädt die Woche neu": (
        "The time of {} has been changed in Zoho meanwhile. F5 reloads the week"
    ),
    "Es gibt nichts zu buchen, die Woche steht so schon in Zoho": (
        "There is nothing to book, Zoho has the week like this already"
    ),
    "Zeit erfassen": "Enter time",
    "Zeit ändern": "Change time",
    "Zeit löschen": "Delete time",
    "Zeiten {} buchen": "Book the hours of {}",
    "Stunden der Woche": "Hours of the week",
    "{}, bisher {}": "{}, before {}",
    "{} hat zusammen {} Stunden": "{} has {} hours in total",
    "{}: Beginn {} und Ende {} fallen weg, weil sich die Stunden ändern": (
        "{}: begin {} and end {} are dropped because the hours change"
    ),
    "{} von {} Einträgen gebucht": "{} of {} entries booked",
    "Danach wurde angehalten. Der Rest ist nicht gesendet und steht noch in der Woche.": (
        "It stopped there. The rest was not sent and is still in the week."
    ),
    "Danach wurde angehalten. Der Rest ist nicht gesendet.": "It stopped there. The rest was not sent.",
    "jeder Eintrag zurückgelesen, alles stimmt überein": "every entry read back, everything matches",
    # an invoice for the hours of the timesheet
    "Stunden abrechnen": "Invoice hours",
    "{}: Stunden abrechnen": "{}: invoice hours",
    "Offene Stunden, welcher Kunde?": "Open hours, which customer?",
    "Offene Stunden werden geladen ...": "Loading the open hours ...",
    "Projekte und Preise werden geladen ...": "Loading projects and rates ...",
    "Es sind keine Stunden offen, die sich abrechnen lassen": "There are no open hours that can be invoiced",
    "In diesem Zeitraum sind keine Stunden offen": "There are no open hours in this period",
    "eine je Aufgabe": "one per task",
    "eine je Mitarbeiter": "one per person",
    "eine je Projekt": "one per project",
    "eine je Eintrag": "one per entry",
    "Notizen der Einträge in den Text der Zeilen": "Notes of the entries into the text of the lines",
    "F2 oder Enter öffnet die Rechnung, F12 bricht ab": "F2 or Enter opens the invoice, F12 cancels",
    "Eintrag": "entry",
    "Rechnungszeile": "invoice line",
    "Rechnungszeilen": "invoice lines",
    "in Zoho fehlt ein Preis": "Zoho lacks a rate",
    "{} Stunden": "{} hours",
    "{} Stunden in {} Einträgen, {}": "{} hours in {} entries, {}",
    "aus {} erfassten Stunden, {}": "from {} recorded hours, {}",
    "Erfasste Zeiten": "Recorded time",
    "Die erfassten Zeiten": "The recorded hours",
    "Die Notizen zu {} sind zusammen länger als die {} Zeichen, die Zoho für eine Zeile nimmt": (
        "The notes on {} are longer than the {} characters that Zoho takes for a line"
    ),
    "Die Stunden gehören zu {}, der Kunde muss bleiben": "The hours belong to {}, the customer has to stay",
    "Zeile {}: Die Stunden gehören zu {}, das Projekt muss bleiben": (
        "Line {}: the hours belong to {}, the project has to stay"
    ),
    "Zeile {} rechnet {} Stunden ab, die Menge ist {}": "Line {} bills {} hours, the quantity is {}",
    "Zeile {} hat keine Steuer, {} hatte eine": "Line {} has no tax, {} had one",
    "Die Stundensätze der Projekte sind in {}": "The rates of the projects are in {}",
    "Nicht mehr dabei und weiter offen: {} Stunden": "Left out and still open: {} hours",
    "{} hat einen Festpreis über {}. Bitte prüfen, was davon schon berechnet ist": (
        "{} has a fixed price of {}. Please check how much of it has been invoiced already"
    ),
    "In Zoho inzwischen geändert, gelöscht oder abgerechnet: {}. Bitte die Stunden neu laden": (
        "Changed, deleted or invoiced in Zoho meanwhile: {}. Please reload the hours"
    ),
    "In Zoho nicht als abgerechnet verzeichnet: {}": "Zoho does not show as invoiced: {}",
    " und {} weitere": " and {} more",
    "{} zeigen die Buchung": "{} show the booking",
    "Diese Rechnung enthält erfasste Zeiten. Ob Zoho sie danach wieder als offen führt, ist nicht dokumentiert. "
    "Bitte in 5.5 nachsehen, bevor sie noch einmal abgerechnet werden.": (
        "This invoice contains recorded time. Whether Zoho lists it as open again afterwards is not documented. "
        "Please check in 5.5 before it is invoiced once more."
    ),
    "Diese Rechnung enthält erfasste Zeiten. Zoho führt sie auch nach dem Stornieren als abgerechnet, 5.5 bietet sie "
    "dann nicht mehr an.": (
        "This invoice contains recorded time. Zoho lists it as invoiced even after the invoice is voided, and 5.5 does "
        "not offer it any more."
    ),
    # projects, their tasks, the people on them, and items
    "Aufgaben": "Tasks",
    "Neue Aufgabe": "New task",
    "Aufgabe anlegen": "Add task",
    "Aufgabe ändern": "Change task",
    "Aufgabe löschen": "Delete task",
    "Welche Aufgabe ändern?": "Change which task?",
    "Welche Aufgabe löschen?": "Delete which task?",
    "{}: neue Aufgabe": "{}: new task",
    "{}: Aufgabe ändern": "{}: change task",
    "Das Projekt hat noch keine Aufgaben": "The project has no tasks yet",
    "Das Projekt hat schon eine Aufgabe {}": "The project already has a task {}",
    "Auf diese Aufgabe sind Stunden gebucht, und was beim Löschen aus ihnen wird, ist nicht dokumentiert. "
    "Bitte in Zoho selbst entscheiden": (
        "There are hours on this task, and what becomes of them when it is deleted is not documented. "
        "Please decide in Zoho itself"
    ),
    "Auf dieses Projekt sind Stunden gebucht, und was beim Löschen aus ihnen wird, ist nicht dokumentiert. "
    "Bitte mit F9 stilllegen": (
        "There are hours on this project, and what becomes of them when it is deleted is not documented. "
        "Please make it inactive with F9"
    ),
    "Auf dieses Projekt sind schon Stunden gebucht, der Kunde lässt sich nicht mehr ändern": (
        "There are hours on this project already, the customer can no longer be changed"
    ),
    "Auf dieses Projekt sind schon Stunden gebucht. Offene rechnet 5.5 danach zum neuen Preis ab.": (
        "There are hours on this project already. Afterwards 5.5 invoices the open ones at the new price."
    ),
    "Die Aufgaben des Projekts verschwinden mit ihm.": "The tasks of the project go with it.",
    "Ohne Aufgabe lassen sich in 5.4 keine Zeiten auf das Projekt erfassen.": (
        "Without a task no time can be recorded on the project in 5.4."
    ),
    "Den Stundensatz jeder Aufgabe bitte danach mit F9 eintragen.": (
        "Please enter the hourly rate of each task afterwards with F9."
    ),
    "Den Stundensatz jedes Mitarbeiters bitte danach mit F9 eintragen.": (
        "Please enter the hourly rate of each person afterwards with F9."
    ),
    "Die Abrechnung '{}' ist hier unbekannt, bitte in Zoho selbst bearbeiten": (
        "The billing method '{}' is unknown here, please edit it in Zoho itself"
    ),
    "Mitarbeiter": "Person",
    "Aktive Benutzer": "Active users",
    "Mitarbeiter im Projekt": "People on the project",
    "Mitarbeiter und Sätze": "People and rates",
    "Mitarbeiter des Projekts ändern": "Change the people on the project",
    "{}: Mitarbeiter": "{}: people",
    "Die Mitarbeiter ließen sich nicht laden: {}": "The people could not be loaded: {}",
    "Die Mitarbeiter des Projekts wurden in Zoho inzwischen geändert. Bitte neu laden.": (
        "The people on the project have been changed in Zoho meanwhile. Please reload."
    ),
    "Ein Projekt braucht mindestens einen Mitarbeiter": "A project needs at least one person",
    "Was aus den erfassten Stunden von {} wird, ist nicht dokumentiert. Bitte in 5.4 nachsehen.": (
        "What becomes of the recorded hours of {} is not documented. Please check in 5.4."
    ),
    "Neu dabei": "New on it",
    "Nicht mehr dabei": "No longer on it",
    "weitere danach mit F9, F4 Auswahl": "more people afterwards with F9, F4 choices",
    "Stundensatz": "Hourly rate",
    "Kostensatz": "Cost rate",
    "Festpreis": "Fixed price",
    "Stundensatz des Projekts": "Hourly rate of the project",
    "Stundensatz je Aufgabe": "Hourly rate per task",
    "Stundensatz je Mitarbeiter": "Hourly rate per person",
    "Budget": "Budget",
    "Budget als Betrag": "Budget as an amount",
    "Budget in Stunden": "Budget in hours",
    "Betrag für das Projekt": "Amount for the project",
    "Stunden für das Projekt": "Hours for the project",
    "Stunden je Aufgabe": "Hours per task",
    "Stunden je Mitarbeiter": "Hours per person",
    "leer: ohne Budget, F4 Auswahl": "empty: no budget, F4 choices",
    "Davon abgerechnet": "Of these invoiced",
    "Davon offen": "Of these open",
    "{}: bitte ganze Stunden ab 1 eingeben": "{}: please enter whole hours, 1 or more",
    "{} darf nicht negativ sein": "{} cannot be negative",
    "{}: Zoho nimmt höchstens {} Zeichen, das sind {} zu viel": (
        "{}: Zoho takes {} characters at most, this is {} too many"
    ),
    "Zeile {}: {} steht schon in Zeile {}": "Line {}: {} is already in line {}",
    "{} ist dazugekommen": "{} has been added",
    "{} steht mehrfach da": "{} is there more than once",
    "Artikelnummer": "SKU",
    "Verwendung": "Used for",
    "Verkauf": "Sales",
    "Einkauf": "Purchases",
    "Verkauf und Einkauf": "Sales and purchases",
    "Lagerartikel": "Inventory item",
    "Ware": "Goods",
    "Dienstleistung": "Service",
    "Digitale Dienstleistung": "Digital service",
    "Verkaufspreis": "Selling price",
    "Erlöskonto": "Sales account",
    "Einkaufspreis": "Cost price",
    "Aufwandskonto": "Purchase account",
    "Einkaufstext": "Purchase description",
    "zum Beispiel h, Stück, kg": "for example h, pcs, kg",
    "steht auf Rechnungen, F4 für mehrere Zeilen": "shown on invoices, F4 for several lines",
    "Zoho verlangt auch hier einen Verkaufspreis. Gesendet wird {}.": (
        "Zoho wants a selling price here too. This one is sent: {}."
    ),
    "Steht der Artikel schon auf einem Beleg, lehnt Zoho das Löschen ab. Dann hilft Stilllegen.": (
        "If the item is already on a document, Zoho refuses to delete it. Then make it inactive instead."
    ),
    "Das ist {}, bitte in Zoho selbst bearbeiten": "This is {}, please edit it in Zoho itself",
    "ein Lagerartikel": "an inventory item",
    "ein Kombiartikel": "a composite item",
    "eine Variante einer Artikelgruppe": "a variant of an item group",
    # tax rates
    "einfach": "simple",
    "zusammengesetzt": "compound",
    "Steuergruppe": "Tax group",
    "zum Beispiel 18 oder 7,5": "for example 18 or 7.5",
    "zusammengesetzt: kommt auf den Preis samt den anderen Steuern": (
        "compound: added to the price with the other taxes already on it"
    ),
    "Umstellen": "Also change",
    "Entwürfe und Wiederkehrendes": "Drafts and recurring ones",
    "was den geänderten Steuersatz mit übernimmt": "what takes over the changed tax rate",
    "Hier gehen nur einzelne Steuersätze. Steuergruppen bitte in Zoho selbst bearbeiten": (
        "Only single tax rates work here. Please edit tax groups in Zoho itself"
    ),
    "Ein Steuersatz über 100 % ist sicher ein Tippfehler: {}": "A tax rate above 100 % must be a typing error: {}",
    "Der Steuersatz {} ist in Zoho nicht mehr aktiv, F4 zeigt die anderen": (
        "The tax rate {} is no longer active in Zoho, F4 shows the others"
    ),
    "Zeile {}: {}": "Line {}: {}",
    "Zoho nennt diesen Steuersatz nicht änderbar und lehnt die Änderung wohl ab.": (
        "Zoho says that this tax rate cannot be changed, so it will probably refuse."
    ),
    "Zoho kann den bisherigen Steuersatz dabei stilllegen und dafür einen neuen anlegen.": (
        "Zoho may make the present tax rate inactive and create a new one in its place."
    ),
    "Umgestellt werden Entwürfe von Rechnungen und Aufträgen, Wiederkehrendes, Projekte und Abos, "
    "im Versuch auch ein Angebot. Zoho macht das erst einige Minuten danach.": (
        "Drafts of invoices and sales orders, recurring ones, projects and subscriptions are changed as well, "
        "in a trial also a quote. Zoho does so a few minutes later."
    ),
    "Entwürfe, Wiederkehrendes und Projekte behalten den bisherigen Steuersatz.": (
        "Drafts, recurring ones and projects keep the present tax rate."
    ),
    "Ob sich gebuchte Belege und Artikel mit ändern, ist nicht dokumentiert. Bitte danach nachsehen.": (
        "Whether booked documents and items change as well is not documented. Please check them afterwards."
    ),
    "Steuersatz ist geändert": "Tax rate is changed",
    "nicht mehr in der Liste": "no longer in the list",
    "Zoho hat dafür einen neuen Steuersatz angelegt, der bisherige ist {}": (
        "Zoho has created a new tax rate for it, the one before is {}"
    ),
    "Der geänderte Steuersatz steht nicht in Zoho, dort steht: {}": (
        "The changed tax rate is not in Zoho, which has: {}"
    ),
    "Steht der Steuersatz schon auf einem Beleg, lehnt Zoho das Löschen ab.": (
        "If the tax rate is already on a document, Zoho refuses to delete it."
    ),
    # fixed assets
    "Anlagenarten": "Asset types",
    "Anlagenart": "Asset type",
    "Anlagekonto": "Asset account",
    "Anlagekonten": "Asset accounts",
    "dem Anlagekonto": "the asset account",
    "Aufwandskonten": "Expense accounts",
    "Konten für Gewinn und Verlust": "Accounts for gains and losses",
    "Aufwand auf": "Expense account",
    "Wertberichtigung": "Depreciation account",
    "Abgeschrieben": "Fully depreciated",
    "Ausgebucht": "Written off",
    "Verkauft": "Sold",
    "Abgeschrieben bisher": "Depreciated so far",
    "Startwert": "Starting value",
    "Restwert": "Salvage value",
    "Abschreibung": "Depreciation",
    "Abschreibung ab": "Depreciation from",
    "Satz in Prozent": "Rate in percent",
    "Nutzungsdauer": "Useful life",
    "Gezählt in": "Counted in",
    "Nutzungsdauer gezählt in": "Useful life counted in",
    "Monaten": "months",
    "Tagen": "days",
    "Die Abschreibung '{}' ist hier unbekannt, bitte in Zoho selbst bearbeiten": (
        "The depreciation method '{}' is unknown here, please edit it in Zoho itself"
    ),
    "Die Nutzungsdauer zählt hier in Tagen, bitte in Zoho selbst bearbeiten": (
        "The useful life counts in days here, please edit it in Zoho itself"
    ),
    "Turnus, Nutzungsdauer und Berechnung nennt Zoho hier nicht. Was leer ist, bleibt, wie es ist.": (
        "Zoho does not name frequency, useful life and calculation here. What is empty stays as it is."
    ),
    "Von Zoho nicht genannt und deshalb nicht geprüft: {}": "Not named by Zoho and therefore not checked: {}",
    "Berechnung": "Calculation",
    "Zuletzt abgeschrieben": "Last depreciation",
    "Seriennummer": "Serial number",
    "Garantie bis": "Warranty until",
    "Künftige Abschreibung nach Jahren": "Future depreciation by year",
    "Jahr": "Year",
    "Buchwert danach": "Book value after",
    "Verlauf": "History",
    "Vorgang": "Event",
    "linear": "straight line",
    "degressiv": "declining balance",
    "degressiv, 200 %": "declining balance, 200 %",
    "degressiv, 150 %": "declining balance, 150 %",
    "monatlich": "monthly",
    "jährlich": "yearly",
    "zeitanteilig": "pro rata",
    "nicht zeitanteilig": "not pro rata",
    "Verkaufen": "Sell",
    "Ausbuchen": "Write off",
    "{} verkaufen": "Sell {}",
    "{} ausbuchen": "Write off {}",
    "Anlage verkaufen": "Sell fixed asset",
    "Anlage ausbuchen": "Write off fixed asset",
    "Abschreibung starten": "Start depreciation",
    "Gekauft am": "Bought on",
    "Anschaffungskosten": "Purchase cost",
    "Ausgebucht am": "Written off on",
    "Position": "Line",
    "Gewinn/Verlust auf": "Gain or loss to",
    "Erlös": "Proceeds",
    "Gewinn, etwa": "Gain, about",
    "Verlust, etwa": "Loss, about",
    "Abschreibung im Monat, etwa": "Depreciation per month, about",
    "Kauf": "purchase",
    "Monate, 60 = 5 Jahre": "months, 60 = 5 years",
    "erster und letzter Zeitraum": "first and last period",
    "füllt die Abschreibung aus, F4 Auswahl": "fills in the depreciation, F4 to choose",
    "Konto, auf dem der Kauf steht": "account the purchase is booked on",
    "in der Basiswährung": "in the base currency",
    "leer: die Anschaffungskosten": "empty: the purchase cost",
    "bleibt am Ende stehen": "what is left at the end",
    "nimmt den Buchwert auf": "takes the book value",
    "auf der Rechnung des Verkaufs, F4 Auswahl": "on the invoice of the sale, F4 to choose",
    "Die Anlage ist {}. Ändern geht erst, wenn sie mit F9 wieder ein Entwurf ist": (
        "The asset is {}. It can only be changed once F9 has made it a draft again"
    ),
    "Die Anlage ist {}. Zoho ändert nur Entwürfe, dafür müsste sie erst mit F9 storniert werden": (
        "The asset is {}. Zoho only changes drafts, for that it would have to be cancelled with F9 first"
    ),
    "Die Anlage ist {}. Zoho löscht nur Entwürfe und stornierte. Bitte zuerst mit F9 stornieren": (
        "The asset is {}. Zoho only deletes drafts and cancelled ones. Please cancel it with F9 first"
    ),
    "Die Anlage ist noch ein Entwurf. Bitte zuerst mit F9 die Abschreibung starten": (
        "The asset is still a draft. Please start its depreciation with F9 first"
    ),
    "Die Anlage ist {}, sie steht nicht mehr in den Büchern": "The asset is {}, it is no longer in the books",
    "Die Anschaffungskosten müssen größer als null sein": "The purchase cost must be greater than zero",
    "Der Startwert darf höchstens die Anschaffungskosten betragen ({})": (
        "The starting value must not exceed the purchase cost ({})"
    ),
    "Der Restwert muss kleiner sein als der Startwert": "The salvage value must be lower than the starting value",
    "Die Abschreibung kann nicht vor dem Kauf beginnen": "Depreciation cannot start before the purchase",
    "Der Satz muss über 0 und höchstens 100 Prozent sein": "The rate must be above 0 and no more than 100 percent",
    "Der Tag liegt vor dem Kauf ({})": "The day is before the purchase ({})",
    "Der Tag liegt in der Zukunft. Was Zoho dann tut, ist nicht dokumentiert.": (
        "The day is in the future. What Zoho does then is not documented."
    ),
    "Die Anlage bleibt ein Entwurf, Zoho bucht noch nichts. Abgeschrieben wird erst nach F9, Abschreibung starten.": (
        "The asset stays a draft, Zoho books nothing yet. It is depreciated only after F9, Start depreciation."
    ),
    "Der Kauf selbst wird hier nicht gebucht. Steht er auf einer Eingangsrechnung oder in einem Journal mit einem "
    "Anlagekonto, hat Zoho dafür schon einen Entwurf angelegt: dann bitte diesen ändern.": (
        "The purchase itself is not booked here. If it is on a bill or in a journal with an asset account, Zoho has "
        "already created a draft for it: please change that one instead."
    ),
    "Anlagen, die es schon gibt, behalten ihre eigenen Angaben.": "Assets that exist already keep their own settings.",
    "Der Kauf bleibt gebucht, denn er steht auf der Eingangsrechnung oder in einem Journal.": (
        "The purchase stays booked, because it is on the bill or in a journal."
    ),
    "Gibt es schon Anlagen dieser Art, lehnt Zoho das Löschen ab.": (
        "If there are assets of this type already, Zoho refuses to delete it."
    ),
    "Zoho schreibt die Anlage ab dem {} von selbst ab.": "Zoho depreciates the asset by itself from {} on.",
    "Zoho bucht jetzt sofort alle Abschreibungen ab dem {} bis heute und danach jede weitere von selbst.": (
        "Zoho now books all depreciation from {} up to today at once, and every further one by itself."
    ),
    "Ändern lässt sich die Anlage danach nicht mehr. Zurück geht es nur über Stornieren, und dabei löscht Zoho alle "
    "ihre Abschreibungen.": (
        "The asset cannot be changed after that. The only way back is to cancel it, and then Zoho deletes all of its "
        "depreciation."
    ),
    "Zoho löscht dabei alle Abschreibungen dieser Anlage, auch die aus früheren Jahren. Gewinn und Bilanz dieser Jahre "
    "ändern sich.": (
        "Zoho deletes all depreciation of this asset, that of earlier years too. Profit and balance sheet of those "
        "years change."
    ),
    "Auch die Buchung des Verkaufs löscht Zoho. Die Rechnung bleibt und steht weiter auf dem Anlagekonto. "
    "Soll sie weg, ist sie danach selbst zu stornieren oder zu löschen.": (
        "Zoho also deletes the booking of the sale. The invoice stays and is still on the asset account. If it "
        "has to go, void or delete it afterwards."
    ),
    "Auch die Buchung der Ausbuchung löscht Zoho.": "Zoho also deletes the booking of the write-off.",
    "Zurück geht es nur über Stornieren, und dabei löscht Zoho alle Abschreibungen der Anlage.": (
        "The only way back is to cancel the asset, and then Zoho deletes all of its depreciation."
    ),
    "Die Abschreibungen bis zum {} bleiben. Was die Anlage dann noch wert ist, bucht Zoho als Aufwand auf {}.": (
        "Depreciation up to {} stays. What the asset is still worth then, Zoho books as an expense to {}."
    ),
    "Die Abschreibungen nach diesem Tag, zuletzt am {}, löscht Zoho.": (
        "Zoho deletes the depreciation after that day, the last one is of {}."
    ),
    "Als Tag des Verkaufs nimmt Zoho das Datum der Rechnung, {}. Bis dahin schreibt es die Anlage noch ab, deshalb "
    "kann das Ergebnis etwas anders ausfallen.": (
        "Zoho takes the date of the invoice, {}, as the day of the sale. Until then it still depreciates the asset, "
        "so the result can differ a little."
    ),
    "Die Rechnung lässt sich danach in Zoho nicht mehr ändern. Bitte vorher prüfen, ob alles darauf stimmt.": (
        "The invoice can no longer be changed in Zoho after that. Please check first that everything on it is right."
    ),
    "Die Anlage steht für {} Stück. Ob Zoho nur einen Teil davon verkaufen kann, ist nicht dokumentiert.": (
        "The asset stands for {} pieces. Whether Zoho can sell only some of them is not documented."
    ),
    "Der Verkauf braucht eine Rechnung mit einer Position auf {}, und die gibt es noch nicht. Bitte in 1.1 erfassen "
    "und als versendet markieren oder per Mail senden": (
        "The sale needs an invoice with a line on {}, and there is none yet. Please enter one in 1.1 and mark it as "
        "sent or send it by email"
    ),
    "Der Verlauf ließ sich nicht laden: {}": "The history could not be loaded: {}",
    "Rechnungen zum Anlagekonto werden gesucht ...": "Looking for invoices on the asset account ...",
    # statements and reconciling
    "Kontoauszug einlesen": "Import statement",
    "Konto abstimmen": "Reconcile account",
    "Letzten Kontoauszug zurücknehmen": "Take back the last statement",
    "Kontoauszug zurücknehmen": "Take statement back",
    "Kontoauszug ist zurückgenommen": "Statement has been taken back",
    "Der Kontoauszug steht noch in Zoho": "The statement is still in Zoho",
    "Zu {} ist in Zoho kein Kontoauszug eingelesen": "No statement has been imported for {} in Zoho",
    "Inzwischen ist ein anderer Kontoauszug der letzte. Bitte neu laden.": (
        "Another statement is the last one by now. Please reload."
    ),
    "Zoho löscht die eingelesenen Bankumsätze, ohne Weg zurück. Die Datei der Bank bleibt.": (
        "Zoho deletes the imported statement lines for good. The file of the bank stays."
    ),
    "Achtung: {} von {} sind nicht mehr offen. Was Zoho mit ihren Buchungen macht, ist nicht dokumentiert. "
    "Besser vorher in 3.2 die Zuordnung lösen.": (
        "Careful: {} of {} are no longer open. What Zoho does with their bookings is not documented. "
        "Better undo the match in 3.2 first."
    ),
    "{} lässt sich nicht lesen. Bitte bei der Bank als CSV laden": (
        "{} cannot be read. Please download it from the bank as CSV"
    ),
    "{} ist zu groß für einen Kontoauszug": "{} is too large for a statement",
    "In {} stehen keine Umsätze. Bitte bei der Bank als CSV laden": (
        "There are no statement lines in {}. Please download it from the bank as CSV"
    ),
    "In der Datei steht mit diesen Spalten kein Umsatz": "With these columns there is no statement line in the file",
    "Die Datei wird gelesen und mit Zoho verglichen ...": "Reading the file and comparing it with Zoho ...",
    "Welche Spalte enthält das Datum?": "Which column holds the date?",
    "Welche Spalte enthält den Betrag, oder welche Eingang und Ausgang?": (
        "Which column holds the amount, or which ones money in and out?"
    ),
    "Entweder Betrag oder Eingang und Ausgang, nicht beides": "Either the amount or money in and out, not both",
    "Kein Betrag am {}: {}": "Not an amount on {}: {}",
    "Die Beträge der Spalte lassen sich nicht lesen, zum Beispiel {}": (
        "The amounts in the column cannot be read, for example {}"
    ),
    "Soll oder Haben? In der Spalte steht {}": "Debit or credit? The column says {}",
    "nichts": "nothing",
    "Spalte {}": "Column {}",
    "Spalte {} ({})": "Column {} ({})",
    "Spalten": "Columns",
    "{}: Spalten": "{}: columns",
    "(keine)": "(none)",
    "Vorzeichen umkehren": "Turn the signs around",
    "F2 übernimmt, F12 bricht ab": "F2 applies, F12 cancels",
    "F7 ordnet die Spalten zu": "F7 assigns the columns",
    "Andere Datei": "Other file",
    "Alle an oder aus": "All on or off",
    "In Zoho": "In Zoho",
    "offen": "open",
    "ausgeschlossen": "excluded",
    "verbucht": "booked",
    "X markiert, F2 oder Enter zeigt die Vorschau. Was Zoho schon hat, ist nicht markiert": (
        "X marks, F2 or Enter shows the preview. What Zoho has already is not marked"
    ),
    "Markiert {} von {}   Eingang {}   Ausgang {}": "Marked {} of {}   In {}   Out {}",
    "{} davon hat Zoho schon": "Zoho already has {} of them",
    "Zoho hat noch keinen dieser Umsätze": "Zoho has none of these lines yet",
    "Achtung: Tag und Monat sind in dieser Datei nicht eindeutig. Stimmt der Zeitraum?": (
        "Careful: day and month can be read either way in this file. Is the period right?"
    ),
    "Ohne Datum oder Betrag übergangen: {}, zum Beispiel {}": "Skipped without a date or an amount: {}, for example {}",
    "Es ist kein Umsatz markiert": "No statement line is marked",
    "Achtung: Mindestens ein Umsatz liegt in der Zukunft, am {}.": (
        "Careful: at least one line lies in the future, on {}."
    ),
    "{} dieser Umsätze stehen inzwischen in Zoho. Bitte neu laden.": (
        "{} of these lines are in Zoho by now. Please reload."
    ),
    "Bankumsätze stehen in Zoho: {}": "statement lines are in Zoho: {}",
    "In Zoho fehlen Bankumsätze: {} von {}": "statement lines missing in Zoho: {} of {}",
    "Zoho hat Eingang und Ausgang vertauscht. Bitte den Kontoauszug zurücknehmen": (
        "Zoho has mixed up money in and out. Please take the statement back"
    ),
    "Bankumsätze": "Statement lines",
    "Eingänge": "Money in",
    "Ausgänge": "Money out",
    "Abstimmen": "Reconcile",
    "Abstimmung": "reconciliation",
    "Abstimmungen": "Reconciliations",
    "Abstimmung zurücknehmen": "Take reconciliation back",
    "Abstimmung ist zurückgenommen": "Reconciliation has been taken back",
    "Abstimmung steht in Zoho": "Reconciliation is in Zoho",
    "Die Abstimmung steht nicht in Zoho": "The reconciliation is not in Zoho",
    "Die Abstimmung steht noch in Zoho": "The reconciliation is still in Zoho",
    "{} ist in Zoho noch nie abgestimmt worden": "{} has never been reconciled in Zoho",
    "Letzte zurücknehmen": "Take back last",
    "F6 oder Enter stimmt den nächsten Zeitraum ab, F8 nimmt die letzte zurück": (
        "F6 or Enter reconciles the next period, F8 takes the last one back"
    ),
    "Nächster Zeitraum ab {}   Anfangssaldo {} {}   {} noch nicht abgestimmt": (
        "Next period from {}   Opening balance {} {}   {} not reconciled yet"
    ),
    "Das Konto ist bis heute abgestimmt": "The account is reconciled up to today",
    "Die erste Buchung ist auf den {} datiert, abstimmen lässt sich erst ab diesem Tag": (
        "The first booking is dated {}, reconciling is possible from that day on"
    ),
    "Anfangssaldo": "Opening balance",
    "Endsaldo": "Closing balance",
    "Anfangssaldo {}": "Opening balance {}",
    "Saldo in Zoho am {}: {}": "Balance in Zoho on {}: {}",
    "offen bis dahin: {}": "open until then: {}",
    "Endsaldo laut Kontoauszug am letzten Tag des Zeitraums. F2 weiter, F12 bricht ab": (
        "Closing balance of the statement on the last day of the period. F2 goes on, F12 cancels"
    ),
    "Endsaldo laut Kontoauszug, als Betrag, der geschuldet wird. F2 weiter, F12 bricht ab": (
        "Closing balance of the statement, as the amount that is owed. F2 goes on, F12 cancels"
    ),
    "Zeitraum und Saldo": "Period and balance",
    "X markiert, was auf dem Kontoauszug steht. F2 oder Enter zeigt die Vorschau, wenn es aufgeht": (
        "X marks what is on the statement. F2 or Enter shows the preview once it adds up"
    ),
    "Der Vorschlag geht auf, F2 zeigt die Vorschau": "The suggestion adds up, F2 shows the preview",
    "Noch nicht verbuchte Bankumsätze: {}, siehe 3.6. Erst danach geht es auf": (
        "Statement lines not booked yet: {}, see 3.6. It only adds up after that"
    ),
    "Es geht noch nicht auf. X nimmt Buchungen hinzu oder heraus": (
        "It does not add up yet. X takes bookings in or out"
    ),
    "Zeitraum {} bis {}   Anfangssaldo {}   Endsaldo {} {}": (
        "Period {} to {}   Opening balance {}   Closing balance {} {}"
    ),
    "Markiert {} von {}   Eingang {}   Ausgang {}   {}": "Marked {} of {}   In {}   Out {}   {}",
    "Es fehlen noch {}. Zoho stimmt nur ab, was aufgeht": "{} is still missing. Zoho only reconciles what adds up",
    "Der Zeitraum endet in der Zukunft": "The period ends in the future",
    "Der Zeitraum muss am {} beginnen, am Tag nach der letzten Abstimmung": (
        "The period has to begin on {}, the day after the last reconciliation"
    ),
    "Dieses Konto führt Zoho nicht unter den Bankkonten": "Zoho does not list this account among the bank accounts",
    "Zoho nennt den Endsaldo der letzten Abstimmung nicht": (
        "Zoho does not say the closing balance of the last reconciliation"
    ),
    "Achtung: In Zoho liegt noch der Entwurf einer Abstimmung für dieses Konto.": (
        "Careful: there is still a draft of a reconciliation for this account in Zoho."
    ),
    "Das ist die erste Abstimmung dieses Kontos, sie beginnt mit einem Saldo von null.": (
        "This is the first reconciliation of this account, it begins with a balance of zero."
    ),
    "Achtung: Bis {} noch nicht verbuchte Bankumsätze: {}. Siehe 3.6.": (
        "Careful: statement lines up to {} not booked yet: {}. See 3.6."
    ),
    "Buchungen bis {}, die offen bleiben: {}, zusammen {}. Sie kommen in einen späteren Zeitraum.": (
        "Bookings up to {} that stay open: {}, together {}. They go into a later period."
    ),
    "Achtung: In Zoho beträgt der Saldo am {} {}. Das passt auch mit den offenen Buchungen nicht zu {}.": (
        "Careful: the balance in Zoho on {} is {}. Even with the open bookings that does not fit {}."
    ),
    "Die Abstimmungen dieses Kontos haben sich in Zoho geändert. Bitte neu laden.": (
        "The reconciliations of this account have changed in Zoho. Please reload."
    ),
    "Diese Buchung hat sich in Zoho geändert: {}. Bitte neu laden.": (
        "This booking has changed in Zoho: {}. Please reload."
    ),
    "{} von {} fehlen": "{} of {} are missing",
    "Die Buchungen bleiben, sie sind danach nur wieder offen für eine neue Abstimmung.": (
        "The bookings stay, they are only open again for a new reconciliation."
    ),
    "abgelehnt, und trotzdem: {}": "refused, and yet: {}",
    # the main menu in a large window
    "Zu erledigen": "To do",
    "Überfällige Rechnungen": "Overdue invoices",
    "Überfällige Eingangsrechnungen": "Overdue bills",
    "Zu zahlen, nächste {} Tage": "Bills due within {} days",
    "Nr.": "No.",
    "Älteste": "Oldest",
    "Stand {}, F5 lädt neu": "As of {}, F5 reloads",
    "ohne Platz: {}": "no room for: {}",
    "wird geladen ...": "loading ...",
    "nicht geladen: {}": "not loaded: {}",
    "und {} weitere Währungen": "and {} more currencies",
    "und {} weitere, alle mit {}": "and {} more, all with {}",
    "Es fehlt kein Beleg": "No receipt is missing",
    "Es ist nichts offen": "Nothing is open",
    "Ansicht": "View",
    "Andere Ansicht": "Other view",
    "Für eine andere Ansicht ist das Fenster zu klein": "The window is too small for another view",
    "Für die Übersicht ist das Fenster zu klein. Eine kleinere Schrift schafft Platz": (
        "The window is too small for the overview. A smaller font makes room"
    ),
    "Die Ansicht gilt nur für diesen Lauf, sie ließ sich nicht speichern: {}": (
        "The view is only valid for this run, it could not be saved: {}"
    ),
    "ansicht: möglich sind {}": "ansicht: possible are {}",
    # settings
    "Einstellungen": "Settings",
    "Einstellung": "Setting",
    "Ordner für Belege": "Folder for receipts",
    "Ordner für Exporte": "Folder for exports",
    "Ansicht des Hauptmenüs": "View of the main menu",
    "Sprache": "Language",
    "zuletzt benutzter Ordner": "folder used last",
    "wie für alle Firmen": "same as for all companies",
    "Standard: {}": "default: {}",
    "Menü in zwei Spalten": "Menu in two columns",
    "Übersicht mit großen Zahlen": "Overview with large figures",
    "In diesem Ordner beginnt die Dateiauswahl, wenn du einen Beleg anhängst.": (
        "The list of files starts in this folder when you attach a receipt."
    ),
    "Gilt nur für diese Firma und geht dem Ordner für alle Firmen vor.": (
        "Only for this company, and used before the folder for all companies."
    ),
    "Hier landen Exporte, gespeicherte Belege, PDF und Bilder aus der Zwischenablage.": (
        "Exports, saved receipts, PDF files and pictures from the clipboard go here."
    ),
    "Gilt für die Oberfläche. Namen und Texte aus Zoho bleiben, wie sie sind.": (
        "For the interface. Names and texts from Zoho stay as they are."
    ),
    "Gilt in einem großen Fenster. In einem kleinen steht dort nur das Menü.": (
        "For a large window. A small one only has the menu."
    ),
    "Einstellungsdatei: {}": "Settings file: {}",
    "Buchungsprotokoll: {}": "Booking log: {}",
    "Freigaben: {}": "Releases: {}",
    "Den Ordner des Protokolls ändert nur die Einstellungsdatei, eine Freigabe nur zoho-terminal freigabe.": (
        "The folder of the log is changed in the settings file only, a release with zoho-terminal release only."
    ),
    "Bestätigungswort": "Word to confirm",
    "Damit bestätigst du Buchungen dieser Firma. Beim Löschen, Senden und bei Dubletten kommt "
    "ein zweites Wort dazu. Die Freigabe in der Konsole fragt weiter nach {}.": (
        "It confirms bookings of this company. To delete, to send and for duplicates a second word is added. "
        "The release in the console still asks for {}."
    ),
    "Enter übernimmt, leer gilt wieder {}, F12 bricht ab": "Enter applies, empty means {} again, F12 cancels",
    "Nur 2 bis 20 Buchstaben ohne Umlaute oder Ziffern, ohne Leerzeichen": (
        "Only 2 to 20 letters from A to Z or digits, without spaces"
    ),
    "{} gilt auch für {}. Achte in der Vorschau auf die Firma": (
        "{} also confirms bookings of {}. Mind the company in the preview"
    ),
    "Nummer oder Enter ändert, Entf nimmt die Wahl eines Ordners oder Wortes zurück": (
        "The number or Enter changes a setting, Del takes back the choice of a folder or a word"
    ),
    "Hier gibt es nichts zurückzunehmen, Enter zeigt die Auswahl": "Nothing to take back here, Enter shows the choices",
    "Übernommen, nur für diese Vorführung": "Done, for this demo only",
    "Übernommen. Zu sehen ist diese Ansicht erst in einem größeren Fenster": (
        "Done. This view only shows in a larger window"
    ),
    "Die Wahl gilt nur für diesen Lauf, sie ließ sich nicht speichern: {}": (
        "The choice is only valid for this run, it could not be saved: {}"
    ),
    "{}: Diese Firma ist nicht eingerichtet: {}": "{}: this company is not set up: {}",
    "Ordner aus den Einstellungen nicht gefunden: {}": "Folder from the settings not found: {}",
    "{}: F2 nimmt den Ordner oben, Enter öffnet einen, Rücktaste geht höher, F12 bricht ab": (
        "{}: F2 takes the folder above, Enter opens one, Backspace goes up, F12 cancels"
    ),
    "Ordner nicht gefunden": "Folder not found",
    "Erst mit Enter einen Ordner öffnen, dann F2": "Open a folder with Enter first, then F2",
    "Der Name dieses Ordners lässt sich nicht speichern": "The name of this folder cannot be saved",
    # trips of Zoho Expense
    "Abschnitte": "Parts",
    "Stornierte Abschnitte": "Cancelled parts",
    "Abschließen": "Close",
    "Ausland": "Abroad",
    "Inland": "Domestic",
    "Auto": "Car",
    "Bus": "Bus",
    "Flug": "Flight",
    "Fähre": "Ferry",
    "Hotel": "Hotel",
    "Zug": "Train",
    "Nach": "To",
    "Letzter Tag": "Last day",
    "Von oder Ort": "From or city",
    "Zielland": "Destination country",
    "Visum nötig": "Visa needed",
    "Name der Reise": "Name of the trip",
    "des Budgets": "of the budget",
    "zwei Buchstaben, zum Beispiel KE": "two letters, for example KE",
    "beim Flug der Flughafen, zum Beispiel DAR": "for a flight the airport, for example DAR",
    "beim Flug der Flughafen, zum Beispiel NBO": "for a flight the airport, for example NBO",
    "Zielland: Zoho braucht zwei Buchstaben, zum Beispiel KE für Kenia": "Destination country: Zoho needs two "
    "letters, for example KE for Kenya",
    "Zeile {}: '{}' ist kein Flughafen. Zoho braucht drei Buchstaben, zum Beispiel DAR": "Line {}: '{}' is not an "
    "airport. Zoho needs three letters, for example DAR",
    "Zeile {}: Das Ende liegt vor dem Beginn": "Line {}: the end is before the start",
    "{} ({} bis {})": "{} ({} to {})",
    "Ein Abschnitt dieser Reise ist von der Art '{}', bitte in Zoho selbst bearbeiten": "A part of this trip is of "
    "the type '{}', please edit it in Zoho itself",
    "es fehlt {}": "missing: {}",
    "bitte die Abschnitte mit Ändern an der Reise nachtragen": "please add the parts to the trip with Edit",
    "Zoho löscht diese Abschnitte: {}": "Zoho deletes these parts: {}",
    "Eingereicht wird die Reise erst mit F9 und Einreichen.": "The trip is submitted only with F9 and Submit.",
    "Reise einreichen": "Submit trip",
    "Reise genehmigen": "Approve trip",
    "Reise zurückweisen": "Reject trip",
    "Reise stornieren": "Cancel trip",
    "Wer die Reise genehmigt, bestimmt Zoho nach seinen Einstellungen.": "Zoho decides by its settings who approves "
    "the trip.",
    "Die Webseite von Zoho lässt eine Reise ohne Abschnitte nicht einreichen. Zoho kann ablehnen.": "Zoho's web page "
    "does not submit a trip without parts. Zoho may refuse it.",
    "Die Reise ist danach gesperrt, bis sie zurückgeholt oder zurückgewiesen wird.": "The trip is locked after that, "
    "until it is recalled or rejected.",
    "Die Dokumentation der Schnittstelle beschreibt diesen Schritt nicht, die Webseite von Zoho macht ihn so. Ob "
    "er geklappt hat, zeigt die Kontrolle nach dem Senden.": "The documentation of the API does not describe this "
    "step, Zoho's web page does it like this. The check after sending shows whether it worked.",
    "Die Reise ist {}. Das geht nur, solange sie nicht eingereicht ist": "The trip is {}. This works only as long as "
    "it is not submitted",
    "Die Reise ist {}. Das geht nur, solange sie eingereicht ist": "The trip is {}. This works only while it is "
    "submitted",
    "Die Reise ist {}. Stornieren lässt sich nur eine, die schon eingereicht war": "The trip is {}. Only one that "
    "has been submitted can be cancelled",
    "Das ist eine eigene Reise. Mit Admin-Rechten ließ Zoho das zu, ohne ist es nicht ausprobiert.": "This is your "
    "own trip. Zoho allowed that for an administrator, without these rights it has not been tried.",
    "Zoho benachrichtigt die Person, die die Reise eingereicht hat.": "Zoho notifies the person who submitted the "
    "trip.",
    "Die Reise geht zurück an die Person, die sie eingereicht hat. Zoho benachrichtigt sie.": "The trip goes back to "
    "the person who submitted it. Zoho notifies them.",
    "für die Person, die sie eingereicht hat": "for the person who submitted it",
    "Die Reise ist danach geschlossen. Mit F9 lässt sie sich wieder öffnen.": "The trip is closed after that. F9 "
    "opens it again.",
    "Danach lässt sich die Reise wieder ändern und neu einreichen.": "After that the trip can be changed and "
    "submitted again.",
    "Vorschüsse zu dieser Reise bleiben stehen. Kommt das Geld zurück, erfasst F9 in 7.5 die Rückzahlung.": "Advances "
    "for this trip stay as they are. If the money comes back, F9 in 7.5 records the return.",
    "Zoho setzt Beginn und Ende der Reise auf den heutigen Tag.": "Zoho sets the start and the end of the trip to "
    "today.",
    "Das lässt sich in Zoho nicht zurücknehmen.": "This cannot be undone in Zoho.",
    "Vorschuss dazu erfassen": "New advance for this trip",
    "Vorschüsse, nicht zurückgezahlt": "Advances not returned",
    # advances of Zoho Expense, and what they have to do with a report
    "Für wen": "For whom",
    "Konto, von dem das Geld kommt": "account the money comes from",
    "Offene Vorschüsse": "Open advances",
    "Nicht verrechnet": "Not applied",
    "Verrechnete Vorschüsse": "Applied advances",
    "Verrechneter Vorschuss": "Applied advance",
    "Noch zu erstatten": "Still to reimburse",
    "Von der Person zurück": "To be paid back",
    "Zurückgezahlt am": "Returned on",
    "Referenz der Rückzahlung": "Reference of the return",
    "Grund der Rückzahlung": "Reason for the return",
    "Eingereicht wird der Vorschuss erst mit F9 und Einreichen. Verlangt die Firma keine Genehmigung, genehmigt Zoho "
    "ihn sofort.": (
        "The advance is submitted only with F9 and Submit. If the company asks for no approval, Zoho approves it at "
        "once."
    ),
    "Ohne Konto setzt Zoho selbst eines ein, zum Beispiel Petty Cash.": (
        "Without an account Zoho puts one in by itself, for example Petty Cash."
    ),
    "Zoho löscht einen genehmigten Vorschuss nur, wenn die Firma keine Genehmigung verlangt.": (
        "Zoho deletes an approved advance only if the company asks for no approval."
    ),
    "Das Konto läuft in {}, der Vorschuss in {}. Was Zoho dann bucht, ist nicht dokumentiert.": "The account is in "
    "{}, the advance in {}. What Zoho books then is not documented.",
    "Sind Expense und Books verbunden, kann der Vorschuss danach auch in Books auf diesem Konto stehen. Den Umsatz "
    "der Bank dann in 3.6 zuordnen, nicht neu buchen.": "If Expense and Books are connected, the advance can appear "
    "on this account in Books too. Then match the line of the bank in 3.6 instead of booking it again.",
    "Geld, das schon ausgezahlt ist, kommt dadurch nicht zurück.": "This does not bring back money that has already "
    "been paid out.",
    "Der Vorschuss ist {}. Das geht nur, solange er nicht eingereicht ist": "The advance is {}. This works only as "
    "long as it is not submitted",
    "Der Vorschuss ist {}. Das geht nur, solange er eingereicht ist": "The advance is {}. This works only while it "
    "is submitted",
    "Der Vorschuss ist {}. Zurückzahlen lässt sich nur ein genehmigter": "The advance is {}. Only an approved one "
    "can be returned",
    "Der Vorschuss ist schon verrechnet. Zuerst vom Bericht lösen": "The advance is already applied. Remove it from "
    "the report first",
    "Vorschuss einreichen": "Submit advance",
    "Vorschuss genehmigen": "Approve advance",
    "Vorschuss zurückweisen": "Reject advance",
    "Wer den Vorschuss genehmigt, bestimmt Zoho nach seinen Einstellungen.": "Zoho decides by its settings who "
    "approves the advance.",
    "Der Vorschuss ist danach gesperrt, bis er zurückgeholt oder zurückgewiesen wird.": "The advance is locked after "
    "that, until it is recalled or rejected.",
    "Danach lässt sich der Vorschuss wieder ändern und neu einreichen.": "After that the advance can be changed and "
    "submitted again.",
    "Das ist ein eigener Vorschuss. Mit Admin-Rechten ließ Zoho das zu, ohne ist es nicht ausprobiert.": "This is "
    "your own advance. Zoho allowed that for an administrator, without these rights it has not been tried.",
    "Zoho benachrichtigt die Person, die den Vorschuss eingereicht hat.": "Zoho notifies the person who submitted "
    "the advance.",
    "Der Vorschuss geht zurück an die Person, die ihn eingereicht hat. Zoho benachrichtigt sie.": "The advance goes "
    "back to the person who submitted it. Zoho notifies them.",
    "für die Person, die ihn eingereicht hat": "for the person who submitted it",
    "Rückzahlung erfassen": "Record return",
    "Zoho kann den zurückgewiesenen Vorschuss beim Speichern sofort wieder genehmigen.": "Zoho may approve the "
    "rejected advance again as soon as it is saved.",
    "Vorschuss: Rückzahlung erfassen": "Advance: record return",
    "Zurück kommen": "Coming back",
    "Zoho kennt nur die Rückzahlung des ganzen Vorschusses. Er ist danach storniert.": "Zoho only knows the return "
    "of the whole advance. It is void after that.",
    "Vorschuss verrechnen": "Apply advance",
    "{}: Vorschuss verrechnen": "{}: apply advance",
    "Vorschuss lösen": "Remove advance",
    "Mit Bericht verrechnen": "Apply to report",
    "Vom Bericht lösen": "Remove from report",
    "Vorschuss mit dem Bericht verrechnen": "Apply advance to the report",
    "Vorschuss vom Bericht lösen": "Remove advance from the report",
    "Bisher verrechnet": "Applied so far",
    "Wird verrechnet": "To be applied",
    "nicht verrechnet: {}": "not applied: {}",
    "Mindestens einen Vorschuss angeben": "Name at least one advance",
    "Zeile {}: Dieser Vorschuss steht schon in Zeile {}": "Line {}: this advance is already in line {}",
    "Zeile {}: Verrechnen lässt sich nur ein genehmigter Vorschuss, der noch offen ist": "Line {}: only an approved "
    "advance that is still open can be applied",
    "Zeile {}: Vorschuss in {}, Bericht in {}": "Line {}: advance in {}, report in {}",
    "Der Vorschuss ist von {}, der Bericht von {}. Zoho kann ablehnen.": "The advance is for {}, the report is from "
    "{}. Zoho may refuse it.",
    "Das sind {} {} mehr, als der Bericht noch erstattet. Der Rest bleibt laut Zoho bei der Person.": "That is {} {} "
    "more than the report still reimburses. According to Zoho the rest stays with the person.",
    "Der Vorschuss bleibt in Zoho und ist danach wieder offen.": "The advance stays in Zoho and is open again after "
    "that.",
    "Einen Vorschuss nimmt nur ein Bericht auf, der nicht eingereicht ist": "Only a report that is not submitted "
    "takes an advance",
    "Verrechnen lassen sich nur genehmigte Vorschüsse, die noch offen sind": "Only approved advances that are still "
    "open can be applied",
    "Kein offener Vorschuss von {} in {}": "No open advance for {} in {}",
    "Kein Bericht von {} in {}, der nicht eingereicht ist": "No report from {} in {} that is not submitted",
    "Mit welchem Bericht verrechnen?": "Apply to which report?",
    "Hier ist kein Vorschuss verrechnet": "No advance is applied here",
    "Mit dem Bericht ist ein Vorschuss verrechnet. Erstattet wird nur, was Zoho als Rest nennt.": "An advance is "
    "applied to the report. Only what Zoho names as the rest is reimbursed.",
    "Mit diesem Bericht ist ein Vorschuss verrechnet, aber Zoho nennt den Rest nicht. Bitte dort erstatten": "An "
    "advance is applied to this report, but Zoho does not name the rest. Please reimburse it there",
    "Der verrechnete Vorschuss deckt diesen Bericht, es ist nichts mehr zu erstatten": "The applied advance covers "
    "this report, there is nothing left to reimburse",
    # kinds of accounts
    "Kasse": "Cash",
    "Kreditkarte": "Credit card",
    "Forderungen aus Lieferungen": "Accounts receivable",
    "Sonstiges Umlaufvermögen": "Other current asset",
    "Anlagevermögen": "Fixed asset",
    "Sonstiges Vermögen": "Other asset",
    "Verbindlichkeiten aus Lieferungen": "Accounts payable",
    "Kurzfristige Verbindlichkeit": "Other current liability",
    "Langfristige Verbindlichkeit": "Long-term liability",
    "Sonstiger Ertrag": "Other income",
    "Wareneinsatz": "Cost of goods sold",
    "Sonstiger Aufwand": "Other expense",
    "Vorräte": "Stock",
    "Zahlungsverrechnung": "Payment clearing",
    "Sonstige Verbindlichkeit": "Other liability",
    # the chart of accounts
    "Schon bebucht": "Has transactions",
    "Konto von Zoho": "Created by Zoho",
    "stillgelegt": "inactive",
    "Kontonummer, gibt es in Zoho nur einmal": "number of the account, exists only once in Zoho",
    "ein Konto derselben Art, leer: keines": "an account of the same type, empty: none",
    "Es ist nichts geändert, es gibt nichts zu buchen": "Nothing has changed, there is nothing to book",
    "Ein Konto kann nicht sich selbst übergeordnet sein": "An account cannot be its own parent",
    "Das übergeordnete Konto hat eine andere Art ({}). Zoho verlangt dieselbe.": (
        "The parent account is of another type ({}). Zoho demands the same one."
    ),
    "Das Konto hat Zoho selbst angelegt. Seine Art lässt sich laut Zoho nicht ändern.": (
        "Zoho created this account itself. According to Zoho its type cannot be changed."
    ),
    "Auf dem Konto ist schon gebucht. Seine Art lässt sich laut Zoho nicht mehr ändern.": (
        "The account already has transactions. According to Zoho its type can no longer be changed."
    ),
    "Das Konto hat Zoho selbst angelegt. Solche Konten lassen sich laut Zoho weder stilllegen noch löschen.": (
        "Zoho created this account itself. According to Zoho such accounts can neither be made inactive nor deleted."
    ),
    "Ist auf dem Konto schon gebucht, lehnt Zoho das Löschen ab. Dann hilft Stilllegen.": (
        "If the account has transactions, Zoho refuses to delete it. Make it inactive then."
    ),
    "Auf dem Konto steht noch ein Saldo von {}.": "The account still has a balance of {}.",
    "Die Buchungen auf dem Konto bleiben. In den Masken steht es danach nicht mehr zur Auswahl.": (
        "The transactions of the account stay. The forms no longer offer it after that."
    ),
    # exchange rates
    "Kurse": "Exchange rates",
    "Neuer Kurs": "New exchange rate",
    "Kurs ändern": "Edit exchange rate",
    "Kurs löschen": "Delete exchange rate",
    "Welchen Kurs ändern?": "Which exchange rate to edit?",
    "Welchen Kurs löschen?": "Which exchange rate to delete?",
    "Kurs für welche Währung?": "Exchange rate for which currency?",
    "Außer der Basiswährung gibt es keine Währung": "There is no currency besides the base currency",
    "{}: neuer Kurs": "{}: new exchange rate",
    "{}: Kurs ändern": "{}: edit exchange rate",
    "{}, noch ohne Kurs": "{}, no exchange rate yet",
    "{} ab {}": "{} from {}",
    "{}, von Zoho geholt": "{}, fetched by Zoho",
    "Die Kurse für {} holt Zoho selbst. Eigene gehen erst, wenn das in Zoho bei den Währungen abgeschaltet ist.": (
        "Zoho fetches the exchange rates for {} itself. Your own only work once that is switched off in Zoho, "
        "under its currencies."
    ),
    "Kurs davor": "Rate before it",
    "Danach gilt wieder": "Valid again after that",
    "was eine Einheit in der Basiswährung kostet": "what one unit costs in the base currency",
    "{} ist die Basiswährung und hat keinen Kurs": "{} is the base currency and has no exchange rate",
    "{} muss größer als 0 sein": "{} must be greater than 0",
    "Für den {} steht schon der Kurs {}. Ändern geht mit F9": "There is a rate for {} already: {}. F9 changes it",
    "Für den {} steht in Zoho inzwischen ein Kurs. Bitte neu laden.": (
        "Zoho has got a rate for {} meanwhile. Please reload."
    ),
    "Der Kurs wurde in Zoho inzwischen geändert. Bitte neu laden.": (
        "The exchange rate was changed in Zoho meanwhile. Please reload."
    ),
    "In Zoho steht für den {} kein Kurs": "Zoho has no exchange rate for {}",
    "Davor gibt es keinen Kurs für {}.": "There is no earlier exchange rate for {}.",
    "Der Kurs gilt nur, bis am {} der nächste beginnt.": "The rate is only valid until the next one starts on {}.",
    "Belege, die schon gebucht sind, behalten ihren Kurs.": (
        "Documents that are already booked keep their exchange rate."
    ),
    "Achtung: Der Kurs liegt weit neben dem davor ({}). Gefragt ist, was 1 {} in {} kostet.": (
        "Warning: this rate is far from the one before it ({}). Asked for is what 1 {} costs in {}."
    ),
    "Die Kurse ließen sich nicht laden: {}": "The exchange rates could not be loaded: {}",
}

# words that are the same for one and for many in German
MANY = {
    "Abstimmungen": "reconciliations",
    "Artikel": "Items",
    "Bankumsätze": "statement lines",
    "Benutzer": "Users",
    "Einträge": "entries",
    "Händler": "Merchants",
    "Zeilen": "rows",
}
