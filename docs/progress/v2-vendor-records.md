# Vendor records: what is on file for a vendor, and a vendor's standing, progress

Spec: `docs/specs/v2-vendor-records.md`. Branch: `v2-vendor-records`, cut from `main` at `5eae4c1`. Built by one agent in its own worktree, `homeagent-v2`, with its own two Compose projects. No other checkout was read, no website was opened, and nothing calls a model: `ANTHROPIC_API_KEY` is empty in `.env` and was exported empty in every shell that ran a make or a Compose command. Choices the spec left open are in `docs/decision-logs/0062-v2-choices.md`.

This file is kept up to date as the work goes, so that the work can be picked up from it.

## Where it stands

**Done, on 2026-11-29, and joined with `main` at `7aa13b9`.** Every criterion, V2-1 to V2-37, is shown by the test it names. The 44 deliberate breaks of the spec were each made and seen caught, two of them after the test was strengthened. From a clean state `make check` and `make check-prod` exit 0, on the piece alone (`37ad785`) and on the joined tree (`3e4f096`), which holds what waits first (`u4`) as `main` has it.

The head is the commit that enters these lines; the tree under it is `3e4f096`'s but for this file. The tree is clean and both Compose projects are down. Nothing was pushed, and nothing was merged into `main`.

Two stops were put to the founder's session and answered on the same day: three counts of `web/src/words.test.tsx` outside rule 4's list, and an early read in `web/e2e/zz-words.spec.ts`, a test of `main`, which `main` now holds repaired. The join is under its own heading, next.

## The join with `main`

On 2026-11-29 the founder's session merged what waits first (`u4`) into `main`, at `7aa13b9`, and asked for one merge of `main` into this branch, proved by the gates again. The gates of the piece alone had just ended well on `37ad785` ("The gates"). Nothing was pushed and nothing was merged into `main`.

**The merge commit** is `904f069`: a merge and no rebase, made in this worktree with the tree committed, the stack down and no gate running.

**The conflicts.** Four files held both pieces' lines in one place. Each was resolved by the spec's "Where this piece meets the others" and by "What the second of the two to merge joins" of `docs/progress/u4-what-waits-first.md`.

| File | Where | How it was resolved |
|---|---|---|
| `web/e2e/zz-look.spec.ts` | the head comment, in two places; `NAMES`; the new tests before the last | "fifty-three screens, nine of them in a window of 390 by 844"; `48` to `50` are named as the vendors' records' and `51` to `55` as what waits first's; the names stand in the order of their numbers; this piece's test, "photographs the vendors' records", stands before that piece's, and both before the last |
| `web/e2e/zz-words.spec.ts` | the wait before the vendors' columns are read | one copy, `main`'s, with its comment of two lines; this branch's own copy of the line went. Seven columns are counted, as before. Against `main` the file differs in the two lines rule 4 names and in nothing else |
| `web/src/states.test.ts` | the words the scan of the pages looks for | one list with both pieces' words: "Not finished" after "Unpaid", and this piece's four at its end |
| `web/src/styles.test.ts` | the end of the file, where each piece added its test | both tests, this piece's first and that piece's last, as its progress file says its test is |

**What merged by itself** and was read again: `web/src/states.ts`, `web/src/words.test.tsx`, `web/src/look.test.tsx`, `web/src/pills.test.tsx`, `web/src/styles.css`, `server/agents/tests/test_runs_demo.py` and `docs/hosting/railway.md`. `make types` was run on the joined tree and wrote the two generated files exactly as the merge had left them; nothing of them was changed by hand.

**Two places where the pieces met and no conflict showed.**

1. **Both pieces named the line of a form's two buttons `form-buttons`.** `main` has one rule for every form, `.form-buttons`, and this piece had `.vendor-record .form-buttons` before it in the file, which the linter then marked: a rule that weighs less after one that weighs more. This piece's rule went, in the merge commit, and its three forms are laid out by `main`'s rule, with 8px between the buttons where there were 10px. The class left this piece's list of classes in `styles.test.ts`. No rule and no test of `u4` was changed (decision log 0062, item 54).
2. **Look rule 14 came to `main` with `u4`**: a form behind a button takes the keyboard's place into its first field when it opens, and gives it back to the button when it closes. The three forms of a vendor's page stood behind buttons, opened in place and closed on success and on Cancel, and left the keyboard's place where it was. They follow the rule now (`6c4d3a5`): a new test in `Vendor.test.tsx` holds each form's first field, its button after Cancel and after a command that is carried out, and two breaks of the build's own, x22 and x23, were made and caught by it (decision log 0062, item 55).

Look rule 13 asks nothing of this piece: the list of the vendors is no list of things that are decided or finished one by one, and opens on all of them, as the spec says. Look rule 4 as `main` now words it names a vendor's link back to **Vendors**, and `look.test.tsx` holds `Vendor.tsx` among the five files that write such a line: the line stayed where it was.

**No test of `u4` broke on the joined tree, and none was changed.** Its 18 server tests, its 22 Vitest tests and its 6 browser tests passed in the gates below, beside this piece's.

**The lines of rule 4 that `u4` moved**, each found again by what it holds. The first number is the line on `main` at `5eae4c1`, as "Edits to existing tests" gives it, and the second the line on the joined tree.

| File | What the line holds | Was | Is |
|---|---|---|---|
| `web/src/states.test.ts` | `vendor` with `inactive` alone, and the two new tables after it | 149-153 | 150-165 |
| | the comment's last line | 176-178 | 190 |
| | 59 states | 197 | 209 |
| | the words the scan looks for | 364-365 | 380 |
| `web/src/words.test.tsx` | 51 commands, four times; 102, twice; `8 + 52` | 106, 109, 155, 195; 235, 248; 251 | the same lines |
| | the bill's vendor with a mark | 561-566 | 563-569 |
| | the vendor's answer with its five names | 575-609 | 615-661 |
| | the list's item with a standing | 1279-1293 | 1345 |
| | the vendor's page with its new days | 1307-1313 | 1369-1376 |
| `web/src/look.test.tsx` | the second bill's vendor with a mark, the other two in good standing | 424-463 | 430-435 |
| | the comment | 465-467 | 471-473 |
| | the row with the mark's words | 538-548 | 547-549 |
| | the confirmation to pay, and the line after the total | 618-633 | 636-638, 645-646 |
| `web/src/pills.test.tsx` | the two import lines | after 23 | 24-25 |
| | the bill's vendor with `standing: null`, twice | 86, 130 | 88-92, 136-140 |
| `web/e2e/zz-words.spec.ts` | 52 choices; "Standing" | 213, 573 | 213, 594 |
| `web/e2e/zz-look.spec.ts` | the import of the helper | after 10 | 11 |
| | the head comment | 12-31 | 15-28 |
| | the three names | 36-82 | 86-88 |
| | the new test | before 1091 | 1125-1172 |
| `server/agents/tests/test_runs_demo.py` | the comment and `ALL = 61` | 32-34 | 34-37 |
| `docs/hosting/railway.md` | 61 steps; the paragraph on what the demo gained; line 14 of the walk; the paragraph on the lines; 61 again | 147, 156, after 183, 185, 206 | 147, 156, 184, 186, 207 |

The other files of rule 4 were not changed by `u4`, and their lines are where "Edits to existing tests" says.

**The counts of the joined tree.** Twelve files named `zz-…`, where `main` has eleven. Fifty-three photographs of `zz-look.spec.ts`, where `main` has fifty, and the close desk's two: 55 files in `var/look/`.

**The gates on the joined tree**, from a clean state on `3e4f096`, the tree committed and `ANTHROPIC_API_KEY` exported empty, each step run once and in this order by the script that ran the piece's own gates. `git status` was empty before the first step and after the last.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 0 |
| `git clean -Xdf -- server web` | 0 | 1 |
| `docker compose --profile tools build --no-cache` | 0 | 31 |
| `make up` | 0 | 21 |
| `make check` | 0 | 1,333 |
| `make check-prod` | 0 | 201 |
| `make down` | 0 | 3 |

- `server tests: 2294 collected, 2265 passed side by side, 29 passed one after another`: the 2,276 of the piece alone and the 18 of `u4`. No test failed side by side.
- Vitest: 683 passed in 39 files: the 660 of the piece alone, the 22 of `u4` and the one of the keyboard's place.
- Playwright: 64 passed, and 1 for the close desk: `main` has 59 and 1.
- The photographs: 55 files in `var/look/`, the 53 of `zz-look.spec.ts` and the close desk's two.
- `scripts/check_vendor_records.sh`: the file is the pinned one; the first load executed 695 commands in 1.426 seconds and the second replayed 695 in 0.523 seconds; 121 tax forms, 439 certificates and 135 licenses after each.
- `make check-prod`: the three loads gained 26,485, 28 and 0 audit entries, and the database holds 121 tax forms, 439 certificates and 135 licenses.
- Ruff did not fail on its cache after the clean, no container was killed for memory, and nothing of Docker was changed.

**The photographs of the joined tree, by eye.** `48`, `49` and `50` are as "The photographs" describes them. Of the pages both pieces touch: `04-bills` has the mark under the vendor's name and all ten columns in view; `21-vendors` and `22-vendor` are as described; `12-audit-log` has no line of links under its title, as `u4` left it, and its two filters; `54-packet-form-version`, a form of `u4` whose two buttons are laid out by the one rule this piece's forms now share, stands as that piece's progress file describes it. The three forms of a vendor's page were photographed open on the joined tree, apart from the list: in each the labels stand on one line, every field is 38px high, the two buttons stand side by side, and the keyboard's place is in the first field of the form opened last; in the browser each form took the place into its first field, and "Cancel" gave it back to "Record a tax form".

## Steps

- 2026-11-29: Read the brief, `CLAUDE.md`, the spec, `m2-1-governing-documents.md` with `server/world/documents.py`, `documents_load.py` and `scripts/check_documents.sh`, the look spec, `u3-one-set-of-words.md` for `commands.ts`, `states.ts` and `times.tsx`, and the progress file of `u6`. The spec was read again part by part as each part was built.
- 2026-11-29: The world's file: `server/world/vendor_records.py`, the offset in `params.py` and `build_vendor_records` (`a921c5f`). The draws, the counts and the five vendors were worked out at once and agree with the spec; the hash was pinned.
- 2026-11-29: The app `server/vendors/`: the three tables and their migration, the three commands, the settings and the rule (`6147417`). The migration was run forward, backward and forward again on the development database, and `makemigrations --check` finds nothing to add.
- 2026-11-29: The three readings, the fixture's three commands and the edits rule 4 names for the server's listing tests, with the app's tests and `test_vendor_standing_api.py` (`d3c0db5`).
- 2026-11-29: The loader, its two commands, the two make targets, the check script and its line in `make check`, with the world's tests (`5267d57`).
- 2026-11-29: The demo's two steps, the six tests that count the steps, and `docs/hosting/railway.md` (`a16eb92`).
- 2026-11-29: The screens: the generated files, the phrases, the day, the states, the three pages and the style sheet, with the edits rule 4 names (`bee2c31`, `133c8f0`, `b899a57`), and then the new tests of the screens (`14a4ba9`).
- 2026-11-29: **A stop, and its answer.** `web/src/words.test.tsx:235` counts two audit entries for each command and is not in rule 4's list. It was not changed; the founder's session was asked, and allowed that edit and the like of it: a count that moves only because there are three commands more, in a test rule 4 already names. See "Edits to existing tests", the last table.
- 2026-11-29: `test_vendor_year_payments.py`, `test_vendor_records_demo.py`, the production check and the two comments (`7d18893`); the browser files (`93f0390`).
- 2026-11-29: A first whole `make check`: exit 2 after 1,353 seconds, at the browser files, 55 passed and 3 failed; everything before them passed. Two failures were the new browser file's own and one was an early read in `web/e2e/zz-words.spec.ts`, a test of `main`.
- 2026-11-29: **A second stop, and its answer.** That test waits for the heading of the list of the vendors and then reads the head of the table at once, at `:569-570`, lines rule 4 does not name. It was not changed; it was timed, tried against the page as `main` has it, and put to the founder's session, which allowed one line after `:569`. See "Deviations", item 1.
- 2026-11-29: The three failures repaired (`18c6a1f`); the list's test brought to the spec's forty-one vendors and fifteen new server tests given their three marks (`749d168`).
- 2026-11-29: The deliberate breaks. Two found a test too weak, and each test was strengthened and the break made again (`ecb45a5`, `a1fedbb`): see "Deliberate breaks".
- 2026-11-29: The photographs looked at. Two things were repaired for the look: a bill's mark stands under the vendor's name, and the fields of a row have one height (`fcb9b82`).
- 2026-11-29: The gates from a clean state, on the piece alone: see "The gates".
- 2026-11-29: **The join.** The founder's session merged what waits first into `main` and asked for one merge of `main` into this branch: `904f069`, and the keyboard's place of the three forms (`6c4d3a5`). The gates again on the joined tree. See "The join with `main`".

## The acceptance criteria

Every criterion is shown by the test it names. The server's tests are under `server/`, the screens' under `web/src/`, and each ran in the gates below.

| Criterion | Result | Test |
|---|---|---|
| V2-1 | pass | `world/tests/test_vendor_records.py::test_vendor_records_are_deterministic` |
| V2-2 | pass | `test_rows_follow_the_draws_and_the_rules`, with `test_too_few_vendors_for_the_five` |
| V2-3 | pass | `test_draw_order`, `test_the_five_are_what_the_founder_should_see`, with `test_the_new_parameter_is_the_specified_one` |
| V2-4 | pass | `test_nothing_real_in_vendor_records` |
| V2-5 | pass | `test_build_vendor_records_checks_the_pinned_hash`, `test_the_module_imports_nothing_of_the_application`, `test_the_module_keeps_the_worlds_rules`, and `world/tests/test_money.py::test_vendor_records_arithmetic_is_whole_numbers` |
| V2-6 | pass | `vendors/tests/test_commands.py::test_each_command_stores_its_row` |
| V2-7 | pass | `test_payload_rules` |
| V2-8 | pass | `test_only_a_person_records`, `vendors/tests/test_registry.py::test_registry_holds_the_three_commands`, with `test_the_three_commands_register_at_start_up` |
| V2-9 | pass | `vendors/tests/test_tables.py`: `test_the_tables_refuse_changes`, `test_a_row_keeps_the_rules`, `test_rows_cannot_be_changed_by_the_owner_role`, `test_owner_role_cannot_truncate_the_tables`, `test_triggers_and_privileges_exist` |
| V2-10 | pass | `vendors/tests/test_tables.py::test_the_tables_are_fenced`, `tenancy/tests/test_fence.py` |
| V2-11 | pass | `vendors/tests/test_standing.py::test_each_state_and_their_order`, with `test_the_days_that_count_as_soon_are_read_when_asked` |
| V2-12 | pass | `ledger/tests/test_vendor_standing_api.py::test_the_three_readings_give_one_standing`, with `vendors/tests/test_standing.py::test_which_row_stands_is_the_row_recorded_last` and `test_the_condition_is_the_rule` |
| V2-13 | pass | `test_no_reading_reads_a_date_of_today`, with `vendors/tests/test_standing.py::test_the_rule_reads_no_clock_and_nothing_of_the_ledger` |
| V2-14 | pass | `test_the_list_gives_each_vendor_its_standing` |
| V2-15 | pass | `test_a_vendors_records_and_years` |
| V2-16 | pass | `world/tests/test_vendor_year_payments.py::test_a_years_payments_are_the_worlds_by_association` |
| V2-17 | pass | `test_a_bills_vendor_carries_its_standing` |
| V2-18 | pass | `vendors/tests/test_does_not_block.py`: `test_a_standing_does_not_block_a_bill`, `test_no_command_of_the_ledger_reads_a_vendors_record` |
| V2-19 | pass | `test_the_readings_change_nothing`, `vendors/tests/test_settings.py::test_the_settings_are_the_specs`, with `test_registry.py::test_the_classifications_and_the_kinds_are_written_once_in_each_place` |
| V2-20 | pass | `world/tests/test_vendor_records_load.py::test_world_vendor_records_load_and_verify`, with `test_load_vendor_records_needs_its_files_and_the_worlds_own_records` and `test_load_vendor_records_stops_at_a_refusal` |
| V2-21 | pass | `test_verify_vendor_records_sees_each_difference` |
| V2-22 | pass | `scripts/check_vendor_records.sh` inside `make check`: see "The gates" |
| V2-23 | pass | `world/tests/test_vendor_records_demo.py` (its two tests), `world/tests/test_load_demo.py`, `world/tests/test_hosting_procedure.py` |
| V2-24 | pass | `make check-prod`: see "The gates" |
| V2-25 | pass | `today.test.ts` (four tests), and `times.test.tsx`: "the reader's day is the day of the clock in the reader's zone" |
| V2-26 | pass | `pages/Vendors.test.tsx`: "the standing of each vendor is a pill with its words, or an empty cell"; "Show and As of are kept in the address, with the search, and the list is asked with them"; the three cases of an `on` that is no day; "under Needs attention an empty list says that no vendor needs attention" |
| V2-27 | pass | `pages/Vendor.test.tsx`: the cases of the standing in its place; "the three cards of what is on file, their columns, their days and their states"; "the seven classifications in words, and the one line of an empty card"; "the card of a year: the threshold, each association's row, the sum and the limits"; the cases of the tax form's line; "the year, the bills' filter and the day keep each other in the address" |
| V2-28 | pass | `pages/Vendor.test.tsx`: the cases of who is offered the buttons; "each form sends its one command, and a carried-out command closes the form and reads the vendor again"; "a refusal keeps the form and says why, and an unchanged form is sent again under its key" |
| V2-29 | pass | `pages/Bills.test.tsx`: "a bill's row carries its vendor's mark after the link, and no other row changes"; "the confirmation carries the mark, and says before a payment that it is not refused"; "a marked bill is approved and paid as any other, with today's payload"; the cases of the day the list is asked with |
| V2-30 | pass | `states.test.ts`, `pills.test.tsx`, `look.test.tsx`, `styles.test.ts`, `commands.test.ts`, `pages/AuditLog.test.tsx`, `words.test.tsx`, and `tsc` for `api/commands.typecheck.ts` |
| V2-31 | pass | `web/e2e/zz-vendor-records.spec.ts`, four tests, in the gate's world |
| V2-32 | pass | `web/e2e/zz-look.spec.ts` ("photographs the vendors' records" and its last test), `zz-words.spec.ts`, `zz-vendors.spec.ts` |
| V2-33 | pass | `ledger/tests/test_vendor_standing_api.py::test_attention_keeps_a_vendor_that_is_not_active` |
| V2-34 | pass | `vendors/tests/test_standing.py::test_the_rule_answers_at_the_end_of_the_calendar`, `ledger/tests/test_vendor_standing_api.py::test_the_readings_answer_for_the_last_day` |
| V2-35 | pass | `world/tests/test_vendor_records_load.py::test_the_load_records_as_the_system_actor` |
| V2-36 | pass | `pages/Bills.test.tsx`: the cases of the day the list is asked with, an `?on=` in the page's own address among them |
| V2-37 | pass | `make check` from a clean state: see "The gates" |

## Figures worked out again

Each figure the spec states was worked out by the build, apart from the spec's writer's script, and agrees.

| Figure | The spec | The build | How |
|---|---|---|---|
| The hash of the draws | `876e565f55cd3e0c57184f78e5b9761ef7430caf8d5b1964a8544b4ada7f63e1` | the same | `test_the_five_are_what_the_founder_should_see`: each vendor's eleven draws joined by commas, a line each |
| The draws of `vendor-001` | 6, 18, 0, 2, 5, 222869, 277802, 5, 4, 119833, 0 | the same | the same test, from the module and from a stream of the test's own |
| The lines of the file | 695 | 695 | the same test, and `build_vendor_records` in the gate |
| Tax forms, general liability, workers' compensation, licenses | 121, 243, 196, 135 | 121, 243, 196, 135 | the same |
| The five vendors, their places, names, trades and days | the table of "What the founder should see" | the same, each | the same test: places 41, 62, 82, 102 and 112; `DEMO-GL-458311` to 2026-06-30, `DEMO-LIC-023373` to 2026-09-30, `DEMO-GL-324798` to 2027-01-09, `DEMO-LIC-106503` to 2027-01-04; forms received 2024-10-11 (`individual`) and 2024-10-02 |
| The days the list changes on | 2026-12-05, 2026-12-10, 2027-01-05, 2027-01-10 | the same | the same test: the day before and the day of each |
| What Taylor Homeowners Association paid `vendor-062` in 2025 | 2,373.80 | 237,380 cents | from `events.jsonl`, payments dated on or before 2025-02-28; the browser file reads the page against the same sum |
| What it paid `vendor-005` | 1,665.95 | 166,595 cents | the same |
| The bill `INV-vendor-041-00001` | Feb 24, 2025, 891.65 | 2025-02-24, 89,165 cents | from `events.jsonl`; the browser file finds its row and its amount |

Figures the spec leaves to the build:

- **The pinned hash of `vendor-records.jsonl`** for seed 1 at full scale: `76d396a69ec070339da926fb27224fdd5217c1f0a1fe0f7d57c998eae7b598db`.
- **The rows of the demo's vendors by association**, payments of 2025 from `events.jsonl`: Taylor Homeowners Association (`assoc-001`) through 2025-02-28, Boone Townhomes (`assoc-002`) through 2025-12-31, Gallagher Townhomes (`assoc-003`) through 2025-01-31.

| Vendor | Taylor | Boone | Gallagher | All associations |
|---|---|---|---|---|
| `vendor-062`, Collins, Johnson and Bryant (photograph `49`) | 2,373.80, Reached | 1,488.72, Reached | no row | 3,862.52 |
| `vendor-005`, Salazar and Sons (photograph `22`) | 1,665.95, Reached | no row | no row | 1,665.95 |
| `vendor-041`, Benjamin, Tucker and Moore (the marked bill of photograph `50`) | no row: its one bill there is not paid | 547.45, Not reached | no row | 547.45 |
| `vendor-082`, Chan-Mitchell | 2,112.58, Reached | 2,876.09, Reached | no row | 4,988.67 |
| `vendor-102`, Robinson Group 2 | no row | 1,332.85, Reached | 928.58, Reached | 2,261.43 |
| `vendor-112`, Reid, Scott and Cunningham | no row | 888.19, Reached | no row | 888.19 |

  So Gallagher Townhomes paid `vendor-062` nothing in January 2025: its table of 2025 has one row after `make check` and two on the hosted demo.

## How many statements each reading sends

Counted in tests, as the statements of a request that name a table of the vendors; the session's own are not among them.

| Reading | Before | After | Where it is counted |
|---|---|---|---|
| The list of the vendors | 1 | 1, with `on`, with `attention` and with neither, for 3 vendors and for 123 | `test_the_list_gives_each_vendor_its_standing`; `test_a_page_of_vendors_is_read_by_one_statement`, unchanged |
| A vendor | 3: the vendor, its rows by association, its months | 4: the three, and one that reads its records. The same for a vendor with no record and no bill and for one with nine records and bills in three associations and two years | `test_a_vendors_records_and_years`; `test_the_vendor_endpoints_change_nothing`, unchanged, holds at most four |
| An association's bills | 1 names `vendor_bill` | without `on` the same one; with `on` the same one and one more, which reads the facts of the page's vendors, whatever the number of bills or vendors | `test_a_bills_vendor_carries_its_standing`; `test_bills_api.py`, unchanged but for its expected item |

No reading reads a clock, writes a row or takes a lock: `test_no_reading_reads_a_date_of_today` and `test_the_readings_change_nothing`. Every statement runs inside the company's fence and filters by nothing of its own to keep companies apart: `test_the_tables_are_fenced` and the fence test.

## Where the code differed from the spec's Current State

1. **`web/src/words.test.tsx` holds three counts rule 4 does not name**: `:235` and `:248`, two entries for each command, and `:251`, the choices of the filter. See "Edits to existing tests".
2. **A vendor's page is drawn by its existing tests with no session**, and their lists of requests are held: so the page cannot ask who is signed in. It reads the session the app already holds (decision log 0062, item 30).
3. **`docs/specs/d1-look-of-the-screens.md` holds none of the three amendments** of "Amendments to the look spec". They are the founder's session's to make at the merge, and their absence is no finding.
4. **`web/e2e/zz-words.spec.ts` reads the head of the vendors' table at `:570` without waiting for the table.** The spec's rule 4 names `:213` and `:573` of that file and takes the test to pass otherwise; it did not, on a busy laptop. See "Deviations", item 1.
5. **On the list of the bills a vendor's cell does not wrap for a role that is offered the ticks**: the rule that keeps an invoice number on one line counts from the row's start, and with the column of ticks it lands on the vendor. So a mark beside the name widened the table (decision log 0062, item 49). The rule is `main`'s and was left as it is.
6. Every other file and line of the spec's "Current State" that the build met was where the spec says.

## Edits to existing tests

Every edit is one rule 4 names, but for those of the last three tables. The lines are those of the file on `main` at `5eae4c1`; where `u4` moved one, "The join with `main`" says where it stands on the joined tree.

| File | Lines | What changed | Reason |
|---|---|---|---|
| `server/ledger/tests/test_vendors_api.py` | 356-366 | the keys of a vendor's answer gain `standing`, `tax_forms`, `insurance`, `licenses`, `by_year` | the reading is widened |
| | 582-612 | each of the three expected items gains `"standing": None` | without `on` the standing is null |
| `server/ledger/tests/test_bills_api.py` | 80 | the expected item's `vendor` gains `"standing": None` | the same |
| `server/ledger/tests/test_registry.py` | 131, 141 | "seven" in the comment, and `"vendors.commands."` in the tuple | a seventh package of commands |
| `server/tenancy/tests/test_fence.py` | 34, 54 | the comment says 49 and gains four lines | the fixture runs three commands more |
| | 59-60 | 46 to 49, 48 to 51 | the same |
| | after 145, after 255 | three rows, three references, each under a comment | three tables, each with one reference |
| `server/world/tests/loading.py` | after 180 | the three tables with 0 | the loader records none |
| `server/actions/tests/test_permissions.py` | after 95, 102-103 | `world/vendor_records_load.py`, and its name in the docstring | the load builds the system actor |
| `server/world/tests/test_load_demo.py` | 48 | `VENDOR_RECORDS_REPORT` | the 61st step writes a report |
| | 49-54 | the comment, `STEPS = 61`, and `CLOSE_STEPS = 59` | two steps more |
| | 59-62 | `REPORTING` gains 61, with its words | the same |
| | 68-73, after 143 | a clause of the docstring, and the two lines of `expected_steps` | the same |
| | 198-234 | `write_reports` has the stub of the 61st step write its report | as the 12th writes the documents' |
| | 306, 399 | the report joins those taken away | the same |
| | 432-433 | the report is taken away for the 61st step | as the documents' is for the 12th |
| | 772-790 | the two names, and the close desk's four counted up to them | the two are the last |
| | 810, 813, 856, 858, 860, 872, 884, 885, 922, 959, 1008 | 59 to 61 in a quoted line | two steps more |
| | 866, 878, 965, 970-974 | the tuple gains 61; 60 to 62 among the numbers refused; the list gains 60 and 61, and the docstring names the two | the same |
| `server/world/tests/test_demo_year_and_packet.py` | 61-68 | the comment and `ALL = 61` | two steps more |
| | 238-251 | the comment and the sum, which gains the lines of the file, counted by a new function of the test | the two steps execute a command a line |
| `server/agents/tests/test_lender_demo.py` | 52-59 | the comment and `ALL = 61` | two steps more |
| | 283-305 | the comment, the sum, and the places of the lines from the end, with the two new lines after the close desk's | the same |
| `server/agents/tests/test_report_demo.py` | 44-49 | the comment and `ALL = 61` | the same |
| | 240-267, 391-395 | the comments, the sums and the places | the same |
| `server/agents/tests/test_close_demo.py` | 54-57 | the comment and `ALL = 61` | the same |
| | 135-136 | "the last four" reads "the 56th to the 59th" | two steps follow them |
| | 167-180 | the comment, the sum and the places, with the two new lines | the same |
| `server/agents/tests/test_runs_demo.py` | 32-34 | the comment and `ALL = 61` | the same |
| `web/src/pages/Vendors.test.tsx` | head | a fixed day in the place of the reader's day | the list asks with a day |
| | 12-13 | `activePill` and `activeText` leave the import | the two functions went |
| | 24-36 | the vendor of the tests gains `standing: null` | the generated type asks for it |
| | 113-115, 183-185 | the comments | what the tests now hold |
| | 128 | "Standing" for "Status" | the column's new name |
| | 133, 144 | an empty cell for "Active" | a vendor in good standing has none |
| | 168-176 | the cell of an active vendor holds no element, that of an inactive one the grey pill | the same |
| | 180, 270-273, 291, 331-332, 384-386, 442 | each request gains `on` after what it holds | the list asks with a day |
| | 216-223 | the two assertions on the two functions go | the functions went |
| `web/src/pages/Vendor.test.tsx` | head | a fixed day in the place of the reader's day | the page asks with a day |
| | 22-23 | `ASKED`, the request as it is sent | the same |
| | 259, 419, 547, 607, 669, 805 | `ASKED` in each list of requests | the same |
| | 39-84 | the vendor's answer gains the five names | the generated type asks for them |
| | 262-264 | the comment | what the test now holds |
| | 318-324 | no pill "Active", the grey pill for an inactive vendor, the count of pills | "Active" went |
| | 449 | seven cards for three | four cards more |
| | 706-709 | the bill's vendor gains `standing: null` | the generated type asks for it |
| | 803 | the bills' request gains `on` | the Bills page asks with a day |
| `web/src/pages/Bills.test.tsx` | head | a fixed day in the place of the reader's day | the list asks with a day |
| | 31, 695, 697, 704, 723-726, 1217, 1220, 2896, 2898-2901 | each request of the list gains `on` | the same |
| | 59-62, 563-566 | the bill's vendor gains `standing: null` | the generated type asks for it |
| `web/src/pills.test.tsx` | 86, 130 | the bill's vendor gains `standing: null` | the same |
| `web/src/look.test.tsx` | 424-463 | the second bill's vendor carries a mark, the other two are in good standing | look rule 8 |
| | 465-467 | the comment | the same |
| | 538-548 | its row gains a space and the mark's words after the vendor's name | the same |
| | 618-633 | the confirmation to pay gains them after the name, and the line after the total | the same |
| `web/src/states.test.ts` | 149-153 | `vendor` holds `inactive` alone, and the two new tables follow | the table is this piece's place for its states |
| | 176-178 | the comment's last line | the same |
| | 197 | 59 for 56 | the same |
| | 364-365 | the scan looks for the four words too | the same |
| `web/src/commands.test.ts` | 205 | the three rows, in the order of the names | three commands more |
| | 261, 295, 297, 325, 356-358 | 47, 51, 51, 51 and 51, 51, 102 | the same |
| `web/src/pages/AuditLog.test.tsx` | 102, 208, 402 | the three phrases after "Record a prepared close"; 52; the comment's 51 | the same |
| `web/src/words.test.tsx` | 106, 109, 155, 195 | 51 for 48 | the same |
| | 561-566, 575-609, 1279-1293, 1307-1313 | the bill's vendor carries a mark; the vendor's answer gains the five names; the list's item gains a standing; the vendor's page gains its new days | the test draws these three pages |
| `web/e2e/zz-vendors.spec.ts` | 118, 330, 337, 343 | an empty text for "Active"; the comment; seven cards for three, twice | the chosen vendor is in good standing, and its page has four cards more |
| `web/e2e/zz-words.spec.ts` | 213, 573 | 52 choices; "Standing" | three commands more, and the column's new name |
| `web/e2e/zz-look.spec.ts` | 12-31, 36-82, before 1091 | the head comment, three names, and the new test | three photographs more |

`web/src/styles.test.ts` and `web/src/times.test.tsx` gain a test each and no line they held changed. `server/world/tests/test_money.py` gains one test.

**Counts outside rule 4's list, allowed by the founder's session on 2026-11-29**: a count that moves only because there are three commands more, in a test rule 4 already names.

| File | Line | What changed | Reason |
|---|---|---|---|
| `web/src/words.test.tsx` | 235 | `toHaveLength(96)` to `toHaveLength(102)` | two audit entries for each command of the table, which holds 51 |
| | 248 | `toHaveLength(96)` to `toHaveLength(102)` | one name as stored under each of those entries |
| | 251 | `8 + 49` to `8 + 52` | the choices of the two filters of the Audit log: three commands more in **Action** |

**A repair of a test of `main`, outside rule 4's list, allowed by the founder's session on 2026-11-29.** It adds a wait and one thing more that is held, the seven columns, and weakens nothing. What was measured is under "Deviations", item 1.

| File | Line | What changed | Reason |
|---|---|---|---|
| `web/e2e/zz-words.spec.ts` | after 569 | one new line, `await expect(main.locator("table thead th")).toHaveCount(7);` | the test read the head of the vendors' table at `:570` before the list was answered. Since the join the line is `main`'s own, and this branch adds nothing there |

**Lines outside rule 4's list that are no assertion of a test**, each made because a new test or a named edit needs it. None changes what an existing test holds.

| File | Line | What changed | Reason |
|---|---|---|---|
| `server/world/tests/test_money.py` | 24 | `vendor_records` joins the names imported from `world` | the new test reads that module; the linter merges two imports of one module into one line |
| `server/agents/tests/test_lender_demo.py`, `test_report_demo.py`, `test_close_demo.py` | after 38, after 32, after 49 | one new import line each, `vendor_record_commands` | the sum the spec has them gain is counted from the file's lines by that helper |
| `web/src/pages/Vendor.test.tsx` | after 8, after 9 | two new import lines, `queryClient` with `StaffUser`, and `SESSION_KEY` | the new tests of the forms set the session, as the tests of the other pages do |
| `web/src/pills.test.tsx` | after 23 | two new import lines, the two vendor pages | the new test draws them |
| `web/e2e/zz-look.spec.ts` | after 10 | one new import line, the helper | the new test finds the vendor to photograph |
| `web/src/pages/Vendors.test.tsx` | 141-149 | the row of Summit Roofing stands on one line | the formatter's, once `"Active"` at `:144` became `""` |
| | 178-179 | the comment says "and with the day" | the request of `:180` |
| `web/src/pages/Bills.test.tsx` | 723-726 | one of the four lines is three | the formatter's, once the request gained `on` |
| `server/agents/tests/test_close_demo.py` | 136 | the docstring's next line is wrapped again | the words of `:135` grew |

## Paths changed, against the spec's table

Every path changed is in the spec's closed list, and nothing else was touched. `git diff --stat 5eae4c1` names them.

- Shared files changed: `server/homeagent/settings.py` (one line); `server/world/params.py`; `server/ledger/vendors_api.py`; `server/ledger/api.py` (the bills list alone); `server/conftest.py`; the listing tests of "Edits to existing tests"; `Makefile` (two targets and one line of `check`, no line changed); `scripts/check_prod.sh`; `scripts/check_close_desk.sh` (its comment); `server/world/demo.py`; `server/world/management/commands/load_demo.py`; `docs/hosting/railway.md`; `web/openapi.json` and `web/src/api/schema.d.ts`, by `make types` alone; `web/src/api/commands.typecheck.ts`; `web/src/pages/Vendors.tsx`, `Vendor.tsx`, `Bills.tsx`; `web/src/states.ts`; `web/src/times.tsx`; `web/src/commands.ts`; `web/src/styles.css`; and the tests named above.
- New: `server/vendors/` (`__init__.py`, `apps.py`, `models.py`, `settings.py`, `standing.py`, `commands/` with its three commands, `migrations/0001_initial.py`, `tests/` with `conftest.py`, `support.py` and six test files); `server/world/vendor_records.py`, `vendor_records_load.py`, and the commands `build_vendor_records`, `load_vendor_records`, `verify_vendor_records`; `server/world/tests/test_vendor_records.py`, `test_vendor_records_load.py`, `test_vendor_records_demo.py`, `test_vendor_year_payments.py`; `server/ledger/tests/test_vendor_standing_api.py`; `scripts/check_vendor_records.sh`; `web/src/today.ts`, `web/src/today.test.ts`; `web/e2e/zz-vendor-records.spec.ts`, `web/e2e/zz-vendor-records-file.ts`; this file and `docs/decision-logs/0062-v2-choices.md`.
- Not changed: `web/package.json`, `web/package-lock.json`, `server/pyproject.toml`, `server/uv.lock`; every file under `server/ledger/commands/`; `server/actions/` and `server/tenancy/` but for the one test each; `db/`; every migration that existed; `CLAUDE.md`; every spec.

## Test counts

| | `main` at `5eae4c1` | The piece alone, `37ad785` | `main` at `7aa13b9`, with `u4` | The joined tree, `3e4f096` |
|---|---|---|---|---|
| Server tests | 2,223 | 2,276 | 2,241 | 2,294 |
| Vitest | 614 in 37 files | 660 in 38 | 636 in 38 | 683 in 39 |
| Browser tests | 53, and 1 for the close desk | 58, and 1 | 59, and 1 | 64, and 1 |
| Files named `zz-…` | 10 | 11 | 11 | 12 |
| Photographs in `var/look/` | 47 | 50 | 52 | 55 |

- **The server**: 53 tests more than `main` had: 22 in `server/vendors/tests/` (six files), 8 in `server/ledger/tests/test_vendor_standing_api.py`, 10 in `server/world/tests/test_vendor_records.py`, 5 in `test_vendor_records_load.py`, 2 in `test_vendor_records_demo.py`, 1 in `test_vendor_year_payments.py`, 1 in `test_money.py`, and 4 cases more of `test_load_demo.py`, whose tables run over the steps. On the joined tree the 18 of `u4` stand beside them.
- **Vitest**: 46 tests more than `main` had, one file more, `today.test.ts`; on the joined tree one more, the test of the keyboard's place, beside the 22 of `u4`.
- **The browser**: 5 more than `main` had, the four of `zz-vendor-records.spec.ts` and the one that photographs; on the joined tree the 6 of `u4` beside them.
- None is skipped, none is marked `serial`, and none commits in a file of tests that are rolled back: `server/homeagent/tests/test_gate.py` passes as it is.

## Deliberate breaks

Each break was made alone in the worktree, the named test was run and seen to fail for the break's own reason, and the tree was restored with `git checkout`; no gate was running. A break of the migration was run on a test database built anew with the break in it, and the database was built again after. The 44 of the spec are numbered as the spec numbers them; a letter marks a second form of one, or a part of one. What each test printed is kept under `var/breaks/`, which git ignores.

**What the breaks found.**

- **Break 20 passed the test of V2-16.** A payment counted in the year of its invoice's day was caught by the test of V2-15 and not by `test_vendor_year_payments.py`: every payment that test replayed, through two days of 2025, paid an invoice of 2025, so the two years were one. The test now takes the third association of the small world over the year's end, through 2026-01-15, with the months of 2026 opened, where payments of 2026 pay invoices of 2025, and holds each year to its own threshold (`ecb45a5`). Break 20 was made again and the test failed on `vendor-001`: the answer begins with 2025, at 24,075.71, where 2026 is due before a 2025 of 23,510.70. Breaks 23 and 24 were made again against it too, and failed.
- **A refusal told against the day of payment passed the body of the test of V2-18.** Break 26 itself is caught twice, but in the fixture, which pays a bill before it records a tax form, so the body of `test_a_standing_does_not_block_a_bill` did not run. A second form, 26b, refuses a payment to a vendor whose cover has ended on the day of payment. Against the test as it was, only the scan of the ledger's commands failed: the test paid its bills in March 2025, when no cover of its vendors had ended. The test now pays five bills more, of vendors that stand in each state that is not good on that very day (`a1fedbb`). Break 26b was made again and the body failed: "insurance_expired: on the day of payment" ends `rejected_invalid`.
- **Break 18 as first written raised an error** and so showed nothing: it filtered the cut page and then took the cursor from an empty one. Written again so that the cursor is the cut page's, the test failed as the criterion says, with pages of 5 where 15, 15 and 11 are due.
- **Break 40b changes nothing a reading answers.** Thirty days added to the day in the statement's condition do not overflow in Postgres, whose days go on past 9999-12-31, and the condition selects the same vendors. Only the test that reads the condition's text sees it. It is recorded and is no finding: the spec's break 40 is the rule in Python, which overflows and is caught.
- **Break 29 was made by the gate's own lines, run by hand** in the order `make -n check` prints for the changed `Makefile`: the six scripts before the browser files, then the browser files, 495 seconds in all. The types and the tests, which the order of the two lines does not touch, were not run.
- **Breaks 24 and x20 were made in a browser too**, with the development server reading the changed file: `zz-vendor-records.spec.ts` failed on the threshold's sentence, 2,000.00 where 600.00 is due, and on the mark's place.

**The spec's 44**, each made and each caught.

| # | The break | The test that failed | What it said |
|---|---|---|---|
| 1 | a draw skipped for a vendor whose trade has no license | `test_draw_order`, `test_the_five_are_what_the_founder_should_see` | the tenth draw of the first such vendor is another vendor's; the hash of the draws is not `876e565f…` |
| 2 | the vendor with no tax form given one | `test_rows_follow_the_draws_and_the_rules` | seed 1, small: a tax form's line for `vendor-009` where the rules give none |
| 3 | a policy number written without `DEMO-` | `test_nothing_real_in_vendor_records` | `GL-222869` is not `DEMO-GL-` and six digits |
| 4 | a field `taxpayer_number` added to a line | `test_nothing_real_in_vendor_records` | the line `vendor-001:tax-form:1` holds a name more |
| 5 | `random.random` used for one draw | `test_the_module_keeps_the_worlds_rules` | "draws with random" |
| 6 | the pinned hash left as it was after a rule changed (tax forms of 2023) | `test_build_vendor_records_checks_the_pinned_hash` | the file's hash is not the pinned one |
| 7 | `agent_may_execute` left at its default on `record_vendor_license` | `test_only_a_person_records`, `test_registry_holds_the_three_commands` | the command's `agent_may_execute` is true |
| 8 | `read_only` added to the roles of `record_vendor_insurance` | the same two | `executed` for the read-only user where `denied_permission` is due; the roles hold one more |
| 9 | the trigger that refuses an update left off `vendor_license` | `test_rows_cannot_be_changed_by_the_owner_role`, `test_triggers_and_privileges_exist` | the owner's `UPDATE` did not raise; the table's triggers are one short |
| 10 | the same-company reference left off `vendor_license` | `test_a_row_keeps_the_rules`, `test_the_tables_are_fenced`, `test_triggers_and_privileges_exist` | a license of another company's vendor did not raise; `vendor_license_vendor_id_same_company` is not among the constraints |
| 11 | the fence not forced on `vendor_tax_form` | `tenancy/tests/test_fence.py::test_rls_every_fenced_table`, `test_triggers_and_privileges_exist` | "vendor_tax_form: row-level security is not forced" |
| 12 | license expired put before insurance expired | `test_each_state_and_their_order` | the pair of the two gives `license_expired` |
| 13 | a certificate taken as expired on its last day | `test_each_state_and_their_order` | `insurance_expired` where `insurance_expiring` is due |
| 14 | "soon" by `<` for `<=` | `test_each_state_and_their_order` | `good` on the thirtieth day |
| 15 | the row with the latest day made to stand, in the statement | `test_the_three_readings_give_one_standing` | "insurance_expired: the newer row" reads `good` on the list |
| 15b | the same in the rows a vendor's reading works from | `test_the_three_readings_give_one_standing` | "good: renewed" reads `insurance_expired` on its page |
| 16 | the condition written out again in the list's statement, without the two expiring states | `test_the_three_readings_give_one_standing` | the two vendors that expire soon are missing under `attention` |
| 17 | `CURRENT_DATE` where `on` is left out | `test_no_reading_reads_a_date_of_today` | `current_date` is in the list's statement |
| 18 | `attention` applied after the page is cut | `test_the_list_gives_each_vendor_its_standing` | pages of 5 where 15, 15 and 11 are due |
| 19 | a second statement for the standing of the list | `test_the_list_gives_each_vendor_its_standing` | 2 statements where 1 is due |
| 20 | a payment counted in the year of its invoice's day | `test_a_vendors_records_and_years`, and `test_a_years_payments_are_the_worlds_by_association` once strengthened | the row of 2026 stands in 2025; for `vendor-001` one year where two are due |
| 21 | `reached` by "more than" | `test_a_vendors_records_and_years` | the row that pays exactly the threshold reads not reached |
| 22 | the verdict worked out from the company's total and given to every row | `test_a_vendors_records_and_years` | a row under the threshold reads reached |
| 22b | the same on the page: every row's verdict from the year's sum | `Vendor.test.tsx`: "the card of a year: the threshold, each association's row, the sum and the limits" | a row under the threshold reads "Reached" |
| 23 | one association's payments counted in another's row | `test_a_vendors_records_and_years`, `test_a_years_payments_are_the_worlds_by_association` | a row holds the first row's amount |
| 24 | the threshold of 2026 held against the payments of 2025 | `test_a_vendors_records_and_years`, `test_a_years_payments_are_the_worlds_by_association`, and in a browser `zz-vendor-records.spec.ts` | the year's threshold is another year's, or none |
| 25 | a fifth statement for the years | `test_a_vendors_records_and_years` | 5 statements where 4 are due |
| 26 | `pay_vendor_bill` made to refuse a vendor with no tax form | `test_does_not_block.py`, both tests | the fixture's own payment ends `rejected_invalid`, `no_tax_form`; `pay_vendor_bill.py` imports `vendors.models` |
| 26b | `pay_vendor_bill` made to refuse a vendor whose cover has ended on the day of payment | `test_a_standing_does_not_block_a_bill` once strengthened, and the scan | "insurance_expired: on the day of payment" ends `rejected_invalid` |
| 27 | the load's key built with a number of the run in it | `test_world_vendor_records_load_and_verify` | the first key is not `world:1:small:record_vendor_tax_form:vendor-001:tax-form:1` |
| 28 | `verify_vendor_records` that does not look for a row the file does not hold | `test_verify_vendor_records_sees_each_difference` | with one line less in the file it names one problem, and not the row |
| 29 | the new script put after the browser files | the browser files, run after the six scripts before them in the order `make -n check` prints for the changed `Makefile`: 8 failed and 50 passed. Of the earlier files `invoice-inbox.spec.ts`, "a manager approves the agent's coding and finds the bill"; then `zz-vendors.spec.ts`, the four tests of `zz-vendor-records.spec.ts` and two of `zz-look.spec.ts` | the bill's cell reads "Gonzalez, King and Dodson No tax form on file" and no cell has the vendor's name alone; the chosen vendor's cell under **Standing** is not empty; 50 rows under "Needs attention" where 5 are due |
| 30 | the two steps put before the close desk's | `test_the_two_steps_are_the_demos_last`, and 54 tests of `test_load_demo.py` | the last two steps are the close desk's |
| 31 | a `new Date` written in `Vendors.tsx` in the place of `today()` | `today.test.ts`: "today.ts and the three pages name no Date", and ten tests of `Vendors.test.tsx` | `Vendors.tsx` matches `Date`; the list is asked with the machine's day and not the test's |
| 32 | "Active" written again for a vendor in good standing | `Vendors.test.tsx`: "the standing of each vendor is a pill with its words, or an empty cell", and the list's first test | the cell reads "Active" where it is empty |
| 33 | a verdict written in the row "All associations" | `Vendor.test.tsx`: "the card of a year…" | the last row's third cell is not empty |
| 34 | a form open when the page opens | `Vendor.test.tsx`: "the buttons that open a form, for admin", for manager, for accountant, and the two tests of the forms | a form where none is due |
| 35 | "Record payment" disabled for a bill that carries a mark | `Bills.test.tsx`: "a marked bill is approved and paid as any other, with today's payload" | the button is disabled |
| 36 | the mark drawn green, by a class written in the page | `pills.test.tsx`: "a standing is an amber pill on its three pages…", and two tests of `Bills.test.tsx` | the pill's class is not the table's |
| 37 | `attention` made to leave out a vendor that is not active | `test_attention_keeps_a_vendor_that_is_not_active` | "Idle Without A Form" is missing |
| 38 | the Bills page taking `on` from its own address | `Bills.test.tsx`: the four cases of "the address … asks the list with today's day and no other" | the list is asked with the address's day |
| 39 | the load recording as the company's admin | `test_the_load_records_as_the_system_actor` | the entries' actor is a staff member |
| 40 | thirty days added to `on` in the rule | `test_the_rule_answers_at_the_end_of_the_calendar`, `test_the_readings_answer_for_the_last_day` | `OverflowError: date value out of range` |
| 40b | the same in the statement's condition | `test_the_days_that_count_as_soon_are_read_when_asked` alone | the condition's text; no reading answers otherwise |
| 41a | the done phrase of `record_vendor_license` written as its proposed phrase | `commands.test.ts`: "the phrases are the spec's, each of a form, and no two alike" | the table is not the spec's |
| 41b | "certificate" dropped from the two phrases of `record_vendor_insurance` | the same test | the same |
| 41c | `record_vendor_tax_form` left out of the table | `tsc` | `error TS2741: Property 'record_vendor_tax_form' is missing` |
| 42 | the sentence on what "Reached" does not say dropped from the card | `Vendor.test.tsx`: "the card of a year…", and the four cases of the tax form's line | the card's text does not hold the sentence |
| 43 | "Insurance expired" written as a text of `Bills.tsx` | `states.test.ts`: "no page writes a pill's class or a state's words, and the pages export no table of states", and "a standing and a record's state are the table's…" | `src/pages/Bills.tsx` is among the files that write a state's words |
| 44 | "Standing as of" given the page's own day | `Vendor.test.tsx`: the eight cases of "the standing …, in its place" | the line reads the day asked with and not the answer's |

**The build's own breaks**, beside the spec's, numbered as they were written; two numbers were never used.

| # | The break | The test that failed | What it said |
|---|---|---|---|
| x1 | the reader's day read in UTC | `times.test.tsx`: "the reader's day is the day of the clock in the reader's zone", and two tests of `today.test.ts` | 2026-12-16 where 2026-12-15 is due |
| x2 | every fourth year taken for a leap year | `today.test.ts`: "a text is a day when the calendar holds it" | 1900-02-29 is taken for a day |
| x3 | a tax form always on file, in the statement | `test_the_condition_is_the_rule`, `test_the_three_readings_give_one_standing` | `good` where `no_tax_form` is due |
| x4 | the link back to the list loses the day | `Vendor.test.tsx`: "the year, the bills' filter and the day keep each other in the address" | `/vendors` where `/vendors?on=2026-11-28` is due |
| x5 | choosing a year drops the rest of the address | the same test | the address has lost the bills' filter and the day |
| x6 | a form printed on paper | `styles.test.ts`: "the rules of the vendors' records hide a form on paper, write no colour and reach no other page" | `.vendor-record .record-form` is not hidden on paper |
| x7 | the load does not hold the file to what `world.json` gives | `test_load_vendor_records_needs_its_files_and_the_worlds_own_records` | a changed file is loaded, with exit 0 |
| x8 | the days that count as soon written in the answer | `test_the_three_readings_give_one_standing` | `soon_days` 30 where the setting says 45 |
| x9 | the line before a payment counts every bill of the confirmation | `Bills.test.tsx`: "the confirmation carries the mark, and says before a payment that it is not refused" | "3 bills here…" where "2 bills here…" is due |
| x10 | `--expect-replay` not looked at | `test_world_vendor_records_load_and_verify`, `test_verify_vendor_records_sees_each_difference` | the check exits 0 after a load that executed |
| x11 | the name's link always carries a day | four tests of `Vendors.test.tsx` | the link holds a day the address does not |
| x12 | an association's rows by year not added up | `test_a_vendors_records_and_years` | the table by association holds one year's amounts |
| x14 | a row's state worked out whether or not the row stands | `test_each_state_and_their_order`, `test_a_vendors_records_and_years` | `expired` where `replaced` is due |
| x16 | the demo's 61st step writes no report | `test_the_two_steps_are_the_demos_last` | the step names no report |
| x17 | `attention` answered without a day | `test_the_list_gives_each_vendor_its_standing` | 200 where 422 is due |
| x18 | a vendor asked for with no day | nine tests of `Vendor.test.tsx` | the request holds no `on` |
| x19 | a field of text in the tax form's payload | `test_payload_rules`, `test_registry_holds_the_three_commands` | a payload with a note is carried out; the payload's names hold one more |
| x20 | a bill's mark beside the vendor's name again | `styles.test.ts`, and in a browser `zz-vendor-records.spec.ts`: "a bill of a vendor with no tax form carries the mark, and paying it is not refused" | `inline-flex` where `flex` is due; the mark's top stands above the name's foot |
| x21 | the fields of a row left at their own heights | `styles.test.ts` | no height of 38px |
| x22 | a form that closes leaves the keyboard's place where it was (made on the joined tree) | `Vendor.test.tsx`: "a form opens with the keyboard's place in its first field, and gives it back to its button" | the place is on the page's body where the button is due |
| x23 | a form that opens leaves the keyboard's place where it was (made on the joined tree) | the same test | the place is on the page's body where the first field is due |

## The gates

Every run had `ANTHROPIC_API_KEY` exported empty and called no model. The gates of the joined tree are under "The join with `main`"; these are the piece's alone.

**The first whole `make check`**, on `93f0390`, with the sibling's gate running beside it: exit 2 after 1,353 seconds, in the browser files, 55 passed and 3 failed. Everything before them had passed: the types, `server tests: 2276 collected, 2247 passed side by side, 29 passed one after another`, 660 Vitest tests in 38 files, and the seven scripts. The three failures and their repair are "Deviations", items 1 and 4.

**The gates from a clean state, on `37ad785`**, the tree committed, each step run once and in this order. The sibling's gate ran beside them for part of the time.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 3 |
| `git clean -Xdf -- server web` | 0 | 0 |
| `docker compose --profile tools build --no-cache` | 0 | 59 |
| `make up` | 0 | 23 |
| `make check` | 0 | 1,471 |
| `make check-prod` | 0 | 205 |
| `make down` | 0 | 4 |

- `server tests: 2276 collected, 2247 passed side by side, 29 passed one after another`. No test failed side by side, in this run or in the first.
- Vitest: 660 passed in 38 files.
- Playwright: 58 passed, and 1 for the close desk.
- The photographs: 50 files in `var/look/`, the 48 of `zz-look.spec.ts` and the close desk's two.
- `scripts/check_vendor_records.sh`, inside `make check`, before the browser files: the file is the pinned one, 695 lines for 122 vendors. **The first load** issued 695 commands and executed 695, in 1.316 seconds; **the second** issued 695 and replayed 695, in 0.808 seconds. After each, `verify_vendor_records` found 121 tax forms, 439 certificates and 135 licenses in the database as written. In the first gate the two loads took 1.606 and 0.701 seconds.
- `make check-prod`: **the three loads gained 26,485, 28 and 0 audit entries**. The 28 are those of the matchings of the fourteen reconciled months, as before this piece; the vendors' records add none to a second load. `verify_vendor_records --expect-replay` ended well, and the database holds 121 tax forms, 439 certificates and 135 licenses, the file's lines of each kind.
- After the clean, ruff did not fail on its cache: no step was run again.

## The photographs

The photographs were looked at four times: after the first whole gate, after the repairs the look asked for, after the gates of the piece alone, and after the gates of the joined tree, whose files are the ones described here. They were taken in the zone of Los Angeles, as the admin, on 2026-11-29.

- **`48-vendors-attention`**, the list as of Dec 15, 2026 under "Needs attention". Five rows in the order of their names, each with an amber pill under **Standing**: Benjamin, Tucker and Moore, "No tax form on file"; Chan-Mitchell, "License expired"; Collins, Johnson and Bryant, "Insurance expired"; Reid, Scott and Cunningham, "License expires within 30 days"; Robinson Group 2, "Insurance expires within 30 days". **Show** and **As of** stand side by side under the search, their labels on one line. The amounts stand as they did, with an empty cell for nothing.
- **`49-vendor-records`**, Collins, Johnson and Bryant as of that day, whole. Under the line of the trade the amber pill "Insurance expired", and under it in quiet words "Standing as of Dec 15, 2026". The four figures as before. **Tax form**: one row, Oct 11, 2024, "Individual or sole proprietor", "On file" in plain words. **Insurance**: General liability, Fenwright Surety Mutual, `DEMO-GL-458311`, Jun 30, 2026, and "Expired" as an amber pill. **Licenses**: two rows of `DEMO-LIC-408515`, "In force" and "Replaced", in plain words. Each of the three cards ends in its button, on the surface with a border. **Year** 2025 above **Payments by year**: the sentence of the threshold, 600.00 for each association that pays, and under it in quiet words where it was read and that it is a setting; one row, Taylor Homeowners Association, 2,373.80, "Reached" in plain words; "All associations", 2,373.80, on the ground of a row of totals with an empty cell under the verdict; "Tax form: On file, received Oct 11, 2024"; and the sentence that "Reached" says nothing of whether a payment is to be reported. The cards by association, by month and of the bills follow as they were.
- **`50-bills-standing`**, the bills of Taylor Homeowners Association, whole, and **`04-bills`**, the same page as the window shows it. The row of Feb 24, 2025, 891.65, has "No tax form on file" as an amber pill under the name Benjamin, Tucker and Moore; no other row has a mark. All ten columns are in view, the buttons of **Action** among them.
- **`21-vendors`**: every vendor as of the day the photograph was taken, Nov 29, 2026. The column reads **Standing** and is empty but for Benjamin, Tucker and Moore; no "Active" stands anywhere.
- **`22-vendor`**, Salazar and Sons: "In good standing" in plain words where "Active" stood, "Standing as of Nov 29, 2026" under it, and the cards of the tax form and the insurance in the window, with their buttons.
- **`34-bills-confirmation`**, the confirmation to pay two bills: neither vendor carries a mark, so the page is as it was, with no line under the table.
- **`36-bills-small`**: as it was; the marked row is below the window.

**What the look asked for, and got** (`fcb9b82`, decision log 0062, items 49 and 50):

- After the first gate the mark stood beside the vendor's name, and the list of the bills was 108px wider than its card at 1440px: the column **Action** was out of view until the card was scrolled. Measured in a browser: the table 1,222px in a card of 1,114px, and 1,114px with the mark hidden. The mark now stands under the name and the table is 1,114px.
- "Show" stood 4px lower than "As of": a day's field is 41px high by itself, a choice's 37px and a text's 39px. The three forms of a vendor's page had the same fault, seen on a photograph taken apart from the list, with the three forms open. The fields of a row now have one height.

A photograph of the forms is not among the fifty-five: no photograph of the list opens a form. They were photographed open before the repair and again on the joined tree, as the join's section says.

## Proposed text for `CLAUDE.md`

The build did not change `CLAUDE.md`. The spec's proposed text stands as the spec writes it, brought up to what was built in these places.

The text below is fitted to `CLAUDE.md` as `main` has it at `7aa13b9`, with look rules 13 and 14 and work rule 9.

**A section, "Vendor record rules":** the spec's nine rules, with these words for what was built, and one more, 10, for what the build met:

1. A tax form, an insurance certificate and a license of a vendor are each recorded once and never changed or deleted. A newer one is a new row, and of a kind of cover, of a license number and of a vendor's tax forms the row recorded last stands, which is the row with the greatest id.
2. Only a person records one. An agent may propose one and no more, whatever level is set.
3. No taxpayer number is generated, stored or shown, not even in part. A tax form's record holds that a form is on file, the day it was received and the classification the vendor gave, and has no field for text.
4. A vendor's standing has one rule, in `server/vendors/standing.py`: `vendor_standing` for a vendor, `record_state` and `tax_form_state` for a row, `standing_rows` for which row stands, and for a statement the join `FACTS_JOIN_SQL`, the day's join `ASKED_JOIN_SQL` and the condition `not_good_sql()`. It is worked out from the records and a day handed in. Nothing there reads a date of today, and every test hands in a fixed day. Whoever shows or counts a standing calls it there, at the time it is asked.
5. The day comes from the page: the address's `on`, or the day of the person's own clock, which `today()` of `web/src/today.ts` gives, from `readersDay` of `web/src/times.tsx`. No page reads a clock for itself, and a day a page shows in words is one the server sent. A page test puts a fixed day in the place of today by replacing `readersDay`.
6. A standing warns and never blocks. No command of the ledger reads a vendor's record, and `server/vendors/tests/test_does_not_block.py` holds every file under `server/ledger/commands/` to that.
7. A threshold is held for each association, which is a payer of its own, by the day each payment was made. The company's total is a plain sum and carries no verdict. The page states what was paid, the threshold and whether a form is on file, and gives no advice.
8. The thresholds, the tax classifications and the days that count as soon are settings, in `server/vendors/settings.py`, each written once with the name of what it was read in. The founder's session read the two thresholds and the seven classifications in the IRS's own text on 2026-11-29. Whoever changes one, or adds a year, holds it against that text first, and a year nobody has read has no row. The seven classifications stand in the migration and in the command's payload as well: a change to them is a migration.
9. The world's vendor records are made up, written for this project. Every policy and license number begins `DEMO-`, and every carrier is one of the world's made-up insurers.
10. A vendor's page reads who is signed in from the session the app holds and asks nothing: its tests draw it without one, and a page drawn so offers no button.

**Vendor page rule 1**, in the place of its two sentences: "The endpoints of `server/ledger/vendors_api.py` read and write nothing. They read no `created_at`, no audit entry and no date of today: every figure is worked out from the stored days and amounts, and a standing from the stored days and the day a request hands in, so a replayed world reads the same on any day for the same request."

**Vendor page rule 4**, after its sentence: "The rows of that statement stand by association and by the year of the day of payment, so what each association paid a vendor in a year is of the same reading."

**Two rows of the table of targets**, as the spec writes them: `make vendor-records SEED=1 SCALE=full` and `make load-vendor-records SEED=1 SCALE=full`.

**In the row `make check`:** after "then `scripts/check_board_report.sh`," add "then `scripts/check_vendor_records.sh`,". After the sentence on the sixth script add: "`scripts/check_vendor_records.sh` runs after it and before the browser tests, and is given no number, so that the seventh and the eighth stay the close desk's: it writes the vendors' records beside the world, which fails unless the file is the pinned one, records each through the action layer, and verifies them in the database after a first and a second load, which must execute no command." The count of the files named `zz-…` rises by one, to twelve, and the count of the photographs by three, to fifty-three, from the eleven and the fifty the row holds on `main` at `7aa13b9`; to what those files do add: "read the vendors that need attention on a stated day, one vendor's records and what `assoc-001` paid it in 2025 against figures worked out from the world's files, and the mark on a bill's row". To what the stack is left with add: "and every vendor's records".

**In the row `make check-prod`:** after "and the documents with `verify_documents`" add ", and the vendors' records with `verify_vendor_records`, and reads that the company holds as many tax forms, certificates and licenses as the file has lines of each kind". For "holds the one preparation of the demo's last step" read "holds the one preparation of the demo's 59th step". For "the two drafted reports of the demo's last two steps" read "of the demo's 54th and 55th steps".

**Hosting rule 4**, after "a month of a third association that waits at the close desk": ", then the two commands of `scripts/check_vendor_records.sh`, the vendors' records".

**Work rule 2**, after "the label of an audit entry's actor is in `server/audit/api.py`": ", and a vendor's standing is in `server/vendors/standing.py`".

**A new look rule, the fifteenth**, for what the photographs asked for: "15. A mark that a row gains widens nothing. On the list of the bills a vendor's mark stands under the vendor's name, a block of its own, and beside the name in the confirmation: beside the name on the list the table is wider than its card at 1440px and the row's button leaves the view, which a browser test holds. The fields that stand in one row have one height, so that their labels stand in one line."

**Look rule 14** needs no new word: the three forms of a vendor's page are forms behind a button and follow it, and a test holds them to it.

**Look rule 12**, after its first sentence: "The reader's own day is read there too, by `readersDay`, and reaches a page through `today()` of `web/src/today.ts`."

**The paragraph of the current specs**, after the sentence on `docs/specs/u4-what-waits-first.md`, which `main` now has after the one on `docs/specs/u3-one-set-of-words.md`: the spec's sentence, as it stands.

**Two sentences of the table of targets that the two new steps make stale**, as the spec writes them: `--steps 59`, and "It is the demo's 59th step".

**For the spec's rule 4**, which the founder's session said it will amend itself: `web/src/words.test.tsx:235`, `:248` and `:251`.

## Deviations

From the spec and from the rules of the task, each one.

1. **A repair of a test of `main`, and not of this piece.** `web/e2e/zz-words.spec.ts` gains one line after `:569`, `await expect(main.locator("table thead th")).toHaveCount(7);`, outside rule 4's list and allowed by the founder's session on 2026-11-29. The test waited for the heading "Vendors" and then read the head of the table at once, with a read that does not wait; the page draws its table only once the list is answered, so the test had read too early since it was written and lost when the laptop was busy. Measured with the sibling's gate running beside this one: the table came 20 to 50 ms after the heading and the read 3 ms after it, in 8 of 8 loads; the test as committed failed 3 times of 4, and failed the same way with the page as `main` has it put in this piece's place; with the line it passed 4 times of 4. The list's request takes 5 to 10 ms on the server with `on` and without. At the join `main` held the same repair, made there by the founder's session with a comment of two lines (`43f0684`), and one copy stands, `main`'s: against `main` the file now differs in the two lines rule 4 names and in nothing else.
2. **Three counts of `web/src/words.test.tsx` outside rule 4's list**, `:235`, `:248` and `:251`, allowed by the founder's session on the same day: see "Edits to existing tests".
3. **Lines outside rule 4's list that are no assertion of a test**: new import lines, two reflows of the formatter and two comments, listed in the same place.
4. **The first whole `make check` failed**, exit 2 after 1,353 seconds, in the browser files, with everything before them passed: 55 passed and 3 failed. Two were faults of the new browser file, a label that named the year's field and the table under it, and a press on forms that had gone; the third was the words file's early read. All three were repaired (`18c6a1f`) and the gate was run again whole from a clean state, on the tree as it then stood.
5. **Break 29 was made by the gate's own lines, run by hand** in the order the changed `Makefile` prints, from `scripts/check_full_world.sh` to the browser files, and not by a whole `make check`: the types and the tests, which the order of the two lines does not touch, were left out.
6. **The test of V2-16 replays three associations**, where the criterion names two: the third goes over the year's end (decision log 0062, item 51). The two of the criterion are replayed as it says.
7. **One traceback printed the development database's password for the app role**, the default of `.env.example`, when tests were started before the test database had been built again after a gate. Nothing else of the environment was printed, and `.env` was never read or printed.
8. **Scratch in the worktree, none of it committed.** A browser file of the build's own stood in `web/e2e/` for three short runs, to time the list and to measure the bills' table and the fields; and `Vendors.tsx` as `main` has it, read with `git show`, stood in the place of this piece's for two runs. Each was taken out again before anything else was done. No other checkout was read or run.
9. **The spec's Current State**: the three places listed under "Where the code differed from the spec's Current State".

Nothing else departs from the spec or the rules: no file outside the closed lists was changed, no test was weakened, skipped or deleted, no dependency was added, the four lock and manifest files are as they were, and the two generated files changed by `make types` alone.

## Not verified

- **The two thresholds and the seven classifications against the IRS's own text.** The founder's session read them, as the spec says; the build opened no site and holds them only to the spec.
- **That no carrier's name is a real insurer's.** The names are put together from made-up parts by the world's rules; no site and no register was looked at.
- **A hosted copy.** No release was run at a host. `make check-prod` is what shows the two steps on the production image, on a copy that holds nothing and on one that holds the demo.
- **A browser other than Chromium, a real telephone, a real printer and a screen reader.** The small window and the paper are Chromium's emulation, and the reading order was held by the tests' roles and names only.
- **`make check-years`.** Not run: the piece changes neither the replay, an oracle, a verify command of the ledger nor `prove_years`.
- **The words test of `main` on `main`.** That `web/e2e/zz-words.spec.ts` loses its race with the page as `main` has it was shown in this worktree, with that page put in the place of this piece's and two exports added so that the app loads; no other checkout was read or run.
- **How long the list's statement takes with far more vendors than the world's 122.** It was measured once on the development database, 1.5 ms for a page of 50; the tests count statements and measure no time.
- **A second reader's eye on the photographs.** They were looked at by the build alone.

## Merged

Merged into `main` on 2026-11-29 as the merge of `9affd1c`, by the founder's session, on the user's word that each new piece is merged as it passes the founder's session's checks. `9affd1c` holds `main` at `7aa13b9`, with what waits first, on top of which this piece was joined: the merge adds nothing to it.

**Settled by the founder's session, of what the build left to decide:** the three counts of `web/src/words.test.tsx` and the wait in `web/e2e/zz-words.spec.ts` stand, and the spec's rule 4 now names them; the one class `form-buttons` for both pieces' forms stands; the commit that has the three forms of a vendor's page follow look rule 14 stays; the mark under the vendor's name on the list of the bills, where the spec said after it, stands as the photographs asked, and is look rule 15; "In good standing", "In force", "On file" and "Replaced" are plain words, since only what a person must act on is a pill.

**The founder's session's own checks, on `9affd1c`:**

- Thirty breaks, one at a time, each restored, all caught. Seventeen through the server's tests: a certificate that does not count on its last day; the last of the days that count as soon left out; cover that ended reading as ending soon; the row recorded first standing; a vendor covered through its latest day; the statement taking the oldest certificate of a kind; every vendor with a tax form on file; soon as thirty-one days; the threshold of 2025 a cent more; an agent recording a tax form; a license stored under its issuer's name; the threshold itself not reached; a payment of New Year's Day in the year before; every vendor of a bill and of the list in good standing; the world's cover ending a year sooner; a record's key naming no command; and a license that ends soon needing no attention. Thirteen through the screens' tests: a day that is none sent as it stands in the address; every month with thirty-one days; the reader's day written day before month; soon as thirty days whatever the server says; "No tax form on file" in grey; "Needs attention" asking for every vendor; a vendor's link dropping the day asked; the two empty lists swapping their words; "Reached" and "Not reached" swapped; "In good standing" as a green pill written in the page; the bills' list asking with no day; the note on standing shown before an approval too; one marked bill told in the plural.
- One edit more changed no answer and no test failed on it, rightly: with the term for a license that ended taken out of `not_good_sql`, the term for a license that ends soon still holds for such a license. The last of the seventeen above was made in its place.
- The gate from a clean state, with `ANTHROPIC_API_KEY` exported empty: `make check` exit 0 in 1,321 seconds. `server tests: 2294 collected, 2265 passed side by side, 29 passed one after another`; 683 Vitest in 39 files; 64 Playwright and then 1 for the close desk; 55 photographs; the tree unchanged after it.
- `make check-prod`: exit 0 in 200 seconds on the branch, and again on `main` after the merge, before the push.
- The migration was read: three tables, each fenced, each with the company's key and a same-company reference to its vendor, each refusing an update, a delete and a truncate for every role, with the app role left to read and insert. The diff was read against the spec's closed lists: nothing is changed under `server/ledger/commands/`, in a model or a migration that stood, in `server/tenancy/` and `server/actions/` but for the two tests the spec names, in `db/`, the shell, `App.tsx`, a package file, a spec or `CLAUDE.md`. No test is skipped and none is taken out.
- The photographs `48` to `50` were looked at. The list under "Needs attention" as of Dec 15, 2026 holds the five vendors, each with its amber pill. The page of Collins, Johnson and Bryant says "Insurance expired" and "Standing as of Dec 15, 2026", shows its tax form "On file", its certificate "Expired", its license "In force" above the one it replaced, and for 2025 the threshold of 600.00 with Taylor Homeowners Association at 2,373.80, "Reached", and the sum with no verdict. On the Bills page "No tax form on file" stands under Benjamin, Tucker and Moore, and all ten columns are in view.

**Recorded with this merge:** `CLAUDE.md` takes the proposed text: the spec, two targets, the script and the twelfth `zz-` file with fifty-three photographs in the row of `make check`, the verify and the counts in the row of `make check-prod`, a section "Vendor record rules" of ten, vendor page rules 1 and 4, hosting rule 4, look rule 12 and a new one, 15, and work rule 2. The look spec takes the three amendments of this piece's spec, and the spec's rule 4 the lines the founder's session allowed during the build.

**What stays open:** the two thresholds and the seven classifications are settings a person holds against the tax authority's text before a release that matters; on the hosted copy two vendors read "expires within 30 days" only from early December 2026 to early January 2027; no kind of work is made for a vendor that needs attention; and the next piece that adds a rule for what a command names (`u5`) gives the three new commands theirs.
