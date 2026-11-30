# The invoice inbox, second piece: a next step where the agent stops

An email the invoice agent could not code gets something to press. A person records its bill by hand, on a form that stands beside the email's own text, or sets the email aside with a reason. Either way the email is finished, and one email cannot lead to two bills by this path. Two emails from one sender that name one invoice number say so, each naming the other, until a person says they are different invoices. The bill is recorded by the ledger's own command, `record_vendor_invoice`, as it is. The form starts empty: nothing is stored for such an email that could fill it. Beside the vendor a person chooses, the form shows that vendor's standing as a mark, which warns and blocks nothing. The piece adds two tables, three commands of the agents' app, one migration, one reading for the form, and what the inbox's two readings and its page need. It calls no model and adds no dependency. Of the agent, one function of its runner chooses fewer emails; what the agent is sent and what it proposes are as they were.

Shared conventions: `docs/specs/m4-1-invoice-agent.md`, `docs/specs/m0-2-actions-audit.md`, `docs/specs/m1-3-owner-vendor-ledgers.md`, `docs/specs/m1-6-vendor-payments.md`, `docs/specs/d1-look-of-the-screens.md`, `docs/specs/m2-2-work-in-view.md`, `docs/specs/c1-agents-in-view-and-small-repairs.md`, `docs/specs/u3-one-set-of-words.md`, `docs/specs/u4-what-waits-first.md`, `docs/specs/u5-rows-that-name-the-thing.md` and `docs/specs/v2-vendor-records.md`. Branch: `i2-a-next-step-in-the-inbox`, cut from the commit of `main` that holds this spec. The design rules, the ledger rules, the work rules, the look rules, the vendor record rules, report rule 4, the Bills page rules, the hosting rules and the clean-room rule of `CLAUDE.md` bind this piece. It needs nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own and no API key. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

## For the builder, before anything else

**Which commit the lines are of.** Every `file:line` of this spec is `main`'s at `6b99d30`. The branch is cut from a `main` that holds that commit. A place a later commit has moved is found by what it holds, and its line is given as a help.

**What is built before this piece, and is on `main`.** `u3`, one set of words; `u6`, the money pages; `u4`, what waits comes first; `v2`, the vendors' records; `u5`, rows that name the thing; and `b1`, the board's monthly list. No piece is built beside this one. `b1` and this piece were specified side by side, and this one is the second of the two: every file both change, `web/e2e/zz-look.spec.ts`, `web/e2e/zz-waits-first.spec.ts`, `web/src/words.test.tsx`, `web/src/look.test.tsx`, `web/src/styles.css`, `web/src/styles.test.ts` and the two generated files, already holds `b1`'s lines, and this spec's lines are of the files as they stand with them. Nothing is left to join.

**What is built after this piece.** `w1`, when it is due, and `n1`, names and records. "Where this piece meets the others" says in a line each what they lean on here.

**The counts this spec starts from**, each read on that commit. The fixture runs 49 commands for a company and leaves 51 audit entries. The generated schema holds 47 commands, and the table of phrases 51. The table of states holds 59. The agents' app registers seven commands and its latest migration is `0005_close_desk`. The demo has 61 steps. `web/e2e/` holds fourteen files named `zz-….spec.ts`, and `zz-look.spec.ts` writes sixty-five photographs, `01` to `27` and `30` to `67`, twelve of them on a telephone. The decision logs run to `0064`.

**Where the code differs from this spec, the code wins**, and the builder reports the difference in the progress file. A count that another piece moved is brought to what `main` then holds, plus what this piece adds.

## Context

This is piece 4 of the nine the founder chose on 2026-11-28 (`docs/decision-logs/0058`): "A next step where an agent stops: in the Invoice inbox a person records the bill by hand or sets the email aside; likely duplicates stand as a pair." The first agent's spec left it open on purpose: "An invoice that needs a person, or a rejected one, cannot be entered or corrected on a screen yet. That is a later piece." (`docs/specs/m4-1-invoice-agent.md:209`).

What a person meets today. An email the agent could not code reads "Needs a person", with its reason under its subject in the list and in a sentence in the pane, and the page gives that person nothing to press. No screen records a bill by hand at all: a bill comes into being when a person approves the agent's proposal, or from the made-up company's loaded events. The demo's inbox holds two emails from one sender with one invoice number, one coded and one not. Their rows read apart since `u5`, and nothing says that they may be one invoice.

Who it is for: the manager or the accountant who opens an email the agent handed over, and the person who is about to approve a coding that a second email repeats.

How the work is divided. **The ledger's command records the bill and decides, as it is. A command of the agents' app records what the person did with the email. Code marks possible duplicates from what is stored, by an exact rule, and the mark refuses nothing.** The design comes from what the screen lacks (findings II-1 and II-3 of the walk-through of 2026-11-28 and its notes on review queues, kept outside the repository): when a system stops, the easiest path is to let the person take over; and a person checks faster when the source stands beside the claim. It takes nothing from another product (the clean-room rule).

## Current State

Read on `main` at `6b99d30`. Every line below is of that commit.

**What is built already, and so is not asked of this piece.** One line each.

- An opened email has an address of its own, `/invoices/<email id>`, and the page keeps no open email in its memory (`u4`; `web/src/pages/InvoiceInbox.tsx:433`).
- The pane stands only while the address names an email, begins with the link "Close" and says "No such email." for an id of nothing (`u4`; `InvoiceInbox.tsx:495-515`, `:381-383`).
- The list opens on "Not finished", `status=waiting`, with "All" last, and keeps its choice in the address (`u4`; `InvoiceInbox.tsx:41-66`, `:437-440`).
- Which emails are not finished is made of the conditions of the status's rule and of none of its own, so a change to the rule reaches the list and the count (`u4`; `EMAILS_NOT_FINISHED` and `emails_not_finished`, `server/agents/api.py:78`, `:194-202`).
- The list and the pane stand in two columns, and below 1100px the pane stands before the list (`u4`; `web/src/styles.css:1443-1454`, `:3372-3390`). So this piece adds no rule that lays two cards side by side.
- The list has seven columns, and a reason stands under its subject in `p.row-reason` (`u5`; `InvoiceInbox.tsx:550-607`).
- Every command has a rule for what a call of it names, or a place among those that name nothing, and a test holds the table to the registry (`u5`; `server/audit/things.py:748-802`, `server/work/tests/test_things.py:152-178`).
- The shell shows beside **Invoice inbox** how many emails are not finished, and a page whose command changes what waits invalidates `WAITING_KEY` (`u5`; `server/work/api.py:405-421`, `web/src/shell/waiting.ts:20`, `InvoiceInbox.tsx:190`, `:196`).
- A vendor's standing has one rule and one day handed in, a pill for it in the table of states, and the reader's own day for a page (`v2`; `server/vendors/standing.py`, `standingState` of `web/src/states.ts:314-338`, `today()` of `web/src/today.ts:16-18`).
- A form that is not what a page is for stands behind a button, and a mark a row gains widens nothing (look rules 14 and 15). A form's own button and "Cancel" stand in `div.form-buttons` (`web/src/styles.css:2455-2459`).

**What this piece builds on.**

- **What an email stores.** A row of `inbound_email` holds a source key, the day it was received, the sender as written with any display name, a subject and a body of 1 to 20,000 characters (`server/agents/models.py:73-97`). It holds no association, no vendor, no invoice number and no amount. Both of the agent's tables are append-only: the app role holds `SELECT` and `INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role (`server/agents/migrations/0001_initial.py:55-68`, `:84-86`).
- **What a coding stores.** One row for an email, once (`server/agents/models.py:100-146`): the agent, an outcome, a disposition, the proposal "set exactly when the outcome is `proposed`" and the reason "set exactly when the outcome is `needs_person`" (`:111-114`), the model's name and its tokens. The database holds the pairing (`0001_initial.py:30-36`). So **a coding that needs a person holds a reason and no field the agent read**, and an email that is new has no coding.
- **What a proposal stores.** The command's name, the validated payload, the association the command names, the agent and a status (`server/actions/models.py:92-116`, written at `server/actions/execute.py:335-349`). The invoice agent's proposal of `record_vendor_invoice` holds the seven fields of that command (`server/agents/invoice.py:521-529`), under the key `invoice-agent:<email id>` (`:531`).
- **The rule of an email's status** is `email_status(coding_outcome, proposal_status)` (`server/agents/api.py:163-174`): `new` with no coding, `needs_person`, or the status of its proposal, `proposed` while pending, then `approved` or `rejected`. The same rule as a condition is `emails_with_status` (`:177-191`). The five values are `EmailStatus` (`:68`), and what the list may be asked for is `EmailListStatus`, those five and `waiting` (`:72-74`). The list, the reading of one email and both readings of the runs call the function (`:272`, `:342-345`, `:1210`, `:1520-1522`), and the work items the condition (`server/work/items.py:311-316`).
- **What Work and the shell count.** An invoice email is a work item while its status is `new` or `needs_person` (`_EMAIL_STATUSES`, `server/work/items.py:97`); an email whose proposal waits is the item of that proposal. The queue and the board count them through `_waiting_emails` (`:643-644`, `:677`). The count beside **Invoice inbox** is the emails `emails_not_finished` selects (`server/work/api.py:417`). So an email to decide is counted beside Work as a proposal and beside the inbox as an email.
- **What is written as a reason.** The stand-in writes fragments: "the email is not in the plain form", "no association has the name on the Bill to line", "the sender is not a vendor on file" and two more (`server/agents/model.py:999`, `:1005`, `:1016`, `:1019`, `:1022`). The system writes whole sentences (`server/agents/invoice.py:97-105`, `:157`). A model's own reason is stored as it came (`:170-176`), and a refusal of the action layer as its outcome (`:545`).
- **How the stand-in reads a sender.** `sender_address` gives the address of a sender written `Name <address>` or as the address alone, in lower case (`server/agents/model.py:958-963`). The plain email writes its number on a line that begins `Invoice number: ` (`:950`).
- **What `record_vendor_invoice` asks.** `{association_id, vendor_id, invoice_number, invoice_date, amount_cents, expense_account_id, description}` (`server/ledger/commands/record_vendor_invoice.py:32-39`): a number of 1 to 100 characters (`:26`), a day written YYYY-MM-DD, an amount of 1 to 10^12 integer cents (`server/ledger/types.py:9`) and a description of 1 to 200 characters (`server/actions/registry.py:222`). It names no fund: the fund is the expense account's. A payload is hashed with every field at its default (`server/actions/execute.py:114-115`), so a field added to this command would change the hash of every earlier call. This piece adds none.
- **Who may call it.** `admin`, `manager` and `accountant` (`record_vendor_invoice.py:52`, `server/actions/registry.py:25`). It does not set `agent_may_execute`, so an agent's call is proposed at the level Suggest and would be carried out at Auto; the invoice agent's runner refuses to run at Auto (`server/agents/invoice.py:323-333`).
- **What it refuses.** `execute` works in this order (`server/actions/execute.py:101-139`): a payload that is not valid ends `validation_error` (422); a key that holds a result is answered as a replay, or refused `key_reuse_mismatch` (409) for any other call (`:264-286`); a row the payload names that is not the company's ends `not_found` (404); a role that may not ends `forbidden` (403). The statuses are at `server/actions/api.py:28`, `:48-60`. The handler refuses `wrong_association` for an account of another association, which covers an association with no ledger, `not_expense_account`, and `vendor_inactive` (`record_vendor_invoice.py:72-81`). Posting refuses `no_period` and `period_closed` (`server/ledger/posting.py:61-80`). **The ledger's own rule on a vendor's invoice number** is the unique key `vendor_bill_vendor_invoice_number_uniq` on the company, the vendor and the number, "A vendor uses an invoice number once" (`server/ledger/models.py:391-396`): a repeat fails there, the entry is rolled back with it, and the call ends `duplicate` (`record_vendor_invoice.py:100-112`, `server/actions/execute.py:173-175`). It reads no record of a vendor: `server/vendors/tests/test_does_not_block.py` holds every file under `server/ledger/commands/` to that.
- **What it posts.** One entry of the kind `vendor_invoice`, dated the invoice's day, with the memo "Invoice <number>": a debit of the expense account and a credit of the payable account of that account's fund, for the vendor (`record_vendor_invoice.py:84-99`). The entry records the actor, the command's name and the request (`server/ledger/posting.py:103-116`). The result is `{bill_id, entry_id}` (`record_vendor_invoice.py:42-44`).
- **An idempotency key.** A key is 1 to 200 characters (`server/actions/execute.py:85-86`) and one row of `command_result` for a company (`server/actions/models.py:141-146`). The row is claimed before the handler runs; a second claim waits for the first to commit (`execute.py:306-332`). A call that took effect keeps its result under the key, and every other outcome frees the key (`:395-401`).
- **How a proposal is approved.** `approve_proposal` locks the proposal, refuses a person whose role the stored command does not allow, validates the stored payload again, runs the stored command's handler as the approver, writes a second audit entry for the stored command, and marks the proposal approved (`server/actions/commands/approve_proposal.py:91-138`). A refusal carries the stored command's own code and leaves the proposal pending. Only a staff member decides (`:46-51`).
- **How a command is kept from an agent.** Two ways. A name in `CONTROL_COMMANDS` is never called by an agent, at any level, and no proposal is made (`server/actions/registry.py:27-42`, `server/actions/execute.py:294-296`). A command that sets `agent_may_execute` to false is proposed by an agent and never carried out for one: a stored `auto` is read as `suggest` (`registry.py:76-81`, `execute.py:144-148`), and `set_autonomy_level` refuses `auto` for it as not valid, with the detail `payload: level_not_allowed` (`server/actions/commands/set_autonomy_level.py:58-69`). `finalize_lender_questionnaire`, `record_document` and the three commands of the vendors' records are held the second way (`server/agents/commands/finalize_lender_questionnaire.py:134-136`, `server/documents/commands/record_document.py:121`).
- **What the inbox's readings send.** A list item holds `id`, `received_date`, `from_address`, `subject`, `status`, and what the agent found: `association`, `vendor`, `amount_cents`, each from the payload of the proposal the coding names, and `reason`, the coding's own (`server/agents/api.py:101-115`). The list reads the page's codings, their proposals, and the associations and the vendors those name, each with one statement (`:228-253`), and a test holds that the associations and the vendors are each read once (`server/agents/tests/test_api.py:656-658`). The reading of one email holds the first five, the body and the coding, with the proposal's payload turned into names (`:153-160`, `:289-314`, `:317-356`).
- **What the page draws** (`web/src/pages/InvoiceInbox.tsx`). The choices of **Status** are "Not finished", the states of `web/src/states.ts` in that table's order, and "All" (`:41-56`, `:470-489`). A row holds the day, the sender, the subject as the link `a.row-link` with the reason under it, the three cells of what the agent found, and the pill (`:565-605`). The pane shows the email's head, its body as text, and under "Coding" one of three things: "Not coded yet.", the sentence "Needs a person:" with the reason, or the proposal's fields (`:395-416`). **Approve** and **Reject** are drawn for a pending proposal and one of three roles (`:71`, `:387-391`, `:417-425`), and each refusal is worded by a table of four codes (`:80-85`, `:95-103`). After a decision that was carried out, or whose answer never came, the page asks the email and the list again and then invalidates `WAITING_KEY` (`:184-196`). No page sends `record_vendor_invoice`.
- **How a vendor's standing reaches a page.** The bills' list takes `on`, a day written YYYY-MM-DD, and gives each bill's vendor `standing`, `{state, soon_days}`, or null with no day (`server/ledger/api.py:409-412`, `:425-449`, `:643-649`). The facts of a set of vendors are read with one statement by `standing_facts` (`server/vendors/standing.py:212-221`), and `standing_out` words them for a day (`server/ledger/api.py:434-442`). The Bills page asks with `today()` and draws the pill `standingState` gives after the vendor's name, and nothing for a vendor in good standing (`web/src/pages/Bills.tsx:52-63`, `:1123-1125`). A page test puts a fixed day in the place of today by replacing `readersDay` (`web/src/pages/Bills.test.tsx:14-18`).
- **The words.** An email's five states stand in `EMAIL` of `web/src/states.ts:53-59`, and a run of the invoice agent takes its state from the same table (`:292-306`). Every command has two phrases in `web/src/commands.ts:46-218`, held to the generated schema by `web/src/commands.test.ts`. A thing of the kind `email` is worded by its subject, and its target `invoices` is the address `/invoices/<email id>` (`web/src/things.tsx:44-49`, `:120-121`).
- **What a call of the inbox's two commands names.** `receive_invoice_email` names the email its result made, and `log_invoice_coding` the email its payload names, each by its subject, with the target `invoices` (`server/audit/things.py:616-635`, `:769-770`). The emails a page of calls names are read with one statement (`:339-343`).
- **A run of the invoice agent** is one coding. Its outcome is the email's status (`server/agents/api.py:1210`, `:1520-1522`), one of the values of `RunOutcome` (`:911-919`), and its steps end with `code_invoice` and the reason for a coding that needs a person (`:1287-1348`). The list's `detail` is the last step that holds a result, worked out from rows the list has read (`run_detail`, `:1457-1482`), and the staff members' emails of a page are read with one statement (`:1189-1202`). The page words a task and a result in `TASKS` and `resultText` (`web/src/pages/AgentRuns.tsx:55-72`, `:140-209`).
- **The runner** takes up the emails that have no coding (`uncoded_email_ids`, `server/agents/invoice.py:551-562`, called at `server/agents/management/commands/code_invoice_emails.py:52`), and passes over an email that has one (`invoice.py:415-416`).
- **The demo's emails.** `manage.py seed_invoice_inbox` takes in three emails dated 2025-03-10 and codes them with the stand-in (`server/agents/management/commands/seed_invoice_inbox.py:52-91`). `demo:1` comes from the world's first vendor in key order, Gonzalez, King and Dodson, at `vendor-001@example.com`, is billed to Taylor Homeowners Association and names `DEMO-0001`: it becomes a proposal. `demo:2` has the same sender, the same subject and the same number, with Bill to "Property Manager": it needs a person. `demo:3` comes from a sender in no vendor's record and names `DEMO-0003`: it needs a person. The command exits 1 unless the three codings came to that (`:31`, `:134-138`).
- **`make check` and the inbox.** `scripts/check_invoice_inbox.sh` builds the golden file and runs that seed (`:20-21`; `Makefile:49`). `web/e2e/invoice-inbox.spec.ts` then approves the proposal of `demo:1` as a manager and finds the bill on the Bills page. So when the files named `zz-…` run, the inbox holds one email that is approved and two that need a person, the count beside **Invoice inbox** is 2, and Taylor has one bill to approve, `DEMO-0001` for 1,250.00. The newest of the three is `demo:3`, so it is the list's first row. The browser files run one after another, in the order of their names (`web/playwright.config.ts:7-15`). The close desk's own file runs afterwards from a folder of its own, and a test holds the last four lines of `make check` and the two runs of the browser (`Makefile:54-57`; `web/src/closeDeskFiles.test.ts:52`, `:72-80`).
- **The hosted demo** holds the proposal of `demo:1` waiting and the two others needing a person. `DEMO_STEPS` runs the seed as its tenth step (`server/world/demo.py:210`), and has 61 steps.
- **The latest migration of the agents' app** is `server/agents/migrations/0005_close_desk.py`. The ledger's is `0007_year_end` and the accounts' `0002_staff_emails_taken`.
- **The fixture.** `build_company` runs 49 commands for each of two companies, the last three of them the vendors' records (`server/conftest.py:742-775`). Each company holds one email, whose coding needs a person (`:517-551`), and one vendor, `<prefix> Landscaping`. The fence's test holds every fenced table to its rows of the fixture, `command_result` to 49 and `audit_entry` to 51 (`server/tenancy/tests/test_fence.py:63-64`, `:106-109`), and its list to every table that has a `company_id` (`:443`).
- **Three tests truncate a table as the owner, together with every table that references it**, to reach a trigger: PostgreSQL refuses a table that another references before it asks any trigger. One names `inbound_email` with `invoice_coding` (`server/agents/tests/test_tables.py:196-213`). Two of the ledger name `vendor_bill` with `vendor_bill_approval` and `vendor_payment`: the documents' test in two statements (`server/ledger/tests/test_document_tables.py:273-280`), and the journal's test in one, a statement of ten tables (`server/ledger/tests/test_database_rules.py:342-351`), which is the test of ledger rule 4. Each of the four statements is held to a `ProgrammingError` that says "is append-only". Every other truncate of the server's tests that names `vendor_bill` or `inbound_email` ends with `CASCADE`, is the app role's, or is held to any error of the database (`test_database_rules.py:372-390`, `test_document_tables.py:99-100`, `:296-301`, `server/ledger/tests/test_vendor_payment_tables.py:201`, `test_tables.py:105-111`, `:199`, `:209-213`), and passes as it is. No table outside the ledger references `vendor_bill` today.
- **Tests that list things one by one** hold the fenced tables and their references, the agents' seven commands with their roles (`server/agents/tests/test_commands.py:30-41`, `:52-69`, `:93-101`), the rows of every table after a world is loaded (`server/world/tests/loading.py:115-186`), an entry of every command with what it names (`server/work/tests/test_things.py`, `test_an_entry_of_every_command_names_what_the_table_states`), the table of states with its count of 59 (`web/src/states.test.ts:61-67`, `:209`), the table of phrases with its counts of 47 and 51 (`web/src/commands.test.ts:104-264`, `:276`, `:312`, `:340`, `:371-373`), the choices of the Audit log's filter (`web/src/pages/AuditLog.test.tsx:103-155`, `:276`), the statuses of an email in the generated schema, in their order (`web/src/work.test.ts:210-218`, `:227-237`), and the whole text of the inbox (`web/src/look.test.tsx:765-890`).

## Proposed Change

### 1. What an opened email offers

The page offers by the email's status and by the person's role. For this piece's three commands and for the ledger's, the server decides: each checks for itself. `approve_proposal` is the action layer's, is not changed, and checks nothing of what a person did with an email (Known limits).

| The email | What an admin, a manager or an accountant is offered |
|---|---|
| 1. New, or Needs a person, with no bill recorded from it by hand | **Record the bill by hand** and **Set aside** |
| 2. To decide, with no bill recorded from it by hand | **Approve** and **Reject**, as today |
| 3. Of any status, where a bill was recorded from it by hand and the email does not name it yet: it holds an `unlinked_bill` and no handling | **Finish this email**; and **Reject** as well where its proposal waits. Never **Approve**, the form or **Set aside** |
| 4. Recorded by hand or Set aside, where the agent's proposal still waits | **Reject**, and no **Approve** |
| 5. Every other email: Approved, Rejected, Recorded by hand or Set aside | nothing: the email is finished |

Row 3 comes before every row under it. **Finish this email** stands wherever an email holds an `unlinked_bill` and no handling, whatever its status: new, needing a person, to decide, approved or rejected. So a bill a person recorded can always be named by its email, also after the email's proposal was rejected or approved, and no state is left with a bill and no button. `mark_email_recorded` asks nothing of the email's status (part 6). **Approve** is offered only on an email that is To decide and from which no bill was recorded by hand.

Rows 3 and 4 with a proposal are rare. The runner does not take up an email from which a bill is recorded (part 5). They come where a person and the agent worked on one email while a form or a page stood open: a form that was drawn while the email was new still records its bill after the agent coded the email. Known limits say both orders and what a person then sees.

A read-only person is offered nothing, as today. The mark of a possible duplicate stands on an email of any status, for every reader.

### 2. Record the bill by hand

**Two commands, in two requests.** The page sends the ledger's own command and then a command of the agents' app:

1. `record_vendor_invoice`, with the form's seven fields as its payload, as the signed-in person, through `POST /api/commands/record_vendor_invoice` like any command. Nothing of it is changed: its payload, its roles, its checks, its entry and its audit entry are those of today. It gains no field.
2. `mark_email_recorded {email_id}`, which records that a person recorded this email's bill by hand, and which bill.

**The key.** The first request goes out under a key made from the email's own id, `invoice-inbox:bill:<email id>`, and under no other. `bill_key(email_id)` of a new module `server/agents/handling.py` is the one place that makes it. The reading of one email sends it as `bill_key`, and the page sends what it was given: the page makes no key for this command.

**One email, one bill.** By the action layer's own rule of a key ("Current State"):

- A call that is carried out keeps its result under the email's key for good. The same call again, by the same person with the same payload, is answered with the stored result and records nothing.
- Any other call under that key, another payload or another person, is refused `key_reuse_mismatch`. The key is looked at before the references and the role, so that holds for a read-only person's call too.
- A call that was refused frees the key, so a person corrects the form and sends again.
- Two calls at the same moment take turns at the key: the second waits for the first, and is then a replay or a refusal.

So at most one call of `record_vendor_invoice` is ever carried out under one email's key. `mark_email_recorded` takes no bill from the page: it names the bill that stands under the email's key, and refuses when none does. The database holds one row of what a person did to an email, and one email to a bill.

**The bill under an email's key has one reading**, `bills_under_keys(email_ids)` of `server/agents/handling.py`. For each of those emails it gives the id of the bill that the stored result under `bill_key(email_id)` names, where that row of `command_result` holds the command `record_vendor_invoice`, the outcome `executed` and a staff member as its actor, and nothing for every other email. A call an agent proposed under that key, one the system actor carried out, and a call of another command are no bill recorded by hand. It asks the database once, whatever the number of emails, and writes nothing: it reads the action layer's stored results, as the Audit log's reading does. It gives ids: a caller that sends the bill, or needs its association, reads the bill's row by that id. Five places ask it, and none reads a stored result for itself:

- the handler of `mark_email_recorded`, which names that bill;
- that command's `association_of`, which `execute` asks before the handler (`server/actions/execute.py:125`);
- `mark_email_set_aside`, to refuse an email from which a bill was recorded;
- the reading of one email, for `unlinked_bill`;
- the runner's `uncoded_email_ids`, to pass over such an email (part 5).

**What holds when the second part fails.** The two requests are two transactions, so the first can stand without the second.

- The bill is in the books, once, and is right by itself: it is the ledger's own command, carried out whole.
- The email reads as it read, "Needs a person" or "New", and Work and the count beside **Invoice inbox** still count it: a person must still act.
- The email's reading says that a bill stands under its key and that the email does not name it (`unlinked_bill`, part 7). The page shows that bill and one button, **Finish this email**, which sends the second command alone. The form and **Set aside** are not offered, and `mark_email_set_aside` refuses.
- No second bill can come of the email by this path: its key is taken.
- The agent is not asked to code it: the runner passes over an email with a bill under its key (part 5). Where the agent coded it all the same, while the person's form stood open, the page offers no **Approve** for its proposal (part 1).
- Any of the three roles can finish it, on any later day, whatever the email's status has become by then. The second command needs nothing the first person's page held.

**What holds when the first part fails.** Nothing is recorded, the key is free, and the form stays as the person filled it, with the refusal in words (part 8).

**Why not one request.** Two other ways were weighed and not taken (the founder's session, 2026-11-29). One command that runs the ledger's handler inside itself, as `approve_proposal` runs a stored command, would be one transaction; it would be a second place that runs a command outside `execute` and writes that command's audit entry, and the ledger's command would no longer be called as it is. One new endpoint that calls `execute` twice would be the first endpoint beside `/api/commands/` that writes, and a refusal of its second half would have to roll the first back with its audit entry. Two requests keep the action layer as it is, at the cost of the state above, which the page shows and one press ends.

### 3. Set the email aside

`mark_email_set_aside {email_id, reason, note}` finishes an email with nothing recorded in the books. The reason is one of four:

| Stored | The page says |
|---|---|
| `not_invoice` | Not an invoice |
| `duplicate` | A duplicate |
| `wrong_company` | Sent to the wrong company |
| `other` | Other, with a few words: `note`, 1 to 200 characters |

A note is given exactly when the reason is `other`. The command refuses an email that does not wait (`not_waiting`: its status is not `new` and not `needs_person`), an email a person has finished (`already_finished`), and an email under whose key a bill stands (`bill_recorded`). It posts nothing and reads no ledger table but through `bills_under_keys`. Only a person does this (part 6).

**Whether the email waits** is asked of one function of `server/agents/handling.py`, `waits_for_a_person`, which reads the email's coding, that coding's proposal and the email's handling itself. The one rule of a status stands in `server/agents/api.py`, which no command module imports today (its importers are `server/homeagent/api.py:12`, `server/work/api.py:37`, `server/work/items.py:56` and `server/packets/api.py:23`), and this command does not either: no command module is made to depend on an API module. So the function is held to the rule by a test, as the runner's choice is: for an email in each of the seven states it says "waits" exactly where `email_status` says `new` or `needs_person` (I2-6).

### 4. Possible duplicates stand together

**The rule** is in one new module, `server/agents/duplicates.py`, and in no other place. It is a rule of code, and it is exact. It reads two things that are stored of an email, the sender as written and the body, and nothing a model said: no coding, no proposal and no payload. It reads no subject, no day and no amount. This is the one place of the product, beside the stand-in, where code reads an email's text for anything but to store it, send it and show it.

- **The sender** is `sender_address` of `server/agents/model.py:958`, which is imported and not changed: the address between the last angle brackets, or the whole text, trimmed and in lower case. A display name plays no part.
- **The invoice number an email names** is read from its body: the first line that begins `Invoice number:`, in those letters, and what follows the colon with the white space at its two ends removed. A body with no such line, or with nothing after the colon, names no number.
- **Two emails of a company are a pair** when both name a number, the two numbers are equal character for character, and the two senders are equal. An email that names no number is in no pair.
- **A pair a person called different** is no pair: a row of `different_invoices` (part 6) takes it out, for good.

An email can be in more than one pair, and names each of the others. The page calls the other email of a pair a possible duplicate. The rule finds that two things are equal; it does not say that the two emails are one invoice, and no word of the page says so.

**What the mark does.** It warns and links, and refuses nothing: an approval, a hand-recorded bill and a setting aside go through with the mark standing. The ledger's command never reads the rule, and the ledger's own key on a vendor's invoice number stays the only thing that refuses a second bill, as it does today.

**One command asks the rule**, `mark_emails_different`: it asks whether its two emails are a pair, to refuse two that the rule does not mark. No other command reads it. What the rule reads of an email is stored nowhere else and sent on to nothing: its answer is a yes or a no for that command, and the marks of the two readings.

**Where it shows.** In the list, in the subject's cell of each of the two, under the subject and under the reason where the row has one, and in the opened email, under its head. The mark is the words "Possible duplicate" and a sentence that says what matched: "Same sender and same invoice number as" and the other email, by its subject, as a link, with its day and its state after it (part 8). Where the other email led to a bill, the opened email names that bill: the vendor, the number, the amount and the association. The form that records a bill by hand shows the same mark under its heading. The mark is a block of its own under what the cell holds, so the list is no wider for it (look rule 15).

**Whether an email led to a bill** has one function, `bill_of_email` of `server/agents/handling.py`: the bill its `email_handling` names; or, for an email whose proposal was approved, the bill of the vendor and the number of that proposal's payload, which the ledger's key makes one bill; or none. A test holds the second to the bill the approval's own result names.

**"These are different invoices."** `mark_emails_different {email_id, other_email_id}` records that a person said so. It refuses two ids that are one (`validation_error`), a pair already recorded (`already_different`) and two emails the rule does not give as a pair (`not_a_pair`). After it neither email names the other, in the list or opened, on any later day. A third email that names the same number is still a pair with each of the two. It cannot be undone, so the page asks before it sends: the command goes out on a second press (part 8).

**How the readings find the pairs.** For the emails of a page, the rule is applied in code. The database first gives the candidates with one statement, the company's emails whose sender holds one of the page's addresses and whose body holds one of the page's numbers: a wider set, which can never leave a pair out. The one rule then judges each candidate. One more statement reads the pairs that were called different. Part 7 gives every statement of the list.

**What the made-up company shows.** `demo:1` and `demo:2` come from `vendor-001@example.com` and both hold the line "Invoice number: DEMO-0001". After this piece each is marked "Possible duplicate" and names the other. `demo:3` names `DEMO-0003` from another sender and has no mark. On the hosted demo `demo:1` is "To decide" with **Approve** beside the mark, and `demo:2` needs a person and offers the two new buttons. In the world `make check` leaves when the files named `zz-…` run, `demo:1` is approved and led to the bill `DEMO-0001` of 1,250.00 for Taylor Homeowners Association, and the opened `demo:2` names that bill.

### 5. The status, the words and what waits

**The one rule.** `email_status(handling, coding_outcome, proposal_status)` of `server/agents/api.py`: what a person did with the email, where a person finished it, and otherwise what it gives today. `handling` is the kind of the email's row of `email_handling`, or none. So a questionnaire's rule and an email's read alike: what a person finished comes first. `emails_with_status` gives the same as a condition: the two new statuses select by the kind of the handling, and each of the five older ones also asks that the email has none. `EmailStatus` holds seven values, the two new ones after `rejected`: `recorded_by_hand` and then `set_aside`. `EmailListStatus` holds those seven in that order and then `waiting`. A test of the screens holds the generated schema to that order (`web/src/work.test.ts:210-218`, `:227-237`).

| Stored | Reads | Colour | Why |
|---|---|---|---|
| `new`, `proposed`, `needs_person`, `approved`, `rejected` | as today | as today | |
| `recorded_by_hand` | **Recorded by hand** | green | done: the bill is in the books |
| `set_aside` | **Set aside** | grey | nothing to do: a person decided, and nothing went wrong |

No new state is amber. An email with a bill recorded and not yet named stays "Needs a person" or "New": a person must still finish it. The two rows are added to `EMAIL` of `web/src/states.ts`, after `rejected`, and the choices of **Status** follow that table, so the filter gains two choices that send the stored values: nine choices, "Not finished" first and "All" last.

**What waits follows with no line changed.** `EMAILS_NOT_FINISHED`, `emails_not_finished`, `server/work/items.py` and `server/work/api.py` are not changed. Each is made of the conditions of `emails_with_status`, and each of those now asks that no person finished the email. So an email a person recorded by hand or set aside is no row under "Not finished", no item of the queue or the board, and is counted beside neither **Work** nor **Invoice inbox**. An email with a bill recorded and not yet named is still all three.

**The three commands' phrases**, added to `web/src/commands.ts` in the place the order of names gives them, after `make_board_packet`:

| Name | Proposed | Done |
|---|---|---|
| `mark_email_recorded` | Mark an invoice email as recorded by hand | Marked an invoice email as recorded by hand |
| `mark_email_set_aside` | Mark an invoice email as set aside | Marked an invoice email as set aside |
| `mark_emails_different` | Mark two invoice emails as different invoices | Marked two invoice emails as different invoices |

"Set an email aside" was not taken: its two forms would read alike, and the table's test asks that they differ. The bill itself reads "Recorded a bill" in the Audit log, by the person, as every bill does. The table then holds 54 commands, 50 of them registered.

**What each command names** (`server/audit/things.py`). Each of the three names an email, by the rule `log_invoice_coding` has today: the kind `email`, the subject of the email of the payload's `email_id`, read inside the fence, and the target `invoices` with that email's id. The page words it by the subject, or "(no subject)", and the target leads to `/invoices/<email id>`, where the email is opened with what a person did. `mark_emails_different` names the email of `email_id`, the one that was open when the person pressed; the other's id stands in the entry's payload. The three are added to `RULES`; the one function may serve all four commands, as `_a_vendor` serves four. `NO_THING` gains nothing, and no table is read that is not read today. So an entry of the Audit log reads "Marked an invoice email as set aside" and, under **What**, the email's subject as a link.

**The runner passes over an email a person finished, and one whose bill a person recorded.** `uncoded_email_ids` of `server/agents/invoice.py` gives the emails that have no coding, that no person has finished, and under whose key no bill stands, which it asks of `bills_under_keys`. Without the first, `code_invoice_emails` would spend a model call on an email a person set aside, and could propose a bill for it. Without the second, an email whose bill was recorded and whose second request failed would be coded at the next run, and approving that coding would record a second bill of the email wherever the agent's vendor or number is not what the person typed. The function writes the condition of the status itself and does not import `server/agents/api.py`, which imports the runner's module through `server/agents/report.py:47`. It imports `server/agents/handling.py`, which imports neither of the two. The limit counts what is left: the function takes the emails with no coding and no handling, oldest first, drops those with a bill under their key, and cuts at the limit then. A test holds its choice to the emails the one rule calls `new`, less those with a bill under their key (I2-12). Nothing else of that module changes.

**What "the agent does not change" means here.** Its fixed text, its golden file, its eval, its measured sets and what it proposes for an email nobody has finished are as they were. One function of its runner chooses fewer emails, and the docstring and the `help` of `code_invoice_emails` say which. `code_emails`, `build_request`, the checks on an answer, the stand-in, the model client, the grading, the spend guard and the records under `docs/evals/` are not touched, and no set is run. Two tests hold it. I2-39 holds what the agent is sent: a run of the eval over a set in the golden file's form sends the same requests, byte for byte, and ends in the same codings and the same proposals, in a company where a person has finished other emails as in one where nobody has. The eval hands the runner its own emails and never asks `uncoded_email_ids`, whose one caller is `code_invoice_emails`; I2-12 holds that choice.

### 6. Tables, commands and the migration

**Nothing stored is changed or deleted.** What a person did with an email is a new row. No column is added to a table that exists, and no row of `inbound_email`, `invoice_coding`, `proposal` or a ledger table is touched but by the ledger's own command.

**`email_handling`** (`EmailHandling`): what a person did with one email.

| Column | Type | Rule |
|---|---|---|
| `email_id` | uuid | same-company reference to `inbound_email`; unique for a company, so an email is finished once |
| `kind` | text | `recorded_by_hand` or `set_aside` |
| `bill_id` | uuid, null | same-company reference to `vendor_bill`; set exactly when the kind is `recorded_by_hand`; unique for a company, so a bill is named by one email |
| `reason` | text, null | set exactly when the kind is `set_aside`: `not_invoice`, `duplicate`, `wrong_company` or `other` |
| `note` | text, null | set exactly when the reason is `other`: 1 to 200 characters |
| `staff_user_id` | uuid | same-company reference to `staff_user`, never null: the person |

**`different_invoices`** (`DifferentInvoices`): a person said that two emails are different invoices.

| Column | Type | Rule |
|---|---|---|
| `first_email_id`, `second_email_id` | uuid | same-company references to `inbound_email`; the first is the smaller id, as the database compares ids, so a pair has one form; the pair is unique for a company |
| `staff_user_id` | uuid | same-company reference to `staff_user`, never null |

Both have the base columns `id`, `created_at` and `company_id`, the key `UNIQUE (company_id, id)`, and the fence of every other table, forced. Both are append-only as the agent's tables are: the app role holds `SELECT` and `INSERT`, and the triggers of `agents_append_only()` refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role. The reference to a bill is `on_delete=DO_NOTHING`, for the reason the ledger gives on an approval's bill (`server/ledger/models.py:462-465`); the others are `PROTECT`.

**The three commands**, in `server/agents/commands/`, registered with the app's others, which are then ten. None moves money.

| Command | Payload | Result | Refuses |
|---|---|---|---|
| `mark_email_recorded` | `{email_id}` | `{handling_id, bill_id}` | `already_finished`; `no_bill` |
| `mark_email_set_aside` | `{email_id, reason, note}` | `{handling_id}` | `already_finished`; `not_waiting`; `bill_recorded`; `validation_error` for a note that does not go with its reason |
| `mark_emails_different` | `{email_id, other_email_id}` | `{different_invoices_id}` | `validation_error` for one id twice; `already_different`; `not_a_pair` |

Each names its emails among its references, so an id of another company or of nothing ends `not_found`. `mark_email_recorded` gives the audit entry the association of the bill it names, read from the row as `approve_vendor_bill` reads its bill's (`server/ledger/commands/approve_vendor_bill.py:35-40`, `:66-67`), and none where no bill stands under the key; the other two concern no association. `mark_email_recorded` asks nothing of the email's status: it is carried out for an email that is new, needs a person, is to decide, approved or rejected, so long as a bill stands under its key and no person has finished it. Two calls for one email that overlap are stopped by the unique key, and the second ends `duplicate`. None reads a record of a vendor.

**Who may call them: a person only.**

- The staff roles are `admin`, `manager` and `accountant`, the roles that may record an invoice. `read_only` ends `denied_permission`.
- Each handler takes its person from the caller and raises `CommandDenied` for a caller that is no staff member. So the system actor ends `denied_permission`, and the row's `staff_user_id` is always a person's.
- **An agent never carries one out, whatever level is set.** Each sets `agent_may_execute` to false, the registry's way of saying that only a person decides (`server/actions/registry.py:76-81`). An agent's call at the level Suggest, the level with no row, would be stored as a proposal; at Off it ends `blocked_off`; `auto` cannot be set for these commands, and a stored `auto` is read as `suggest`. A proposal of one is carried out only when a person approves it, as that person. No runner of the product calls them, so no such proposal exists.
- `server/actions/registry.py` is not changed, and neither is a test of `server/actions/`. The other way, three names more in `CONTROL_COMMANDS`, would stop even a proposal. It was weighed and not taken (the founder's session, 2026-11-29): it changes the founder's file and two of its tests, and a later piece in which an agent proposes to set an email aside would have to take a name out again.

**The migration**, `server/agents/migrations/0006_inbox_next_step.py`, numbered after the latest of the agents' app, `0005_close_desk`. No piece that is built or being built adds a migration to this app. If one is on `main` first all the same, this one depends on that one and takes the next number. A migration that is on `main` is never changed.

```python
# Written by hand for docs/specs/i2-a-next-step-in-the-inbox.md. It is
# numbered after the close desk's migration, 0005, and depends on it.

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

INBOX_TABLES = ("email_handling", "different_invoices")

# Checks Django's constraint classes do not express plainly. A handling
# names a bill exactly when a bill was recorded by hand, carries a reason
# exactly when the email was set aside, and a note exactly when that reason
# is `other`. Each side that could be null says so in so many words: a
# comparison with a null is null, and a check that comes out null passes.
# A pair is stored with its smaller id first, so that it has one form.
CHECKS_SQL = """
ALTER TABLE email_handling ADD CONSTRAINT email_handling_bill_of_kind_check
  CHECK ((kind = 'recorded_by_hand') = (bill_id IS NOT NULL));
ALTER TABLE email_handling ADD CONSTRAINT email_handling_reason_of_kind_check
  CHECK ((kind = 'set_aside') = (reason IS NOT NULL));
ALTER TABLE email_handling ADD CONSTRAINT email_handling_note_check
  CHECK ((reason IS NOT NULL AND reason = 'other') = (note IS NOT NULL)
    AND (note IS NULL OR char_length(note) BETWEEN 1 AND 200));
ALTER TABLE different_invoices ADD CONSTRAINT different_invoices_order_check
  CHECK (first_email_id < second_email_id);
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE different_invoices DROP CONSTRAINT different_invoices_order_check;
ALTER TABLE email_handling DROP CONSTRAINT email_handling_note_check;
ALTER TABLE email_handling DROP CONSTRAINT email_handling_reason_of_kind_check;
ALTER TABLE email_handling DROP CONSTRAINT email_handling_bill_of_kind_check;
"""

# Both tables are append-only: what a person did with an email stays as it
# was recorded. The triggers call the function the app's first migration
# made, and raise for every role, the owner role included.
APPEND_ONLY_SQL = "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION agents_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION agents_append_only();
"""
    for table in INBOX_TABLES
)
APPEND_ONLY_REVERSE_SQL = "".join(
    f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
    for table in reversed(INBOX_TABLES)
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on both.
GRANTS_SQL = """
REVOKE UPDATE, DELETE, TRUNCATE ON email_handling, different_invoices
  FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = """
GRANT UPDATE, DELETE ON email_handling, different_invoices TO homeagent_app;
"""


def _base() -> list[tuple[str, Any]]:
    """The four columns both tables have. Each call makes fields of its own."""
    return [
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
        (
            "company",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, to="accounts.company"
            ),
        ),
        (
            "staff_user",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, to="accounts.staffuser"
            ),
        ),
    ]


def _email(related_name: str | None = None) -> Any:
    """A reference to an email. The two of a pair name no way back."""
    named = {} if related_name is None else {"related_name": related_name}
    return models.ForeignKey(
        on_delete=django.db.models.deletion.PROTECT, to="agents.inboundemail", **named
    )


class Migration(migrations.Migration):
    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("agents", "0005_close_desk"),
        ("ledger", "0007_year_end"),
    )

    operations = (
        migrations.CreateModel(
            name="EmailHandling",
            fields=[
                *_base(),
                ("email", _email()),
                ("kind", models.TextField()),
                (
                    "bill",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        to="ledger.vendorbill",
                    ),
                ),
                ("reason", models.TextField(null=True)),
                ("note", models.TextField(null=True)),
            ],
            options={
                "db_table": "email_handling",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "email"), name="email_handling_email_uniq"
                    ),
                    models.UniqueConstraint(
                        fields=("company", "bill"), name="email_handling_bill_uniq"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("kind__in", ["recorded_by_hand", "set_aside"])
                        ),
                        name="email_handling_kind_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("reason__isnull", True),
                            (
                                "reason__in",
                                ["not_invoice", "duplicate", "wrong_company", "other"],
                            ),
                            _connector="OR",
                        ),
                        name="email_handling_reason_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="DifferentInvoices",
            fields=[
                *_base(),
                ("first_email", _email("+")),
                ("second_email", _email("+")),
            ],
            options={
                "db_table": "different_invoices",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "first_email", "second_email"),
                        name="different_invoices_pair_uniq",
                    ),
                ],
            },
        ),
        *(op for table in INBOX_TABLES for op in company_unique(table)),
        *same_company_fk("email_handling", "email_id", "inbound_email"),
        *same_company_fk("email_handling", "bill_id", "vendor_bill"),
        *same_company_fk("email_handling", "staff_user_id", "staff_user"),
        *same_company_fk("different_invoices", "first_email_id", "inbound_email"),
        *same_company_fk("different_invoices", "second_email_id", "inbound_email"),
        *same_company_fk("different_invoices", "staff_user_id", "staff_user"),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in INBOX_TABLES for op in enable_rls(table)),
    )
```

The order of a model's fields is Django's to settle: the build runs `makemigrations --check`, which must find nothing to add, and applies the migration, reverses it to `0005` and applies it again on a test database built from nothing. Each of the three parents has the key the references point at: `inbound_email` (`server/agents/migrations/0001_initial.py:246`), `vendor_bill` (`server/ledger/migrations/0002_owner_vendor.py:10-15`, `:442`) and `staff_user` (`server/accounts/migrations/0001_initial.py:112`). A unique key leaves two rows with no bill apart, and a reference with no bill is not checked, as a coding's reference to a proposal is not. The migration adds two empty tables and changes no row and no table that exists.

**What the references do to three tests that truncate.** PostgreSQL refuses to truncate a table that another table references, before it asks any trigger, unless the statement names that other table too. Three existing tests reach a trigger by naming every table that references the one they truncate ("Current State"). Once `email_handling` and `different_invoices` reference `inbound_email`, and `email_handling` references `vendor_bill`, four of their statements are refused for the reference and no longer reach the trigger: one of the agents' own test, two of the documents' test of the ledger and one of the journal's. Each gains the new table's name, and holds what it held: the owner cannot truncate an email, a bill or the journal, together with everything that references it, and the error is the same trigger's. Rule 4 names the four statements, in `server/agents/tests/test_tables.py`, `server/ledger/tests/test_document_tables.py` and `server/ledger/tests/test_database_rules.py`. The last two are files of the ledger's tests, and the only such files this piece changes: the founder's session allows the three statements by this spec. The journal's is the test of ledger rule 4, that a posted entry is never edited or deleted. It is not weakened: its statement names one table more, its loop and its assertion are as they are, and the rule is tested as much as before. The reference to the bill stays. The way that leaves those files alone, a handling that names no bill and finds it through the stored result alone, was weighed and not taken: the database would then not hold which bill an email led to.

**Fixture.** `build_company` of `server/conftest.py` gains three commands as the admin, as its last, after the vendors' records, so that both tables hold a row for both test companies:

1. `receive_invoice_email`: a second email, under the source key `<prefix>:fixture:2`, received 2025-03-02, from the first one's sender, with the subject `Second notice: Invoice <prefix>-0002` and the first one's body. By the rule the two are a pair.
2. `mark_emails_different` for the two.
3. `mark_email_set_aside` for the second, with the reason `wrong_company`.

So the first email reads as it read, needs a person and has no mark, and the second is finished. `CompanyData` gains `set_aside_email_id`. Each company then holds two emails, one handling and one pair, and the fixture runs 52 commands that leave 54 audit entries, where it has 49 and 51. The second email is newer than the first, so it stands before it in the list. It reaches six existing test files, and rule 4 lists each edit by line: `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py`, `server/agents/tests/test_commands.py`, `server/agents/tests/test_tables.py`, `server/agents/tests/test_api.py` and `server/work/tests/test_one_rule.py`. The runner's tests are not among them: the second email has no coding and is finished, so the runner passes over it, and `server/agents/tests/test_inbox_commands.py:62-82` and `server/agents/tests/test_spend.py:657`, `:668`, which count the emails a run codes, pass unchanged. The two subjects differ, since a test of the one rule keys the list's emails by their subject (`server/work/tests/test_one_rule.py:179`).

### 7. The readings

Each needs a staff session and no role, runs inside the company's fence, filters by nothing of its own to keep companies apart, and reads: none writes a row or an audit entry or takes a lock.

**The list**, `GET /api/invoice-emails`. `status` takes the two new values. An item gains one name, `possible_duplicates`: the other emails the rule gives, oldest first by the time each was taken in and then by id, each as `{id, received_date, subject, status}`. Two of the four names `u5` gave an item are widened, and their comment in `InvoiceEmailOut` with them:

- `association`, `vendor` and `amount_cents` are what the agent found, as today, and for an email recorded by hand those of the bill its handling names. So a row that reads "Recorded by hand" holds the bill's association, vendor and amount, as a row that reads "Approved" holds its proposal's.
- `reason` is the coding's own, as today, and null for an email a person finished. The row then says what a person did, by its pill, and the opened email still holds the agent's reason.

Both are read from rows, a handling's and a bill's, and neither from a status, as `u5` asks of the four.

**The list's statements.** It sends at most four more than today, each once for a page, whatever the page's length:

1. the candidates of part 4, one statement on `inbound_email`, sent where an email of the page names a number;
2. the pairs called different among the page's emails and the candidates, one statement on `different_invoices`;
3. the handlings of the page's emails and of their possible duplicates, one statement on `email_handling`;
4. the bills the page's handlings name, one statement on `vendor_bill`, sent where one names a bill.

The codings and the proposals are read with the two statements of today, widened to the possible duplicates, whose status the item sends. The associations and the vendors of those bills are read in the two statements that read them today, with the ids of the proposals' payloads, so each of the two tables is still read once (`server/agents/tests/test_api.py:656-658` passes unchanged). A test holds a page of two and a page of fifty to one number, on emails made so that both pages hold a pair and an email recorded by hand.

**One email**, `GET /api/invoice-emails/{email_id}`, gains four names:

```
"bill_key": "invoice-inbox:bill:<id>",
"handling": null | {"kind", "reason", "note", "by", "at", "bill": null | BILL},
"unlinked_bill": null | BILL,
"duplicate_details": [{"email": {"id", "received_date", "subject", "status"}, "bill": null | BILL}]

BILL = {"id", "association": {"id", "name"}, "vendor": {"id", "name"},
        "account": {"code", "name"}, "fund": {"code", "name"},
        "invoice_number", "invoice_date", "amount_cents", "description"}
```

`by` is the email address of the staff member of the handling, and `at` the time the row was written, as ISO 8601 in UTC with six microsecond digits, as `coded_at` is. `unlinked_bill` is the bill `bills_under_keys` gives the email, where no handling names it: set while the second part of part 2 is not done, and for an email that was set aside at the same moment as a bill was recorded from it. It is null where the call under the key was an agent's proposal, the system actor's or another command's. A bill is sent with no state and no standing: a bill's state has one rule in the ledger, and this reading shows none. `status`, `coding` and every other name are as they are.

**Two names, since the two hold two shapes.** A row's `possible_duplicates` holds emails. An opened email's `duplicate_details` holds, for each of the same emails in the same order, the email and the bill it led to, by `bill_of_email`. An opened email holds no `possible_duplicates`, and a row no `duplicate_details`. The reading of one email may ask the database once more for each possible duplicate, to find that bill: its number of statements grows with the possible duplicates of that one email, which are few, and no test bounds it. The two lists are bounded, as said above and in part 9.

**The form's choices**, `GET /api/bill-options`, new, in `server/agents/api.py`:

```
?on=YYYY-MM-DD, or absent

{"associations": [{"id", "name", "funds": [{"code", "name", "accounts": [{"id", "code", "name"}]}]}],
 "vendors": [{"id", "name", "standing": null | {"state", "soon_days"}}]}
```

The associations are those that have an account of the type `expense`, by name and then id, each with its funds in the order of their codes and each fund's expense accounts in the order of their codes. An association with no ledger is not among them: the ledger's command would refuse it. The vendors are the active ones, by name and then id. It is not paged: a company has a few hundred of each at most. It asks the database a number of times that does not grow with the associations or the vendors.

**A vendor's standing in that reading** is the one rule's, on the day the request hands in (vendor record rules 4 and 5; work rule 2). `on` is taken as the bills' list takes it (`server/ledger/api.py:409-412`). With it, the facts of the vendors of the answer are read with one statement more, by `standing_facts` of `server/vendors/standing.py`, and each vendor's `standing` is what `standing_out` of `server/ledger/api.py` gives those facts and that day: the schema is that file's `VendorStandingOut`, and neither is copied or changed. Without `on` every `standing` is null, and a text that is no day answers 422. The reading reads no date of today. Nothing else of this piece reads a vendor's record, and no command does.

**The runs.** `RunOutcome` gains `recorded_by_hand` and `set_aside`, and a run of a coding follows its email's status, as today. Part 9 gives the step and the statements.

### 8. The page

The page is `web/src/pages/InvoiceInbox.tsx`, at the two addresses it has. Its new parts, the two forms, the confirmation, the marks and the part of a finished email, may stand in one new file beside it, `web/src/pages/InvoiceInboxNextStep.tsx`, which the page draws; the tests that read every file of `src/pages` then read it too (`web/src/states.test.ts:340-349`). Nothing the server sends is set as HTML. Stored text, a subject, a body, a reason and a note, is shown character for character.

**Opening an email asks what it asks today.** The page asks `GET /api/bill-options` when the form is opened and not before.

**The mark.** In the list, in the subject's cell, after the link and after the reason where the row has one, one `p.row-duplicate` for each possible duplicate. It holds the words "Possible duplicate.", in a `strong` element, and a sentence that says what matched: "Same sender and same invoice number as ", a link, and what follows the link. The link's words are the other email's subject, or "(no subject)", and it leads to that email's address, with the list's filter kept. After the link stand ", received ", the other's day in words, a comma, its state's words, taken from `EMAIL` of `web/src/states.ts`, and a full stop. So a mark reads: "Possible duplicate. Same sender and same invoice number as Invoice DEMO-0001, received Mar 10, 2025, To decide." The day and the state stand there since the two subjects are often alike. There is one rule for the words. The mark says "same invoice number", which is what the rule found. Nothing on the page says "same invoice" or "the same invoice" as a fact about two emails: those two words stand only where "number" follows them, and no word says "likely". The rule is exact, and the mark says what it found, not what it means. The link is no `a.row-link`: the subject's link stays the one link of that class in its row, and the first link of its cell. In the opened email the same mark stands under the head, in `div.possible-duplicates`, one `p.duplicate-note` for each. Where the other led to a bill, the mark goes on: " It led to a bill: " and the vendor, the number and the amount with " · " between them, a comma and the association. After it, for the three roles, stands the button **These are different invoices**. The mark is words and a sentence and no pill. While its email is not finished it stands on a ground of its own, `--amber-ink` on `--amber-tint`, with its link in `--primary`. On an email that is finished it has the class `quiet` as well: `--muted`, with no ground of its own, as `p.row-reason` has none.

**The next step**, for an email that waits and a person who may, under "Coding", in `div.next-step`: the buttons **Record the bill by hand** and **Set aside**. Where the email holds an `unlinked_bill` and no handling, whatever its status, also approved or rejected: the sentence "A bill was recorded from this email by hand, and the email does not name it yet.", the bill as a list of names and values, and the button **Finish this email**; the two other buttons are not drawn (part 1, row 3).

**The form** stands behind **Record the bill by hand** and opens in the page, with no change of address (look rule 14). It takes the list's place, as the Bills page's confirmation takes its list's: while it is open the page draws no `div.inbox-list`, and `div.inbox` holds the pane, `div.inbox-detail`, and after it the form in a second card, `div.inbox-record`. The two stand side by side, and below 1100px the email stands above the form, by the rules `u4` wrote for a list and its pane. So each field is checked by looking across, and no other page is opened. The open form is kept in the page and not in the address: a page that is left, or loaded again, shows the email with no form, and nothing was sent.

- The heading "Record the bill by hand". Where the email has a possible duplicate, the mark stands under the heading, with the bill the other led to.
- The fields, in this order, one under the other: **Association**, **Vendor**, **Invoice number**, **Invoice date**, **Amount**, **Fund**, **Account**, **Description**. Association, Vendor, Fund and Account are choices from `GET /api/bill-options`. Fund holds the funds of the chosen association and narrows Account to that fund's expense accounts, each as its code and its name; the fund is not sent, since the account names it. Invoice date is a date field. Invoice number takes 100 characters and Description 200.
- **The form starts empty.** Every field is empty when the form opens, for an email that needs a person and for a new one. Nothing is stored for either that could fill it: a coding that needs a person holds a reason and no field the agent read, and a new email has no coding ("Current State"). No code reads the email's text into a field. The person types each field from the email's own text, which stands beside the form as the source.
- **The chosen vendor's standing.** The page asks the form's choices with `on`, the reader's own day, which `today()` of `web/src/today.ts` gives; it reads no clock for itself and no day from its address. Where the chosen vendor is not in good standing on that day, a mark stands beside the vendor: directly after the Vendor field, in an element of its own, `p.vendor-mark`, the pill `standingState` of `web/src/states.ts` gives, with that file's words and its amber, and nothing else. The mark is the field's description for assistive technology and no part of its label. It changes with the choice, and nothing is drawn for a vendor in good standing or while no vendor is chosen. **It warns and blocks nothing**: **Record bill** is as it is without the mark, the payload holds the seven fields and no other, and the command reads no record of a vendor. The field keeps its height, and the form is no wider for the mark (look rule 15).
- **Amount** is typed as dollars and cents. A new file, `web/src/amounts.ts`, reads it into integer cents from its text alone, with no division and no floating point: an optional dollar sign, digits with or without a comma between each group of three, and either no cents or a point and two digits. "1250", "1,250.00" and "$1,250.00" are 125000. Anything else is no amount: the page says "Write the amount as dollars and cents, as in 1,250.00." and sends nothing.
- The buttons **Record bill** and **Cancel**, in `div.form-buttons`. Cancel sends nothing, closes the form and brings the list back.
- **The keyboard's place** (look rule 14) goes to the first field, Association, when the form opens, and to **Record the bill by hand** when Cancel closes it. When the form closes because the bill was recorded, that button is gone: the place goes to the email's heading in the pane, which takes it without being a stop of the Tab key, as the heading of the Bills page's confirmation does (`web/src/pages/Bills.tsx:504`, `:764`). Where **Finish this email** then stands, the place goes to that button.
- While the choices load the card says "Loading the form…"; when they fail, "Could not load the form." with **Try again**; with no association in the answer, "No association has a ledger yet.", and no button to record.

**What "Record bill" sends**, one request at a time:

1. `POST /api/commands/record_vendor_invoice`, under the email's `bill_key`, with the seven fields.
2. When that is carried out, or answered as a replay, `POST /api/commands/mark_email_recorded` with the email's id, under the key `keyFor` gives the person, the command and the email.
3. Then the email and the list are asked again. The form closes, and the pane shows the email as "Recorded by hand".

Both buttons are disabled while a request is on its way. Nothing is sent after the page is left.

**What waits has changed.** The page invalidates `WAITING_KEY` of `web/src/shell/waiting.ts` as `u5`'s decisions do: once for a run of commands, after the email and the list were asked again. It does so after a run of **Record bill** whose first command was carried out, whether the second was carried out or not, since the bill is then one more that waits on Work; after **Finish this email** and **Set this email aside** were carried out; after any of these commands whose answer never came, since it may have been carried out; and after the ledger's command was refused `key_reuse_mismatch`, since a bill another person recorded may be what the key holds. Any other refusal changed nothing, and invalidates nothing. Neither does **These are different invoices**, a Cancel, or a reading.

**Every refusal in words**, with `role="alert"`. The table of the approval's refusals (`InvoiceInbox.tsx:80-85`) is not changed: the form has a table of its own.

| The ledger's command answers | The form says |
|---|---|
| 409 `duplicate` | This vendor already has an invoice with that number. |
| 409 `no_period` | The books have no month for that date. |
| 409 `period_closed` | That month is closed. |
| 409 `vendor_inactive` | That vendor is inactive. |
| 409 `wrong_association` | That account is not this association's. |
| 409 `not_expense_account` | That account is not an expense account. |
| 409 `key_reuse_mismatch` | Something was already sent for this email. The email has been fetched again. |
| 404 `not_found` | The association, the vendor or the account was not found. |
| 422 `validation_error` | The bill is not valid. Check the number, the day, the amount and the description. |
| 403 | Your role cannot do this. |
| 500, or any other answer | Could not save. Try again. |
| no answer | The result is not known. The email has been fetched again. |

After a refusal the form stays open with what was typed, and the email is not marked, but for `key_reuse_mismatch`. That refusal says that the email's key holds another call: most often a bill another person recorded from this email, or the same bill sent by another person. The sentence does not say which, since the page does not know. The page then does what it does after no answer.

After no answer the email is asked again, and nothing more is sent until it has been (Bills page rule 5). If the email then holds a handling or a bill under its key, the form closes and the pane shows what the email then offers: what a person did, or **Finish this email**. If not, the form stays open with what was typed. When the second request is refused or brings no answer, the form closes, the page says "The bill was recorded. The email does not name it yet.", and the email is asked again, which shows **Finish this email**.

**Set aside** opens a small form in the place of the two buttons, drawn as the form of a rejection is: **Reason**, a choice of the four of part 3; for "Other" a field **In a few words**, required, of 200 characters; and the buttons **Set this email aside** and **Cancel**. The keyboard's place goes to **Reason** when it opens, to **Set aside** when Cancel closes it, and to the email's heading when the email was set aside. It sends `mark_email_set_aside` under `keyFor`, with the few words, trimmed, as `note` for "Other", and `note` as null for every other reason: a field of a payload that has a default is typed as required in the generated schema, so the page always sends it (`web/src/api/commands.typecheck.ts:21-23`). A refusal reads: `not_waiting`, "This email no longer waits for a person."; `already_finished`, "This email is already finished."; `bill_recorded`, "A bill was recorded from this email. Finish it."; 403, the role's sentence; anything else, "Could not save. Try again.". After each the email is asked again.

**These are different invoices** is not one press, since it cannot be undone. Pressed, it sends nothing. In the place of the button the pane asks, in `div.confirm-different`, as the Bills page confirms a payment before it is sent: the sentence "This records that the two emails are different invoices. Neither will be marked as a possible duplicate of the other again. This cannot be undone.", and the buttons **Record as different invoices** and **Cancel**. The keyboard's place goes to that sentence, which takes it without being a stop of the Tab key, so that a key held down sends nothing. **Record as different invoices** sends `mark_emails_different` with the opened email and the other, under `keyFor`. **Cancel** sends nothing, brings the first button back and puts the keyboard's place on it. Carried out, or refused as `already_different` or `not_a_pair`, the email and the list are asked again, the mark is as the server gives it, and the keyboard's place is on the email's heading. A 403 has the role's sentence, and any other refusal "Could not save. Try again."; both leave the question open. Where no answer comes, the page says "The result is not known. The email has been fetched again.", asks the email and the list again, and sends nothing more until it has (rule 6). Where the other email is then no longer marked, the question is gone. Where it still is, the question stays open, and a second press sends the same call under the same key, which is answered as a replay if the first was carried out after all. Where an email has two possible duplicates, each mark has its button, and one question is open at a time.

**A finished email.** Its pill reads "Recorded by hand" in green or "Set aside" in grey, in the list and in the pane. Under the body stands a part headed "What a person did". The first words of its sentence are the state's own, taken from `EMAIL` of `web/src/states.ts`: the page writes no state's words (look rule 5).

- recorded by hand: "Recorded by hand by " and the person's email, " · " and the time, written by `web/src/times.tsx` in the reader's zone; the bill as a list of names and values, Association, Vendor, Account, Invoice number, Invoice date, Amount and Description, in a `dl.recorded-bill` with no ticks; and one link, "Bills of " and the association's name, to `/associations/<id>/bills?status=all`;
- set aside: "Set aside by " and the email, " · " and the time; and "Reason: " with the reason's words, or "Reason: Other: " and the note. Where the email also holds an `unlinked_bill`: "A bill was also recorded from this email." and that bill.

Under "Coding" a finished email no longer says "Needs a person:" on the amber ground. It says "The agent could not code this email: " and the stored reason, in `--muted`, or "The agent did not code this email." where it has no coding. Nothing is offered. An amount of this page is written by `formatCents`, as the page writes one today.

**A proposal beside a bill recorded by hand** comes where a person and the agent worked on one email while a form or a page stood open (Known limits). The page then follows part 1's rows 3 and 4:

- The email is finished and its proposal still waits (row 4): the page shows the proposal's fields and offers **Reject** alone, with the sentence "A person finished this email. The agent's proposal can be rejected."
- The email is To decide and holds an `unlinked_bill` (row 3): the page shows the proposal's fields, that bill, **Finish this email** and **Reject**, with the sentence "A bill was already recorded from this email by hand. The agent's proposal can be rejected."
- The email is Rejected or Approved and holds an `unlinked_bill` (row 3): the page shows the proposal's fields as it shows a decided one, that bill and **Finish this email**, and nothing else to press. Pressed, the email reads "Recorded by hand" and names that bill.

**Approve** is offered only on an email whose status is "To decide" and whose reading holds no `unlinked_bill`. The server's `approve_proposal` is not changed and reads none of this (Known limits).

### 9. The runs of the invoice agent

**Two values.** A run is one coding, and reads as its email does. `RunOutcome` gains `recorded_by_hand` and `set_aside`, and the page takes the words and the pill of both from `EMAIL` of `web/src/states.ts`, through `runState`, as it takes every state of a run: "Recorded by hand" in green and "Set aside" in grey. No word of a state is written in the page. An email that was new when a person finished it has no coding and so no run.

**One step.** The steps of a coding gain one last step where the email has a handling, as a questionnaire's run has `finalize_answers`: the task `record_by_hand` or `set_email_aside`, with the result `[who, day]`, the person's email and the UTC day of the handling, and the state `done`. `RunTask` gains the two. The page names them in `TASKS`, "Record the bill by hand" and "Set the email aside", neither as a task that proposes. The step's result reads the state's own words from the table, " by ", the person, " on " and the day in words: "Recorded by hand by manager1@example.com on Mar 10, 2025", "Set aside by manager1@example.com on Mar 10, 2025". Its sign and its word for a screen reader are those `RUN_STEP` gives `done`.

**The list's detail and its statements.** The new step holds a result, so it is the detail of a finished email's run in the list, by `u5`'s rule and with no word of its own. The list reads the handlings of the emails of its page's codings with one statement more, whatever the number of runs, and the staff members who finished them in the one statement that reads staff members' emails today (`server/agents/api.py:1189-1202`). `run_detail` takes a coding's handling as one more value, with a default of none, so that its calls in `server/agents/tests/test_runs_kinds.py` stand as they are, and it still reads no row. That file's test of the list's statements passes unchanged (`:1855`, `:1872-1874`).

**Nothing is made up** (work rule 5). The step says what the record shows: a row of `email_handling`, its person and its day. It says nothing of what a model did, and nothing of why the person did it. The step `code_invoice` before it stays as the record has it, with the agent's reason. The trail is as it is: it holds the runner's two calls and the entries of the run's proposal.

### 10. `make check`, the demo and a release

**`make check`** runs everything it runs today (`Makefile:42-57`), and then one line more, after `:57`. No line it has is changed.

`$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.inbox.config.ts`: the inbox's own browser file, alone.

**Why a file of its own.** The file finishes the two emails that need a person and records one more bill of Taylor Homeowners Association. Every file under `web/e2e/` that counts either would then meet another world: the files named `zz-…` hold two emails that need a person, the count 2 beside **Invoice inbox**, and one bill to approve. So the file stands in `web/e2e-inbox/`, which the first run does not read, as the close desk's stands in `web/e2e-close/`. A new config, `web/playwright.inbox.config.ts`, is `web/playwright.config.ts` with another `testDir` and nothing else. It runs last, after `scripts/check_close_desk_closed.sh`, which reads nothing of the inbox.

**The inbox's browser file**, `web/e2e-inbox/inbox-by-hand.spec.ts`, at 1440 by 960, as `manager1@example.com`. What it expects is read from the world's own files, apart from the product. Nothing in it depends on the day it runs on.

1. Beside **Invoice inbox** the side navigation shows 2. Under **All** the inbox holds three rows. The two whose subject is "Invoice DEMO-0001" each hold "Possible duplicate." and "Same sender and same invoice number as" with a link to the other; the third holds none.
2. It opens the one of the two that needs a person. The pane names the other, "Approved", and its bill: the world's first vendor in key order, `DEMO-0001`, 1,250.00 and the association's name, each read from `world.json`.
3. **Record the bill by hand**: the form stands beside the email's text, with the same mark, and every field is empty. It chooses the vendor of `vendor-records.jsonl` that has no tax form, found with the helpers of `web/e2e/zz-vendor-records-file.ts`, whose standing is the same on any day: "No tax form on file" stands beside **Vendor**, on the amber pill, and **Record bill** is enabled. It chooses the world's first vendor instead, fills the form with the number `DEMO-0001` and presses **Record bill**: the form says "This vendor already has an invoice with that number.", and the email still needs a person. It presses **Cancel**.
4. **Set aside**, "A duplicate", **Set this email aside**: the pane and the row read "Set aside", on the grey pill, and the count beside **Invoice inbox** reads 1.
5. It opens the third email, which has no mark, and records its bill by hand: Taylor Homeowners Association, the world's first vendor, `DEMO-0003`, 2025-03-10, 1,250.00, the operating fund, Landscaping, and the email's own description line. The pane reads "Recorded by hand", by the manager, and names the bill. No count stands beside **Invoice inbox**: a zero is not drawn.
6. The commands sent are, in order, `record_vendor_invoice`, `mark_email_set_aside`, `record_vendor_invoice` and `mark_email_recorded`, and no other.
7. As the inbox opens, no email waits. Work under **All** holds no card of invoice emails.
8. **The books.** The Bills page of the association lists `DEMO-0003` as "To approve" with 1,250.00 and the vendor, and `DEMO-0001` once. The trial balance of March 2025 opens Landscaping to its entries: one reads "Invoice DEMO-0003", 1,250.00, posted by the manager. The Audit log holds "Recorded a bill", "Marked an invoice email as recorded by hand" and "Marked an invoice email as set aside", each by the manager, and under **What** the last two hold their email's subject as a link to that email.

The bill is recorded for a vendor whose bills an earlier browser file already changes, and which `web/e2e/zz-vendor-choice.ts` names as such (`:9-10`, `:56`), so that file is not changed (vendor page rule 5).

**The demo gains no step.** Hosting rule 4 asks a step of a piece that adds data to what `make check`'s scripts leave. This piece's scripts add none: the two finished emails and the bill of the browser file are made by a person's presses, as the approved bill and the packets of the earlier browser files are, and the demo leaves those to its visitors. The demo already holds what this piece works on: the two emails that need a person, one of them the pair of the email whose proposal waits. Its 61 steps are as they are.

**What a release does on a hosted copy that holds the demo.** The release job migrates: `0006` adds two empty tables and changes no row, which `make check-prod` shows on the loaded demo (below). While it does, the earlier app still serves; it reads neither table. `load_demo` then finds every step there, as before: the second load of `make check-prod` still adds the 28 audit entries of the matchings and the third none. After the release a visitor finds the mark on the two emails of `DEMO-0001`, and the two buttons on the two emails that need a person.

**The inbox's step still ends well** on a copy where a visitor has recorded a bill by hand from one of its emails and set the other aside: `seed_invoice_inbox` finds the three taken in and coded, and their three codings are as they were. A test shows that.

**`scripts/check_prod.sh`** gains four readings in its one reading of the database (the block that begins at `:210`): the three emails' statuses by the one rule, `demo:1` proposed and the two others needing a person; by the one rule of the mark, exactly one pair, `demo:1` and `demo:2`; no row of `email_handling`; and no row of `different_invoices`. Its eleven proposals that wait are as they are.

**It also gains one step, which shows the migration on a database that holds data.** The script's own runs start from an empty database, so none of them brings a copy that holds the demo from `0005` to `0006`. The step does.

- **Where it stands.** In the container of the second release, which holds the owner's password, at the end of that container's chain of commands (`:195-282`): after the two loads and after the reading of the database, which ends at `:281-282`. So the four readings above, the two that hold `email_handling` and `different_invoices` to no row among them, are made on the tables the loads left, and the step empties none of them. The probe and the browser's sign-in come after it, as they do today.
- **Who migrates.** In that chain `manage.py release` alone runs as the owner: it migrates with `--database owner` (`server/world/management/commands/release.py:103`), as every migrate of the repository does (`Makefile:14`, `scripts/test_db.sh:76`). The loads and the reading run on the `default` alias, which is the app role (`server/homeagent/settings.py:185-193`) and owns no table. So both of the step's migrations name the owner: `python manage.py migrate agents 0005_close_desk --database owner`, and then `python manage.py migrate agents --database owner`. Without the option the first is refused at its first statement.
- **What it reads.** After the first migration the database is what a hosted copy holds before the release that carries this piece. The step reads every row of `inbound_email`, `invoice_coding` and `proposal` there, every column, in the order of their ids, by a plain statement for each table, on the `default` alias with the company set as the reading of the database sets it. After the second migration it reads the three again. The two readings must be equal, column for column, row for row and value for value, or the script fails: a migration that changed a row of one of the three, or gave one a column, would fail it. So `0006` is applied to a database that holds the demo's three emails, their codings and its eleven proposals, and they read back as they were.
- **What taking a migration back does, said truly.** The reverse of `0006` drops both tables, with every row they hold. The triggers do not stop it: they refuse `UPDATE`, `DELETE` and `TRUNCATE`, not `DROP`, and the reverse drops the triggers first. On the loaded demo both tables are empty, which the readings before the step have just held, so nothing is lost there. Anywhere a person has finished an email or called two different, the reverse discards every handling and every pair without a word. **The step is for the throwaway `-prod` stack of this script alone.** It is never run on a hosted copy, and it is no way to roll one back (Rollback Plan).

No test of `make check` does this: a test database is built with every migration before it holds a row.

### 11. Small windows, paper and photographs

- **390 by 844.** The inbox with the form open has a document no wider than the window: the email stands above the form.
- **Paper.** Printing the inbox is not designed. The new card is no card on paper, as the test of the style sheet asks of every card.
- **Photographs.** `13`, `40`, `52`, `55` and `57` show the changes: the mark on the two rows of `DEMO-0001`, and the two buttons on an email that needs a person. `zz-look.spec.ts` takes four more, `68` to `71`, in a test of its own before its last and after `b1`'s `62` to `67`, signed in as the admin, sending nothing but the sign-in:
  - `68-inbox-record-form`: the world's email that needs a person and names `DEMO-0001`, with the form open beside it, every field empty, and the sentence that names the other email's bill;
  - `69-inbox-set-aside`: the world's third email with the form of **Set aside** open;
  - `70-inbox-finished`: the inbox with its readings answered by the test itself (`page.route`), with made-up values: one email of each of the seven states, and one that was recorded by hand open, with its bill;
  - `71-inbox-record-small`: the form of `68` at 390 by 844, with the vendor that has no tax form chosen, so that the mark shows beside **Vendor**.
- **The count.** `zz-look.spec.ts` writes sixty-five photographs today and sixty-nine with this piece, thirteen of them on a telephone, and the close desk's file its two.

### 12. Decisions made by the founder and the founder's session

The founder's six, as given: a person records the bill by hand, on a form beside the email's text, through the ledger's own command as it is, and the email then names its bill; a person sets an email aside with a reason from a short list; what the founder called likely duplicates are found by one rule on the server from what is stored, stand together, warn and block nothing, and a person can say that two are different, for good; the words and the states come from the two tables, and Work counts by the one rule; nothing stored is changed, the tables, the commands and the migration are defined here, and only a person carries a command of this piece out; the agent does not change and no model is called.

Settled by the founder's session on 2026-11-29, on the eighteen questions of the draft:

1. Two requests: the ledger's command under the email's key, then `mark_email_recorded`, which names the bill under that key and takes none from the page.
2. The key is made on the server and sent to the page.
3. `agent_may_execute` is false on the three commands, and each handler takes a staff member alone. `CONTROL_COMMANDS` is not changed.
4. An email's status puts what a person did first. A bill recorded and not yet named leaves the email waiting.
5. **The runner's one function changes**, `uncoded_email_ids`, with the two sentences of its command, so that an email a person has finished is not coded at the next run. "The agent does not change" then means what part 5 says, and I2-39 and I2-12 hold it.
6. The rule of the mark reads the sender's address and the line "Invoice number:" of the stored body. It reads no proposal, no subject, no amount and no day.
7. The mark is amber while its email waits and quiet once it is finished.
8. **The form starts empty** for an email that needs a person and for a new one, since no field is stored for them. The email's own text stands beside it as the source. This replaces "filled with whatever the agent's coding holds" of the founder's first.
9. A rejected email stays finished and gets no form.
10. **The Agents page gains the two values and the one step** that says who finished the email, worded from `web/src/states.ts`, with nothing made up about what a model did.
11. **The fixture gains a second email**, so that both tables hold a row, with its edits to existing tests listed by line.
12. The browser file that issues the commands has a folder and a config of its own and runs last.
13. The demo gains no step, and `scripts/check_prod.sh` gains four readings, and since the review one step (28).
14. The reasons of **Set aside** are four, with a note for "Other" alone; a duplicate does not name the email it repeats.
15. A finished email names the person who finished it. No vendor is added from the form, and a row's possible duplicates are not cut at a number.
16. The migration is written with its two helpers, as part 6 gives it, and is the agents' next, after `0005_close_desk`.
17. The photographs are four, `68` to `71`.
18. This piece's log of build choices is `docs/decision-logs/0065-i2-choices.md`.

Settled when the spec was brought to the code as it stands:

19. **The form shows the chosen vendor's standing**, as a mark beside the vendor, by the one rule and a day the page hands in, and it blocks nothing. This replaces "a vendor's standing is not shown in the form" of the draft.
20. `record_vendor_invoice` gains no field, for the mark or for anything else.

Settled after the first cold review of this spec:

21. **The reference to the bill stays.** Every statement of a test that truncates a bill as the owner, together with what references it, names `email_handling` too and holds what it held: three statements of two tests of the ledger, and one of the agents' own test for an email (part 6, rule 4).
22. **One command asks the rule of the mark**, `mark_emails_different`, to refuse a pair the rule does not mark. No other command reads it, and the ledger's command never does (part 4).
23. **The runner and the page lead to no second bill.** An email whose bill a person recorded by hand is not chosen by the runner and offers no **Approve**, also while the email does not yet name that bill (parts 1 and 5, I2-43). Two orders stay open, and Known limits say both.
24. After a refusal for a key that holds another call the page does what it does after no answer: it asks the email again and shows what the email then offers (part 8).
25. One named function reads the bill under an email's key, `bills_under_keys`, and every place that needs it calls it (part 2, I2-44).
26. **The mark's words are "Possible duplicate"**, with a sentence that says what matched, "Same sender and same invoice number as" and the other email by its subject as a link. Nothing says "likely": the rule is exact, and the words say what it found, not what it means.
27. **"These are different invoices" is not one press.** It asks in place, in the pane, with what it does and that it cannot be undone, and sends on the second press, as the Bills page confirms a payment. Cancel sends nothing.
28. `scripts/check_prod.sh` shows the migration on a database that holds the demo: as the owner, after the script's readings, on its own throwaway stack. Taking a migration back drops the two tables with their rows, so it is never a way to roll a hosted copy back (part 10, Rollback Plan).
29. It stays one piece.

### Amendments to the look spec

The founder's session makes these in `docs/specs/d1-look-of-the-screens.md`, in the commit that holds this spec. The build does not change that file. Each is placed by what the file holds on `main` at `6b99d30`, where the amendments of `u5` and of `b1` stand.

1. The table of pills. After the row "| Invoice inbox | Rejected | grey |" (`:151`) add the rows "| Invoice inbox | Recorded by hand | green |" and "| Invoice inbox | Set aside | grey |". Before the row "| Anywhere | any other state | grey |" (`:200`) add "| Invoice inbox | the mark of a possible duplicate, which is two words and a sentence | none: `--amber-ink` on `--amber-tint` while its email waits, `--muted` once it is finished |". In the row of a vendor's standing (`:191`), for "| Vendors, a vendor's page, Bills |" read "| Vendors, a vendor's page, Bills, the form that records a bill in the invoice inbox |".
2. The table of parts, row "The invoice inbox" (`:134`). After "and a reason stands under its email's subject in `--muted` (amended 2026-11-29 by `docs/specs/u5-rows-that-name-the-thing.md`);" add: " while a bill is recorded by hand the list gives way: the email keeps its card and the form stands in a second card, `div.inbox-record`, beside it, and under it below 1100px; a possible duplicate is named under the subject, in a block of its own; a bill a person recorded is a `dl.recorded-bill`, drawn as `dl.email-head` is, with no ticks (amended 2026-11-29 by `docs/specs/i2-a-next-step-in-the-inbox.md`);".
3. "Small windows and print". After the last bullet that begins "At 390 by 844", which is `b1`'s on the check register (`:215`), add a bullet: "At 390 by 844 the invoice inbox with the form that records a bill open has a document no wider than the window, and the email stands above the form (amended 2026-11-29 by `docs/specs/i2-a-next-step-in-the-inbox.md`)."
4. "Photographs of the look". After the last sentence of the paragraph that begins "More photographs came with later pieces." (`:232`), which is `b1`'s, "The board's monthly list has `zz-look.spec.ts` write `62` to `67`, and `03`, `06` and `07` show its changes (amended by `docs/specs/b1-the-boards-monthly-list.md`).", add: " A next step in the inbox has `zz-look.spec.ts` write `68` to `71`, and `13`, `40`, `52`, `55` and `57` show its changes (amended 2026-11-29 by `docs/specs/i2-a-next-step-in-the-inbox.md`)."
5. D1-12 (`:251`). After "They are since those `docs/specs/u5-rows-that-name-the-thing.md` gives them.", and before `b1`'s sentence on the words of `TrialBalance`, add: " And since those `docs/specs/i2-a-next-step-in-the-inbox.md` gives them."

No value is added to the first block and no pair to the pairs. The five pairs the piece stands on are in `PAIRS` of `web/src/styles.test.ts:248-272` today: `--amber-ink` on `--amber-tint`, and `--primary` on `--amber-tint` for the link in a mark that waits; `--muted` on `--surface`, `--muted` on `--primary-tint` for a quiet mark in the chosen row, and `--primary` on `--surface` for its link. The link of a quiet mark in the chosen row stands where that row's own link stands. If the build finds a text of this piece on a ground no pair holds, it adds the pair to that test and reports it. `docs/design/look.html` is a drawing and is not changed.

### Text proposed for `CLAUDE.md`

The build does not change `CLAUDE.md`. It proposes, in its progress file, text for the commit that records the merge, fitted to the file as `main` then has it. This spec expects at least:

- The paragraph of the specs, a sentence more, after the one on the board's monthly list: "A next step in the inbox is `docs/specs/i2-a-next-step-in-the-inbox.md`: a person records the bill of an email by hand, through the ledger's own command, or sets the email aside, two emails of one sender and one invoice number are marked as possible duplicates until a person calls them different, and the form shows the chosen vendor's standing."
- A new section, **Inbox rules**:
  1. A bill a person records from an email is the ledger's own command, `record_vendor_invoice`, as it is, as that person, under the key `bill_key` of `server/agents/handling.py` gives that email, which the email's reading sends to the page. One key holds one bill, so one email leads to at most one bill by hand. Whoever changes the key's form changes it there and nowhere else. The command gains no field for the inbox: a payload is hashed with every field, so a new one would change the hash of every earlier call.
  2. What a person did with an email is a row of `email_handling`, written by `mark_email_recorded` or `mark_email_set_aside` and never changed or deleted. An email is finished once. `mark_email_recorded` names the bill that stands under the email's key and takes none from a page. The bill under an email's key has one reading, `bills_under_keys` of `server/agents/handling.py`: a call of `record_vendor_invoice` that a staff member carried out, and no other. Whoever needs that bill asks there. An email that holds such a bill and no handling offers **Finish this email**, whatever its status, so that a bill a person recorded can always be named by its email.
  3. Only a person finishes an email or calls two emails different. The three commands set `agent_may_execute` to false and take a staff member alone: an agent may propose one and no more, whatever level is set, and no runner does.
  4. The mark of a possible duplicate has one rule, `server/agents/duplicates.py`, which is code and exact: the stored sender's address and the stored body's line "Invoice number:", and nothing a model said. The mark warns and links and refuses nothing, and its words say what matched and never that two emails are one invoice. One command asks the rule, `mark_emails_different`, to refuse a pair the rule does not mark; no other command reads it, and the ledger's command never does: the ledger's key on a vendor's invoice number is the only thing that refuses a second bill. A pair a person called different is never marked again, and the page asks before it sends that.
  5. An email's text is data. It is stored and shown as text, and beside the stand-in the one rule of the mark is the only code that reads it. What that rule reads is stored nowhere else and sent on to nothing: it gives the marks of the readings and a yes or a no to `mark_emails_different`. Nothing else of an email's text reaches a command but what a person typed into the form.
  6. The runner takes up the emails the one rule calls new, and passes over an email a person finished and one whose bill a person recorded by hand. A page that is drawn after a bill was recorded by hand offers no **Approve** on that email. One email can still lead to two bills where the agent coded it while a person's form or page stood open, and only the ledger's key on a vendor's invoice number then refuses: the spec's known limits say both orders. Nothing else of the agent came with the inbox's next step: what it is sent and what it proposes for an email nobody has finished are as they were, and a test holds the requests of a run to that. The form that records a bill starts empty: no code fills a field from an email's text or from a coding.
  7. The form shows the chosen vendor's standing as a mark beside the vendor, by the one rule of `server/vendors/standing.py`, on the day the page hands in with `on`. It warns and blocks nothing: no button is disabled for it, the payload holds no field for it, and no command of the inbox reads a vendor's record.
  8. The browser files under `web/e2e/` meet an inbox whose two emails need a person. The file that finishes them stands in `web/e2e-inbox/` and runs after every other; a test holds it there.
  9. A table that references an email or a bill is named in every statement of a test that truncates that email or that bill as the owner to reach a trigger, in `server/agents/tests/test_tables.py`, `server/ledger/tests/test_document_tables.py` and `server/ledger/tests/test_database_rules.py`: PostgreSQL refuses a referenced table before it asks a trigger.
  10. Taking the inbox's migration back drops both of its tables with every row they hold, which the triggers do not stop. It is done on the throwaway stack of `scripts/check_prod.sh` alone, as the owner, and never on a hosted copy: a copy is rolled back by reverting the code, and keeps the tables.
- Work rule 2, a sentence more: "An email's status puts what a person did with it first: `recorded_by_hand` or `set_aside`, by its row of `email_handling`. Whether an email led to a bill is `bill_of_email` of `server/agents/handling.py`."
- Look rule 13, a sentence more: "A row of the inbox whose email a person recorded by hand holds that bill's association, vendor and amount."
- The row `make check`: in its first sentence, after "then `scripts/check_close_desk_closed.sh`", ", then the inbox's own browser file, alone"; "photograph sixty-nine screens" for "photograph sixty-five screens", with the fourteen files named `zz-…` as they are; a sentence on what that file does, from part 10; and in "The stack is left running with", after "the one recorded from the inbox", ", one more that a manager recorded by hand from the inbox, whose three emails are finished: one approved, one recorded by hand and one set aside".
- The row `make check-prod`: after the sentence on the proposals that wait, "and that the inbox holds its three emails, one proposed and two that need a person, the first two marked as possible duplicates of each other, with nothing a person did to them"; and after the sentence on the loads, and after the sentence on what the database is read for, "and last, as the owner, takes the agents' app back to `0005_close_desk` and forward again on the loaded demo, whose emails, codings and proposals must read the same before and after; taking it back drops the inbox's two tables with their rows, so this is done on the script's own stack and never on a hosted copy".
- Hosting rule 4, a sentence more: "A piece whose new data is made only by a person's presses in a browser file adds no step: the demo leaves those presses to its visitors."

### Where this piece meets the others

- **`m4-1`, the invoice agent.** Its model, its fixed text, its golden file, its eval, its grading, its spend guard and its measured sets are not touched, and what it proposes for an email nobody has finished is as it was (I2-39). One function of its runner changes, `uncoded_email_ids`, with the two sentences of `code_invoice_emails` that say which emails it codes, and `sender_address` is imported. Its sentence that a bill cannot be entered on a screen is answered here for an email that needs a person and for a new one; a rejected one stays as it is.
- **`m1-3` and `m1-6`.** `record_vendor_invoice` is called and not changed. No file under `server/ledger/` changes but two test files, at three statements that truncate a bill (part 6, rule 4). Approving and paying the bill a person recorded are the Bills page's, as for any bill.
- **`m0-2`.** The rule of a key, of a proposal and of `agent_may_execute` are used as they are. No file under `server/actions/` changes, a test among them. `command_result` is read and not written.
- **`u3`, on `main`.** Two states and three phrases are added to its two tables, and their tests follow. The words "Recorded by hand" join the words no page may write as a text of its own. "Set aside" does not: the button that sets an email aside has those words, and is no state.
- **`u4`, on `main`**, gave an opened email its address, the pane its place and the list its first choice. This piece draws the form in the place of the list, lays nothing out anew and leaves the address as it is. The emails under `status=waiting` are still those that are new, to decide or needing a person, by `u4`'s own code with no line changed: an email a person finished is under none of them, and `u4`'s test that holds every email to `waiting`, `approved` or `rejected` holds it to one of five (rule 4).
- **`u5`, on `main`.** It gave the list its seven columns and the reason under a subject; the mark stands under that, and two of its four names are widened (part 7). Its `server/audit/things.py` gains three rules, and its test of an entry of every command three entries (part 5, rule 4). Its count beside **Invoice inbox** follows the one rule with no line changed, and the page invalidates `WAITING_KEY` as `u5`'s decisions do. Its run's `detail` is the last step that holds a result, which for a finished email is the new step. Its four places that find a row's one link find the subject's (rule 4).
- **`v2`, on `main`.** The form shows the chosen vendor's standing by `v2`'s one rule, its function for a set of vendors, its schema and its pill, and takes the reader's day from `today()`. Nothing under `server/vendors/` and nothing of `server/ledger/api.py`, `web/src/today.ts` or `web/src/times.tsx` changes. `v2`'s three commands stand in the fixture before this piece's three, and in the table of phrases where the order of names puts them.
- **`u6`, on `main`.** Neither money page changes. An amount of the inbox is written by `formatCents`, as before, and `web/src/amounts.ts` only reads an amount a person typed (money page rule 1).
- **`b1`, the board's monthly list, on `main`.** It is no piece beside this one any more: what its list of joins named is what `main` holds, and this spec's lines are of the files with `b1` in them.
  - **What it left alone**, and this piece changes: the whole of `server/agents/`, `server/audit/`, `server/work/` and `server/conftest.py`; the inbox, the Agents page and the Audit log's page; `web/src/states.ts` and `web/src/commands.ts`; the `Makefile`, `scripts/` and `docs/hosting/`. It added no command, no state, no phrase, no migration and no step of the demo, so every count of those is as this spec starts from.
  - **What this piece leaves alone.** `server/ledger/api.py`, with `b1`'s two readings; the Statements page, the Trial balance page and the Board packets page with their tests; `b1`'s own files, `web/e2e/zz-monthly-list.spec.ts` among them; the Monthly list rules of `CLAUDE.md`. This piece's browser file reads an account's entries on the Trial balance page as `b1` left that page, with a button's row above the tables and the entries as they were.
  - **Where this piece adds to a file `b1` changed.** `web/e2e/zz-look.spec.ts`: `68` to `71` after `b1`'s `62` to `67`, in a test of its own after `b1`'s and before the last, so that the numbers are taken in order. `web/e2e/zz-waits-first.spec.ts`: this piece's `:213-217` and `b1`'s line share nothing. `web/src/words.test.tsx`: one page more in the list, one time more in the sum, and the counts of the commands, which `b1` left at 51. `web/src/look.test.tsx`: the inbox's text alone. `web/src/styles.css` with `web/src/styles.test.ts`: rules of this piece's own parts. `web/openapi.json` and `web/src/api/schema.d.ts`: `make types`, and nothing by hand. In `CLAUDE.md`, the row of `make check`: sixty-nine photographs for sixty-five, the fourteen files named `zz-…` as they are, and one more run of the browser.
  - The books `b1`'s two reports read are of February 2025, which is closed. This piece's browser file records a bill of March, and runs after every file of `web/e2e/`, `b1`'s among them.
- **`m4-5-1`, the close desk.** Its browser file and its three lines of `make check` are as they are. The test that holds them, `web/src/closeDeskFiles.test.ts`, is brought to one line more after them.
- **`g1`** owns `server/conftest.py`, the `Makefile` and `scripts/`. This piece changes `build_company` and the docstring of `two_companies`, adds one line to the `Makefile`, and four readings and one step to `scripts/check_prod.sh`, each as this spec gives it, which the founder allows by this spec.
- **`w1`, when it is due, is built after this piece** and leans on its form: the by-hand form gains a field **Due**, sent by a command of `w1`'s own after this piece's two, and `record_vendor_invoice` still gains no field. It also leans on `GET /api/bill-options`, on the browser file under `web/e2e-inbox/`, and on `0006_inbox_next_step` as the migration its own is numbered after.
- **`n1`, names and records, is built after this piece** and leans on `email_handling`: what a person did with an email, recorded by hand or set aside, is part of the invoice agent's record there. It also leans on `handling.by` of an opened email and on the last step of a finished email's run.
- **The demo.** No step is added. Every push to `main` deploys, so the hosted screens change with the merge, and the walk of `docs/hosting/railway.md` gains one line after those it has (`:171-184`).

### What the founder should see

After `make check`, signed in as the admin:

- **Invoice inbox**, as it opens: "No email waits.", and no count beside its link. Under **All**: three emails, one "Recorded by hand" in green, one "Set aside" in grey and one "Approved". The two whose subject is "Invoice DEMO-0001" each say, quietly, "Possible duplicate. Same sender and same invoice number as" the other, which is a link. The row that reads "Recorded by hand" holds Taylor Homeowners Association, Gonzalez, King and Dodson and 1,250.00, as the approved one does.
- The one that was set aside, opened: "Set aside by manager1@example.com", a time in the reader's zone, and "Reason: A duplicate". Under "Coding": "The agent could not code this email: no association has the name on the Bill to line".
- The one that was recorded by hand, opened: "Recorded by hand by manager1@example.com", and the bill: Taylor Homeowners Association, Gonzalez, King and Dodson, 6100 Landscaping (Operating fund), `DEMO-0003`, Mar 10, 2025, 1,250.00. "Bills of Taylor Homeowners Association" leads to its bills, where `DEMO-0003` reads "To approve".
- **Agents**: the two runs that read "Needs a person" now read "Set aside" and "Recorded by hand". Under **Detail**, and as each run's last step, stands "Set aside by manager1@example.com on" a day, or "Recorded by hand by manager1@example.com on" a day, and the step before it still holds the agent's reason.
- **Audit log**: "Marked an invoice email as set aside" and "Marked an invoice email as recorded by hand", each with its email's subject under **What**, which opens that email.
- **Work**: no invoice email waits, and Taylor has two bills to approve.
- Four new photographs are in `var/look/`. `68` shows the form beside the email, every field empty, with the sentence that names the other email's bill. `71` shows the form on a telephone, with "No tax form on file" beside the vendor chosen.

After `make check` no email waits, so the form itself is seen in those photographs and on the hosted demo. There, after the first release that carries this piece, and with `KEEP=1 make check-prod` before it: the email "Invoice DEMO-0001" that is "To decide" and the one that needs a person each name the other. The one that needs a person, and "Invoice DEMO-0003", each offer **Record the bill by hand** and **Set aside**. **Record the bill by hand** opens the form with every field empty: the founder types the association, the vendor, the number, the day, the amount, the fund, the account and the description from the email's own text, which stands beside the form. With Benjamin, Tucker and Moore chosen as the vendor, "No tax form on file" stands beside the field on any day, and **Record bill** can still be pressed. Nothing is added to the demo's data.

## Acceptance Criteria

Each is a test that runs in `make check`, but for I2-37, which is the other gate, and but for two sentences no test can hold, which the progress file shows from the branch's own diff: the list of files of I2-38 and the last sentence of I2-39. No test calls a model. Each names the file that holds its test.

Recording by hand.

- **I2-1. The bill is the ledger's own.** `server/agents/tests/test_inbox_by_hand.py`, new, as I2-2, I2-4 to I2-7, I2-10 and I2-12 are. A manager records a bill from an email as the page does: `record_vendor_invoice` under the email's key, then `mark_email_recorded`. The same manager then records the same payload, but for its invoice number, through the ledger's command alone, under a key of the test's own. The two bills are equal field for field but for their ids, their numbers and their entries. The two entries are equal but for their ids, their times, their requests and the number in their memos: the kind, the day, the month, the actor, the command's name, and the lines as account, fund, vendor, signed amount and line number. Each entry's request is its own call's audit entry's, and that entry names `record_vendor_invoice` and the manager. The four checks of `server/ledger/checks.py` return no problem. The rows of the tables rise by two bills, two entries, four lines, one handling, three stored results and three audit entries, and by nothing else.
- **I2-2. One email cannot lead to two bills.** With a bill recorded under an email's key: the same call again is answered as a replay with the same bill and writes no row; the same key with another amount, and the same call by another person, each end `key_reuse_mismatch` and post nothing. A first call that was refused `period_closed` leaves the key free, and the corrected call under it is carried out. `mark_email_recorded` names the bill under the key, also where the same vendor has a later bill recorded under another key; sent again it ends `already_finished`. With no call under the key it ends `no_bill`; so it does where the call under the key was proposed by an agent, and where the system actor carried it out. `bill_key` gives `invoice-inbox:bill:` and the email's id, and the reading of the email sends the same text.
- **I2-3. Two at once.** `server/agents/tests/test_inbox_real_commit.py`, new, a file of tests that commit. Two people record a bill from one email at the same moment, in two real connections, with two amounts: the second is still blocked after one second while the first holds the key, and once the first commits the second ends `key_reuse_mismatch`; the company holds one bill of that email and one entry. Two calls that set one email aside at the same moment leave one row of `email_handling`, and the other call ends `already_finished` or `duplicate`.
- **I2-4. Every refusal of the ledger's command is one the form words.** Over HTTP, under an email's key, each of these is refused with the status and the code of part 8's table and leaves no bill, no entry, the key free and the email as it was: a number that vendor has (`duplicate`), a day in no month (`no_period`), a day in a closed month (`period_closed`), an inactive vendor (`vendor_inactive`), an account of another association (`wrong_association`), a cash account (`not_expense_account`), a vendor's id of nothing (`not_found`), an amount of 0, a number of 101 characters, an empty description and a day written "03/10/2025" (`validation_error`), and a read-only person (`forbidden`). After each, the corrected call under the same key is carried out. A second payload under a key that holds a bill ends `key_reuse_mismatch` with 409 and leaves that one bill as it was, also when a read-only person sends it. The codes that came are exactly the codes written out in the test, which are those of the page's table (I2-26).
- **I2-5. `mark_email_recorded`.** Carried out, it writes one row: the email, `recorded_by_hand`, the bill, no reason, no note and the caller. Its result names the handling and the bill, and its audit entry the bill's association. It asks nothing of the email's status: with a bill under its key and no handling, it is carried out for an email that is new, one that needs a person, one whose proposal waits, one whose proposal was rejected and one whose proposal was approved, and each then reads `recorded_by_hand` and names that bill. An email's id of another company or of nothing ends `not_found`.
- **I2-6. `mark_email_set_aside`.** For each of the four reasons it writes one row with that reason, no bill and the caller, and the note for `other` alone. A note with another reason, `other` with no note, a note of 201 characters and a reason outside the four end `validation_error`. An email that is to decide, approved or rejected ends `not_waiting`; a finished one `already_finished`; one with a bill under its key `bill_recorded`. A new email and one that needs a person are both set aside. For an email in each of the seven states, `waits_for_a_person` says that it waits exactly where `email_status` gives `new` or `needs_person`. The test asks `email_status` itself: no file under `server/agents/commands/`, nor `handling.py`, imports `server/agents/api.py`. After each call that was carried out, every row of every ledger table is as it was.
- **I2-7. Only a person.** For each of the three commands: `admin`, `manager` and `accountant` end `executed` and `read_only` ends `denied_permission`; the system actor ends `denied_permission` and writes no row; `agent_may_execute` is false and the name is not in `CONTROL_COMMANDS`. An agent's call ends `proposed` with no level set and `blocked_off` at Off, and writes no row of either table; `set_autonomy_level` refuses `auto` for it as not valid, with the detail `payload: level_not_allowed`; with a row of `auto` put in by raw SQL the agent's call still ends `proposed`. A manager who approves such a proposal is the person of the row it writes.

The tables.

- **I2-8. What the database holds.** `server/agents/tests/test_inbox_tables.py`, new, as I2-9 is. Both tables refuse `UPDATE`, `DELETE` and `TRUNCATE` for the app role and for the owner role, and the app role holds `SELECT` and `INSERT` on each and nothing else. As the owner, each table alone is refused a truncate by its own trigger. The database refuses: a second handling of one email; a second email that names one bill; a kind outside the two; a recorded row with no bill and a set-aside row with one; a set-aside row with no reason and a recorded row with one; a reason outside the four; a note with a reason that is not `other`, `other` with no note, and a note of 201 characters; a pair whose first id is not the smaller; and a pair stored twice. Each of the two tables has its two triggers on `agents_append_only`. The three existing tests that truncate an email, a bill and the journal as the owner pass with the four statements rule 4 gives them: each statement still ends in a `ProgrammingError` that says "is append-only", from the trigger of the table it names first. Beside the tests, the build runs `makemigrations --check`, which finds nothing to add, and records it in the progress file.
- **I2-9. The fence.** `FENCED_TABLES` holds both tables with one row for each company of the fixture, and the six references are among the same-company ones; the fixture's rows are the ones "Fixture" names. A row of either table with another company's id is refused, and a row that names another company's email, bill or staff member is refused by its reference. With company A set, B's rows of both tables are not seen. Each of the three commands, given an email of company B, ends `not_found`, and no row of B changes. The fence's own tests pass with the two tables in their lists.
- **I2-10. Nothing stored changes.** For the whole path of I2-1, for a setting aside and for two emails called different: every row that stood in every fenced table before stands after, value for value, and the only new rows are stored results, audit entries, and the rows the criteria above name. No row of `inbound_email`, `invoice_coding` or `proposal` is new or changed.

The rule of the status.

- **I2-11. One rule, seven statuses.** `server/work/tests/test_one_rule.py`. For an email in each of the seven states and the fixture's two: the list's status, the reading of one email and `email_status` agree; each email is selected by the condition of exactly the status the function gives it; and the seven are all there. A finished email whose coding needs a person reads as what the person did, and so does one whose proposal waits. The list filtered by each of the two new values holds exactly the emails of that status. When `email_status` is replaced by a function that gives a fixed answer, the list and the reading of one email follow it.
- **I2-12. The runner's choice.** For a company with a new email, one a person set aside before it was coded, one a person recorded by hand before it was coded, and one new email with a bill under its key that it does not name yet: `uncoded_email_ids` gives the first alone. That is what `emails_with_status("new")` selects, less the email with a bill under its key. `code_invoice_emails` with the stand-in codes that one and says "no email to code" the next time. In a company where nobody has finished an email and no bill was recorded by hand, the function gives what it gave before: every email with no coding, oldest first, cut at the limit. `server/agents/tests/test_inbox_commands.py` and `server/agents/tests/test_spend.py` pass unchanged, with the fixture's second email in their company.

Possible duplicates.

- **I2-13. The rule.** `server/agents/tests/test_inbox_duplicates.py`, new, as I2-14 is. The number an email names, on hand-written bodies: the line's rest, trimmed; the first such line of two; none for a body with no such line, for "Invoice number:" with nothing after it, for "invoice number: 7" in small letters and for "Our Invoice number: 7". Two emails are a pair when the addresses are equal whatever the display name and the letter case, and the numbers are equal; they are none when the senders differ, when the numbers differ by one character or by letter case, and when either names no number. Three emails of one sender and one number are three pairs. A coding whose proposal names another number than the body, and one that names the same number for an email of another sender, change nothing: the rule reads no proposal. For twelve generated emails of three senders and four numbers, read in pages of five, the pairs the list gives are exactly the pairs the rule gives when it is asked of every email of the company. Each sender is written with two display names and in two letter cases, and the emails are taken in so that the two of a pair differ in both and stand on different pages: a first reading of the database that compares the sender as written, or with its case, then loses a pair. Another company's email with the same sender and number is in no pair.
- **I2-14. The mark, taken away for good.** `mark_emails_different` writes one row with the smaller id first, whichever of the two is named first. After it neither email names the other in the list or in its own reading; a third email of the same sender and number, taken in afterwards, is a pair with each of the two and the first two are still none. The same pair again ends `already_different`, in either order; one id twice ends `validation_error`; two emails that are no pair end `not_a_pair`. The mark refuses nothing: with the mark standing, the approval of one email's proposal and a bill by hand from the other with another number are both carried out, and with the same vendor and number the second ends `duplicate`, by the ledger's key. One command asks the rule and no other: with the rule's function replaced by one that calls no two emails a pair, `mark_emails_different` refuses a pair it took before, and `record_vendor_invoice`, `approve_proposal`, `mark_email_recorded` and `mark_email_set_aside` end as they ended.

The readings.

- **I2-15. What the inbox's readings send.** `server/agents/tests/test_inbox_next_step_api.py`, new, as I2-16, I2-17 and the server's half of I2-41 are. For emails in every state: each list item's `possible_duplicates` holds the others the rule gives, oldest first, each with the status the list gives that email, and a row holds no `duplicate_details`. The row of an email recorded by hand holds its bill's association, vendor and amount and no reason; the row of an email that was set aside holds four nulls, though its coding has a reason; every other row holds what it holds today. The reading of one email holds `bill_key`; `handling` with its kind, its reason and note, the person's email, the time and the bill; `unlinked_bill` for an email with a bill under its key and no handling, and for one that was set aside while a bill stood there, and null otherwise; and `duplicate_details`, which holds for each possible duplicate, in the row's order, the email and the bill it led to, and no `possible_duplicates`. That bill is the handling's for an email recorded by hand, and for an approved email the bill the approval's own result names, also where that vendor has other bills. A bill is sent with the names of part 7, each held to the row the test made. Both readings answer 401 with no session and 200 to each of the four roles, and show and name nothing of another company. The list asks the database the same number of times for a page of two as for a page of fifty, each of which holds a pair and an email recorded by hand, and reads the associations and the vendors once each.
- **I2-16. The form's choices.** `GET /api/bill-options` holds the associations that have a ledger and no other, by name and then id; for each its funds and their expense accounts in the order of their codes, and no account of another type; and the active vendors by name and then id, with no inactive one. It answers 401 with no session, 200 to each of the four roles, holds nothing of another company, and asks the database the same number of times with three associations and three vendors as with thirty of each: the two counts are equal with a day, and the two are equal without one.
- **I2-17. They read.** The list, the reading of one email, the form's choices and the two readings of the runs leave every table's rows and the audit entries as they were, for emails in every state, and take no lock.
- **I2-18. What Work and the shell count.** `server/work/tests/test_one_rule.py`. For a company whose inbox holds an email in each of the seven states: the queue's invoice emails are those the inbox calls New or Needs a person. The queue's count, the board's `unplaced` and `invoice_emails` of `GET /api/work/waiting` each fall by one when one of them is set aside and by one more when the other's bill is recorded and named. `work` of that reading falls with each email and counts the recorded bill as one more that waits. An email with a bill under its key and no handling is still counted by all three. Nothing of `server/work/items.py` or `server/work/api.py` is changed.
- **I2-19. The runs.** `server/agents/tests/test_runs_api.py`. A run of a coding whose email a person set aside has the outcome `set_aside` in the list and in its own reading, and one whose email's bill a person recorded `recorded_by_hand`. Each run's steps end with the new step, with the person's email and the UTC day of the handling, in the state `done`, after the step `code_invoice`, which is as it was, and the list's `detail` of each is that step. A run whose email no person finished has neither step. The trail is as it was. The list asks the database the same number of times for three finished runs as for twelve.
- **I2-20. The inbox's step after a visitor.** `server/agents/tests/test_inbox_commands.py`. On the world that test file writes: after the seed, a manager records a bill by hand from `demo:3` and sets `demo:2` aside. The seed run again exits 0, prints the three as already coded, and adds no row to any table.
- **I2-21. The lists that name things one by one.** `server/agents/tests/test_commands.py`: the agents' app registers its ten commands and no other, the three new ones for the three roles, none moving money, none a control command, each with `agent_may_execute` false, and a new process registers the ten at start-up. `server/world/tests/loading.py` gives both tables no row after a world is loaded.

The words.

- **I2-22. The states.** `web/src/states.test.ts`: the table holds an email's seven states, "Recorded by hand" green and "Set aside" grey, and 61 states in all; no new state is amber; the thirteen pairs of a run's kind and state give the invoice agent's two new ones the same words and colours; and no page writes "Recorded by hand" as a text of its own. "Set aside" is not among those words: a button has them. `web/src/work.test.ts` holds the generated schema: the list's `status` takes the seven statuses in their order and then `waiting`, and an email's own `status`, in a row and opened, the seven.
- **I2-23. The phrases.** `web/src/commands.test.ts`: the table equals the table written out in the test with the three rows of part 5 in their place; the names are exactly the 50 of the generated schema and the four written outside the action layer; each new phrase is of its form, the two of a command differ, and no two of the 54 commands share one. The files that write an audit entry are the four they were. `web/src/pages/AuditLog.test.tsx` holds the three phrases in their places among the choices of **Action**, 55 with "All", and `web/src/words.test.tsx` every command of the 54 as its phrase on Work, in a trail and in the Audit log.

The page.

- **I2-24. Who is offered what.** `web/src/pages/InvoiceInboxNextStep.test.tsx`, new, as I2-25 to I2-29, I2-42 and the page's half of I2-41 are, with stubbed answers. For each of the four roles and an email of each of the seven states: the two new buttons stand on a new email and on one that needs a person, for the three roles, and nowhere else; **Approve** and **Reject** as today; nothing on a finished email; nothing for a read-only person. By row 3 of part 1's table, an email with an `unlinked_bill` and no handling offers **Finish this email** in each of the five statuses it can then have, new, needing a person, to decide, approved and rejected, and never the form, **Set aside** or **Approve**: with it stands **Reject** where the email is To decide, and nothing else in the four other statuses. So an email whose proposal a person rejected or approved while it held such a bill still offers **Finish this email**, which row 5 alone would not. By row 4, an email a person finished whose proposal waits offers **Reject** and no **Approve**. By row 5, every other finished email offers nothing. Opening an email asks its one reading and nothing else.
- **I2-25. The form.** The form opens in place of the list: `div.inbox` holds `.inbox-detail` with the email's body, character for character, and after it `.inbox-record`, and no `.inbox-list`, and the address is as it was. `GET /api/bill-options` is asked when it opens and not before. The eight fields stand in order, and the keyboard's place is in the first. Every field is empty when the form opens, for a new email and for one that needs a person, also where the email's body holds every labelled line: no choice is made and no text stands in a field. **Fund** holds the chosen association's funds, and **Account** that fund's accounts alone. "1250", "1,250.00" and "$1,250.00" are sent as 125000; "12.5" is said to be no amount and nothing is sent. **Record bill** sends `record_vendor_invoice` with exactly the form's seven values and the reading's `bill_key` as its key, then `mark_email_recorded` with the email's id, then asks the email and the list again, and sends nothing else; the second is not sent before the first is answered. A replayed first answer is followed by the second all the same. **Cancel** sends nothing, brings the list back and puts the keyboard's place on **Record the bill by hand**. After a bill was recorded the form is gone, the list is back, and the keyboard's place is on the email's heading. While a request is on its way both buttons are disabled and a second press sends nothing.
- **I2-26. Every refusal in words.** For each row of part 8's table the page shows the row's words in an alert, in the form while the form stands and in the pane where the form is gone, and `mark_email_recorded` is not sent. For every row but `key_reuse_mismatch` and "no answer" the form stays open with what was typed. The codes of the table are the codes of I2-4, written out in both tests. After `key_reuse_mismatch`, as after no answer, the email is asked again and nothing is sent until it has been: where it then holds a handling, the form is gone and the pane shows what a person did; where it holds a bill under its key and no handling, the form is gone and **Finish this email** stands; where it holds neither, the form stays open with what was typed. When the second request is refused or brings no answer the page says "The bill was recorded. The email does not name it yet." and **Finish this email** stands, with the keyboard's place on it; pressed, it sends `mark_email_recorded` alone, and never the ledger's command. The table of the approval's refusals is as it was: `InvoiceInbox.test.tsx:249-287` passes unchanged.
- **I2-27. Set aside.** The form of four reasons, in order; "Other" asks for its few words and sends them, trimmed, as `note`, and every other reason sends `note` as null; the command is sent once with the email's id; each of the three refusals and a 403 reads as part 8 says, and the email is asked again. **Cancel** sends nothing and puts the keyboard's place on **Set aside**. A note that holds `<b>` is shown as those characters where the finished email shows it.
- **I2-28. The marks.** A list row whose email has a possible duplicate holds, in its subject's cell after the subject's link and after its reason, one mark whose whole text is "Possible duplicate. Same sender and same invoice number as ", the other's subject, ", received ", its day in words, a comma, its state's words and a full stop. The first two words stand in a `strong` element, and the other's subject is a link to that email's address with the list's filter kept; an email with no subject is linked as "(no subject)". A row with no possible duplicate holds no mark, and a row with two holds two. The text of the page holds "likely" nowhere, and "same invoice" only where " number" follows it, in the mark: no text says that two emails are the same invoice. The subject's link is the first link of its cell and the one `a.row-link` of its row. The opened email holds the same mark under its head, with the bill where the other led to one, and for the three roles **These are different invoices**; a read-only person has no such button. That button sends nothing: it opens the question in its place, with the sentence of part 8 and the keyboard's place on it, and **Record as different invoices** then sends `mark_emails_different` once, with the two ids. **Cancel** sends nothing, brings the button back and puts the keyboard's place on it. After the command the email and the list are asked again. The form shows the same mark and bill under its heading, and its button is not disabled by it. The mark is `row-duplicate` in a row and `duplicate-note` in an opened email, each with the class `quiet` as well on an email that is finished, and is no pill.
- **I2-29. A finished email.** One recorded by hand shows "Recorded by hand" on the green pill, "Recorded by hand by" the person and a `time` element whose `datetime` is the value sent, the bill's seven names and values in `dl.recorded-bill`, and the link "Bills of" the association to its bills under `status=all`. One set aside shows "Set aside" on the grey pill, who and when, and "Reason:" with each reason's words. Under "Coding" neither holds an element of the class `needs-person`: one with a coding reads "The agent could not code this email:" and the stored reason, and one with none "The agent did not code this email.". The source of the page holds "Recorded by hand" nowhere as a text of its own.
- **I2-30. The Agents page.** `web/src/pages/AgentRuns.test.tsx`: the list shows the thirteen pairs, each with the words and the pill the table of states gives it. A run whose last step is `record_by_hand` reads "Record the bill by hand" and "Recorded by hand by" the person "on" the day in words, and one whose last step is `set_email_aside` "Set the email aside" and "Set aside by" the person "on" the day; the list's column **Detail** reads the same for a run whose `detail` is such a step; the first words of each result are those of `EMAIL` in `web/src/states.ts`, read from that table by the test, and the row is `step done`. The record of tasks holds both and says of neither that it proposes. The step `code_invoice` before it reads as it read, and the page's note that the steps are worked out from the record stands. The source of `AgentRuns.tsx` holds neither "Recorded by hand" nor "Set aside" as a text of its own.
- **I2-31. The words of the pages.** `web/src/look.test.tsx` holds the inbox's whole text: the choices of **Status** with the two new states, and the two buttons after the reason of the email that needs a person. `web/src/pills.test.tsx` holds an email's seven states as pills, in the list and beside it. `web/src/words.test.tsx` draws the inbox with a finished email open, in two zones: no day or time is left as stored, and the handling's time is the reader's own with its UTC value in its title.
- **I2-32. The look.** `web/src/styles.test.ts`: `.inbox-record` is a card on a screen and no card on paper, and does not scroll; `.row-duplicate` and `.duplicate-note` declare `var(--amber-tint)` and `var(--amber-ink)`, their link `var(--primary)`, and each with `.quiet` declares `var(--muted)` and no ground; `dl.recorded-bill` has no rule of `dl.coding`'s ticks; `.vendor-mark` declares no colour and no ground; no rule this piece adds writes a colour, adds a value, stands in the first block, or names a class of the lists `MONEY_CLASSES`, `RECORD_CLASSES`, `WAITS_FIRST_CLASSES` and `ROWS_CLASSES` of that file; and no rule that exists is changed, so no digest of packet rule 2 moves.
- **I2-33. An amount, typed.** `web/src/amounts.test.ts`, new: each text of part 8 gives its cents; "0", "0.00", "1,25", "12.5", "1.234", "-5", "1e3", " " and a text of eleven digits give none; and the function's source holds no division, no `parseFloat`, no calendar object, no colour and no way to set HTML.

The browser and the gates.

- **I2-34. In the world.** `web/e2e-inbox/inbox-by-hand.spec.ts`, new: the eight steps of part 10, in the world as `make check` leaves it after its other browser files.
- **I2-35. Photographs, and the files that were there.** `web/e2e/zz-look.spec.ts` takes the four of part 11, in order after those it takes, sends nothing but the sign-in, holds the document of `71` to the window's width, and its last test holds every name. `web/e2e/invoice-inbox.spec.ts`, as rule 4 edits it, approves the coding as it did and sends its one command. Every other file under `web/e2e/` passes with the edits rule 4 names and no other: when they run, the inbox holds two emails that need a person, and its first row under "Not finished" and under "All" is the third email's, which has no mark.
- **I2-36. Where the files stand.** `web/src/inboxFiles.test.ts`, new, and `web/src/closeDeskFiles.test.ts`: `web/e2e-inbox/` holds its one file; no file under `web/e2e/` sends one of the three commands or presses "Record bill"; `web/playwright.inbox.config.ts` is the first config with another `testDir` and nothing else; and the last five lines of `make check` are the four it has and then the inbox's run, with three runs of the browser in all.
- **I2-37. The other gate.** `make check-prod` exits 0 from the same commit, with the four readings of part 10 and its one step: after the readings, on the loaded demo, the agents' app is taken back to `0005_close_desk` as the owner (`--database owner`), the rows of `inbound_email`, `invoice_coding` and `proposal` are read, `0006` is applied as the owner, and they are read again and are the same, column for column and value for value. With a migration that changes a row of one of the three, or gives one a column, the script fails. The four readings are made before the step, so that it empties none of them. That a release on a hosted copy loads nothing new is what the script's second and third load show today, as before.
- **I2-38. Nothing else changed.** `make check` exits 0 from a clean state, with `web/openapi.json` and `web/src/api/schema.d.ts` the generated ones. The pinned hash of the golden file and every existing test of the agent's model, grading, eval and spend guard pass unchanged. By the branch's own diff, shown in the progress file: no file under `server/actions/`, `server/tenancy/` but its fence test, `server/ledger/` but the two test files of rule 4 at their three statements, `server/vendors/`, `server/work/items.py`, `server/work/api.py`, `db/` or a `migrations/` folder but the one new file is changed, and `server/pyproject.toml`, `server/uv.lock`, `web/package.json` and `web/package-lock.json` are as they were. The payload of `record_vendor_invoice` in the generated schema holds the seven fields it held.
- **I2-39. The agent is as it was.** `server/agents/tests/test_inbox_agent_as_it_was.py`, new. A fixture set in the golden file's form, coded cases and cases for a person among them, as the agent's own tests write one (`write_fixture_world` of `server/agents/tests/support.py`), is run twice through `eval_invoice_agent` with the real adapter and a transport that answers from canned replies and keeps what it was sent. The first run is in a company where nobody has finished an email. Before the second, a manager sets one email of the inbox aside, records another's bill by hand and calls a pair different. The bodies of the requests of the second run are those of the first, byte for byte and in order. Each case ends in the same outcome, the same disposition and the same reason, each proposal holds the same payload, and the two runs have the same grades. The text of the instructions and its `prompt_version` are those of `CURRENT_PROMPT`, the file's pinned hash is checked by the test that checks it today, which passes unchanged, and neither run writes a line to a tracked record. `uncoded_email_ids` is the one function of `server/agents/invoice.py` whose text differs from the commit the branch was cut from, with the import it needs: the build shows that in its progress file, and no test holds it. The eval never asks that function, so this criterion holds what the agent is sent, and I2-12 which emails the runner chooses.

What the pieces before this one built.

- **I2-40. What each command names.** `server/work/tests/test_things.py`. Every registered command still has a rule or a place among those that name nothing, and `NO_THING` is as it was. An entry of each of the three commands names its email: the kind `email`, the subject, and the target `invoices` with the id of the payload's `email_id`; `mark_emails_different` names the email of `email_id` and not the other. An email with no subject has the target and no name. A payload whose `email_id` is no id, or names an email of another company, names nothing and sends no id on. A page of the log that holds entries of the three reads the emails with the one statement that reads them today.
- **I2-41. The vendor's standing in the form.** The server's half: for vendors in each of the six states on a fixed day, as `server/vendors/tests/support.py` makes them, `GET /api/bill-options?on=` gives each active vendor the state `vendor_standing` gives its facts on that day and the days that count as soon; a day later it gives the states of that day; without `on` every standing is null; "yesterday" and "2025-02-30" answer 422; and with `vendor_standing` replaced by a function that gives a fixed answer the reading follows it. The reading sends one statement more with a day than without, for three vendors and for thirty. In `test_inbox_by_hand.py`: a bill recorded by hand for a vendor in each of the five states that are not good is carried out, and no file under `server/agents/commands/`, nor `handling.py` or `duplicates.py`, imports anything of `vendors`. The page's half, with `readersDay` replaced by a fixed day: the form's choices are asked with `on` that day and no other; with a vendor chosen whose standing is not good, `p.vendor-mark` stands directly after the Vendor field and holds one pill, amber, with the words `standingState` gives, the two that expire soon with the answer's own number of days; the field is described by it and labelled "Vendor" alone; the mark changes with the choice; nothing is drawn for a vendor in good standing, for a null standing and while none is chosen; **Record bill** is enabled as it is without the mark; and the payload sent holds the seven fields and no other.
- **I2-42. What waits has changed.** With `WAITING_KEY` holding an answer and no shell drawn: the key is invalidated once, after the email and the list were asked again, when **Record bill** was carried out in both parts, when its first part was carried out and its second refused, when **Finish this email** was carried out, when **Set this email aside** was carried out, when any of them brought no answer, and when the ledger's command was refused `key_reuse_mismatch`. It is not invalidated when the ledger's command was refused for any other reason, when a form was opened and cancelled, when two emails were called different, or when the page was only read. The page asks nothing for the counts itself.

The bill under an email's key.

- **I2-43. What the runner and the page do not let through.** `server/agents/tests/test_inbox_by_hand.py` and `web/src/pages/InvoiceInboxNextStep.test.tsx`. A manager records a bill from a new email under its key, and the second request is never sent. The test then tries the ways to a second bill of that email that the runner and the page close. The runner: `uncoded_email_ids` does not give the email, and `code_invoice_emails` with the stand-in says "no email to code" and writes no coding and no proposal. The form: the same payload by another person, and another payload by anyone, end `key_reuse_mismatch`. Setting aside ends `bill_recorded`. The email's reading holds that bill as `unlinked_bill`, and `mark_email_recorded` finishes the email with it. The company then holds one bill of that email. On the page, an email that is To decide and holds an `unlinked_bill`, and one a person finished whose proposal waits, each offer **Reject** and no **Approve**, for each of the three roles, and a press of **Reject** sends the rejection as today. The test's `no_claim` says what is not closed, the two orders of Known limits: an approval sent around the page, and a form that was drawn while the email was new.
- **I2-44. One reading of the bill under a key.** `server/agents/tests/test_inbox_by_hand.py`. `bills_under_keys` gives an email its bill where a staff member carried `record_vendor_invoice` out under its key. It gives nothing where the call under the key was an agent's proposal of that command, the system actor's call that was carried out, or a staff member's call of another command, and where the key holds nothing. Asked for five emails, one of each, it sends one statement. For each of the four with no bill: `mark_email_recorded` ends `no_bill`, and its audit entry names no association; `mark_email_set_aside` is carried out; the email's reading sends `unlinked_bill` as null; and `uncoded_email_ids` gives the email where it is new. With the function replaced by one that gives every email one fixed bill, the five places follow it: the handler names that bill, the entry that bill's association, a setting aside ends `bill_recorded`, the reading sends that bill, and the runner gives no email. No other code of the piece reads `command_result`.

## Testing Plan

Each new test carries `protects=`, `fails_when=` and `no_claim=`.

**The server's tests under the gate** (the row `make test` of `CLAUDE.md`).

- Every new server test but those of I2-3 is rolled back: it carries `@pytest.mark.django_db`, commits nothing and starts no thread. It stands in a file that holds rolled-back tests only: the five new files are made so, and the existing files named below are such files today.
- The tests of I2-3 commit. They stand in a file of their own, `server/agents/tests/test_inbox_real_commit.py`, which holds no rolled-back test. They take `django_db_blocker`, make a company of their own with `commit_books`, and leave their rows behind, as `server/agents/tests/test_close_real_commit.py` does.
- The test that holds a thread still blocked after one second uses `STILL_BLOCKED_AFTER`, `thread_for` and `held_for` of `server/ledger/tests/closing.py`, and is marked: `@pytest.mark.serial` directly under a comment that begins `# serial: asserts that a thread is still blocked after one second`. The gate runs it after the side-by-side tests, alone. The gate's own test holds every test of a file that names that constant to the marker (`server/homeagent/tests/test_gate.py:440-446`), so the second test of that file is marked too, under a comment that gives its reason: it commits rows that two threads race for.
- No test is skipped: a skipped test fails the side-by-side gate by its count. No marker is added. A test that fails side by side is a finding: it is made safe in its own file, or reported to the founder's session, and is never run again to get a pass. A test is debugged with `make test JOBS=1`.
- A test that counts statements compares two counts made inside itself, so that it holds on any worker.
- A test of a standing hands in a fixed day, and none reads a date of today (vendor record rule 4).

**Where the tests stand.**

- Server, new files: I2-1, I2-2, I2-4 to I2-7, I2-10, I2-12, I2-44, the server's part of I2-43 and the commands' part of I2-41 in `test_inbox_by_hand.py`; I2-3 in `test_inbox_real_commit.py`; I2-8 and I2-9 in `test_inbox_tables.py`; I2-13 and I2-14 in `test_inbox_duplicates.py`; I2-15 to I2-17 and the reading's part of I2-41 in `test_inbox_next_step_api.py`; I2-39 in `test_inbox_agent_as_it_was.py`, all under `server/agents/tests/`, on the inbox, the fixture world and the canned transport of `server/agents/tests/support.py`, and the vendors of `server/vendors/tests/support.py`, which are used and not changed.
- Server, existing files: I2-11 and I2-18 in `server/work/tests/test_one_rule.py`, with one new helper in `server/work/tests/support.py`; I2-19 in `server/agents/tests/test_runs_api.py`; I2-20 in `server/agents/tests/test_inbox_commands.py`; I2-21 in `server/agents/tests/test_commands.py`; I2-40 in `server/work/tests/test_things.py`.
- Screens, Vitest: I2-22 in `states.test.ts` and `work.test.ts`; I2-23 in `commands.test.ts`, `AuditLog.test.tsx` and `words.test.tsx`; I2-24 to I2-29, I2-42 and the page's parts of I2-41 and I2-43 in the new `InvoiceInboxNextStep.test.tsx`; I2-30 in `AgentRuns.test.tsx`; I2-31 in `look.test.tsx`, `pills.test.tsx` and `words.test.tsx`; I2-32 in `styles.test.ts`; I2-33 in the new `amounts.test.ts`; I2-36 in the new `inboxFiles.test.ts` and in `closeDeskFiles.test.ts`. `web/src/api/commands.typecheck.ts` gains two calls for each of the three commands. A new test whose rows hold a mark finds a row by its `a.row-link`: the helper `rowOf` of `InvoiceInbox.test.tsx:1236-1245` finds the first link to an email's address, which a mark of another row can be.
- Browser: I2-34 in the new file; I2-35 in `zz-look.spec.ts` and `invoice-inbox.spec.ts`.

**Deliberate breaks.** After the tests pass, at least thirty, one at a time, each restored, with the test that caught it; a break no test catches gets a test. Among them, each with the criterion that must catch it:

1. the form's command sent under a key `keyFor` makes, and not the email's (I2-25);
2. `bill_key` made from the email's source key and not its id (I2-2);
3. `mark_email_recorded` naming the vendor's newest bill and not the bill under the key (I2-2);
4. `mark_email_recorded` taking a call the system actor carried out under the key (I2-2);
5. `mark_email_recorded` taking a bill's id from its payload (I2-2, I2-5);
6. the unique key on a handling's email taken away (I2-3, I2-8);
7. a second email allowed to name a bill another names (I2-8);
8. a refusal of the ledger's command swallowed, so that the email is marked recorded (I2-4, I2-26);
9. `not_expense_account` shown as "Could not save. Try again." (I2-26);
10. the page sending `mark_email_recorded` before the ledger's command is answered (I2-25);
11. **Finish this email** sending the ledger's command again (I2-26);
12. the form left offered while a bill stands under the email's key (I2-24);
13. `mark_email_set_aside` carried out for an email that is to decide (I2-6);
14. `mark_email_set_aside` carried out while a bill stands under the email's key (I2-6);
15. a note taken with a reason that is not `other` (I2-6, I2-8);
16. a setting aside that writes a row of a ledger table (I2-6, I2-10);
17. the staff check taken out of a handler, so that the system actor finishes an email (I2-7);
18. `agent_may_execute` left true on `mark_email_set_aside` (I2-7);
19. `read_only` added to a command's roles, and the buttons drawn for a read-only person (I2-7, I2-24);
20. `UPDATE` left granted on `email_handling` (I2-8);
21. the fence left off `different_invoices` (I2-9);
22. a handler that reads an email with the fence set aside, so that company B's is found (I2-9);
23. `email_status` giving `needs_person` to an email a person set aside (I2-11);
24. `emails_with_status("needs_person")` still selecting a finished email, so that Work counts it (I2-11, I2-18);
25. the filter `recorded_by_hand` selecting the approved emails (I2-11);
26. the runner taking up an email a person set aside (I2-12);
27. the rule comparing the whole sender, display name and all (I2-13);
28. the rule reading the number from the coding's proposal (I2-13);
29. the rule finding the number inside another line (I2-13);
30. two emails of two senders with one number marked (I2-13);
31. the database's first reading narrower than the rule, so that a pair is left out of a page (I2-13);
32. a pair a person called different marked again when it is read from the other email (I2-14);
33. `mark_emails_different` taking two emails that are no pair (I2-14);
34. the mark made to refuse an approval (I2-14);
35. the bill of an approved email read as its vendor's newest bill (I2-15);
36. the mark left off the list's rows (I2-15, I2-28);
37. an inactive vendor, and an association with no ledger, among the form's choices (I2-16);
38. a reading that writes an audit entry (I2-17);
39. the run of a finished email still reading "Needs a person" (I2-19, I2-30);
40. "Recorded by hand" drawn amber, and "Set aside" drawn red (I2-22);
41. a new command left out of the table of phrases (I2-23);
42. the form's choices asked when an email is opened (I2-24, I2-25);
43. the email's body not drawn while the form is open (I2-25);
44. the amount sent as dollars, and read with `parseFloat` (I2-25, I2-33);
45. the fund's choice not narrowing the accounts (I2-25);
46. the mark disabling the form's button (I2-28);
47. the mark drawn amber on a finished email (I2-28, I2-32);
48. "Needs a person:" left on its amber ground on a finished email (I2-29);
49. the handling's time cut from its stored text (I2-29, I2-31);
50. a note set as HTML (I2-27);
51. the inbox's browser file put under `web/e2e/` (I2-36);
52. a field of the form filled from the email's labelled lines, or from its coding (I2-25);
53. the result of a finished run's last step written in the page, and not taken from the table of states (I2-30);
54. a line added to the request the runner builds for an email, such as what a person did with another email of its sender (I2-39);
55. the runner passing over an email that nobody has finished (I2-12);
56. a new command left with no rule in `server/audit/things.py` (I2-40);
57. a rule of a new command that sends an email's id on unread, so that a link leads to another company's email (I2-40);
58. `mark_emails_different` naming the other email, and not the one that was open (I2-40);
59. the standing of the form's vendors told against the server's own date, and not the day handed in (I2-41);
60. the form's reading working a standing out by a rule of its own (I2-41);
61. the mark disabling **Record bill**, and a field for the standing added to what is sent (I2-41);
62. the page asking the form's choices with no day, or with a day it read from a clock itself (I2-41);
63. a command of the inbox refusing a vendor that is not in good standing (I2-41);
64. `WAITING_KEY` not invalidated after an email was set aside (I2-42);
65. `WAITING_KEY` invalidated after `record_vendor_invoice` was refused for another reason than `key_reuse_mismatch` (I2-42);
66. the count beside **Invoice inbox** still counting an email a person finished (I2-18);
67. the list reading the vendors of the bills with a statement of its own, so that the vendors are read twice (I2-15);
68. the reason left on the row of an email a person finished, and the bill's amount left off the row of one recorded by hand (I2-15);
69. the mark's link given the class `row-link`, or put before the subject's link (I2-28);
70. the keyboard's place left behind when the form closes (I2-25);
71. a run's handling read with one statement for each run of the list (I2-19);
72. the runner taking up a new email whose bill a person recorded and which does not name it yet (I2-12, I2-43);
73. **Approve** offered on an email that is To decide and holds an `unlinked_bill` (I2-24, I2-43);
74. `mark_email_set_aside` reading the stored result for itself, and taking an agent's proposal under the key for a bill (I2-44);
75. `unlinked_bill` sent for a call the system actor carried out under the key (I2-44);
76. the form left open, with its button to press, after `key_reuse_mismatch` on an email that then holds a bill (I2-26);
77. `mark_emails_different` sent on the first press (I2-28);
78. the mark saying that the two emails are likely the same invoice (I2-28);
79. `waits_for_a_person` saying that an email to decide waits (I2-6);
80. the two new statuses put before `rejected` in `EmailStatus` (I2-22; the test reads the generated schema, so it catches the break once `make types` has run);
81. the migration made to change a row of `invoice_coding`, as by a column with a default (I2-37; caught by `make check-prod` alone, and by no test of `make check`);
82. a command other than `mark_emails_different` made to ask the rule of the mark, as a setting aside that refuses an email with no possible duplicate (I2-14);
83. **Finish this email** left off an email that holds an `unlinked_bill` once its proposal was rejected, and `mark_email_recorded` made to refuse an email that is not new or needing a person (I2-24, I2-5).

Estimate: about 100 server tests, about 65 Vitest tests, one new browser file of one test, one new test of photographs, and the edits rule 4 lists, which are about ninety-five places in twenty-three files.

## Shared files this piece may change

This list is closed. The files `b1` changed too hold its lines on `main`: this piece adds to them as they stand.

| Path | What changes |
|---|---|
| `server/agents/models.py` | the two models, with their constants |
| `server/agents/migrations/0006_inbox_next_step.py` | new: the migration of part 6, which the founder allows by this spec. No other file of a `migrations/` folder |
| `server/agents/commands/__init__.py` | the three names, and the count in its docstring |
| `server/agents/api.py` | `EmailStatus` with seven values and `EmailListStatus` with those and `waiting`; `email_status` with what a person did as its first value, and its four callers; `emails_with_status`; the list's `possible_duplicates`, its two widened names and its statements; the four names of one email, `duplicate_details` among them; `GET /api/bill-options`; `RunOutcome` and `RunTask` with two values more each, the one step, the list's statement for the handlings and one more value of `run_detail`. `EMAILS_NOT_FINISHED` and `emails_not_finished` are as they are, and so is everything of the questionnaires, the drafted reports and the runs of the two other agents |
| `server/agents/invoice.py`, `server/agents/management/commands/code_invoice_emails.py` | `uncoded_email_ids`, with the import of `server/agents/handling.py` it needs; and in the command its docstring and its `help`, which say which emails it codes. Nothing else of either |
| `server/audit/things.py` | three names more in `RULES`, each with the rule `log_invoice_coding` has, and the name of that one function where the build gives it one that fits four commands. Nothing else |
| `server/conftest.py` | the three commands at the end of `build_company`, `set_aside_email_id` in `CompanyData`, and the docstring of `two_companies`, which the founder allows by this spec |
| `server/tenancy/tests/test_fence.py` | the two tables, the six references and the counts rule 4 lists. No other file under `server/tenancy/` |
| `server/ledger/tests/test_document_tables.py`, `server/ledger/tests/test_database_rules.py` | three statements that truncate a bill with what references it, two in the first and one in the second, each with its comment, as rule 4 gives them, which the founder's session allows by this spec. No other line of either, and no other file under `server/ledger/` |
| `server/world/tests/loading.py`, `server/agents/tests/test_commands.py`, `test_tables.py`, `test_api.py`, `test_runs_api.py`, `test_inbox_commands.py`, `server/work/tests/support.py`, `test_one_rule.py`, `test_things.py` | the edits rule 4 lists, and the new tests. `test_runs_api.py` and `test_inbox_commands.py` gain tests and no line they hold changes; `support.py` gains one helper |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types` |
| `web/src/api/commands.typecheck.ts` | two calls for each of the three commands, and a line of its head comment |
| `web/src/states.ts`, `web/src/states.test.ts` | an email's two states; the edits rule 4 lists |
| `web/src/commands.ts`, `web/src/commands.test.ts` | the three rows; the edits rule 4 lists |
| `web/src/work.test.ts` | the statuses of an email in the generated schema, at the two places rule 4 gives, and nothing else. `web/src/work.ts` is not changed |
| `web/src/pages/InvoiceInbox.tsx` | as part 8 says |
| `web/src/pages/AgentRuns.tsx` | two tasks in `TASKS`, and their result in `resultText`, whose first words come from `web/src/states.ts`. Nothing else |
| `web/src/styles.css`, `web/src/styles.test.ts` | new rules for the form's card, the mark of a possible duplicate, the question before two emails are called different, the next step, the list of a recorded bill and the mark beside the vendor, for a screen and for paper, with no colour and no value added. No rule that exists is changed, and the card's rule is its own, so no digest of packet rule 2 moves |
| the existing tests of the screens and the browser files rule 4 names | as rule 4 says |
| `Makefile` | one line at the end of `check`, as part 10 gives it. No line it has is changed |
| `scripts/check_prod.sh` | the four readings of part 10 and the one step that takes the agents' app back and forward, with the comments above them |
| `docs/hosting/railway.md` | one line more in the walk of section 7, for what a visitor finds in the inbox, and nothing else |
| `docs/progress/i2-a-next-step-in-the-inbox.md`, `docs/decision-logs/0065-i2-choices.md` | new, the build's own |

New: `server/agents/handling.py`, `server/agents/duplicates.py`, `server/agents/commands/mark_email_recorded.py`, `mark_email_set_aside.py` and `mark_emails_different.py`; the six new server test files; `web/src/amounts.ts`, `web/src/amounts.test.ts`, `web/src/pages/InvoiceInboxNextStep.test.tsx`, `web/src/inboxFiles.test.ts`; `web/playwright.inbox.config.ts` and `web/e2e-inbox/inbox-by-hand.spec.ts`. And one more that the build may make: `web/src/pages/InvoiceInboxNextStep.tsx`, for the page's new parts (part 8). It is a file of a page: `web/src/states.test.ts:340-349` reads every file of `src/pages`, so the words no page may write are none it may write, and it holds no state's class.

Not changed, and this list is closed too:

- `server/actions/registry.py` and every other file under `server/actions/`, its tests among them: `CONTROL_COMMANDS` holds the nine names it holds, and `server/actions/tests/test_registry.py` and `test_agents.py` pass unchanged.
- `server/tenancy/` but for `tests/test_fence.py`; `db/`; every `migrations/` folder but for the one new file.
- `server/work/items.py`, `server/work/api.py` and every test under `server/work/tests/` but `test_one_rule.py` and `test_things.py`, with the one helper of `support.py`.
- `server/ledger/`, with `record_vendor_invoice.py`, `posting.py`, `models.py`, `status.py`, `api.py` and every test but the three statements of `tests/test_document_tables.py` and `tests/test_database_rules.py`; `server/vendors/`, with `standing.py`, `settings.py` and every test; `server/packets/`, `server/audit/` but for `things.py`, `server/portal/`, `server/documents/`, `server/accounts/`, `server/homeagent/`.
- Of the agent: `server/agents/model.py`, `grading.py`, `evalrun.py`, `prices.py`, `spend.py`, `record.py`, `files.py`, `tracing.py`; `server/agents/commands/receive_invoice_email.py` and `log_invoice_coding.py`; `server/agents/management/` but for the two sentences named above; `server/world/mail.py`, `server/world/demo.py` and `server/world/params.py`; `docs/evals/`; and `var/model-spend.jsonl`. Of `server/agents/tests/`, every file but the five named and the six new ones.
- The other agents' modules, `server/agents/close_api.py` and `tests/support.py`.
- `scripts/` but for `check_prod.sh`; a Compose file; a `Dockerfile`; `server/pyproject.toml`, `server/uv.lock`, `web/package.json` and its lock file.
- `web/src/App.tsx`, `web/src/shell/`, `web/src/idempotency.ts`, `web/src/times.tsx`, `web/src/today.ts`, `web/src/dates.ts`, `web/src/money.ts`, `web/src/work.ts`, `web/src/things.tsx`, `web/src/test/`, `web/vite.config.ts`; every page but the two named and the one new file, with its test, but for `AuditLog.test.tsx` at the three places of rule 4; `web/playwright.config.ts`, `web/playwright.close.config.ts` and `web/e2e-close/`; `web/e2e/zz-vendor-choice.ts`, `web/e2e/zz-vendor-records-file.ts` and every file under `web/e2e/` but the four rule 4 names.
- `docs/design/look.html`; every spec; `CLAUDE.md`.

## Rules for this piece

1. The ledger's command is called and not changed, and gains no field. No code of this piece calls a handler of the ledger, writes a ledger table or an audit entry, or runs a command but through `execute`. The ledger rules of `CLAUDE.md` bind: the bill a person records is an entry that balances, in its fund, in an open month, by that person, through `record_vendor_invoice`. No test of a ledger rule is weakened or skipped. Three statements of two of the ledger's tests name a table more, as rule 4 gives them, and hold what they held; no other line of a test of the ledger changes.
2. Nothing stored is changed or deleted. The piece adds two tables and writes new rows. If it seems to need a column on a table that exists, a change to a command that exists, or a file under `server/actions/`, `server/tenancy/`, `server/vendors/` or `db/`, stop and report.
3. One rule, one place (work rule 2). An email's status is `email_status` and `emails_with_status`. The key is `bill_key`. The bill under an email's key is `bills_under_keys`. The rule of the mark is `server/agents/duplicates.py`. Whether an email led to a bill is `bill_of_email`. What a command names is `server/audit/things.py`. A vendor's standing is `server/vendors/standing.py`, on a day handed in. No page and no other module works one of these out again. Two places write a part of the status's rule themselves, since neither may import `server/agents/api.py`, and each is held to the rule by a test: the runner's `uncoded_email_ids` (I2-12) and `waits_for_a_person` of `server/agents/handling.py` (I2-6).
4. An existing test is changed only in the places below, each change listed in the progress file with its file, line and reason; any other change to an assertion, a query or a stub of an existing test is a reason to stop and report. No test is weakened, skipped or deleted. A test that held a list holds the new list whole. Lines are `main`'s at `6b99d30`; a place a later commit moved is found by what it holds. The reasons: **(a)** an answer holds a name more; **(b)** an email has two states more; **(c)** the fixture holds a second email, three commands more and two tables more, which reference an email and a bill; **(d)** the agents' app has three commands more; **(e)** `email_status` takes what a person did as its first value; **(f)** a row of the inbox can hold a second link; **(g)** `make check` has one line more; **(h)** an email that waits offers its next step.
   - `server/tenancy/tests/test_fence.py`: `:34-58` (c: the comment says 52, and gains lines for the 50th to the 52nd command); `:63` (c: 52 for 49); `:64` (c: 54 for 51); `:106-109` (c: `inbound_email` holds 2, and the comment says why); after `:155` (c: `email_handling` and `different_invoices`, one row each, under a comment); after `:270` (c: the six references of part 6, under a comment).
   - `server/world/tests/loading.py`: after `:185` (c: the two tables, with no row).
   - `server/agents/tests/test_commands.py`: `:30-41` (d: three rows more in the table of roles); `:52-69` (d: the test's name and its words say ten; three lines hold that the new ones are no control commands, and three that each has `agent_may_execute` false); `:93-101` (d: the three names in their places in the list); `:521` (c: company B holds 2 emails).
   - `server/agents/tests/test_tables.py`: `:100` (c: company A holds its two emails and its one coding); `:198` (c: the statement names `email_handling` and `different_invoices` as well, and still ends at the trigger of `inbound_email`); the comment at `:207-208` (c: an email is referenced by its coding and by what a person did with it). The app role's test (`:91-126`) is not changed but for `:100`, and its statements at `:105-111` stand; `:199` and `:209-213` are not changed.
   - `server/ledger/tests/test_document_tables.py`: `:273-274` (c: the statement names `email_handling` as well, and its comment says so); `:277-280` (c: the same). Each still ends at a trigger and is held to "is append-only". `:99-100` and `:288-301` are not changed.
   - `server/ledger/tests/test_database_rules.py`: `:342-351` (c: the statement of ten tables names `email_handling` as well, and its comment says that the inbox's handling references `vendor_bill`; it still ends at a trigger and is held to "is append-only" by `:357-361`, which do not change). `:352-355` and `:362-390` are not changed.
   - Those three, at `test_document_tables.py:274`, `:277-280` and `test_database_rules.py:347-351`, are every statement of the server's tests that truncates `vendor_bill` and is held to a trigger's error. Every other statement that names `vendor_bill` passes as it is: `test_document_tables.py:99-100` (the app role, refused for its permission), `:297-298` and `test_database_rules.py:375-378`, `:380-383`, `:384-388` (held to any error of the database), and `server/ledger/tests/test_vendor_payment_tables.py:201` (`CASCADE`, where the first table named fires first).
   - `server/agents/tests/test_api.py`: `:82-85` (c: the fixture's second email stands before its first in the ids); `:86-93` (c: `set_aside` before the last status); `:94-106` (a: `possible_duplicates`, empty); `:127-129` (c: the same in the order of the paged list); `:172-180` (a: `bill_key`, and `handling`, `unlinked_bill` and `duplicate_details` with nothing in them); `:256` (c: 7 for 6); `:275` (c: the two ids of company A, the second email's first). In the test of `status=waiting`: `:313` (the comment says seven emails); `:330-340` (a); `:349-364` (b, c: 7 for 6, and every email is under one of five: `waiting`, `approved`, `rejected`, `recorded_by_hand` or `set_aside`, the fixture's second under the last); `:369-371` (c: the fixture's two). In the test of a row's four names: `:480` (the comment says eight emails); `:508` (c: 8 for 7); `:565-567` (e: the function put in its place takes three values). Not changed: `:29`, `:107-113`, `:148-154`, `:324-329`, `:347`, `:377-435`, `:509-560` and `:580-681`.
   - `server/work/tests/test_one_rule.py`: `:46` (b: seven statuses); `:164-174` (b, c: the words of the test: nine emails, one in each of the seven states and the fixture's two); `:175` (b: the test makes the two finished emails as well, by the new helper); `:180` (b, c: 9 for 6); `:210-222` (e: the function is asked with the kind of each email's handling as well, read from `email_handling`); `:357-359` (e: the function put in its place takes three values). `:416-445` is not changed.
   - `server/work/tests/support.py`: no line changes. `emails_in_every_state` (`:168-195`) stays as it is, since three other test files count the work it makes; one new helper after it makes an email recorded by hand and one set aside.
   - `server/work/tests/test_things.py`: in `test_an_entry_of_every_command_names_what_the_table_states`, before the two lines that hold the entries to the table (`:1439-1440`), an entry of each of the three commands, each kept with `did` and with what the table states for it (d). They need rows the test does not make today, and each of those is made through `_call` (`:83-91`), since `did` takes a command's name once (`:834-840`): a second email of the first one's sender and number, for `mark_emails_different`; and a call of `record_vendor_invoice` under an email's key, for `mark_email_recorded`. `test_the_rule_holds_every_command` (`:152-178`) is not changed.
   - `web/src/states.test.ts`: `:61-67` (b: two rows more); `:209` (b: 61 for 59); `:302`, `:310-322` (b: thirteen pairs); `:379-380` (b: "Recorded by hand" among the words no page writes).
   - `web/src/work.test.ts`: `:210-218` (b: `recorded_by_hand` and `set_aside` after `rejected`, before `waiting`); `:227-237` (b: the seven, in that order, for a row and for an opened email, and the comment at `:227-228`, which says that an email keeps the states it had). `:219-226` and `:238-245`, the questionnaires', are not changed.
   - `web/src/commands.test.ts`: after `:156` (d: the three rows); `:276` (d: 50 for 47); `:310` (d: the comment); `:312`, `:340`, `:371-372` (d: 54 for 51); `:373` (d: 108 for 102).
   - `web/src/pages/AuditLog.test.tsx`: after `:131` (d: the three phrases in their places, A to Z); `:276` (d: 55 for 52); `:477` (d: the comment).
   - `web/src/words.test.tsx`: `:107` (d: the comment); `:110`, `:158`, `:198` (d: 54 for 51); `:241`, `:254` (d: 108 for 102); `:257` (d: `8 + 55`); `:1244-1256`, `:1260-1286` (a); one page more after the inbox's (`:1238-1295`), a finished email open; its name after the inbox's in the list (`:1774`); `:1798` (12 times of day for 11).
   - `web/src/pages/InvoiceInbox.test.tsx`: `:40-52` (a: the email a test makes holds `possible_duplicates`, empty); `:79-101` (a: the detail a test makes holds the four new names, `duplicate_details` empty among them); `:364-373`, `:846-857` and `:1033-1041` (b: two choices more, each with its stored value), with the words "seven" and "six" of the comments at `:1019`, `:1032` and `:1052`. Not changed: `:205-288`, `:1236-1245`, `:1250-1381` and `:1386-1536`.
   - `web/src/look.test.tsx`: `:688-700`, `:720-760` (a); `:762` (the line `protects=` names this spec); `:781-787` (b: two choices more); `:874-889` (h: the email that needs a person, drawn for the admin, ends with "Record the bill by hand" and "Set aside").
   - `web/src/pills.test.tsx`: `:209-219`, `:240-245` (a); `:220-226`, `:259-265` (b: seven states, the two new ones with their pills, each with a handling in its answer), with the comments at `:205-207`.
   - `web/src/pages/AgentRuns.test.tsx`: `:659-673` (b: two pairs more, and the comment says thirteen); `:743` (b: six rows of the invoice agent for four).
   - `web/src/closeDeskFiles.test.ts`: `:72-77` (g: the four lines it holds are followed by the inbox's run, so it holds the last five); `:78-80` (g: three runs of the browser for two); and its comments at `:37-39` and `:64-65`, where they speak of the last lines.
   - `web/e2e/invoice-inbox.spec.ts`: `:91-93` (f: the proposed email is opened by its subject's link, `a.row-link`, since its row now holds a second link).
   - `web/e2e/zz-look.spec.ts`: `:258` (f: the same, for the approved email of `13`); `:883-922` and `:1001-1017` (a, b: the emails of `40` hold `possible_duplicates`, and one of each of the seven states); four names more in `NAMES` (`:50-116`), after `b1`'s; the count and the numbers in its head comment (`:13-40`): sixty-nine screens, thirteen of them on a telephone, and `68` to `71` named; and the new test before its last (`:1869`), after `b1`'s. `:1417-1418` is not changed: the first row is the third email's.
   - `web/e2e/zz-rows.spec.ts`: `:243` (f: the subject's link of each row that needs a person).
   - `web/e2e/zz-waits-first.spec.ts`: `:213-217` (f: the subject's link of the marked row). `:462-464` is not changed.
   - `server/work/tests/test_waiting.py`: `:259` (c: the company's finished invoice emails, `(EMAILS, 3)` for `(EMAILS, 2)`, since the fixture sets one email aside. This spec did not see that line: the build stopped on it, the founder's session allowed the one edit on 2026-11-29, and the line was added here at the merge).
5. The look rules bind. No colour is written outside the first block and no value is added to it; no image, font or icon file; a state is a pill by the table of the look spec, which `web/src/states.ts` holds, and a sentence is none; a table stands in a card that scrolls sideways; nothing the server sends is set as HTML; a form stands behind its button and moves the keyboard's place (rule 14); a mark widens nothing (rule 15). The words change by parts 5 and 8 and no other word of any page changes.
6. Bills page rule 1 binds the form: a page that sends two commands sends them one at a time, sends the second only when the first is answered, and sends nothing after the page is left. After a command with no answer nothing more is sent until the email has been asked again.
7. An email's text is data. The body is shown as text beside the form, and a person types from it. No code reads it but the one rule of the mark, which reads the sender's address and one labelled line. One command, `mark_emails_different`, asks that rule whether its two emails are a pair; no other command reads it, the ledger's never does, and nothing the rule reads is stored, sent on or handed to a model. What a person types becomes the bill's own text, and report rule 4 holds for it as for every bill: it is stored and shown as text, and no code reads it for anything else.
8. Every query runs inside the company's fence and filters by nothing of its own to keep companies apart. The readings read: they write nothing and take no lock. A name is sent only for a row that was read inside the fence.
9. The files under `web/e2e/` issue none of this piece's commands. The file that does stands in `web/e2e-inbox/`.
10. No model is called. Every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell. The build opens no line of `test`, `holdout-a` or `holdout-b` of the golden file.
11. A standing warns and never blocks (vendor record rule 6). It is told on a day the page hands in, and no code of this piece reads a date of today. A page test puts a fixed day in the place of today by replacing `readersDay`.
12. Made-up data only, addresses at `example.com` only, and nothing copied from another product.
13. Choices this spec leaves open go in `docs/decision-logs/0065-i2-choices.md`. Progress goes in `docs/progress/i2-a-next-step-in-the-inbox.md`: every line of this spec the builder found otherwise, the edits made to existing tests with their lines, the paths changed, the inbox's text in `look.test.tsx` line by line against the text before, the deliberate breaks, what was looked at in the photographs, the number of statements the list and the runs' list asked before and after, the lines of `server/agents/invoice.py` and of `code_invoice_emails.py` that differ from the commit the branch was cut from, what was not verified, and the text proposed for `CLAUDE.md`.

## Known limits accepted for this piece

- **A bill can stand before its email names it.** The two requests are two transactions. Between them, and where the second fails, the bill is in the books and the email still waits, with **Finish this email**. Nothing on Work says which of the emails that wait is such an email.
- **The form starts empty.** A coding that needs a person holds a reason and nothing the agent read, and a new email has no coding. The person types all eight fields from the email beside the form, also where the agent had read most of them before it stopped.
- **While the form is open the list is not drawn**, and the open form is not in the address. A person who loads the page again finds the email with no form, and what was typed is gone.
- **The standing is of the reader's day, and of the form alone.** The mark says how the vendor stands on the day of the person's own clock, not on the invoice's day, and the choices are read once, when the form opens. The list, the opened email and a recorded bill show no standing: the Bills page shows it on the bill's row.
- **Two of `u5`'s four names mean a little more.** The row of an email recorded by hand holds the bill's association, vendor and amount under headings that elsewhere hold what the agent found, and the row of an email a person finished holds no reason.
- **The agent is held to a fixture set.** The test that the agent is sent what it was sent runs a small set in the golden file's form, with canned replies. No test runs a set of the real golden file, and no line of the three sets of 500 is opened. That the real sets would be sent the same follows from the code that builds a request, which is not changed, and is not measured.
- **No vendor is added from the inbox.** An email from a sender in no vendor's record is recorded against a vendor that is on file, or set aside. No screen adds a vendor.
- **An association with no ledger cannot be chosen.** Its email waits, or is set aside.
- **A rejected email stays finished.** It gets no form: a person decided it. Recording it by hand after a rejection is a later piece. It offers **Finish this email** only where a bill was already recorded from it by hand, before it was rejected.
- **Nothing is undone.** An email that was set aside stays set aside, a pair that was called different stays so, and a bill that was recorded stays in the books: a correction is a reversing entry, which no screen posts. An email set aside by mistake can be taken in again under another source key, where a command of the server is at hand; it is then marked as a possible duplicate of the first. Calling two emails different asks before it sends, and is then for good.
- **What the key holds, and no more.** One call of `record_vendor_invoice` is carried out under one email's key, so the form records at most one bill of an email. `record_vendor_invoice` can still be called through the API under any other key, as today, and an email's approved proposal is a bill of its own path. The ledger's command knows nothing of an email. Across the two paths the only thing that refuses is the ledger's key on a vendor's invoice number.
- **One email can still lead to two bills, in two orders.** The runner does not take up an email from which a bill is recorded, and a page that is drawn after such a bill offers no **Approve**. That is what this piece closes. Two orders stay open, and each needs the agent to code a new email while a person's form or page for that email stands open, which can be minutes and not seconds.
  - **An approval sent around the page, after a bill was recorded by hand.** The agent's proposal of the email waits, and a person records the email's bill by hand. An approval of that proposal is then sent through the API, or from a page that was drawn before the bill was recorded and still shows **Approve**. `approve_proposal` is the action layer's and is not changed: it is carried out.
  - **A form drawn while the email was new, sent after the email was approved.** A person opens the form on a new email. The agent then codes the email and another person approves that coding, which records a bill. The first person's form is still open and sends: `record_vendor_invoice` is carried out under the email's key, which is free, and `mark_email_recorded` after it, which asks nothing of the email's status. No call goes around a page.
  - **What refuses, and what a person then sees.** In both orders the ledger's key refuses the second bill where its vendor and its number are the first one's: the call ends `duplicate`, and the form says so. Where the agent's vendor or number is not what the person typed, both bills are recorded. A person then sees two bills in the association's list that came of one email: of one vendor with two numbers, or of two vendors. They are never two bills of one vendor with one invoice number, which the ledger does not hold. Nothing on the Bills page marks them: the mark of a possible duplicate stands on emails, where two emails match, and not on bills. The email reads "Recorded by hand" and names the bill a person recorded, and under "Coding" it still shows the agent's proposal, approved, with the other bill's vendor and number. A person who sees both there corrects the books by hand: no screen removes a bill.
- **A key that holds something else.** `key_reuse_mismatch` says that the email's key holds another call. Where that call is no bill a person recorded, as a call someone sent through the API under the key's text, the email still offers the form, and every press of **Record bill** is refused the same way. Such an email can be set aside and cannot be recorded by hand. No screen makes such a call.
- **Set aside while a bill is recorded.** Two people who act on one email in the same moment, one setting it aside and one recording its bill, both succeed. The email reads "Set aside" and says that a bill was also recorded from it.
- **A new email finished while the runner codes it.** The runner passes over a finished email, and one with a bill under its key, when it chooses, and does not look again when it writes. An email a person finishes while its model call is on its way ends with a coding, and with a proposal where the agent coded it. The email reads as the person left it and is counted beside the inbox no more; the proposal waits on Work, and its page offers **Reject** and no **Approve**. Where the person's second request failed meanwhile, the email reads "To decide" with the bill, **Finish this email** and **Reject**; and where that proposal was then rejected or approved, the email still offers **Finish this email**.
- **The reading of one email asks once for each possible duplicate**, to find the bill the other led to. No test bounds it: an email has few.
- **The mark is exact, and says so.** The rule needs the line "Invoice number:" in the body, in those letters, an equal number and an equal sender's address. A number written another way, in the subject alone or in an attachment, is not read. An invoice sent again with a changed number, from a second address, or forwarded by a manager is not marked. Matching on the amount and the day as well is not in this piece. So the mark says "Possible duplicate" and what matched, and never that two emails are one invoice: two invoices of one vendor that carry one number by the vendor's mistake are marked too.
- **The mark warns.** A person can approve a proposal or record a bill with the mark standing, and the same vendor's same number is the only thing the ledger refuses. Two emails of one invoice coded to two vendors, or with two numbers, can become two bills.
- **The pairs are found when a page is read.** The list reads the company's emails of the page's senders to find them, and no key is stored. Nothing was measured on a mailbox of years; the build records the statements one read asks. In a development database that an eval has taken its emails into more than once, those emails pair up, each naming every other.
- **Who and when.** A finished email names the person who finished it and the time of that. Where another person recorded the bill earlier, the bill's own entry names that person, and the email does not.
- **An entry of the Audit log names one email.** For two emails called different it is the one that was open; the other's id is in the entry's payload. An entry of the bill itself names the bill and has no link, as every bill's does.
- **The agent's proposal of these commands has no page.** No runner proposes one. If one ever did, the proposal would wait on Work, named by its email, with no page that decides it.
- **A person may choose any expense account**, the bank's fees among them: the ledger's command allows each.
- **The amount has one form.** Dollars and cents with a point; another way of writing is said to be no amount.
- **Work and the Agents page show no mark**, and a run's trail does not hold the person's commands, which stand in the Audit log.
- **The demo's days are of 2025.** A bill recorded by hand on the hosted demo must be dated in an open month of its association, March 2025 for Taylor Homeowners Association.
- **No browser test opens the form under print media**, and printing the inbox is not designed. How the page looks is judged from the photographs, in Chromium only.

## Rollback Plan

Revert the merge, and take no migration back. The two tables and their rows stay, unread. Taking `0006` back, with `migrate agents 0005_close_desk`, is no part of a rollback: it drops both tables with every row they hold, which the triggers do not stop, so it would discard what people recorded, every handling and every pair, without a word. The one place it is run is the throwaway stack of `scripts/check_prod.sh`, where both tables are empty (part 10). A copy that is rolled back keeps the tables until a later migration, written for that, removes them. A bill a person recorded stays in the books, right by itself. An email a person finished reads again as it read before, "Needs a person" or "New", and Work and the count beside the inbox count it again: the code that is left does not read `email_handling`. The runner would then take up a new email a person had set aside. The key of the ledger's command stays taken, which nothing reads after the revert. The four statements of the three tests that truncate go back to what they were with the revert, and pass: a test database is built from the tree's migrations and has no such table. A hosted copy, and a development database that was not reset, then hold `agents.0006` as applied with no file for it, which Django passes over, and the two tables stay there unread. Nothing truncates a bill or an email on such a copy.

## Effort Estimate

About eight days, as one piece. It is two pieces' worth of work under one name, finishing an email and the mark of a possible duplicate, with two riders, the vendor's standing in the form and the step on the Agents page; decision `0058` put them together, and they stay together.

- The tables, the migration, the three commands, the one reading of a bill under a key, the rule of the status and their tests: a day and a half.
- The rule of the mark, the two readings with their statements, the form's choices with the vendor's standing, the runs' step, the rules of what a command names and their tests: two days.
- The page, with its form, the state between the two requests, the refusals, the question before two emails are called different, the marks, the finished email and their tests: two days.
- The fixture's second email and the edits to existing tests, about ninety-five places in twenty-three files: a day.
- The browser file, the four photographs, the step of `scripts/check_prod.sh`, the eighty-three deliberate breaks, the two gates from a clean state and the progress file: a day and a half.

The earlier figure of five days counted neither the breaks nor the gates' own time. No paid call.

## Out of Scope

- Attachments, and a picture of the invoice: the email's text is what the product holds.
- Changing or deleting a bill once recorded, undoing a setting aside, and a reversing entry from a screen.
- An agent that proposes to set an email aside, or to record a bill it could not code.
- How many days an email has waited, and due days, the field **Due** of the form among them (`w1`).
- Each agent's own record (`n1`).
- Adding a vendor, matching a sender to a vendor on file, and recording a bill for an association with no ledger.
- A form for a rejected email, and editing the agent's proposal before it is approved.
- Filling the form from the email's text by code, and storing what the agent read of an email it handed over.
- Near duplicates: a changed number, another address, the amount and the day; holding a marked email back until a person has chosen; and showing a pair as one row.
- A stored key or an index for possible duplicates.
- Refusing the approval of a proposal whose email already led to a bill: `approve_proposal` and `server/actions/` are not changed.
- A mark on Work or on the Agents page, and a count on each choice of **Status**.
- A vendor's standing anywhere in the inbox but beside the vendor chosen in the form, a standing told on the invoice's day, and anything a standing would hold back.
- The open form in the address.
- Any change to `record_vendor_invoice`, to `server/actions/`, to `server/vendors/`, and to `CLAUDE.md`, which is the founder's.

## Related

- `docs/decision-logs/0058` (the nine pieces of the research; this is piece 4)
- `docs/specs/m4-1-invoice-agent.md` (the emails, the codings, the stand-in, the demo's emails)
- `docs/specs/m1-3-owner-vendor-ledgers.md`, `docs/specs/m1-6-vendor-payments.md` (`record_vendor_invoice`, the Bills page)
- `docs/specs/m0-2-actions-audit.md` (commands, keys, levels, proposals)
- `docs/specs/u3-one-set-of-words.md`, `docs/specs/u4-what-waits-first.md`, `docs/specs/u5-rows-that-name-the-thing.md` (the words, the address of an email, the rows, what a command names, the counts)
- `docs/specs/v2-vendor-records.md` (a vendor's standing, the day a page hands in)
- `docs/specs/b1-the-boards-monthly-list.md` (on `main` before this piece; six files hold lines of both)
- `docs/specs/m2-2-work-in-view.md`, `docs/specs/c1-agents-in-view-and-small-repairs.md` (the work items, the runs)
- `docs/specs/m4-5-1-close-desk.md` (a browser file that runs after the others, by a config of its own)
- `docs/specs/d1-look-of-the-screens.md` (the pills, the inbox's cards, the photographs)
- `docs/specs/g1-server-tests-side-by-side.md` (the gate), `docs/specs/h1-demo-hosting.md` (a release)
- The research of 2026-11-28, outside the repository: `homeagent-research/reports/Homeagent staff screens improvements.md` and the notes it rests on

## Amended after the merge

Settled by the founder's session on 2026-11-30, with the merge of `docs/specs/w1-when-it-is-due.md`.

1. **Part 10 and I2-37, the step that takes the migration back.** The step of `scripts/check_prod.sh` that took the agents' app back to `0005_close_desk` and forward again was taken out. It ran for the release that carried `0006`, which the hosted copy holds since 2026-11-29, and that release read healthy. Taking one migration of an app back takes every later one back with it, so from `0007` on the step dropped what the demo's later steps stored. The four readings of the inbox in that script stand. Inbox rule 10 of `CLAUDE.md` says the same.
