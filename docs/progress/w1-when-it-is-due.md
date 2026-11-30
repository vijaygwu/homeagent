# Progress: when it is due (`w1`)

Spec: `docs/specs/w1-when-it-is-due.md`. Branch: `w1-when-it-is-due`, cut from `main` at `10021f4`. Worktree: `/Users/vraghavan/homeagent-w1`, Compose project `homeagent-w1`. Choices the spec left open: `docs/decision-logs/0066-w1-choices.md`.

## Where it stands

Built, on 2026-11-29 and 2026-11-30. Every acceptance criterion W1-1 to W1-44 is shown by the test it names, but for one clause of W1-38, which finding 1 says; the sixty-seven deliberate breaks were made and seen caught; and from a clean state `make check` and `make check-prod` exit 0 on `0d1d082`. The commits after it change this file alone. Nothing is pushed and nothing is merged. Three findings are said first below.

## Findings, first

Nothing stopped the build. Three things the founder's session should read before the rest.

1. **The confirmation to pay did not fit its card as the spec draws it.** The spec's part 11 says the confirmation's table "has five or six columns and room for one more", and W1-38 holds it inside its card at 1440px at its widest. Built so, two bills paid by bank transfer with the mark of a vendor beside its name made a table of 1,183px in a card of 1,114px: the column **Due** is 125px, and without it the table was 1,058px. I did not stop: the gate cannot pass with that table as it was. One rule of the style sheet, `.confirmation-bills td:first-child`, now lets the vendor's cell alone break, so a vendor's mark stands beside the name while there is room and under it where there is none; the table is then 1,114px in its card. This gives up W1-38's "that vendor's mark beside its name" at that widest case, and look rule 15's "beside the name in the confirmation" where there is no room. The other ways, and why they were not taken, are in decision log `0066`, item 34. The founder's session may want another way.
2. **`scripts/check_prod.sh` takes the agents' app back to `0005_close_desk` and forward again, which `i2` built and this spec did not know.** That step is not among the lines this piece may change, and it was not changed. With this piece it also takes `0007_questionnaire_return_by` back, which drops the four columns with the values the demo's 62nd step stored, and applies it again, after which they read null. The script's readings of the questionnaires stand before that step, so they hold, and the gate passes. But a stack kept with `KEEP=1` shows the demo's third questionnaire with no return-by day and no contact, and the script's comment, "Here both tables are empty … so nothing is lost", is no longer the whole truth. What would put it right is one of: the step takes the app back and forward before the readings; or it goes back to `0006_inbox_next_step` only where a later piece's columns hold values. Both are lines of `scripts/check_prod.sh` outside this piece's list.
3. **Break 43 is not caught "by the button at 1440px".** With a cell of its own for the due day the test that holds a marked row's button inside the card (`web/e2e/zz-vendor-records.spec.ts`) passed: a cell more makes the description narrower and not the table wider. The break is caught by the page test of W1-29 and by the new browser file, at where the parts of the due day stand.

Rule 6 of the task asks where `i2` as built differs from what this spec took from its spec in a way that changes what is to be done. Item 2 above is the one place. Two smaller ones changed nothing that is to be done: `i2`'s function that sends the ledger's command threw the command's result away, and now keeps the bill's id, which the third command needs; and `i2`'s test of the recipe's last lines held the inbox's run as the very last line by an index, which is now the last but one.

## Steps

Each is a commit of the branch, oldest first.

| Commit | What |
|---|---|
| `91588d0` | the four columns of `lender_questionnaire`, the migration `agents/0007_questionnaire_return_by` as the spec writes it, and the four optional fields of `receive_lender_questionnaire` with the serializer that leaves them out of what is stored when they are not given |
| `ae162f3` | `VendorBillDueDay`, the migration `ledger/0008_bill_due_day` as the spec writes it, `server/ledger/due.py` and `record_vendor_bill_due_day` |
| `70c6bfd` | the bills list's `due_date`, `due_stored`, two orders and two cursors; the summary's `on` and `overdue`; `page_due_first`, the questionnaires' `return_by` and `contact`; `default_terms_days`; Work's `due` and its orders; the rule `_a_bill_due_day` |
| `6877c4e` | the fixture's 53rd command, `seed_lender_return_by`, the demo's 62nd step, `load_demo`'s docstring and `help` |
| `c8fe0f8` | `web/openapi.json` and `web/src/api/schema.d.ts`, by `make types` |
| `5fac560`, `f46574b`, `2468fb5`, `ab57572`, `c927b51`, `0d5bae8` | the five new server test files |
| `98757aa`, `045c9cb`, `d03317b`, `2eaf48c`, `cfa1ec3`, `3cd9625`, `3bcf909` | the existing server tests rule 4 names |
| `f2beda8` | `server/agents/tests/test_return_by_demo.py` |
| `12b5ae0` | the pages: `Bills.tsx`, `Questionnaires.tsx`, `Work.tsx`, `InvoiceInbox.tsx`, `InvoiceInboxNextStep.tsx`, with `states.ts`, `dates.ts`, `commands.ts` and the style sheet's rules |
| `cea2d18`, `7dbedf8`, `d579009`, `398bd6e`, `1d2cf9d`, `bdf0aee`, `ac78756` | the screens' tests of the words, the state, the phrases, the recipe's last lines, Work, the rule for paper, the questionnaires' page and the by-hand form |
| `c87053d`, `3eba2dd`, `3e295bd`, `9ef5ca4`, `98f327f`, `85cca5f`, `eb1b532`, `6f3bf96` | the screens' tests of the Bills page, the Vendor page's test, the words, the pills, the look, and the new `dueDay.test.tsx` |
| `6f17948` | `Makefile`, `scripts/check_return_by.sh`, `scripts/check_prod.sh`, `docs/hosting/railway.md` |
| `e71e43d` | the browser files: `zz-due.spec.ts`, `zz-due-file.ts`, the eight photographs, and the files rule 4 names |
| `94673ec` | the confirmation to pay kept inside its card (finding 1) |
| `535e665` and after | the decision log, this file, and what the deliberate breaks strengthened |

## The acceptance criteria

Each is shown by the test named. The server's tests are under `server/`, the screens' under `web/src/`.

| Criterion | Result | Test |
|---|---|---|
| W1-1 | pass | `agents/tests/test_return_by.py::test_the_four_are_stored_as_they_came` |
| W1-2 | pass | `…::test_payload_rules_of_the_four` |
| W1-3 | pass | `…::test_who_may_take_one_in` |
| W1-4 | pass | `…::test_an_earlier_calls_hash_is_as_it_was`, `…::test_the_demos_two_keys_hash_as_they_did` |
| W1-5 | pass | `…::test_the_four_columns_cannot_be_changed`; `agents/tests/test_lender_tables.py` unchanged |
| W1-6 | pass | `…::test_nothing_of_the_day_or_the_contact_reaches_a_model` |
| W1-7 | pass, with the diff | the existing tests of the request's layout, the fixed text's hash, the golden file's hash and the eval passed unchanged in the gate; the files it names are not in the branch's diff ("Nothing else changed") |
| W1-8 | pass | `agents/tests/test_return_by.py::test_the_readings_give_the_day_and_the_contact` |
| W1-9 | pass | `…::test_what_is_to_return_first_stands_first` |
| W1-10 | pass | `ledger/tests/test_due_day_tables.py`: `test_a_due_day_cannot_be_changed_by_the_app_role`, `test_a_due_day_cannot_be_changed_by_the_owner_role`, `test_the_owner_role_cannot_truncate_the_due_days`, `test_the_table_has_its_two_triggers_and_its_fence_forced`, `test_the_database_refuses_a_due_day_that_is_not_well_formed`; `test_document_tables.py`, `test_database_rules.py` |
| W1-11 | pass | `ledger/tests/test_due_day_tables.py::test_the_table_is_fenced`; `tenancy/tests/test_fence.py`; `ledger/tests/test_registry.py` |
| W1-12 | pass | `ledger/tests/test_due_day.py::test_the_command_records_a_due_day`; `test_registry.py`; `vendors/tests/test_does_not_block.py` unchanged |
| W1-13 | pass | `…::test_recording_a_due_day_changes_nothing_else` |
| W1-14 | pass | `…::test_the_rule` |
| W1-15 | pass | `…::test_every_reader_asks_the_one_rule` |
| W1-16 | pass | `…::test_what_is_due_first_stands_first` |
| W1-17 | pass | `…::test_the_summary_counts_what_is_overdue` |
| W1-18 | pass | `…::test_no_reading_reads_a_date_of_today` |
| W1-19 | pass, with the diff | `world/tests/test_due_replay.py::test_a_replay_is_as_it_was`; `server/ledger/commands/record_vendor_invoice.py` is not in the branch's diff, and `i2`'s test of its digest passes unchanged |
| W1-20 | pass | `world/tests/test_due_replay.py::test_what_is_overdue_is_what_the_worlds_files_give` |
| W1-21 | pass | `work/tests/test_due_first.py`: `test_the_lines_of_bills_stand_by_the_day_their_first_bill_is_due`, `test_a_questionnaires_proposal_holds_its_return_by_day_and_stands_first`, `test_with_no_day_anywhere_the_queue_stands_as_it_stood`, `test_the_queue_takes_no_day_and_asks_as_often` |
| W1-22 | pass | `work/tests/test_things.py::test_an_entry_of_every_command_names_what_the_table_states`, `::test_the_rule_holds_every_command` |
| W1-23 | pass | `tenancy/tests/test_fence.py` (53 commands, 55 entries, the table's row, its two references); `world/tests/loading.py` |
| W1-24 | pass | `agents/tests/test_return_by_demo.py`, and the seven files of the demo's steps |
| W1-25 | pass | `agents/tests/test_return_by_demo.py::test_the_contact_is_made_up` |
| W1-26 | pass | `closeDeskFiles.test.ts`, `inboxFiles.test.ts`; `scripts/check_return_by.sh` exits 0 as the last line of `make check` |
| W1-27 | pass | `make check-prod` ("The gates") |
| W1-28 | pass | `dates.test.ts`, `states.test.ts`, `work.test.ts` |
| W1-29 | pass | `pages/Bills.test.tsx`: the tests the fork WA added, by name in "The screens' tests, by criterion" |
| W1-30 | pass | `pages/Bills.test.tsx` |
| W1-31 | pass | `pages/Bills.test.tsx` |
| W1-32 | pass | `dueDay.test.tsx`, both tests; `times.test.tsx` unchanged |
| W1-33 | pass | `pages/Questionnaires.test.tsx`; `styles.test.ts`: "the return-by day and the contact are on no paper, and the rules of the due days write no colour and widen nothing" |
| W1-34 | pass | `pages/Questionnaires.test.tsx` |
| W1-35 | pass | `pages/Work.test.tsx` |
| W1-36 | pass | `pages/InvoiceInboxNextStep.test.tsx`, nine new tests |
| W1-37 | pass | `commands.test.ts`, `pages/AuditLog.test.tsx`, `words.test.tsx`, `look.test.tsx`, `pills.test.tsx`, `styles.test.ts` |
| W1-38 | pass, but for one clause | `web/e2e/zz-due.spec.ts`, five tests. The clause "that vendor's mark beside its name" is held as "in the cell of its name": at the table's widest the mark stands under the name (finding 1) |
| W1-39 | pass | `web/e2e/lender-questionnaire.spec.ts`, `zz-bills-trial-balance.spec.ts`, `zz-vendor-records.spec.ts`, `zz-waits-first.spec.ts`, `zz-rows.spec.ts`, `zz-work.spec.ts`, `zz-words.spec.ts`, and `zz-look.spec.ts`: "photographs when a thing is due" and "leaves every photograph of the list in var/look" |
| W1-40 | pass | `web/e2e-inbox/inbox-by-hand.spec.ts` |
| W1-41 | pass | `agents/tests/test_return_by.py::test_a_questionnaire_taken_in_before_reads_null`; the other two were run once ("The migrations") |
| W1-42 | pass, with the diff | the existing tests of the seven files pass unchanged; `reportCsv.ts`, `csv.ts` and `download.ts` are not in the branch's diff |
| W1-43 | pass, with the diff | `make check` from a clean state ("The gates"); "Nothing else changed" |
| W1-44 | pass | `ledger/tests/test_due_day.py::test_an_assumed_day_says_so`; `pages/Bills.test.tsx`; `pages/InvoiceInboxNextStep.test.tsx` for the form's line |

### The screens' tests, by criterion

- **W1-28.** `dates.test.ts`: "a bill's terms are written from its days and from whether its day is stored". `states.test.ts`: "what is overdue is one state of the table, and a thing due on the day is not overdue"; the table of states with `due` and 62; the scan with `Overdue`. `work.test.ts`: the names of a work item with `due`.
- **W1-29, W1-30, W1-31, W1-44.** `pages/Bills.test.tsx`, four new tests beside the edited ones: a bill's row with its two days, its terms and its mark; the four figures and what is asked, with the day read once; the confirmation to pay with its column **Due**; and an assumed day that says so beside a stored one of the same days.
- **W1-32.** `dueDay.test.tsx`: the mark at the last second of a day in Los Angeles and in Kolkata, on Bills, on the questionnaires and on Work; and no `Date` in the seven sources.
- **W1-33.** `pages/Questionnaires.test.tsx`: "a row says when the answers are to go back, and is marked once that day is past"; "an opened questionnaire says when its answers are to go back, and whom to answer"; "a finalized questionnaire shows its return-by day and its contact above its sheet, and not on it".
- **W1-34.** `pages/Questionnaires.test.tsx`: "the form takes a return-by day and a lender's contact, and sends only what is filled"; "the form that takes a questionnaire in waits behind its button", with the nine labels.
- **W1-35.** `pages/Work.test.tsx`: "a line of bills says when its first bill is due, and is marked once that day is past"; "a proposal of a questionnaire's draft says when its answers are to go back".
- **W1-36.** `pages/InvoiceInboxNextStep.test.tsx`: "the form holds Due after Invoice date, and says what an empty Due means in the server's own numbers"; "with a day in Due the form sends a third command for the bill, after the email's, and none with it empty"; "a due day that is the invoice day is sent"; "the due day is sent though the email's command failed, after the email was asked again where no answer came"; "a due day that was not recorded says so in a line of its own, and Try again sends it alone"; "while Finish this email is on its way, Try again waits"; "after no answer to the first command, the due day waits for the email's reading and goes to the bill it names"; "after a key that holds another call no due day is sent, and the page says so where a bill then stands"; "a page that is left keeps no due day: Finish this email sends its one command".
- **W1-37.** `commands.test.ts`, both tests; `pages/AuditLog.test.tsx`, the list and the choices; `words.test.tsx`, the three phrases of the new command and the new `test.each` of three pages in two zones; `look.test.tsx`, the Bills page's text; `pills.test.tsx`, one new test; `styles.test.ts`, the four existing tests at `:164`, `:193`, `:494` and `:1125`, unchanged, and the one new test.

## The money path

A due day warns and orders and refuses nothing.

- **No command of the ledger reads a due day.** `ledger/tests/test_due_day.py::test_every_reader_asks_the_one_rule` reads every file of the server but the tests: the table's name and its model stand in `ledger/due.py`, `ledger/models.py`, the new command's file and the migration, and in no other; no file imports one of the rule's three functions by name; and no file under a `commands/` folder imports `ledger.due`. The last is one assertion more than the criterion's words. `::test_the_command_records_a_due_day` holds that a bill that is open, approved, paid or in a closed month takes a due day.
- **`record_vendor_invoice` is as it was.** `world/tests/test_due_replay.py::test_a_replay_is_as_it_was`: the dump of its payload is its seven names; after a due day is recorded a second replay executes nothing, and `verify_ledger` and `verify_statements` exit 0. `git diff 10021f4 HEAD -- server/ledger/commands/record_vendor_invoice.py` prints nothing, and `i2`'s `test_the_ledgers_command_is_as_it_was`, which holds the file to its digest, passes unchanged.
- **An earlier call of the command that takes a questionnaire in still replays under its key.** `agents/tests/test_return_by.py::test_an_earlier_calls_hash_is_as_it_was`: the hash of a payload of the five is the SHA-256 of the text written out by hand; the same five, and the four as nulls, replay and write no audit entry; a `return_by` under that key ends `key_reuse_mismatch`. `::test_the_demos_two_keys_hash_as_they_did`: the stored hashes of `demo:lender:1` and `demo:lender:2` on the small world, and a second run of the 53rd step's command that executes nothing.
- **No stored bill and no stored questionnaire is changed.** `ledger/tests/test_due_day.py::test_recording_a_due_day_changes_nothing_else` compares six tables whole. `agents/tests/test_return_by.py::test_the_four_columns_cannot_be_changed` and `::test_a_questionnaire_taken_in_before_reads_null`. On the loaded development database every row of `vendor_bill` had one SHA-256 before the two migrations, with them taken back, and with them applied again ("The migrations").
- **Nothing of a lender's contact is set as HTML.** `pages/Questionnaires.test.tsx`, "an opened questionnaire says when its answers are to go back, and whom to answer": a name, an address and a phone number that hold `<b>` are found as text, no element is made of them, and the address is no link. The browser file holds that the element has no link (`zz-due.spec.ts`).
- **It marks and does not block.** `pages/Bills.test.tsx`: "Record payment" is enabled for an overdue bill exactly when it is for any bill, and the command sent holds the payload it held.

Rule 11 asks that where the spec names no test for one of these, none is added. That an approval or a payment is never held back by a due day, as behaviour, has no test of its own: what is shown is that no command imports the rule or names the table. It is under "Not verified".

## Edits to existing tests

Lines are the files' as they stand on this branch.

### The server's

Reasons: (a) an item of the bills list holds its due day and whether it is stored; (b) under a status that waits the bill due first stands first; (c) the summary holds `overdue`, null with no day asked; (d) the ledger registers one command more, which takes an id; (e) the table of the due days references a bill; (f) the fixture runs one command more; (g) the loader records no due day; (h) the questionnaires' readings are widened; (i) a work item holds `due`, and a line of bills the day its first bill is due; (j) the test runs every command of the table; (k) the demo has one step more, which executes one command; (l) the form's choices send the default terms.

| File | Lines | The spec's lines | Reason |
|---|---|---|---|
| `server/ledger/tests/test_bills_api.py` | `:73`, `:88-92` (`item` takes the due day and writes `due_date` and `"due_stored": False`), `:142-144`, `:146-154`, `:158-160`, `:174-182` (its four calls write 2025-04-11, 2025-04-09, 2025-03-22 and 2025-02-14), `:282-284` (`[approved, still_open]`), `:363-366`, `:372` (the open bills in the reverse of `expected`) | `:69-100`, `:136-156`, `:256`, `:335-343` | a, b |
| `server/ledger/tests/test_bill_summary_api.py` | `:135-146` (the new helper `_due_first`), `:193`, `:202-206` (the two lists hold the same ids, compared sorted), `:268` (the set gains `overdue`), `:288-289`, `:303-308`, `:339` (each body gains `"overdue": None`), `:440` | `:124-132`, `:181-183`, `:190-192`, `:254`, `:270-274`, `:286-289`, `:314-318`, `:416-418` | b, c |
| `server/ledger/tests/test_vendor_standing_api.py` | `:1017-1030` (the first page read under `status="waiting"`; the two pages held to the bills by due day and id; the two counts of statements stay) | `:1017-1024` | b |
| `server/ledger/tests/test_registry.py` | `:57-58`, `:84-85` (one row each), `:120`, `:154` ("twenty"), `:254-262` (one builder), `:534` (43) | `:37-57`, `:62-82`, `:116`, `:150`, `:177-301`, `:521` | d |
| `server/ledger/tests/test_document_tables.py` | `:276-282`, `:286`, `:289-290` (both statements name `vendor_bill_due_day`, with their comments) | `:274`, `:277-280` | e |
| `server/ledger/tests/test_database_rules.py` | `:348-350`, `:354-355` | `:347-351` | e |
| `server/tenancy/tests/test_fence.py` | `:34`, `:64-67` (the comment's lines for the 53rd), `:72-73` (53 and 55), `:171-173` (the table's row), `:299-302` (its two references) | `:34-58`, `:63-64`, `:155`, `:270` | f |
| `server/world/tests/loading.py` | `:190-192` (the table with 0) | `:185` | g |
| `server/agents/tests/test_lender_api.py` | `:121-122`, `:275-278` | `:118-129`, `:270-363` | h |
| `server/agents/tests/test_inbox_next_step_api.py` | `:558-562` (`default_terms_days`, 30) | `i2`'s test of the form's choices | l |
| `server/work/tests/support.py` | `:105-108` (the docstring), `:122` (`"due": None`) | `:99-119` | i |
| `server/work/tests/test_items.py` | `:257-258`, `:268-269`, `:288-289` | `:250-258`, `:259-267`, `:276-285` | i |
| `server/work/tests/test_queue.py` | `:69-71`, `:84` (`due="2025-03-31"`) | `:68-69`, `:73-83` | i |
| `server/work/tests/test_totals_and_lines.py` | `:7-9`, `:58`, `:71`, `:123-128`, `:143`, `:365-423`, `:446-456` (each call of `_line` passes its day), `:576` (the test's name, twelve), `:579-582`, `:979`, `:1053-1059` (the replaced function's rows hold a fourth value) | `:7`, `:56-69`, `:119-139`, `:361-377`, `:398-402`, `:522`, `:525`, `:528`, `:925`, `:999-1004` | i |
| `server/work/tests/test_things.py` | `:1111-1118` (one call of the new command, and a second for two days of one bill), `:1127-1135` (its `expected` entry), `:1341-1358`, `:1582-1609` (new assertions: two due days of one bill read apart; a questionnaire with the four names what one without them names), `:180-186` (new assertions: the command has a rule of its own) | `:801`, `:1093-1110` | j |
| `server/world/tests/test_load_demo.py` | `:54-57`, `:63` (`STEPS = 62`, `VENDOR_STEPS = 61`), `:154-156`, `:806-807`, `:822`, `:826-827`, `:847`, `:850`, `:893`, `:895`, `:897`, `:910`, `:922-923`, `:960`, `:997`, `:1049`, `:901-902`, `:904`, `:916`, `:1003`, `:1012-1015` | `:56`, `:151`, `:803-819`, `:839` to `:1039` | k |
| `server/world/tests/test_demo_year_and_packet.py` | `:67-69`, `:71`, `:79-81`, `:257-259`, `:269` | `:69`, `:254-262` | k |
| `server/world/tests/test_vendor_records_demo.py` | `:38-43`, `:47-49`, `:93` (the test's name), `:97-102`, `:110-111`, `:115`, `:169-170`, `:177`, `:179`, `:181` | `:41`, `:88-121`, `:146-149`, `:166`, `:168-171` | k |
| `server/agents/tests/test_report_demo.py` | `:47-50`, `:53`, `:62-64`, `:249-251`, `:255`, `:258-261`, `:271`, `:277-278`, `:282`, `:408-417` | `:51`, `:249`, `:254-274`, `:403-405` | k |
| `server/agents/tests/test_close_demo.py` | `:57-62`, `:73-75`, `:177-178`, `:182`, `:184`, `:189`, `:191-192`, `:196` | `:60`, `:176-189` | k |
| `server/agents/tests/test_runs_demo.py` | `:35-39` | `:37` | k |
| `server/agents/tests/test_lender_demo.py` | `:57-59`, `:62`, `:75-84`, `:178-194`, `:196`, `:208-230` (three are read; the first two hold none of the four; the third is held to its fields), `:260`, `:333-361`, `:374-376`, `:445-448` | `:61`, `:167-173`, `:292`, `:296-312`, `:397` | k |

### The screens'

Reasons: (a) the summary takes the day; (b) a bill holds `due_date` and `due_stored`, and a summary `overdue`; (c) a row's first pill can be the mark of its due day; (d) the first cell of a bill holds its two days, its terms and the mark, and the heading reads "Invoice date" and "Due"; (e) four figures; (f) the confirmation to pay has a column more; (g) a questionnaire holds `return_by` and `contact`, and a work item `due`; (h) one command more; (i) the file's day is fixed; (j) one state more; (k) `make check` has one line more; (l) the form's choices hold the default terms, and the form the field **Due**.

| File | Lines | The spec's lines | Reason |
|---|---|---|---|
| `pages/Bills.test.tsx` | `:32-34` (`SUMMARY_ASKED`) | after `:30` | a |
| `pages/Bills.test.tsx` | `:42` | `:37-38` | e |
| `pages/Bills.test.tsx` | `:81-83`, `:585`, `:1653` (the bill's `due_date` and `due_stored`) | `:60-98` | b |
| `pages/Bills.test.tsx` | `:118-145` (`summaryOf` with `overdue`), `:1448` | `:109-127`, `:1416-1420` | b |
| `pages/Bills.test.tsx` | `:253-257`, `:1540-1555`, `:2933-2938` (the status's pill is the row's last) | `:238-240`, `:1513-1521`, `:2896-2907` | c |
| `pages/Bills.test.tsx` | `:571`, `:655-657`, `:724`, `:726`, `:734-737`, `:743`, `:863-868`, `:934`, `:937`, `:1102`, `:1260`, `:1263`, `:1427`, `:1461`, `:1768`, `:2275`, `:2427`, `:2512`, `:3264`, `:3371` (`SUMMARY_ASKED` for `SUMMARY` in what `seen()` gives) | the twenty places of rule 4 | a |
| `pages/Bills.test.tsx` | `:607`, `:618-656`, `:1530` (the heading, and each row's first cell) | `:586-634`, `:1482-1508` | d |
| `pages/Bills.test.tsx` | `:1466`, `:1488`, `:1694-1695`, `:2912` | `:1433-1437`, `:1454-1458`, `:1660`, `:2872-2876` | e |
| `pages/Bills.test.tsx` | `:2026`, `:2032`, `:2034`, `:2040`, `:2084`, `:2148`, `:2384`, `:2667`, `:3149-3157` | `:1984-2004`, `:2045-2049`, `:2112-2117`, `:2344-2355`, `:2628-2632`, `:3110` | f |
| `pages/Bills.test.tsx` | `:3244`, `:3262-3264` | `:3197`, `:3215-3216` | a |
| `pages/Vendor.test.tsx` | `:741-742`, `:779`, `:836` | `:731-758`, `:772-777`, `:833` | b, a |
| `pills.test.tsx` | `:32-39` (the lines that fix the day), `:105-106`, `:156-157`, `:1060-1061`, `:126`, `:190`, `:1091`, `:1189` | the head, `:86-102`, `:134-165`, `:984-1000`, `:109-114`, `:170-175`, `:1017-1022`, `:1114-1119` | i, b |
| `look.test.tsx` | `:27-34`, `:486-488`, `:451-453`, `:502`, `:542-545`, `:555-557`, `:567-602`, `:667-690` | the head, `:477`, `:428-473`, `:486-491`, `:519-530`, `:531-547`, `:548-582`, `:630-681` | i, b, e, d, f |
| `words.test.tsx` | `:33-41`, `:119`, `:168`, `:214` (55), `:264`, `:277` (110), `:293` (`8 + 56`), `:160`, `:357`, `:533-546`, `:589-591`, `:617-624`, `:639-642`, `:1727`, `:1731-1732` | the head, `:110`, `:158`, `:198`, `:241`, `:254`, `:257`, `:130-150`, `:307-322`, `:475-481`, `:496-563`, `:564-567`, `:569-587`, `:1568-1583` | i, h, g, b, d |
| `states.test.ts` | `:178-182`, `:216` (62), `:389` | `:53-176`, `:209`, `:379-381` | j |
| `work.test.ts` | `:165` | `:160-172` | g |
| `commands.test.ts` | `:220-224`, `:296` (51), `:330`, `:332`, `:360` (55), `:391-393` (55, 55, 110) | `:200-209`, `:276`, `:310`, `:312`, `:340`, `:371-373` | h |
| `pages/AuditLog.test.tsx` | `:144`, `:280` (56), `:481` | `:103-155`, `:275-276`, `:477` | h |
| `api/commands.typecheck.ts` | `:13-15`, `:1021-1039`, `:1225-1240`, `:1281` | the head comment, after `:986-1017` | h |
| `closeDeskFiles.test.ts` | `:38`, `:63-68`, `:75-82` (the last six lines; three runs of a browser, as it was) | `:72-80` | k |
| `inboxFiles.test.ts` | `:43`, `:84-87`, `:94-101`, `:102-107` (the inbox's run is the last but one, and the script the last) | `i2`'s test of the last lines | k |
| `pages/Work.test.tsx` | `:6`, `:13-18`, `:77` | the head, `:57-71` | i, g |
| `pages/Questionnaires.test.tsx` | `:15-20`, `:158`, `:241-242`, `:641`, `:648-658`, `:2347-2350` | the head, `:145-155`, `:222-240`, `:626-639`, `:2323-2329` | i, g |
| `pages/InvoiceInboxNextStep.test.tsx` | `:161-162`, `:2066-2070` (`default_terms_days`, 30), `:458` ("Due" after "Invoice date") | `i2`'s file | l |

New assertions inside existing tests, none taken out: `words.test.tsx:169-174`, `:225-231`, `:278-290`, a proposal, a trail entry and two audit entries of `record_vendor_bill_due_day`; `pages/Bills.test.tsx:3149-3157` stands in the place of the assertion that the confirmation holds no pill, as rule 4 says for `:3110`. Not changed, as rule 4 says: in `pages/Questionnaires.test.tsx` the head's four names and values (now `:952-966`), the four values inside an answer sheet (`:1756-1760`), the payloads (`:816-824`, `:2540-2548`) and the keys (`:935-939`); the confirmation to approve in `look.test.tsx` and in `pages/Bills.test.tsx`; `today.test.ts` and `times.test.tsx`.

### The browser files'

| File | Lines | What | The spec's lines |
|---|---|---|---|
| `web/e2e/lender-questionnaire.spec.ts` | `:56-59`, `:68` (`notPrinted` holds five), `:216-220` (the comment), `:268-274` (the four fields filled), `:304-317` (the return-by day with its one mark, and the contact) | `:56-67`, after `:262`, after `:270-296` |
| `web/e2e/zz-bills-trial-balance.spec.ts` | `:147-148`, `:208`, `:251`, `:282`, `:294-296` (the comments: "due first"), `:247` (four names), `:260-274` (the row of `DEMO-0001` is the last; its two days, its terms and its mark), `:282` ("Approve" on the last row), `:314` (place 5) | `:147`, `:208`, `:243-247`, `:250`, `:259-263`, `:270-272`, `:283`, `:302` |
| `web/e2e/zz-vendor-records.spec.ts` | `:400-415` (the first row's two pills, in order, and none in its vendor's cell) | `:401-402` |
| `web/e2e/zz-waits-first.spec.ts` | `:147-151`, `:156` | `:148-155` |
| `web/e2e/zz-rows.spec.ts` | `:194-217` (the two lines' first due days, worked out from the world's files) | `:193-198` |
| `web/e2e/zz-work.spec.ts` | `:150-157`, `:160`, `:163` | `:155-160` |
| `web/e2e/zz-words.spec.ts` | `:383-386`, `:399`, `:405`, `:571` (four names) | `:393-404`, `:565-569` |
| `web/e2e/zz-look.spec.ts` | `:16-18`, `:38-47` (the head comment), `:136-143` (eight names), `:586-587` (the comment), `:798` (`due: null`), `:853`, `:865`, `:876`, `:1643`, `:1655`, `:1666` (a `due` for each stubbed line of bills), `:2138-2326` (the new test, before the last) | `:15-18`, `:50-116`, `:556-557`, `:754-769`, `:817-848`, `:1569-1600`, before `:1869` |
| `web/e2e-inbox/inbox-by-hand.spec.ts` | `:286-289` (**Due** filled with 2025-03-25), `:325-326`, `:332` (the last command), `:388-397` (the bill's row) | its fifth, sixth and eighth steps |

### Lines outside rule 4's places

The two kinds the task lets a build bring along, and import lines and comments beside a named line. No assertion was taken out and none made looser.

| File | Line | What, and why |
|---|---|---|
| `web/src/pages/Bills.test.tsx` | `:1430`, `:1432`, `:1443` | a count in a test rule 4 names: the section's comment, the helper's comment and the test's name say "four figures" for "three". The fork that edited the file left them as a stop; they are counts that move only because of this piece, so I changed them (`6f3bf96`) |
| `web/src/pages/Bills.test.tsx` | `:655-656`, `:1426`, `:1694`, `:3262-3263` | comments beside a named line: "four figures", and what the summary is asked with |
| `web/src/pages/Bills.test.tsx` | `:11`, `:44-46` | `import * as times from "../times"`, for the new test of W1-30; the constant `TODAY`, the file's fixed day, which `summaryOf` counts against |
| `web/src/pages/Vendor.test.tsx` | `:773` | a comment: "four figures" |
| `web/src/words.test.tsx` | `:12`, `:116` | `vi` joins the import from `vitest`; "55 commands" in a `fails_when` |
| `web/src/pills.test.tsx` | `:21`, `:27` | imports of `Questionnaires` and `Work`, for the new test |
| `web/src/dates.test.ts` | `:4-10` | the import of `./dates` gains `termsInWords`. Rule 4 says no line of this file changes; Biome wants one import of a module |
| `web/src/pages/Work.test.tsx` | `:9` | an import line for the two new tests |
| `web/src/pages/Questionnaires.test.tsx` | `:8`, `:11` | two import lines for the new tests |
| `web/src/pages/InvoiceInboxNextStep.test.tsx` | `:14` | an import line for the new tests |
| `web/src/pages/InvoiceInboxNextStep.test.tsx` | `:469-470` | `FILLED`, the exact list of the values `fill` leaves in the form's fields, gains `Due: ""`: the second kind |
| `web/src/pages/InvoiceInboxNextStep.test.tsx` | `:627`, `:660-661` | two comments say "nine fields" |
| `server/work/tests/test_totals_and_lines.py` | `:16` | `import datetime`, for the fourth value of the replaced `bill_rows` |
| `web/e2e/zz-rows.spec.ts` | `:3` | the import of `./zz-due-file`, for the two days worked out from the world's files |
| `web/e2e/zz-look.spec.ts` | `:3` | the import of `./zz-due-file`, for the new test |

No existing server test outside rule 4's places needed a change: the whole of the server's tests ran once, one after another, on the edited tree, 2,405 passed.

## Where the spec's lines were found otherwise

1. **In files `i2` changed first**, each found by what it holds: `words.test.tsx`, the Bills page and its summary at `:1656-1670` at the base where rule 4 gives `:1568-1583`; `pills.test.tsx`, the marked bill and the two last summaries at `:1035-1050`, `:1068-1073` and `:1165-1170`; `states.test.ts`, 61 states after `i2`, now 62; `commands.test.ts`, 50, 54 and 108 after `i2`; `AuditLog.test.tsx`, 55 choices after `i2`; `closeDeskFiles.test.ts`, five last lines and three runs after `i2`; `scripts/check_prod.sh`, the homes at `:274`, the reading at `:284-287` and what is wanted at `:326-329` at the base.
2. **`server/ledger/tests/test_bill_summary_api.py`**: the spec's `:416-418` is one line, now `:440`.
3. **`server/work/tests/test_totals_and_lines.py`**: rule 4 gives a day "for the twenty-two". That test writes no whole line with `_line`, so no day is written there and no line of it changed.
4. **`server/world/tests/test_vendor_records_demo.py:181`**: the line of step 61 was written `step {ALL}`; with `ALL` 62 it is written out, `step 61`.
5. **W1-6, "the two requests are equal".** A request holds `purpose`, which the runner sets to the questionnaire's id for the spend ledger and sends to no model, so two requests of two questionnaires differ there by design. The test holds the two equal in the six other fields and in `system_texts` and `user_text`.
6. **W1-18, the names on the syntax tree.** A part of the one questionnaire's reading holds a local named `now`. The new test flags a clock as an attribute, a bare clock that is called or imported, and the modules a clock comes from; a local's name is no clock.
7. **W1-41, how a rolled-back test shows "taken in before".** The test database has every migration applied. The test takes `agents.0007` back as the owner inside its own transaction, inserts a questionnaire as it was before, applies `0007` again and reads the four nulls; all of it is rolled back with the test.
8. **W1-21, "as many as it sends today".** No test can count what the code before the piece sent. The test holds the queue's count equal across two and ten associations and across no day and days stored; the count on the code before is under "Statements of the readings".
9. **The migrations' text passed the gate as the spec gives it**: `ruff format --check` and mypy found nothing in either.
10. **Part 14, the first command's result.** `i2`'s `postRecord` answered "carried out" and no more. It now also gives the bill's id of the command's result, which the third command names.
11. **Part 11, "room for one more"**: finding 1.
12. **The break list, 43, "by the button at 1440px"**: finding 3.

## Deviations, each one

1. **Six copies of this session did bounded parts**, as `i2`'s build did for its breaks: two wrote the server's tests (the existing ones rule 4 names with the demo's new test; the five new files), two the screens' tests, and two made the deliberate breaks, one in `server/` and one in `web/`. Each kept a table under `var/`, which is not tracked; this file is made of those tables. No two copies changed one file, and no break stood in the tree while another copy's test of that side ran.
2. **Things run on the host by mistake, none of which read or ran anything of the project**: an empty `python3` with a heredoc of no line, once, by me; `python3 --version`, once, by a copy.
3. **Formatters were run on new files**: `uv run ruff format` on the six new server test files and `npx biome format --write` on `web/src/dueDay.test.tsx`. Existing files were brought to the formatter's form by hand.
4. **Import lines, constants and helpers in existing tests that the spec does not name**, each serving an edit rule 4 names or a new test of that file: the table "Lines outside rule 4's places"; and in the server's tests `_due_first` and `VENDOR_STEPS = 61` (both named by rule 4), `RETURN_BY = 1` in four demo tests, `second_unit` and the third questionnaire's fields in `test_lender_demo.py`.
5. **Two tests renamed, as rule 4 asks**: `test_the_two_steps_are_the_demos_last` is `test_the_two_steps_follow_the_59_and_stand_before_the_return_by_day`, and the test of an item's eleven names says twelve. `docs/progress/v2-vendor-records.md` names the first by its old name; that record was not changed.
6. **One assertion's index in `web/src/inboxFiles.test.ts`** (`:102-107`): the inbox's run was held as the recipe's last line, and is now held as the last but one, with the script as the last.
7. **Tests and assertions beyond a criterion's words**: no file under a `commands/` folder imports `ledger.due` (W1-15's scan); "a due day that is the invoice day is sent" (W1-36); an answer whose `overdue` is null draws three figures (W1-30); `dueDay.test.tsx` draws the questionnaires' page and Work beside the Bills page; `zz-due.spec.ts` holds the vendor's name and its mark each to one line in the confirmation.
8. **Classes the spec does not name**: `day-line`, `heading-second`, `contact-line`, `form-note`, `field-note`, `due-day-line` (decision log, item 10), and two rules the spec's part 16 does not list: `.work .day-line` (item 14) and `.confirmation-bills td:first-child` (item 34, finding 1).
9. **In `words.test.tsx`** Work with a `due` is a page of its own, drawn by the new `test.each` and not added to the list of pages another test holds exactly; and a contact's phone number in a stub holds digits, where the file's head says a text a person could have typed holds none: they do not have the shape of a stored day, and a comment says so.
10. **Throwaway files, none committed.** `server/work/tests/test_zz_w1_counts.py`, a stub of a few lines that loaded a count of statements from `var/`, was written with the file tool, run and removed, twice: once by a copy on this branch's code, once by me on the code before. `web/e2e/tmp-w1-measure.spec.ts` measured the confirmation's columns once and was removed.
11. **The statements "before" were counted on the old code in this worktree**: `git checkout 10021f4 -- server`, one run of the throwaway, and `git checkout HEAD -- server`, with the tree committed first. No other checkout was read or run.
12. **Helper scripts under `var/` and copies of the development database.** `var/w1_world.sh` ran the lines of `make check` that load the world and give it its books without `make reset`, so that the test databases the copies were using stayed; `var/w1_rest.sh` ran the gate's lines after the first run of the browser files. Two copies of the development database, `homeagent_snap` (before any browser file) and `homeagent_snap_zz` (as the files named `zz-…` meet it), were made with `CREATE DATABASE … TEMPLATE` so that a browser file that passes once for a database could be run again, and under a break. `docker compose stop server` and `up -d --wait server` were run on this worktree's own project around each copy. The gates at the end are `make check` and `make check-prod` themselves, from `make down`.
13. **The browser files were committed before they had been run against the world** (`e71e43d`). Their first run found one failure, the confirmation's width, which is finding 1 and `94673ec`.
14. **Breaks in files of the "not changed" list, for their length**: `server/ledger/commands/record_vendor_invoice.py` (31), `server/agents/questionnaire_model.py`, `questionnaire.py` and `datasheet.py` (8, 9), `web/src/pages/reportCsv.ts` (56), a test's own statement (16), and the two new migrations (7, 15, 17, 18), for which the test database was built again each time. Each was restored with `git checkout -- <the file>`; the branch's diff holds no line of them.
15. **After `make check-prod` failed for break 38 its `-prod` stack stayed up**, as the script says it does when it fails. I removed it with the command the script's own comment gives, `docker compose -p homeagent-w1-prod -f docker-compose.prod.yml --profile release --profile e2e down -v`.
16. **The whole of the server's tests was run once outside a gate**, one after another on `homeagent_test`, by the copy that edited the existing tests, to find every existing test this piece moves: 2,405 passed in 57 minutes, beside the other work on this laptop. It is no gate and is not counted as one.
17. **The fourth figure of the Bills page is not drawn for an answer whose `overdue` is null**, where the spec says the figure reads "0.00" and "0 bills" where nothing is overdue. The page always asks with a day, so the server always sends a figure, a zero among them; a null is an answer asked with no day (decision log, item 9).

## Statements of the readings

**What holds them in the gate.** Each of these compares two counts made inside itself.

- The bills list: one statement names `vendor_bill` for a request with no status, under `waiting`, `open` and `paid`, on a page of two and on a later page, and all six send the same number of statements; with `on` exactly one more, which reads the vendors' records (`ledger/tests/test_due_day.py::test_what_is_due_first_stands_first`).
- The summary: one statement names `vendor_bill` with `on` and without, for six bills and for three hundred more, and as many statements in all in the four cases; without `on` its statement does not name the table of the due days (`::test_the_summary_counts_what_is_overdue`).
- The questionnaires' list under `waiting`: as many statements for a page of two as for a page of fifty, with 56 not finished, 28 of them with a day (`agents/tests/test_return_by.py::test_what_is_to_return_first_stands_first`).
- The queue, the board and the count of the shell: as many statements with ten associations that hold bills, due days stored and two more drafts with return-by days as with two associations and no day anywhere (`work/tests/test_due_first.py::test_the_queue_takes_no_day_and_asks_as_often`).

**The numbers, before and after.** Counted by a throwaway test, which is not committed: one request through the test client as the accountant, every statement the connection ran, the session's and the fence's own among them. Six bills of one association, two open, two approved and two paid, and the lender desk with 55 questionnaires not finished. "Before" is the same test on the server's files of `10021f4`. "With days" adds due days for four bills, one of them twice, and two questionnaires with return-by days, one drafted.

| Reading | Before | After, same data | After, with days |
|---|---|---|---|
| the bills list, no status | 7 | 7 | 7 |
| the bills list under `waiting` | 7 | 7 | 7 |
| the bills list under `waiting`, a page of 2 | 7 | 7 | 7 |
| the bills list under `waiting`, with `on` | 8 | 8 | 8 |
| the bills list under `paid` | 7 | 7 | 7 |
| the summary, no day | 7 | 7 | 7 |
| the summary, with `on` | 7, the day not read | 7 | 7 |
| the questionnaires, no status, a page of 50 | 10 | 10 | 11 |
| the questionnaires under `waiting`, a page of 2 | 10 | 10 | 11 |
| the questionnaires under `waiting`, a page of 50 | 10 | 10 | 11 |
| the questionnaires under `new`, a page of 50 | 10 | 10 | 10 |
| one questionnaire, new | 11 | 11 | 11 |
| one questionnaire, drafted | 22 | 22 | 22 |
| the queue, all | 25 | 25 | 25 |
| the queue, one association | 15 | 15 | 15 |
| the board, all | 16 | 16 | 16 |
| `GET /api/work/waiting` | 17 | 17 | 17 |
| `GET /api/bill-options`, no day and with `on` | 7 and 8 | 7 and 8 | |

So no reading this piece widens sends a statement more than it sent. The due day is a join of the one statement that reads the bills, the figure of what is overdue two figures more of the summary's one statement, the first due day of a line one figure more of the statement that counts the line, and a proposal's return-by day a subquery of the one statement that reads the proposals. The questionnaires' 10 and 11 differ by the data and not by the order: a page that holds no draft with a proposal skips the statement that reads the proposals, and with days the drafted questionnaire stands on the first page.

**They read and write nothing, read no clock, and run inside the fence.** `ledger/tests/test_due_day.py::test_no_reading_reads_a_date_of_today` reads the sources of `ledger/due.py`, `ledger/api.py`, `work/items.py` and `work/api.py` whole, and in `agents/api.py` the parts the questionnaires' two readings and the form's reading are made of, and every statement the list, the summary, the questionnaires' list and the queue send. `agents/tests/test_return_by.py::test_the_readings_give_the_day_and_the_contact` holds that neither reading changes a row and that another company's questionnaire answers 404; `ledger/tests/test_due_day_tables.py::test_the_table_is_fenced` holds each company to its own due days by raw SQL and through the bills list. The day comes from the page, by `today()`: `pages/Bills.test.tsx` holds that an `on` in the page's own address is not read, and no test reads a date of today.

## The migrations

Once, on this worktree's development database, as the owner role (`--database owner`), in the `tools` service, on 2026-11-29. The database held the world `make check` leaves before the browser files: 84 bills of `assoc-001`, two questionnaires, and no row in the new table.

1. **As it stood**, both applied: `lender_questionnaire` with its fourteen columns and the three checks of the contact; `vendor_bill_due_day` with the triggers `vendor_bill_due_day_immutable` and `vendor_bill_due_day_no_truncate`, row security on and forced, the policy `tenant_isolation`, `INSERT` and `SELECT` for `homeagent_app` and nothing else, and its constraints, the same-association reference among them.
2. **Taken back**, `manage.py migrate agents 0006_inbox_next_step --database owner` and `manage.py migrate ledger 0007_year_end --database owner`: "Unapplying agents.0007_questionnaire_return_by... OK", "Unapplying ledger.0008_bill_due_day... OK". The four columns and their three checks were gone, and so was the table.
3. **Applied again**, `manage.py migrate --database owner`: "Applying agents.0007_questionnaire_return_by... OK", "Applying ledger.0008_bill_due_day... OK". The columns, the checks, the table, its triggers, its policy, its grants and its constraints read exactly as in step 1, and both questionnaires read null in all four.
4. **The rows beside them.** Every row and column of `vendor_bill` (84 rows, 11 columns), read as the app role with the company set, had one SHA-256 at all three points, `10b2038f…`; so had the ten earlier columns of the two rows of `lender_questionnaire`, `4d885dda…`.

`manage.py makemigrations --check --dry-run` says "No changes detected".

Taking `0007` back drops the four columns with the values they hold, and taking `0008` back the table with its rows: it was done here because every questionnaire read null in the four and the table was empty.

## Nothing else changed

By the branch's own diff against `10021f4`:

- `git diff --stat 10021f4 HEAD -- server/actions server/tenancy server/vendors server/ledger/commands db server/pyproject.toml server/uv.lock web/package.json web/package-lock.json` names three files and no other: `server/ledger/commands/__init__.py` (one line), `server/ledger/commands/record_vendor_bill_due_day.py` (new) and `server/tenancy/tests/test_fence.py` (17 lines, at the places rule 4 names).
- Of every `migrations/` folder the diff holds two files, both new: `server/agents/migrations/0007_questionnaire_return_by.py` and `server/ledger/migrations/0008_bill_due_day.py`.
- The files of the diff that are no tests are the `Makefile`, the two scripts, `docs/hosting/railway.md`, the decision log, this file, and under `server/` and `web/` exactly the files the spec's closed list names. The diff holds no line of `server/agents/questionnaire.py`, `questionnaire_model.py`, `datasheet.py`, `lender_eval.py`, `lender_grading.py`, `lender_record.py`, `server/world/questions.py` or `docs/evals/` (W1-7); none of `server/ledger/commands/record_vendor_invoice.py`, `approve_vendor_bill.py` or `pay_vendor_bill.py` (W1-19); none of `web/src/pages/reportCsv.ts`, `web/src/csv.ts` or `web/src/download.ts` (W1-42); none of `web/src/today.ts`, `times.tsx`, `things.tsx`, `work.ts`, `web/src/shell/`, `web/src/test/` or `web/vite.config.ts`; and none of a spec or of `CLAUDE.md`.
- The two generated files changed by `make types` alone.

## Deliberate breaks

All sixty-seven of the spec's list were made, one at a time, in the worktree, each seen caught and each restored with `git checkout -- <the file>`. Every one was caught at once by a test its criterion names: none needed a stronger test, and none changed no answer. Where a break names two criteria, the tests of both were run. The server's forty-two were made by one copy of this session and twenty-two of the screens' by another, one of each at a time, so that no two breaks stood in one tree of code at once; the browser's halves, 39, 44, 66 and the half of 38 that `make check-prod` holds I made myself, before and after them. Each kept its table under `var/`; what follows is those tables, shortened.

Seven breaks were made twice, to see each of two criteria, or each of two ways: 8, 10, 23, 35, 49, 58 and 60. Three could not be made where the spec words them and were made at the nearest place: 18 in the new migration, with one operation more, `NO FORCE ROW LEVEL SECURITY`, since `server/tenancy/rls.py` is not to be changed; 48 in `Bills.tsx`, with a calendar object's UTC day in the place of `today()`, since `today.ts` and `times.tsx` are not to be changed; and 16 in the test's own statement, which is where the spec has it.

**Caught, but not by the break's own assertion.** Each is a true catch of a test the criterion names; the reason it gave is said here so that nobody reads more into it.

- **5** (`return_by` left out of `LATER_FIELDS`): `test_an_earlier_calls_hash_is_as_it_was` fails at its read of the list, before it hashes; `test_the_demos_two_keys_hash_as_they_did` fails on the stored hash itself.
- **6** (a field left out of the dump when it was given): fails at the dump of a call with all four, before the test reads the audit entry.
- **20** (the command made to write into `vendor_bill`): the command ends `failed` with "permission denied for table vendor_bill". The app role holds no `UPDATE` on a bill, which refuses before the append-only trigger is asked, and W1-13's test fails in its own call of the command, before it compares the rows. So neither the trigger nor the comparison is what caught it.
- **37** (the step's key with the day of the run in it): caught by the key the test holds, and not by a second load that takes the questionnaire in again: two loads of one test fall on one day.
- **43** (a cell of its own for the due day): the page test catches it by the headings and the cells. The browser file catches it by where the mark stands; the test that holds a row's button inside the card passed (finding 3).
- **47** and **48** (a calendar object in a page): the scan for `Date` and `times.test.tsx` catch both; for 48 the zone test also fails, for the zone.
- **51** (a label that holds "Lender"): the page tests stop at the nine labels held in order, before the assertion that a field found by "Lender" is found alone; the browser file fails on that one.

### The server's

| # | Break, as made | Caught by | What the failure said |
|---|---|---|---|
| 1 | the address put in lower case before it is stored | `agents/tests/test_return_by.py::test_the_four_are_stored_as_they_came` | `'marlow.quince@example.com' != 'Marlow.Quince@Example.com'` |
| 2 | a contact name of 201 let through by the payload | `…::test_payload_rules_of_the_four` | a name of 201 ends `failed`, by the database's check, and not `validation_error` |
| 3 | `read_only` added to the command's roles | `…::test_who_may_take_one_in` | `executed` where `denied_permission` is held |
| 4 | the serializer taken off the payload | `…::test_an_earlier_calls_hash_is_as_it_was`, `…::test_the_demos_two_keys_hash_as_they_did` | the dump holds four names more; the stored hash of `demo:lender:1` is another |
| 5 | `return_by` left out of `LATER_FIELDS` | the same two | the list of later fields; the stored hash |
| 6 | a later field left out of the dump also when given | `…::test_an_earlier_calls_hash_is_as_it_was` | the dump of a call with all four lacks the four |
| 7 | the check of the phone number left out of the migration | `…::test_the_four_columns_cannot_be_changed` | a phone number of 41 characters, inserted by raw SQL, is not refused |
| 8 | `return_by` a field of `QuestionnaireRequest`, written into `user_text` | `…::test_nothing_of_the_day_or_the_contact_reaches_a_model`; `agents/tests/test_lender_model.py::test_the_fixed_text_is_the_one_that_was_measured` | the request holds one field more; the fixed text's hash. Made a second time with the line written outside the frame: W1-6's test alone catches it |
| 9 | the contact's name a figure of the data sheet | `…::test_nothing_of_the_day_or_the_contact_reaches_a_model` | the contact's name stands in what was sent |
| 10 | the contact's name in the thing of a questionnaire's proposal; and, a second time, in the thing of the call that takes one in | W1-6's test for the first; `work/tests/test_things.py::test_an_entry_of_every_command_names_what_the_table_states` for the second | `'Larkmoor Home Loans, Ines Calloway' == 'Larkmoor Home Loans'`; `'Thornfield Lending, Marlow Quince'`. Each criterion holds its own clause, and passes with the other's break |
| 11 | `contact` filled from another questionnaire of the lender | `agents/tests/test_return_by.py::test_the_readings_give_the_day_and_the_contact` | three nulls where the stored contact is held |
| 12 | the questionnaires with no day first | `…::test_what_is_to_return_first_stands_first` | the list under `waiting` begins with one that has no day |
| 13 | the order by day under `finalized` and with no status too | the same test | the list with no status is not in today's order |
| 14 | the cursor made of the time and the id alone | the same test | pages of one: another row than the order's second, and four rows missing |
| 15 | the trigger that refuses a truncate left off the new table | `ledger/tests/test_due_day_tables.py::test_the_owner_role_cannot_truncate_the_due_days`, `::test_the_table_has_its_two_triggers_and_its_fence_forced` | the owner's `TRUNCATE` is carried out; one trigger where two are held. The forty existing tests that truncate with `CASCADE` passed without it, as the spec says |
| 16 | the table left out of one statement that truncates a bill as the owner | `ledger/tests/test_database_rules.py::test_owner_role_cannot_truncate_the_journal` | PostgreSQL refuses a referenced table before it asks a trigger, so the statement does not end "is append-only" |
| 17 | the same-association reference left off | `ledger/tests/test_due_day_tables.py::test_the_database_refuses_a_due_day_that_is_not_well_formed` | a row that names a bill of another association is stored |
| 18 | the fence not forced on the table | `…::test_the_table_is_fenced`, `::test_the_table_has_its_two_triggers_and_its_fence_forced`, `tenancy/tests/test_fence.py` | the table's row security is not forced |
| 19 | a due day before the invoice day let through | `ledger/tests/test_due_day.py::test_the_command_records_a_due_day` | `executed` where `due_before_invoice` is held |
| 20 | the command made to write the day into `vendor_bill` | `…::test_recording_a_due_day_changes_nothing_else`, and the database | "permission denied for table vendor_bill" (above) |
| 21 | the default terms 31 days | `…::test_the_rule`; `world/tests/test_due_replay.py::test_what_is_overdue_is_what_the_worlds_files_give` | `31 == 30`; the list's first bill is due a day later than the world's files give |
| 22 | the row with the latest day made to stand | `ledger/tests/test_due_day.py::test_every_reader_asks_the_one_rule` | the bill whose later row holds the earlier day reads the later day |
| 23 | the default written out again in the list's statement | the same test | with no look at a stored row: by the bill with a row. With the stored row looked at: by the one replacement |
| 24 | the queue's line given the latest of its bills' days | the same test; `work/tests/test_due_first.py::test_the_lines_of_bills_stand_by_the_day_their_first_bill_is_due` | the line's day is the latest, `'2025-04-22'`, and not the earliest |
| 25 | the bills under `open` left in today's order | `ledger/tests/test_due_day.py::test_what_is_due_first_stands_first` | the open bills are not by due day |
| 26 | two bills of one due day by the largest id first | the same test | the list under `waiting` differs at the two of one day |
| 27 | a second statement that reads the page's due days | the same test | two statements name `vendor_bill` |
| 28 | `<=` for `<` | `…::test_the_rule`; `…::test_the_summary_counts_what_is_overdue` | a bill due on the day is overdue; the summary counts it |
| 29 | a paid bill past its day counted | `…::test_the_summary_counts_what_is_overdue` | the two paid bills are counted |
| 30 | `CURRENT_DATE` where `on` is left out | the same test; `…::test_no_reading_reads_a_date_of_today` | `overdue` is no null without `on`; the summary's statement holds `current_date` |
| 31 | a field `due_date` given to `record_vendor_invoice` | `world/tests/test_due_replay.py::test_a_replay_is_as_it_was`; `i2`'s `test_the_ledgers_command_is_as_it_was` | the dump holds an eighth name; the file's digest |
| 32 | the lines of bills left by their names | `work/tests/test_due_first.py::test_the_lines_of_bills_stand_by_the_day_their_first_bill_is_due` | the lines begin with Ash Court, due last |
| 33 | the proposals with the nulls first | `…::test_a_questionnaires_proposal_holds_its_return_by_day_and_stands_first` | the proposals begin with one that has no day |
| 34 | `on` read by the queue and a count of what is overdue in a line | `work/tests/test_due_first.py`, three tests | an item holds a name more, `overdue`; the queue's parameters hold `on` |
| 35 | the new command left out of the table of rules; and its rule given no day | `work/tests/test_things.py::test_the_rule_holds_every_command`, `::test_an_entry_of_every_command_names_what_the_table_states` | a registered command with no rule; `{'day': None} != {'day': '2025-02-04'}` |
| 36 | the new step before the vendors' records | `agents/tests/test_return_by_demo.py::test_the_step_is_the_demos_last` | the list's last line is `load_vendor_records` |
| 37 | the step's key with the day of the run in it | `…::test_the_demo_gains_the_questionnaire_and_leaves_it_to_its_visitors` | no entry under `demo:lender:3` (above) |
| 38 | the step made to draft its questionnaire | the same test; `make check-prod` | the load that gains the step executes three commands for it, `31 == (28 + 1)`; `make check-prod` exits 1: the database holds 12 proposals that wait where 11 are held, and two drafts of a questionnaire where one is |
| 57 | the condition for overdue a constant of the module | `ledger/tests/test_due_day.py::test_every_reader_asks_the_one_rule`, by the one replacement | the summary does not follow the replaced rule |
| 58 | `bill_due_sql` imported by name into the summary's file | the same test | used by that name: the summary does not follow the replacement. Imported alone: the scan finds the import |
| 59 | `due_stored` true for every bill | `…::test_an_assumed_day_says_so` | the bill with no row reads true |
| 65 | a proposal whose questionnaire is finalized given its return-by day | `work/tests/test_due_first.py::test_a_questionnaires_proposal_holds_its_return_by_day_and_stands_first` | the finalized one's proposal holds its day and stands first |

The four breaks of the two new migrations, 7, 15, 17 and 18, were made last, each with `scripts/test_db.sh 1` before its test. After the last the test database and its four copies were built again from the restored migrations, and `agents/tests/test_return_by.py` and `ledger/tests/test_due_day_tables.py` passed, 16 tests. The development database was migrated for no break.

### The screens'

Vitest, but where the browser is named.

| # | Break, as made | Caught by | What the failure said |
|---|---|---|---|
| 39 | the script put before the first run of the browser files | `closeDeskFiles.test.ts`, `inboxFiles.test.ts`; and `web/e2e/lender-questionnaire.spec.ts`, after the script had run | the recipe's last six lines are not the six held; the browser file finds three rows under "Not finished" where it holds two |
| 40 | "Net 30, the default" for every bill | `dates.test.ts`; `pages/Bills.test.tsx`, the tests of W1-29, W1-31 and W1-44 | the terms of a stored day of fifteen days |
| 41 | the mark on the day itself | `states.test.ts`; `dueDay.test.tsx`; and the rows' tests of the three pages | `dueState` gives the state for a thing due on the day |
| 42 | the mark drawn for a paid bill | `pages/Bills.test.tsx`, the row's test | the paid bill's first cell holds a fourth part |
| 43 | a cell of its own for the due day | `pages/Bills.test.tsx`, the row's test; `web/e2e/zz-due.spec.ts`, the test at 1440 by 960 | ten headings where nine are held; the row's first cell of the bill holds no mark |
| 44 | the mark beside the due day on one line | `web/e2e/zz-due.spec.ts`, the test at 1440 by 960 | the Bills table is 1,174.8px wide in a card of 1,114px |
| 45 | the summary asked with no `on` | `pages/Bills.test.tsx`, the test of W1-30 and nineteen more; `pages/Vendor.test.tsx` | the summary's request has no `?on=2026-12-15` |
| 46 | the mark drawn red, by a class written in the page | `states.test.ts`, the scan; `pills.test.tsx` | a page writes a pill's class; the mark is not `pill amber` |
| 47 | `new Date` in `Work.tsx` in the place of `today()` | `dueDay.test.tsx`, the scan; `times.test.tsx` | `Work.tsx` names `Date`; two files build a calendar object |
| 48 | the page's day taken in UTC, in `Bills.tsx` | `dueDay.test.tsx`: "the mark is of the reader's own day, in the reader's own zone" | at the last second of Dec 15, 2026 in Los Angeles the bill due that day carries the mark |
| 49 | the address a `mailto:` link; and a name set as HTML | `pages/Questionnaires.test.tsx`: "an opened questionnaire says when its answers are to go back, and whom to answer" | a link where none is held; a part that holds `<b>` was made an element |
| 50 | the four sent as empty texts | `pages/Questionnaires.test.tsx`, the two existing tests of the payload, unchanged, and the test of W1-34 | a payload of nine names where five are held |
| 51 | a field labelled "Lender's contact name" | `pages/Questionnaires.test.tsx`, the nine labels; `web/e2e/lender-questionnaire.spec.ts` | the labels in order; `getByLabel('Lender')` resolved to 2 elements |
| 52 | the due day sent before `mark_email_recorded` | `pages/InvoiceInboxNextStep.test.tsx`, the test of what is sent and six more; `web/e2e-inbox/inbox-by-hand.spec.ts` | three commands on their way where two are held; the commands sent hold the due day's before the email's |
| 53 | 30 written in the form's line | `pages/InvoiceInboxNextStep.test.tsx`: "the form holds Due after Invoice date, and says what an empty Due means in the server's own numbers" | "Net 30, the default" where the answer's 45 is held |
| 54 | "Record payment" disabled for an overdue bill | `pages/Bills.test.tsx`, the test of W1-31, and twenty-three existing tests that pay a bill | the button is disabled; nothing is sent |
| 55 | the rows sorted again by the page | `pages/Bills.test.tsx`, the row's test; `web/e2e/zz-due.spec.ts`, the first test | the rows are not in the answer's order; the days of the rows on 2025-03-15 |
| 56 | a column **Due** in the file of the vendors' bills by age | `pages/reportCsv.test.tsx`, unchanged | nine columns where eight are held |
| 60 | ", the default" left off an assumed day; and written on a stored day of thirty days | `pages/Bills.test.tsx`, the test of W1-44; `dates.test.ts` | both halves, in both files |
| 61 | the element drawn inside `div.answer-sheet` | `pages/Questionnaires.test.tsx`, the test of a finalized questionnaire, and the existing test of the sheet's four values, unchanged | the element is not before the sheet; the sheet's list holds six values |
| 62 | the rule for paper left out | `styles.test.ts`, the new test; `web/e2e/lender-questionnaire.spec.ts` | no rule hides the element; `.questionnaire-detail dl.questionnaire-return`: expected hidden, received visible |
| 63 | the due day not sent when the second was refused | `pages/InvoiceInboxNextStep.test.tsx`: "the due day is sent though the email's command failed…" and three more | the third command is not among those sent |
| 64 | "Try again" sending `mark_email_recorded` as well | `pages/InvoiceInboxNextStep.test.tsx`: "a due day that was not recorded says so in a line of its own, and Try again sends it alone" and two more | two commands sent where one is held |
| 66 | `span.terms` kept on one line | `web/e2e/zz-due.spec.ts`, the test at 1440 by 960; `styles.test.ts`, the new test | the Bills table is 1,129.5px wide in a card of 1,114px; `nowrap` where `normal` is held |
| 67 | after `key_reuse_mismatch`, the typed day sent to the bill the email names | `pages/InvoiceInboxNextStep.test.tsx`: "after a key that holds another call no due day is sent, and the page says so where a bill then stands" | two commands sent where one is held |

The browser's halves were run on copies of the development database in the state each file meets: 39, 51 and 62 before any browser file, 43, 44, 55 and 66 as the files named `zz-…` meet it, and 52 as the inbox's own file meets it. After the screens' last break Biome and `tsc --noEmit` were clean and Vitest passed 827 tests in 49 files.

## The gates

From a clean state, with `ANTHROPIC_API_KEY` exported empty and the tree committed (`git status --short` printed nothing), on 2026-11-30, on `0d1d082`, by `var/w1_gates.sh`, which runs the seven lines in order and stops at the first that fails. The commits after `0d1d082` change this file alone.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 3 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 36 |
| `make up` | 0 | 18 |
| `make check` | 0 | 1,594 |
| `make check-prod` | 0 | 221 |
| `make down` | 0 | 4 |

- `server tests: 2408 collected, 2377 passed side by side, 31 passed one after another`, with 4 workers, in 995 seconds. `main` has 2,374: this piece adds 34. No test failed side by side, and none was run again.
- Vitest: 827 passed in 49 files. `main` has 799 in 48: this piece adds 28 tests and one file.
- Playwright: 83 passed in `web/e2e/` (`main`: 77; the five of `zz-due.spec.ts` and the new test of the photographs), 1 in `web/e2e-close/`, 1 in `web/e2e-inbox/`.
- Seventy-nine photographs in `var/look/`: seventy-seven by `zz-look.spec.ts` (`main`: sixty-nine) and the close desk's two.
- `scripts/check_return_by.sh`, the gate's last line: the command printed the questionnaire's id and "to return by 2025-03-26" twice, the company held 22,304 audit entries before the second run and after it, and the reading printed "one questionnaire taken in by the system with a return-by day: the second home of assoc-002, to return by 2025-03-26, with its contact, new".
- `make check-prod` (W1-27). The three loads: `load_demo: all 62 steps ran; the company gained 26486 audit entries`, then `28`, then `0`. The reading of the database printed the three questionnaires as wanted: the two of Larkmoor Home Loans, received 2025-03-10, with none of the four, and the one of Tessway Mortgage for the second home of `assoc-002`, received 2025-03-12, to return by 2025-03-26, with Marlow Quince, `marlow.quince@example.com` and `555-0147`, five questions, taken in by the system; one draft, eleven proposals that wait, no answer sheet. Then "Unapplying agents.0007_questionnaire_return_by... OK", "Unapplying agents.0006_inbox_next_step... OK", the three tables read as 3 rows of 8 columns, 3 of 15 and 11 of 11, both migrations applied again, the same reading, and "check_prod: the emails, the codings and the proposals read the same before and after the migration" (finding 2); then the probe, and the browser's sign-in, 1 passed.
- Ruff did not fail on its cache after `git clean`, no container was killed, and no browser test lost to the laptop: a second build's stack ran beside this one for part of the time.
- After the last line the stack is down: `docker ps -a` lists no container of `homeagent-w1` or `homeagent-w1-prod`. The tree is clean.

**Before the gates**, the lines of `make check` were run by hand in its order on `e71e43d` and after (`var/w1_world.sh`, the first run of the browser files, `var/w1_rest.sh`). The first run of the browser files passed 82 of 83: the new test at 1440 by 960 failed, on the confirmation's width (finding 1). With `94673ec` the file passed, 5 of 5, and a second whole run on a restored copy of the database passed 83 of 83. The close desk's file, the inbox's own file and `scripts/check_return_by.sh` passed on their first run.

## The widths at 1440px

As the browser measured them in `web/e2e/zz-due.spec.ts`, with every bill that waits carrying the mark and reading "Net 30, the default": the Bills table is 1,114px wide in a card of 1,114px, and the button of its first and of its last row stands inside the card. The confirmation to pay two bills by bank transfer is 1,114px wide in a card of 1,114px; before finding 1 was put right it was 1,183.4px.

## The figures of "What the founder should see"

**The world the files named `zz-…` meet.** Held by `zz-due.spec.ts` against the helper's figures, and seen in photograph `72`: "Unpaid" 39,114.86 and 25 bills, "To approve" 1,250.00 and 1 bill, "To pay" 37,864.86 and 24 bills, and with the clock at 2025-03-15 "Overdue" 11,372.99 and 9 bills. The first row is `INV-vendor-078-00001`, Feb 2, 2025, due Mar 4, 2025; the last is `DEMO-0001`, Mar 10, 2025, due Apr 9, 2025. Work: "24 bills to pay", "First due Mar 4, 2025"; "1 bill to approve", "First due Apr 9, 2025". All as the spec gives them.

**After the whole of `make check`**, read on the stack by the product's own readings (`bill_summary_row`, the list's statement, `bill_rows` and `page_due_first`), for the day 2026-11-30 handed in, after the gate's lines were run by hand:

- Bills of Taylor Homeowners Association: to approve 2 bills and 2,500.00; to pay 24 bills and 37,864.86; so unpaid 26 bills and 40,364.86; overdue 26 bills and 40,364.86. As the spec gives them.
- The first row is `INV-vendor-078-00001`, due 2025-03-04, its day assumed. `DEMO-0003` is dated 2025-03-10 and due 2025-03-25, its day stored. `DEMO-0001`, due 2025-04-09, assumed, is the last.
- Work, for that association: 24 bills to pay, 37,864.86, first due 2025-03-04; 2 bills to approve, 2,500.00, first due 2025-03-25. As the spec gives them.
- Lender questionnaires that are not finished, in the list's order: Tessway Mortgage, received 2025-03-12, to return by 2025-03-26, Marlow Quince, `marlow.quince@example.com`, `555-0147`, taken in by the system; Harbor Light Mortgage, received 2025-03-12, to return by 2025-03-28, Ines Calloway, `ines.calloway@example.com`, `555-0163`, taken in by a staff member; Larkmoor Home Loans, received 2025-03-10, with none of the four. As the spec gives them.

**On the hosted demo.** Not read: no hosted copy was touched. `make check-prod` holds the three questionnaires on the script's own stack.

## The photographs

Seventy-nine files in `var/look/`: seventy-seven by `web/e2e/zz-look.spec.ts`, `01` to `27` and `30` to `79`, fourteen of them on a telephone, and `28` and `29` by the close desk's file. After the gates I looked at `73` to `78` and at six whose first sight changed, `16`, `20`, `34`, `50`, `56` and `68`; `72` and `79` I looked at in the run before the gates, which drew the same code. I did not look at `04`, `19`, `36`, `53` and `71`, which show the Bills page, the questionnaires' list, the Bills page on a telephone and the two forms as `50`, `74`, `78`, `76` and `79` show them.

- **`72-bills-due`.** The clock at noon of Mar 15, 2025. Four figures in one row: Unpaid 39,114.86 and 25 bills, To approve 1,250.00 and 1 bill, To pay 37,864.86 and 24 bills, Overdue 11,372.99 and 9 bills. The first heading reads "Invoice date" and under it "Due". Each row's first cell holds the invoice day, the due day, "Net 30, the" and "default" on two quiet lines, and for the first nine rows the amber pill "Overdue"; the sixteen after them carry none. The first row is `INV-vendor-078-00001`, Feb 2, 2025 and Mar 4, 2025; the last is `DEMO-0001`, Mar 10, 2025 and Apr 9, 2025, with "Approve". The row of Benjamin, Tucker and Moore holds "No tax form on file" under the name. The table fills its card and every row's button is in view. A row with the mark is five lines high.
- **`73-bills-pay-due`.** "Pay 2 bills", by check, with the column **Due** after **Invoice number**: Mar 4, 2025 and Mar 6, 2025, each with "Net 30, the default" on one line under it and "Overdue" under that. The total's row is empty under **Due**. The card of Operating cash stands under the table: 263,032.14, less 1,540.33, 261,491.81.
- **`74-questionnaires-return-by`.** The clock at noon of Mar 30, 2025. Two rows under "Not finished". The first is Harbor Light Mortgage: "Mar 12, 2025", under it "Mar 28, 2025", under that "Overdue". The second is Larkmoor Home Loans: "Mar 10, 2025" and "No day given". The first heading reads "Received" and under it "Return by".
- **`75-questionnaire-contact`.** That questionnaire open beside the list. Under the head's four names: "Return by", "Mar 28, 2025" and the amber pill beside it; "Lender's contact", Ines Calloway, `ines.calloway@example.com` and `555-0163`, each on a line of its own, as plain text. One thing to look at by eye: the element's values stand about 32px to the right of the head's values, since "Lender's contact" is a longer name than "Association", so the two lists do not read as one.
- **`76-questionnaire-form-return-by`.** The form open above the list: after **Received** the quiet line "The next four fields are optional.", then **Return by**, **Contact name**, **Contact email**, **Contact phone**, then the questions. The keyboard's ring is on **Association**.
- **`77-work-due`.** The clock at noon of Mar 15, 2025. "1 bill to approve", 1,250.00, "First due" and under it "Apr 9, 2025", no mark; "24 bills to pay", 37,864.86, "First due", "Mar 4, 2025" and "Overdue". The words and the day stand on two lines in the day's cell, which is as wide as it was.
- **`78-bills-due-small`.** At 390 by 844 the four figures stand two and two, the table scrolls inside its card, and the first row's first cell holds its two days, the terms on two lines and the mark. Nothing is wider than the window.
- **`79-inbox-form-due`.** The third email open, the form beside it: **Due** after **Invoice date**, of its neighbours' height, and close under it the quiet line "Leave empty for Net 30, the default: due 30 days after the invoice date."
- **`16-work`** and **`56-work-things`**, taken on the day of the run: every line of bills reads "First due" with its day and "Overdue".
- **`20-questionnaire`.** The finalized questionnaire: "Return by", "No return-by day was given." and "Lender's contact", "No contact was given." stand above the lender's name, outside the sheet. The list beside it holds the three, the first with "Mar 28, 2025" and "Overdue", the other two with "No day given".
- **`34-bills-confirmation`** and **`50-bills-standing`**, taken on the day of the run: "Overdue" equals "Unpaid", 39,114.86 and 25 bills, and every row carries the mark. In `50` the row of Benjamin, Tucker and Moore holds the vendor's mark under the name and "Overdue" under its due day, and is no higher than its neighbours.
- **`68-inbox-record-form`.** The form is one field and one line taller than it was: at 960px the field of **Description** and the two buttons now stand below the window's lower edge, where before the first button was cut by it.

## Not verified

- **That an approval or a payment is never held back by a due day, as behaviour.** The spec names no test for it, and none was added (rule 11 of the task). What is shown is that no command imports the rule or names the table, that a bill in any state takes a due day, and on the page that "Record payment" is enabled for an overdue bill as for any.
- **That the eval's keys hash as they did.** The spec's part 2 says so; the demo's two keys are held, the eval's are not. No model was called and no set of a golden file was run.
- **No hosted copy was touched.** Lines 9 and 16 of the walk in `docs/hosting/railway.md` were written from the tests, the photographs and `make check-prod` on this laptop, and are to be checked after the first release that carries this piece. The figures the spec gives for the hosted demo's Bills page were not read anywhere.
- **`make check-years` was not run.** No file of `server/world/replay.py`, no oracle, no verify command and no command the replay sends changed.
- **`make check JOBS=1` was not run** as a gate. The gate ran with its default of 4 workers.
- **The look was judged by me, from the photographs, in Chromium, at two sizes of window**, with the browser's clock set for the eight new ones. No other browser was opened.
- **The cost of the orders on many rows.** The stored due day is looked up for each bill, and the questionnaires' order reads a column with no index. Neither was measured on more than the world's bills and a handful of questionnaires, as the spec's known limits say.
- **A bill dated in the year 9999 in a statement.** `due_day` is held for 9999-12-15; `bill_due_sql()` was not run on such a bill, since no command records one.
- **An empty `on=` on the summary** was not tried: the criterion names `2025-02-31` and a text that is no day.
- **An address of no shape typed into the form's field.** jsdom does not check a field of type email when a form is sent in the page tests, and no browser test types one; the server's refusal is held by the server's test.
- **The by-hand form's failures in a real browser.** A third command that is refused or brings no answer, the two buttons standing together, and a first command with no answer are shown in the page tests with stubbed answers; the inbox's own browser file sends the three commands once, and all three are carried out.
- **Where the form closes on an email that a person set aside in that moment and that names no bill**, the typed day is gone and no line says so (decision log, item 22). No test holds it either way.
- **A stack kept with `KEEP=1`** after `make check-prod` was not looked at: by finding 2 it shows the demo's third questionnaire with no return-by day.
- **W1-38's clause "that vendor's mark beside its name"** is not held as worded (finding 1).
- **Two due days recorded for one bill within one thousandth of a second**, which the known limits accept, were not tried.

## Proposed text for `CLAUDE.md`

The build does not change `CLAUDE.md`. This is the spec's text, fitted to the file as this branch has it and to what was built.

**A section, "Due day rules", after "Inbox rules":**

1. A bill's due day has one rule, in `server/ledger/due.py`: `due_day` for a bill, `is_overdue` for a bill on a day, and for a statement the join `BILL_DUE_JOIN`, the day `bill_due_sql()`, whether it is stored `bill_due_stored_sql()` and the condition `bill_overdue_sql()`, each built when it is asked. It is the day stored for the bill, and where none is stored the invoice day plus `DEFAULT_TERMS_DAYS`, 30, a setting written there once. Whoever shows, orders by or counts a due day calls it there, on the module, at the time it is asked, and imports none of those names for itself; a test holds that, and that no command imports the module.
2. A due day is a row of `vendor_bill_due_day`, recorded by `record_vendor_bill_due_day` and never changed or deleted. The row recorded last stands, which is the row with the greatest id. `record_vendor_invoice` holds no due day and no bill is altered: a payload is hashed whole, with every field at its default, so a field added to a command a replay sends would change the stored hash of every earlier call.
3. A payload that gains a field after calls of its command were stored leaves that field out of what it dumps when the field is not given, as `receive_lender_questionnaire` does by `LATER_FIELDS`, and a test holds an earlier call's hash. Only the schema a request is read by is held for such a payload. A command the world's replay sends gains no field.
4. No reading reads a clock for a due day. The day comes from the page, as `on`, and `today()` of `web/src/today.ts` gives it. The board's, the queue's and the shell's readings take no day and count nothing overdue.
5. Overdue is a mark and no state of the books: a thing that waits whose day is before the page's day. A thing due on that day is not overdue. It is worked out by `dueState` of `web/src/states.ts` for a row and by `bill_overdue_sql()` for the summary's figure, and a browser test holds the two to each other and to figures worked out from the world's files, with the browser's clock set. No count of days stands in a row.
6. What is due first stands first: the bills that wait by due day, the questionnaires that are not finished by return-by day, those with none after them in the order they had, and Work the same way. No order comes from the day's date.
7. A due day marks and never blocks. No command of the ledger reads one.
8. A due day and a return-by day stand in the cell of the day they follow, under it, and their mark under them: no list gains a column for either (look rule 15). None of the seven files a table of the Statements page or the Trial balance is taken away as holds a due day.
9. A table that references a bill is named in every statement of a test that truncates that bill as the owner to reach a trigger.
10. A day that is assumed says so. The bills' reading sends `due_stored` with `due_date`. A page writes a stored day with its terms and an assumed one with ", the default" after them, by `termsInWords` of `web/src/dates.ts`, and the by-hand form says what an empty **Due** means, in the server's own number of days. The mark of what is overdue stands on either. A line of bills on Work states its first due day by the one rule and does not say which it is.
11. On the by-hand form the due day is the bill's: it is sent as a third command whenever the bill was recorded, also when the command that has the email name its bill was not carried out. Each of the two says its own failure and has its own way to try again, and while one request is on its way both buttons are disabled. Where the first command was refused since the email's key holds another call, no due day is sent.

**Questionnaire rule 1**, after its two sentences: "The day a lender asks for the answers by and the lender's contact, a name, an email address and a phone number, are taken in with the questions, each optional, and are stored as they came."

**Questionnaire rule 5**, after its first sentence: "Neither the return-by day nor the lender's contact is on it or in a request: `build_request` names what a request holds, and a test reads what the stand-in is handed."

**Questionnaire rule 6**, after "A question, an answer, a value and a reason are shown as text and never set as HTML.": "So are a contact's name, its email address and its phone number. They stand with the return-by day in an element of their own on the opened questionnaire, outside the answer sheet, and are not printed."

**Bills page rule 7**, after its sentence: "The summary's figure of what is overdue is of the day a request hands in."

**Work rule 2**, after "and a vendor's standing is in `server/vendors/standing.py`": ", and a bill's due day is in `server/ledger/due.py`".

**Work rule 4**, after "as one line with their count and their total, `total_cents`": ", and the day the first of them is due, `due`, which a proposal of a questionnaire's draft holds too, for the questionnaire's return-by day while the questionnaire is not finished".

**Look rule 15**, after its second sentence: "A bill's due day, its terms and the mark of what is overdue stand under the invoice day, in that cell, and a questionnaire's return-by day and its mark under the day received. The terms alone may break between their words, so that the cell asks for no more width than a day." And, if finding 1 stands as built, for "and beside the name in the confirmation" read "and in the confirmation beside the name while there is room, and under it where there is none".

**Inbox rule 10**, after its last sentence, if finding 2 stands as it is: "Since the due days that step also takes the questionnaires' four columns back and forward, with the values the demo's 62nd step stored: on the script's stack they then read null."

**Hosting rule 4**, after "then the two commands of `scripts/check_vendor_records.sh`, the vendors' records": ", then the command of `scripts/check_return_by.sh`, one lender questionnaire with a return-by day and a contact".

**In the row `make check`:** at the end of the list of what it runs, after "then the inbox's own browser file, alone", add ", then `scripts/check_return_by.sh`"; and after the sentence on `scripts/check_vendor_records.sh`: "The last script takes in one more lender questionnaire, with a return-by day and a contact, for the second home of `assoc-002`, runs the same command again, which must execute nothing, and reads that the company holds that one, new." For "and take in a third questionnaire through the form its button opens" read "and take in a third questionnaire, with a return-by day and a contact, through the form its button opens". For "fourteen files named `zz-…`" read "fifteen", and for "photograph sixty-nine screens" read "photograph seventy-seven screens"; and to what those files do add: "hold the order of the bills that wait, their due days and the figure of what is overdue, on two stated days of the browser's clock, to figures worked out from the world's files, and read a questionnaire's return-by day and its contact". Of the inbox's own file, after "and shows the chosen vendor's standing": ", with a due day"; and for "the three commands in the Audit log" the sentence stands. To what the stack is left with: for "and three lender questionnaires, one finalized and two new" read "and four lender questionnaires, one finalized and three new, two of them with a return-by day and a contact", and after "one more that a manager recorded by hand from the inbox" add ", with a due day fifteen days after its invoice day".

**In the row `make check-prod`:** for "and that the company holds the two lender questionnaires of the demo's 53rd step and no answer sheet" read "and that the company holds the two lender questionnaires of the demo's 53rd step, with no return-by day, the one of its 62nd, with its return-by day and its contact, and no answer sheet".

**The paragraph of the commands**, after the sentence "It is the demo's 53rd step, and `make check` runs it on the development database in `scripts/check_lender_questionnaire.sh`.": "`manage.py seed_lender_return_by --dir D` takes in one more lender questionnaire for the second home of `assoc-002`, with a return-by day and a lender's contact, and drafts nothing; run again it executes nothing, whatever a person has done with it. It is the demo's 62nd step, and `make check` runs it on the development database in `scripts/check_return_by.sh`." And after "and `--steps 59` what it held before it gained its vendors' records" add ", and `--steps 61` what it held before it gained its questionnaire with a return-by day".

**The paragraph of the current specs**, after the sentence on a next step in the inbox: "When a thing is due is `docs/specs/w1-when-it-is-due.md`: a return-by day and a lender's contact on a questionnaire, a due day on a bill by one rule, what is due first standing first, and a mark for what is overdue on the reader's own day."

## Merged

Merged into `main` on 2026-11-30 as the merge of `30bf958`, by the founder's session, on the user's word that each new piece is merged as it passes the founder's session's checks. `30bf958` is the build's `ccde6db` with one commit of the founder's session on it, which changes one browser file of `main` and nothing of the product; it stands on `main` at `10021f4`, which held this piece's spec and the spec of names and records and nothing after them, so the merge adds nothing to it.

**Settled by the founder's session, of the build's three findings and of what it left to decide:**

1. **The confirmation's width (finding 1).** The rule `.confirmation-bills td:first-child` stands: a vendor's mark stands beside the vendor's name while there is room, and under it where there is none. Look rule 15 says so now, and the spec's section "Amended at the merge". `.work .day-line` stands too.
2. **The step of `scripts/check_prod.sh` that took the agents' app back (finding 2).** It was taken out with this merge, by the founder's session, in the commit that records it. The step came with the inbox's next step, for the one release that carried the migration `0006`, which the hosted copy holds since 2026-11-29. Taking one migration of an app back takes every later one back with it, so with this piece's `0007` it dropped the four columns and what the demo's 62nd step stored in them. The readings of the questionnaires stand before where it stood. Inbox rule 10 and the two specs say so.
3. **Break 43 (finding 3)** is caught by W1-29's page test and by `web/e2e/zz-due.spec.ts`; the spec's section says so.
4. The fourth figure is not drawn for an answer whose `overdue` is null; the lines outside rule 4's places stand; the classes the spec does not name stand; one assertion's index in `web/src/inboxFiles.test.ts` stands, and inbox rule 8 now says that one script follows the inbox's own browser file.

**The founder's session's own checks:**

- Fifty-two breaks on `ccde6db`, one at a time, each restored, all caught. Twenty-nine through the server's tests: the default terms at 45 days; a bill due on the day overdue, by the function and then in a statement; a paid bill overdue; the due day recorded first standing; a stored day not read in a statement; an assumed day said to be stored; the function not reading a stored day; a due day before the invoice day taken; the command storing the invoice day; the open bills newest first; the bill due last first; a page's last bill as the next page's first; an approved bill past its day not counted overdue; a command of the ledger importing the rule; a line of bills holding its latest due day; a finished questionnaire's proposal keeping its day; the proposals standing as they stood; the lines of bills by name alone; a questionnaire with no day first; the questionnaires of one state newest first; the next page losing the questionnaires with no day; the list sending no return-by day; a contact's address read as its name; the form's reading writing the number of days itself; a field that was not given stored and hashed; a contact's address put in lower case; the phone number stored as the name; two due days of one bill reading alike in the log. Two through the ledger's migration, the test database made again for each: the app role keeping `UPDATE` and `DELETE` on the due days, and a due day naming another association's bill. Twenty-one through the screens' tests: a thing due today marked overdue; a thing that does not wait marked; "Overdue" on red; an assumed day not saying so; a bill due on its invoice day reading "Net 0"; a paid bill's row marked; the confirmation to approve holding the column **Due**; the summary asked with no day; the fourth figure as what waits; a line of bills saying "Return by"; Work marking nothing; a finalized questionnaire's row marked; a row with no day saying "None"; an empty return-by day sent; a contact's address shown as its name; a due day before the invoice date sent; an empty **Due** sending the third command; a refused due day saying nothing; a due day offered for another call's bill; "Try again" sending another day; and the form writing the number of days itself.
- The gate from a clean state on `ccde6db`, with `ANTHROPIC_API_KEY` exported empty, ended with one browser test failed of 83: `web/e2e/portal.spec.ts:360`, a test of `main` that this piece does not change. It finds the heading of the Owners page loosely, and the header above the tabs holds a heading of the association's name, "Taylor Homeowners Association", which holds the word. Once the header has its reading the test finds two headings, so it passed or failed by which of the two was drawn first, and failed beside another build on the laptop. The founder's session gave the two places the exact name (`30bf958`); look rule 9 now says so. Nothing of the product changed.
- The gate again from a clean state, on `30bf958`: `make check` exit 0 in 1616 seconds. `server tests: 2408 collected, 2377 passed side by side, 31 passed one after another`; 827 Vitest in 49 files; 83 Playwright, then 1 for the close desk and 1 for the inbox; 79 photographs; the tree unchanged after it.
- `make check-prod`: exit 0 in 208 seconds on the branch, and again on `main` after the merge with the step taken out, before the push.
- The diff was read against the spec's closed lists. Of the paths the spec lists as not changed one file is changed, `server/tenancy/tests/test_fence.py`, at the places rule 4 names. Two migrations are new and none is changed. `server/ledger/commands/record_vendor_invoice.py` is not in the diff, nor any other command of the ledger but the new one. No line of a package file, a Compose file, a `Dockerfile`, the shell, `App.tsx`, a spec, `docs/evals/` or `CLAUDE.md` is changed. No test is skipped, none is taken out, three are renamed for a count or a place that moved, and no check is silenced.
- The server's code was read whole: the rule, the command, the two migrations, the bills' list and summary, the queue's two statements, the questionnaires' order and what the command that takes one in gained.
- The photographs `72`, `73`, `75`, `77` and `79` were looked at. `72`: four figures, "Overdue" 11,372.99 and 9 bills with the clock at Mar 15, 2025; under each invoice day the due day, "Net 30, the default" on two quiet lines, and for the first nine rows the amber mark; every row's button in view; a marked row is five lines high. `73`: "Pay 2 bills" with the column **Due**, each day with its terms and its mark, and the card of Operating cash under the table. `75`: an opened questionnaire with "Return by", its day and the mark, and the lender's contact on three lines of plain text. `77`: the two lines of bills with "First due" and a day, the second marked. `79`: the by-hand form with **Due** after **Invoice date** and the line that says what an empty field means.

**Recorded with this merge:** `CLAUDE.md` takes the proposed text: the spec's sentence, a section "Due day rules" of eleven, a sentence more in questionnaire rules 1, 5 and 6, in Bills page rule 7, in work rules 2 and 4 and in hosting rule 4, look rule 15 with the due day's place and the confirmation's mark, look rule 9 with the exact name of a heading, inbox rules 8 and 10, the rows of `make check` and `make check-prod`, and the commands' paragraph. The look spec takes the four amendments of this piece's spec. This piece's spec and the inbox's each gain a section on what was settled at the merge. `docs/hosting/railway.md` says that line 15 of the walk held on the hosted copy on 2026-11-29, as the founder read it. `scripts/check_prod.sh` loses the step.

**What stays open:** that an approval or a payment is never held back by a due day is shown by what the commands import and not by a test of the behaviour; the by-hand form's failures are shown with stubbed answers and in no browser; on a day after the world's own days every bill that waits reads "Overdue", on the hosted copy too, and lines 9 and 16 of the walk are to be read there after the first release with this piece; a marked row of the Bills list is five lines high; on an opened questionnaire the new element's values stand to the right of the head's; and at 960px of height the by-hand form's last field and its buttons stand below the window's edge.
