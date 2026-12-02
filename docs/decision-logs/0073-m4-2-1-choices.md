# 0073: Choices made while building owners' emails, answered by hand

Date: 2026-12-01
Decided by: the implementing agent, inside the room `docs/specs/m4-2-1-owner-emails.md` leaves. Nothing here was put to the founder item by item.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires. What is no choice, a stop, a line of an existing test, a break and a deviation, is said in the progress file, `docs/progress/m4-2-1-owner-emails.md`.

### The tables and the migration

1. **The digest's rule is one check, the equality.** `owner_reply_letter_sha256_check` is `letter_sha256 = encode(sha256(convert_to(letter, 'UTF8')), 'hex')`, as the spec writes it. `encode(..., 'hex')` gives 64 hexadecimal characters in lower case, so the equality holds the form too and no second check states it.
2. **The lengths of an email are this app's own constants**, in `server/correspondence/models.py`, and a test holds them to those of an invoice email in `server/agents/models.py`. The spec says "the same lengths"; the app does not import them, so that a later change to an invoice email's lengths fails a test and is not taken over unseen.
3. **The checks written in SQL are named as the inbox's are**, the table, the rule and `_check`: `owner_email_handling_reply_of_kind_check`, `_reason_of_kind_check` and `_note_check`, the four lengths of an email, `owner_email_received_by_id_check`, `owner_reply_letter_check` and `owner_reply_letter_sha256_check`. The kind's and the reason's lists and `received_by_type` are Django's own constraints, as the inbox's are.
4. **The migration depends on the latest migration of `accounts` and of `tenancy`** as the tree has them, `0004_inspection_agent_name` and `0002_unit_association_key`, and on no other app: its tables name a company, a staff member, an association and a unit.
5. **`reply` of a handling is `PROTECT`**, as its `email` is. The spec gives the column no rule for a delete; no row of the three tables is ever deleted.

### Who sent it, and the sheet

6. **`senders_of` is keyed by the sender's line as it was written**, and sends its two statements whenever it is given a line, also where no person has any of the addresses, so that the number of statements a page sends does not depend on who wrote. For no line it sends none.
7. **The people of an address stand by their names and then by their ids, and the homes by the association's name, the label and then the id**, in both functions, so that the two give one answer for one address.
8. **A `Sender` gives its home by id**, `home(unit_id)`, which the command, the home sheet's reading and the letter's reading ask, so that "among the homes of the sender" is written once.
9. **The sheet asks `unit_activity` for 20 items at a time**, `ACTIVITY_PAGE` of `server/correspondence/sheet.py`. The spec leaves the size open; the portal's own page is 50 at most. A test writes more items than a page holds.
10. **A value that is no amount and no day is the word "none"**, `NONE` of the sheet's module, for both figures of a kind that has no item, as the spec's table has it.

### The commands and what stops a reply

11. **A part's `point` and a reply's `unit_id` may be left out of a payload**, and are then null; `sources` and `letter_sha256` must be given. The spec writes "or null" for the first two.
12. **The limits of a figure source are written in this command's module**, 100 characters for a name and 200 for a value, and a test holds the two classes to the lender's two. A section's number has the documents' own limit, imported from `server/documents/models.py`.
13. **`reply_draft` gives a `Refusal` with a code and a detail, and the detail of a bare code is the code**, by `error_text` of the action layer, so that the letter's reading answers what a call of the command ends with, to the letter.
14. **The stored parts hold an answer as the payload held it**: white space removed at its two ends, and a line end inside it as it was sent. The letter holds the plain line ends. So a stored part says what was sent and the letter what was made, and `verify_owner_emails` can make the letter again from the parts.
15. **`reply_draft` reads the date before it asks the sheet, and reads it once whether or not a figure is cited**: a reply's `as_of` is stored for every reply.
16. **A reply with a home and no figure is carried out**, with the home stored, where the home is the association's and the sender's. The spec's refusals name a home only to refuse it.

### The readings

17. **The list's status is read from the handlings of the page's emails with one statement**, and the page of any size sends four of its own: the page, its handlings, the people and the homes. The page's statement leaves an email's text in the database: a row sends none, so none is read.
18. **A section source of a reply's parts is sent with `title` and `heading` that may be null**, for a document or a section that cannot be read. A document is never deleted, so neither is null in a copy as the product makes them.
19. **The home sheet's reading answers 404 first, for an email or a home that is not the company's, and then the two codes**, and is answered for a finished email as for one that is not: the spec gives it two codes.
20. **The letter's body is a payload class of the readings' module, `OwnerReplyLetterIn`**, with the command's own type for the parts, so that a part and a source are read by the command's classes and an unknown name in the body is refused, as the command refuses one.
21. **The letter's reading answers 404 before it asks what stops the reply**, for an email, an association or a home that is not the company's, as the command ends `not_found` before its handler.

22a. **The four readings stand behind a staff session and ask for no role**, the letter's reading among them: the read-only role reads all four. The spec gives the read-only role the list and an email and no button, and is silent on the letter's reading; the progress file puts it to the founder.

### The world's file

22b. **"Each of another home" is read of the table's first row alone**, where the spec writes it, and "exactly one home" as one home in the whole world. Both are in the progress file, with the hash the file would have under the other reading of the first.
22c. **The wordings are read by a reader of the module's own**, `load_wordings` of `server/world/owner_mail.py`, from eighteen files named in a tuple. A line is its subject and then a field for each paragraph, with ` | ` between them.
22d. **An email that finds no sender or no fact is left out alone**, takes no draw and no key, and leaves its would-be sender free; a reply or a setting aside of an email that was left out is left out and said in the summary.

22e. **The loader's idempotency keys are `world:<seed>:<scale>:<command>:<email key>`**, for all three commands: a reply and a setting aside have no key of their own in the file, and an email has at most one of each.
22f. **A line is held where the email's handling is by the line's staff member and, for a reply, the reply names no home and its stored parts are the line's as a row stores them; for the setting aside, where the handling's reason is the line's.** The association is not compared apart, since the parts name each cited document by its id and the command takes a section of the reply's own association alone; nor is the note, which the world never writes. A person signed in as that staff member who made exactly that reply is held too: the row is the one the line would make.
22g. **A line of an email that was passed over passes over every later line that names it**, with the reason `email_passed_over`, and leaves a visitor's email as it is.
22h. **The loader reads each cited section twice**: before its first command, where a document or a section the database lacks is an error that names `load_documents` and nothing is sent, and just before the reply is sent, where a replaced section passes the line over. It writes the letter with no home and no day of its own, since a reply of the world cites no figure.
22i. **`verify_owner_emails` holds the database to the file as it stands**, as `verify_staff_names` does, and only the loader holds the file to the world's files. It names what differs by the name of a field and prints no text of an email.
22j. **The report is one object written anew by each load**: the lines, the commands issued, executed, replayed and refused, the lines held, the lines passed over each with its place, its type, its email and its reason, and the ids of the emails, the replies and the setting aside by the email's key. No report is written where a load fails.

### Work and the audit log

22. **The page of the target and of the thing is named `owner_email`**, in `TargetPage` and in `ThingPage`, and an item holds its email in `email_id`, the name an invoice email's item has.
23. **The work item reads an email's id, its received day and its subject, and nothing else of it.**
24. **The thing of `receive_owner_email` takes its subject and its day from the call's payload and its target from the row the result names**, as the invoice email's rule does; the things of the two other commands read the email's row. An empty subject is no name.
25. **`owner_emails_with_status` raises for a name that is no status.** The list's parameter is held to the four names by its schema.

### The page

26. **For a call that got no answer the page takes the questionnaires' list's pair of sentences**, "The result is not known. The list has been refreshed." and its twin for a list that could not be refreshed, for all three of its forms, and asks the list again together with the open email, so that the sentence is true. The sentence that page says of an open thing names a questionnaire and cannot be said of an email. A test reads the questionnaires' page as text and holds the four sentences to it.
27. **The words the spec left open are in `web/src/pages/owner-emails/words.ts`**, each once: the two questions before the association or the home is changed, asked only where a source would be removed; the name of a section's link, "{title}, section {number}, {heading}", in the letter's own order; "Status" for the list's choice; "Answer {n}" and "Sources" for a part; "No home" after the homes. The progress file lists them all.
28. **The form to add an email has no heading and its own button repeats "Add an owner's email"**, and the button that opens it is not drawn while it is open (look rule 14).
29. **The tenth place's mark is an envelope with its lower right corner open and an arrow that comes back out of it**: a reply. It is SVG in the code, hidden from assistive technology, with no text in it (look rule 3).
30. **A reason of a setting aside that is none of the five is shown as it came**, and **Note** is drawn for "Other" alone. At twelve answers and at five sources the buttons that add are not drawn, and a source an answer holds is not added to it twice.

### The browser file

30a. **The browser file is seven tests, one for each of the spec's six parts and one that holds the photographs**, where the close desk's and the inbox's own files are one test each. No browser file sets a time limit, the default is 30 seconds a test, and a failure is named by its part. The tests rest on each other in their order, as the file's head says.
30b. **An email is found in the list by what the world's file says of it**, what it asks, its sender and its homes, and never by its key, and the file writes out no name of the world: a world whose seventeen emails fell otherwise would stop the file with a sentence, not pass it on another email.
30c. **The day of the figures is read from the home sheet's own answer** and held to the page and to the letter. The browser's clock is not set: the day is the database's, which the browser cannot set.
30d. **The test that holds the file where it stands does not look for "Set aside"**, which is the invoice inbox's button too, and looks for what a file needs in order to reach that button on an owner's email: an open email's address, the world's file, or a class of the page.

### After the founder's decisions

31. **A call refused `replaced_source` reads in the report as a line the load saw replaced when it looked**, by the same reason, and its email is then one whose later lines are passed over, as with the three other codes. No later line of the world's file names the email of a reply, so no branch tells the two apart and none could be tested.
32. **The key of a reply's home to its association is named `owner_reply_unit_id_same_association`**, as the ledger names its own, and stands beside the two-column key of the same company, which stays: `same_company_fk` writes that one for every reference, and the tests of the fence hold it for each.
