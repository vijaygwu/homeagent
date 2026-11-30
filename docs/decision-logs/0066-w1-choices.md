# 0066: Choices made while building when it is due

Date: 2026-11-29
Decided by: the implementing agent, inside the room `docs/specs/w1-when-it-is-due.md` leaves. Nothing here was put to the founder item by item. Items 34, 9, 14, 21, 22 and 26 are the ones to look at first: that in the confirmation to pay a vendor's mark stands under the vendor's name where the table has no room for it beside the name, which is where the spec's measure of that table did not hold; that the fourth figure of the Bills page is not drawn for an answer that holds none; that on Work the words and the day of a line may break between them, by a rule the spec's part 16 does not list; what the by-hand form does where the email could not be asked again after its second command brought no answer; that the pane holds no line of the due day where the form closed on an email that names no bill; and that the step of `scripts/check_prod.sh` that takes the agents' app back, which this piece may not change, now also takes this piece's four columns back.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### The questionnaires' readings

1. **The cursor of the order by return-by day is decoded in `server/agents/api.py`.** `encode_due_cursor` and `decode_due_cursor` stand beside `page_due_first`. The time of a cursor is written by `iso_utc` of `server/audit/api.py`, which is not changed, and is read back by a format written once more in this file, `_CURSOR_TIME`: the format of that module is private to it.
2. **The order is written with the database's own `NULLS LAST`**: `return_by ASC NULLS LAST, created_at DESC, id DESC`. It is the order the spec writes as `return_by IS NULL, return_by, created_at DESC, id DESC`.
3. **A cursor of the other order is refused by its number of parts.** A cursor of three parts given to the order by time is refused by `decode_time_cursor`, which was there; one of two parts given to the order by day by `decode_due_cursor`. Both answer 422 at `query.cursor`.

### The bills' readings

4. **The names the list gains**, each at the top of `server/ledger/api.py` and none among the nine an existing test holds: `BILLS_DUE_FIRST`, the statuses under which the list stands by due day; `NEWEST_FIRST_ORDER_SQL` and `DUE_FIRST_ORDER_SQL`, the two orders; `AFTER_DUE_CURSOR_SQL`, the cursor's condition under the order by due day; `DUE_CURSOR_MARK`, `encode_due_cursor` and `decode_due_cursor`. `AFTER_CURSOR_SQL` keeps its text.
5. **The rule's expression is read on the module once for a request** and stands in the statement in up to three places: the column, the order and the cursor's condition. A replacement of `due.bill_due_sql` on the module reaches all three.
6. **Without `on` the summary's statement is the text it was, byte for byte.** The two figures of what is overdue are a second text, `_BILL_SUMMARY_OVERDUE_SQL`, put in the statement's one new place only where a day is asked; the join of the due day is added to the joins only then.
7. **`record_vendor_bill_due_day` reads its bill's association by `association_of_bill`** of `approve_vendor_bill.py`, as `pay_vendor_bill` does. That file is not changed.
8. **A call of the new command whose bill is not found still names its day.** `_a_bill_due_day` gives the kind `bill` and the payload's day, as `_record_vendor_invoice` gives a payload's number for a vendor that is not found: a day is no id and names no row.

### The Bills page

9. **The fourth figure is not drawn where the answer's `overdue` is null.** The page always asks the summary with a day, so the server always sends the figure. An answer that holds none, which is one asked with no day, draws three figures: nothing is made up for a value the server did not send (look rule 13). Where nothing is overdue the server sends a count of zero, and the page writes "0.00" and "0 bills".
10. **The classes the cells are drawn by.** The spec names `span.terms` and `dl.questionnaire-return`. The others are the build's: `day-line` for a day that is a block of its own, `heading-second` for the second line of a heading, `contact-line` for a part of a contact, `form-note` for the form's line, `field-note` for the line beside **Due**, and `due-day-line` for the due day's line in the inbox.
11. **A heading of two lines reads as two words with a space between**: "Invoice date Due" and "Received Return by". The second is a `span` that the style sheet sets on a line of its own, and the space is in the text, so that the heading's name is two words to assistive technology and to a test.
12. **The day a mark is of is read once for a list as it is drawn**, by `today()`, and handed to each row; the confirmation reads it once as it is drawn. A row reads no clock for itself.
13. **`termsInWords` gives null where there are no terms to write**, and "Due on receipt, the default" for a default of no days, which the shipped setting never gives: the spec's table has an assumed day take the words a stored day of that many days has.

### Work

14. **The words and the day of a line may break between them, and neither breaks inside.** The day's cell of Work is 8.5rem wide and keeps its text on one line; "First due Mar 4, 2025" is wider than that. The words and the day are each a `span.nowrap`, and one rule, `.work .day-line`, lets the line break between the two, so that the cell keeps its width (look rule 15). The spec's part 16 lists the rules of the two lists' first cells and none for Work's cell: this rule is the build's.
15. **Which words a row says is read from its kind**: a line of bills says "First due", and any other item with a `due`, which today is the proposal of a questionnaire's draft, "Return by".
16. **The proposals' subquery starts from the questionnaire**: `LenderQuestionnaire` kept by `questionnaires_not_finished()`, joined to the draft that names the proposal. A draft is of one questionnaire and names one proposal, so it holds one row at most.

### The questionnaires' page

17. **The contact's email field is `type="email"`**, as the spec says. A browser then refuses an address of no shape before the form is sent; the server decides in any case.
18. **The page trims the three texts as it trims the lender's name**, and sends a field only where what is left is not empty. The server trims too.
19. **The element stands above the answer sheet with its own padding and under the head with none at its top**, by one rule for `.questionnaire-head + .questionnaire-return`.

### The by-hand form

20. **The line beside Due stays while a day is typed.** It says what an empty field means, and is as true with a day in the field.
21. **Where the second command brought no answer and the email then could not be asked again, the due day is not sent.** Nothing more is sent before the email has been asked again. The due day's line then stands with the words of a refusal, since the day is not on the bill, and "Try again" sends it: a person's own press, under the key the command always has.
22. **Where the form closes after a first command with no answer, or one refused as `key_reuse_mismatch`, on an email that names no bill**, which is one a person set aside in that moment, the pane holds no line of the due day: there is no bill to give a day to.
23. **"Try again" asks no reading again when it is carried out.** A due day changes nothing the inbox shows and nothing that waits.
24. **The two buttons know of each other by two flags the pane holds**: each part tells the pane whether its request is on its way, and is told whether the other's is. Neither part reads the other's state.
25. **The number of days is written with its noun**, "30 days", and "1 day" for a setting of one, which the shipped setting never is.

### The demo, the gates and the hosting procedure

26. **`scripts/check_prod.sh` takes the agents' app back to `0005_close_desk` and forward again, and that step is not among the lines this piece may change.** With this piece that step also takes `0007_questionnaire_return_by` back, which drops the four columns with the values the demo's 62nd step stored, and applies it again, after which they read null. The script's readings of the questionnaires stand before that step and hold. A stack kept with `KEEP=1` shows the demo's third questionnaire with no return-by day and no contact. It is said in the progress file as a finding, and nothing was changed for it.
27. **`scripts/check_return_by.sh` reads the questionnaires the system took in with a return-by day**, and holds them to exactly the one of the step. At the gate's end the company also holds the one a person took in through a browser file, with a day of its own: it is not the system's and is not read.
28. **The command's payload is built by one function, `demo_payload`**, so that a test reads what is stored under the key from the command's own file.
29. **The walk's new line in `docs/hosting/railway.md` names the bill due first**, `INV-vendor-078-00001`, from the world's files: of the demo's bills of that association that wait, the 24 to pay and the one to approve, dated Feb 25, 2025, it has the earliest invoice day. The line is marked as to be checked after the first release that carries it.

### The browser files

30. **The helper writes the number of days out**, `TERMS_DAYS = 30`, and reads no setting of the product, so that a changed setting fails the browser file that holds a page to the helper's days.
31. **A clock is set to noon of a day in Los Angeles, written with that zone's offset**, `-07:00`, which holds from March 9, 2025 on: every day the file sets is after it.
32. **Two bills of one due day are held to no order between them in the browser file.** The world's files do not say which was recorded first to the thousandth of a second; the server's tests hold the order by id.
33. **Seven of the eight photographs are of the whole page**, as the photographs of the Bills page before them are, and `78` is of the window, as the photographs on a telephone are.

### Where the spec's measure did not hold

34. **In the confirmation a vendor's mark stands beside the vendor's name while there is room, and under it where there is none.** The spec says that the confirmation's table "has five or six columns and room for one more", and W1-38 holds it inside its card at 1440px at its widest: two bills paid by bank transfer, seven columns, a field in each row and a vendor's mark beside a name. Built as the spec draws it, that table was 1,183px wide in a card of 1,114px, as the browser measured it: the column **Due** is 125px, and without it the table was 1,058px. Nothing of the new column can be narrower than a day in words. Of the other columns the vendor's, 347px, is the one a mark widened, so one rule, `.confirmation-bills td:first-child`, lets that cell alone break: the mark is a pill that stays whole, the name stays on one line, and where the two do not fit on one line the mark stands under the name, as it does on the list (look rule 15: a mark that a row gains widens nothing). With one bill, or with a narrower last column, the mark stands beside the name as before. The table is then 1,114px in its card. What this gives up is W1-38's "that vendor's mark beside its name" at that widest case, and look rule 15's "beside the name in the confirmation" where there is no room. The ways not taken: a narrower field for a reference, whose least width is an existing rule and would have to fall from 10rem to under 6; smaller gaps between the columns; and leaving the table to scroll in its card, which the criterion refuses. The browser file holds the table to its card and the name and the mark each to one line.
