# Vendor records: what is on file for a vendor, and a vendor's standing, progress

Spec: `docs/specs/v2-vendor-records.md`. Branch: `v2-vendor-records`, cut from `main` at `5eae4c1`. Built by one agent in its own worktree, `homeagent-v2`, with its own two Compose projects. No other checkout was read, no website was opened, and nothing calls a model: `ANTHROPIC_API_KEY` is empty in `.env` and was exported empty in every shell that ran a make or a Compose command. Choices the spec left open are in `docs/decision-logs/0062-v2-choices.md`.

This file is kept up to date as the work goes, so that the work can be picked up from it.

## Where it stands

GATES-PENDING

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
- 2026-11-29: A first whole `make check`, the photographs looked at, the deliberate breaks, and the gates from a clean state: see below.

## The acceptance criteria

CRITERIA-PENDING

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
4. Every file and line of the spec's "Current State" that the build met was where the spec says.

## Edits to existing tests

Every edit is one rule 4 names, but for those of the last two tables. The lines are those of the file on `main` at `5eae4c1`.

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

COUNTS-PENDING

## Deliberate breaks

BREAKS-PENDING

## The gates

GATES-DETAIL-PENDING

## The photographs

PHOTOGRAPHS-PENDING

## Proposed text for `CLAUDE.md`

The build did not change `CLAUDE.md`. The spec's proposed text stands as the spec writes it, brought up to what was built in these places.

**A section, "Vendor record rules":** the spec's nine rules, with these words for what was built:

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

**In the row `make check`:** after "then `scripts/check_board_report.sh`," add "then `scripts/check_vendor_records.sh`,". After the sentence on the sixth script add: "`scripts/check_vendor_records.sh` runs after it and before the browser tests, and is given no number, so that the seventh and the eighth stay the close desk's: it writes the vendors' records beside the world, which fails unless the file is the pinned one, records each through the action layer, and verifies them in the database after a first and a second load, which must execute no command." The count of the files named `zz-…` rises by one, to eleven, and the count of the photographs by three, to forty-eight, from what the row holds on `main` today; to what those files do add: "read the vendors that need attention on a stated day, one vendor's records and what `assoc-001` paid it in 2025 against figures worked out from the world's files, and the mark on a bill's row". To what the stack is left with add: "and every vendor's records".

**In the row `make check-prod`:** after "and the documents with `verify_documents`" add ", and the vendors' records with `verify_vendor_records`, and reads that the company holds as many tax forms, certificates and licenses as the file has lines of each kind". For "holds the one preparation of the demo's last step" read "holds the one preparation of the demo's 59th step". For "the two drafted reports of the demo's last two steps" read "of the demo's 54th and 55th steps".

**Hosting rule 4**, after "a month of a third association that waits at the close desk": ", then the two commands of `scripts/check_vendor_records.sh`, the vendors' records".

**Work rule 2**, after "the label of an audit entry's actor is in `server/audit/api.py`": ", and a vendor's standing is in `server/vendors/standing.py`".

**Look rule 12**, after its first sentence: "The reader's own day is read there too, by `readersDay`, and reaches a page through `today()` of `web/src/today.ts`."

**The paragraph of the current specs**, after the sentence on `docs/specs/u3-one-set-of-words.md`: the spec's sentence, as it stands.

**Two sentences of the table of targets that the two new steps make stale**, as the spec writes them: `--steps 59`, and "It is the demo's 59th step".

**For the spec's rule 4**, which the founder's session said it will amend itself: `web/src/words.test.tsx:235`, `:248` and `:251`.

## Deviations

DEVIATIONS-PENDING

## Not verified

NOT-VERIFIED-PENDING
