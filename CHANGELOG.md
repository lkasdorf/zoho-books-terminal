# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2027-01-02

### Added

- Sales orders (1.9): enter, change, copy and delete them, open a draft without an email, void an order, send it by email and get its PDF. Zoho must have sales orders switched on in its settings, which takes the Professional plan or a higher one.
- From quote to sales order: code `A` in list 1.2, or F9, opens the form of the sales order with the lines of the quote. Zoho links the two. It takes only quotes that are marked as accepted.
- From sales order to invoice: code `R` in list 1.9, or F9, opens the invoice form with what is still open on the order. An order can be invoiced in parts. The view of an invoice names its order. The preview for voiding such an invoice says that Zoho keeps counting it on the order until it is deleted.
- Chart of accounts (4.2): accounts can be entered, edited, copied and deleted, and F9 makes them inactive or activates them again. The preview says what Zoho does not allow for accounts with transactions and for those it has created itself.
- Currencies (4.5): the view of a currency lists its exchange rates. F6 enters a new one, F9 changes or deletes one. The preview warns if a rate is more than 10 % off the one before it.
- Settings (8.8): the word that confirms bookings can be chosen for each company, for example `GO`. Without a choice it is the short word of the company, as before. `DELETE`, `DUPLICATE` and `SEND` are still added, and `zoho-terminal release` still asks for the short word. If you choose a word of your own, the preview names the company in front of it.
- The header of the main menu shows the version of the program and the Zoho user the login belongs to, as far as the window has room.
- A website in English and German: <https://lkasdorf.github.io/zoho-books-terminal/>. It is built from `site/` with every change to `main`.
- Tax rates (4.4): enter, change, copy and delete them. A change also asks whether drafts and recurring documents take over the new rate. If the rate is on a document, Zoho creates a new one in its place, and the result says so. Tax groups are still edited in Zoho itself.
- Fixed assets (4.3): enter, change, copy and delete them, start their depreciation, sell them with an invoice, write them off, cancel them and make a cancelled one a draft again. Zoho has fixed assets from the Premium plan on. The preview names what Zoho books or deletes by itself. The form includes the custom fields of the company.
- Asset types (4.6): a new list, with entering, changing, copying and deleting.
- The view of an asset shows its history and the future depreciation by year.
- Advances in Zoho Expense (7.5): enter, change, copy, delete, submit, recall, approve and reject them, and record that an advance has been returned. Zoho only knows the return of the whole advance.
- Code `V` applies advances to an expense report that is not submitted, from the list of reports as well as from that of advances. F9 removes them again. Zoho does not document how an advance gets into a report, so the request is the one of Zoho's own web page.
- Trips in Zoho Expense (7.6): enter, change, copy and delete them with their flights, hotels, cars, trains, buses and ferries, submit, recall, approve, reject, close, open again and cancel them, and enter an advance for a trip. The view of a trip and the preview for cancelling it name the number of advances that have not been returned. Cancelling a trip leaves them as they are, and the preview says so. The view of a cancelled trip lists its parts as “Cancelled parts”, and a copy takes them over. Zoho does not document submitting, recalling and opening again, nor the parts of a new trip. These requests are also those of its web page.

### Changed

- If a line taken over from the last invoice or bill still lacks its price, F2 moves to this line and says that Enter opens it and F8 removes it.
- In Windows Terminal the footer names Ctrl+W instead of F11 for all fields and the technical view, because F11 switches the window to full screen there.
- An edit that changes nothing is no longer booked. The form says so instead of opening the preview.
- The preview of a new document without terms says that Zoho puts in its default terms, if there are any.
- When several statement lines are unmatched at once, the table says `delete` or `keep` for each booking. Before, the result still read “will be deleted”.
- The list and the view of the chart of accounts show the type of an account in words instead of Zoho's own names such as `other_current_asset`.
- The guided setup asks for the short word of a company and for the word that confirms bookings separately. Enter takes the short word for both.
- A new document no longer takes over a tax rate that is inactive in Zoho, for example from a copy. The form says so and F4 shows the active ones.
- An expense report with an advance applied can now be reimbursed here. The amount is the rest that Zoho names. Before, the program left such reports to Zoho.
- The preview of deciding on your own expense report, advance or trip now says that Zoho allowed it for an administrator. Before, it said that this is not documented.
- The second view of the main menu, the one with large figures, needs a window of 81 rows instead of 79, because the menu has two more entries. In a lower window the first view appears.

### Fixed

- If Zoho fetches the exchange rates of a company by itself, its list of currencies names them as 0. The list (4.5) and all forms now show and take the rate of today. Rates of your own are refused in this case, because Zoho would take them but not show them.
- Asset types (4.6): the form and the view left out frequency, useful life and calculation, and a new asset did not take them over from its type. Zoho's list does not name them, so the program now asks for each type as Zoho's web page does. If Zoho does not name them there either, the result says that they were not checked.
- Assets and asset types whose useful life counts in days in Zoho, or that are not depreciated at all, are no longer edited or copied here, because the forms only know months. Before, 730 days were shown as 730 months.
- The result of a new asset type names its Zoho ID.
- An advance (7.5) that is applied to a report counted as still open, because Zoho calls it “reported” and not “applied” as documented. F9 in the list now offers “Remove from report” for it.
- “Remove advance” was missing under F9 in the list of expense reports (7.2), because Zoho does not name the advances there.
- The amount before advances is now called “Reimbursable” and no longer “To reimburse” in expense reports (7.2), and the preview of submitting one names the applied advance.
- An expense report (7.2) that is reimbursed no longer shows the amount as “Still to reimburse”.
- If an advance is larger than its expense report (7.2), the report now shows under “To be paid back” what the person owes, where it showed a negative amount to reimburse.
- The filter “Not applied” in the list of advances (7.5) stayed empty. An advance that was returned no longer says that it waits for a report, and the preview of a return calls its day “Returned on”.
- A new advance (7.5) without an account was reported as different, because Zoho puts in an account by itself. The preview now says so.
- Advances (7.5) of a company without approvals could not be changed or deleted, because Zoho approves them at once. Now they can be, as long as they are in no report.
- The view of a sold asset called the sale “Sales”. The amount next to its invoice is now headed “Asset value”, because Zoho names the book value there and not the amount of the invoice.
- The account transactions (6.5) show the type of a booking in words, as the other lists do, instead of Zoho's own names such as `vendor_payment`.
- Editing a document with a tax rate that was changed in Zoho since: Zoho no longer lists the old rate, so the preview calculated without tax. It now takes the percentage from the document.
- Tax rates with decimals were shown rounded in the choices, 7.5 % as 8 %. They now appear as they are in Zoho. The program always calculated with the exact rate.
- A document with a tax rate that is inactive in Zoho keeps its percentage when you open it here. Before, the preview calculated its total without tax.
- Check connection (8.4) named the first company of the login instead of the open one if the login belongs to several. Reading and booking always used the open company. If the login does not belong to the open company, 8.4 now says so. The `8.4` no longer stays in the input field.
- The preview for taking back a statement left the description of the lines empty.
- Enter in the reports did not open the account transactions of accounts without an account number. Now it does, and on any other line it says that there are none.
- The cash flow chart in the main menu says if it is older than the last booking. F5 reloads it, as before.
- The longest field names in forms were cut off or stood right against the value, for example “Depreciation account”.
- The view of an asset showed only what the list already says. It now has everything Zoho keeps about it.
- If Zoho reports a success but names errors beside it, the result is now “unclear” and shows them.

## [0.12.0] - 2027-01-01

### Added

- Letters for dates as in QuickBooks: `m` and `h` for the first and the last day of the month, `y` and `r` for those of the year. In the German interface they are `m` and `e`, `j` and `r`.
- `+` and `-` in a date field move the day that stands there by one. `+7` and `-3` still count from today, and in an empty field `+` alone is tomorrow and `-` alone is yesterday.
- Booking log (8.3): F10 or Ctrl+C copies the steps of a booking to the clipboard, or only the part marked with the mouse.
- Several statement lines at once: mark bookings with `X` in 3.2, and F9 unmatches them with one preview and one confirmation. The same works for excluding lines and opening them again in 3.6. Each one is sent and read back on its own, and the first that does not go through cleanly stops the rest.
- Trial balance (6.3): F6 also shows the active accounts without a balance, which Zoho leaves out, and F6 again hides them. The export contains what is on the screen.
- Invoices (1.1): F9 makes a voided invoice a draft again. Together with "Void" this takes back an invoice that was marked as sent by mistake.
- The preview asks back if you mark an invoice or a quote as sent, or send a document by email, that is dated in the future.

### Changed

- **`h` and `y` name other days in the English interface:** `h` was today and is now the last day of the month, `y` was yesterday and is now January 1. Use `t` for today and `-1` for yesterday. In the German interface `h` stays today and `g` yesterday, and `y` is no longer accepted there.
- A receipt chosen in a form is attached right after the booking and needs no second preview and confirmation. The preview of the booking names the file, and the result shows both steps.
- Employee expenses (7.1): the list also shows the text of an expense and has more room for the name of its report. The view of a report shows reference and text of its expenses.
- F11 in a preview also shows what a request carries in its address.
- A mail only asks about receipts to send along if the invoice, quote or order has any. Before, a "yes" without receipts stopped at the preview.
- Lists: after a booking the bar goes to the record that was booked, and F5 keeps it on the same record. Before, it stayed in its place and could stand on another record.
- Lists: F9 takes the row marked with `X`, and only without a mark the one under the bar. Before, it always took the row under the bar, which moves on when you mark one.
- The preview for voiding an invoice with hours, or a bill with a purchase order, now says what Zoho does: the hours stay invoiced and the order stays billed. Before, it only said that this is not documented.
- The preview for deleting a bill with a purchase order says that Zoho lists the order as open again as soon as no bill for it is left.
- Reports of Zoho Expense (7.2): if Zoho gives a report a name of its own, the result now says that and why. Before, it only said that the name differs.
- Reports of Zoho Expense (7.2): the previews for rejecting an approved report and for approving a rejected one no longer say that Zoho may refuse. Zoho accepts both.
- Payment reminder (code `9`) on a draft invoice now says what to do first: send it or mark it as sent.

### Fixed

- Reconcile (3.8): if all bookings of an account are dated in the future, the program no longer says that it is reconciled up to today, but names the day from which it can be reconciled.
- Items (5.2) can be changed and copied again. Zoho names a group for every item, and the program took each of them for a variant of an item group.
- Projects (5.1): a new task stopped at the preview with "answer without 'tasks'". The program now looks for a task of the same name in the project itself.
- A new project (5.1) had nobody working on it in Zoho, so Zoho refused hours on it ("This staff is not associated with this project"). The chosen person is now put on the project.
- Projects (5.1): changing a project that nobody works on stopped with "Project does not exist".
- Trial balance (6.3): the last line said "Total Total".
- Reports of Zoho Expense (7.2): "Undo the reimbursement" now asks for the reason. Zoho insists on one and refused without it. The program sends it the way Zoho's own web page does.
- Reports of Zoho Expense (7.2): the reason for rejecting a report did not reach Zoho. Zoho rejected the report and showed an empty reason.
- Reports of Zoho Expense (7.2): Zoho refused to take expenses out of a report ("Invalid value passed for expense_ids"). The program now sends the numbers the way Zoho's own web page does, also when it puts expenses into a report.

## [0.11.0] - 2026-12-31

### Added

- Import a statement (3.7, or F9 on a bank account): reads the CSV file of the bank, finds its columns, dates and amounts, marks only the lines that Zoho does not have yet, and sends them with one preview. Afterwards the program checks that all have arrived. The last import of an account can be taken back.
- Reconcile an account (3.8, or F9 on a bank account): compares the bookings with the closing balance of the bank statement, period by period, suggests the bookings that lead to it, and warns about statement lines and bookings that are still open. The last reconciliation can be taken back.
- Reports of Zoho Expense (7.2) can be approved and rejected with F9. The preview lists the expenses, names those without a receipt and says when Zoho is waiting for somebody else. Rejecting asks for the reason.
- Code `E` or F9 reimburses an approved report: with the day, the account the money came from, a reference and a note. The preview points out if the same amount has already left this account. F9 on a reimbursed report undoes it.
- Settings (8.8): the folder in which the list of files starts when you attach a receipt, for all companies or for each one, the folder for exports, the language and the view of the main menu. Folders are chosen from a list or typed, and nobody has to edit `config.toml` for them.
- F7 in the list of reports also shows those that wait for your approval, and the view of a report names its reimbursement.
- The demo has a report that waits for approval and an approved one that is not reimbursed yet.

### Changed

- The main menu needs three rows more for the new entries: the work beside it shows from about 180 by 47 characters, the second view from about 200 by 79.

## [0.10.0] - 2026-12-31

### Added

- Purchase orders (2.6) can be entered, edited, copied and deleted, with delivery date, items, tax, note, terms and receipts. A new one is created as a draft. A chosen item brings its purchase price and purchase account if Zoho names them, never its selling price.
- Purchase orders by email to the vendor, with code `7` or F9: recipients, copy, subject and attachments as for invoices. The PDF can be saved too.
- From purchase order to bill, with code `R` or F9: opens the bill form with everything that is still open on the order. A part of it can be billed, the rest stays open and is offered the next time. Before sending, the program checks that the order is unchanged, and afterwards that Zoho has linked it with the bill.
- F9 opens the draft of a purchase order without an email, marks an open one as billed or cancels it. Zoho cannot reopen a cancelled order, and the preview says so.
- The view of a bill names the purchase orders behind it. Before such a bill is deleted or voided, the preview points out that Zoho does not document whether the order is open again afterwards.
- The demo has purchase orders in every status.
- Projects (5.1) can be entered, edited, copied, deleted and made inactive: with customer, budget and tasks, billed at a fixed price or at an hourly rate for the project, per task or per person. The form only asks for the prices that belong to the way of billing.
- F6 in an open project adds a task, F9 changes or deletes one. F9 “People and rates” sets who works on a project and at which rate.
- Items (5.2) can be entered, edited, copied, deleted and made inactive, for sale, for purchase or for both.
- The view of a project shows its billing, its budget, open and invoiced hours, its tasks and the people on it, the view of an item its prices and accounts.
- Invoice hours (5.5): turns the open hours of a customer into the lines of an invoice, for the days you choose and with one line per task, person, project or entry. The price is the rate that the project has in Zoho, everything else comes from the customer's last invoice. F9 on a customer (1.6) or a project (5.1) opens the same.
- Before an invoice with hours is sent, the program checks that none of them has been changed or invoiced in the meantime, and afterwards that Zoho lists each one as invoiced.
- The projects of the demo have rates, a budget and people, and there is an item that is both bought and sold.

### Changed

- The list of purchase orders (2.6) has the delivery date and filters by status. Cancelled orders do not count in the totals.
- The list of projects names the way of billing in words.
- Before an invoice with hours is voided or deleted, the preview points out that Zoho does not document whether they are open again afterwards.
- The second view of the main menu needs one row more for the new entry, about 200 by 76 characters.

## [0.9.0] - 2026-12-31

### Added

- Employee expenses (7.1) have the field “Reimbursable”, which starts with “yes”. With “no”, the field “Paid through” appears and asks for the account of the company that paid. Both can be changed until the report is submitted.
- F6 in an open report of Zoho Expense enters a new expense that goes straight into it. F9 offers the same.
- The view of an employee expense names the account it was paid through, and a report shows which of its expenses are reimbursable.
- F4 in the field “Receipt” and wherever the program asks for a file shows the folders and files of the computer, the newest file first. It starts in the folder the last receipt came from, at first in the downloads. In WSL these are the downloads of Windows.
- F10 in a form and in the same question takes the receipt from the clipboard: a screenshot, which is saved as a PNG file in the export folder, or a file copied in the Explorer. This works on Windows, in WSL and on Linux with `wl-clipboard` or `xclip`.
- Invoices, expenses and employee expenses have the field “Receipt” that bills already had. The file is attached after the booking in a second step. This includes expenses booked from a bank statement line.
- The main menu fills a large window. Its groups have frames, and beside them stands what is waiting: overdue invoices and bills, bills due within 14 days, open statement lines and missing receipts, with number, sum per currency and oldest date. Below are the due dates, the open statement lines and a larger cash flow chart. A click on a line opens the list with its rows. The window needs about 180 by 44 characters, in a smaller one the menu stays as it was.
- F4 in the main menu, or menu entry 8.7, switches to a second view with the menu in one narrow column, the same figures in large digits and up to three lists. It needs a window of about 200 by 75 characters. The choice is saved (`ansicht` in `config.toml`).
- After a booking the figures in the main menu are loaded again.

### Changed

- Whether prices include tax no longer has to be entered if all lines have a tax of 0 %, such as "Zero Rate". Both answers come to the same amounts there.
- In a large window, opening a company costs a few more Zoho requests, 8 with the books of the demo.

## [0.8.0] - 2026-12-31

### Added

- Reports of Zoho Expense (7.2) can be entered, edited and deleted. A new one starts with your expenses from its days that are in no report yet.
- Code `B` in the list of employee expenses (7.1) puts all marked expenses into one report, or into a new one, with a single booking. F9 on a report adds expenses and takes them out again.
- F9 “Submit” hands a report in, with approver and copy, and the preview names what Zoho finds against the policy of the company. “Recall” brings a submitted report back.
- F7 in the list of reports also shows those that were recalled.
- Timesheet (5.4): a week as a grid with a row for each project and task and a column for each day, like the weekly log of Zoho Books. Hours are typed straight into the day, each with a note. F2 shows all new, changed and deleted entries of the week in one preview and books them with one confirmation. Each entry is sent, logged and read back on its own, and the first one that is not booked as planned stops the rest. Invoiced hours are locked.
- `5.4 25.12.` in the menu opens the timesheet of the week with that day.
- The demo has a second project, tasks and the hours of five weeks.

### Changed

- An employee expense can also be entered into a report that was recalled or rejected, not only into a draft.
- Menu group 5 is now called "Time and master data".

### Fixed

- The first expense in a new report could not have a Control Number, because the program looked for the field only in that report. It now also looks at the latest expenses.

## [0.7.2] - 2026-12-31

### Fixed

- After a line of a bill, an invoice or a journal was entered or changed, the table of the lines could show its columns cut off, for example `170,0` for `170,000.00`. Only the display was wrong, the preview and the booking had the full values.

## [0.7.1] - 2026-12-30

### Changed

- For other money in, the choice of the account follows the type: income accounts for interest and other income, equity for an owner contribution, expense accounts for the refund of an expense. A deposit still offers every account, and any other account can still be typed.
- F7 in the list of bank transactions (3.2) no longer offers the statuses uncategorized and excluded. Zoho shows these lines only for one account at a time, and list 3.6 has them for all accounts.

### Fixed

- Taking a statement line back out of an expense, a payment or a refund (3.2, F9) failed with "The transaction ID provided is invalid" (code 1045) or "Transaction does not exist" (code 1002), and so did opening such a refund there. Zoho does not know these bookings among those of the bank, the program now goes by the row of the list.
- Excluded statement lines were missing in 3.6 after F7 with status Excluded, so they could not be opened again there. Zoho gives them another status than the one it is asked for.
- If Zoho refuses a search with F7, the list no longer keeps the rows of the search before under the new heading.
- The address of a contact no longer shows the internal number that Zoho keeps for it.
- After matching a statement line the program could report a difference although all was well, because the lists of Zoho were a moment behind. It now reads them again, up to twice within six seconds, before it says so.
- Zoho refused to change the amount of a payment received ("The amount entered for individual invoice(s) exceeds the total payment the customer has made", code 24015). The program now names the entry behind each invoice, as it already did for the bills of a payment made.
- A line of a vendor credit without a text is now pointed out before the preview. Zoho refuses such a line ("Item name or description is mandatory", code 12020).

## [0.7.0] - 2026-12-30

### Added

- Recurring invoices, bills and expenses can be entered, edited, copied and deleted in lists 1.5, 2.7 and 2.8. The preview says in words how often they come back, and names what Zoho will do by itself from then on.
- F9 stops a recurring invoice, bill or expense and resumes it.
- These three lists show how many days, weeks, months or years lie between two dates, the end and the currency. F7 selects the active, stopped or expired ones, and the view of a record shows more fields.

### Changed

- In German, the status of a stopped one now reads "angehalten" instead of "gestoppt".

## [0.6.0] - 2026-12-30

### Added

- Credits can be refunded, with code E in lists 1.4 and 2.5 or with F9: what is left of a credit note is paid out to the customer, what is left of a vendor credit comes in from the vendor, in full or in part. The program compares afterwards the refund and what is left of the credit. F9 also edits and deletes a refund.
- The view of a credit lists its refunds.
- The account overview (1.7 and 2.11) shows each refund of a credit with its date and names their sum. So far they were part of the line without a date.

### Changed

- Deleting or voiding a credit warns if money of it is already refunded.
- For an open credit among the suggestions for a statement line (3.6), the program names the list in which its refund is entered.
- For the refund of a credit in the list of bank transactions (3.2), the program names the list in which it can be edited.
- F9 on a credit offers to undo applied credit only if it is applied to something.
- The README and the page on PyPI say in the first lines what the program does, and PyPI finds it under more keywords, such as invoicing, bookkeeping and CLI.

## [0.5.0] - 2026-12-30

### Added

- Payments received and payments made can be edited, with code 2 in lists 1.3 and 2.3 or with F9: amount, date, account, reference and the invoices or bills they settle. The preview shows the amount before next to each document and names those that are open again afterwards. Contact and currency stay.
- Transfers can be edited and deleted in list 3.2, and so can payments of a credit card, owner drawings and other money in, such as interest. If a statement line is behind the booking, it has to be taken out with F9 before deleting.
- Employee expenses in Zoho Expense can be edited until their report is submitted, with code 2 in list 7.1 or with F9.
- Owner drawings and other money in can be copied in list 3.2, not only transfers.

### Changed

- For an expense, a payment or a journal in the list of bank transactions (3.2), the program names the list in which it can be edited or deleted.
- The view of a transfer shows both accounts and the exchange rate.
- If Zoho does not say when a record was last changed, the program compares its fields before it edits or deletes it.
- Deleting a payment warns if a statement line is behind it.

### Fixed

- A copied payment received keeps its account.

## [0.4.0] - 2026-12-30

### Added

- Bank matching (list 3.6): the statement lines of all bank accounts that nobody has booked yet. Enter or code Z shows the bookings Zoho suggests for a line and matches one or several of them, F8 shows all bookings of the account.
- A statement line can become a new booking with F6: an expense, a payment made, a payment received, a transfer, an owner drawing or other money in, such as interest. Account, date, amount and reference come from the line. An open invoice or bill among the suggestions opens its payment form filled in.
- F9 excludes a statement line and opens it again. In list 3.2, F9 takes a line back out of its booking.
- In the list of bank accounts (3.1), F9 shows the open statement lines of the account.
- The demo has statement lines to try all of this.

### Changed

- The list of bank transactions (3.2) names the kind of a booking in words, for example "Transfer" instead of `transfer_fund`.
- In the form of a line item, the cursor starts in the first field if that is the one still missing.
- In the demo, list 3.2 shows all movements of the bank accounts, not only transfers.

### Fixed

- The statement of an account (3.5) now counts the statement lines of the period that are not booked yet. Zoho leaves them out of the list the program had asked for, so the warning could stay away.

## [0.3.0] - 2026-12-30

### Added

- Quotes can be entered, edited, copied and deleted (list 1.2). They are created as drafts, and Zoho assigns the number unless you enter one.
- Quotes can be sent by email, with code 7 in list 1.2 or with F9. It works like sending an invoice, with a preview of the whole email and the words `MUSTER SEND`. Sending marks a draft as sent.
- A quote can be converted to an invoice, with code R in list 1.2 or with F9. Lines, prices, currency and subject come from the quote, note, terms and template from the customer's last invoice. The preview warns if the quote is not accepted or if the lines differ from it. Afterwards the program checks that Zoho lists the quote as invoiced.
- The view of a quote shows net, tax, exchange rate, subject, note and whether it was sent by email.
- Credit notes for customers (list 1.4) and vendor credits (list 2.5) can be entered, edited, copied, deleted and voided. A credit note is created as a draft and counts only once it is opened, a vendor credit is booked at once.
- Credits can be applied to open invoices or bills, with code V in lists 1.4 and 2.5 or with F9, to several at once and with part of the amount. The program compares afterwards what is left of the credit. F9 also undoes this.
- F9 on an invoice or a bill enters a credit for it, with its lines, prices and exchange rate. If the document is still open, applying the credit follows as a second step with its own preview.
- Credit notes can be sent by email, with code 7 in list 1.4 or with F9. The program finds the email afterwards in the list that Zoho keeps.
- The lists of credit notes and vendor credits can be filtered by status and period. The view of a credit shows what it was applied to.
- Journals show their lines as T accounts, debit on the left and credit on the right: while you enter one, in the preview and in the view of a booked journal.

### Changed

- The preview for deleting an invoice or a bill says if something is already paid or applied. Zoho refuses to delete it until its payments are deleted and its credits are undone.
- Forms with line items now say at the bottom that Tab goes to the lines and Enter opens one for editing.
- In invoices and credit notes for customers, F4 on the account shows the income accounts first. The other accounts follow below.
- After the first of two steps, such as a credit that is then set off against its invoice, the result says that the second step is still open, and the key line shows "F12 Continue" in place of "F12 Back".
- The README installs the program from [PyPI](https://pypi.org/project/zoho-terminal/).

### Removed

- The vendor form no longer has fields for bank details. Zoho refused every attempt, because its interface only takes accounts to collect money from through a payment service. Enter them in Zoho itself, the view of the vendor shows them.

### Fixed

- The marked row of a table is now bright only while the table has the keyboard. Before, a line item looked the same whether Enter would open it or not, and Tab seemed not to reach it.
- The message about a wrong entry in a form now goes away once the field is emptied or set back. Before, it stayed although nothing was wrong any more.
- In the text of a mail, words that stand side by side no longer stick together, as in "Quote NoAN-1".
- An invoice with a number of your own is now announced to Zoho as such. According to Zoho's documentation it was refused before if Zoho numbers the invoices automatically.
- "Save PDF" in the F9 menu appeared in German when the program was set to English.
- In the demo, an invoice without an account on its lines no longer breaks the bank accounts and transfers.
- Editing an invoice with a discount, shipping charge or adjustment showed a total without them in the preview. Now the preview names them, shows the sum of the lines and says that Zoho works out the total.

## [0.2.0] - 2026-12-30

### Added

- `zoho-terminal setup` without a file guides you through your own Zoho login: region, Self Client, code, company and the release for reading. The login is then kept in the password store of the computer, Proton Pass is no longer required.
- Books from all Zoho regions can be opened, not only from `zoho.com` (`region` in the settings file).
- The program is under the MIT license.
- `zoho-terminal setup <file>` takes companies from a file. The template is `firmen.beispiel.toml`.
- Every company can have a logo (`logo` in the settings file). It appears at the start and in the main menu if the window is large enough.
- The vendor form has fields for TIN, VRN, payment terms and bank details. TIN and VRN go to the custom fields of the same name in Zoho. The bank details are booked after the vendor as a second step, with their own preview and confirmation.
- The customer form has fields for TIN and VRN too.
- The customer and vendor forms have a field for the custom field “Tax Number”, in free form for tax numbers from abroad.
- A new bill takes accounts, texts, quantities, tax and currency from the vendor's last bill. The prices stay empty.
- For bills, the due date comes from the vendor's payment terms and moves along with the date.
- The bill form has a field for the receipt. It is attached after the bill as a second step, with its own preview and confirmation.
- The main menu shows the cash flow of the last 12 months as a chart if the window is large enough. F5 reloads it.
- Payments received and payments made show the currency in the list.
- List 2.9 Money out shows expenses and payments made together, by date. Show, edit, delete, receipts, search, period and export work there as in the single lists.
- List 3.4 Due dates shows all open bills and invoices by due date, with totals per currency for overdue, the next 7 days and later. F9 enters the payment right away.
- List 2.10 Missing receipts shows all expenses and bills without a receipt, at first those of the last 12 months. F10 or code 8 attaches the receipt right away, then the row disappears.
- Report 6.8 P&L by month shows profit and loss with one column per month and the total, at first the last 12 months. Left and Right page through them if not all months fit into the window. The sum of the months is compared with the report for the whole period.
- The statement (3.5, or Enter in the list of bank accounts) shows all movements of a bank account with opening balance, running balance and closing balance, in the currency of the account. Enter opens the booking. The opening balance is compared with the balance sheet of the day before.
- The account overview (1.7 for customers, 2.11 for vendors, or code 6 in the lists of customers and vendors) shows invoices, credits and payments of a contact with running balance, open amounts and due dates. Expenses paid directly stand in a column of their own. The balance is compared with the open amount in Zoho. Write-offs for customers are listed one by one with their date, and whatever Zoho does not name stands in a line of its own.
- All lists and reports can be sorted by any column, with the key S or a click on the heading. Choosing the same column again reverses the order. Totals keep their place, and in reports with sections the accounts are sorted within their section.
- Report 1.8 Payment behaviour shows for each customer how many days they take to pay on average, how far that is past the due date, which share is on time and what is open and overdue. Enter shows the single invoices of the customer.
- Invoices can be sent by email, with code 7 in list 1.1 or with F9. Recipients, copy, subject and the attached receipts can be chosen, the text comes from the template in Zoho. A preview of the whole email comes before sending, and the confirmation has words of its own (`MUSTER SEND`). The view of an invoice shows whether it was sent by email.
- Payment reminders can be sent by email, with code 9 in lists 3.4 and 1.1 or with F9. The preview shows the whole email, the open amount and the reminders so far, and warns if the last one is less than a week old or Zoho is going to remind by itself. List 3.4 and the view of an invoice name the day of the last reminder.
- A new invoice takes items, currency, subject, note, terms, PDF template and unchanged custom fields from the customer's last invoice. Prices stay empty. The preview names what was not taken over and what may still need a change.
- For invoices, the due date comes from the payment terms and moves along with the date.
- Journals can be entered for the next month, with code N in list 4.1 or with F9. Several are handled one after the other, each with its own preview. The date and the month in the texts move along, the amounts stay and can be changed. The preview names what is still as in the old journal.
- The preview of a journal shows tags and contact of the lines if there are any.
- The invoice form has fields for the project per line and for the terms.
- F4 opens a field with several lines for note, terms and line texts.
- The interface is available in English and German. F2 in the company selection or in the main menu and menu entry 8.6 switch between them, and the choice is saved. Amounts, dates, confirmation words and CSV files follow the language.
- `setup`, `release` and the levels `locked`, `read` and `write` work next to the German commands.
- Dates also accept `y` and `yesterday` for yesterday and `today` for today.
- Users can be activated and deactivated in list 5.3 with F9, with preview and confirmation. The user with whom the program itself works cannot be deactivated.
- The list of users can be filtered by status.
- Customers and vendors show their custom fields, vendors also the bank details.
- The place of the token cache can be set (`[token]`, `cache`), so that other programs with the same Zoho login can share the token.

### Changed

- The README installs a fixed version instead of the current state of the repository.
- README and changelog are in English. The German manual is [README.de.md](README.de.md).
- The preview shows long texts in full over several lines, the list of items shortens them. The price stays visible that way.
- The program starts in English as long as nobody has chosen German.
- For payments made, the paid documents are now called “bills” instead of “invoices”.
- Companies are in the local settings file and no longer in the code. Every computer therefore needs `zoho-terminal setup` once, and only then can a company be released.
- Unless set otherwise, the token cache is now in the folder `zoho-terminal`.
- The demo with `--demo` shows invented companies.
- The main menu appears at once. Login and connection to Zoho follow in the background, and the line at the bottom shows the state. If the connection fails, F5 tries again.
- During the company selection the program already loads connection and cash flow chart of all released companies. If you start with a company (`zoho-terminal muster`), it loads only that one.
- The login is read with one call of `pass-cli` instead of three.
- The cash flow chart asks for four months at the same time and is there sooner.

### Fixed

- Sales by customer (6.6) showed amounts in the currency of the books, but wrote the customer's currency next to them. Now the right currency is shown, and there is a total at the end.
- Voided invoices counted as open in the lists because Zoho still names their full amount as open. Now the column “Open” shows 0.00 for them, also in the single view and in the export, and they are left out of the totals “Total” and “Open”. The same applies to voided bills and credits.
- Changing the date and pressing F2 right away kept the old due date. Now it moves along in that case too.
- On a busy computer the program could crash when opening a form.
- The trial balance only showed the movements since the start of the year instead of the balances. Now it shows the balances on the day, and the program compares them with the balance sheet first.
- On Windows computers with few processor cores, requests to Zoho got stuck.
- The hint about the release is only shown if a company is locked.
- Under WSL the program shows all colours in Windows Terminal instead of only 256.
- Under WSL, receipts can also be attached with a Windows path such as `C:\Receipts\a.pdf`.

### Security

- If a released company points to other books or another login after `setup`, it is locked again.
- Short word and organization ID must not occur twice, so that a confirmation never ends up in the wrong books.

## 0.1.0 - 2026-12-28

### Added

- Terminal interface for Zoho Books and Zoho Expense on Windows and Linux, with menu numbers, function keys and option codes in front of the rows.
- Lists and records for sales, purchases, bank, accounting, master data and Expense, with filter, sorting and a search across all areas.
- Entering, editing and deleting invoices, bills, expenses, journals, customers and vendors. Entering payments, transfers and employee expenses.
- Viewing, saving and attaching receipts.
- Reports: profit and loss, balance sheet, trial balance, cash flow statement, account transactions, sales by customer, tax summary.
- Export to Excel and CSV.
- Demo with invented data: `zoho-terminal --demo`.

### Security

- Every company is locked on every computer at first and is released by hand: `zoho-terminal release`.
- Start in read mode. Every booking is preceded by a preview, a search for duplicates and a typed confirmation. It is sent exactly once, then read back, and everything is logged.
- Logins come from Proton Pass only and are never stored.

[Unreleased]: https://github.com/lkasdorf/zoho-books-terminal/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.12.0...v1.0.0
[0.12.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.7.2...v0.8.0
[0.7.2]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.7.1...v0.7.2
[0.7.1]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/lkasdorf/zoho-books-terminal/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/lkasdorf/zoho-books-terminal/releases/tag/v0.2.0
