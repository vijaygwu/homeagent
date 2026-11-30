# When it is due: a return-by day and a lender's contact on a questionnaire, a due day on a bill, and what is due first

A lender's questionnaire gains the day it must be returned by and the lender's contact, a name, an email address and a phone number. Both are taken in with the questionnaire, stored as they came and never changed. A vendor's bill gains a due day: the day stored for it, and where none is stored the invoice day plus 30 days. One rule on the server says what a bill's due day is, and every reader asks it there. A day that is assumed says so: the reading sends whether a bill's day is stored or the default, and the page writes the default as "Net 30, the default". The bills that wait and the questionnaires that are not finished are listed by that day, the earliest first. Where the reader's own day is after such a day and the thing still waits, its row carries the amber pill "Overdue". The Bills page's summary gains one figure, the bills that are overdue and their total. The form on which a person records a bill by hand gains the field "Due". The demo gains one questionnaire with a return-by day and a contact. The piece adds four columns to one table, one table, one command, four optional fields to one command, two migrations, one management command, one script and one step of the demo. It widens four readings, the queue and the reading the by-hand form asks, and adds no endpoint. It calls no model and adds no dependency. No stored bill is changed, nothing of the world's files changes, and neither the loaded world nor the hosted demo needs a backfill.

Shared conventions: `docs/specs/m4-6-lender-questionnaire.md`, `docs/specs/m4-6-2-lender-second-reply.md`, `docs/specs/m1-3-owner-vendor-ledgers.md`, `docs/specs/m1-6-vendor-payments.md`, `docs/specs/m0-2-actions-audit.md`, `docs/specs/u2-bills-and-trial-balance.md`, `docs/specs/m2-2-work-in-view.md`, `docs/specs/h1-demo-hosting.md`, `docs/specs/d1-look-of-the-screens.md`, `docs/specs/u3-one-set-of-words.md`, `docs/specs/u4-what-waits-first.md`, `docs/specs/u5-rows-that-name-the-thing.md`, `docs/specs/v2-vendor-records.md`, whose part 9, "The day", this piece uses and adds no second way to, and the spec of `i2`, a next step in the inbox. Branch: `w1-when-it-is-due`, cut from the commit of `main` that holds this spec and `i2`. The design rules, the ledger rules, the questionnaire rules, the vendor page rules, the vendor record rules, the Bills page rules, the monthly list rules, the hosting rules, the look rules, the work rules and the clean-room rule of `CLAUDE.md` bind this piece.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own and no API key. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

## For the builder, before anything else

**Which commit the lines are of.** Every `file:line` of this spec is of `main` at `fe54147`, which holds `u4`, `v2`, `u5` and `b1`. Its code is that of `6b99d30`: the one commit between the two adds `i2`'s spec. Each line was read there on 2026-11-29.

**What is built before this piece.** `i2`, a next step in the inbox, alone. Its spec is final and on `main`, `docs/specs/i2-a-next-step-in-the-inbox.md`, and it is being built. What `main` will hold when this branch is cut is what that spec gives: two tables, three commands of the agents' app, the migration `agents/0006_inbox_next_step`, a form that records a bill by hand, the reading `GET /api/bill-options`, a browser file of its own in `web/e2e-inbox/`, and four photographs, `68` to `71`. **Every line this spec names in a file `i2` changes is found by what it holds**, and its number is given as a help. Those files are named where they stand: "Shared files this piece may change" and rule 4 say which.

**What is built beside this piece.** `n1`, names for the staff, the Audit log by person and by day and as a file, and each agent's record, from the same `main`. "Where this piece meets the others" says what each leaves alone and what the second of the two to merge joins.

**The counts this spec starts from**, each read on that commit, with what `i2`'s spec adds:

| | On `main` | With `i2` | With this piece |
|---|---|---|---|
| Registered commands in the generated schema | 47 | 50 | 51 |
| Names in the table of phrases | 51 | 54 | 55 |
| States in the table of states | 59 | what `i2` leaves | one more |
| Commands the fixture runs for a company, and audit entries it leaves | 49 and 51 | 52 and 54 | 53 and 55 |
| Steps of the demo | 61 | 61 | 62 |
| Files named `zz-….spec.ts` under `web/e2e/` | 14 | 14 | 15 |
| Photographs `zz-look.spec.ts` writes | 65 | 69, through `71` | 77, through `79` |
| Latest migration of the agents' app, of the ledger | `0005_close_desk`, `0007_year_end` | `0006_inbox_next_step`, `0007_year_end` | `0007_questionnaire_return_by`, `0008_bill_due_day` |

**Where the code differs from this spec, the code wins**, and the builder reports the difference in the progress file. A count another piece moved is brought to what `main` then holds, plus what this piece adds.

## Context

This is piece 6 of the nine the founder chose on 2026-11-28 (`docs/decision-logs/0058`): "Due dates: a return-by day and a lender's contact on a questionnaire, terms and a due day on a bill."

What a person meets today. A questionnaire shows the day it was received and nothing about when the lender needs it back or whom to answer. A bill shows its invoice day and no due day. The questionnaires stand newest first and the bills newest invoice first, so what is due first can stand last.

What the sources say, as the research notes give it (`Homeagent staff screens improvements`, the paragraph on piece 6 and the rows **Lender questionnaires**, **Bills**, **Work** and **Today**; `domain_expectations.md`):

- The lenders' published questionnaire has the lender "enter the date on which the form should be returned", and tells the association to "Complete and return this form by (enter date) to the lender listed below." It gives no standard number of days, so the day comes from each request. The notes rate this firm. Their source is Form 1076/476 of December 2021, read on Freddie Mac's site.
- The same form has a table for the lender: lender name, contact name, address, phone number, fax number and email address. Firm. This piece takes three of them, as the founder decided: a name, an email address and a phone number.
- Payment terms count from the invoice day. The notes give this from a public accounting textbook, and name a federal payment rule that lists the due day among what a payment file must hold. The federal rule applies by analogy only.
- The notes found no public source for a default number of days. Thirty is the founder's setting.

Who it is for: the manager who answers a lender, who should see which questionnaire must go back first and to whom; and the person who approves and pays bills, who should see which bill is due first.

What was decided. The founder's brief of 2026-11-29 set the first eleven. The rest is what the draft of this spec chose and the founder's session confirmed on 2026-11-29, each as it was recommended. The five rows from "No column is added to a list" to "What a call names" are what the code that has been built since asked for, and the founder's session decided the one on files. The rows after "The names" are what the first cold review of this spec asked for, each as the founder's session decided it on 2026-11-29.

| Decision | Choice |
|---|---|
| A questionnaire's return-by day and contact | Taken in with the questionnaire, on the form and in `receive_lender_questionnaire`, both optional, stored as they came and never changed |
| The contact | A name, an email address and a phone number, each shown as text and never set as HTML |
| No return-by day | The page says so in plain words |
| The agent | Neither the day nor the contact is sent to a model or put on the data sheet. The agent, its fixed text, its golden file, its eval and its measured sets are untouched |
| A bill's due day | One rule in one place on the server: the day stored for the bill, and where none is stored the invoice day plus the default terms |
| The default terms | 30 days, a setting written once |
| Nothing stored changes | No stored bill is changed, nothing of the world's files changes, and no backfill is run |
| What is due first | The bills that wait by due day, the earliest first. The questionnaires that are not finished by return-by day, the earliest first, those with none after them. Work the same way |
| Overdue | A mark from the page's day, which `today()` gives. No count of days. The board's and the queue's readings take no day |
| The summary | One figure more, the bills that are overdue and their total, for a day the page hands in as `on` |
| The demo | The questionnaires it holds stay as they are. One step more takes in one questionnaire with a return-by day and a contact |
| Where a bill's due day is stored | **A row of its own, `vendor_bill_due_day`, recorded by a command of its own, `record_vendor_bill_due_day`. `record_vendor_invoice` stays as it is.** The reason is in the code, and "Current State" shows it: a payload is hashed whole after it is validated, with each field at its default in it, so an optional field that is not sent changes the stored hash of every earlier call. The rule of part 2 would keep those hashes for this command too. It is not used there, for two reasons: `record_vendor_invoice` is the command the world's replay, the invoice agent and `i2`'s form send, and no file of it changes; and a row of its own can be given to a bill after it is recorded, which a field of the invoice cannot |
| Which row stands | The row recorded last, which is the one with the greatest `id`, as a vendor's records have it (vendor record rule 1). So the server can give a bill a new due day. No screen of this piece offers that |
| How the questionnaire's command gains fields | Its payload leaves each of the four new fields out of what is stored and hashed when the field is not given. A test holds an earlier call's hash. The founder's first decision puts the fields in this command, so this command needs the rule |
| Who records a due day | `admin`, `manager` and `accountant`, the roles that record an invoice. An agent by its level, as for any command that moves no money |
| A due day before the invoice day | Refused, `due_before_invoice` |
| The terms in words | Written by the page from the two days and from whether the day is stored: "Net 15", "Due on receipt" where the two are one day, and "Net 30, the default" for a day nobody gave |
| The order of a list that holds no such day | As it is today. A questionnaire with no return-by day stands after those with one, in today's order |
| When a thing is overdue | When the day handed in is after its day. A thing due on the page's day is not overdue |
| The contact's email address | Checked as an address, and stored as it was typed: it is not put in lower case |
| A return-by day before the day received | Stored as it came. Nothing is refused |
| The by-hand form | The due day is the bill's. It is a third command, sent whenever the bill was recorded, also when the command that has the email name its bill was not carried out. Each of the two says its own failure in words and has its own way to try again, and neither waits for the other. Where the due day is not carried out the bill stands with the default terms, and the page says so |
| Work | A line of bills shows the earliest due day of its bills and stands by it. A proposal of a questionnaire's draft shows the return-by day and stands before a proposal that has no such day. Both carry the mark |
| The script | `scripts/check_return_by.sh` runs last in `make check` |
| No column is added to a list | The Bills table fills its card at 1440px (look rule 15), so the due day stands in the cell of the invoice day, under it, and the return-by day in the cell of the day received. The confirmation to pay, which has room, gains a column |
| Where the mark stands | Under the day it is about, a block of its own, in the cell that holds that day. It widens nothing |
| Files | No due day goes into a file a table can be taken away as (`b1`): not into the vendors' bills by age, and not into the check register |
| What waits | A due day changes nothing that waits, and the four fields change nothing of what taking a questionnaire in does today. So no page invalidates `WAITING_KEY` more than it does |
| What a call names | `record_vendor_bill_due_day` names its bill and the day, by a rule in `server/audit/things.py`. The questionnaire's command keeps the rule it has |
| The names | The branch `w1-when-it-is-due`, the prefix `W1-`, the command `record_vendor_bill_due_day`, the table `vendor_bill_due_day`, the module `server/ledger/due.py`, the management command `seed_lender_return_by`, the script `scripts/check_return_by.sh`. The photographs are `72` to `79`, and the build's log of choices is `docs/decision-logs/0066-w1-choices.md` |
| A day that is assumed says so | The bills' reading sends, with a bill's due day, whether it is stored or the default. The page writes a stored day with its terms, as "Net 15", and a default one as "Net 30, the default". The by-hand form says the same beside **Due** before a day is typed. "Overdue" stands on either |
| The condition for overdue | A function of `server/ledger/due.py`, built when it is asked, as `not_good_sql()` of `server/vendors/standing.py` is. So is the expression of the due day. A test puts another in its place once, on the module, and every reader follows |
| The day and the contact on an opened questionnaire | In an element of their own. They are no part of the head the answer sheet shares, stand on no sheet and are not printed. The sheet prints as it does, and a test holds it |
| A proposal whose questionnaire is finalized | It holds no return-by day on Work, so that nothing finished is marked |
| Work's line of bills | It says "First due" with its day and the mark, and not whether that day is stored or the default. The line states the day by the product's one rule, and the Bills page, one press away, says of each bill whether its day is assumed |
| The figures of "What the founder should see" | Each is said to be of the world the `zz-…` files meet or of the world `make check` leaves, with the test that holds it. No figure stands there that the build must stop on |
| The size | One piece |

## Current State

Read on `main` at `fe54147` on 2026-11-29, whose code is that of `6b99d30`. Where the code differs, the code wins and the builder reports the difference.

- **What a questionnaire stores.** `LenderQuestionnaire` (`server/agents/models.py:205-233`, table `lender_questionnaire`): `id`, `created_at`, `company`, `association`, `unit`, `lender_name`, `received_date`, `questions`, `received_by_type` and `received_by_id`. The lengths are constants (`:155-157`): a lender's name of 1 to 200 characters, 1 to 20 questions of 1 to 1,000 characters each. It holds nothing about when the lender needs the answers, and nothing about a person. The table is append-only for every role and fenced with `FORCE` (`server/agents/migrations/0002_lender_questionnaire.py:85-94`, `:104-106`, `:369`), and its checks of the database are written in SQL (`:26-37`). The app's latest migration is `0005_close_desk`, and `i2` adds `0006_inbox_next_step`. `0004_questionnaire_draft_calls.py` added a column to an append-only table of this app: adding a column writes no row, so the triggers are not asked (`:5-10`, `:22-26`).
- **The command that takes one in.** `receive_lender_questionnaire` (`server/agents/commands/receive_lender_questionnaire.py`): roles `admin`, `manager` and `accountant` (`:54`); a payload of five fields, `association_id`, `unit_id`, `lender_name`, `received_date` and `questions` (`:35-42`); it refuses `wrong_association` for a home of another association (`:71-74`) and stores the row with the caller (`:75-84`). Every string of a payload is stripped of the white space at its two ends and an unknown field is refused (`server/actions/registry.py:193-197`). It is called by the page's form, by the fixture (`server/conftest.py`, in `build_company`), and by `take_in_questionnaire` (`server/agents/questionnaire.py:981-993`), which the demo's step and the eval use (`server/agents/lender_eval.py:672`).
- **How a payload is hashed for its key.** `execute` validates the payload, dumps the validated model whole, and hashes that: `call.payload_json = valid.model_dump(mode="json")` and `digest = payload_sha256(call.payload_json)` (`server/actions/execute.py:114-115`). The hash is over the JSON with sorted keys (`:215-219`). A dump holds every field of the model, one at its default among them: the test of the hash writes its canonical text with `"email":null` in it (`server/actions/tests/test_registry.py:139-148`). A stored result is replayed only when the command's name, the hash, and the actor's type and id are those of the call; any other call under the key ends `rejected_invalid` with `key_reuse_mismatch` (`execute.py:117-120`, `:264-286`). No payload of the product has a serializer of its own: nothing under `server/`, its tests apart, holds `model_serializer`, `field_serializer`, `exclude_none`, `exclude_unset` or `exclude_defaults`.
- **What that means for a payload that gains a field.** An optional field with a default of null would stand in the dump of every call that does not send it, so the hash of a payload sent before would differ from the one stored for it.
  - **A replay of the world** sends each bill with seven fields (`server/world/replay.py:300-308`) under a key made of the seed, the scale, the command and the event (`:264-267`, `:512-519`), and stops at the first command that ends anything but `executed` (`:521-526`). With a changed hash the first bill of a replayed association ends `key_reuse_mismatch`, and the replay stops.
  - **The scripts of `make check` on their second run** are not touched by it: the first script discards the development database (`CLAUDE.md:26`), so both runs of one gate hash a payload alike.
  - **A release on a hosted copy** is: the copy holds the hashes of the release before. `load_demo` runs every step again (`server/world/management/commands/load_demo.py`). Its third step replays the bills of `assoc-001`, and its 53rd takes the two questionnaires in again under `demo:lender:1` and `demo:lender:2` and exits 1 unless each ends `executed` (`server/agents/management/commands/seed_lender_questionnaires.py:107-124`). With a changed hash either step fails, and the release with it.
  - So an optional field that is not sent does **not** leave the stored hash of an earlier call as it was, for `record_vendor_invoice` and for `receive_lender_questionnaire` alike.
  - The founder's session tried the serializer of part 2 in the project's own Python, with pydantic 2.14.4, on 2026-11-29: a call that sends none of the four dumps and hashes as before, a null is the same as leaving the field out, and the schema a request is read by keeps the four as optional. The schema of what is written out becomes a bare object, so only the request's schema is held.
- **The questionnaires' readings** (`server/agents/api.py`). `GET /api/lender-questionnaires` (`:592`) lists newest first by the time a questionnaire was taken in and then by id, by `page_newest_first` (`:604-606`; `server/audit/api.py:68`). `status` is one of the four states or `waiting`, the questionnaires that are not finished (`QuestionnaireListStatus`, `:365-367`; `QUESTIONNAIRES_NOT_FINISHED`, `:371`; `questionnaires_not_finished`, `:574-582`), or none (`:375-378`, `:600-603`). An item is `QuestionnaireItemOut` (`:388-395`): `id`, `received_date`, `lender_name`, `association`, `unit`, `question_count` and `status`. `GET /api/lender-questionnaires/{id}` (`:743`) answers `QuestionnaireDetailOut` (`:522-531`). A questionnaire's status has one rule (`:542-556`) and the same rule as a condition (`:559-571`).
- **The data sheet and what is sent to a model.** The data sheet is 22 figures of the books and the unit records (`FIGURES`, `server/agents/datasheet.py:35`; `data_sheet`, `:139`), and its docstring says "No person's name is on it." (`:7`). `build_request` names everything a request is built from: the documents, the figures, `lender_name`, the home's label, the questions and the purpose (`server/agents/questionnaire.py:544-593`), and `QuestionnaireRequest` holds those seven and no other (`server/agents/questionnaire_model.py:445-459`). The system prompt is the instructions, the documents and the sheet (`:514-519`), and the user message is the lender's name, the home's label and the questions (`:522-534`). So a column a questionnaire gains is not sent unless `build_request` is changed.
- **The stand-in** answers a question whose text is exactly one of twelve from its figure, and any other with nothing (`server/agents/questionnaire_model.py:657-687`). It is handed the same `QuestionnaireRequest` a model is (`:690-705`).
- **The Lender questionnaires page** (`web/src/pages/Questionnaires.tsx`). It opens on what is not finished, with the choice in its address, and the list is asked once (`:1391`). The table has six columns, **Received**, **Lender**, **Association**, **Home**, **Questions** and **Status** (`:1533-1540`), a row's day at `:1549`. The opened questionnaire's head is one element: the lender's name and a list of four names, Association, Home, Received and Status (`:950-966`). It is drawn for every questionnaire, and for a finalized one inside the answer sheet, `div.answer-sheet` (`:982-983`), with the Print button after the sheet (`:1002-1008`). On paper the sheet is printed and five things around it are hidden, each by its name (`web/src/styles.css:3705-3711`): anything else in the pane would be printed. The form stands behind the button "Add questionnaire" (`:1449`, `:1464`), puts the keyboard's place in its first field when it opens (`:1132`) and on the button when it closes (`:1382`), has five fields (`:1253-1326`), sends a payload of the five (`:1217-1223`) under a key `keyFor` gives the person, the command and the association (`:1228`), and has "Cancel" (`:1343-1345`). After a questionnaire is taken in the page invalidates `WAITING_KEY` (`:1419`), since a new one waits.
- **The demo's 53rd step and the script of `make check`.** `DEMO_STEPS` holds 61 steps (`server/world/demo.py:198-243`): `seed_lender_questionnaires` is the 53rd (`:221`), and the last two are the vendors' records (`:241-242`). That command takes in two questionnaires dated 2025-03-10 from the world's first lender, each of five questions, for the first home of `assoc-001` and of `assoc-002` (`seed_lender_questionnaires.py:35-45`, `:104-125`), and drafts the first with the stand-in (`:133-137`). `scripts/check_lender_questionnaire.sh` runs it on the development database. `i2` adds no step.
- **What a bill stores.** `VendorBill` (`server/ledger/models.py:371-400`, table `vendor_bill`): `vendor`, `invoice_number`, `invoice_date`, `amount_cents`, `expense_account`, `description` and `entry`. It holds no due day. An approval holds `approved_on` and a payment `paid_date` (`:449-483`, `:486-543`). The ledger's latest migration is `0007_year_end`, and neither `i2` nor `n1` adds one. No table outside the ledger references `vendor_bill` today; `i2`'s `email_handling` will.
- **`record_vendor_invoice`** (`server/ledger/commands/record_vendor_invoice.py`): roles `admin`, `manager` and `accountant` (`:52`); a payload of seven fields (`:32-39`); it posts the entry and stores the bill (`:88-112`). The invoice agent proposes it, the replay sends it, and `i2`'s by-hand form sends it as it is. The ledger registers nineteen commands, by a list of their modules (`server/ledger/commands/__init__.py:9-29`).
- **The bills reading** (`server/ledger/api.py`). `GET /api/associations/{id}/bills` (`:612`) answers `BillOut` (`:480-493`) from one statement (`_BILLS_SQL`, `:509-528`), newest invoice day first and then the largest id (`:526`), for every status, with a cursor of that day and id (`:529`, `:627-635`, `:650-654`). `status` is `open`, `approved`, `paid`, or `waiting` for the bills that are open or approved (`:389-392`, `:595-604`). With `on`, a day, each item's vendor carries its standing on that day, read by one statement more (`:402-412`, `:643-649`). `GET /api/associations/{id}/bills/summary` (`:716`) takes no parameter and answers three figures, `open`, `approved` and `waiting`, each a count and a sum (`:658-670`), from one statement (`:685-694`) that `bill_summary_row` runs (`:696`). Neither reads a `created_at`, a `posted_at`, an audit entry or a date of today (Bills page rule 7). A bill's state has one rule (`server/ledger/status.py`). A vendor's own bills have an item and an order of their own (`server/ledger/vendors_api.py`).
- **The Bills page** (`web/src/pages/Bills.tsx`). The three figures (`:277-296`). The list and the summary are one load (`:1109-1150`): the list is asked with `on`, the day of `today()`, read anew for each page of the list (`:1125`), and the summary with the list's first page and with no parameter (`:1129-1134`). The table's columns are **Invoice date**, **Vendor**, **Invoice number**, **Description**, **Account**, **Fund**, **Amount**, **Status** and **Action**, after a column of ticks for the roles that may approve (`:1354-1384`). A row is `BillRow` (`:1011`), its day at `:1035`, the vendor's mark under the name (`:1036-1041`, `StandingMark`, `:52-63`) and the state's pill at `:1048-1052`. The style sheet counts a row's cells from its end: the invoice day and the account stay on one line, and what the bill is for keeps a least width (`web/src/styles.css:1249-1256`). **At 1440px the table is as wide as its card, 1,114px, and a mark beside a vendor's name made it 108px wider, so that the row's button left the view** (`docs/progress/v2-vendor-records.md:471`; look rule 15). The confirmation's table has **Vendor**, **Invoice number**, **Account**, **Fund** and **Amount**, then **Check number** or **Reference** where several bills are paid (`:848-860`), a vendor's mark beside the name (`:866-869`), and a row of the total (`:901-910`). After a run of approvals or payments the page invalidates `WAITING_KEY` (`:1178`).
- **The day.** `today()` of `web/src/today.ts:16-18` gives the reader's own day, from `readersDay` of `web/src/times.tsx:164-175`, the one file of the screens that builds a calendar object. A page test puts a fixed day in the place of today by replacing `readersDay` (vendor record rule 5), as `web/src/pages/Bills.test.tsx:16-19` does with 2026-12-15. `web/src/today.test.ts` sets the clock a calendar object reads, and nothing else of time (`:17-21`), and holds `today.ts` and three pages to no `Date` (`:120-140`).
- **What Work lists, and in which order.** Seven kinds (`server/work/items.py:75-83`). The proposals stand oldest day first and then by id, the first twenty (`:219-223`). The bills of a state are one line for each association, with their count and their total, from one statement (`_BILL_COUNTS_SQL`, `:348-354`) whose rows one function reads (`bill_rows`, `:359-376`), and a line has no day (`:389-407`). The endpoint puts the lines by their associations' names (`_in_shown_order`, `server/work/api.py:299-315`). A questionnaire is on Work only as the proposal of its draft, which holds the questionnaire it is of and its thing: a new questionnaire is no item. An item is sent with eleven names (`WorkItemOut`, `server/work/api.py:154-180`), `thing` and `total_cents` among them, and `web/src/work.test.ts` holds those names written out (work rule 4). The page draws four cells for a row (`web/src/pages/Work.tsx:191-208`): the name, which is the link; the detail, which for a line of bills is its total and for a proposal "Proposed by" and the agent (`Detail`, `:118-158`); the day, which is empty for a line of bills (`:206`); and the association. A pending proposal of a questionnaire's draft stays an item when a person finalizes that questionnaire by hand (`server/agents/tests/test_lender_demo.py:368-369`, `:390`).
- **What a call names.** `server/audit/things.py` holds a rule for every command (`RULES`, `:748-799`): `_a_bill` for `approve_vendor_bill` and `pay_vendor_bill` (`:426-438`), and `_receive_lender_questionnaire` for the questionnaire's (`:587`, `:766`). `server/work/tests/test_things.py` holds the table to every registered command (`:152-178`) and runs every command of it once, with what its entry names (`test_an_entry_of_every_command_names_what_the_table_states`, `:801`).
- **What waits, counted.** The shell shows a count beside **Work**, **Invoice inbox** and **Lender questionnaires**, from `GET /api/work/waiting`, and a page whose command changes what waits invalidates `WAITING_KEY` of `web/src/shell/waiting.ts:20` after it (look rule 4).
- **Files.** Seven tables can be taken away as files, made in `web/src/pages/reportCsv.ts`: the trial balance, the balance sheet, the income statement, the owners' balances by age, the vendors' bills by age (`payablesCsv`, `:245`), the check register (`:273`) and the general ledger. The Bills page offers no file.
- **The words.** `web/src/states.ts` holds every state's words and colour (`STATES`, `:256-276`), a bill's three states (`:31-35`), a questionnaire's four (`:62`), the words `UNPAID` and `NOT_FINISHED` (`:42`, `:50`), the class of a pill (`:284`) and a vendor's standing (`standingState`, `:314`). `web/src/commands.ts` holds two phrases for each command (`:46-218`), "Record a bill" among them (`:155`). `web/src/dates.ts` writes a day in words from its text (`dayInWords`, `:23`) and counts the whole days between two days from their texts (`daysBetween`, `:97`); it builds no calendar object, and its test refuses the word `Date` in it.
- **The by-hand form.** On `main` no screen records a bill by hand. `i2`'s spec adds the form to the invoice inbox, behind the button **Record the bill by hand**, in `web/src/pages/InvoiceInbox.tsx` or in a file `i2` may give its new parts, `web/src/pages/InvoiceInboxNextStep.tsx`: eight fields, of which seven are sent; the reading `GET /api/bill-options`, asked with `on`, which answers the associations and the vendors and is held by `server/agents/tests/test_inbox_next_step_api.py` (I2-16); two requests, `record_vendor_invoice` under the email's key and then `mark_email_recorded`; and a browser file of its own, `web/e2e-inbox/inbox-by-hand.spec.ts`, run as the last line of `make check`. Where the second request is refused or brings no answer, the form closes, the page says "The bill was recorded. The email does not name it yet.", and the email, asked again, offers **Finish this email**, which sends the second command alone. After a command with no answer the email is asked again before anything more is sent. The email's reading names the bill that stands under its key, with its id (`unlinked_bill`, or the bill of its handling).
- **The fixture.** `build_company` of `server/conftest.py:239-805` records one bill, dated 2025-01-20, approved and paid (`:411-443`), and takes in one questionnaire. Its last three commands are the vendors' records (`:746-775`), and `i2` adds three after them. `CompanyData` is at `:181-229`.
- **The gate's last lines.** `make check` ends with the first run of the browser files, the close desk's script, its own browser file and its second script (`Makefile:54-57`), and `web/src/closeDeskFiles.test.ts:72-80` holds those four as the recipe's last and the lines that run a browser to two. `i2` adds its browser file's run after them, brings that test to it, and holds the last five lines in a test of its own, `web/src/inboxFiles.test.ts`.
- **What `make check` leaves when the files named `zz-…` run**, worked out for this spec from `events.jsonl` for seed 1 at full scale, by reading the events of `assoc-001` dated on or before 2025-02-28. That association has 84 bills, 59 of them paid. `bills.spec.ts` approves and pays the one that was open, `INV-vendor-059-00003`, and `invoice-inbox.spec.ts` records `DEMO-0001`, dated 2025-03-10. So 24 bills wait to be paid, 37,864.86 together, and one to be approved, 1,250.00. The earliest of the 24 is `INV-vendor-078-00001`, dated 2025-02-02, and the two latest are `INV-vendor-020-00001` and `INV-vendor-019-00003`, both dated 2025-02-26. One of the 24 is `INV-vendor-041-00001`, of the vendor with no tax form, whose row carries a vendor's mark. There are three questionnaires, one finalized and two new, none with a return-by day.
- **What `make check` leaves at its end, with `i2` in it.** `i2`'s browser file runs after the files named `zz-…` and records one bill more by hand, `DEMO-0003`, dated 2025-03-10, 1,250.00, for the same association (`i2`'s spec, the fifth step of its walk). So the gate leaves 26 bills that wait, 40,364.86 together: 24 to pay and two to approve, 2,500.00.
- **Tests that write out an order, a row's words or a count this piece changes.** Rule 4 lists each line. The list was built twice: by the words of each page and reading, and then, for every answer this piece widens and every order it changes, by each test in every test folder that writes an item of that answer out whole, holds its names, or holds an order or a cursor; and for the demo's count by every quoted 61.
  - Server, the bills: `server/ledger/tests/test_bills_api.py` writes an item out (`:69-100`) and holds the order under a status (`:256`, `:335-343`); `test_bill_summary_api.py` holds the order under `waiting` (`:181-183`, `:190-192`, `:416-418`), the summary's names and bodies (`:254`, `:270-274`, `:286-289`, `:314-318`), and puts a function of one argument in the place of `bill_summary_row` (`:308-310`). `test_vendor_standing_api.py` hands the cursor of a page with no status to a page under `waiting` and holds the second to the first's order (`:1019-1024`), and holds the bills list to nine names of `server/ledger/api.py`, `_BILLS_SQL` and `AFTER_CURSOR_SQL` among them, each a class, a function or an assignment at the file's top (`:289-299`, `:345`). `test_vendors_names.py` holds `AFTER_CURSOR_SQL` to its exact text (`:45-49`).
  - Server, the questionnaires: `server/agents/tests/test_lender_api.py` writes an item out (`:118-129`) and a questionnaire (`:270-363`). Its orders, under `waiting` among them (`:756-761`), are of questionnaires with no return-by day.
  - Server, what is listed one by one: the ledger's nineteen commands with their roles, what moves money, a builder for each that takes an id, and 42 calls (`server/ledger/tests/test_registry.py:37-57`, `:62-82`, `:116`, `:150`, `:177-301`, `:521`); the fenced tables with the fixture's rows, 49 and 51 among them, and the references (`server/tenancy/tests/test_fence.py:34-64`, `:94-95`, `:203-210`, `:443`); what the loader leaves in every table (`server/world/tests/loading.py:115-186`); an entry of every command with what it names (`server/work/tests/test_things.py:801`, `:1088-1110`, `:1439-1440`).
  - Server, three statements that truncate a bill with what references it (`server/ledger/tests/test_document_tables.py:274`, `:277-280`; `server/ledger/tests/test_database_rules.py:347-351`). The owner's `TRUNCATE` of `lender_questionnaire` is held in a test that inserts no row (`server/agents/tests/test_lender_tables.py:313-345`).
  - Server, the work: `server/work/tests/support.py:99-119` writes an item's names; `test_totals_and_lines.py` holds the eleven names of an item (`ITEM_NAMES`, `:56-69`, held at `:544`, `:896` and `:952`, and in a test's name, `:522`), writes a line of bills out (`_line`, `:119-139`), holds the lines by their associations' names (`:339-407`, `:411-447`), and puts a function in the place of `bill_rows` whose rows hold three values (`:999-1004`). `test_items.py` writes three lines of bills out with `item(...)` (`:250-258`, `:259-267`, `:276-285`) and `test_queue.py` one (`:73-83`). The proposals' orders (`test_items.py:630-655`) are of questionnaires with no return-by day.
  - Server, the demo: seven files count its 61 steps, what a whole load executes and its last lines (`server/world/tests/test_load_demo.py`, `test_demo_year_and_packet.py`, `test_vendor_records_demo.py`, `server/agents/tests/test_lender_demo.py`, `test_report_demo.py`, `test_close_demo.py`, `test_runs_demo.py`), and `test_lender_demo.py` holds the company to exactly two questionnaires after a whole load (`:173`, `:397`).
  - Screens, how a test's requests are named: `stubFetch` finds a route by its method and its path, with no query (`web/src/test/helpers.tsx:75-76`), and `seen()` gives each request with its query (`:87-90`). In `Bills.test.tsx`, `SUMMARY` (`:30`) is both: the key of a route in fifteen places and the request `seen()` is held to in twenty.
  - Screens: `web/src/pages/Bills.test.tsx` (the summary's route and its request, `:30`; the bill and the summary it draws from, `:60-98`, `:109-127`; a row's first pill taken for its status, `:238-240`, `:1513-1521`, `:2896-2907`; the headings and whole rows, `:586-634`, `:1482-1508`; three figures, `:1433-1458`, `:1660`, `:2872-2876`; the confirmation to pay by place, `:1984-2004`, `:2045-2049`, `:2112-2117`, `:2344-2355`, `:2628-2632`, and with no pill, `:3110`); `Vendor.test.tsx:731-777`, `:829-836`; `web/src/look.test.tsx:478-682`, the whole text of the Bills page, drawn on the day the gate runs; `web/src/pills.test.tsx`; `web/src/words.test.tsx`; `Questionnaires.test.tsx` (the headings and rows, `:626-639`; the head's four names and values, found by its class, `:936-950`; every value of a list of names inside an answer sheet, four, `:1740-1744`; the form's labels in order, `:2323-2329`); `Work.test.tsx:57-71`; `web/src/work.test.ts:160-172`; `web/src/states.test.ts:53-176`, `:209`, `:379-381`; `web/src/commands.test.ts:200-210`, `:276-373`; `web/src/pages/AuditLog.test.tsx:103-155`, `:275-276`.
  - Browser: `web/e2e/zz-bills-trial-balance.spec.ts` (three figures, `:243-247`; the first row and its button, `:259-272`; the total's place in the confirmation, `:302`); `zz-vendor-records.spec.ts:401-402`, one pill on the first row; the third cell of a line of bills, empty, in `zz-waits-first.spec.ts:148-155`, `zz-rows.spec.ts:193-198`, `zz-work.spec.ts:155-160` and `zz-words.spec.ts:393-404`; three figures in `zz-words.spec.ts:565-569`; `lender-questionnaire.spec.ts:261-268`, the form filled, and `:56-67`, `:213-236`, the four things that are not printed; `zz-look.spec.ts`, 65 names (`:50-116`) and items written out for Work (`:754-769`). `zz-vendor-records.spec.ts:404-423` holds a row's button inside the card at 1440px. No browser file sets the browser's clock.
- **Already built, and so not asked for here.** The draft of this spec asked for a line that fixes the day in the Bills page's tests: `v2` wrote it (`Bills.test.tsx:16-19`), with `today()`, `readersDay` and the list's `on`. It asked that the status's pill be told from a mark in the same row: `v2` reads the row's last pill in one test (`:3034-3039`), and this piece brings the three older reads to that. `status=waiting`, the form behind its button and the lines of bills are `u4`'s; a line's total, a proposal's thing and the table of what a call names are `u5`'s. The draft's columns **Due** and **Return by** are taken out: `v2` measured the Bills table, and a list gains no column (look rule 15).
- **The gate's rules for a test** (`server/homeagent/tests/test_gate.py`): a marker `serial` stands under a comment that begins `# serial:`, and no file holds both a test that is rolled back and one that commits. A skipped test fails the gate by its count.

## Proposed Change

### 1. What a questionnaire stores

`lender_questionnaire` gains four columns, each null for a questionnaire that came without it. `LenderQuestionnaire` of `server/agents/models.py` gains the four fields after `received_date`, and three constants beside the lengths it has: `MAX_CONTACT_NAME_LENGTH = 200`, `MAX_CONTACT_EMAIL_LENGTH = 320` and `MAX_CONTACT_PHONE_LENGTH = 40`.

| Column | Type | Rule |
|---|---|---|
| `return_by` | date, null | the day the lender asks for the answers by |
| `contact_name` | text, null | 1 to 200 characters |
| `contact_email` | text, null | 1 to 320 characters |
| `contact_phone` | text, null | 1 to 40 characters |

Each of the four stands alone: a questionnaire may hold a day and no contact, a name and no phone number, or none of the four. No row that exists is written: every questionnaire taken in before reads null in all four. The table stays append-only, so none of the four can be changed once stored (questionnaire rule 1). No index is added.

**The migration**, `server/agents/migrations/0007_questionnaire_return_by.py`, numbered after `i2`'s `0006_inbox_next_step`. If another migration of this app is on `main` first all the same, this one depends on that one and takes the next number. A migration that is on `main` is never changed. The founder allows this migration, as written here.

```python
# Written by hand for docs/specs/w1-when-it-is-due.md.

from django.db import migrations, models

# `lender_questionnaire` gains four columns, each null for a questionnaire
# that came without it: the day the lender asks for the answers by, and the
# lender's contact, a name, an email address and a phone number. Adding a
# column with no default writes no row, so the table's append-only triggers
# are not asked, and every questionnaire taken in before reads null in all
# four. The checks are lengths in characters. Each says IS NULL in so many
# words: a comparison with a null is null, and a check that comes out null
# passes. The reverse drops the checks and the columns, and changes no
# other data.
CHECKS_SQL = """
ALTER TABLE lender_questionnaire
  ADD CONSTRAINT lender_questionnaire_contact_name_check
  CHECK (contact_name IS NULL OR char_length(contact_name) BETWEEN 1 AND 200);
ALTER TABLE lender_questionnaire
  ADD CONSTRAINT lender_questionnaire_contact_email_check
  CHECK (contact_email IS NULL OR char_length(contact_email) BETWEEN 1 AND 320);
ALTER TABLE lender_questionnaire
  ADD CONSTRAINT lender_questionnaire_contact_phone_check
  CHECK (contact_phone IS NULL OR char_length(contact_phone) BETWEEN 1 AND 40);
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE lender_questionnaire
  DROP CONSTRAINT lender_questionnaire_contact_phone_check;
ALTER TABLE lender_questionnaire
  DROP CONSTRAINT lender_questionnaire_contact_email_check;
ALTER TABLE lender_questionnaire
  DROP CONSTRAINT lender_questionnaire_contact_name_check;
"""


class Migration(migrations.Migration):
    dependencies = (("agents", "0006_inbox_next_step"),)

    operations = (
        migrations.AddField(
            model_name="lenderquestionnaire",
            name="return_by",
            field=models.DateField(null=True),
        ),
        migrations.AddField(
            model_name="lenderquestionnaire",
            name="contact_name",
            field=models.TextField(null=True),
        ),
        migrations.AddField(
            model_name="lenderquestionnaire",
            name="contact_email",
            field=models.TextField(null=True),
        ),
        migrations.AddField(
            model_name="lenderquestionnaire",
            name="contact_phone",
            field=models.TextField(null=True),
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
    )
```

The fence, the triggers and the grants of the table are those `0002` gave it, and cover the new columns: a policy and a trigger are the table's, and the app role's `SELECT` and `INSERT` are the table's.

### 2. The command that takes a questionnaire in

`receive_lender_questionnaire` gains four optional fields. Its roles, its references, its refusals and its result are as they are. Who may call it does not change: `admin`, `manager` and `accountant`, and the system actor.

| Field | Type | Rule |
|---|---|---|
| `return_by` | `IsoDate`, or left out | a day written YYYY-MM-DD |
| `contact_name` | text, or left out | 1 to 200 characters |
| `contact_email` | text, or left out | 1 to 320 characters, and an email address by Django's `validate_email`, the rule the registry's `Email` checks by (`server/actions/registry.py:200-205`, `:224`). It is stored as it was typed and is not put in lower case: nothing signs in with it |
| `contact_phone` | text, or left out | 1 to 40 characters |

A field outside its rule ends `validation_error`, as the five do: `payload.contact_email: email_invalid` for a text that is no address. Like every string of a payload each is stripped of the white space at its two ends, and nothing inside it is changed. A field sent as an empty text is refused; the form sends no field for an empty box. The handler stores the four with the five. Nothing compares `return_by` with `received_date`: a form can arrive after the day it names, and it is stored as it came.

**The three types** are written in the command's own file, beside `LenderName` (`:31`). The registry's own check, `_valid_email`, is private to its file and puts the address in lower case (`server/actions/registry.py:200-205`), so this file writes its own, with the same code and the same words:

```python
def _an_address_as_typed(value: str) -> str:
    """An email address by Django's rule, kept as it was typed."""
    try:
        validate_email(value)
    except DjangoValidationError:
        raise PydanticCustomError("email_invalid", "is not an email address") from None
    return value


ContactName = Annotated[str, Field(min_length=1, max_length=MAX_CONTACT_NAME_LENGTH)]
ContactEmail = Annotated[
    str,
    Field(min_length=1, max_length=MAX_CONTACT_EMAIL_LENGTH),
    AfterValidator(_an_address_as_typed),
]
ContactPhone = Annotated[str, Field(min_length=1, max_length=MAX_CONTACT_PHONE_LENGTH)]
```

**An earlier call's hash.** The payload leaves each of the four out of what it dumps when the field is null, so that what is stored and hashed for a call that sends none of them is the five fields of today, byte for byte:

```python
LATER_FIELDS = ("return_by", "contact_name", "contact_email", "contact_phone")


class ReceiveLenderQuestionnairePayload(CommandPayload):
    ...
    return_by: IsoDate | None = None
    contact_name: ContactName | None = None
    contact_email: ContactEmail | None = None
    contact_phone: ContactPhone | None = None

    @model_serializer(mode="wrap")
    def _as_stored(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """What is stored and hashed. A field this payload gained after
        calls were stored is left out when it is not given, so that the
        hash of an earlier call is the one stored for it."""
        dumped = handler(self)
        for name in LATER_FIELDS:
            if dumped.get(name) is None:
                dumped.pop(name, None)
        return dumped
```

- `execute` dumps the validated payload and hashes the dump (`server/actions/execute.py:114-115`), and an approval validates a stored payload and dumps it the same way (`server/actions/commands/approve_proposal.py:109`, `:126`). Both go through this serializer, so the key's hash, an audit entry's payload and a proposal's payload all hold a field only where it was given.
- A field sent as null is the same call as one that leaves it out.
- The rule is in the payload's own file. `server/actions/` is not changed.
- **Only the request's schema is held.** What the API takes is read from the payload's fields, so `make types` gives `web/openapi.json` and `web/src/api/schema.d.ts` the four as optional names of the request. With the serializer the schema of what the payload writes out is a bare object; nothing of the product reads that schema, and no test of this piece holds it.
- So the demo's 53rd step replays on a copy that holds it, the eval's keys hash as they did, and a form left as it is today sends what it sent.

`web/src/api/commands.typecheck.ts` gains one valid call that holds the four, after the calls of the command that are there.

**What a call names** is as it is: the lender's name, the home and the questionnaire the result made (`server/audit/things.py:587`). The rule reads neither the day nor the contact, so a row of Work or of the Audit log shows neither.

**What waits.** A questionnaire that is taken in waits, with the four or without, and the page invalidates `WAITING_KEY` after it as it does today. This piece adds no invalidation.

### 3. The questionnaires' readings, and their order

Both readings need a staff session and no role, run inside the company's fence and write nothing, as today.

- **An item of the list** (`QuestionnaireItemOut`) gains `return_by`, a day or null, after `received_date`.
- **One questionnaire** (`QuestionnaireDetailOut`) gains `return_by` and `contact`, an object of three names, `name`, `email` and `phone`, each a text or null. The object is always there.
- Nothing the readings send for a contact is ever set as HTML in a page.

**The order.** Under `status=waiting`, and under `new`, `drafted` and `needs_person`, the statuses of `QUESTIONNAIRES_NOT_FINISHED`, the list stands by return-by day, the earliest first. Questionnaires with no return-by day stand after all that have one. Two with one day, and those with none, stand among themselves as they stand today: the one taken in last first, and then the largest id. With no status and under `finalized` the list is as it is today, whole: a finished questionnaire is not due.

So a company whose questionnaires hold no return-by day reads every list in the order it reads today.

- The order is `return_by IS NULL, return_by, created_at DESC, id DESC`. A function of `server/agents/api.py`, `page_due_first`, gives a page of it, as `page_newest_first` gives a page of the other.
- Its cursor is the unpadded base64url of the compact JSON array `[return_by, timestamp, id]`, where `return_by` is the day as text or null. After a cursor that holds a day come the rows with a later day, the rows with that day that follow it by time and id, and the rows with none. After a cursor that holds null come the rows with none that follow it by time and id.
- A cursor of the other order answers 422, as a cursor that does not decode does: a cursor of three parts given to a list of today's order, and one of two parts given to a list of this order.
- The order reads the time a questionnaire was taken in only where the list reads it today, to part two rows the day does not part. It reads no date of today.
- The list asks the database as often for a page of two as for a page of fifty, as today (work rule 6). The count beside **Lender questionnaires** is the number of `status=waiting` and is not changed: an order changes no count.

### 4. A bill's due day: the table

**`vendor_bill_due_day`** (`VendorBillDueDay`, in `server/ledger/models.py`): a due day a person gave a bill. It has the base columns an approval has: `id` (uuid, by `UUID7`), `created_at`, `company_id` and `association_id`.

| Column | Type | Rule |
|---|---|---|
| `bill_id` | uuid | same-company reference to `vendor_bill`, and of the row's own association. `DO_NOTHING`, as an approval's `bill` is (`server/ledger/models.py:462-465`) |
| `due_date` | date | the day the bill is due |
| `recorded_by_type`, `recorded_by_id` | text; uuid, null | the actor that recorded it. The id is null exactly when the type is `system` |

- Append-only for every role, the owner role included, by the function the ledger's first migration made, `ledger_append_only()`, as an approval and a payment are (`server/ledger/migrations/0004_vendor_payments.py:78-97`).
- Fenced by company with `FORCE`.
- No unique key beyond the table's own: a bill may have several rows, and the row recorded last stands (part 6).
- `vendor_bill` is not altered. No column is added to it and no row of it is written.

**The migration**, `server/ledger/migrations/0008_bill_due_day.py`, numbered after the ledger's latest, `0007_year_end`. Neither `i2` nor `n1` adds a migration to this app. The founder allows this migration, as written here.

```python
# Written by hand for docs/specs/w1-when-it-is-due.md.

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

# Rule 8: a due day stays inside one association. The bill belongs to the
# row's own association, on top of the two-column same-company constraints.
# The key it points at is the one 0004 gave vendor_bill.
SAME_ASSOCIATION_SQL = """
ALTER TABLE vendor_bill_due_day
  ADD CONSTRAINT vendor_bill_due_day_bill_id_same_association
  FOREIGN KEY (company_id, association_id, bill_id)
  REFERENCES vendor_bill (company_id, association_id, id);
"""
SAME_ASSOCIATION_REVERSE_SQL = """
ALTER TABLE vendor_bill_due_day
  DROP CONSTRAINT vendor_bill_due_day_bill_id_same_association;
"""

# The actor's id is null exactly when the actor is the system.
CHECKS_SQL = """
ALTER TABLE vendor_bill_due_day
  ADD CONSTRAINT vendor_bill_due_day_recorded_by_id_check
  CHECK ((recorded_by_type = 'system') = (recorded_by_id IS NULL));
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE vendor_bill_due_day
  DROP CONSTRAINT vendor_bill_due_day_recorded_by_id_check;
"""

# Append-only, like an approval and a payment: a due day that was recorded
# stays, and a newer one is a new row. The triggers reuse
# ledger_append_only() from 0001 and raise for every role, the owner role
# included.
APPEND_ONLY_SQL = """
CREATE TRIGGER vendor_bill_due_day_immutable
  BEFORE UPDATE OR DELETE ON vendor_bill_due_day
  FOR EACH ROW EXECUTE FUNCTION ledger_append_only();
CREATE TRIGGER vendor_bill_due_day_no_truncate
  BEFORE TRUNCATE ON vendor_bill_due_day
  FOR EACH STATEMENT EXECUTE FUNCTION ledger_append_only();
"""
APPEND_ONLY_REVERSE_SQL = """
DROP TRIGGER vendor_bill_due_day_no_truncate ON vendor_bill_due_day;
DROP TRIGGER vendor_bill_due_day_immutable ON vendor_bill_due_day;
"""

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT.
GRANTS_SQL = """
REVOKE UPDATE, DELETE, TRUNCATE ON vendor_bill_due_day FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = """
GRANT UPDATE, DELETE ON vendor_bill_due_day TO homeagent_app;
"""


class Migration(migrations.Migration):
    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("ledger", "0007_year_end"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="VendorBillDueDay",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        db_default=django.db.models.functions.uuid.UUID7(),
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(
                        db_default=django.db.models.functions.datetime.Now()
                    ),
                ),
                ("due_date", models.DateField()),
                ("recorded_by_type", models.TextField()),
                ("recorded_by_id", models.UUIDField(null=True)),
                (
                    "association",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="tenancy.association",
                    ),
                ),
                (
                    "bill",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        to="ledger.vendorbill",
                    ),
                ),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="accounts.company",
                    ),
                ),
            ],
            options={"db_table": "vendor_bill_due_day"},
        ),
        migrations.AddConstraint(
            model_name="vendorbilldueday",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("recorded_by_type__in", ["staff", "agent", "system"])
                ),
                name="vendor_bill_due_day_recorded_by_type_check",
            ),
        ),
        *company_unique("vendor_bill_due_day"),
        *same_company_fk("vendor_bill_due_day", "association_id", "association"),
        *same_company_fk("vendor_bill_due_day", "bill_id", "vendor_bill"),
        migrations.RunSQL(
            sql=SAME_ASSOCIATION_SQL, reverse_sql=SAME_ASSOCIATION_REVERSE_SQL
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *enable_rls("vendor_bill_due_day"),
    )
```

The build runs `manage.py makemigrations --check --dry-run` once in `tools`, for both migrations, and writes what it printed in its progress file: the models and the migrations must say the same, and where that command asks for an operation this text lacks, the build stops and reports.

**What the reference does to three statements of two tests that truncate.** PostgreSQL refuses to truncate a table that another table references, before it asks any trigger, unless the statement names that other table too. Two tests of the ledger reach a trigger of `vendor_bill` by naming every table that references it (`server/ledger/tests/test_document_tables.py:274`, `:277-280`; `server/ledger/tests/test_database_rules.py:347-351`), and `i2` adds `email_handling` to the three statements. Each of the three names `vendor_bill_due_day` as well (rule 4). Every other truncate of the server's tests that names `vendor_bill` ends with `CASCADE`, is the app role's, or is held to any error of the database, and passes as it is: with `CASCADE` the new table is truncated too and its own trigger refuses with the same words.

### 5. The command that records a due day

`record_vendor_bill_due_day`, in `server/ledger/commands/record_vendor_bill_due_day.py`, registered by one name more at the end of the list of `server/ledger/commands/__init__.py:9-29`. No other file under `server/ledger/commands/` changes: `record_vendor_invoice`, `approve_vendor_bill` and `pay_vendor_bill` are as they are, and none reads a due day. The new file imports nothing of `vendors`, as the test that holds every file of that folder asks (vendor record rule 6).

| | |
|---|---|
| Payload | `bill_id`, `due_date` (`IsoDate`) |
| Result | `due_day_id` |
| Roles | `admin`, `manager`, `accountant`: the roles that record an invoice |
| `moves_money` | no |
| `agent_may_execute` | as it is by default: an agent's call follows the level set, and ends `proposed` at `suggest`, the level a command starts at |
| `references` | the bill |
| `association_of` | the bill's association |

The handler reads the bill, refuses `due_before_invoice` where `due_date` is before the bill's `invoice_date`, and inserts one row with the bill's association and the caller. It takes no lock and posts nothing: no journal entry, no line, no balance. It refuses nothing else of its own: a bill in any state may be given a due day, also one in a closed month, since nothing is posted. A call ends `executed`, or `validation_error`, `not_found` for a bill that is not the company's, `denied_permission`, or `rejected_invalid` with `due_before_invoice`, which answers 409 over HTTP as every code without a status of its own does (`server/actions/api.py:28`, `:52-53`).

**The phrases** (look rule 11), in `web/src/commands.ts`, in the order of the names, after `record_owner_payment` and before `record_vendor_insurance` (`:147`, `:151`):

| Name | Proposed | Done |
|---|---|---|
| `record_vendor_bill_due_day` | Record a bill's due day | Recorded a bill's due day |

**What a call names** (work rules 2 and 10). `server/audit/things.py` gains one rule, `_a_bill_due_day`, in `RULES` beside `_a_bill`: the kind `bill`; the bill of `bill_id`, read: its vendor's `name`, its `invoice_number` and its `amount_cents`; and `day`, the payload's `due_date`, read by the module's own `_day`. It has no target, as a bill has no page of its own. It is one function that is asked twice and reads no row for itself. So two due days recorded for one bill read apart in the Audit log, by their days. The test that holds the table to every registered command passes with it, and the test that runs every command of the table gains this one (rule 4).

**What waits.** A due day changes no bill's state and no count of what waits, so nothing invalidates `WAITING_KEY` for this command.

### 6. A bill's due day: one rule

`server/ledger/due.py`, new, is the one place. It imports nothing of an API.

```python
# The terms a bill has when none were given for it: the days from its
# invoice day to its due day. A setting, written here once.
DEFAULT_TERMS_DAYS = 30
# The last day a date can hold.
LAST_DAY = datetime.date.max


def due_day(invoice_date: datetime.date, stored: datetime.date | None) -> datetime.date:
    """A bill's due day: the day stored for it, and where none is stored
    its invoice day plus the default terms."""


def is_overdue(status: str, due: datetime.date, on: datetime.date) -> bool:
    """Whether a bill is overdue on a day: it waits, which is that its
    status is `open` or `approved`, and the day is after its due day."""
```

- **The day stored for a bill** is the `due_date` of the row of `vendor_bill_due_day` recorded last for it, which is the one with the greatest `id`: an id is time-ordered, and no `created_at` is read. A later row stands in the place of an earlier one whatever the two days are.
- **With no row** the due day is the invoice day plus `DEFAULT_TERMS_DAYS`. Where that sum is past the last day a date can hold, it is that last day.
- **Overdue** is a bill that waits whose due day is before the day handed in. A bill due on that day is not overdue, and a paid bill never is.

**For a statement.** The module gives the same rule for a statement that names the bill `b`: one join, which is a constant, and three functions, each of which builds its text when it is asked, as `not_good_sql()` of `server/vendors/standing.py:187-201` does. `ledger_status` is `server/ledger/status.py`, imported as a module.

```python
# The day stored for the bill `b`, as `due.due_date`: that of the row
# recorded last, or null where the bill has none.
BILL_DUE_JOIN = """
LEFT JOIN LATERAL (
  SELECT dd.due_date
  FROM vendor_bill_due_day dd
  WHERE dd.bill_id = b.id
  ORDER BY dd.id DESC
  LIMIT 1
) due ON TRUE
"""


def bill_due_sql() -> str:
    """The due day of the bill `b`, for a statement that holds
    BILL_DUE_JOIN: `due_day` as an expression."""
    return (
        "COALESCE(due.due_date, "
        f"LEAST(b.invoice_date + {DEFAULT_TERMS_DAYS}, DATE '9999-12-31'))"
    )


def bill_due_stored_sql() -> str:
    """Whether a day is stored for the bill `b`, for such a statement:
    false where its due day is the default."""
    return "(due.due_date IS NOT NULL)"


def bill_overdue_sql() -> str:
    """The condition "overdue on the day handed in", for a statement that
    holds BILL_DUE_JOIN and the joins of `ledger/status.py`: `is_overdue`
    as a condition. It begins with AND, as the fragments of a bill's
    state do, and takes the day as one parameter each time it stands in
    a statement. It is made of BILL_WAITING_SQL and `bill_due_sql()`,
    both read when it is asked, and of no condition of its own."""
    return f"{ledger_status.BILL_WAITING_SQL} AND {bill_due_sql()} < %s"
```

- Nothing that holds the rule is built when a module is loaded. The list's, the summary's and the queue's statements are texts with places, and the places are filled when a request is answered.
- A test holds the expression and the condition to the two functions for bills in every state, as `server/work/tests/test_one_rule.py` holds `BILL_STATUS_SQL` to `bill_status`.
- No other file works a due day out from an invoice day. W1-15 reads the sources for the setting's name and for the table's.

**No clock.** No function of the module reads a date of today: not `date.today`, not `timezone.now`, not `CURRENT_DATE`, not `now()`. A caller hands the day in, and every test hands in a fixed day.

**Who asks the rule.** The bills list, the bills' summary and Work's queue (parts 7 and 8), and no other reading in this piece. Each imports the module, `from ledger import due`, and calls `due.bill_due_sql()`, `due.bill_due_stored_sql()` and `due.bill_overdue_sql()` when it is asked. None imports one of the three names for itself. So a change to the rule reaches all three readers, and a test that puts another function in the place of `due.bill_due_sql`, once, on the module, changes what the list, the summary and the queue answer: the condition for overdue calls `bill_due_sql()` by its name in the module (W1-15). The reading for the by-hand form reads `due.DEFAULT_TERMS_DAYS` the same way. Work rule 2 names the module ("Text proposed for `CLAUDE.md`").

### 7. The bills' readings

Each still needs a staff session and no role, runs inside the company's fence and writes nothing. Neither reads a `created_at`, a `posted_at`, an audit entry or a date of today (Bills page rule 7).

**`GET /api/associations/{association_id}/bills`.**

- An item (`BillOut`) gains two names after `invoice_date`. `due_date` is a day and is always there: the stored day or the default. `due_stored` is true where a day is stored for the bill, and false where `due_date` is the default.
- One statement still names `vendor_bill`. `_BILLS_SQL` stays one text with places, and gains places for the join, the day, whether it is stored, and the order. `list_bills` fills them when it is asked, with `due.BILL_DUE_JOIN`, `due.bill_due_sql()` and `due.bill_due_stored_sql()`.
- The nine names the bills list is made of stay what they are, each a class, a function or an assignment at the top of `server/ledger/api.py`, `_BILLS_SQL` and `AFTER_CURSOR_SQL` among them: an existing test finds them by name and holds their number (`server/ledger/tests/test_vendor_standing_api.py:289-299`, `:345`).
- `AFTER_CURSOR_SQL` keeps its exact text as well, the condition of the order by invoice day: a second test holds that text, and holds a vendor's own bills to use it (`server/ledger/tests/test_vendors_names.py:45-49`). The cursor of the order by due day has a condition of its own, under another name, and every other thing the list gains has a name of its own.
- The statement that reads the vendors' standing under `on` is as it is.
- **The order.** Under `status=waiting`, `open` or `approved` the list stands by due day, the earliest first, and then by id, the smallest first. Under `paid` and with no status the order is as it is today, newest invoice day first: a paid bill is not due.
- **The cursor** under the order by due day is the unpadded base64url of the compact JSON array `["due", day, id]`. After it come the bills whose due day and id follow it. A cursor of the other order answers 422: one of two parts under `waiting`, `open` or `approved`, and one of three parts under `paid` or with no status.
- With no row in `vendor_bill_due_day` the order by due day is the order by invoice day, the oldest first.
- The list's `on` is the day of the vendors' standing and stays that alone: the due day is no matter of the day asked.

**`GET /api/associations/{association_id}/bills/summary`** gains one parameter, `on` (a day, optional), and one name, `overdue`.

- With `on`: `overdue` is `{count, amount_cents}`, the bills that are overdue on that day by the one rule and what they come to.
- Without `on`: `overdue` is null, and the statement is the one of today.
- `open`, `approved` and `waiting` are as they are, with `on` and without.
- An `on` that is no day answers 422.
- One statement still counts and sums: with `on` it gains the join and two more figures, filtered by `due.bill_overdue_sql()`, which is read when the summary is asked, with the day as a parameter of each.
- `bill_summary_row(association_id, on=None)` keeps being called with the association alone where no day is asked, since an existing test puts a function of one argument in its place. `BillSummaryRow` gains `overdue_count` and `overdue_cents` as its last two names, each with a default of null, so that the existing tests that build one of four are not changed.
- The overdue bills are among those that wait, so their sum is no larger than `waiting`'s, and the rule that answers 500 for a figure too large holds it with no change.

A vendor's own bills (`GET /api/vendors/{vendor_id}/bills`), the check register, the general ledger and the statement of the vendors' bills by age are as they are, and so are the seven files `b1` makes of a table: no due day goes into any of the seven.

### 8. Work's queue

`GET /api/work/queue` takes no day, and nothing in it counts what is overdue. `GET /api/work/board` and `GET /api/work/waiting` take no day either and answer what they answer today.

**An item gains `due`**, a day or null: the day the item is due by. It is the twelfth name of `WorkItemOut`, after `total_cents`, and `web/src/work.test.ts` writes it out with the others (work rule 4).

| Item | `due` |
|---|---|
| a line of bills, `bill_to_approve` or `bill_to_pay` | the earliest due day among the bills the line stands for, by the one rule |
| a proposal that a `QuestionnaireDraft` names | that questionnaire's `return_by`. Null where it has none, and null where the questionnaire is finalized, which a person can do by hand while the draft's proposal still waits |
| every other item | null |

**The order.**

- The lines of bills of a kind stand by `due`, the earliest first, and two with one day by the association's name, as all stand today. `_in_shown_order` of `server/work/api.py` puts them so, by the day each line holds and the names it reads already.
- The proposals stand with those that have a `due` first, the earliest first, and then, as today, by the day proposed and by id. So a list of proposals none of which has a `due` reads in the order it reads today. The first twenty are the first twenty of this order.
- Every other kind is as it is.

**Where the values come from.**

- The one statement that counts and sums the bills of a state by association (`_BILL_COUNTS_SQL`) gains places for `due.BILL_DUE_JOIN` and for `min` of `due.bill_due_sql()`, filled where `bill_rows` fills the others (`server/work/items.py:368-370`), so that a line's count, its total and its first due day are of the same bills. `bill_rows`, the one place its rows are read, gives four values for a line where it gives three: the first due day is the fourth. The board and the count of the shell read that function too, and use what they use today.
- The proposals' statement (`_first_proposals`, `:219-223`) reads the return-by day by a subquery through the draft and orders by it, nulls last. The subquery keeps a questionnaire only where it is not finished, by `questionnaires_not_finished()` of `server/agents/api.py`, the one rule (work rule 2). So a proposal left behind by a questionnaire a person finalized holds no `due` and stands among those with none. It is still one statement.
- So the queue, the board and the count of the shell ask the database as often as they ask today, and the number does not grow with the associations, the bills or the proposals (work rule 6). Nothing here writes a row.

A proposal's thing and its target are as they are: the thing of a questionnaire's proposal names the lender and the home, and neither the day nor the contact.

### 9. The fixture

`build_company` of `server/conftest.py` gains one command as the admin, after those it then runs, which are `i2`'s three: `record_vendor_bill_due_day` for the first association's one bill, with the due day 2025-02-04, fifteen days after its invoice day. `CompanyData` gains `bill_due_day_id`, and the docstring of `two_companies` says so. So the fenced table holds a row for each company, and the fence test knows it (rule 4). The fixture's questionnaire is as it is, with none of the four.

### 10. The day, the mark and the words

**The day** is `today()` of `web/src/today.ts`: the reader's own day, read through `readersDay` of `web/src/times.tsx` (vendor record rule 5, look rule 12). This piece adds no second way. The Bills page reads it already; the Lender questionnaires page and Work come to read it. No file of this piece builds a calendar object, and neither `today.ts` nor `times.tsx` is changed.

**The mark.** Where the page's day is after a due day or a return-by day and the thing still waits, the row carries the amber pill "Overdue". A thing due on the page's day carries none. A bill that is paid and a questionnaire that is finalized carry none, whatever their day. No count of days stands in a row.

**Where the mark stands** (look rule 15). Under the day it is about, a block of its own, in the cell that holds that day. It is narrower than a day in words, so it widens nothing. No list gains a column for it.

**In the one table** (look rule 5). `web/src/states.ts` gains:

| In `states.ts` | What it holds |
|---|---|
| `DUE`, in `STATES` as `due` | one state, `overdue`: "Overdue", amber |
| `dueState(day, on, waits)` | the state of a thing that is due: `DUE.overdue` where `waits` is true and `daysBetween(day, on)` of `web/src/dates.ts` is above zero; none otherwise, a null day and a text that is no day among them |

Amber says that a person must act. So `STATES` holds one state more than it then holds. No page writes "Overdue" or the class of its pill: each asks `dueState` and `pillClass`. The word also names the summary's fourth figure, as "To approve" names its second.

**The terms in words.** `web/src/dates.ts` gains one function, `termsInWords(days, stored)`, beside `daysBetween`. For a bill, `days` is what `daysBetween` gives its invoice day and its due day (`:97`), a number or null, and `stored` is the reading's `due_stored`.

| The day is | The days from the invoice day to the due day | Words |
|---|---|---|
| stored | one or more | "Net " and the number: "Net 15", "Net 30" |
| stored | none | "Due on receipt" |
| the default | any number that is not below zero | the words a stored day of that many days has, a comma and "the default": "Net 30, the default" |
| either | below zero, or null | none: the page writes no terms |

- **A day that is assumed says so.** A bill whose day nobody gave reads "Net 30, the default", and a bill a person gave thirty days reads "Net 30". The mark "Overdue" stands on either.
- The terms are no stored thing and no figure of the server: the page writes them from the two days and the one truth value the server sent. The number is counted from the two days and is written nowhere in a page, so a changed setting changes the words.
- The file still builds no calendar object, and its source still holds no `Date`.

**Where the words come from.** A state's words and a pill's class from `web/src/states.ts`. A command's phrase from `web/src/commands.ts`. A day in words and the terms from `web/src/dates.ts`. The names of the fields and of the columns are the pages' own, as every page's are: "Due", "Return by", "Lender's contact", "First due". The words "the default" are written once, in `termsInWords`: the by-hand form's line asks it with the server's number of days and `stored` false.

**How a test fixes the day.**

- A page test puts a fixed day in the place of today by replacing `readersDay`, by the lines `web/src/pages/Bills.test.tsx:16-19` has, with 2026-12-15 (vendor record rule 5). Every day a test hands in, sets or asserts is a fixed day.
- `web/src/pages/Questionnaires.test.tsx`, `Work.test.tsx`, `web/src/look.test.tsx`, `web/src/pills.test.tsx` and `web/src/words.test.tsx` gain the same lines: each draws a page of this piece, and a mark that hung on the day the gate runs would make a test hang on it.
- So the words test's rule holds as it is: a page drawn for a reader in Los Angeles and for one in Kolkata reads the same, a time of day apart. A day a page shows in words is one the server sent, and the terms come from two such days and the one truth value sent with them.
- What two zones do to the mark is held by a test of its own, in a new file that replaces nothing, `web/src/dueDay.test.tsx`. It sets the clock a calendar object reads and nothing else of time, as `web/src/today.test.ts:17-21` does: at the last second of 2026-12-15 in Los Angeles a bill due on 2026-12-15 carries no mark; under `zoneForThisTest("Asia/Kolkata")`, where that second is of 2026-12-16, it carries "Overdue".
- The browser file sets the browser's own clock, with `page.clock` of Playwright, to a stated moment in the zone the file names. No browser file sets a clock today.

### 11. The Bills page

`web/src/pages/Bills.tsx`. Nothing the server sends is set as HTML.

- **What it asks.** The list is asked as it is, with `on`. The summary is asked with `on` too. The day is read once in the function that asks both (`:1109-1150`), so the summary and the list's first page are of one day. A later page of the list reads the day when it is asked, as today. The cash is as it is. The page reads no `on` from its address.
- **Which day a mark is of.** A row's mark is of `today()` as the row is drawn. So around midnight the figure and the marks can be of two days until the page is loaded again ("Known limits").
- **A row gains no cell.** The table fills its card at 1440px, and a cell more would put the row's button out of view (look rule 15). The first cell of the bill, which holds the invoice day, comes to hold, each a block of its own:
  1. the invoice day in words, as today, on one line;
  2. the due day in words, on one line;
  3. the terms, quiet, in `span.terms`: "Net 15" for a stored day, "Net 30, the default" for an assumed one;
  4. for a bill that waits and is overdue on the page's day, the pill.
- The column's heading reads "Invoice date" and, on a line of its own under it, "Due".
- **The terms alone may break between their words.** The cell keeps its text on one line (`web/src/styles.css:1249-1252`), and the rule for `span.terms` lets that one block break. "Net 30, the default" and "Due on receipt" are both longer than a day in words, and their longest word is shorter than one. So the cell asks for no more width than its widest day, the column is as wide as it is today, and where the table fills its card the terms of an assumed day can stand on two lines. Every bill of the world reads "Net 30, the default", so the browser test that measures the table at 1440px measures the longest terms there are (W1-38).
- A paid bill shows its two days and its terms and no pill.
- Every other cell of a row is as it is: the vendor's name with its mark under it, the status with its one pill, the button.
- **The figures** are four: "Unpaid", "To approve", "To pay" and "Overdue", each with its amount and its count of bills. The fourth is the summary's `overdue`, and reads "0.00" and "0 bills" where nothing is overdue.
- **The order** is the server's. Under "Unpaid", "To approve" and "To pay" the bill due first stands first; under "Paid" and "All" the newest invoice stands first, as today.
- **The confirmation to pay** gains one column, **Due**, after **Invoice number**: the due day in words, under it the terms as the list writes them, and under them the pill where it applies. The row of the total gains an empty cell there. That table has five or six columns and room for one more. A browser test holds it inside its card at 1440px at its widest, which is several bills paid by bank transfer: seven columns with this one, a field in each row, and a vendor's mark beside a name (`:848-869`).
- **The confirmation to approve is as it is.** A due day says when to pay, and an approval pays nothing: what is confirmed there is that the bills are right.
- **It marks and does not block.** The buttons are enabled and disabled as they are, the payloads are those of today, and the page sends what it sends, one command at a time (Bills page rule 1). No command of the ledger reads a due day.
- **What waits** is as the page has it: it invalidates `WAITING_KEY` after a run of approvals or payments, and for nothing of this piece.
- **No file.** The page offers none today and gains none.

### 12. The Lender questionnaires page

`web/src/pages/Questionnaires.tsx`. A contact's name, its email address and its phone number are text and are shown as text, character for character. The email address is no link.

- **The list gains no column.** Its first cell, which holds the day received, comes to hold, each a block of its own:
  1. the day received in words, as today;
  2. the return-by day in words, or the words "No day given";
  3. for a questionnaire that is not finalized and is overdue on the page's day, the pill.
- The column's heading reads "Received" and, on a line of its own under it, "Return by".
- **The opened questionnaire.** Its head is as it is: the lender's name and the four names under it, on the page and inside an answer sheet. The return-by day and the contact stand in an element of their own, `dl.questionnaire-return`, a list of two names:
  - **Return by**: the day in words and, after it, the pill where it applies; or "No return-by day was given."
  - **Lender's contact**: the name, the email address and the phone number that are there, each on a line of its own; or "No contact was given." where all three are null.
- **Where the element stands.** For a questionnaire that is not finalized, directly after the head. For a finalized one, directly before the answer sheet and outside `div.answer-sheet`: the person who is to send the sheet reads first whom it goes to. It then stands above the lender's name, since that heading is part of the head inside the sheet (`:953`, `:982-983`). A finalized questionnaire shows its return-by day and no pill.
- **On no sheet and on no paper.** `div.answer-sheet` holds what it holds today and nothing of the two. One rule of the style sheet's block for paper hides the element, as the five things around the sheet are hidden (part 16). So an answer sheet prints as it does.
- **The form**, behind its button as it is, gains four fields after **Received**, under one line, "The next four fields are optional.":
  - **Return by**, a date field;
  - **Contact name**, 200 characters;
  - **Contact email**, an email field of 320 characters;
  - **Contact phone**, 40 characters.
- The form's first field, the place the keyboard goes to, its buttons and its closing are as they are (look rule 14).
- No label of the four holds the word "Lender" or "Received", so that a field found by either label is still found alone. "Lender's contact" is a name of the opened questionnaire's list and no label of a field.
- **What it sends.** The payload holds the five of today and, of the four, those that are filled. A form whose four are empty sends the payload of today under the key of today. After a questionnaire is taken in the four are emptied with the lender, the day and the questions.
- The server decides. A refusal reads as the page reads one today.
- The request of the list is as it is, and the order is the server's: under "Not finished" and under each state that is not finished, the questionnaire to return first stands first.
- The count beside **Lender questionnaires** and what the page invalidates are as they are.

### 13. Work

`web/src/pages/Work.tsx`. The page asks what it asks. A row's four cells stay, and its first, second and fourth are as they are: the link with a proposal's phrase and its thing, the detail, the association. Where an item holds a `due`, the row's third cell, the day's, gains:

| Item | The third cell today | With a `due` |
|---|---|---|
| a line of bills | empty | "First due " and the day in words; under it the pill, where the page's day is after it |
| a proposal of a questionnaire's draft | the day it was proposed | that day; under it, a block of its own, "Return by " and the day in words; under that the pill, where the page's day is after it |

So a line of bills shows, in order: its count, which is the link, as "24 bills to pay"; what its bills come to; the day its first bill is due, with the mark where that day is past; and its association. An item on Work waits, so `dueState` is asked with `waits` true. A proposal left behind by a questionnaire a person finalized holds no `due` (part 8), so nothing finished is marked. On a line of bills the pill says that the bill due first is overdue, and no more: the line counts nothing overdue, and does not say whether that day is stored or the default. An item with no `due` is drawn as it is.

### 14. The form that records a bill by hand

`i2`'s form in the invoice inbox, as its spec gives it, in `web/src/pages/InvoiceInbox.tsx` or in the file `i2` may give its new parts, `web/src/pages/InvoiceInboxNextStep.tsx`. The places are found by what they hold.

- **The field.** **Due**, a date field, optional, after **Invoice date**, of the height its neighbours have (look rule 15). Beside it, one line, which says before a day is typed what an empty field means: "Leave empty for Net 30, the default: due 30 days after the invoice date."
- **The number is the server's**, in that line and in every other sentence of this part. `GET /api/bill-options` gains one name, `default_terms_days`, which is `DEFAULT_TERMS_DAYS` of `server/ledger/due.py`. The line's terms are what `termsInWords` gives that number with `stored` false, and the page writes no number of its own.
- **Before anything is sent.** Where **Due** holds a day before **Invoice date** the page says "The due day cannot be before the invoice date." and sends nothing.
- **The due day is the bill's.** It is sent whenever the bill was recorded, whatever became of the command that has the email name its bill.
- **What "Record bill" sends**, one request at a time:
  1. `record_vendor_invoice`, with the seven fields, under the email's `bill_key`, as `i2` sends it. Its payload holds no due day.
  2. When that is carried out or answered as a replay, `mark_email_recorded`, as `i2` sends it.
  3. Where **Due** holds a day, `POST /api/commands/record_vendor_bill_due_day`, with the bill the first command's result names and the day, under the key `keyFor` gives the person, the command and the bill. It is sent once the second is answered, whatever the answer: carried out or refused. Where the second brought no answer it is sent once the email has been asked again, as `i2` asks it (Bills page rule 5).
  4. Then the readings `i2` asks again, each once for the run, and its one invalidation of `WAITING_KEY` for the run. Where the email was asked again before the third command, it is not asked a second time. The third command changes nothing that waits and adds no invalidation.
- With **Due** empty the form sends the two of `i2` and nothing else.
- **Each of the two says its own failure, and neither waits for the other.**
  - Where the second is not carried out, `i2`'s words and `i2`'s button stand, as `i2` has them: "The bill was recorded. The email does not name it yet." and **Finish this email**, which sends the second command alone.
  - Where the third is not carried out, a line of its own stands under the head of the opened email, with `role="alert"`, and a button of its own, "Try again". After a refusal the line reads "The due day was not recorded. The bill reads as due 30 days after its invoice date." With no answer it reads "Whether the due day was recorded is not known."
  - "Try again" sends the third command alone, with the same payload under the same key, so that a call that was in fact carried out is answered with its stored result. When it is carried out the line goes.
  - Both can stand at once, each with its button. A press of one sends its one command and leaves the other as it is. While a request is on its way both buttons are disabled.
- **Where the first command brings no answer** the page does what `i2` has it do: it asks the email again and sends nothing more until it has. Where the form then stays open, the day is still in its field and the next press sends it. Where the form closes, since the email then names a bill, the page has sent no due day: the due day's line stands with the words of a refusal, and "Try again" sends the third command for the bill the email's reading names, its `unlinked_bill` or the bill of its handling. That bill stands in the pane, where `i2` shows it.
- **Where the first command is refused `key_reuse_mismatch`** the page does what `i2` has it do, which is what it does after no answer. But the page then knows that its own call was not carried out: a bill that stands under the email's key is another call's. So it sends no due day and offers no "Try again" for one. Where the form stays open, the day is still in its field. Where the form closes, one line stands under the head of the opened email, with `role="alert"` and no button: "The due day was not sent. The bill for this email was recorded by another call." It stands while the page stays on that email.
- **When the page is left before the due day was carried out**, nothing more is sent (Bills page rule 1). The page holds the typed day only while it stays on that email: the day is in no address and in no storage. The bill then has the default terms and reads "Net 30, the default" on the Bills page. The page said so before it was left: the line beside **Due** says what a bill with no day reads as, and the due day's line says it once the third was not carried out. No screen of this piece gives that bill a day afterwards ("Known limits").
- **Finish this email**, pressed on a later visit, sends `i2`'s second command alone, and no due day.
- The order is this one, with the due day after the email's command, so that an email is never left unfinished for a due day. `i2`'s states are as `i2` leaves them, and this piece adds none to them.

### 15. The demo

**One step more.** `DEMO_STEPS` gains one step after the 61 it holds, as the 62nd: `seed_lender_return_by`, with `--dir` and the folder. No step is changed, moved or renumbered. The 53rd step's command, its two keys and what it stored under them are not touched. `n1`'s two steps follow this one ("Where this piece meets the others").

**`manage.py seed_lender_return_by --dir D`**, new, in `server/agents/management/commands/`. It takes in one questionnaire as the system actor, under the key `demo:lender:3`, by `take_in_questionnaire`:

| | |
|---|---|
| Association and home | `assoc-002`, the second home in key order. Its fiscal year 2025 is closed in the demo, so a visitor can answer it |
| Lender | the world's second lender, `params.LENDERS[1]`, "Tessway Mortgage" |
| Received | 2025-03-12 |
| Return by | 2025-03-26 |
| Contact | "Marlow Quince", `marlow.quince@example.com`, `555-0147` |
| Questions | the five of the 53rd step, `demo_questions()` |

- The name is made up for this project, the address is at `example.com`, and the phone number is of the kind the world draws, `params.PHONE_PREFIX` and two digits.
- It drafts nothing, so the questionnaire is new, and the eleven proposals that wait in the demo stay eleven.
- It builds no actor of its own: it calls `take_in_questionnaire` of `server/agents/questionnaire.py`, as the 53rd step's command does.
- It prints one line, the questionnaire's id and the day, and exits 1 unless the call ended `executed`.
- **Run again it executes nothing**: the same payload under the same key is answered with the stored result.
- **It ends well on a copy where a visitor has drafted or finalized what it left** (hosting rule 4): it reads nothing of a draft or an answer sheet, and its one call is a replay whatever was done with the questionnaire since. A test shows that.
- The payload it sends is part of what is stored under its key, so it is not to change.

**In `make check`.** One line more at the end of the recipe, after `i2`'s run of its browser file: `scripts/check_return_by.sh`, with the comment block the other check scripts have. It runs the command, reads how many audit entries the company holds, runs it again, and holds that the count did not move and that the company holds exactly one questionnaire taken in by the system with that day, that contact, no draft and no answer sheet. It stands last so that every browser file meets the questionnaires it meets today: the world the browser files read gets its one questionnaire with a return-by day from a person's presses, in `web/e2e/lender-questionnaire.spec.ts` (rule 4). The two tests that hold the recipe's last lines, `web/src/closeDeskFiles.test.ts` and `i2`'s `web/src/inboxFiles.test.ts`, are brought to one line more after them (rule 4).

**`scripts/check_prod.sh`.** The homes it reads from the world's files, today the first home of `assoc-001` and of `assoc-002` (`:228`), gain the second home of `assoc-002` in key order. The reading of the questionnaires gains each one's return-by day and its three contact values, and what is wanted gains the third: the two of the 53rd step with none of the four, and the one of this step with its lender, its two days, its contact, five questions, taken in by the system, with no draft. The answer sheets stay none and the proposals that wait eleven. The second load adds the audit entries it adds today and the third none. Its head comment says what the new step leaves.

**What a release does on a hosted copy that holds the demo.** The release job migrates: `0007` of the agents' app adds four null columns, and `0008` of the ledger adds an empty table. While it does, the app of the release before still serves: it names the columns it reads, and reads neither. `load_demo` then finds every step there but the new one. The bills of the replays are replays, since `record_vendor_invoice` and its payload are as they were. The two questionnaires of the 53rd step are replays, since a payload that names none of the four hashes as it did (part 2). The new step executes one command. The release after that executes nothing more than it does today.

**What the hosted demo shows on the day it is opened.** Its bills date from early 2025, and it is opened in late 2026 or after. No row of `vendor_bill_due_day` is loaded, so every bill is due 30 days after its invoice day, by the rule, and reads "Net 30, the default". So every bill that waits reads "Overdue", and the figure "Overdue" equals the figure "Unpaid" for every association that has books. The new questionnaire reads "Mar 26, 2025" under **Return by** and "Overdue", and stands first under "Not finished"; the two of the 53rd step read "No day given". This is accepted, and stands under "Known limits".

**`docs/hosting/railway.md`.** The lines that quote the number of steps quote 62; the paragraph on what the demo gained says what this step adds to the first load, one command; the line of the walk on **Lender questionnaires** says three, with the third's lender, its return-by day and its mark; and the walk gains one line for the Bills page of Taylor Homeowners Association: four figures, "Overdue" equal to "Unpaid", the bill due first at the head of the list. `load_demo`'s docstring and `help` name what the step loads, and say that `--steps 61` loads what the demo held before it.

### 16. Small windows, paper and photographs

- **1440 by 960.** The Bills table is no wider than its card, with every row that waits carrying the mark and the terms "Net 30, the default", and each row's button is in view, for a role that is offered the ticks (look rule 15). The confirmation to pay is no wider than its card, also with several bills paid by bank transfer.
- **390 by 844.** The Bills page, the Lender questionnaires page with a questionnaire open and with the form open, and Work have a document no wider than the window. The tables scroll inside their cards, as they do.
- **Paper.** An answer sheet prints as it does: the element of the return-by day and the contact stands outside it and is not printed. Nothing else of printing is designed here.
- **The style sheet.**
  - A rule that sets each block of the two first cells on a line of its own.
  - A rule for `span.terms`: quiet, in `--muted`, and free to break between its words where its cell keeps the rest on one line.
  - A rule for the second line of the two headings.
  - A rule for `dl.questionnaire-return`, and one rule in the block for paper that hides it, named as closely as its rule for a screen (look rule 7).
  - A rule for the form's line of words, for the line beside **Due** and for the due day's line in the inbox.
- Every rule this piece adds writes no colour and adds no value: `--amber-ink` on `--amber-tint` and `--muted` are held already. None begins with `.bank-page` or `.statements-page`, none names a class the digests of `web/src/styles.test.ts` hold, and none changes a rule every page shares. The rules that count a bill's cells from the row's end (`web/src/styles.css:1249-1256`) and a questionnaire's from its start are as they are, since no cell is added. No new selector scrolls sideways.
- **Photographs.** `web/e2e/zz-look.spec.ts` takes eight more, `72` to `79`, in a test of its own after `i2`'s and before its last, signed in as the admin, sending nothing but the sign-in, in the zone the file sets. The test sets the browser's clock, so that no photograph changes with the day it is taken:
  - `72-bills-due`: the bills of `assoc-001` as the page opens, the clock at noon of 2025-03-15: four figures, the two days and "Net 30, the default" in each row's first cell, nine rows with the mark and sixteen without;
  - `73-bills-pay-due`: the confirmation to pay the two bills due first, on that day, with their days, their terms and their marks under **Due**;
  - `74-questionnaires-return-by`: the questionnaires as the page opens, the clock at noon of 2025-03-30: the one with a return-by day first, with the mark;
  - `75-questionnaire-contact`: that questionnaire opened, with its return-by day and its contact in their own element under the head;
  - `76-questionnaire-form-return-by`: the form open, with its four new fields;
  - `77-work-due`: the work of `assoc-001`, the clock at noon of 2025-03-15: the two lines of bills with their first due days, one with the mark;
  - `78-bills-due-small`: the Bills page at 390 by 844 on that day;
  - `79-inbox-form-due`: the by-hand form open on an email that needs a person, with the field **Due** and its line.
- The file then writes seventy-seven photographs. Those that show the Bills page, the questionnaires or Work on the day they are taken show the changes too, with every bill that waits reading "Overdue".

### Amendments to the look spec

The founder's session makes these in `docs/specs/d1-look-of-the-screens.md`, in the commit that holds this spec. The build does not change that file. Where `i2` or `n1` amends the same paragraph, the amendments stand side by side, and a place is found by what it holds.

1. The table of pills. Before the row "| Anywhere | any other state | grey |" (`:200`) add the rows:
   - "| Bills, Lender questionnaires, Work | a bill that waits past its due day, a questionnaire that is not finished past its return-by day: Overdue | amber |"
   - "| Bills | a bill's terms: Net 15, Due on receipt, and for a day nobody gave, Net 30, the default | none: plain words |"
2. "Small windows and print". After the last bullet that begins "At 390 by 844" (`:215` today) add a bullet: "At 1440 by 960 the Bills table with a due day and a mark in each row is no wider than its card, and at 390 by 844 the Bills page, the Lender questionnaires page and Work have a document no wider than the window (amended 2026-11-29 by `docs/specs/w1-when-it-is-due.md`)."
3. "Photographs of the look". At the end of the paragraph that begins "More photographs came with later pieces." (`:232`), after its last sentence, add: " The due days have `zz-look.spec.ts` write `72` to `79`, with the browser's clock set (amended 2026-11-29 by `docs/specs/w1-when-it-is-due.md`)."
4. D1-12 (`:251`). After its last sentence add: " The words of `Bills` are since those `docs/specs/w1-when-it-is-due.md` gives them."

No value is added to the first block of the style sheet and no pair to the pairs.

### Text proposed for `CLAUDE.md`

The build does not change `CLAUDE.md`. It records this text in its progress file, brought up to what was built.

**A section, "Due day rules":**

1. A bill's due day has one rule, in `server/ledger/due.py`: `due_day` for a bill, `is_overdue` for a bill on a day, and for a statement the join `BILL_DUE_JOIN`, the day `bill_due_sql()`, whether it is stored `bill_due_stored_sql()` and the condition `bill_overdue_sql()`, each built when it is asked. It is the day stored for the bill, and where none is stored the invoice day plus `DEFAULT_TERMS_DAYS`, 30, a setting written there once. Whoever shows, orders by or counts a due day calls it there, on the module, at the time it is asked, and imports none of those names for itself.
2. A due day is a row of `vendor_bill_due_day`, recorded by `record_vendor_bill_due_day` and never changed or deleted. The row recorded last stands, which is the row with the greatest id. `record_vendor_invoice` holds no due day and no bill is altered: a payload is hashed whole, with every field at its default, so a field added to a command a replay sends would change the stored hash of every earlier call.
3. A payload that gains a field after calls of its command were stored leaves that field out of what it dumps when the field is not given, as `receive_lender_questionnaire` does, and a test holds an earlier call's hash. Only the schema a request is read by is held for such a payload. A command the world's replay sends gains no field.
4. No reading reads a clock for a due day. The day comes from the page, as `on`, and `today()` of `web/src/today.ts` gives it. The board's, the queue's and the shell's readings take no day and count nothing overdue.
5. Overdue is a mark and no state of the books: a thing that waits whose day is before the page's day. A thing due on that day is not overdue. It is worked out by `dueState` of `web/src/states.ts` for a row and by `bill_overdue_sql()` for the summary's figure, and a browser test holds the two to each other and to figures worked out from the world's files. No count of days stands in a row.
6. What is due first stands first: the bills that wait by due day, the questionnaires that are not finished by return-by day, those with none after them in the order they had, and Work the same way. No order comes from the day's date.
7. A due day marks and never blocks. No command of the ledger reads one.
8. A due day and a return-by day stand in the cell of the day they follow, under it, and their mark under them: no list gains a column for either (look rule 15). None of the seven files a table of the Statements page or the Trial balance is taken away as holds a due day: the trial balance, the balance sheet, the income statement, the owners' balances by age, the vendors' bills by age, the check register and the general ledger. The Audit log's file, which `n1` adds, is not among them: it holds an entry's thing as that piece words it, the day of an entry of `record_vendor_bill_due_day` with it.
9. A table that references a bill is named in every statement of a test that truncates that bill as the owner to reach a trigger.
10. A day that is assumed says so. The bills' reading sends `due_stored` with `due_date`. A page writes a stored day with its terms and an assumed one with ", the default" after them, by `termsInWords` of `web/src/dates.ts`, and the by-hand form says what an empty **Due** means before a day is typed. The mark of what is overdue stands on either. A line of bills on Work states its first due day by the one rule and does not say which it is: the Bills page, one press away, says so of each bill.
11. On the by-hand form the due day is the bill's: it is sent whenever the bill was recorded, also when the command that has the email name its bill was not carried out. Each of the two says its own failure and has its own way to try again.

**Questionnaire rule 1**, after its two sentences: "The day a lender asks for the answers by and the lender's contact, a name, an email address and a phone number, are taken in with the questions, each optional, and are stored as they came."

**Questionnaire rule 5**, after its first sentence: "Neither the return-by day nor the lender's contact is on it or in a request: `build_request` names what a request holds, and a test reads what the stand-in is handed."

**Questionnaire rule 6**, after "A question, an answer, a value and a reason are shown as text and never set as HTML.": "So are a contact's name, its email address and its phone number. They stand with the return-by day in an element of their own on the opened questionnaire, outside the answer sheet, and are not printed."

**Bills page rule 7**, after its sentence: "The summary's figure of what is overdue is of the day a request hands in."

**Work rule 2**, after "and a vendor's standing is in `server/vendors/standing.py`": ", and a bill's due day is in `server/ledger/due.py`".

**Work rule 4**, after "as one line with their count and their total, `total_cents`": ", and the day the first of them is due, `due`, which a proposal of a questionnaire's draft holds too, for the questionnaire's return-by day".

**Look rule 15**, after its second sentence: "A bill's due day, its terms and the mark of what is overdue stand under the invoice day, in that cell, and a questionnaire's return-by day and its mark under the day received. The terms alone may break between their words, so that the cell asks for no more width than a day."

**Hosting rule 4**, after "then the two commands of `scripts/check_vendor_records.sh`, the vendors' records": ", then the command of `scripts/check_return_by.sh`, one lender questionnaire with a return-by day and a contact".

**In the row `make check`:** at the end of the list of what it runs, after what `i2` adds there, add ", then `scripts/check_return_by.sh`", and after the sentences on the scripts: "The last script takes in one more lender questionnaire, with a return-by day and a contact, for the second home of `assoc-002`, runs the same command again, which must execute nothing, and reads that the company holds that one, new." For "and take in a third questionnaire" read "and take in a third questionnaire, with a return-by day and a contact". The count of the files named `zz-…` rises by one and the count of the photographs by eight, from what the row then holds, which is fourteen and sixty-five on `main` today, and to what those files do add: "hold the order of the bills that wait, their due days and the figure of what is overdue, on two stated days of the browser's clock, to figures worked out from the world's files, and read a questionnaire's return-by day and its contact". To what the stack is left with: for "and three lender questionnaires, one finalized and two new" read "and four lender questionnaires, one finalized and three new, two of them with a return-by day and a contact".

**In the row `make check-prod`:** for "and that the company holds the two lender questionnaires of the demo's 53rd step and no answer sheet" read "and that the company holds the two lender questionnaires of the demo's 53rd step, with no return-by day, the one of its 62nd, with its return-by day and its contact, and no answer sheet".

**The paragraph of the commands**, after the sentence "It is the demo's 53rd step, and `make check` runs it on the development database in `scripts/check_lender_questionnaire.sh`.": "`manage.py seed_lender_return_by --dir D` takes in one more lender questionnaire for the second home of `assoc-002`, with a return-by day and a lender's contact, and drafts nothing; run again it executes nothing, whatever a person has done with it. It is the demo's 62nd step, and `make check` runs it on the development database in `scripts/check_return_by.sh`." And after "and `--steps 59` what it held before it gained its vendors' records" add ", and `--steps 61` what it held before it gained its questionnaire with a return-by day".

**The paragraph of the current specs**, after the sentence on the board's monthly list: "When a thing is due is `docs/specs/w1-when-it-is-due.md`: a return-by day and a lender's contact on a questionnaire, a due day on a bill by one rule, what is due first standing first, and a mark for what is overdue on the reader's own day."

### Where this piece meets the others

**On `main`, and taken as they are.**

- **`v2`, vendor records.** `today()` and `readersDay` are used as they are and neither file is changed. The bills list's `on` stays the day of a vendor's standing; this piece gives `on` to the summary's request beside it. A vendor's mark stands under the name and this piece's under the due day: a row can hold both, and the status keeps a cell of its own. The test that holds a row's button inside the card at 1440px (`web/e2e/zz-vendor-records.spec.ts:404-423`) holds this piece's row too. Its two steps of the demo stand before this piece's one. No file under `server/vendors/` changes, and the new command reads no vendor's record.
- **`u4`, what waits comes first.** The questionnaires' list opens on `status=waiting`, and that list is the one this piece orders. The form stands behind its button; this piece adds four fields to it and changes nothing of how it opens and closes. Work's bills are its lines; this piece orders them and gives each a day.
- **`u5`, rows that name the thing.** A line of bills keeps its total and a proposal its thing; this piece puts its words in the day's cell. `server/audit/things.py` gains one rule, and the questionnaire's command keeps its own. A due day changes nothing that waits, and a questionnaire taken in waits with the four fields as it does without them, so no page invalidates `WAITING_KEY` more than it does, and the counts beside the three links are as they are. `u5` left ages in days out on purpose, and this piece writes none.
- **`b1`, the board's monthly list.** Its two readings, its tabs and its seven files are not changed. No due day goes into the file of the vendors' bills by age, into the check register's or into any other of the seven: the founder's session decided so. The statement of the vendors' bills by age counts from the invoice day, as it does.
- **`u2`.** The Bills page rules hold: one command at a time, a confirmation in the page, the cash shown before a payment. Bills page rule 7 holds: the summary's new figure is of a day handed in.
- **`m4-6` and `m4-6-2`.** The agent's runner, its request, its fixed text, its reply's schema, its checks, its golden file and its eval are not touched. `server/agents/questionnaire.py`, `questionnaire_model.py` and `datasheet.py` are not changed.
- **`m1-3` and `m1-6`.** `record_vendor_invoice`, `approve_vendor_bill` and `pay_vendor_bill` are as they are. The ledger rules hold: nothing is posted, and no posted entry or bill is changed.
- **`m3-3`.** Vendor page rule 5 holds: the new browser file issues no command, and the questionnaire `lender-questionnaire.spec.ts` takes in changes no bill, so `web/e2e/zz-vendor-choice.ts` is not changed. A vendor's page lists its bills as it does.
- **`m4-5-1`, the close desk.** Its three lines of `make check` and its browser file are as they are; the test that holds the recipe's last lines is brought to one line more after them.
- **`h1`.** One step is added after those that exist, and `scripts/check_prod.sh` gains its check.
- **`g1`.** The new server tests commit nothing, start no thread and carry no `serial` mark ("Testing Plan").

**Built before this piece: `i2`, a next step in the inbox.** Its form gains one field and its reading for the form one name, which its server test of that reading and its page test are brought to (rule 4). Its two requests, its key, its states, its words for a second command that was not carried out and what it invalidates are as it leaves them; the due day is a third request after them, with a line and a button of its own. Its fixture's three commands stand before this piece's one. Its migration `agents/0006` stands before this piece's `0007`. Its `email_handling` references a bill, as this piece's table does: the three statements that truncate a bill name both. Its browser file gains one field filled and two things read, and its run stays the last browser run of `make check`, with this piece's script after it. Its photographs are `68` to `71`, and this piece's follow.

**Built beside this piece: `n1`, names and records.** Neither needs the other. This piece shows no staff member and reads no name of one: a lender's contact is no staff member, and its name is a text of the questionnaire, shown as it was stored.

- **What `n1` leaves alone:** the Bills page, Work, everything under `server/ledger/` but one test, `server/work/` but the test of the things, `server/conftest.py`, the fence's test, `web/src/today.ts`, `web/src/dates.ts`, and the command that takes a questionnaire in.
- **What this piece leaves alone:** the Audit log's page and its reading, the Agents page, the Staff page, the packets' pages, the shell, `server/accounts/`, `server/audit/api.py`, `server/packets/`, `web/src/pages/reportCsv.ts`, and the line of an answer sheet that says who finalized it.
- **What the second of the two to merge joins, file by file:**
  - `web/openapi.json` and `web/src/api/schema.d.ts`: `make types` again.
  - `web/src/commands.ts`, `web/src/commands.test.ts`, `web/src/pages/AuditLog.test.tsx`, `web/src/words.test.tsx` and `web/src/api/commands.typecheck.ts`: each piece adds one command with its two phrases, and each count holds both. The counts of `words.test.tsx` (`:110`, `:158`, `:198`, `:241`, `:254`, `:257`) are the same lines in both pieces.
  - `web/src/states.ts` and `web/src/states.test.ts`: this piece adds one state in a table of `STATES` and one function; `n1` adds constants of words that are no states. The count of the states rises by this piece's one. The words the scan looks for (`states.test.ts:379-381`) are the same lines in both: they gain this piece's "Overdue" and `n1`'s words.
  - `server/audit/things.py` and `server/work/tests/test_things.py`: each adds one rule and its entry in the test that runs every command.
  - `server/agents/api.py`: this piece changes the questionnaires' item, their order, a questionnaire's `contact` and the answer of `GET /api/bill-options`; `n1` changes who finalized a sheet and adds the agents' records. `QuestionnaireDetailOut` gains this piece's two names and `n1`'s shape of `finalized_by`, side by side.
  - `web/src/pages/Questionnaires.tsx` and its test: this piece changes the list's first cell and the form and adds an element beside the head, which it leaves as it is; `n1` changes one line of an answer sheet, and in the test the helper's label and the sheets' `by`.
  - `web/src/pages/Bills.test.tsx`: this piece changes the summary's request, the bills it draws from and the other lines rule 4 names; `n1` gives the helper `staff` a label.
  - `web/src/pills.test.tsx`: this piece adds the lines that fix the day and the names of a bill and of a summary; `n1` adds a route.
  - `i2`'s `web/e2e-inbox/inbox-by-hand.spec.ts`: this piece fills **Due** and holds its command and the bill's row; `n1` holds the manager by name.
  - `server/agents/tests/test_lender_api.py`: this piece widens the item and the questionnaire it writes out (`:118-129`, `:270-363`); `n1` changes who finalized (`:437-441`, `:522-526`, `:537-539`). No line is both's.
  - `web/e2e/lender-questionnaire.spec.ts`: this piece adds a person's presses, what is read after them and one thing more that is not printed; `n1` changes one line (`:176`).
  - `web/src/pages/Work.test.tsx`: this piece gives `item` a `due` and the file a fixed day; `n1` changes a count of links (`:766`, `:782`) and adds a route.
  - `web/e2e/zz-work.spec.ts`, `zz-rows.spec.ts` and `zz-words.spec.ts`: this piece changes the third cell of a line of bills and the figures of Bills (`zz-work.spec.ts:155-160`, `zz-rows.spec.ts:193-198`, `zz-words.spec.ts:393-404`, `:565-569`); `n1` changes a manager's label and the links of the side navigation, on other lines.
  - `web/src/names.test.ts` of `n1`, which reads the sources for `.email` of a person: the file `Questionnaires.tsx` joins its list, for a lender's contact, who is no staff member. `n1`'s own list of joins names this too.
  - The Audit log's file, which `n1` adds to `web/src/pages/reportCsv.ts`: it writes an entry's thing, its `day` among it. With both pieces merged an entry of `record_vendor_bill_due_day` goes into that file with the day its rule gives it. That is `n1`'s file and its wording. This piece changes nothing of it and claims nothing of it: W1-42 and due-day rule 8 name the seven files that hold no due day, and that file is not among them.
  - `server/world/demo.py`, `load_demo.py` and the tests that count the demo's steps: this piece's step is the 62nd and `n1`'s two follow it, as the founder's session ordered them. Should `n1` be merged first all the same, this piece's step is added after its two, since a step is added after those that exist (hosting rule 4), and every number of this spec that counts a step moves by two.
  - `Makefile`: `n1` adds its script before the first run of the browser files, and this piece its script at the recipe's end. `web/src/closeDeskFiles.test.ts` and `web/src/inboxFiles.test.ts` hold the end with this piece's line.
  - `scripts/check_prod.sh` and `docs/hosting/railway.md`: each adds its readings and its line of the walk, and the number of steps is that of both.
  - `server/ledger/tests/test_registry.py`: this piece adds the command to the ledger's three tables and one builder; `n1` one package to the tuple of command packages.
  - `web/src/styles.css`, `web/src/styles.test.ts`, `web/src/look.test.tsx` and `web/src/pills.test.tsx`: each adds rules and tests for its own pages.
  - `web/e2e/zz-look.spec.ts`: the list `NAMES`, the counts in the head comment and the order of the tests. This piece has `72` to `79` and `n1` has `80` to `85`, each in a test of its own before the last, this piece's first. Nothing overlaps.
  - The amendments to the look spec, which stand side by side, and in `CLAUDE.md` the rows `make check` and `make check-prod`.

### What the founder should see

The figures below were worked out for this spec on 2026-11-29 from `events.jsonl` for seed 1 at full scale, by reading the invoices and the payments of `assoc-001` dated on or before 2025-02-28 and adding by hand. The list names three worlds, and says of each figure which test holds it. A figure that no test holds is the builder's to read on the stack and to write in the progress file as it was read: where one differs from this list the builder reports it, and the build does not stop for it.

**The world the files named `zz-…` meet, in the middle of `make check`.** `i2`'s browser file has not run. The new browser file holds each of these to the helper's figures (W1-38), and the build stops where one fails:

- **Bills** of Taylor Homeowners Association, 25 bills that wait: "Unpaid" 39,114.86 and 25 bills, "To approve" 1,250.00 and 1 bill, "To pay" 37,864.86 and 24 bills.
- With the browser's clock at 2025-03-15: "Overdue" reads 11,372.99 and 9 bills, the nine due from Mar 4 to Mar 14, 2025. At 2025-03-14 it reads 9,077.12 and 7 bills: the two due on Mar 14 are not overdue on that day.
- The first row is `INV-vendor-078-00001`: its first cell reads "Feb 2, 2025", under it "Mar 4, 2025", "Net 30, the default" and the amber pill "Overdue". The last is `DEMO-0001`, dated Mar 10, 2025, due Apr 9, 2025.
- **Work**, for that association: "24 bills to pay", 37,864.86, "First due Mar 4, 2025"; "1 bill to approve", 1,250.00, "First due Apr 9, 2025". Both carry "Overdue" on any day after Apr 9, 2025 (rule 4, the four files that read a line of bills).

**After the whole of `make check`, signed in as any staff member, on the day the page is opened.** `i2`'s browser file has then recorded `DEMO-0003`, 1,250.00, dated Mar 10, 2025, with the due day Mar 25, 2025, and the last script has taken in one questionnaire:

- **Bills** of Taylor Homeowners Association: "Unpaid" 40,364.86 and 26 bills, "To approve" 2,500.00 and 2 bills, "To pay" 37,864.86 and 24 bills, "Overdue" 40,364.86 and 26 bills. No test holds these four after the gate's last browser file: they follow from the figures above and the one bill of `i2`'s file, and the builder reads them.
- The first row is still `INV-vendor-078-00001`. The row of `DEMO-0003` reads "Mar 10, 2025", "Mar 25, 2025" and "Net 15", with no "the default": `i2`'s browser file holds that row (W1-40). It stands among the bills due in late March, and `DEMO-0001`, due Apr 9, 2025, with "Net 30, the default", stands last.
- The table is as wide as it was, and each row's button is in view (W1-38, at 1440px). Under "Paid" and "All" the newest invoice stands first, as before. "Pay" on a row opens the confirmation with the column **Due**. Cancel sends nothing.
- **Lender questionnaires**, under "Not finished": the questionnaire of Tessway Mortgage first, with "Mar 26, 2025" under the day it was received and "Overdue"; then the one of Harbor Light Mortgage, which the browser file took in, with "Mar 28, 2025" and "Overdue"; then the one of Larkmoor Home Loans that is new, with "No day given". The first, opened, shows under its head "Return by" and "Lender's contact" with Marlow Quince, `marlow.quince@example.com` and `555-0147`, as text. The script holds the first's fields (W1-26) and the browser files the second's (W1-38, W1-39).
- The finalized questionnaire of Larkmoor Home Loans, opened, shows "No return-by day was given." and "No contact was given." above its answer sheet. Printed, the sheet is as it was, without them (W1-39).
- "Add questionnaire" opens the form with its four new fields. Left empty, the form sends what it sent before this piece (W1-34).
- **Work**, for Taylor Homeowners Association: "24 bills to pay", 37,864.86, "First due Mar 4, 2025" and "Overdue"; "2 bills to approve", 2,500.00, "First due Mar 25, 2025" and "Overdue". No test holds the second line after the gate's last browser file: the builder reads it.
- The Audit log names the new command "Recorded a bill's due day", with the bill `DEMO-0003` and the day under **What**.
- No email needs a person once `i2`'s file has run. On a copy where one does, as the hosted demo's two do, **Record the bill by hand** shows **Due** with "Leave empty for Net 30, the default: due 30 days after the invoice date." (photograph `79`).
- Photographs `72` to `79` are in `var/look/`.

**On the hosted demo, after the first release that carries this piece.** No test of `make check` holds these: `make check-prod` holds the questionnaires (W1-27), and the bills' figures follow from the world's files as the first list's do. For Taylor Homeowners Association "To approve" 1,000.79 and 1 bill, "To pay" 37,864.86 and 24 bills, and "Unpaid" and "Overdue" both 38,865.65 and 25 bills; every row that waits reads "Net 30, the default" and "Overdue", there and for Boone Townhomes and Gallagher Townhomes. **Lender questionnaires** lists three: Tessway Mortgage for Boone Townhomes first, with "Mar 26, 2025" and "Overdue", and the two of Larkmoor Home Loans with "No day given".

## Acceptance Criteria

Each is a test that runs in `make check`, with these exceptions, which the criteria name where they stand:

- W1-27 is the other gate.
- Five rest in part on the branch's diff, which the founder's session reads at the merge: the last sentence of W1-7 and of W1-43, the sameness of one file in W1-19, the sameness of three files in W1-42, and in W1-41 two commands the build runs once and writes in its progress file.

No test calls a model. Every day a test hands in, sets or asserts is a fixed day. The one exception is the marks that seven existing browser files read with no clock set, which rule 4 names: each is of a day on or before 2025-04-09, which is past on every day the gate can run.

A questionnaire's return-by day and contact.

- **W1-1.** Stored as they came. `receive_lender_questionnaire` with all four fields stores each as it was sent: the day, and each text with the white space at its two ends removed and nothing inside it changed, an email address with capital letters among them, which stays as typed. Each of the four alone, each pair, and none are each stored with the others null. The lender, the day received and the questions are stored as before. Test: `server/agents/tests/test_return_by.py::test_the_four_are_stored_as_they_came`.
- **W1-2.** Payload rules. Each of these ends `validation_error`, with its field named, and stores nothing but the one audit entry: a `return_by` that is no day, a time or a number; an empty `contact_name` and one of 201 characters; a `contact_email` that is empty, of 321 characters or no address; an empty `contact_phone` and one of 41 characters; a field that is not the command's. A name of 200, an address of 320 and a phone number of 40 characters end `executed`. A `return_by` before `received_date` ends `executed`. Test: `test_payload_rules_of_the_four`.
- **W1-3.** Who may call. `admin`, `manager` and `accountant` get `executed` with the four; `read_only` gets `denied_permission`; the system actor `executed`. The existing tests of the command's roles pass unchanged. Test: `test_who_may_take_one_in`.
- **W1-4.** An earlier call's stored hash. For a payload of the five fields: its dump holds exactly the five names; its hash is the SHA-256 of the canonical text the test writes out by hand, with the five names in order and no other; and a payload that sends the four as null dumps and hashes the same. A call made under a key, then made again with the same five, is a replay and writes no audit entry. A call with a `return_by` under that key ends `key_reuse_mismatch`. The audit entry and a proposal of a call with none of the four hold no name of the four; those of a call with all four hold all four. The schema the API reads a request by holds the four as optional names, read from `web/openapi.json`; the schema of what the payload writes out is not held. On the small world: `seed_lender_questionnaires` run twice executes nothing the second time, and the stored hash of `demo:lender:1` is the SHA-256 of the five-field text the test writes out. Tests: `test_an_earlier_calls_hash_is_as_it_was`, `test_the_demos_two_keys_hash_as_they_did`.
- **W1-5.** Never changed. For the app role and the owner role, an `UPDATE` of each of the four columns and a `DELETE` are refused, and for the app role a `TRUNCATE`. The owner role's `TRUNCATE` of the table is held already, in a test that inserts no row, since a truncate in the transaction of an insert fails earlier (`server/agents/tests/test_lender_tables.py:313-345`): it passes unchanged, and this test tries none. A row inserted by raw SQL with an empty contact name, one of 201 characters, an address of 321 or a phone number of 41 is refused by the database, each by its named check. The existing tests of the three tables pass unchanged. Test: `test_the_four_columns_cannot_be_changed`.
- **W1-6.** Nothing of them is sent to a model. A questionnaire is taken in with a day and a contact whose four texts stand nowhere else in the test's world, and one beside it with the same five fields and none of the four. Each is drafted through the runner with a model in the stand-in's place that keeps the request it is handed and then answers as the stand-in does. The two requests are equal. The request has the seven fields of today and no other, read from the class. None of the four texts stands in `system_texts`, in `user_text`, in a figure of the data sheet for that home, in the draft's row, in the proposal's payload or in the thing the proposal's item carries on Work. Test: `test_nothing_of_the_day_or_the_contact_reaches_a_model`.
- **W1-7.** The agent is as it was. The existing tests of the request's layout, of the fixed text's hash, of the golden file's hash and of the eval pass unchanged. `server/agents/questionnaire.py`, `questionnaire_model.py`, `datasheet.py`, `lender_eval.py`, `lender_grading.py`, `lender_record.py`, `server/world/questions.py` and everything under `docs/evals/` are as they were: the founder's session reads that from the branch's diff.
- **W1-8.** The readings. An item of the list holds `return_by`, the day or null; one questionnaire holds `return_by` and `contact` with its three names, each as stored or null, a contact with a name alone among them. Each of the four roles reads both; no session answers 401; a questionnaire of another company answers 404, and its day and contact are in no answer of this company. Neither reading changes a row. Test: `test_the_readings_give_the_day_and_the_contact`.
- **W1-9.** The order of the questionnaires. With six that are not finished, three with days, two of them with one day, and three with none: under `waiting` and under each of the three statuses the list holds those it lists with a day first, the earliest first, the two of one day with the one taken in last first, and then those with none, the one taken in last first. With no status and under `finalized` the order is the one of today. Pages of one and of two follow their cursors with none twice and none missing, across the place where the days end. A cursor of the other order answers 422, both ways. The list sends as many statements for a page of two as for a page of fifty. With no questionnaire holding a day every list is in today's order, and the existing tests of the list pass with the two edits rule 4 names. Test: `test_what_is_to_return_first_stands_first`.

A bill's due day.

- **W1-10.** The table refuses. `vendor_bill_due_day` refuses `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role, the owner role's `TRUNCATE` in a test with no fixture and no insert. Each of these, inserted by raw SQL, is refused: a `recorded_by_type` outside the three; a system row with an id and a staff row with none; a bill of another company; a bill of another association of the same company. The table has its two triggers and its fence, forced. The three statements of the two existing tests that truncate a bill with what references it end at a trigger, with the table named in them. Tests: `server/ledger/tests/test_due_day_tables.py`, `test_document_tables.py`, `test_database_rules.py`.
- **W1-11.** The fence. With two companies that each hold a row: each reads only its own, by raw SQL and through the bills list; the command with the other company's bill ends `not_found` and changes no row of either. The fence test knows the table and its two references, and the fixture holds a row. Tests: `test_due_day_tables.py::test_the_table_is_fenced`, `server/tenancy/tests/test_fence.py`, `server/ledger/tests/test_registry.py`.
- **W1-12.** The command. A call by an admin, a manager and an accountant ends `executed` and stores the row with the bill's association and the caller; `read_only` gets `denied_permission`; the system actor `executed`. A day before the invoice day ends `rejected_invalid` with `due_before_invoice`, 409 over HTTP, and stores nothing; the invoice day itself ends `executed`. A second call for the same bill adds a second row. A bill that is open, approved, paid, or in a closed month takes one. An agent's call at the default level ends `proposed` and stores no row; approved by a staff member, the row is stored with that member. The registry holds the command among the ledger's twenty, with these roles, moving no money, and its file imports nothing of `vendors`. Tests: `server/ledger/tests/test_due_day.py::test_the_command_records_a_due_day`, `test_registry.py`, `server/vendors/tests/test_does_not_block.py`.
- **W1-13.** Nothing stored changes. After a due day is recorded for a bill, every row of `vendor_bill`, `journal_entry`, `journal_line`, `vendor_bill_approval`, `vendor_payment` and `period_balance` reads as it read, compared whole, and the table counts differ by one row of the new table, one stored result and one audit entry. Test: `test_recording_a_due_day_changes_nothing_else`.
- **W1-14.** The rule. `due_day`: with no stored day, the invoice day plus 30, across a month's end and a leap day, written out in the test; with a stored day, that day; for an invoice day of 9999-12-15, the last day a date can hold. `is_overdue`: an open and an approved bill are overdue the day after the due day and not on it nor before; a paid bill never. The shipped setting is 30, which the test writes out. Test: `test_due_day.py::test_the_rule`.
- **W1-15.** One rule, one place, and every reader held to it. On books built by commands, with bills in every state: one with no row, one with one row, one with two rows where the later holds the earlier day, and one with two where the later holds the later day. For each, the due day the list gives, the day `due.bill_due_sql()` gives in a statement of the test's own, and `due_day` of the stored row recorded last are one. The summary's `overdue` for a fixed day, the bills `due.bill_overdue_sql()` selects and those `is_overdue` keeps are the same bills. The queue's `due` for each line is the earliest of its bills' days.
  - **One replacement reaches every reader.** With `bill_due_sql` replaced once, on the module `ledger.due` and nowhere else, by a function that answers one fixed day, the list's `due_date` and order, the summary's `overdue` and the queue's `due` all answer by that day.
  - **The sources.** The test reads every file under `server/` but the tests, which are the folders named `tests` and `conftest.py`. As whole words, `vendor_bill_due_day` and `VendorBillDueDay` stand in `ledger/due.py`, `ledger/models.py`, the command's file and the migration, and in no other file: the command's name, which holds the table's, is no such word. `DEFAULT_TERMS_DAYS` stands in `ledger/due.py` and in the agents' `api.py`, which sends the setting on, and in no other. No file but `ledger/due.py` imports `bill_due_sql`, `bill_due_stored_sql` or `bill_overdue_sql` by name.
  - Test: `test_due_day.py::test_every_reader_asks_the_one_rule`.
- **W1-16.** The bills list. Every item holds `due_date` and `due_stored`. Under `waiting`, `open` and `approved` the bills stand by due day, the earliest first, and two of one day by id, the smallest first; a bill given an early due day by the command stands first though its invoice is the newest. Under `paid` and with no status the order is the one of today. Under `waiting` with one bill to a page, every bill comes once and no cursor follows the last. A cursor of the other order answers 422, both ways. One statement names `vendor_bill` for a request, with a status that waits and without; with `on`, one more reads the vendors' standing, as today. The existing tests pass with the edits rule 4 names. Test: `test_due_day.py::test_what_is_due_first_stands_first`.
- **W1-17.** The summary. Without `on`, `overdue` is null and the three figures are those of today. With `on`: the count and the sum of the bills that wait whose due day is before it; a bill due on that day is not counted; a paid bill past its day is not counted; a stored due day decides over the default. `on` of `2025-02-31` and one that is no day answer 422. One statement names `vendor_bill`, with `on` and without, for six bills and for three hundred more. With the function that reads the row replaced, a sum above `MAX_SAFE_CENTS` answers 500. Each of the four roles reads it; no session answers 401. Test: `test_due_day.py::test_the_summary_counts_what_is_overdue`.
- **W1-18.** No clock. The sources of `server/ledger/due.py`, `server/ledger/api.py`, `server/work/items.py` and `server/work/api.py`, each whole, and in `server/agents/api.py` the parts the questionnaires' two readings and the reading for the by-hand form are made of, which the test lists by name, name none of `date.today`, `datetime.now`, `timezone.now`, read on the syntax tree; and no statement the list, the summary, the questionnaires' list or the queue sends holds `CURRENT_DATE`, `now(` or `clock_timestamp`. The existing test of the summary that refuses `current_date` passes unchanged. Test: `test_due_day.py::test_no_reading_reads_a_date_of_today`.
- **W1-19.** A replay of the world is unchanged. The dump of a `record_vendor_invoice` payload holds exactly its seven names. `server/ledger/commands/record_vendor_invoice.py` is as it was: the founder's session reads that from the branch's diff, and no test holds it. On the small world for seed 1: an association is replayed through a fixed day; a due day is recorded for one of its bills; the replay run again executes no command and replays every one; `verify_ledger` and `verify_statements` exit 0 for that month. Test: `server/world/tests/test_due_replay.py::test_a_replay_is_as_it_was`.
- **W1-20.** The summary against the world's files. On the small world for seed 1, an association replayed through 2025-02-28, with no due day recorded: for `on` of 2025-03-01, 2025-03-15 and 2025-04-30 the summary's `overdue` is the count and the sum of the association's `vendor_invoice_received` events dated on or before the replay's day that have no `vendor_payment_issued` event dated on or before it and whose day plus 30 is before `on`, worked out in the test from `events.jsonl` and from nothing the product answers; and the list under `waiting` holds those bills first, by their days. Test: `test_due_replay.py::test_what_is_overdue_is_what_the_worlds_files_give`.
- **W1-21.** Work's queue. A line of bills holds `due`, the earliest of its bills' due days, a stored one among them; the lines of a kind stand by it and two of one day by name. With four associations whose first due days differ from the order of their names, the lines stand by the days. A proposal of a questionnaire's draft holds the questionnaire's `return_by`, and every other proposal and every other item null. A pending proposal whose questionnaire a person has finalized by hand holds null, though the questionnaire has a return-by day, and stands among those with none. Of four proposals, two of drafts with days, one of a draft with none and one of an invoice email, the two with days stand first, the earlier first, and the other two as today. With no due day stored and no return-by day anywhere the lines and the proposals stand as they stand today, and the existing tests of their order pass with the edits rule 4 names. The queue takes no `on`. The board's answer and the count of the shell are those of today. The queue sends as many statements with ten associations as with two, and as many as it sends today. Test: `server/work/tests/test_due_first.py`.
- **W1-22.** What a call names. An entry of `record_vendor_bill_due_day` names the kind `bill`, the vendor's name, the invoice number, the amount and the day, and no target; two due days of one bill read apart by their days; the table of rules holds every registered command. An entry of `receive_lender_questionnaire` names what it named, with the four given and without. Tests: `server/work/tests/test_things.py`, in the two tests rule 4 names.
- **W1-23.** The fixture. `build_company` runs one command more, each company holds one row of the new table, and the counts the fence test and the loader's counts hold are those rule 4 names. Tests: `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py`.
- **W1-44.** A day that is assumed says so, in the reading and on the page. It is numbered last so that no other number moves.
  - **In the reading.** On books built by commands, two bills of one invoice day: one with no row, and one given by the command the very day the default gives, its invoice day plus 30. Both read the same `due_date`. The first reads `due_stored` false and the second true, and `due.bill_due_stored_sql()` in a statement of the test's own gives the same for each. A bill given another day reads that day and true. The two stand in the list's order by their ids, since their days are one.
  - **On the page**, with stubbed answers of those two bills and a fixed day after their due day: the first's row writes "Net 30, the default" and the second's "Net 30", each in its `span.terms`, and both carry "Overdue". The confirmation to pay the two writes the same two under **Due**. A bill with a stored day of fifteen days writes "Net 15", and no row writes "the default" for a stored day.
  - **On the form**, before a day is typed, the line beside **Due** reads "Leave empty for Net 30, the default: due 30 days after the invoice date." (W1-36).
  - Tests: `server/ledger/tests/test_due_day.py::test_an_assumed_day_says_so`, `web/src/pages/Bills.test.tsx`.

The demo.

- **W1-24.** The step. `DEMO_STEPS` holds 62, the last this one, and the 61 before it are as they were. On the small world, by the demo's own steps: a database that holds the 61 gains the questionnaire at its next load, which executes one command for the step; the load after it executes none. The questionnaire is of `assoc-002`'s second home, with its lender, its two days, its contact and five questions, taken in by the system, with no draft. A whole load ends well and executes none where a visitor has finalized that questionnaire by hand, and where its draft was logged and its proposal rejected; the questionnaire's row is then as it was. The command run again alone executes nothing and exits 0. The tests that count the steps hold 62, and `docs/hosting/railway.md` quotes it. Tests: `server/agents/tests/test_return_by_demo.py`, and the seven files rule 4 names.
- **W1-25.** No real person. The contact of the step is the made-up name of this spec, its address ends `@example.com`, and its phone number is `params.PHONE_PREFIX` and two digits. No file of this piece holds another person's name, an address at another domain or a phone number of another kind, a test's own stubs among them. Test: `test_return_by_demo.py::test_the_contact_is_made_up`.
- **W1-26.** `scripts/check_return_by.sh` exits 0 as the last line of `make check`, and the two tests that hold the recipe's last lines hold it there. Tests: `web/src/closeDeskFiles.test.ts`, `web/src/inboxFiles.test.ts`.
- **W1-27.** `make check-prod` exits 0 with the step and its new checks, from the same commit as W1-43. The entries each of the three loads gains are recorded in the progress file.

The screens.

- **W1-28.** The words and the state. For a stored day `termsInWords` gives "Net 30", "Net 15" and "Net 1" for those days and "Due on receipt" for none; for an assumed day "Net 30, the default" and "Net 45, the default"; and nothing for a number below zero and for null, which is what `daysBetween` gives a text that is no day. The days it is handed are counted by `daysBetween` across a month's end and a leap day. The source of `dates.ts` still holds no `Date`. `dueState` gives `DUE.overdue` for a thing that waits one day past its day, and none on the day, before it, for a thing that does not wait, for a null day and for a text that is no day. The table written out in `states.test.ts` holds `due` with its one state, amber, and one state more in all; and the scan of the pages' sources finds no page that writes "Overdue" as a text of its own or the class of a pill. The names of a work item in the generated schema hold `due`. Tests: `web/src/dates.test.ts`, `web/src/states.test.ts`, `web/src/work.test.ts`.
- **W1-29.** A bill's row, with stubbed answers and a fixed day. A row has as many cells as it has today, and the table the nine or ten headings it has, the first of the bill's reading "Invoice date" and "Due". The first cell holds, in order and each in an element of its own: the invoice day, the due day, the terms, and the pill for a bill that waits past its day. The terms read "Net 30, the default" for an assumed day, and "Net 15", "Net 30" and "Due on receipt" for stored ones. A bill due on the fixed day and one due after it carry no pill. A paid bill past its day shows its days and its terms and no pill. The pill is `pill amber`. The status cell holds its one pill, the last of the row, and the vendor's cell the name and a vendor's mark as before. The rows stand in the answer's order. Test: `web/src/pages/Bills.test.tsx`.
- **W1-30.** The figures and what is asked. The summary is asked with `on`, the fixed day, and the list as before; both are of one day. Four figures in order, the fourth "Overdue" with the answer's amount and count, "1 bill" in the singular, and "0.00" and "0 bills" for none. With `?on=2030-01-01` in the page's own address the list and the summary are still asked with the fixed day. The page invalidates what waits when it does today and at no other time. Test: `Bills.test.tsx`.
- **W1-31.** The confirmation to pay. Its table holds **Due** after **Invoice number**, with each bill's day in words, under it its terms as the list writes them, and under them the pill where it applies, and an empty cell in the row of the total. With several bills and "Bank transfer" chosen it holds seven headings, **Reference** the last. The confirmation to approve is as it was. "Record payment" is enabled exactly when it is today, a bill's check number and reference are its own as before, and the command sent holds today's payload and no field more. Test: `Bills.test.tsx`.
- **W1-32.** The mark is from the page's day. In a file that replaces nothing: with the clock at the last second of 2026-12-15 in Los Angeles a bill due on 2026-12-15 carries no mark and one due on 2026-12-14 carries it; under `zoneForThisTest("Asia/Kolkata")` at that second the first carries it too. The sources of `Bills.tsx`, `Questionnaires.tsx`, `Work.tsx`, `InvoiceInbox.tsx`, `InvoiceInboxNextStep.tsx` where `i2` made that file, `states.ts` and `dates.ts` name no `Date`, and the test that one file builds a calendar object (`web/src/times.test.tsx:263-307`) passes unchanged. Test: `web/src/dueDay.test.tsx`.
- **W1-33.** The questionnaires' list and an opened one, with stubbed answers and a fixed day. The table has the six headings it has, the first reading "Received" and "Return by", and a row its six cells. The first cell holds the day received, then the return-by day in words or "No day given", then the pill for a questionnaire that is not finalized past its day: none on the day, and none for a finalized one. The opened questionnaire shows, in `dl.questionnaire-return`, **Return by** with the day and the pill where it applies, or "No return-by day was given.", and **Lender's contact** with the lines that are there, a name alone among them, or "No contact was given.". A name, an address and a phone number that hold `<b>` are shown as text, and the address is no link.
  - **The head and the sheet are as they were.** For a questionnaire that is not finalized the element stands directly after the head, and the head holds its four names and values (`Questionnaires.test.tsx:936-950`, unchanged). For a finalized one, taken in with a day and a contact, the element stands directly before `div.answer-sheet` and outside it, with the day and no pill; the sheet's list holds its four values and no other (`:1740-1744`, unchanged), and nothing inside the sheet holds "Return by", "Lender's contact", the day or a value of the contact.
  - **On paper** the element is hidden: the style sheet's block for paper holds a rule that names it, which a new test of `web/src/styles.test.ts` reads, and the browser file holds it under print media (W1-39).
  - Tests: `web/src/pages/Questionnaires.test.tsx`, `web/src/styles.test.ts`.
- **W1-34.** The form. Behind its button, the four fields stand after **Received**, under their line, for the three roles, and the labels in order are the nine. The keyboard's place goes where it goes today. Filled, the payload holds the five and the four. With two of the four filled it holds those two. With none filled it is the payload of today, which the existing tests hold unchanged, under the key of today. A second press of an unchanged form sends the same key. After a questionnaire is taken in the four are empty, and the page invalidates what waits once, as today. A field found by the label "Lender" or "Received" is found alone. Test: `Questionnaires.test.tsx`.
- **W1-35.** Work, with stubbed answers and a fixed day. A line of bills with a `due` shows in its third cell "First due" and the day, and under it the pill where the fixed day is after it; its first, second and fourth cells are as they are. A proposal with a `due` shows in its third cell the day it was proposed and, under it, "Return by" and the day, and the pill likewise; its link holds its phrase and its thing as before. An item with a null `due` is drawn as before, and the existing rows of the file read as they read. The rows stand in the answer's order. Test: `web/src/pages/Work.test.tsx`.
- **W1-36.** The by-hand form, with stubbed answers.
  - **The field.** **Due** stands after **Invoice date** with its line, which reads "Leave empty for Net 30, the default: due 30 days after the invoice date." before a day is typed. Both numbers are the answer's: with an answer of 45 the line reads "Net 45, the default" and "45 days", and so does the due day's line after a refusal.
  - **What is sent.** With **Due** empty the form sends `i2`'s two commands and no other. With a day it sends three, the third with the bill the first's result names and the day, after the second is answered, and what waits is invalidated once for the run. A day before the invoice date says its words and sends nothing.
  - **The second fails and the third is still sent.** With the second refused, and with the second bringing no answer, the third is sent all the same, in the second case after the email was asked again. Where the third is then carried out the page shows `i2`'s words and **Finish this email** and no line of the due day.
  - **The third fails.** A third that is refused, and one with no answer, each show their own line and "Try again", with the second carried out and with the second refused. With both failed, both lines and both buttons stand. "Try again" sends the third alone, with the same payload under the same key, and its line goes when it is carried out; **Finish this email** sends the second alone, and the due day's line stays as it was.
  - **The first brings no answer.** Where the email asked again names no bill, the form stays open with the day in its field. Where it names one, no due day was sent, the due day's line stands with "Try again", and that button sends the third for the bill the email's reading names.
  - **The first is refused `key_reuse_mismatch`.** No due day is sent, also where the email asked again names a bill. The form then closes, and the line "The due day was not sent. The bill for this email was recorded by another call." stands with no button. Where the email names no bill the form stays open with the day in its field.
  - **The page is left.** With the page drawn again on that email after a second and a third that were both refused, **Finish this email** stands and no line of the due day does; **Finish this email** sends one command, and nothing sends a due day.
  - Test: in the file `i2` gives its form's tests, `web/src/pages/InvoiceInboxNextStep.test.tsx`.
- **W1-37.** The shared tests of the words and the look. `commands.test.ts`: one command and two phrases more, "Record a bill's due day" and "Recorded a bill's due day" in their place. `AuditLog.test.tsx`: one choice more, in its place from A to Z. `words.test.tsx`: a proposal, a trail entry and an audit entry of the command read as phrases; and Bills with a due day and a mark, the questionnaires with a return-by day and a contact, and Work with a `due` read the same for a reader in Los Angeles and for one in Kolkata, with no day left as stored. `look.test.tsx` holds the Bills page's text with the two days, the terms and the mark in a row, the fourth figure and the confirmation to pay. `pills.test.tsx`: the mark is `pill amber` on a bill's row, on a questionnaire's row and on a row of Work; the terms, "No day given" and a contact are no pills. `styles.test.ts`: no colour is written outside the first block and no value added to it; the digests and the list of the selectors that scroll sideways are as they were. Test: those six files.
- **W1-38.** In the world as the browser files of `web/e2e/` meet it, `web/e2e/zz-due.spec.ts`, which issues no command, as the admin. A helper, `web/e2e/zz-due-file.ts`, reads `events.jsonl` and `replay-report.json` and works out, from nothing the product answers, the bills of `assoc-001` that wait, each with its invoice day plus 30, with `DEMO-0001`, the bill `web/e2e/invoice-inbox.spec.ts` recorded. Every clock of the file is set: no assertion of it hangs on the day it runs.
  - With the browser's clock set to noon of 2025-03-15 in the zone the file names: the rows under "Unpaid" stand by the helper's days, never later before earlier; each row's first cell holds its invoice day, its due day and "Net 30, the default", by the helper; exactly the rows the helper finds overdue carry the pill; and the figure "Overdue" is the helper's count and total, and equals the count and the sum of the rows that carry the pill.
  - With the clock at noon of 2025-03-14 the same holds for that day, and the two differ by the bills due on 2025-03-14.
  - Under "All" the newest invoice stands first.
  - At 1440 by 960, with the clock at noon of 2025-04-30, when every row that waits carries the pill and reads "Net 30, the default": the table is no wider than its card, and the button of the first row and of the last stands inside the card. The build writes the two widths in its progress file.
  - There, the confirmation to pay two bills with "Bank transfer" chosen, one of them the bill whose vendor has no tax form: seven columns, a field in each row, that vendor's mark beside its name, and each bill's day, terms and mark under **Due**. It is no wider than its card. It is cancelled, and nothing is sent.
  - The questionnaire the earlier file took in stands first under "Not finished", with its return-by day in words, with the pill at 2025-03-30 and without it at 2025-03-28; opened, it shows its contact as text. The others read "No day given".
  - Work shows the two lines of bills with the helper's earliest days in their third cells.
  - At 390 by 844 the Bills page and the questionnaires are no wider than the window.
  - The page sent nothing but the sign-in.
- **W1-39.** The browser files that were there, as rule 4 edits them. `lender-questionnaire.spec.ts` takes its third questionnaire in with a return-by day and a contact and reads both in the opened questionnaire, the day with the mark "Overdue" after it. On the finalized questionnaire it holds the element of the return-by day and the contact among the things that are shown on a screen and hidden under print media, five where there were four, and the sheet's five answers as before. `zz-bills-trial-balance.spec.ts` holds `DEMO-0001`, the bill `invoice-inbox.spec.ts` recorded, at the foot of the list and the two bills due first in the confirmation. `zz-vendor-records.spec.ts` holds the first row to its status and the mark of its due day, and the marked row's button inside the card as before. The four files that hold a line of bills cell by cell hold its first due day. `zz-look.spec.ts` takes the eight photographs of part 16, with the clock set, and its last test holds them. `zz-words.spec.ts` finds four figures on Bills.
- **W1-40.** The by-hand form in the world. `web/e2e-inbox/inbox-by-hand.spec.ts` fills **Due** with 2025-03-25 for the bill it records, sends `record_vendor_bill_due_day` after `mark_email_recorded`, and reads "Mar 25, 2025" and "Net 15" on that bill's row of the Bills page, with no "the default" in that row.

All of it.

- **W1-41.** The migrations. `manage.py migrate` applies `0007` of the agents' app and `0008` of the ledger on a database that holds rows of both tables' neighbours, and backward again; after the first, every questionnaire that existed reads null in the four and no row of `vendor_bill` changed. `makemigrations --check --dry-run` finds nothing to add. The test of the first is `server/agents/tests/test_return_by.py::test_a_questionnaire_taken_in_before_reads_null`; the other two are run by the build once and written in the progress file.
- **W1-42.** No file of a table of bills. The seven tables that can be taken away as files hold the columns they hold, and none of the seven files holds a due day: the trial balance, the balance sheet, the income statement, the owners' balances by age, the vendors' bills by age, the check register and the general ledger. The existing tests of those files pass unchanged. This piece changes nothing of `web/src/pages/reportCsv.ts`, `web/src/csv.ts` and `web/src/download.ts`: the founder's session reads that from the branch's diff. The Bills page offers no file. The Audit log's file, which `n1` adds, is not among the seven and is not claimed here: it holds an entry's thing as `n1` words it, the day of an entry of `record_vendor_bill_due_day` with it.
- **W1-43.** `make check` exits 0 from a clean state, with `web/openapi.json` and `web/src/api/schema.d.ts` the generated ones. `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock` are as they were. No file under `server/actions/`, under `server/tenancy/` other than the one test, under `server/vendors/`, or under `server/ledger/commands/` other than `__init__.py` and the new command is changed: the founder's session reads that from the branch's diff.

## Testing Plan

Each new test carries `protects=`, `fails_when=` and `no_claim=`.

- **The gate's rules for the server's tests** (the row `make test` of `CLAUDE.md`).
  - The server's tests run side by side, a file's tests in one worker, each worker on its own copy of the test database. No test of this piece starts a thread, so none asserts that a thread is still blocked and none is marked `serial`. If the build finds it needs such a test, the test is marked `@pytest.mark.serial` directly under a comment that begins `# serial:` with its reason.
  - No test file mixes tests that are rolled back and tests that commit: every test of this piece is rolled back, the tests of the demo's step and of the replay among them, as `server/agents/tests/test_lender_demo.py` and `server/world/tests/test_vendor_records_demo.py` are. The owner role's `TRUNCATE` is tried in a file of its own, `test_due_day_tables.py`, in a test with no fixture and no insert.
  - No test is skipped, and no `skip` or `xfail` is written: a skipped test fails the gate by its count.
  - A test that fails side by side is a finding. It is never run again to get a pass: it is made safe in its own file and the founder's session is told. A test is debugged with `JOBS=1`.
  - No marker is written that is not registered: the collection refuses one.
- Server, the agents' app: W1-1 to W1-6, W1-8, W1-9 and the first part of W1-41 in a new file `server/agents/tests/test_return_by.py`, on the desk of `server/agents/tests/lender_support.py`; W1-24 and W1-25 in `test_return_by_demo.py`, as `test_lender_demo.py` loads the demo.
- Server, the ledger: W1-10 and W1-11 in `server/ledger/tests/test_due_day_tables.py`; W1-12 to W1-18 and the server's half of W1-44 in `test_due_day.py`, on books built with the helpers of `server/ledger/tests/` and the two companies of `server/conftest.py`.
- Server, the world and the work: W1-19 and W1-20 in `server/world/tests/test_due_replay.py`, with the helpers of `server/world/tests/replaying.py`; W1-21 in `server/work/tests/test_due_first.py`; W1-22 in `server/work/tests/test_things.py`.
- Screens, Vitest: W1-28 in `dates.test.ts`, `states.test.ts` and `work.test.ts`; W1-29 to W1-31 and the page's half of W1-44 in `Bills.test.tsx`; W1-32 in the new `web/src/dueDay.test.tsx`; W1-33 and W1-34 in `Questionnaires.test.tsx`, with one test of the rule for paper in `styles.test.ts`; W1-35 in `Work.test.tsx`; W1-36 in `InvoiceInboxNextStep.test.tsx`; W1-37 in the six shared files. The tests run in the zone `web/vite.config.ts` names, and a test that needs another sets it with `zoneForThisTest` (look rule 12). A test that presses a key where the page must not hear it puts the keyboard where the page listens first (Bills page rule 9).
- Browser: W1-38 to W1-40.
- `make check-years` is not asked for: the piece changes nothing of the books, the replay, an oracle, a verify command or `prove_years`, and no command the replay sends. `make check-prod` is, since `server/world/demo.py` changes.
- After the tests pass, at least thirty deliberate breaks, one at a time, each restored, with the test that caught it; a break no test catches gets a test. Among them, each with its criterion:
  1. the email address put in lower case before it is stored (W1-1);
  2. a contact name of 201 characters let through by the payload (W1-2);
  3. `read_only` added to the roles of `receive_lender_questionnaire` (W1-3);
  4. the serializer taken off the payload, so that a call with none of the four dumps four nulls (W1-4);
  5. `return_by` left out of `LATER_FIELDS` (W1-4);
  6. a field left out of the dump also when it was given, so that it is not stored in the audit entry (W1-4);
  7. the check of the contact's phone number left out of the migration (W1-5);
  8. `return_by` added to `QuestionnaireRequest` and written into `user_text` (W1-6, and the existing test of the fixed text);
  9. the contact's name added to the data sheet as a figure (W1-6);
  10. the contact's name given to the thing of a questionnaire's proposal (W1-6, W1-22);
  11. `contact` of the detail filled from another questionnaire of the same lender (W1-8);
  12. the questionnaires with no day put before those with one (W1-9);
  13. the order by return-by day applied under `finalized` and with no status too (W1-9);
  14. the cursor of the order by day made of the time and the id alone, so that a page repeats a row (W1-9);
  15. the trigger that refuses a truncate left off `vendor_bill_due_day`, so that the table can be emptied (W1-10 alone: with `CASCADE` the named table's own trigger refuses first, so the existing tests pass without it);
  16. the table left out of one of the three statements that truncate a bill as the owner (W1-10);
  17. the same-association reference left off, so that a row can name a bill of another association (W1-10);
  18. the fence not forced on the table (W1-11);
  19. a due day before the invoice day let through (W1-12);
  20. the command made to write the day into `vendor_bill` (W1-13, and the append-only trigger of the ledger);
  21. the default terms added as 31 days (W1-14, W1-20);
  22. the row with the latest day made to stand, and not the row recorded last (W1-15);
  23. the default written out again as `b.invoice_date + 30` in the list's statement, with no look at a stored row (W1-15, by the one replacement and by the bill with a row);
  24. the queue's line given the latest of its bills' days (W1-15, W1-21);
  25. the bills under `open` left in today's order (W1-16);
  26. two bills of one due day ordered by the largest id first, so that the cursor skips one (W1-16);
  27. a second statement that reads the due days of the page (W1-16);
  28. a bill due on the day counted as overdue, by `<=` for `<` (W1-14, W1-17);
  29. a paid bill past its day counted as overdue (W1-17);
  30. `CURRENT_DATE` used where `on` is left out of the summary (W1-17, W1-18);
  31. a field `due_date` given to `record_vendor_invoice` with a default of null (W1-19, by the seven names of the dump);
  32. the lines of bills left in the order of their names where their days differ (W1-21);
  33. the queue's proposals ordered by return-by day with the nulls first (W1-21);
  34. `on` read by the queue and a count of what is overdue sent in a line (W1-21);
  35. the new command left out of the table of rules, and its rule given no day (W1-22);
  36. the new step put before the vendors' records (W1-24);
  37. the step's key built with the day of the run in it, so that a second load takes the questionnaire in again (W1-24);
  38. the step made to draft the questionnaire with the stand-in, so that a twelfth proposal waits (W1-24, W1-27);
  39. the script put before the first run of the browser files (W1-26, and the browser files that count the questionnaires);
  40. "Net 30, the default" written for every bill, whatever its two days and whether its day is stored (W1-28, W1-29, W1-44);
  41. `dueState` giving the mark on the day itself (W1-28, W1-32);
  42. the mark drawn for a paid bill (W1-29);
  43. a cell of its own given to the due day in a bill's row (W1-29, and W1-38 by the button at 1440px);
  44. the mark set beside the due day on one line, so that the column widens (W1-38);
  45. the summary asked with no `on` (W1-30);
  46. the mark drawn red, by a class written in the page (W1-28, W1-37);
  47. a `new Date` written in `Work.tsx` in the place of `today()` (W1-32);
  48. the page taking its day in UTC, so that a reader in Los Angeles in the evening reads tomorrow's marks (W1-32);
  49. the contact's address set as a `mailto:` link, and a name set as HTML (W1-33);
  50. the form sending the four as empty texts when they are empty (W1-34, by the existing tests of the payload);
  51. a field labelled "Lender's contact name" (W1-34, and `lender-questionnaire.spec.ts`);
  52. the by-hand form sending the due day before `mark_email_recorded` (W1-36, W1-40);
  53. the by-hand form writing 30 in its line and not the answer's number (W1-36);
  54. "Record payment" disabled for a bill that is overdue (W1-31);
  55. the rows of Bills sorted again by the page, by invoice day (W1-29, W1-38);
  56. a column **Due** added to the file of the vendors' bills by age (W1-42);
  57. the condition for overdue made a constant, built when the module is loaded (W1-15, by the one replacement);
  58. `bill_due_sql` imported by name into the summary's file, so that the replacement on the module does not reach it (W1-15, by the replacement and by the scan);
  59. `due_stored` sent true for every bill (W1-44);
  60. ", the default" left off an assumed day, and then written on a stored day of thirty days (W1-44, W1-28);
  61. the return-by day and the contact drawn inside `div.answer-sheet` (W1-33, and the existing test of the sheet's four values);
  62. the rule for paper that hides `dl.questionnaire-return` left out (W1-33, W1-39);
  63. the due day not sent when `mark_email_recorded` was refused (W1-36);
  64. "Try again" for the due day sending `mark_email_recorded` as well (W1-36);
  65. a proposal whose questionnaire is finalized given its return-by day (W1-21);
  66. `span.terms` kept on one line, so that the first column widens at 1440px (W1-38);
  67. after `key_reuse_mismatch`, the typed day sent to the bill the email names (W1-36).

Estimate: about 65 server tests, about 60 Vitest tests, one new browser file of six tests, one new test of photographs, and the edits to nine browser files.

## Shared files this piece may change

This list is closed. A file marked "after `i2`" is one `i2` changes first: its places are found by what they hold. A file `n1` also changes is joined by whoever merges second ("Where this piece meets the others").

| Path | What changes |
|---|---|
| `server/agents/migrations/0007_questionnaire_return_by.py` | new: the migration of part 1. The founder's folder, allowed here for that |
| `server/ledger/migrations/0008_bill_due_day.py` | new: the migration of part 4. The founder's folder, allowed here for that |
| `server/agents/models.py`, after `i2` | the four fields of `LenderQuestionnaire` and the three constants. Nothing of another model |
| `server/agents/commands/receive_lender_questionnaire.py` | the four fields of the payload, their three types, the serializer, and the four in what the handler stores |
| `server/agents/api.py`, after `i2` | `return_by` in `QuestionnaireItemOut`; `return_by` and `contact` in `QuestionnaireDetailOut`, with `QuestionnaireContactOut`; `page_due_first` and the order of the list under `waiting` and the three statuses that are not finished; `default_terms_days` in the answer of `i2`'s `GET /api/bill-options`. Nothing of the status rule, the emails, the runs or the drafted reports |
| `server/agents/management/commands/seed_lender_return_by.py` | new: the command of part 15 |
| `server/ledger/models.py` | `VendorBillDueDay`. No other model changes |
| `server/ledger/due.py` | new: the rule of part 6 |
| `server/ledger/commands/__init__.py`, `record_vendor_bill_due_day.py` | one name more in the list; the new command |
| `server/ledger/api.py` | the bills list: `due_date` and `due_stored` in `BillOut`, the places for the join, the day, whether it is stored and the order in `_BILLS_SQL`, the two orders and the two cursors, with the nine names an existing test finds kept as they are. The summary: `on`, `overdue`, the two names of `BillSummaryRow`, and `bill_summary_row`. Nothing of a vendor's standing, the cash, the trial balance, the entries, the bank, the check register or the general ledger |
| `server/work/items.py`, `server/work/api.py` | an item's `due`; the statement of the lines of bills, the fourth value of `bill_rows`, and the lines' order in `_in_shown_order`; the proposals' statement and its order; `due` in `WorkItemOut` and `_item_out`. `KINDS`, `QUEUE_LIMIT`, the board, the count of the shell and the readings of the association in view answer what they answer |
| `server/audit/things.py`, after `i2` | one rule, `_a_bill_due_day`, and its row in `RULES` |
| `server/conftest.py`, after `i2` | one command at the end of `build_company`, one name of `CompanyData`, and the docstring of `two_companies` |
| `server/world/demo.py`, `server/world/management/commands/load_demo.py` | the one step and the docstring; the docstring and the `help` |
| `Makefile`, after `i2` | one line at the end of `check`, `scripts/check_return_by.sh`. No line it has is changed |
| `scripts/check_return_by.sh` | new |
| `scripts/check_prod.sh`, after `i2` | the homes it reads (`:228`), the reading of the questionnaires (`:238-241`), what is wanted of them (`:265-268`), and the comments that say what the steps leave (`:34-35`, `:57-75`, `:176-191`) |
| `docs/hosting/railway.md`, after `i2` | the number of steps it quotes (`:147`, `:207`), what the demo gained (`:156`), the walk's line on the questionnaires (`:179`) and one line more after its last (`:184`) |
| the existing tests rule 4 names | as rule 4 says |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types` |
| `web/src/api/commands.typecheck.ts`, after `i2` | two calls for the new command and one valid call of `receive_lender_questionnaire` with the four (after `:986-1017`), and its head comment |
| `web/src/states.ts`, `web/src/states.test.ts`, after `i2` | `DUE`, its entry in `STATES`, and `dueState`. No other state, colour or function changes |
| `web/src/dates.ts`, `web/src/dates.test.ts` | one function, `termsInWords`, and its tests. Nothing they hold is changed |
| `web/src/commands.ts`, `web/src/commands.test.ts`, after `i2` | one row: the command with its two phrases, in the table and in the table the test writes out |
| `web/src/pages/Bills.tsx`, `Questionnaires.tsx`, `Work.tsx` | as parts 11 to 13 say |
| `web/src/pages/InvoiceInbox.tsx` and the files `i2` gives its form, after `i2` | as part 14 says |
| `web/src/styles.css`, `web/src/styles.test.ts`, after `i2` | the rules of part 16, with no colour and no value added |
| `web/e2e/zz-look.spec.ts`, after `i2`, and the browser files rule 4 names | as rule 4 says |
| `docs/progress/w1-when-it-is-due.md`, `docs/decision-logs/0066-w1-choices.md` | new, the build's own |

New: `server/ledger/due.py`, `server/ledger/commands/record_vendor_bill_due_day.py`, `server/agents/management/commands/seed_lender_return_by.py`, the two migrations, `scripts/check_return_by.sh`; `server/agents/tests/test_return_by.py` and `test_return_by_demo.py`, `server/ledger/tests/test_due_day.py` and `test_due_day_tables.py`, `server/world/tests/test_due_replay.py`, `server/work/tests/test_due_first.py`; `web/src/dueDay.test.tsx`; `web/e2e/zz-due.spec.ts` and `web/e2e/zz-due-file.ts`.

Not changed, and this list is closed too:

- `world.json`, `events.jsonl` and every pinned hash that exists; `server/world/generator.py`, `replay.py`, `loader.py`, `questions.py`, `mail.py`, `documents.py`, `reports.py`, the vendor records' two modules and the two oracles.
- `server/actions/`, whole. `server/tenancy/` but for the one test. `db/`. Every migration that exists.
- `server/ledger/commands/record_vendor_invoice.py`, `approve_vendor_bill.py`, `pay_vendor_bill.py` and every other command of the ledger; `server/ledger/status.py`, `cash.py`, `posting.py`, `balances.py`, `statements.py`, `statements_api.py`, `bank.py`, `checks.py` and `vendors_api.py`.
- `server/agents/questionnaire.py`, `questionnaire_model.py`, `datasheet.py`, `papers.py`, `lender_eval.py`, `lender_grading.py`, `lender_record.py`, `invoice.py`, `model.py`, `report.py`, `close.py`; the commands of the agents' app but the one; `seed_lender_questionnaires.py`, `draft_lender_questionnaires.py` and `eval_lender_agent.py`; `i2`'s `handling.py` and `duplicates.py`; everything under `docs/evals/`.
- `server/vendors/`, `server/packets/`, `server/portal/`, `server/documents/`, `server/accounts/`, `server/audit/` but for `things.py`; `server/homeagent/`.
- `scripts/` but for the two named; a Compose file, a `Dockerfile`.
- `web/src/today.ts`, `web/src/times.tsx`, `web/src/money.ts`, `web/src/idempotency.ts`, `web/src/things.tsx`, `web/src/work.ts`, `web/src/csv.ts`, `web/src/download.ts`, `web/src/pages/reportCsv.ts`, `i2`'s `web/src/amounts.ts`; `web/src/shell/`, `web/src/App.tsx`; `web/vite.config.ts`, `web/src/test/`; `web/src/phrases.typecheck.ts`; every page but those named; `web/e2e/zz-vendor-choice.ts`, `zz-vendor-records-file.ts`, `bills.spec.ts`, `invoice-inbox.spec.ts`, `zz-vendors.spec.ts`, `zz-monthly-list.spec.ts`; every Playwright config.
- Every spec; `CLAUDE.md`.

## Rules for this piece, on top of the parent's

1. Four columns, one table, one command, four optional fields, two migrations, one script and one step of the demo, and no more. No index, no dependency, no job and no endpoint is added. If the piece seems to need one, stop and report.
2. The ledger rules bind, and no test of a ledger rule is weakened. No command of the ledger that exists changes, and none reads a due day. Nothing is posted, and no posted entry, no bill, no approval and no payment is changed.
3. The questionnaire rules bind. Nothing of a questionnaire that is stored is changed. Nothing of this piece is sent to a model, and no file of the agent, its fixed text, its golden file, its eval or its record of runs is changed. No model is called: every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell.
4. An existing test is changed only in these places, each change listed in the progress file with its file, line and reason; any other change to an existing test is a reason to stop and report. No test is weakened, skipped or deleted. Every line named here is of `main` at `fe54147`, and was read there. In a file `i2` changes first the place is found by what it holds, and a count is brought to what `main` then holds plus this piece's.
   - `server/ledger/tests/test_bills_api.py`. `:69-100`: `item` takes the due day as one argument more and the item it writes out gains `"due_date"` and `"due_stored": False`; its four calls (`:136`, `:138`, `:142`, `:156`) write the four days out, 2025-04-11, 2025-04-09, 2025-03-22 and 2025-02-14. `:256`: `[approved, still_open]`, since the approved bill is due two days before the other. `:335-343`: the open bills in the reverse of `expected`. Reason: an item holds its due day, and under a status that waits the bill due first stands first. The cursors written by hand (`:347-372`) are of a list with no status and stay.
   - `server/ledger/tests/test_bill_summary_api.py`. A helper `_due_first` beside `_newest_first` (`:124-132`), which stays. `:181-183` and `:416-418`: `_due_first` for `_newest_first`. `:190-192`: the two lists hold the same ids, each once, compared sorted, since `every` stands newest first and `waiting` by due day; the order under `waiting` is held nine lines above. `:254`: the set gains `overdue`. `:270-274`, `:286-289` and `:314-318`: each body gains `"overdue": None`. Reason: the order under `waiting`, and the summary's new name, which is null with no day asked. The rows of four it builds (`:307`, `:321-324`) and the function of one argument (`:308-310`) stay.
   - `server/ledger/tests/test_vendor_standing_api.py:1019-1024`. The first page of one bill is read under `status="waiting"` too, so that its cursor is of the order it is handed to. The two pages are held to the bills of `with_day` put by due day and then by id: the first page to the first of them (`:1021`), the second to the seven after it (`:1024`). The two counts of statements stay, and the comment at `:1017-1018` says that both pages are of the bills that wait. Reason: a cursor of the list with no status answers 422 under `waiting`, and the order under `waiting` is by due day. The eighteen bills of that test all wait, so the list under `waiting` holds the bills `with_day` holds. `BILLS_LIST_NAMES` (`:289-299`) and its count (`:345`) are not changed: part 7 keeps the nine names. `server/ledger/tests/test_vendors_names.py:45-49` is not changed either: part 7 keeps the text of `AFTER_CURSOR_SQL`.
   - `server/ledger/tests/test_registry.py`. `:37-57` and `:62-82`: one row each for the new command. `:116` and `:150`: "twenty" for "nineteen". `CROSS_COMPANY` (`:177-301`): one builder, the other company's bill with a day, as the second of `approve_vendor_bill` (`:227-233`). `:521`: 43 for 42. Reason: the ledger registers one command more, and it takes an id.
   - `server/ledger/tests/test_document_tables.py:274` and `:277-280`, and `server/ledger/tests/test_database_rules.py:347-351`, after `i2`: each statement names `vendor_bill_due_day` as well, and its comment says so. Each still ends at a trigger and is held to "is append-only". Reason: the table references a bill, and PostgreSQL refuses a referenced table before it asks a trigger. No other line of either file changes.
   - `server/tenancy/tests/test_fence.py`, after `i2`. The comment that counts the fixture's commands (`:34-58`) gains its lines; the two counts (`:63-64`) are one more each, 53 and 55 after `i2`'s; one row for the table after the last (`:155` today); two references after the last (`:270` today), the row's association and its bill. Reason: the fixture runs one command more.
   - `server/world/tests/loading.py`, after `i2`: the new table with 0, after the last entry (`:185` today). Reason: the loader records none.
   - `server/agents/tests/test_lender_api.py`. `:118-129`: the item gains `"return_by": None`. `:270-363`: the questionnaire gains `"return_by": None` and a `contact` of three nulls. Reason: the readings are widened. No order it holds changes: none of its questionnaires holds a return-by day.
   - `server/work/tests/support.py:99-119`: `item` writes `"due": None` after `"total_cents"`, which a call's own fields stand over as they stand over the others, and its docstring says that a line of bills has its first due day.
   - `server/work/tests/test_items.py`. The three lines of bills it writes out with `item(...)` give `due` among their fields, written out: `:250-258`, the line to approve, 2025-04-11; `:259-267`, the line to pay, 2025-04-09; `:276-285`, the line of two to pay, 2025-04-09. The days follow from the invoice days at `:233-234`, 2025-03-12 and 2025-03-10. Reason: a line holds the day its first bill is due.
   - `server/work/tests/test_queue.py:73-83`: the line of 25 bills gives `due` as 2025-03-31, thirty days after the earliest of the five invoice days at `:48`, and the comment at `:68-69` says that it has no date and a first due day. Reason: the same.
   - `server/work/tests/test_totals_and_lines.py`. `ITEM_NAMES` (`:56-69`) gains `"due"`, its comment says twelve, and the test at `:522` is named for twelve; the four docstrings that say "eleven" (`:7`, `:525`, `:528`, `:925`) say twelve; the three places that hold it (`:544`, `:896`, `:952`) are not changed. `_line` (`:119-139`) takes the line's first due day and writes `"due"`, and each call passes it, written out: by the days the file's helpers give their bills, 2025-03-31 for a line to approve, 2025-04-01 for a line to pay and 2025-04-09 for Quince Row and for the twenty-two; the build holds each to the helper it comes from. `:999-1004`: the rows the replaced function gives hold a fourth value, a fixed day, and its annotation says so. The orders the file holds (`:361-377`, `:442-444`) stay: the days there are one, or run as the names do. Reason: a line holds the day its first bill is due, and an item one name more.
   - `server/work/tests/test_things.py`, after `i2`. In `test_an_entry_of_every_command_names_what_the_table_states` (`:801`): after the bill is paid (`:1093-1102`), one call of `record_vendor_bill_due_day` for that bill, and its `expected` entry after `:1110`, the bill's three values and the day. Reason: the test runs every command of the table (`:1439-1440`).
   - The demo's tests: every count of steps 62 for 61, every sum of what a whole load executes one more, every place of a line counted from the end one further, and every list of the last steps one name longer.
     - `server/world/tests/test_load_demo.py`, every quoted 61 of it:
       - `:56`: `STEPS = 62`, with 61 kept under a name of its own as the earlier counts are (`:57-61`).
       - `:839`, `:842`, `:885`, `:887`, `:889`, `:901`, `:913-914`, `:951`, `:988` and `:1039`: 62 for 61 in the words of the line, "of 62", "all 62 steps", "has 62 steps" and "from 1 to 62".
       - `:895`: the numbers asked for gain 62 at their head, the whole list, and 61 stays, for what the demo held before this step.
       - `:907`: 63 for 62 among the numbers that are refused.
       - `:994`: the steps that are made to fail gain 62 at their end.
       - `:66`, `:242-243`, `:252` and `:457` stay: each names the 61st step itself, the load of the vendors' records, and the new step writes no report.
       - The tail of `expected_steps` gains its line after `:151`; `:803-816` gains the name; after `:819`, the lines after the vendors' records are one, and `:819` holds those two by a slice that ends with them.
     - `server/world/tests/test_demo_year_and_packet.py:69`, `:254-262`.
     - `server/world/tests/test_vendor_records_demo.py`. `:41`: 62. `:88-121`: the test holds the two steps after the 59 and before this piece's one, by a slice of two (`:102-105`), and its name and its docstring say so. `:146-149`, `:166`, `:168-171`: "of 62", one command more, and the places one further.
     - `server/agents/tests/test_report_demo.py:51`, `:249`, `:254-274`, `:403-405`; `test_close_demo.py:60`, `:176-189`; `test_runs_demo.py:37`.
     - `server/agents/tests/test_lender_demo.py`. `:61`, `:292`, `:296-312`, as the others. `:167-173`: `assert_seeded` holds the company to exactly three, the two it holds today and after them the one the new step leaves, held to its fields; all three of its calls follow a whole load. `:397`: three are read, and the third is held to be as it was after each visit. Reason: a whole load takes in one questionnaire more. The test that loads two steps (`:432`) stays.
   - `web/src/pages/Bills.test.tsx`, the summary's request.
     - **The key.** `:30` stays as it is. `SUMMARY` is the method and the path, which is what `stubFetch` finds a route by (`web/src/test/helpers.tsx:75-76`), and it stays the key of the summary's route in its fifteen places: `:151`, `:434`, `:530`, `:580`, `:665`, `:729`, `:770`, `:795`, `:809`, `:825`, `:1304`, `:1427`, `:1477`, `:2731` and `:2852`. None of the fifteen changes.
     - **The request.** After `:30` the file gains one name, `const SUMMARY_ASKED = \`${SUMMARY}?on=2026-12-15\`;`: the summary's request as `seen()` writes it, with its query (`helpers.tsx:87-90`). So a test holds of the request's query that it is `on` with the file's fixed day and nothing more, by the whole text of the request.
     - **The assertions.** The twenty places that hold the summary in what `seen()` gives take `SUMMARY_ASKED` for `SUMMARY`: `:554`, `:637`, `:704`, `:706`, `:714`, `:720`, `:840`, `:906`, `:909`, `:1074`, `:1232`, `:1235`, `:1399`, `:1432`, `:1733`, `:2239`, `:2391`, `:2476`, `:3216` and `:3323`. No other assertion of the file names the summary's request.
     - **The comments.** `:37-38`: four figures. `:3197` and `:3215`: the summary is asked with that day, and the cash with none.
   - `web/src/pages/Bills.test.tsx`, the rest. `:60-98`: the bill gains `due_date`, 2025-02-19, and `due_stored`, false, and a test that gives a bill another invoice day gives it its due day too. `:109-127` and `:1416-1420`: the summary gains `overdue`. `:238-240`, `:1513-1521` and `:2896-2907`: the status's pill is the last of the row, as `:3034-3039` already has it, since the first can be the mark of the due day. `:586-598` and `:1482-1495`: the heading of the invoice day reads "Invoice date" and "Due". `:600-634` and `:1497-1508`: each row's first cell of the bill holds its two days, "Net 30, the default" and, for a bill that waits, "Overdue". `:1433-1437`, `:1454-1458`: four figures. `:1660`: 4 for 3. `:2872-2876`: four names. `:1984-1995`: "Due" after "Invoice number". `:1996`, `:1998-2003`, `:2112-2117`, `:2344-2355`: place 6 for 5. `:2004`: place 5 for 4. `:2045-2049`, `:2628-2632`: heading 6 for 5. `:3110`: the confirmation's one pill is the mark of the due day, and its first cell holds none. Reason: the summary takes the day, a row holds a due day and can hold its mark, and the confirmation to pay has a column more. The confirmation to approve (`:1639-1653`, `:1695-1711`) and the choices of the address (`:3196-3227`) hold what they hold.
   - `web/src/pages/Vendor.test.tsx`. `:731-758`: the bill gains `due_date` and `due_stored`. `:772-777`: the summary's answer gains `overdue`, and the route's key at `:772` stays the method and the path. `:833`: the request as `seen()` writes it gains `?on=2026-12-15`.
   - `web/src/pills.test.tsx`. The lines that put a fixed day in the place of today, at its head. `:86-102`, `:134-165`, `:984-1000`: the bills gain `due_date` and `due_stored`. `:109-114`, `:170-175`, `:1017-1022`, `:1114-1119`: the summaries' answers gain `overdue`; each key stays the method and the path. No cell it reads by place moves.
   - `web/src/look.test.tsx`. The lines that put a fixed day in the place of today, and the comment at `:477`. `:428-473`: the bill gains `due_date` and `due_stored`. `:486-491`: the summary's answer gains `overdue`, under the key it has. `:519-530`: the fourth figure. `:531-547`: "Due" after "Invoice date" (`:538`). `:548-582`: each row gains its due day, its terms and, for the two that wait, the mark. `:630-681`: the confirmation to pay gains "Due", each bill's day, terms and mark, and the empty cell of the total. The confirmation to approve (`:598-622`) is as it is. Reason: look rule 8, which has a page's words change by a spec and that test with them.
   - `web/src/words.test.tsx`, after `i2`. The lines that put a fixed day in the place of today. `:569-587`: the bill gains `due_date` and `due_stored`. `:1574-1577`: the summary's answer gains `overdue`, under the key it has (`:1573`). `:1568-1583`: the words of the Bills page gain the due day as the page writes it. `:475-481`, `:496-563`: the questionnaires gain `return_by` and `contact`, one of them with a day and a contact. `:564-567`: the list's items gain `return_by`. `:130-150`, `:307-322`: a work item gains `due`. `:110`, `:158`, `:198`: one more than each then holds, 55 for 54. `:241`, `:254`: two more. `:257`: one more.
   - `web/src/pages/Questionnaires.test.tsx`. The lines that put a fixed day in the place of today. `:145-155`: the item gains `return_by`, null. `:222-240`: the questionnaire gains `return_by`, null, and a `contact` of three nulls. `:626-635`: the first heading reads "Received" and "Return by". `:636-639`: each row's first cell gains "No day given". `:2323-2329`: the form's labels in order gain the four after "Received". `:936-950`, the head's four names and values, and `:1740-1744`, the four values inside an answer sheet, are not changed: the return-by day and the contact stand in an element of their own, outside both. The payloads at `:797-805` and `:2517-2525` and the keys at `:916-920` are as they are, and hold that a form left as today sends what it sent. No cell it reads by place moves.
   - `web/src/pages/Work.test.tsx`: the lines that put a fixed day in the place of today, and `item` (`:57-71`) gains `due`, null. No row it holds changes. `web/src/work.test.ts:160-172`: the names of a work item gain `due`.
   - `web/src/states.test.ts`, after `i2`. The table written out (`:53-176`) gains `due`; `:209`, one more than it then holds; `:379-381`, the phrases gain "Overdue".
   - `web/src/commands.test.ts`, after `i2`. The table written out gains the command between `record_owner_payment` and `record_vendor_insurance` (`:200-209`); `:276`, `:312`, `:340`, `:371`, `:372`: one more each; `:373`: two more; `:310`: the comment.
   - `web/src/pages/AuditLog.test.tsx`, after `i2`. The list (`:103-155`) gains the proposed phrase with its name after "Record a bill" (`:140`); `:275-276`: one more; `:477`: the comment.
   - `web/src/closeDeskFiles.test.ts:72-80` and `i2`'s `web/src/inboxFiles.test.ts`: the lines each holds at the end of the recipe are followed by one more, `scripts/check_return_by.sh`, which is the last. The count of the lines that run a browser is as `i2` leaves it. Reason: the script runs last.
   - `i2`'s `web/src/pages/InvoiceInboxNextStep.test.tsx`: where its tests write the answer of `GET /api/bill-options` out, it gains `default_terms_days`; where they hold the form's fields in order, "Due" after "Invoice date". The commands a form with no due day sends are as `i2` holds them.
   - `i2`'s `server/agents/tests/test_inbox_next_step_api.py`, in its test of the form's choices (I2-16): where it holds the names or the whole of the answer of `GET /api/bill-options`, the answer gains `default_terms_days`, 30. Its counts of statements stay: the name is a setting and reads no row.
   - `web/e2e/lender-questionnaire.spec.ts`. After `:262`: the form is filled with "Return by" 2025-03-28, "Contact name" Ines Calloway, "Contact email" `ines.calloway@example.com` and "Contact phone" `555-0163`. After the questionnaire is read (`:270-296`), with the helper that finds a name's value (`:124-125`): the value of **Return by** contains "Mar 28, 2025" and holds one pill, which reads "Overdue"; the value of **Lender's contact** holds the name, the address and the phone number, each found by its own text. Neither value is held by its whole text, as `:127` holds another's: the first holds a day and a mark, and the second three lines. `notPrinted` (`:56-67`) gains a fifth thing, the element of the return-by day and the contact, and its comment says five: the loops at `:216-218`, `:220-222` and `:234-236` then hold it shown on a screen and hidden under print media, on the finalized questionnaire, which has neither a day nor a contact. No other line it holds changes: its columns are where they were (`:20-21`). Reason: the world gets its one questionnaire with a return-by day here, and the element is on no paper.
   - `web/e2e/zz-bills-trial-balance.spec.ts`. `:243-247`: four names. `:259-263`: the row of `DEMO-0001` is the last, and its first cell of the bill holds its invoice day, "Apr 9, 2025", "Net 30, the default" and "Overdue". `:270-272`: the last row holds "Approve". `:302`: place 5 for 4. The comments at `:147`, `:208`, `:250` and `:283`: "due first" for "newest". The cells it reads by place (`:265`, `:286`, `:289`, `:296`) are where they were. Reason: the order under "Unpaid", and the confirmation's column.
   - `web/e2e/zz-vendor-records.spec.ts:401-402`: the first row holds two pills, the mark of its due day and its status, in that order, and its vendor's cell none. Reason: on the day the test runs every bill that waits is overdue. `:404-423`, which holds the marked row's button inside the card, stays.
   - `web/e2e/zz-waits-first.spec.ts:148-155`, `zz-rows.spec.ts:193-198`, `zz-work.spec.ts:155-160` and `zz-words.spec.ts:393-404`: the third cell of a line of bills holds its first due day and the mark, "First due Mar 4, 2025" for the 24 and "First due Apr 9, 2025" for the one, which the files that work a total out from the world's files work out the same way. `zz-words.spec.ts:565-569`: four names.
   - **Seven existing browser files read a mark with no clock set.** Each holds a mark of a day on or before 2025-04-09, which is past on every day the gate can run, so each passes on any day, and the comment of each edit says so:
     - `lender-questionnaire.spec.ts`: the pill "Overdue" in the value of **Return by**, for the day 2025-03-28 it typed itself;
     - `zz-bills-trial-balance.spec.ts:259-263`: "Overdue" in the first cell of `DEMO-0001`, due 2025-04-09;
     - `zz-vendor-records.spec.ts:401-402`: the mark as the first of the first row's two pills, for a bill due on or before 2025-04-09, as every bill that waits is;
     - `zz-waits-first.spec.ts`, `zz-rows.spec.ts`, `zz-work.spec.ts` and `zz-words.spec.ts`: the mark under "First due Mar 4, 2025" and under "First due Apr 9, 2025", on the two lines of Work.
     - None of the seven holds that a mark of what is overdue is absent. The new browser file and the photographs set the clock.
   - `web/e2e/zz-look.spec.ts`, after `i2`: eight names more in `NAMES` (`:50-116`), the counts in its head comment (`:15-18`), `due`, null, in the item it writes out for Work (`:754-769`), the comment at `:556-557`, and the new test before its last (`:1869`). The three lines of bills it stubs twice (`:817-848`, `:1569-1600`) each give a `due`, 2025-04-09 for the one to approve and 2025-03-04 and 2025-03-11 for the two to pay, so that a photograph shows a line as the product draws one.
   - `i2`'s `web/e2e-inbox/inbox-by-hand.spec.ts`: its fifth step fills **Due** with 2025-03-25; its sixth holds `record_vendor_bill_due_day` as the last command sent; its eighth reads "Mar 25, 2025" and "Net 15" on the bill's row, with no "the default" in that row.
   - `web/src/styles.test.ts`, `web/src/dates.test.ts`, `web/src/today.test.ts` and `web/src/times.test.tsx`: no line they hold changes. The first two gain tests.
5. The due day has one rule and one place, and every reader asks it there. The readings read and write nothing, read no clock, and run inside the company's fence. The founder's session reads the code for this at the merge.
6. The look rules bind. No colour is written outside the first block and no value is added to it; no image, font or icon file; nothing the server sends is set as HTML; a state is a pill only where an element holds the state and nothing else, with its class from `web/src/states.ts`; a table stands in a card that scrolls sideways; a mark widens nothing, and no list gains a column (look rule 15); a form behind a button stays as it is (look rule 14); a command is named by its phrase; no page builds a calendar object.
7. The existing browser files meet the world they expect: `assoc-001` alone has books, the questionnaires are the three they are, and no file but those rule 4 names is changed. The new script stands last in `make check`.
8. Made-up data only, addresses at `example.com` only, phone numbers of the world's kind only, and nothing copied from another product: the clean-room rule of `CLAUDE.md` holds. Do not open the site of a maker of software for associations, for property management or for accounting. If you know of a real person in mortgage lending called Marlow Quince or Ines Calloway, say so in the progress file and take another made-up name.
9. No page and no test quotes the lenders' form. The page's words are those of this spec.
10. No new file of the server holds the word `tracer` or names a model's client: the two tests that read every file of the server for those (`server/agents/tests/test_tracing.py:740-783`, `test_model_client.py:653-679`) pass unchanged. The new management command builds no actor of its own, so the list of the files that may build the system actor (`server/actions/tests/test_permissions.py:79-99`) is as it is.
11. Choices this spec leaves open go in `docs/decision-logs/0066-w1-choices.md`. Progress goes in `docs/progress/w1-when-it-is-due.md`: the edits to existing tests with their lines, each place of a file `i2` changed as it was found, the paths changed, what `makemigrations --check --dry-run` printed, the entries each load of `make check-prod` gains, the widths of the Bills table and of its card at 1440px as the browser measured them, the figures of "What the founder should see" as the build worked them out, the deliberate breaks, what was looked at in the photographs, what was not verified, and the text proposed for `CLAUDE.md`. The build does not change `CLAUDE.md`.

## Known limits accepted for this piece

- **The hosted demo reads overdue throughout.** Its bills date from early 2025 and it is opened in late 2026 or after, so every bill that waits carries the mark and "Overdue" equals "Unpaid". Its one questionnaire with a return-by day is overdue too. The marks are true of the made-up days and say nothing of a real firm. Nothing on the screen says that the days are of 2025: the mixed state, some bills overdue and some not, is seen only in the photographs, which are taken with the clock set.
- A due day reaches a bill on a screen only through the by-hand form. No screen gives one to a bill that is recorded, and none changes one: the command does both, and the row recorded last stands.
- The by-hand form's due day is a third command. Where it is not carried out the bill keeps the default terms, and the page says so. "Try again" is offered only while the page stays on that email. A day typed in a form whose page is left before the day was carried out is gone, and **Finish this email** on a later visit sends no due day.
- Where the first command of the by-hand form is refused `key_reuse_mismatch`, the typed day is not sent at all: a bill that then stands for the email is another call's, and the page says so.
- Where the first command of the by-hand form brings no answer and the email then names a bill, "Try again" gives the typed day to the bill the email names. That is the bill the person typed unless another person recorded one from the same email in that moment; the bill stands in the pane beside the button.
- A bill the invoice agent proposes has no due day of its own: the agent reads none, and its bills are due by the default terms until a person records a day through the command.
- Almost every bill has an assumed day: the replay's, the agent's, and every bill recorded with **Due** left empty. The page says so, "Net 30, the default". "Overdue" on such a bill says that thirty days have passed since the invoice day, and nothing of what the vendor asked for.
- The default terms are one setting for every vendor and every association. A change to it is a change to the code, and moves the due day of every bill that has none stored.
- A due day before the invoice day is refused by the command and not by the database.
- Which row was recorded last is read from the ids, which rise with time: two due days recorded for one bill within the same thousandth of a second may stand in either order.
- A return-by day and a contact cannot be added to a questionnaire that is taken in, nor put right: a wrong one stays, as a wrong question does (questionnaire rule 1). A return-by day before the day received is stored as it came.
- The contact is a name, an email address and a phone number. The lenders' form also has an address and a fax number, and neither is taken. The address is checked for its shape alone, and the phone number is any text of 1 to 40 characters. Nothing stops a person from typing a real name: the product holds made-up data only where its own files write it.
- A row of a list holds two days in its first cell, the second with no word of its own before it: the column's heading names both. A bill that is overdue stands four lines high, and five where the terms of an assumed day break, as they do at 1440px; one that carries a vendor's mark too is no higher.
- The mark is worked out in two places, by the page for a row and by the server for the summary's figure. Tests hold the two to each other; a change to one must reach the other.
- The day is the reader's own clock's. Two people in two zones can read two marks around midnight, a clock that is wrong gives wrong marks, and the server does not check the day it is handed.
- On the Bills page the figure "Overdue" is of the day the list was last asked, and a row's mark of the day the row is drawn. A page left open across midnight can show a mark the figure does not count until it is loaded again.
- Work puts a proposal with a return-by day before every proposal without one, whatever their days. A questionnaire that is new is no work item, so Work shows a return-by day only once a questionnaire is drafted. A line of bills carries the mark when its first bill is overdue, and counts nothing.
- **On Work a line of bills says "First due" with its day and the mark, and does not say whether that day is stored or the default.** The line states the day by the product's one rule, and the Bills page, one press away, says of each bill whether its day is assumed. The founder's session accepted this for this piece on 2026-11-29.
- Today, the board, the queue and the counts of the shell count nothing overdue. A vendor's page lists its bills with no due day. The statement of the vendors' bills by age counts from the invoice day, as it does, and none of the seven files a table is taken away as holds a due day.
- A list that is paged while a due day is recorded can show a bill twice or miss it in that reading, as any change between two pages can.
- The order by due day looks the stored day up for each bill, the board's count carries that look with it, and the questionnaires' order reads a column with no index. None was measured on more than the world's bills and a handful of questionnaires.
- A payload that gains a field after its calls were stored must leave the field out when it is not given. `receive_lender_questionnaire` does, by a list in its own file: a later piece that adds a field there adds it to that list, and nothing but W1-4 reminds it. The schema of what that payload writes out is a bare object.
- How the new parts look is judged from eight photographs, in Chromium only, with the browser's clock set.

## Rollback Plan

Revert the merge commit. The pages, the readings and the queue are then as they were. Both migrations have reverse steps: until they are run backward the four columns and the table stay, with what they hold, and nothing reads them. Run backward, the first drops the four columns with their values and the second the table with its rows, and no other data. A questionnaire taken in with a day or a contact keeps its five other fields. After a revert the command refuses the four as unknown fields, and the demo's new step is gone from the list, so nothing sends them; the questionnaire the step left stays, and reads as one with no day. The stored results and the audit entries of `record_vendor_bill_due_day` stay as entries of a command that is no longer registered, as the audit log shows any name it does not know. The three statements that truncate a bill no longer name the table once it is dropped. No books change in either direction.

## Effort Estimate

About eight days, as one piece. It is two pieces' worth of work under one name, a questionnaire's return-by day with the lender's contact, and a bill's due day, which share one pill, one function and one name on a work item; decision `0058` put them together, and the founder's session keeps them together. The questionnaire's fields, the payload's rule, the readings and their order are a day and a quarter. The table, the command, the rule and the bills' readings are a day and a half. Work, the fixture and the demo's step are a day. The four pages, the by-hand form with its two failures, and their tests are two days. The edits to existing tests, in about forty-five files, are a day. The browser file, the photographs, the sixty-seven deliberate breaks and the two gates are the rest. No paid call. These are estimates, not measurements: the first draft's four to five days did not count the edits to existing tests or the breaks.

## Out of Scope

- Changing a return-by day or a contact once stored, in any way.
- A screen that gives a due day to a bill that is recorded, or changes one. The command takes it, and no page of this piece sends it but the by-hand form.
- Reminders, and any message to a lender or to a vendor.
- Late fees, interest and early-payment discounts.
- A vendor's own terms, and terms by association.
- Ages in days, in any row.
- Counts of what is overdue on Today, on Work and beside a side link, and a kind of work for what is overdue.
- A calendar, and any recurring deadline.
- Board meetings and their dates.
- The preparer's block of a questionnaire, and how and when an answer went out (piece 9).
- A due day in what the invoice agent reads or proposes, and anything else of an agent.
- A due day on a vendor's page, in a board packet, in a statement, or in a file a table is taken away as.
- A column of its own for a due day or a return-by day in a list.
- The lender's address and fax number, the form's type, and whether the loan is a purchase or a refinance.
- `CLAUDE.md`, which is the founder's.

## Related

- The research: `Homeagent staff screens improvements` (the paragraph on piece 6 and the rows **Lender questionnaires**, **Bills**, **Work** and **Today**), and `domain_expectations.md` (the lenders' published form and payment terms), with their sources.
- `docs/specs/m4-6-lender-questionnaire.md` and `m4-6-2-lender-second-reply.md` (what a questionnaire stores, the command, the data sheet, the stand-in, the demo's 53rd step), `docs/specs/m1-3-owner-vendor-ledgers.md` and `m1-6-vendor-payments.md` (a bill, its days, who approves and pays), `docs/specs/u2-bills-and-trial-balance.md` (the Bills page), `docs/specs/m2-2-work-in-view.md` (the board and the queue), `docs/specs/m0-2-actions-audit.md` (commands, keys and what is hashed), `docs/specs/h1-demo-hosting.md` (the demo), `docs/specs/g1-server-tests-side-by-side.md` (the gate's rules for a test), `docs/specs/d1-look-of-the-screens.md` (the look).
- The four pieces on `main` this one builds on: `docs/specs/u4-what-waits-first.md`, `docs/specs/v2-vendor-records.md`, `docs/specs/u5-rows-that-name-the-thing.md` and `docs/specs/b1-the-boards-monthly-list.md`, with their files under `docs/progress/`. The piece built before it, `i2`, a next step in the inbox, and the piece built beside it, `n1`, names and records. Decision log `0058`, which orders the nine pieces.
- The notes beside this spec, `w1-notes.md`: what was done with each finding of the first cold review, `w1-review-1.md`, what is still not verified, and what is the founder's to decide.

## Amended at the merge

Settled by the founder's session on 2026-11-30, when the piece was merged. The text above stands as it was written; where it differs, this stands.

1. **Part 16 and W1-38, the confirmation's width.** Built as part 11 draws it, the confirmation to pay two bills by bank transfer was 1,183px wide in a card of 1,114px. One rule the part does not list stands, `.confirmation-bills td:first-child`: a vendor's mark stands beside the vendor's name while there is room, and under it where there is none. W1-38's "that vendor's mark beside its name" holds where there is room, and the browser file holds the table to its card and the name and the mark each to one line. `.work .day-line`, which lets "First due" and its day break between them, stands too.
2. **Part 11, the fourth figure.** It is not drawn for an answer whose `overdue` is null, which is an answer asked with no day. The page always asks with a day, so the figure stands with "0.00" and "0 bills" where nothing is overdue.
3. **Break 43** is caught by W1-29's page test and by `web/e2e/zz-due.spec.ts`, at where the day's parts stand, and not by the button at 1440px.
4. **Rule 4.** The lines the build changed outside its places are the table "Lines outside rule 4's places" of `docs/progress/w1-when-it-is-due.md`: counts and comments that say "four figures", import lines for new tests, and the exact list of the form's fields, which gains **Due**. No assertion was taken out or made looser, and each stands.
5. **`scripts/check_prod.sh`, a step this spec did not know.** The inbox's next step gave the script a step that took the agents' app back to `0005_close_desk` and forward again on the loaded demo. With this piece's `0007` that step took the questionnaires' four columns back with it, so the demo's 62nd step's values read null afterwards. The founder's session took the step out with this merge (inbox rule 10 of `CLAUDE.md` says why); the readings of the questionnaires stand before where it stood, and nothing of this piece changed.
