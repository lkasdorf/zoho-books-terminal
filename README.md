# zoho-terminal: a terminal UI for Zoho Books and Zoho Expense

[Website](https://lkasdorf.github.io/zoho-books-terminal/) · [Deutsch](https://github.com/lkasdorf/zoho-books-terminal/blob/main/README.de.md)

[![PyPI](https://img.shields.io/pypi/v/zoho-terminal)](https://pypi.org/project/zoho-terminal/)
[![Tests](https://github.com/lkasdorf/zoho-books-terminal/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/lkasdorf/zoho-books-terminal/actions/workflows/tests.yml)

zoho-terminal is a keyboard-driven terminal user interface (TUI) for the accounting in Zoho Books and the employee expenses in Zoho Expense, for one or several companies. You enter and edit quotes, sales orders, invoices, purchase orders, bills, expenses, payments and journals, set up projects with their tasks and rates, log your hours week by week and turn them into invoices, keep your items, import the statement of the bank, match its lines and reconcile the closing balance, and read reports such as profit and loss, balance sheet and cash flow. Nothing is booked without a preview and a confirmation.

You drive it with menu numbers, function keys and option codes in front of the rows, modelled on [odoo-terminal](https://github.com/mgielissen/odoo-terminal). It is written in Python with [Textual](https://textual.textualize.io/), uses the official Zoho API, runs on Windows and Linux, and speaks English and German. It is a program for people at the keyboard, not a command line client (CLI) for scripts. A [demo with invented data](https://github.com/lkasdorf/zoho-books-terminal#try-the-demo-without-a-zoho-account) runs without a Zoho account.

![Main menu of zoho-terminal, a terminal UI for Zoho Books, with a cash flow chart](https://raw.githubusercontent.com/lkasdorf/zoho-books-terminal/main/docs/bilder/menu.png)

This is a private project. It does not belong to Zoho and is neither reviewed nor supported by Zoho. Zoho, Zoho Books and Zoho Expense are trademarks of Zoho Corporation.

## Install

The easiest way is [uv](https://docs.astral.sh/uv/getting-started/installation/), which also brings a matching Python:

```
uv tool install zoho-terminal
```

With your own Python 3.11 or later, `pipx install zoho-terminal` works too. `uv tool upgrade zoho-terminal` or `pipx upgrade zoho-terminal` gets a newer version. What changed is listed under [Releases](https://github.com/lkasdorf/zoho-books-terminal/releases).

## Try the demo without a Zoho account

```
zoho-terminal --demo
```

This starts a simulated Zoho server on your own computer with invented data. You can try everything safely, including bookings. No Zoho account is needed. With uv it even works without installing: `uvx zoho-terminal --demo`.

The program starts in English. F2 in the company selection or in the main menu switches to German.

## Connect your Zoho Books account

You need a Zoho Books account and an API login of your own. Zoho gives you the login for free, and setting it up takes a few minutes:

```
zoho-terminal setup
```

The command guides you through all steps and tells you what to enter:

1. **Region:** the ending of the address at which Zoho Books runs in your browser, for example `zoho.eu`.
2. **Create the API login:** create a “Self Client” in the [Zoho API Console](https://api-console.zoho.com). The tab “Client Secret” shows Client ID and Client Secret. Copy both into the terminal.
3. **Generate a code:** in the same Self Client, open “Generate Code”, paste the scope that the program names, and copy the code into the terminal. The scope is `ZohoBooks.fullaccess.all`, with Zoho Expense also `ZohoExpense.fullaccess.ALL`. The code is valid for a few minutes only.
4. **Choose the company:** the program fetches name, organization ID and currency itself. Then it asks for two words:
   - **Short word:** stands for the company when you start the program or release it. The program suggests the first word of the company name, for example `MUSTER`.
   - **Word that confirms bookings:** you type it for each booking. Enter takes the short word, but it can be another one, for example `GO`. You can change it later in the settings (8.8).
5. **Allow reading:** type the short word once. After that, `zoho-terminal` opens your own books.

The login is kept in the password store of your computer: Credential Manager on Windows, Secret Service (GNOME Keyring, KWallet) on Linux. If there is none, for example in WSL or on a server, the program asks whether it may keep the login unencrypted in a file that only your own user can read. It is sent to Zoho and nowhere else.

To get rid of the login, delete the Self Client in the API Console.

### Release per computer

Every company is locked at first. While it is locked, the program neither reads the login nor asks Zoho.

```
zoho-terminal release muster read
zoho-terminal release muster write
zoho-terminal release muster locked
zoho-terminal release
```

The last line shows the current state. To release a company you type its short word. The same commands exist in German: `einrichten`, `freigabe` and the levels `gesperrt`, `lesen` and `schreiben`. Both spellings work in either language.

### Login from Proton Pass

Instead of the password store, the login can also live in [Proton Pass](https://proton.me/pass), for example for several people with a shared vault. The program then reads it through `pass-cli` at every start and does not store it.

1. Install `pass-cli` and sign in once with `pass-cli login`. On a Linux machine without a keyring, `PROTON_PASS_KEY_PROVIDER=fs` helps.
2. Create one item per company with the fields `Client ID`, `Secret` and `Refresh Token`.
3. Copy [firmen.beispiel.toml](https://github.com/lkasdorf/zoho-books-terminal/blob/main/firmen.beispiel.toml), fill in organization ID, short word, region, vault and item, and import it:

   ```
   zoho-terminal setup my-companies.toml
   ```

Secrets do not belong in this file. This command never releases a company. If a company that is already released points to other books or another login afterwards, it is locked again.

### Logo

With `logo = "muster.ans"` in that file, or in the company's section of `config.toml`, the program shows a logo at the start and in the main menu if the window is large enough. The file holds text with ANSI colours. In the template its path counts from the template, in `config.toml` it is written in full. [chafa](https://hpjansson.org/chafa/) makes such a file from an image:

```
chafa -f symbols --symbols half -s 48x24 logo.png > muster.ans
```

## Usage

| Input in the menu | Effect |
|---|---|
| `2.1` | opens the bills |
| `2.1 Hafen` | opens them with that search word |
| `2.1+` | enters a new one |
| `chart` | opens the matching menu entry, here the chart of accounts |
| any other word | searches all important areas |

| Key | Alternative | Effect |
|---|---|---|
| F1 | | help |
| F2 | Ctrl+S | preview, apply, edit |
| F3 | | menu |
| F4 | | choices for the field, files for a receipt, note in the timesheet, view of the main menu |
| F5 | Ctrl+R | reload |
| F6 | | new record, new line, new task of a project, new exchange rate of a currency, attach a receipt |
| F7 | Ctrl+F | search, filter, sort, period, week before in the timesheet |
| S | | sort by a column, in lists and reports |
| F8 | Ctrl+B | load more rows, remove a line, mark all, next week in the timesheet |
| F9 | Ctrl+A | actions for the record |
| F10 | Ctrl+T | receipts, in forms the clipboard |
| F11 | Ctrl+W | all fields, technical view |
| F12 | Esc | back |
| Ctrl+G | | search everywhere |
| Ctrl+E | | export to Excel or CSV |
| Ctrl+Q | | quit |

The alternatives are for terminals that need a function key for themselves. Windows Terminal, for example, uses F11 for full screen, so the footer shows Ctrl+W there.

**Codes in front of the rows:** `2` edit, `3` copy, `4` delete, `5` show, `6` account overview (customers and vendors only), `7` send email (invoices, quotes, sales orders, credit notes and purchase orders only), `8` receipts, `9` remind (open invoices only), `A` convert to sales order (quotes only), `B` put into a report (employee expenses only), `E` refund (open credits) or reimburse (approved expense reports), `N` enter for the next month (journals only), `R` convert to invoice (quotes and sales orders) or to bill (purchase orders), `V` apply credit (open credits) or advance (advances and expense reports), `Z` match (open statement lines only), `X` mark. You can fill in several rows, and Enter works through them from the top. Totals and export take only the marked rows if there are any. Voided documents do not count in the totals.

**Input:** dates as `t` (today), `+7`, `-3`, `25`, `2512` or `25.12.26`. As in QuickBooks, `m` and `h` are the first and the last day of the month, `y` and `r` those of the year, and `+` and `-` move the day in the field by one. So `m` and then `-` gives the last day of the month before. `+7` and `-3` count from today, and `-1` is yesterday. Amounts as `1,234.56` or `1.234,56`, also as a calculation (`700*0.95`). `1.234` is refused because it has two meanings.

### Language

F2 in the company selection or in the main menu switches between English and German, as does menu entry 8.6. The choice is saved (`sprache = "de"` or `"en"` in `config.toml`). Without a choice it is English.

| | English | German |
|---|---|---|
| Date | `2026-12-25` | `25.12.2026` |
| Letters for today, yesterday | `t`, none (`-1`) | `h`, `g` |
| Letters for the first and last day of the month | `m`, `h` | `m`, `e` |
| Letters for the first and last day of the year | `y`, `r` | `j`, `r` |
| Amount | `1,234.56` | `1.234,56` |
| Confirm deleting | `MUSTER DELETE` | `MUSTER LÖSCHEN` |
| Book despite a duplicate | `MUSTER DUPLICATE` | `MUSTER DOPPELT` |
| Send an email | `MUSTER SEND` | `MUSTER SENDEN` |
| CSV | comma, decimal point | semicolon, decimal comma |

Apart from that, input works the same in both languages. In `05/06/26` the day always comes first. Names and texts from Zoho stay as they are there, and so do the keywords in the settings file and in the booking log, which are German.

### Settings

Menu entry 8.8 shows the settings of the program. The number or Enter changes one, and the change holds at once and for the next start.

| Setting | Effect |
|---|---|
| Folder for receipts | the list of files starts here when you attach a receipt, for all companies or with a folder of its own for each one |
| Folder for exports | exports, saved receipts, PDF files and pictures from the clipboard go here |
| Language | English or German, like F2 in the main menu |
| View of the main menu | which of the two views a large window shows, like F4 in the main menu |
| Word to confirm | the word that confirms bookings, one for each company, for example `GO`. Without a choice it is the short word of the company |

For a folder, Enter opens the folders of the list and F2 takes the one that is open. A path can be typed or pasted too. Del takes the choice back: receipts then start in the folder used last again, and exports go to the downloads. For a word, Del or an empty field brings back the short word. The screen also names the settings file, the folder of the booking log and the releases. These are changed in `config.toml` and with `zoho-terminal release` only. In the demo, the choice of a folder or a word is not saved.

The short word protects you from booking in the wrong company. If you choose the same word for several companies, the program points that out, and the preview names the company in front of the word. `DELETE`, `DUPLICATE` and `SEND` are still added to your word, and the release on the command line still asks for the short word.

## What works and what does not

| Area | View | Enter | Edit | Delete |
|---|---|---|---|---|
| Invoices, quotes, sales orders, credit notes, purchase orders, bills, vendor credits, expenses, journals | yes | yes | yes | yes |
| Recurring invoices, bills and expenses | yes | yes | yes, also stop and resume | yes |
| Customers, vendors | yes | yes | yes | yes |
| Payments received and payments made | yes | yes | yes, contact and currency stay | yes |
| Transfers, drawings and other money in | yes | yes | yes | yes |
| Statement lines of the bank | yes | import from a file, match, book, exclude | undo the match | only the last import as a whole |
| Reconciliations of an account | yes | yes | no | only the last one |
| Employee expenses in Zoho Expense | yes | yes, into a report that is not submitted | yes, until the report is submitted | no, in Zoho itself |
| Expense reports in Zoho Expense | yes | yes, also submit, recall, approve, reject and reimburse | yes, until the report is submitted | yes, until the report is submitted |
| Advances in Zoho Expense | yes | yes, also submit, recall, approve, reject, apply to a report and record the return | yes, until the advance is submitted | yes, until the advance is submitted |
| Trips in Zoho Expense | yes | yes, also submit, recall, approve, reject, close and cancel | yes, until the trip is submitted | yes, until the trip is submitted |
| Projects with their tasks and people | yes | yes | yes, also activate and make inactive | yes, as long as no hours are recorded |
| Items | yes | yes | yes, also activate and make inactive, without inventory items, variants and composite items | yes, unless they are on a document |
| Fixed assets | yes | yes, also start the depreciation, sell, write off and cancel | yes, as long as they are drafts | yes, drafts and cancelled ones |
| Asset types | yes | yes | yes | yes, unless there are assets of this type |
| Accounts of the chart | yes | yes | yes, also activate and make inactive | yes, as long as nothing is booked on them |
| Exchange rates of a currency | yes | yes | yes | yes |
| Tax rates | yes | yes | yes, without tax groups | yes, unless they are on a document |
| Hours in the timesheet | yes | yes, also as an invoice | yes, until they are invoiced | yes, until they are invoiced |
| Users | yes | no, in Zoho itself | activate and deactivate only | no, in Zoho itself |
| Everything else in the menu | yes | no | no | no |

**Sorting:** `S` shows the columns to choose from, a click on the heading works too. This applies to all lists and reports, also to search, receipts and log. Amounts and dates start with the largest and newest, texts with A. Choosing the same column again reverses the order, and the arrow in the heading shows it. Empty fields go to the bottom. Totals, opening and closing balance keep their place. The export has the same order.

- In reports with sections, such as profit and loss or the balance sheet, accounts are sorted within their section.
- In the statement and the account overview, the balance remains the balance after the respective booking, even when sorted.
- “Original order” at the end of the choices restores a report.
- If a list has more rows (F8), Zoho sorts by date, name or amount. For all other columns, including “Open”, the program first loads the missing rows, which takes a moment for long lists.

**Due dates (3.4):** all open bills (“To pay”) and invoices (“To receive”) by due date, without drafts. F9 enters the payment, code `9` reminds the customer, F7 selects one side or a period of the due date. The column “Reminded” names the day of the last reminder. The list always loads all documents of both sides, which is one Zoho request per 200 documents.

**Statement (3.5):** all movements of a bank account, a cash account or a credit card with a running balance, including salaries and transfers. Enter in the list of bank accounts (3.1) opens it as well. It starts with the previous month. F7 changes the period, F4 the account, Enter opens the booking. Zoho only names today's balance. The program calculates back from there and compares the opening balance with the balance sheet of the day before. This comparison is not possible for accounts in a foreign currency. For credit cards, a minus means debt. Exchange rate adjustments without an amount are not in the statement. Bank transactions that are not yet booked in Zoho are missing too, and the program names their number. List 3.6 shows them.

**Bank matching (3.6):** what the bank has reported to Zoho (as a feed or an imported statement) and nobody has booked yet, from all accounts, the oldest on top. F7 searches, chooses a period and also shows the excluded lines. In list 3.1, F9 “Open statement lines” shows those of one account. Opening it costs one Zoho request for the accounts and one per account with open lines.

- **Match:** Enter or code `Z` shows the bookings Zoho suggests for the line, with the cursor on the one that fits. Enter matches it. If a line belongs to several bookings, mark them with `X`. The program only accepts what adds up to the line. F8 shows all bookings of the account instead of the suggestions.
- **Open invoice or bill:** Zoho suggests these too, but they need a payment first. Enter opens the payment form with document, date, amount and reference filled in.
- **New booking:** F6 asks what the line is. Money out becomes an expense, a payment made, a transfer or an owner drawing, money in becomes a payment received, a transfer or other money in, such as interest. Account, date, amount and reference come from the line. An expense can be split into several items. If the bank has kept charges from an incoming payment, enter them as bank charges.
- **Exclude:** F9 takes a line out of the open ones without booking anything, for example if the bank has reported it twice. F7 with the status “excluded” shows it, and F9 opens it again.
- **Undo:** F9 “Unmatch the statement line” in list 3.2. Bookings that were there before stay, and the line is open again. A booking that was made from the line is deleted by Zoho, so the confirmation is `MUSTER DELETE`. Mark several bookings with `X`, and F9 unmatches them with one preview and one confirmation. The program sends them one by one, reads each one back and stops at the first that does not go through cleanly.

A new booking has to come to exactly what the bank has moved. If an account in the currency of the books pays or receives a foreign currency, enter the amount in that currency, and the rate follows from the line. The preview warns if this rate is far from the one in Zoho. On an account in a foreign currency, only bookings in its own currency are possible here. Zoho answers these requests without a record. So the program checks right before sending whether the line is still open, and looks afterwards for what has become of it.

**Import a statement (3.7, or F9 on an account in list 3.1):** reads the CSV file that the bank offers for download and puts its lines into Zoho, where they wait in 3.6. Choose the account, then the file. The program finds the columns, the order of day and month and the decimal sign by itself. F7 shows what it has taken and changes it, for example if a card lists its spending without a minus. Rows without a date or an amount, such as a total, are left out, and the program says so. Excel and PDF files cannot be read.

- **Already there:** each line is compared with what Zoho has of this account, whether open, excluded or booked. Lines that are there are not marked and stay out. A booking counts if the amount is the same and the day at most 5 days away. `X` marks a line or takes it out, F8 marks all or none. The comparison takes three Zoho requests, more for a busy account.
- **Import:** Enter or F2 opens the preview, and one request sends all marked lines. Zoho refuses some characters, so the texts go without special ones (`ü` becomes `ue`) and with 100 characters at most. Zoho does not answer with the lines. So the program checks right before sending that none of them has arrived in the meantime, and afterwards that all are there, with money in and out the right way round.
- **Take back:** F9 “Take back the last statement” in list 3.1 deletes the last import of an account, with `MUSTER DELETE`. If lines of it are matched or booked already, the preview names their number, because Zoho does not document what becomes of these bookings. Undo the matches in 3.2 first.

**Reconcile an account (3.8, or F9 on an account in list 3.1):** compares the bookings in Zoho with the closing balance of the bank statement, period by period. The screen shows what has been reconciled so far. F6 starts the next period. It begins on the day after the last one, and you enter its last day and the closing balance of the statement, for a credit card the amount that is owed.

- **Bookings:** the list shows all bookings up to that day that are not reconciled yet. The program marks those that lead to the closing balance, first of all the ones with a statement line behind them. `X` and F8 change the marks, and the line below names the difference. The preview only opens when nothing is missing, because Zoho accepts nothing else.
- **Warnings:** that it adds up does not prove the account right. So the preview names statement lines that are not booked yet, bookings that stay open, and a balance in Zoho that does not fit the statement.
- **Take back:** F8 takes the last reconciliation back, with `MUSTER DELETE`. Its bookings stay and are open again. Zoho does this only for the last one, so earlier ones follow one by one.

Opening costs about four Zoho requests, more if the account has over 200 movements since the last reconciliation. The preview costs one more for each payment, because Zoho wants payments under the number of the invoice or bill they settle.

**Account overview (1.7 for a customer, 2.11 for a vendor):** invoices, credits and payments of a contact by date, with the amount that was open after each booking. “Open” and “Due” are filled for invoices that are not fully paid today. In the lists 1.6 and 2.4, code `6` opens the overview, elsewhere F9. It starts with the last 12 months. F7 changes the period, F4 the contact, Enter opens the booking. Expenses with a vendor are paid at once and stand in a column of their own, they do not change the balance. The column “Settled” holds everything that reduces a debt, and the line below names payments, credits, refunds and write-offs separately. Drafts and voided documents do not count.

The program compares the balance with the open amount in Zoho. If it differs, the program looks for the refunds of the credits and shows each one with its date and the number of the credit. If it still differs for a customer, the program looks for the write-offs and shows each one with date and invoice number. The date comes from the account “Bad Debt”, the amount from the invoice. If the account has another name, the program does not find them. Zoho does not name deductions, journals and refunds of payments in its lists: whatever is still missing stands in a line “Undated” before the closing balance, together with a warning. The overview costs four Zoho requests for a customer and five for a vendor, more if there are over 200 documents of one kind. The search for refunds costs one more, the one for write-offs two more and one per invoice written off.

**Payment behaviour (1.8):** how long each customer takes to pay, the slowest on top. “Days” counts from the invoice date, “Late” from the due date, both on average. A minus means that the customer pays early. “Last 3” is filled if there are more than three paid invoices and shows whether things get better or worse. “Highest” is the longest delay, “On time %” the share that was paid by the due date. Enter shows the single invoices of a customer, Enter again opens the invoice.

Invoices count if their last payment lies in the period, at first the last 12 months, and F7 changes it. For partial payments the day of the last one counts, and a written-off rest does not change that. Open invoices are not part of the average: a customer who does not pay at all only stands out in the columns “Open” and “Overdue”, and those always apply to today. The report costs one Zoho request per 200 invoices.

**Money out (2.9):** expenses and payments made in one list, by date. Opening it takes two Zoho requests. Whatever is booked only as a journal or directly in the bank, such as salaries or transfers, is not in this list.

**Missing receipts (2.10):** all expenses and bills that have no file attached in Zoho, the newest on top, without voided bills. The list starts with the last 12 months. F7 changes the period, selects one side or sorts by account. F10 or code `8` asks for the file right away, then the row disappears. If a receipt has been added in the meantime, the program shows it instead of asking for a new one. The program does not know whether a booking needs a receipt at all, a bank charge for example. Journals, payments and employee expenses from Zoho Expense are not in the list. It costs one Zoho request per 200 bookings in the period.

F9 shows what is possible with each record. It takes the row marked with `X`, or without a mark the one under the bar. Several marked rows at once work for statement lines: unmatching in 3.2, excluding and opening again in 3.6. This includes status changes (for example voiding, marking a quote as accepted, opening a sales order, cancelling a purchase order or stopping a recurring invoice), the payment for an open invoice, converting a quote to a sales order or an invoice, a sales order to an invoice or a purchase order to a bill, a credit for an invoice or a bill, applying or refunding a credit and undoing that, receipts, the PDF of an invoice, a quote, a sales order, a credit or a purchase order, sending it by email and the payment reminder.

If an invoice was marked as sent by mistake, “Void” and then “Undo void, back to draft” make it a draft again. Before marking an invoice or a quote as sent, the preview asks back if it is dated in the future.

**Invoice by email (code `7` in list 1.1, or F9):** Zoho prepares the email from its template and also sends it. The program shows recipients, copy, subject and text. Recipients, copy and subject can be changed, and F4 offers the contact persons of the customer. The text always comes from the template in Zoho. “Send receipts along” sends the files attached to the invoice, preset with the setting of the invoice in Zoho. Without such files the line is missing. The preview also names sender and attachments, and the confirmation is `MUSTER SEND`. In read mode everything works up to the preview. Sending turns a draft into a valid invoice, and the preview warns about it. Afterwards the program checks whether Zoho lists the invoice as sent. If it had already been emailed before, that proves nothing, and then only the answer from Zoho counts.

**Quote by email (code `7` in list 1.2, or F9):** works like sending an invoice. Sending marks a draft as sent, but nothing is booked. The preview names the last day of the quote and warns if that day has passed or if the quote is already accepted, declined or invoiced.

**Sales order by email (code `7` in list 1.9, or F9):** works like sending an invoice. Sending opens a draft, but nothing is booked. The preview names the delivery date and warns if it has passed or if there is already an invoice for the order. A voided order is not sent.

**Credit note by email (code `7` in list 1.4, or F9):** works like sending an invoice, without receipts. Zoho keeps a list of the emails sent for a credit note. The program warns if one went out before, and afterwards looks for the new one in that list. Zoho has no such email for vendor credits.

**Purchase order by email (code `7` in list 2.6, or F9):** works like sending an invoice and goes to the vendor, with the contact persons of the vendor under F4. Sending opens a draft, but nothing is booked. The preview names the delivery date and warns if there is already a bill for the order. A cancelled order is not sent.

**Payment reminder (code `9` in lists 3.4 and 1.1, or F9):** works for open invoices only and runs like sending an invoice, with its own template in Zoho, a preview and the words `MUSTER SEND`. You can put `9` in front of several invoices, and each gets its own preview. The preview names the open amount, the days since the due date and how many reminders were sent. It warns if the invoice is not overdue yet, if the last reminder is less than a week old and if Zoho is going to remind by itself. Afterwards the program checks whether Zoho counts one more reminder.

**Changing a payment (code `2` in lists 1.3 and 2.3, or F9):** the form opens with the invoices or bills that the payment has settled. You can change every amount, take documents out and add others with F6. What the payment has settled so far counts as open again in the form. The preview shows the amount before next to each document, and names those that are no longer paid. Whatever is left over stays as a credit of the contact. Contact and currency cannot be changed, for that delete the payment and enter it again. If a part has been refunded, at least that much has to stay without a document.

**Changing and deleting transfers (codes `2` and `4` in list 3.2, or F9):** works for transfers, payments of a credit card, owner drawings and other money in, such as interest or owner contributions. Expenses, payments and journals also stand in this list, but are changed in their own one, and the program names it. Delete works only if no statement line is behind the booking. If there is one, take it out with F9 first. If you change amount or account of a booking with a statement line, the preview asks you to check Bank matching afterwards, because Zoho does not document what becomes of the line.

**Changing an employee expense (code `2` in list 7.1, or F9):** works until its report is submitted. Billable, customer, project, attendees and other custom fields stay as they are. Trips by distance are entered and changed in Zoho itself.

**Who paid an employee expense:** the field “Reimbursable” starts with “yes”, the employee paid and gets the money back. With “no” the company paid itself. The field “Paid through” then appears and asks for its bank, cash or card account, and the report does not count the amount under “To reimburse”. For a reimbursable expense Zoho picks the account itself. If you change an expense back to reimbursable, the program takes the account from your latest reimbursable expense, and the preview names it.

**Expense reports (list 7.2):** F6 enters a new report with its name, its period and the expenses in it. Your expenses from these days that are in no report yet are already filled in and follow the period, until you change a line. F6 adds others, F8 takes one out. The new report is a draft and gets its number from Zoho. Code `2` changes name, period and purpose, the expenses stay in it.

- **New expense:** F6 in an open report, or F9 on it, enters an expense that goes straight into this report. The report is already filled in, and so is today if the report covers it.
- **Add expenses:** F9 on a report, or code `B` in front of the expenses in list 7.1. `B` asks once which report it should be, or starts a new one, and puts all of them in with one booking.
- **Take one out:** F9 on the report or on the expense. The expense stays in Zoho and can go into another report.
- **Submit:** F9 “Submit” asks who approves the report and who gets a copy. Your usual approver is filled in, and if the field is empty, Zoho decides. The preview lists the expenses and names what Zoho finds against the policy of your company, for example a missing receipt. After that the report and its expenses are locked.
- **Recall:** F9 “Recall” takes a report back as long as nobody has approved the report. Then it can be changed and submitted again.
- **Approve:** F9 “Approve” on a submitted report. The preview lists the expenses, names those without a receipt and says when Zoho is waiting for somebody else. If a second person has to approve the report, it goes on to them. F7 with “Waiting for my approval” shows only the reports that wait for you.
- **Reject:** F9 “Reject” asks for the reason and sends the report back. Zoho notifies the submitter.
- **Reimburse:** code `E` or F9 on an approved report asks for the day and the account the money came from. The amount is that of the report, less the advances applied to it. The program transfers nothing, it only records in Zoho that the money has been paid. If the same amount has already left this account within 7 days, the preview points it out. If Expense and Books are connected, the payment is then in Books as well, so match the line of the bank to it in 3.6 and do not book it again.
- **Undo the reimbursement:** F9 on a reimbursed report asks for the reason, which Zoho insists on, and deletes this booking. The report is then approved again.
- **Delete:** code `4` removes only the report, its expenses stay.

Expenses from other days than those of the report are pointed out but not refused. Zoho documents some of these steps only for drafts, so for a report that was recalled or rejected the preview says when Zoho may refuse. Partial reimbursements and rejecting single expenses are left to Zoho itself.

**Advances (list 7.5):** F6 enters an advance: for whom, how much, from which account and for which trip. You are already filled in, and a file can be attached as a receipt. The program transfers nothing, it only records that the money has been paid. F7 with “Not applied” shows what is still open.

- **Submit and decide:** F9 “Submit”, “Recall”, “Approve” and “Reject” work as with reports. An advance can be changed and deleted until it is submitted. If Zoho approves a new advance at once, as it does where advances need no approval, that is possible until it is applied to a report. Without an account Zoho puts in one of its own, such as Petty Cash.
- **Apply to a report:** code `V` or F9 on a report that is not submitted offers the open advances of the same person in the same currency. From the other side, `V` on an advance in list 7.5 asks for the report. Zoho always takes the whole advance. If it is larger than the report, the preview says by how much. After that only the rest is reimbursed.
- **Remove from the report:** F9 on the report or on the advance, as long as the report is not submitted. The advance is open again after that.
- **Record the return:** F9 on an approved advance that is not applied asks for the day, the account and the reason. Zoho only knows the return of the whole advance, which is void after that, and this cannot be undone.

**Trips (list 7.6):** F6 enters a trip with its purpose and its budget, abroad also with the country and whether a visa is needed. F6 in the lines adds its parts: flight, hotel, car, train, bus or ferry, each with the fields that belong to it. Zoho wants airports as three letters, countries as two. F9 submits, recalls, approves, rejects, closes, opens again and cancels a trip, and enters an advance for it. A trip can be changed and deleted until it is submitted. If you take a part out, Zoho deletes it, and the preview names it. Code 3 copies a trip with its parts, you enter the days anew. Cancelling a trip leaves its advances as they are, and Zoho then shows the day of the cancellation as its start and end. Its parts stay visible as “Cancelled parts”, and a copy takes them over.

Zoho does not document all of this. Applying an advance, submitting, recalling and opening a trip again, and the parts of a new trip are sent the way Zoho's own web page sends them. That worked in a test organization, only recalling a trip has not been tried. The program reads the record back after each step and says if something did not arrive.

A new bill starts with the lines of the vendor's last bill. You only enter the prices, and the line above the items names the source. The due date comes from the payment terms.

A new invoice starts the same way with the customer's last one: items with project and tags, currency, subject, note, terms and PDF template. Prices and exchange rate of the old invoice are left out. Custom fields are only taken over if they were the same on the last two invoices, so a verification number is not. The preview names what was not taken over, and also what still reads as in the last invoice although it was new there, such as the month in the subject. For recorded hours there is menu entry 5.5.

**Receipts:** bills, purchase orders, sales orders, invoices, expenses, employee expenses and advances have the field “Receipt”. The preview names the file, and your confirmation covers both: first the booking is sent, then the file is attached to it. If Zoho refuses the booking, or what it saved differs, the file is not sent along. For all other records, and later on, F10 or code `8` attaches a file. There are three ways to name it, in the field as well as in that question:

- **F4** lists folders and files, with the cursor on the newest file. Enter opens a folder or takes a file, Backspace goes up one folder. Typing narrows the list by name or date, and a path can be typed too. The list starts in the folder from the settings (8.8). Without one it is the folder the last receipt came from, at first the downloads. In WSL these are the downloads of Windows.
- **F10** takes a screenshot or another picture from the clipboard, or a single file that was copied in the Explorer. A picture is saved as a PNG file in the export folder and stays there. On Windows and in WSL this works without anything else, on Linux it needs `wl-clipboard` (Wayland) or `xclip` (X11).
- **The path**, typed or pasted. In WSL a Windows path works as well.

**Quotes (list 1.2):** a new quote is created as a draft. If the number is empty, Zoho assigns it, and if “Valid until” is empty, the quote has no time limit. When you edit a quote that is no longer a draft, the preview reminds you that the customer may know it as it was. With a discount, shipping charge or adjustment entered in Zoho, the preview shows the sum of the lines and leaves the total to Zoho. These values stay when you edit, but can only be changed in Zoho itself. This also applies to invoices.

**From quote to invoice (code `R` in list 1.2, or F9):** opens the invoice form with the lines, prices, currency and subject of the quote, dated today. The reference is the one of the quote, or its number if it has none. Note, terms, PDF template and unchanged custom fields come from the customer's last invoice. Without an earlier invoice, note and terms come from the quote, and the preview says so. Everything can be changed before booking except the customer. The preview warns if the quote is not marked as accepted and if the lines differ from it. Zoho creates the invoice as a draft and marks the whole quote as invoiced, also if you bill only a part of it. Afterwards the program checks both. A quote can be converted only once.

**Sales orders (list 1.9):** F6 enters what a customer has ordered, with the delivery date and the lines. It is created as a draft, and nothing is booked with it, only with the invoice. If the number is empty, Zoho assigns it. When you edit an order that is no longer a draft, the preview reminds you that the customer may know it as it was, and says so if there is already an invoice for it. F9 opens a draft without an email or voids an open order. Zoho closes an order by itself once it is invoiced, and does not delete it then. Zoho has sales orders from the Professional plan on, and they have to be switched on there in the settings under “General”. If they are switched off, Zoho may still take orders from this program, but does not show them in the browser.

**From quote to sales order (code `A` in list 1.2, or F9):** opens the form of the sales order with the lines, prices, currency, discount and charges of the quote, dated today. Note and terms come from the customer's last order, or from the quote if there is none, and the preview names them. Everything can be changed before booking except the customer. Zoho takes only an accepted quote, F9 marks it as such. The preview warns if the lines differ from it. Afterwards the program checks that Zoho has linked the order with the quote. From there on, invoice the order and not the quote, otherwise the same is invoiced twice.

**From sales order to invoice (code `R` in list 1.9, or F9):** opens the invoice form with what is still open on the order, dated today. The rest works as with a quote. If you invoice only a part, reduce the quantities or remove lines: the order stays open for the rest, and code `R` offers it the next time. Lines can be added, but at least one has to come from the order. If Zoho does not name the invoiced quantities of a line, the preview says so, and you check every quantity. An invoice that is still a draft already counts. Charges with a fixed amount go along with the first invoice only. A draft has to be sent or opened first. Afterwards the program checks that every line of the invoice is linked with the order. If you delete such an invoice, its quantities are open on the order again. A voided invoice keeps counting there, so delete it if you want to invoice the order once more.

**Purchase orders (list 2.6):** F6 enters a new order to a vendor with its delivery date and its lines. It is created as a draft, and nothing is booked with it, only with the bill. If the number is empty, Zoho assigns it. Each line needs an account and a name or a text. If you choose an item, the form takes its name, and its purchase price, purchase account and purchase text if Zoho names them. The selling price is never used. When you edit an order that is no longer a draft, the preview reminds you that the vendor may know it as it was. F9 opens a draft without an email, marks an open order as billed if its bill was entered without it, or cancels it. Zoho cannot reopen a cancelled order.

**From purchase order to bill (code `R` in list 2.6, or F9):** opens the bill form with everything that is still open on the order, dated today, with the number of the order as the reference. You enter the number of the vendor's bill and compare quantities and prices. If only a part was delivered, reduce the quantities or remove lines: the rest of the order stays open, and code `R` offers it the next time. Lines for freight and the like can be added. The vendor has to stay, and at least one line has to come from the order. In a foreign currency the exchange rate of today applies, not the one of the order. The preview names discounts, charges and custom fields that were not taken over and warns if you bill more than was ordered. Right before sending, the order must be unchanged, and afterwards the program checks that Zoho has linked it with the bill and lists it as billed. A draft has to be sent or opened first. The view of a bill names its order.

**Credit notes for customers (list 1.4):** a new credit note is created as a draft. It counts in the books and can be applied only after you open it with F9. A voided one can be made a draft again. If the number is empty, Zoho assigns it. When you edit a credit note with tax, you may have to enter again whether its prices include tax, because Zoho does not name this for credit notes.

**Vendor credits (list 2.5):** they have the lines of a bill and are booked at once, Zoho makes no draft here. Zoho takes no files for them through the API, receipts have to be attached in Zoho itself.

**Credit for an invoice or a bill (F9 “Enter a credit for it”):** opens the form with the lines, prices, currency and exchange rate of the document, dated today, with its number as the reference. Remove or reduce the lines that should not be credited. The contact and the currency have to stay. The preview warns if the credit is higher than the document, and names discounts and charges that were not taken over. If something is still open there, the credit is valid at once, and applying it follows as a second step with its own preview and confirmation. If you leave the second step out, the amount stays as a credit.

**Applying a credit (code `V` in lists 1.4 and 2.5, or F9):** sets an open credit off against open invoices of the customer or open bills of the vendor, in the same currency. The document named in the reference, or the only open one, is already filled in. F6 adds more. An empty amount takes as much as possible. The program does not accept more than is open on either side, and afterwards compares what is left of the credit and what Zoho lists as applied. F9 “Undo applied credit” takes one document back out.

**Refunding a credit (code `E` in lists 1.4 and 2.5, or F9):** enters the money that you pay back to a customer or receive from a vendor for an open credit. This only records it, the program does not move any money. The form opens with everything that is still open and the exchange rate of the credit. Date, account, payment mode, amount and reference can be changed, and a smaller amount leaves the rest open. The program does not accept more than is open, and afterwards compares the refund and what is left of the credit. The view of a credit lists its refunds. F9 also edits and deletes them. For the refund of a credit note Zoho does not say which account it was, so choose the account again when you edit it. Zoho deletes a credit only after its refund is deleted. The statement line of the bank is matched with the refund in list 3.6.

**Recurring invoices, bills and expenses (lists 1.5, 2.7 and 2.8):** the templates from which Zoho creates documents by itself. F6 enters a new one with its name, its start and how often it comes back: “Every” 3 with the frequency “Months” means every three months. Without an end it goes on. Zoho takes each name only once, and the program looks for it before booking. The preview says the rhythm in words. Zoho creates the documents without asking again, and if the start is not in the future, the first one can come right away. Whether invoices stay drafts or go to the customer at once is decided by the settings in Zoho, which its interface does not name. For a foreign currency Zoho sets the exchange rate itself. F7 shows only the active, stopped or expired ones.

F9 “Stop” pauses a template, and “Resume” lets it go on. Whether Zoho then makes up for missed dates is not documented, so check the column “Next” afterwards. A change counts for documents to come, those already created stay as they are, and a stopped template stays stopped. When you edit a recurring invoice with tax, you may have to enter again whether its prices include tax, because Zoho does not name this. A copy needs a name and a start of its own. Deleting removes only the template. Recurring expenses with several lines are edited in Zoho itself.

**Projects (5.1):** F6 enters a new project with its customer, the way it is billed, a budget and its tasks. The program needs a task before hours can be recorded in 5.4.

- **Billing:** a fixed price, one hourly rate for the whole project, a rate per task or a rate per person. The form only asks for the prices that belong to the way you choose. They are in the currency of the customer.
- **Budget:** an amount or hours for the whole project, or hours per task or person. Hours are whole numbers, because Zoho does not document how it wants minutes.
- **Tasks:** each one has a name, a text and whether it is billable, with rate and budget where they count. F6 in the open project adds one, F9 changes or deletes one. No two tasks of a project can have the same name.
- **People:** a new project starts with one person, at first yourself. F9 “People and rates” adds others, takes people out and sets their rates and budgets.
- **Change, copy and make inactive:** code `2` changes the project itself, its tasks and people go back to Zoho unchanged. A copy takes the tasks along and needs a name of its own. F9 “Make inactive” takes a finished project out of the choices and keeps its hours.

Once hours are recorded on a project, its customer stays and it can only be made inactive. A task with hours cannot be deleted either, because Zoho does not document what becomes of the hours. If you change the way of billing, the preview says that 5.5 invoices open hours at the new price. Zoho replaces the whole project with each change. So the program checks right before sending that nobody else has changed it or its people, and compares every task and every person afterwards.

**Items (5.2):** F6 enters a new item with its name, whether it is goods or a service, and whether you sell it, buy it or both. The form then asks for the price, account and text of the sale, the purchase or both. Unit, SKU, tax and vendor are optional. The item is then in the choices of invoices, quotes, sales orders and purchase orders. Code `2` changes it, code `3` copies it under a new name, F9 makes it inactive. Zoho refuses to delete an item that is on a document. Prices are in the currency of the books. Inventory items, variants and composite items are edited in Zoho itself.

**Tax rates (4.4):** F6 enters a new one with its name, its percentage and whether it is a simple or a compound tax. Code `2` changes it, code `3` copies it under a new name, code `4` deletes it. Zoho refuses to delete a tax rate that is on a document. For a change, the field “Also change” says whether drafts, recurring documents, projects and subscriptions take over the new rate. Zoho does so a few minutes later, in a trial also for a quote. Without a choice they keep the one they have. If the rate is on a document, Zoho creates a new one in its place and no longer lists the old one. The result then says so. Documents with the old rate keep it, a new document can only use an active one. Zoho documents no way to make a tax rate inactive or active from outside, so this and tax groups are left to Zoho itself. If sales tax is switched off in the settings of Zoho, it refuses new tax rates.

**Fixed assets (4.3):** F6 enters a new one. The asset type fills in how it is depreciated, and you can change all of it. Zoho keeps a new asset as a draft and books nothing yet. The purchase itself is not booked here either: it is on the bill or in a journal. If a line there stands on an asset account, Zoho has already created a draft for it, so change that one instead of entering a second. An asset you have already depreciated elsewhere starts with its remaining value as “Starting value” and with the day from which Zoho takes over. Custom fields of your company are at the end of the form. Only drafts can be changed, code `3` copies any asset.

- **Start depreciation (F9):** Zoho then depreciates the asset by itself. If its first day is in the past, Zoho books everything up to today at once, also in earlier years. The preview says so.
- **Sell (F9):** the sale needs an invoice with a line on the asset account that is no longer a draft. Enter it in 1.1 first. The program looks for such invoices, and you choose the line and the account for the gain or loss. The preview works out both. Zoho takes the date of the invoice as the day of the sale and does not let you change that invoice afterwards.
- **Write off (F9):** for an asset that is lost or worthless. You enter day, account and reason. Zoho removes depreciation after that day and books the remaining value as an expense.
- **Cancel (F9):** the only way back. Zoho deletes all depreciation of the asset, also that of earlier years, and the booking of a sale or a write-off. The invoice of a sale stays. After that the asset can become a draft again or be deleted.

The view of an asset shows its history and the future depreciation by year. Zoho offers no way to book a single depreciation by hand from outside, to choose the number of an asset or to enter one that is not depreciated. This is left to Zoho itself, and so is its register of fixed assets. Zoho has fixed assets from the Premium plan on, and a new company has to switch them on first in the settings of Zoho, under “General”.

**Asset types (4.6):** what new assets start with, that is method, period and accounts. F6 enters one, code `2` changes it, code `4` deletes it. Assets that exist already keep their own settings. Zoho names frequency, period and calculation only for the single type, Enter shows them. Please edit types without depreciation or with a period in days in Zoho itself.

**Timesheet (5.4):** one week from Monday to Sunday as a grid, like the weekly log of Zoho Books. Each project and task has a row, each day a column, with totals for both.

![Timesheet of a week in the terminal with hours that are not booked yet](https://raw.githubusercontent.com/lkasdorf/zoho-books-terminal/main/docs/bilder/week.png)

- **Hours:** type them straight into the day, as `8`, `8:30` or `8.5`. Enter takes them and goes to the next day. `8.30` is refused because it can mean 8:30 or 8.3 hours. Del empties the day.
- **Note:** F4 opens the note for the day, right after typing the hours as well. With F9 one note goes to all days of the row.
- **Rows:** the tasks of the last four weeks stand ready. F6 adds another one, also a second row for the same task. F9 makes a row billable or not.
- **Weeks:** F7 and F8 turn to the week before and after. `5.4 25.12.` in the menu opens the week with that day, F9 does the same later on. F9 also shows the hours of another user.

Nothing is sent while you type, and what is not booked yet is yellow. F2 shows all changes of the week in one preview, with the hours before and after. One confirmation books them together: `MUSTER`, or `MUSTER DELETE` if an entry is among them that you have emptied. The program then sends one request for each entry and reads each one back. It stops at the first one that is not booked exactly as planned, and the rest stays in the week without being sent. A new entry costs two Zoho requests, a changed or deleted one four, plus up to two for all of them together.

Invoiced hours are grey and locked. If an entry has begin and end in Zoho, new hours take their place, and the preview says so. The timer and the approval of hours stay in Zoho itself.

**Invoice hours (5.5):** turns the open hours of a customer into the lines of an invoice. The menu entry first shows the customers with open hours, F9 on a customer (1.6) or a project (5.1) goes straight to theirs. Then choose the days and how the hours are split: one line per task, person, project or entry. Below you see at once how many hours, entries and lines that makes, and the sum. The invoice form opens with these lines, and everything in it can be changed except the customer and the project of a line.

- **Price:** the rate that the project has in Zoho, for its hours, the task or the person. Hours with different rates never share a line. If Zoho names no rate, the price stays empty and has to be entered. A project with a fixed price becomes one line without a price, because Zoho does not say how much of it has been invoiced already.
- **Text:** the line has the name of project and task or person and the first and last day, in the language of the program. The notes of the entries are added only if you choose so, because they are often not meant for the customer.
- **Everything else** comes from the customer's last invoice, as with any new invoice. Account, tax and tags are taken over if its lines agree on them.

The hours of all users count, but not those that are marked as not billable or whose timer is still running. The preview names the hours of each line and warns if you have changed the quantity, left hours out or if a tax is missing. Right before sending, the program checks that no entry has been changed or invoiced in the meantime. Afterwards it checks that Zoho lists each one as invoiced. If the invoice is voided, Zoho still lists its hours as invoiced, and 5.5 does not offer them again. What becomes of them when the invoice is deleted is not documented, so look into 5.5 then.

Up to the form this costs one Zoho request per 200 open entries, one per project and up to three for the last invoices. The two checks take one each.

**T accounts:** below its lines a journal shows one T for each account, debit on the left and credit on the right, while you enter it, in the preview and in the view of a booked journal. The T's hold only the amounts of this journal, not the balances of the accounts.

**Journals for the next month (code `N` in list 4.1, or F9):** put `N` in front of all journals that are booked again in the new month, then press Enter. The program asks for the month once and then opens each journal filled in, with its own preview and confirmation. F12 skips one and goes on to the next. The end of a month stays the end of a month, otherwise the day stays. In reference, note and line texts the month moves along, for example `November 26`, `11/2026` or `2026-11`. Full dates and other months stay as they are, and the preview names the fields that still contain one.

Unlike invoices, the amounts stay. The preview says which lines still have the old amount. Contact, project and tags of the lines are taken over. Custom fields, tax and receipts are not, and for a foreign currency today's rate from Zoho applies. If the new month already has a journal with the same reference, the program reports a duplicate.

**Chart of accounts (4.2):** F6 enters a new account with its name and its type, for example “Expense” or “Fixed asset”. Code, parent account and description are optional. The parent account must be of the same type, and an account of the balance sheet can be kept in another currency. The account is then in the choices of all forms. Code `2` changes it, code `3` copies it under a new name, F9 makes it inactive or activates it again. An inactive account keeps its transactions, but the forms no longer offer it. Zoho refuses to delete an account with transactions, to change its type, and to delete accounts that it has created itself or make them inactive. The preview points that out.

**Exchange rates (4.5):** the view of a currency lists its exchange rates, the newest on top. F6 enters a new one with the day it starts on. It asks what one unit of the currency costs in the base currency and can also calculate, for example `1/2590`. A rate counts from its day until the next one starts, and documents that are already booked keep theirs. If the rate is more than 10 % off the one before it, the preview warns, because then it is often typed the wrong way round. F9 changes or deletes a rate. If Zoho fetches the rates of your company by itself, the program shows and takes the rate of today and refuses rates of your own, because Zoho would take them but never show them again. That can only be switched in Zoho, and new currencies are added there as well.

Note, terms and the texts of the lines can have several lines. In the form, `↵` stands for a new line, and F4 opens a larger field.

A vendor gets TIN, VRN, Tax Number and payment terms in the same form, a customer TIN, VRN and Tax Number. In Zoho, each number needs a custom field whose name contains `TIN`, `VRN` or `Tax Number`, one for customers and one for vendors. A new TIN or VRN must have the Tanzanian format, Tax Number takes any form. Existing numbers stay as they are when other fields are edited. Bank details of a vendor are entered in Zoho itself, because its interface for programs only takes accounts to collect money from. The program shows them in the view of the vendor.

Reports: profit and loss, balance sheet, trial balance, cash flow statement, account transactions, sales by customer, tax summary, P&L by month. If Zoho names another period than the one asked for, the program does not show the report. The trial balance only appears if its accounts match the balance sheet of the same day. Zoho lists only accounts with a balance there, `F6` adds all other active accounts of the chart. Sales by customer is in the currency of the books, also for customers with a foreign currency.

P&L by month (6.8) starts with the last 12 months, up to 24 are possible. You always see whole months and the total, and Left and Right page through them. The report is rounded to whole amounts, the export has the cents. It costs one Zoho request per month and one for the whole period: if the months add up to something else, a warning stands below.

The main menu shows the balance of bank and cash at the end of each of the last 12 months as a chart. It needs a window of about 120 by 40 characters and costs 13 Zoho requests. F5 reloads it. After a booking it says that it is older.

**Large window:** from about 180 by 47 characters the main menu also shows what is waiting: overdue invoices and bills, bills due within 14 days, open statement lines and missing receipts, each with number, sum per currency and oldest date. A click opens the list with these rows. There are two views, and F4 or menu entry 8.7 switches between them:

- The first one has the menu in two columns, one table with all figures, the due dates and the chart, in a wide window also the open statement lines. In a very high window a free line separates the entries.
- The second one has the menu in one narrow column, the figures in large digits, two or three lists and the chart. It needs about 200 by 81 characters. If the window is too small for it, the first one appears.

The choice is saved (`ansicht = "menue"` or `"uebersicht"` in `config.toml`). A smaller font in the terminal, usually Ctrl and minus, makes room for more, a larger one makes the menu easier to read. The figures cost additional Zoho requests for each opening, 8 with the books of the demo and more with many bank accounts or receipts. After a booking they are loaded again.

![Main menu of zoho-terminal in a large window with overdue invoices and bills, open statement lines and a cash flow chart](https://raw.githubusercontent.com/lkasdorf/zoho-books-terminal/main/docs/bilder/overview.png)

While the company selection is open, the program already loads connection and chart for all released companies, 14 requests per company, and in a large window the figures as well. For a locked company it asks nothing. What was loaded is valid for ten minutes and only for the first opening.

Unattended runs are not planned.

## Booking

![Preview of a bill in the terminal before it is booked in Zoho Books](https://raw.githubusercontent.com/lkasdorf/zoho-books-terminal/main/docs/bilder/preview.png)

1. The program always starts in read mode. `8.2` turns on write mode, and the header turns red. It ends when you change the company or quit.
2. Every booking has a preview first. Meanwhile the program looks for duplicates in Zoho and in its own log.
3. Nothing is booked until you type the short word of the company, for example `MUSTER`, or the word you have chosen in the settings (8.8). Each booking takes its own confirmation, only the timesheet has one for all entries in its preview. For a possible duplicate the words are `MUSTER DUPLICATE`, for deleting `MUSTER DELETE`, for an email `MUSTER SEND`.
4. The request goes out exactly once and is never repeated.
5. Afterwards the program reads the record back and names every difference.

| Result | Meaning |
|---|---|
| booked | Zoho has confirmed |
| refused | Zoho has said no or nothing was sent, the books are unchanged |
| **unclear** | sent, but without a readable answer. **Check in Zoho first, do not book again** |

In Zoho, every booking appears under the user who owns the API login. The header of the main menu names this user, next to the version of the program. Who sat at the computer is only in the log of this program.

`8.3` shows the log. Enter on a booking opens its steps: what was sent, the record as it was before, and what Zoho answered. F10 or Ctrl+C copies them to the clipboard, or only the part marked with the mouse. The terminal has to let programs do that, as Windows Terminal does.

## Where things are

| What | Windows | Linux |
|---|---|---|
| Companies, releases, language, view, folders and words to confirm | `%APPDATA%\zoho-terminal\config.toml` | `~/.config/zoho-terminal/config.toml` |
| Login, only without a password store | `%APPDATA%\zoho-terminal\zugang.json` | `~/.config/zoho-terminal/zugang.json` |
| Booking log | `%LOCALAPPDATA%\zoho-terminal\protokoll` | `~/.local/state/zoho-terminal/protokoll` |
| Export, saved receipts, pictures from the clipboard | `Downloads` | `~/Downloads` |

The settings (8.8) change the folder for exports. In `config.toml` it is `export` under `[ordner]`, next to `belege` for the receipts of all companies and `protokoll` for the log. Folders for the receipts of single companies stand under `[belegordner]`, and words that confirm bookings under `[bestaetigung]`. The log contains booking data, but never tokens or logins.

The access token is in `%LOCALAPPDATA%\zoho-terminal\zoho_token.json` or `~/.local/share/zoho-terminal/zoho_token.json`. If other programs use the same API login, they can share the file (`[token]`, `cache`). That way all of them together stay below Zoho's limit for token requests.

## Limits of this version

Everything is tested against the simulated server. With the real Zoho, sign-in and reading are in daily use, and the guided setup has been run successfully for Zoho Books, so far only in the region `zoho.com`. Writing was tried there once in Zoho Books, on 2026-12-30 with one small booking of each kind: contacts, bills, expenses, receipts, quotes, invoices, credits, payments, a journal and a transfer, including sending quotes and invoices by email, applying and refunding credits, changing payments and a transfer, and deleting. Recurring invoices, bills and expenses were entered and deleted, a recurring bill also changed, stopped and resumed. Bank matching (3.6) was tried with a separate account and an imported statement: matching, booking from a line, excluding, opening again and undoing. On 2026-12-31 an entry in the timesheet and an expense in a draft report of Zoho Expense were booked. On 2027-01-01 followed purchase orders and the bills from them, items, projects and their tasks, changing, invoicing and deleting hours, changing and stopping recurring invoices and expenses, importing a statement (3.7), owner drawings and payments made straight from a statement line, reconciling an account (3.8), voiding, reminders and emailing credit notes. In Zoho Expense, employee expenses were entered with a receipt, changed and paid by the company, and reports were entered, filled, submitted, approved, rejected, reimbursed, reopened and deleted. By 2027-01-02 followed unmatching several statement lines at once, sales orders (1.9) with the way from the quote and to the invoice, accounts of the chart and exchange rates, and in a test organization also tax rates, fixed assets and their types, advances and trips. Not tried there yet are voiding vendor credits, recalling a report or a trip, managing users, the guided setup with Zoho Expense and the other regions.

If you book with it, check the result in Zoho itself. The program comes without any warranty, see the [license](https://github.com/lkasdorf/zoho-books-terminal/blob/main/LICENSE).

Zoho limits the requests per day depending on the plan, the free one has 1,000. The program stops when fewer than 300 requests are left, so that other programs on the same login keep running.

Structure and reasons are described in [docs/entwurf.md](https://github.com/lkasdorf/zoho-books-terminal/blob/main/docs/entwurf.md) (in German), the changes per version in the [changelog](https://github.com/lkasdorf/zoho-books-terminal/blob/main/CHANGELOG.md).

## Development

```
git clone https://github.com/lkasdorf/zoho-books-terminal.git
cd zoho-books-terminal
python -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest -n auto
.venv/bin/python -m ruff check src tests
```

On Windows the path is `.venv\Scripts\python`.

The tests run against the simulated server only. Connections to other computers are blocked while they run.

## License

[MIT](https://github.com/lkasdorf/zoho-books-terminal/blob/main/LICENSE)
