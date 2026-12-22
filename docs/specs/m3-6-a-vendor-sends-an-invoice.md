# M3-6: a vendor sends an invoice

Status: **approved by the founder on 2026-12-21, with its ten decisions and the changes in shared folders that "Files" names.** Built on 2026-12-21; the builder's choices are in `docs/decision-logs/0086-m3-6-choices.md` and the state of the build in `docs/progress/m3-6-a-vendor-sends-an-invoice.md`.

The second piece of the vendor's portal. A signed-in vendor fills in a form with an invoice's association, number, day, amount and what it was for. The staff find it in the invoice inbox, under a tab of its own, and record the bill with the ledger's own command, or return it with a reason the vendor reads. It adds two tables, two commands and a tab. It calls no model, takes in no file, sends nothing and moves no money.

## For the builder, before anything else

1. Written against the branch of `m4-3-1a-owner-questions` at `98f05e1`. Hold every count below to the code as it stands and write what moved in the progress file.
2. Five things of the code this rests on were read on 2026-12-21: a bill is unique by company, vendor and invoice number (`vendor_bill_vendor_invoice_number_uniq`); an association's name is unique in a company; a vendor has one login at most; each of the twelve vendor trades has one expense account, of the role `expense_<trade>`, with the same code in every association's chart (`server/ledger/chart.py`); and the ledger refuses a bill of a vendor marked inactive.
3. The changes in shared folders are listed under "Files". A yes to this spec is a yes to those and to no other. If another is needed, stop and ask.

## Context

A vendor can sign in and read where each of its invoices stands (`m3-5`), but only once a person or the invoice agent has made a bill of it. To send one it writes an email, and the company then has to work out who wrote, for which association, and for how much. An invoice sent from a login needs none of that worked out: the session says which vendor it is, and the vendor typed the rest into fields.

The plan names "vendor (submit invoices)" as part of M3, and `m3-5` left it out on purpose.

## Decisions, approved by the founder on 2026-12-21

| # | Question | Proposed | Why |
|---|---|---|---|
| 1 | Where a sent invoice is kept | A table of its own, shown as a second tab of the **Invoice inbox** | An email is text nobody can trust and a model reads. This is fields from a known vendor. Turned into an email it would lose what is known, and the agent would be paid to guess it back. The staff still have one place to look |
| 2 | Whether the invoice agent reads it | No | There is nothing left to work out but the expense account, and the vendor's trade suggests that one |
| 3 | Who makes it a bill | A person, always | A vendor must not be able to put a debt in the books by itself |
| 4 | Which associations a vendor can choose | Those it already has a bill of, by name, and "Another association", which it types | A list of all of them would show every vendor the company's whole list of clients. The cost: a person matches the typed name by hand on the first invoice for each association, and the vendor finds it in its list from then on |
| 5 | Whether a file can be attached | Not in this piece | The product stores no file from outside, and a hosted copy takes in none. A file brings a type check, a size limit, a scan and a store. The cost: staff who want the paper ask for it as they do now |
| 6 | Whether a vendor can change or take back what it sent | No. The staff return it, and the vendor sends it again | A row that never changes is what the rest of the product rests on. The cost: a vendor who sees its own mistake waits for the staff to return it, and may have to tell them |
| 7 | Whether an inactive vendor can send one | No, and the page says to contact the company | The ledger refuses a bill of an inactive vendor, so it could only wait for good. Signing in and reading its invoices stay as they are. It changes vendor portal rule 5, which today says that being marked active plays no part |
| 8 | How many | Twenty a login a day, by the database's date | A person reads each. A vendor with fifty homes to bill can use email for the rest |
| 9 | Whether the staff's form has a due day | Not in this piece | A bill then has the default terms, 30 days. The inbox's form sends a due day as a command of its own with its own failure and retry, which would double the size of this form. The cost: a vendor's shorter terms are not recorded for a bill made here |
| 10 | Whether a returned invoice can still be recorded | Yes, with a warning on the page | A return can be a mistake, and nothing takes one back. The cost: where the vendor has sent it again under a corrected number, recording both makes two bills, and the ledger, which knows a bill by its number, does not stop it |

## Proposed change

### What the vendor sees

The vendor's page gains a link, **Send an invoice**, above its figures, to `/vendor-portal/send`. That page holds:

- "Send an invoice to {company}. It is not a bill until their staff record it."
- **Association**: the names decision 4 gives and "Another association", which opens a field for its name. With no bill yet, only the second is offered.
- **Invoice number**, **Invoice date**, **Amount** and **What it was for**.
- **Send invoice**. Once sent, the form is cleared and says "Your invoice was sent to the staff of {company}." After a failure the typed values stay. After no answer it says that the invoice may or may not have been sent, and that trying again unchanged will not send it twice. Where trying again finds that it had been sent and the staff have acted since, the form is cleared and says "Your invoice had been sent, and the staff of {company} have recorded it." or "Your invoice had been sent, and the staff of {company} returned it. See below."
- **Not recorded yet**: what this vendor sent that is no bill, each with its number, association, day and amount, and one of two states: "Sent", blue; or "Returned", amber, with the reason under it and "Correct it and send it again."

An inactive vendor sees the message of `vendor_inactive` in the form's place when the page opens. One made inactive while the form stands open sees it after pressing the button. Its list stays, without the words "Correct it and send it again."

Once the staff record it, it leaves that list and stands on the vendor's first page as **Received**, as every bill does. A returned one leaves the list when the vendor has since sent another with the same number. No page shows a name of the staff.

What each refusal says:

| Code | The page says |
|---|---|
| `login_disabled` | Nothing of its own: the page goes to the sign-in, as for any request whose session has ended |
| `vendor_inactive` | "{company} is not taking invoices from you here. Contact them directly." |
| `date_in_the_future` | "The invoice date is in the future." |
| `not_your_association` | "Choose the association again, or choose Another association and type its name." The list is asked again |
| `already_on_record` | "{company} already has an invoice with this number from you." |
| `already_sent` | "You have already sent an invoice with this number. It is waiting for the staff." |
| `too_many_today` | "You have sent twenty invoices today. You can send more tomorrow, or contact {company} directly." |
| `key_reuse_mismatch` | "This form was already sent with other values. Check the list below before you send it again." The next press is a new one |
| 422 | "Check the fields: one of them cannot be used as it is." |
| An amount the page cannot read | "Write the amount as dollars and cents, as in 1,250.00." Nothing is sent |
| Any other answer | "Could not send. Try again." |

### What the staff see

The **Invoice inbox** gains two tabs, **Email**, which is the page as it is, and **From vendors**, at `/invoices/from-vendors`. Each tab shows its own count of what is not finished, from the shell's reading, and none where it is zero, as beside the side links. The count beside **Invoice inbox** becomes the sum of the two.

The list opens on what waits, oldest first, with the choices Not finished, Recorded, Returned and All; the other three stand newest first. An opened one, at `/invoices/from-vendors/<id>`, shows what the vendor typed, the vendor's standing on the reader's day (it warns and blocks nothing), and:

- **Record the bill**, on one that waits and on one that was returned. It opens the form described below. A returned one that the vendor has sent again with the same number offers no button: a line says "The vendor has sent this invoice again." and links to the later one, so that the older values are not recorded by mistake. Any other returned one says beside the button "This was returned on {day}. The vendor may have sent it again under another number."
- **Return to the vendor**, on one that waits alone, which asks for a reason of 1 to 500 characters and says "The vendor reads this."
- Where the invoice agent has proposed a bill of the same vendor and number that waits, a line says so and links to that email. It is an exact match of the proposal's vendor and number, and it blocks nothing.
- Where a bill finished it, the bill's own number, association, day and amount, with a line for each that differs from what the vendor sent. No button is offered.

A read-only member reads and is offered no button.

What the staff's side says:

| Where | It holds |
|---|---|
| The list's columns | **Sent** (the day), **Vendor** with its standing's mark under the name where it is not good, **Association** (the one chosen, or the typed name with "typed by the vendor" under it), **Invoice** (number, and the day under it), **Amount**, **Status**. The vendor's name is the link |
| The states | "To record", amber; "Recorded", green; "Returned", grey |
| An empty list | "No invoice from a vendor waits." under Not finished, "No invoices from vendors." otherwise |
| Under a returned one | The reason, the label of who returned it and the day |
| A return refused `already_on_record` | "A bill with this number was recorded. It can no longer be returned." The submission is asked again |
| A return refused `already_returned` | "Another person returned this already." The submission is asked again |
| A return with no answer | "The result is not known. The invoice has been fetched again." |
| Asking again fails, after a return or a recording | "The result is not known. The invoice could not be fetched again.", with **Try again**, which asks for the invoice; nothing else can be sent until it is there |
| A role that may not, and any other failure | The inbox's words, "Your role cannot do this." and "Could not save. Try again." |
| A return with no reason, or `not_found` | "Write a reason of up to 500 characters." and "This invoice was not found." |
| Phrases of `submit_vendor_invoice` | "Send an invoice in the vendor portal", "Sent an invoice in the vendor portal" |
| Phrases of `return_vendor_submission` | "Return an invoice to a vendor", "Returned an invoice to a vendor" |

### The form that records the bill

A component of its own in the new folder, and not the inbox's `RecordForm`, which takes an email, starts empty and sends up to three commands. It has that form's fields in that form's order but for **Due**, and the same choices from `GET /api/bill-options`. The inbox's words for the ledger's refusals (`BILL_REFUSALS`, `BILL_NOT_FOUND`, `BILL_NOT_VALID`, `NOT_ALLOWED`, `NOT_SAVED` and `AMOUNT_NOT_READ` of `InvoiceInboxNextStep.tsx`) move to a file both read, all but those of `key_reuse_mismatch` and of no answer, which speak of an email.

| Field | When the form opens |
|---|---|
| Association | The one the vendor chose. Where it typed a name, none, and the typed name stands beside the field |
| Vendor | Text and no field. The session of the one who sent it settled it |
| Invoice number, Invoice date, Amount | As the vendor typed them |
| Fund, Account | The account of the vendor's trade in the chosen association, with its fund; none where that association has no such account, or no association is chosen |
| Description | What the vendor typed for what it was for |

- The submission's reading sends the trade's account as a code, `suggested_account_code`, from the vendor's trade and `chart.py`. The form finds that code among the chosen association's accounts.
- When the association changes, fund and account are set again by the same rule, whatever was chosen before, since an account belongs to one association.
- An association with no ledger is not among the choices. One the vendor chose always is, since the vendor has a bill in it.
- A line says "These fields came from the vendor. Check them before you record the bill."
- **Record bill** sends one command, `record_vendor_invoice`, with the seven fields as they stand on the form, under the key the submission's reading gave. Nothing is sent after it.
- After no answer, after `key_reuse_mismatch` and after `duplicate`, the submission is asked again before anything more can be sent, and `WAITING_KEY` is invalidated. Where it is then recorded, the form closes and the bill is shown. Otherwise the form stays as filled. After any other refusal it stays as filled and nothing is asked.
- For no answer it says "The result is not known. The invoice has been fetched again.", for `key_reuse_mismatch` "Something was already recorded for this invoice. It has been fetched again.", and for `duplicate` the inbox's words. A `duplicate` leaves the form open only where the staff changed the number to one that another bill of the vendor has.
- A vendor made inactive after it sent is refused by the ledger, and the form says so in the inbox's words. The staff can return it.

### The status: one rule

In `server/vendorportal/submissions.py`, asked there by the lists, Work, the count and the two commands:

1. `recorded` where a staff member recorded a bill of this vendor under the submission's key, or this vendor has a bill with this number, character for character. A bill of another vendor under that key, which no page sends, counts for nothing.
2. else `returned` where a person returned it.
3. else `waiting`.

So a bill made any other way, from the same invoice sent by email as well, finishes the submission by itself, and one whose number a person corrected while recording is finished too. A bill always wins over a return: where an invoice was returned, sent again and then recorded, both submissions are `recorded`, by the one bill, unless the staff corrected its number, which leaves the first `returned`. No command writes "recorded", so nothing can say it and be wrong.

The key is `vendor-submission:bill:<submission id>`, written in that file alone. The bills under such keys are read as `bills_under_keys` of `server/agents/handling.py` reads an email's: a call that a staff member carried out, and no other.

### The tables

Two, in `server/vendorportal/`, each the company's, fenced with `FORCE`, append-only for every role, with composite keys to what they name.

| Table | Holds |
|---|---|
| `vendor_submission` | The login, the vendor, the association or null, the association's name as typed or null (exactly one of the two), number, day, `amount_cents`, what it was for, the day sent by the database's date |
| `vendor_submission_return` | The submission, unique; the reason; the staff member |

The limits are the ledger's, so that what was sent can be recorded, and the database holds them too: number 1 to 100 characters, what it was for 1 to 200, a typed association 1 to 200, the amount 1 to 10^12 cents. White space at the ends is taken off first, a text of nothing else is refused, and so is one with a NUL character.

### The commands

| Command | Who | Refuses |
|---|---|---|
| `submit_vendor_invoice` | The system alone, for the vendor's endpoint. It has no `permission_roles`, so no staff member, is in `CONTROL_COMMANDS`, so no agent, and its handler asks for the system actor, as `ask_owner_question` does | `login_disabled`, `vendor_inactive`, `date_in_the_future`, `not_your_association`, `already_on_record`, `already_sent`, `too_many_today`, in that order |
| `return_vendor_submission` | Admin, manager, accountant. Never carried out for an agent, whatever level is set, and never for the system | `not_found`, `already_on_record`, `already_returned`, in that order |

- Recording is `record_vendor_invoice` as it is, sent by the person. The ledger's command gains no field, no line and no caller that knows of a submission.
- Both commands first lock the login's row, `FOR NO KEY UPDATE`, and only then read what stands, so two at once take turns. The twenty-first of a day and the second of a number are then refused also when sent together.
- `date_in_the_future` is a day later than tomorrow by the database's date: a vendor east of UTC may already be in the next day.
- For `submit_vendor_invoice`, `already_on_record` is judged by the vendor's bills alone: one of them has this number, character for character. For `return_vendor_submission` it is judged by the status: a submission that is `recorded` in either way, by its key or by its number, is not returned. `already_sent` is judged by the status: a submission of this number waits. A submission that was returned blocks nothing. Nor does one whose number the staff corrected in the bill, since that number is on no bill and may be a real invoice's.
- `submit_vendor_invoice` takes the login's id and the body's fields as they came. It works out the association from the chosen name itself, inside the lock, so its audit entry carries no association: `execute()` asks for one before the handler runs. The entry of `return_vendor_submission` carries the submission's, where one was chosen.
- A press carries a UUID the page made. The key is `vendor-submission:<login id>:<press id>`. The page keeps the UUID while the values are unchanged and no answer came.
- The system actor is built in one module of the app, `server/vendorportal/submitting.py`, which takes the login from the session and never from the body.

### Endpoints

For a vendor, behind `VendorSessionAuth` and marked not to be stored:

- `GET /api/vendor-portal/submission-form`: `{can_send, associations}`: false for an inactive vendor, and the names decision 4 gives, in the order of their names.
- `POST /api/vendor-portal/submissions`. The body holds `press_id`, `association_name` or `other_association`, exactly one of the two, `invoice_number`, `invoice_date`, `amount_cents` and `description`, and any other name is refused. The first is a name chosen from the list and the second one typed. No id of an association is sent either way, since an id carries the moment its row was written. It answers 200 with the submission as the list gives it, 409 with `{error}`, or 422. The answer is an item of the list below, but its state is one of three, `sent`, `returned` or `recorded`. The same press sent again answers 200 with the state as it is now. It is read by the id the command's result holds and not through the list, which no longer has it once it is recorded.
- `GET /api/vendor-portal/submissions`: `{items, more}`, what is no bill yet, sent last first, at most 100 and with no cursor. `more` says that there are others, and the page then says "Only the last 100 are shown." An item holds the number, the association's name, the day, the amount, what it was for, `sent` or `returned`, and the reason or null. It holds no id, no name of a person and nothing of another vendor. The order is the row's id, which stays on the server.

For staff, behind `StaffSessionAuth`:

- `GET /api/vendor-submissions?status=&on=&cursor=&limit=`, `on` the reader's day for each vendor's standing, as the bills' list takes it, and absent for none; `status` one of `waiting`, `recorded`, `returned` or absent for all. It is ordered by id, which is the order they were sent in, ascending under `waiting` and descending otherwise, and its cursor holds that id.
- `GET /api/vendor-submissions/{id}?on=`: what the vendor sent, the standing on that day, the status, the reason, the bill, the waiting proposal's email, `bill_key`, `suggested_account_code`, `returned_by` (a label), `returned_on`, and `sent_again_as`, the id of the newest later submission of the same number, or null.

### Work, the counts and the log

- Work gains a twelfth kind, `vendor_submission`, last: "Vendor invoices to record". An item names the vendor and the amount, and belongs to the association where one was chosen.
- `WaitingOut` gains a sixth figure, `vendor_submissions`, by the same condition as `status=waiting`. `counts` of a place in `Shell.tsx` becomes a list of figures, and the shell adds them: two for the **Invoice inbox**, one for each other place.
- Returning and recording invalidate `WAITING_KEY`.
- The Audit log names a submission by its vendor and number. The typed text of a submission and of a reason stands in the log's stored payload, as every command's does, and on no page of the log.

### The demo and the gate

- No step of the demo and no line of the world's files. A visitor invites a vendor, opens the link and sends an invoice.
- A browser file of its own, in `web/e2e-vendor-submissions/`, run after the owners' questions' file and before the inbox's: a vendor sends two invoices, the manager records one and returns the other, and the vendor reads both results, at 1440 by 960 and 390 by 844, with nothing moving sideways. It photographs `122` and `123`.
- It works in `assoc-001` as `manager1@example.com`, for invoices dated 2025-03-10, in the month that is open there. Its vendor is the last by key with an invoice there by the day the replay went through, `vendor-122` today. That is none of the three that `web/e2e/zz-vendor-choice.ts` names, and the file fails with a sentence if it ever is. It is a plumber, so the form opens on account 6200.
- It leaves one more bill of `assoc-001` open, one more vendor with a login, one submission recorded and one returned, and the text of `make check` in `CLAUDE.md` says so. The inbox's count is the same after it as before.

## What it costs

No model call. By the size of what it adds it is close to part 1a of the homeowner assistant: two tables, two commands, a page for the outside and a tab for the staff.

## Acceptance criteria

1. Both tables are fenced with `FORCE` and append-only for every role. The database refuses a second return of a submission, a row that holds both an association and a typed name or neither, a value outside the limits, and a row that names another company's.
2. A vendor reads and sends as its own login alone. No field of a request names a vendor. A staff session and an owner's open none of the three endpoints, and a vendor's opens neither of the staff's.
3. The form's list holds the associations the vendor has a bill of and no other. A name outside it, sent as `association_name`, is refused `not_your_association` with the same answer whether or not the company has such an association.
4. Each of the seven refusals of `submit_vendor_invoice` is shown by a test of its own, as is their order, and the page does what the table above says for each row.
5. The same press sent twice sends one, and the second is answered 200 also when the staff recorded or returned it in between, with the page's words for each. Two of one number sent at once leave one, and the twenty-first of a day is refused also when two are sent at once.
6. The status has one rule: a test holds each of its branches, among them a bill recorded with a corrected number, a bill made from an email, a bill recorded after a return, and a bill of another vendor under the key, which finishes nothing. After a corrected number, an invoice with the number first typed can be sent.
7. No submission changes the books. A bill comes only of `record_vendor_invoice` by a person, a test holds that command's file to its digest, and two people who record at once leave one bill.
8. A return is a person's: an agent's call is never carried out, whatever its level, and the system's is refused. One that is recorded is refused, also where the bill has a corrected number, and no row is stored. The page has the words above for each refusal of it.
9. The form opens as its table says, sets fund and account again when the association changes, and sends one command that holds what the form shows when the button is pressed. After each of no answer, `key_reuse_mismatch` and `duplicate` it asks the submission again, and closes where it is recorded.
10. A waiting proposal of the same vendor and number is named with a link; one of another vendor or a number that differs by a character is not.
11. The count beside the side link is the sum of what the two tabs show as not finished, and Work's kind has the same number as the second under the scope of all associations.
12. The vendor's answers hold no id, no staff member's name, no account, no fund and nothing of another vendor.
13. Every typed text, one that holds markup among them, is shown as text.
14. The two lists send as many statements for fifty as for two, and the vendor's answers 100 and `more` for 101.
15. A returned submission leaves the vendor's list once one of the same number was sent after it, and stays with the staff, who are offered no button on it and a link to the later one.
16. An inactive vendor reads its invoices and its list as before, is offered no form, and is refused if it sends.
17. `make check` and `make check-prod` pass, with the browser file above.

## Files

| Path | Change |
|---|---|
| `server/vendorportal/` | `models.py`, `submissions.py`, `submitting.py`, two commands, `api.py`, tests |
| `server/vendorportal/tests/test_modules.py` | `test_nothing_reads_whether_a_vendor_is_marked_active` holds exact sets of every read of `is_active`. It allows three more and no other: the vendor's in `submit_vendor_invoice` and behind `can_send`, and the login's own in `submit_vendor_invoice`, for `login_disabled`. `SCHEMA_CLASSES` and its count of 16 gain the new classes of `api.py`, and `COMMAND_CLASSES`, held to two commands and no other, the two new ones. The function that keeps the two tables append-only is `vendor_submission_append_only`: a test holds the database to one function whose name holds `portal`. The first sentence of the `is_active` test follows rule 5's new words |
| `server/vendorportal/tests/test_tables.py` | The statements of `test_owner_role_cannot_truncate_invites` that list the invites and the logins name the two new tables, or PostgreSQL refuses them for a foreign key before a trigger is asked. So does any other test that truncates a table the two reference |
| `server/vendorportal/migrations/0002_…` | **Shared folder**: the two tables. No other app's table is touched |
| `server/actions/registry.py` | **Shared folder**: `submit_vendor_invoice` in `CONTROL_COMMANDS` |
| `server/actions/tests/` | **Shared folder**: `submitting.py` in `SYSTEM_ACTOR_FILES` of `test_permissions.py`; the command in the lists of `test_registry.py` and `test_agents.py`; its sample payload in `world.py` |
| `server/tenancy/tests/test_fence.py` | **Shared folder**: the two tables and their references |
| `server/work/`, `server/audit/things.py` | The twelfth kind, the count, what the log names |
| Tests that write out tables, kinds, commands or endpoints | Those part 1a changed, which `git show --name-only 98f05e1 -- server` lists, under `agents`, `correspondence`, `inspections`, `ledger`, `packets`, `portal`, `signoffs`, `work` and `world`, and the vendor portal's own `test_signin.py`, `test_two_companies.py`, `test_commands.py` and `test_sends_nothing.py`. None of these is in a shared folder |
| `web/src/vendor-portal/`, `web/src/pages/InvoiceInbox*.tsx`, a new folder for the tab, `App.tsx`, `pages/Work.tsx`, `things.tsx`, `styles.css`, `states.ts`, `commands.ts`, `work.ts`, `shell/Shell.tsx`, `shell/waiting.ts` | The form, the tab, the words, the sum |
| `web/src/look.test.tsx`, `web/src/work.test.ts`, `web/src/commands.test.ts`, `pills.test.tsx`, `states.test.ts`, `words.test.tsx`, `things.test.tsx`, `App.test.tsx`, the shell's tests | The inbox's words gain the two tabs (look rule 8); the kinds, the commands' phrases and the counts gain theirs |
| `web/e2e-vendor-submissions/`, a Playwright configuration, `Makefile` | The browser file and its place in the gate |
| The eight `web/src/*Files.test.ts` and a ninth for this file | Seven hold the gate's last 17 lines and its nine browser runs: they become 18 and ten. Three of them, `kindsFiles`, `ownerReplyFiles` and `violationFiles`, also list the Playwright configurations, which gain one. `ownerQuestionFiles.test.ts` holds that the inbox's run follows its own, the folders beside it, and `119` as the highest photograph of any other file: this file's run comes between, its folder is one more, and its `122` and `123` are left out of that count |
| `web/e2e/zz-*.spec.ts` | Only where one holds the number of kinds or tabs, as part 1a met in `zz-work.spec.ts` |
| `README.md`, `CLAUDE.md`, a decision log, a progress file | The counts `docs/check_readme.sh` holds; the rules below; the choices made |

`raw_rows.py` of `server/vendorportal/tests/` gains a row of each table, so that every test that asks a row of each fenced table through it is met without a change.

## Rules that change in `CLAUDE.md`

Added to "Vendor portal rules":

- A vendor's submission is a claim and never a bill. Only a person records one, by the ledger's own command, which knows nothing of submissions.
- Whether a submission is recorded is read from the books by one rule, in `server/vendorportal/submissions.py`, and is stored nowhere.
- A vendor is shown the names of the associations it has a bill of, and is never told whether another exists.

Changed:

| Rule | Change |
|---|---|
| Vendor portal rule 4 | "A vendor reads the bills of its own vendor and nothing else" gains "and what it sent itself" |
| Vendor portal rule 5 | "Whether a vendor is marked active plays no part" gains "but in sending an invoice, which an inactive vendor cannot" |
| Vendor portal rule 9 | "Three tables are referenced" becomes five, with `association` and `vendor_portal_user`, and a truncate of one names the two new tables as well |
| Work rule 2 | The submission's status and its one place |
| Work rule 6 | One statement more for the board, the queue and the shell's count, or what the builder counts |
| Look rule 4 | The count beside **Invoice inbox** is the sum of its two tabs' |
| Look rule 10 | The browser files that write photographs gain this one, `122` and `123`, and the owners' questions' `120` and `121`, which the rule does not name yet |
| Inbox rule 6 | "The form that records a bill starts empty" is said of an email's form. A submission's form starts from fields the vendor filled in, and no text is read for them |

## Known limits

- With no file, the staff see what the vendor typed and not the invoice.
- `already_on_record` tells a vendor that a bill of its own stands under a number. Its first page says the same.
- Numbers are compared character for character: "INV-12" and "INV 12" are two. The ledger's key is no different.
- A returned submission stays in the vendor's list where the vendor corrects the number itself, or never sends it again. Nothing takes it away but a later one of the same number or a bill.
- A returned invoice and the one sent in its place under another number can both be recorded, as two bills. The page warns and does not stop it.
- Where the staff corrected a number in the bill, the vendor can send the invoice again under the number it first typed. The staff then see a second submission, and nothing marks the two as one.
- A bill recorded under a vendor by mistake finishes a submission of the same number. The staff's page shows what differs, and nothing takes a bill back.
- An invoice dated in a closed month is refused by the ledger when it is recorded, as in the inbox today. The staff return it or change the day.
- An email of the same invoice shows no sign that a submission waits. The submission's page names the agent's proposal, and not the other way round. Whichever is recorded first finishes the submission, and the ledger refuses the second bill.
- A return and a recording sent at the same moment can both be carried out, since the ledger's command takes no lock of this piece. The submission is then `recorded`, and the return stays in the log.
- Nobody is told when an invoice arrives or is returned. Each side sees it on its page.

## Out of scope

A file or a photograph of the invoice; bank details or a way to be paid; quotes and work orders; a due day; email of any kind; an agent that records; and changing or withdrawing what was sent.

## Rollback

Reverting the code leaves the two tables unread and the bills in the books as they are. On a hosted copy the migration is not taken back, as inbox rule 10 has it for the inbox's.

## Related

`docs/specs/m3-5-a-vendors-own-view.md`, `docs/specs/i2-a-next-step-in-the-inbox.md`, `docs/specs/v2-vendor-records.md`, `docs/specs/m4-3-homeowner-assistant.md` part 1a, whose shape for asking as the system this follows.
