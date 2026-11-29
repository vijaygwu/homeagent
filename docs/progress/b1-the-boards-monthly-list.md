# Screens piece 7: the board's monthly list, progress

Spec: `docs/specs/b1-the-boards-monthly-list.md`. Branch: `b1-the-boards-monthly-list`, cut from `main` at `d657d2e`, and joined with `u5-rows-that-name-the-thing` at `edfb38a` by the merge `c747bd4`, which the founder's session asked for once the build had been handed back; and, after the gates on the joined tree, with `main` at `9032e61` by the merge `8614b5a`, which the founder's session asked for as well and which brings four files of record. Built by one agent in its own worktree, `homeagent-b1`, with its own two Compose projects. No other checkout was read, no website was opened, and nothing calls a model: `ANTHROPIC_API_KEY` is empty in `.env` and was exported empty in every shell that ran a make or a Compose command. Choices the spec left open are in `docs/decision-logs/0064-b1-choices.md`.

This file is kept up to date as the work goes, so that the work can be picked up from it.

## Where it stands

**Done, with the rename and the join. Every acceptance criterion, B1-1 to B1-28, is shown by the test it names; the 63 deliberate breaks of the spec's table were each made and each seen caught, and the list's seventeen again on the joined tree; and from a clean state `make check` and `make check-prod` exit 0 on the joined tree, `8328c4f`.** Before the rename and the join, this piece alone passed both gates from a clean state on `4cf4986`.

The head stands two commits after `8328c4f`, with no gate between: the merge of `main` at `9032e61` (`8614b5a`), which the founder's session asked for and which brings four files of record, and the commit that writes this file. The tree is clean and the stack is down.

Five things to read first:

- **The rename is made** (`8938187`). The spec named two new files that differ by their case alone, `boardList.ts` and `BoardList.tsx`, which this laptop's disk takes for one name. The build first found the section's file with `import.meta.glob` and proposed a rename; the founder's session decided it. The rule of what a packet holds is `web/src/pages/packetHolds.ts`, its test `packetHolds.test.ts`, `BoardPackets.tsx` takes the section by a plain import of `./BoardList`, and the glob is gone. See "A name the disk takes for another".
- **The join with `u5` is made** (`c747bd4`, and `a0771ad` after it). Six files conflicted. Two tests of `u5` and its photograph `59` were brought to the joined page, each after the founder's session had said so, and nothing else of `u5`'s tests was changed. See "The join with `u5`".
- **A packet reads as it did**: one packet photographed whole, on a screen and under print media, before the first change to the style sheet and after the last, is the same file, byte for byte, and so are the four digests of `web/src/styles.test.ts`, which no line of this piece changed. On the joined tree it was photographed once more: see "The packet, before and after".
- **The amendments to the look spec are not in `docs/specs/d1-look-of-the-screens.md`**, which the build does not change: they are the founder's session's to make at the merge. As `main` has that file at `9032e61` it holds `u5`'s amendments and names this piece nowhere.
- **Two deliberate breaks, 47 and 53, were caught at first only by tests that stood before this piece**, and by no test of B1-16, which the spec's table names for them. The list's own tests were made stronger (`b05ad59`) and both breaks made again, and each now fails a test of B1-16 as well. See "Deliberate breaks".

Nothing is pushed and nothing is merged into `main`. Two merges into this branch were made, each because the founder's session asked for it: `u5-rows-that-name-the-thing`, and then `main` once `u5` was recorded there.

## Steps

- 2026-11-29: Read the brief, `CLAUDE.md` whole, the spec twice, the look spec whole, and of `docs/specs/u6-money-pages.md`, `docs/progress/u6-money-pages.md` and `docs/specs/u4-what-waits-first.md` the parts on the Statements page, on paper, on the rules of that piece, on how a build is recorded and on the form behind its button. What was read of the code is under "What was read".
- 2026-11-29: The gate on the untouched branch point, `d657d2e`, to have a world and a packet to photograph before any change: `make up` exit 0 in 28 seconds, `make check` exit 0 in 1,563 seconds. `server tests: 2294 collected, 2265 passed side by side, 29 passed one after another`, 683 screen tests in 39 files, 64 browser tests and the close desk's one, 55 photographs: the numbers of `main`. The 55 photographs were copied to `var/look-before/`, and one packet was photographed whole by a one-off script: see "The packet, before and after". While that gate ran, nothing in the tree was changed: the code was drafted under `var/`, which git ignores.
- 2026-11-29: The two readings in `server/ledger/api.py`, their two test files, and the generated schema and types (`1dbc7e9`). One thing the first run of the tests found is under "What the tests found while they were written".
- 2026-11-29: The list on the Board packets page, with the rule of what a packet holds and the edits to the two existing tests of that page (`0c3b2f0`); then the two reports, the writer of a file, the rows of the seven files, the button, the style sheet's rules, and the edits to the tests of the Statements page, of the look and of the words (`be54533`).
- 2026-11-29: Scratch photographs of the new pages, wide, at 390 by 844 and under print media, looked at; two things were changed for what they showed (`2cc3d3c`): see "What the scratch photographs changed".
- 2026-11-29: The pages' own tests of the button, of the six tabs, of the list and of the style sheet's rules (`db58db8`).
- 2026-11-29: The browser files: the new one, the six photographs, and the edits to four (`02d65e8`). Each was run against the world the first gate left, but for `board-packet.spec.ts`, which issues commands and was left to the gate.
- 2026-11-29: One read of each reading for January 2025 of `assoc-036`, timed: see "One read of each reading".
- 2026-11-29: The general ledger's reading no longer looks at whether the month is whole before it takes a line (`07bd4aa`).
- 2026-11-29: The deliberate breaks: see "Deliberate breaks". Two, 47 and 53, were caught at first only by tests that stood before this piece; the list's own tests were made stronger (`b05ad59`) and the two made again.
- 2026-11-29: The packet photographed again, after the style sheet's last change; the two reports printed to PDF and looked at.
$1- 2026-11-29: Handed back. The founder's session decided the rename and asked for the join with `u5`, which merges first.
- 2026-11-29: The rename (`8938187`): `boardList.ts` to `packetHolds.ts` and its test with it, a plain import of the section, and every place that named the old file.
- 2026-11-29: The merge of `u5-rows-that-name-the-thing` at `edfb38a` (`c747bd4`), with six conflicts resolved as the spec's "Where this piece meets the others" says, and `make types`, which wrote the two generated files as the merge had left them. Two tests of `u5` then failed on their lists of requests; the founder's session was told, with the lines, and allowed the edits (`a0771ad`), with photograph `59`: see "The join with `u5`".
- 2026-11-29: The list's seventeen deliberate breaks made again on the joined tree: see "Deliberate breaks".
- 2026-11-29: The gates again from a clean state on the joined tree (`8328c4f`), all seven steps with exit 0 at the first run, and the photographs looked at once more, a packet whole among them: see "The gates" and "The photographs".
- 2026-11-29: `main` merged at `9032e61` (`8614b5a`), as the founder's session asked once `u5` was merged and recorded there: four files of record and nothing else, with no conflict. `CLAUDE.md` read as it then is, and the text proposed for it fitted to it. No gate was run for that merge: see "The join with `u5`".

## The acceptance criteria

**All 28 pass.** Each row passed in the gates from a clean state on the joined tree, `8328c4f`: the server's rows among its 2,326 tests, the rows of Vitest among its 775 tests in 45 files, and the browser rows among its 76 tests and the close desk's one. Each also passed in the first gates, on `4cf4986`, before the rename and the join.

| Criterion | Where it is shown |
|---|---|
| B1-1 What is in the register | `server/ledger/tests/test_check_register_api.py`: `test_the_register_lists_every_credit_of_a_cash_account_and_nothing_else` |
| B1-2 The register and the trial balance | the same file: `test_the_register_is_the_credits_of_cash_on_the_trial_balance` |
| B1-3 The general ledger and the trial balance | `server/ledger/tests/test_general_ledger_api.py`: `test_the_general_ledger_is_the_trial_balance_with_its_lines` |
| B1-4 One rule for a month, and its edges | `test_a_line_is_in_a_months_register_by_the_one_rule`; `test_a_line_is_in_a_months_general_ledger_by_the_one_rule`, which also replaces `_TRIAL_BALANCE_SQL` |
| B1-5 Who reads, and what is refused | `test_the_register_is_read_by_the_companys_staff_and_refuses_the_rest`; `test_the_general_ledger_is_read_by_the_companys_staff_and_refuses_the_rest` |
| B1-6 Nothing is written, and the statements are counted | `test_the_register_changes_nothing_and_reads_the_journal_once`; `test_the_general_ledger_changes_nothing_and_reads_the_journal_once` |
| B1-7 The limit | `test_the_register_holds_no_more_lines_than_its_limit`; `test_the_general_ledger_holds_no_more_lines_than_its_limit` |
| B1-8 The bytes of a file | `web/src/csv.test.ts`: "a file is its header and its rows, byte for byte", "a text is quoted only where it must be, and nothing is an empty field", "an amount is a plain number with two decimals, and what is not exact is refused", "a text that begins like a formula gets an apostrophe, and a negative amount none", "a column's name is a text, a day is the day as stored, and a row has the header's length" |
| B1-9 A file's name, and one place for a file | the same file: "a file's name is the association, the report and the month", "one file hands a file over, and the new files read no clock and write no money as a page does" |
| B1-10 A file holds what its table shows | `web/src/pages/reportCsv.test.tsx`: its seven tests, one for each file |
| B1-11 The button | `TrialBalance.test.tsx`: "the button that takes the trial balance away stands in a row of its own, with the tables alone", "a press hands over the file of the month shown, and says so when it could not"; `Statements.test.tsx`: "each of the six tabs hands over the file of the answer shown, from a row of its own", "no button where the page shows no table or the table has no row", "a hand-over that throws is said beside the button, and the statement stays"; `ledgerSheets.test.tsx`: "the check register's button hands over the file of the answer shown, or says that it could not", "the general ledger's button hands over the file of the month shown, or says that it could not", and the two tests past the limit |
| B1-12 The tabs and their addresses | `Statements.test.tsx`: "the check register and the general ledger are the fifth and the sixth tab, with addresses", "a report that loads, fails or has no books says what a statement says"; its tests of today, with six tabs |
| B1-13 The check register on the page | `ledgerSheets.test.tsx`: "the check register is a sheet with a section and a table for each cash account", "past the limit the check register says so, and draws no table and no button" |
| B1-14 The general ledger on the page | the same file: "the general ledger is a sheet with a table for each fund and a group of rows for each account", "past the limit the general ledger says so, and draws no table and no button" |
| B1-15 What a packet holds, by its content | `web/src/pages/packetHolds.test.ts`: "what a packet holds is read from its content, and nothing is said of a version with no rule" |
| B1-16 The list on the Board packets page | `BoardPackets.test.tsx`: "the list of what boards commonly review stands last, with its words, its links and what the latest packet holds", "the list's month is the address's, and its field puts the month in the address", "the list says nothing of a packet of a form it does not know, and says where a fund has no bank account", "the list says when it loads and when a read failed, and the page above it stays", "the list is drawn where a month is closed, to every role, and nowhere else"; and its 36 tests of today |
| B1-17 The words | `look.test.tsx`: "the trial balance page says what it said before the look", "the statements page says what the money pages give it, on each of its four tabs", and the new "the two new tabs of the statements page say what the board's monthly list gives them"; its test of the five pages that write a line of links, unchanged; `words.test.tsx`: "the check register …" and "the general ledger leaves no day as stored and moves none with the reader's zone", "the pages drawn are the ones the spec names", with 11 times of day |
| B1-18 The style sheet | `styles.test.ts`: "the row of the button is no page's own and is not printed, and the list's rules begin with its class"; the four digests, the test of the money pages' rules, of a sheet's totals and of the elements that scroll, unchanged |
| B1-19 A packet is as it was | `BoardPacket.test.tsx` and every test under `server/packets/tests/`, with no line changed, in the gate; this piece changes none of `board-packet-v1.sample.json`, `BoardPacket.tsx`, `statementTables.tsx`, `packetText.ts` or a file under `server/packets/` (`git diff edfb38a` names none; `u5`, which is merged into this branch, changes the list's answer in `server/packets/api.py` and its test, as its own spec says); "The packet, before and after" |
| B1-20 The register in the world | `web/e2e/zz-monthly-list.spec.ts`: "the check register of February is the world's payments, the transfer and the fee, and totals to the trial balance's credits" |
| B1-21 The general ledger in the world | the same file: "the general ledger of February is the trial balance with the lines the world's files tell" |
| B1-22 A file in the world | "a press on Download CSV saves the check register's file, made in the page" |
| B1-23 The list in the world | "the list of what boards commonly review says what February's latest packet holds, and its links lead there" |
| B1-24 Paper | "on paper the two reports are their heading, their lines and their tables, and the button's row is printed on no page" |
| B1-25 A small window | "at 390 by 844 the two reports and the list fit the window, and their tables scroll inside" |
| B1-26 Photographs | `zz-look.spec.ts`: "photographs the board's monthly list", "leaves every photograph of the list in var/look", with sixty-five names on the joined tree, `u5`'s `56` to `61` before this piece's `62` to `67`; `07-packets` waits for the list's table |
| B1-27 The other browser files | the gates: `zz-waits-first.spec.ts` with one edit and `zz-money-pages.spec.ts` with two and a comment; `board-packet.spec.ts` with one edit in the first gates and, on the joined tree, as `u5` has it, where this piece's edit falls away; every other browser file as it was, or as `u5` has it, `web/e2e-close/close-desk.spec.ts` among them; `closeDeskFiles.test.ts`, unchanged; the new file's six tests each hold that nothing but the sign-in is sent that is not a GET, and its test of the list that the label "Month" finds the form's field alone |
| B1-28 The gates | "The gates"; of the files under `server/` this piece changes `server/ledger/api.py` and adds the two new test files (`git diff --stat edfb38a -- server` names those three); no migration; `commands.test.ts` (51 commands), `Shell.test.tsx` (`ROUTES`, 23 rows) and the demo's tests (61 steps) pass unchanged; `git diff edfb38a` names none of `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock` |

## A name the disk takes for another

The spec's closed list of new files holds two whose names differ only in the case of the first letter and in the ending: `web/src/pages/boardList.ts`, the rule of what a packet holds, and `web/src/pages/BoardList.tsx`, the section. On this laptop every Python and Node command runs in a container that sees the tree through the laptop's disk, and that disk takes two names that differ only in their case for one name.

What was tried, each in the `web` service:

- `import { BoardList } from "./BoardList"`: TypeScript refuses it, `TS1149: File name '/repo/web/src/pages/boardList.ts' differs from already included file name '/repo/web/src/pages/BoardList.ts' only in casing`, and with it `TS2305: Module '"./BoardList"' has no exported member 'BoardList'`. It looked for `BoardList.ts` before `BoardList.tsx`, and the disk gave it `boardList.ts`.
- `import { BoardList } from "./BoardList.jsx"`, which TypeScript takes for `BoardList.tsx`: `tsc` passes, and Vite 8.3.8 gives the wrong file. A scratch test, which is not kept, asked for `./BoardList.jsx`, for `./BoardList` and for `./boardList` and printed what each module holds: all three held `THINGS` and `packetHolds`, the two exports of `boardList.ts`. The page then drew nothing: `Element type is invalid … got: undefined`, and 29 of the 36 tests of `BoardPackets.test.tsx` failed.
- `import { BoardList } from "./BoardList.tsx"` needs the compiler option `allowImportingTsExtensions`, which stands in `web/tsconfig.json`, a file the piece may not change.

A file under another name was outside the spec's closed list, so the build made none. Through `4cf4986`, the commit of the first gates, `BoardPackets.tsx` found the section's file by its name as it is on the disk, `import.meta.glob<typeof import("./BoardList.jsx")>("./BoardList.tsx", { eager: true })`, and asked for the component when the page was drawn. `tsc`, Biome, Vitest, the development server and the production build all took it. It was reported first in the hand-back, as an import of a form no other file of the screens has, with the proposal to rename one of the two files.

**The founder's session decided the rename, and it is made** (`8938187`): `web/src/pages/boardList.ts` is `web/src/pages/packetHolds.ts` and its test `web/src/pages/packetHolds.test.ts`, by `git mv`; `BoardPackets.tsx` holds `import { BoardList } from "./BoardList"`, as any component is taken, and the `import.meta.glob` with its function is gone; `BoardList.tsx` and the test take the rule from `./packetHolds`; the test that reads the sources (B1-9, in `csv.test.ts`) names `src/pages/packetHolds.ts`; and the decision log, this file and the text proposed for `CLAUDE.md` name the new file. The spec still names the old one: the founder's session puts the new names into it at the merge. `BoardPackets.tsx` and `BoardList.tsx` each read the other, the page for the section and the section for `packetsKey` and `packetPath`; neither uses the other before a page is drawn. After the rename Biome and `tsc` were clean and Vitest passed, 720 tests in 43 files, and the gates on the joined tree ran with it, the production build among them.

## What the tests found while they were written

- **A captured list of statements is read lazily.** Django empties its record of statements at the start of each request, and `CaptureQueriesContext.captured_queries` reads that record when it is asked, not when the block ends. The general ledger's test of the limit asked the trial balance between the block and the read, and found no statement at all. The statement is now read before the next request, and a comment says why.
- **Rows written by raw SQL are checked when a test ends.** The general ledger's test of twenty accounts first wrote each account's debit against operating cash, which leaves a reserve account's entry out of balance in its fund; the database's deferred check refused it when the test's transaction ended. Each pair is now written against the cash account of its own fund.
- **`white-space` is no colour.** The new test of the style sheet first took the property's name for the word `white`. It now leaves the property's name out, as the look spec does.
- **`toBeInstanceOf(Uint8Array)` fails across the test's two worlds**: the encoder's array is Node's and the test's `Uint8Array` is jsdom's. The test holds the bytes themselves and the array's own tag.

## One read of each reading

Each reading says how many statements it sends, counted in its test.

| Reading | Statements of its own | In all, for one request of the tests | What the count grows with |
|---|---|---|---|
| check register | 4: the association and the month; the cash accounts with their funds; their bank accounts; the lines, with the payment, the vendor and the bill joined to them | 9 | nothing. It is 9 for a month of ten lines and of a thousand, and for three bills paid and for thirty, each with a vendor and a bill of its own (`test_the_register_changes_nothing_and_reads_the_journal_once`) |
| general ledger | 1: the accounts, their figures and the month's lines together; and by `actor_labels` one more where a line was posted by a staff member and one more where one was posted by an agent | 6, 7 or 8 | the kinds of actor that posted a line of the month, two at most. It is 7 for a month of ten lines and of a thousand posted by a staff member and the system, and 6 with lines in two accounts and in twenty posted by the system alone (`test_the_general_ledger_changes_nothing_and_reads_the_journal_once`) |

The five others of a request are not the reading's: a savepoint and its release, the session, the company's fence, and the staff member. Exactly one statement of each reading names `journal_line`. The figures above were read from the tests' own captures, printed once by a wrapper that changed no file.

Neither reads a clock, a `created_at`, a `posted_at` or an audit entry, and neither writes: each test holds the row count of every fenced table before and after, and that the only statement that changes a row is the session's. Both run inside the company's fence, and each statement that names `journal_line` holds the association's own condition on the lines: a second association of the same company, with lines under the same codes and a payment under the same check number, is in neither answer of the first.

**Timed, for January 2025 of `assoc-036`, the largest association, at full scale.** The month was replayed on the development database of this worktree (`replay_events --through 2025-01-31`, 1,241 commands) and reconciled (`reconcile_month`, which records the bank's fee and its interest), and a one-off script in the `e2e` service asked each reading five times as the admin, through the development server:

| Reading | Lines | Size of the answer | One read, in milliseconds |
|---|---|---|---|
| check register | 26: 24 payments, the transfer and the fee | 11,578 bytes | 39, 39, 39, 35, 36 |
| general ledger | 3,571 | 762,591 bytes | 125, 123, 127, 179, 125 |
| trial balance, beside them | | 7,581 bytes | 52, 53, 51, 50, 52 |

The page drew the general ledger of that month, 3,679 rows of both tables, 624 milliseconds after the address was opened. The count of lines is the lower figure of the spec's estimate, 3,571; the answer is about three quarters of a megabyte, where the spec expected up to 1.3 for the largest month. It is one laptop, one run, with the sibling's stack up beside this one.

## The packet, before and after

**A packet reads as it did.**

One packet, the one the first row of the table of packets of `assoc-001` leads to in the world the first gate left (February 2025, version 3, made by `manager1@example.com`), was photographed by a one-off script in the `e2e` service, which is not committed: whole on a screen 1440 wide, whole under print media, the window as `08-packet` takes it, and the table of packets alone. It was photographed twice before the first change to the style sheet, to see that two runs give one file, and once after the last change to it (`2cc3d3c`; no later commit names `web/src/styles.css`), on the same database, so that the packet and the times on it are the same.

| Photograph | sha256 before the first change | After the last |
|---|---|---|
| the packet whole, on a screen | `aca3ea0636b2fd4c092c0f4ccb3f81939c1e2d8203e6db9e61ea68bf63cb76d5` | the same |
| the packet whole, under print media | `6d63f27ef1ec3d72796c49351da2d22a4c6b248896c642025909a2daca45ba4d` | the same |
| the packet's window, as `08-packet` | `d4608e88a2fc034c3ae20e7cedfb034b5be73139ac9b9816d61a96f4ec04ef7f`, which is also the first gate's `08-packet.png` | the same |
| the table of packets alone | `d4cda143b0edff1a7ee46406bfea8688c4df435818ac5ccbcd929ddd1844507b` | the same |

All four are the same file, byte for byte. The style sheet gained 85 lines and no line of it was changed or taken out (`git diff d657d2e -- web/src/styles.css` holds no removed line). The four digests of `web/src/styles.test.ts` stand: that file gained one test and a pattern, and no line of it was changed or taken out. `BoardPacket.tsx`, `statementTables.tsx`, `packetText.ts`, `board-packet-v1.sample.json` and every file under `server/packets/` are as they were. `07-packets`, the page of the packets, is another photograph than before, as it must be: the list stands under its table. The first gates' own `08-packet.png`, on `4cf4986`, is that file too, byte for byte. **On the joined tree** the same packet was photographed once more after the gates on `8328c4f`: under print media it is the same file as before any change, byte for byte, and so is the table of packets alone; on a screen it differs in the side navigation alone, where `u5`'s counts stand, and in no pixel of the packet's own page. The figures are under "The photographs".

## What the scratch photographs changed

The new pages were photographed by a one-off script while the style sheet was written, wide, at 390 by 844 and under print media. Two things were changed for what they showed (`2cc3d3c`):

- **A day stood on two lines**, "Feb 1," over "2025", in both reports wherever a row's words were long, and an invoice number broke at its hyphen. A day stays on one line in both reports, and an invoice number in the register.
- **At 390 by 844 the list's second column stood a word to a line**, and the third was pushed out of sight with its words broken. The two cells keep a least width, and the table scrolls inside its card.

## What was read

Read whole before the first change: `CLAUDE.md`; the spec, twice; the look spec; of the server `ledger/api.py`, `ledger/tests/test_entries_api.py`, `ledger/tests/books.py`, `payments.py`, `banking.py`, `year_end.py`, `conftest.py` of the ledger's tests and of the server, `actions/tests/world.py`; of the screens `pages/Statements.tsx`, `statementSheets.tsx`, `TrialBalance.tsx`, `BoardPackets.tsx`, `MonthControl.tsx`, `money.ts`, `dates.ts`, `today.ts`, `api/client.ts`, `session.ts`, `test/helpers.tsx`, `test/setup.ts`, `test/statements.ts`, and `pages/BoardPackets.test.tsx`. Read in part or by search: `docs/specs/u6-money-pages.md` (parts 4 to 7 and its rules), `docs/progress/u6-money-pages.md` (its form, the packet, the edits, the breaks, the gates, the photographs, the proposed text), `docs/specs/u4-what-waits-first.md` (part 6), `ledger/models.py`, `ledger/cash.py`, `ledger/chart.py`, `ledger/types.py`, `audit/api.py` (`actor_labels`), `audit/models.py`, the commands `transfer_between_funds`, `pay_vendor_bill`, `record_bank_item`, `import_bank_statement`, `reverse_journal_entry` and `close_period` (`close_conditions`), `work/tests/test_one_rule.py`, `styles.css` (the first rules, the filters, the cards and tables, the statements', the money pages' block, the block for paper), `styles.test.ts`, `look.test.tsx`, `words.test.tsx`, `states.test.ts`, `times.test.tsx`, `money.test.ts`, `pages/Bank.tsx`, `BoardPacket.tsx`, `packetText.ts`, `Statements.test.tsx`, `TrialBalance.test.tsx`, `BoardReports.test.tsx`, `closeDeskFiles.test.ts`, the `Makefile`, `docker-compose.yml`, `web/playwright.config.ts`, and of the browser files `zz-staff.ts`, `zz-money-pages.spec.ts`, `zz-look.spec.ts`, and the lines rule 4 names in `board-packet.spec.ts` and `zz-waits-first.spec.ts`. The spec of `u5` was not read beyond what this spec says of it: no join was asked for.

## Where the code differed from the spec's Current State

Every line the spec gives for `main` at `293317c` is the line of `d657d2e`: the two commits between them change files under `docs/` alone. Each place was as the spec says. What differs:

1. **Two of the spec's new files could not be told apart by an import on this laptop**, and one was renamed by the founder's session's decision: "A name the disk takes for another".
2. **The look spec holds none of the seven amendments.** The spec says the founder's session makes them "in the commit that holds this spec". `docs/specs/d1-look-of-the-screens.md` at `d657d2e` names `b1` nowhere. The build does not change that file, and the brief says that this is no finding.
3. **`BoardReports.test.tsx:1279` needs a wait the rule names in words and not by a line.** Rule 4 has the state "no packet yet" read "once the list's table is drawn"; the loop that draws the five states waits for a state's first words alone. One `if` of three lines after `:1294` waits for the list's table in that one state. It is listed with the edits.
4. **Rule 4's `:951-957` of `Statements.test.tsx` speaks of "a test that walks `TABS`".** No test walks it: `TABS` is read by `tabsFor` alone, which says what the tabs should be and presses none. So no existing test asks the two new readings, and `statementRoutes()` at `:45-53` is as it was. The loop of five views at `:1083-1093` is as it was too; the six views are walked by a new test.
5. **The estimate.** The spec expected about 18 server tests and about 60 Vitest tests; there are 11 and 37.

## Edits to existing tests

Every change to an existing test, by the lines of `d657d2e`, which are the lines of `293317c` the spec's rule 4 gives. Each is one rule 4 names, or an import, a constant, a helper or a comment that follows such an edit, and each of those is marked. No test was weakened, skipped or deleted, no assertion was taken out or made looser, and no validator, timeout, threshold, snapshot or suppression was touched. The reasons (a) to (d) are those of rule 4: (a) the Board packets page reads two more things; (b) that page holds one more section; (c) the Statements page has six tabs; (d) a table has a button's row above it.

**`web/src/pages/BoardPackets.test.tsx`**, the page's own file. Its 36 tests keep their names and what they protect, and all 36 pass with these edits and no other.

1. After `:33` and after `:46`: the type `BankAccount`, and the constants `BANK_ROUTE`, `OPERATING_BANK`, `RESERVE_BANK`, `BANK_ACCOUNTS` and `LIST_HEADING`. *Follow the edits below.*
2. `:132`, the helper's comment, and before it three helpers: `packetOf`, a packet of the list with the sample's content; `listRoutes`, the routes of the list's two reads; and `level2`, the words of the page's headings of level 2. *Follow the edits below.*
3. `:133-138`: `readRoutes` answers the list's reads as well, by `...listRoutes(items)` (a).
4. After `:263`: the first test waits for the list's table, so that the list's reads are made before the command. `:352-357`: its list of requests holds the bank accounts and the latest packet of February after the page's own two, before the command (a).
5. `:276-277`: the headings of level 2 are the list's alone, with its comment (b). `:313-315`: with the form open they are "Make a packet" and then the list's (b).
6. `:365-374`, `:409-415`, `:439-452`: the three tests' own routes gain the list's, by `...listRoutes(…)`, with the items the list then holds (a). `:928-956`: the fourth gains the bank accounts; its two packets were there (a).
7. `:493-500`: the test waits for the list's table, and its list of requests ends with the list's two reads (a).
8. `:1122`, `:1165`, `:1212`: the headings of level 2 are the list's alone (b).
9. `:1365-1367`: "January 2025" is found in the table named "Board packets" (b). `:1371`: in the three cases with a ledger the headings of level 2 are the list's alone, and in the fourth there is none (b).
10. After `:1388`: five new tests, with their helpers.

The lines rule 4 says stand were run as they are, and pass: `:385-388`, `:420-422`, `:427`, `:460`, `:470`, `:477`, `:482`, `:540-542`, `:557-562`, `:580-585`, `:602`, `:709`, `:834-841`, `:995-997`, `:1121`, `:1123-1125`, `:1145-1146`, `:1157-1158`, `:1164`, `:1189-1193`, `:1211` and `:1332-1342`.

**`web/src/pages/BoardReports.test.tsx`.**

11. `:1277-1279`: the state "no packet yet" has one element more under the page's `section`, the list's, with its whole text for a month with no packet; the comment above says so (b).
12. `:1283`: the stub answers the bank accounts (a).
13. After `:1294`: in that one state the loop waits for the list's table before it reads the page's words. *Follows 11: rule 4 has the words read "once the list's table is drawn" and names no line for the wait.*

**`web/src/words.test.tsx`.**

14. After `:16`: the import of the sample packet. *Follows 15.*
15. `:1205-1208`, in "the packets": the answers gain the bank accounts and the packet of February (a); the page is read once the list's table is drawn, `ready: "In the packet"`, and its words gain the line about the packet (b).
16. Before `:920`: two answers, `CHECK_REGISTER` and `GENERAL_LEDGER`. *Follow 17.*
17. After `:1492`: two pages more, the check register and the general ledger, each with its month and its days in words (c). After `:1593`: the list of the pages' names gains the two, last (c). The count of the times of day is 11, as it was.

**`web/src/look.test.tsx`.**

18. `:315-324`: the Trial balance's words gain "Download CSV" after "Closed", with a comment (d).
19. `:1222`: the comment says that the six names stand as links (c). `:1243-1258`: what stands above every statement gains "Check register" and "General ledger" after "Vendors' bills by age" and "Download CSV" after "Closed", and its comment says so (c, d).
20. After `:1453`: one new test, the text of the two new tabs.

**`web/src/pages/Statements.test.tsx`.**

21. `:4`, after `:6`, after `:25`: imports for the new tests, `beforeEach`, the schema's types, `csvBytes` and the six functions of `reportCsv.ts`. After `:27`: a function of the file's own in the place of `saveFile`, by `vi.mock("../download")`, and the record of what it was handed. *Follow the new tests. The mock holds for every test of the file; none of the 21 that were there presses the button.*
22. `:284` and `:892`, two comments: the page's links are the six tabs and the two of the month. `:290-301` and `:895-906`: the two lists of links gain the two new tabs (c).
23. `:313-323`: the tabs' six names, with the comment (c).
24. `:325-333`: the element after the row of the month is the button's row, `table-tools`, and the statement follows it, with the comment (d).
25. `:951-957`: `TABS` holds the six, with its comment (c). No test walks `TABS`, so none answers a new reading for it: "Where the code differed", point 4.
26. After `:1743`: five new tests, with their helpers.

The lines rule 4 says stand were run as they are, and pass: `:154-156`, `:263-265`, `:329-330`, `:334-339`, `:736-742`, `:1033-1034`, `:1082-1095` and `:1604-1611`.

**`web/src/pages/TrialBalance.test.tsx`.** No line of an existing test changes.

27. `:4`, after `:7`, after `:9`: imports for the new tests. After `:11`: the function in the place of `saveFile`, as in 21. *Follow the new tests.*
28. After `:1151`: two new tests. `:814-819` stands, and passes.

**`web/src/styles.test.ts`.** No line of an existing test changes; after `:1675`, one new test and the pattern it finds the piece's rules by. `MONEY_CLASSES` is as it was.

**`web/e2e/board-packet.spec.ts`.** `:177`: before the first packet the page has no table named "Board packets", with a comment (b). `:176` stands. **This edit fell away in the join**: `u5` replaces `:176-177`, and on the joined tree the file is `u5`'s.

**`web/e2e/zz-waits-first.spec.ts`.** `:361`: before the button is pressed the headings of level 2 in `main` are the list's alone, with a comment (b).

**`web/e2e/zz-money-pages.spec.ts`.** `:679-684`: the tabs' six names (c). `:1003`: six links, and the comment at `:1015` (c).

**`web/e2e/zz-look.spec.ts`.** `:15-17` and `:28`: the count in the head comment, fifty-nine before the join and sixty-five on the joined tree, eleven of them in a small window, twelve with `u5`'s `61`, and two under print media, and whose the numbers `62` to `67` and `56` to `61` are. After `:93`: six names more in `NAMES`. After `:183`: the test waits for the list's table before it takes `07-packets` (b). After `:1333`: the new test, before the last.

**The lines of `u5`'s tests the join changed** are not in this list: they are under "The join with `u5`", each with its reason.

**Outside rule 4's places.** The brief allows two kinds of line without asking, a count that moves only because of what this piece adds and an exact list of an answer's names, to be listed here. **There is none**: no count and no list of a test outside rule 4's places had to move.

## Paths changed, against the spec's table

Against `u5`'s head, `git diff --stat edfb38a` names 35 files: the spec, which `main` holds and `u5`'s branch was cut before; this file and the decision log; and the 32 below. Every one of the 32 is in the spec's table of shared files, among the tests rule 4 names, or in its list of new files, but for `packetHolds.ts` and its test, which the spec lists under the name `boardList`: the founder's session decided the rename. `web/e2e/board-packet.spec.ts` is not among them on the joined tree: this piece's one edit to it fell away in the join. Before the join, `git diff --stat d657d2e` named the same files and that one, less the spec.

| Path | What changed |
|---|---|
| `server/ledger/api.py` | `MAX_REPORT_LINES`; the schemas of the two readings; `check_register_rows` and `general_ledger_rows` with their two statements, each built when it is asked; the two endpoints; and the file's first comment, which names them. No line of `LINE_IN_PERIOD_SQL`, `_TRIAL_BALANCE_SQL`, `trial_balance_rows`, `build_trial_balance`, the entries' endpoint, the bills' part or another reading changed: the diff is one hunk of the first comment and one hunk added at the file's end |
| `server/ledger/tests/test_check_register_api.py`, `test_general_ledger_api.py` | new: six tests and five |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types`, and by nothing else |
| `web/src/csv.ts`, `web/src/download.ts`, `web/src/csv.test.ts` | new |
| `web/src/pages/reportCsv.ts`, `reportCsv.test.tsx`, `DownloadCsv.tsx`, `ledgerSheets.tsx`, `ledgerSheets.test.tsx`, `packetHolds.ts`, `packetHolds.test.ts`, `BoardList.tsx` | new; `packetHolds.ts` and its test are the spec's `boardList.ts` and `boardList.test.ts`, renamed |
| `web/e2e/zz-monthly-list.spec.ts` | new: six tests |
| `web/src/pages/Statements.tsx` | two views, two readings, the two reports and the button's row, with `fileOf`, which says which file a tab hands over and where it has none |
| `web/src/pages/statementSheets.tsx` | the word `export` before `linesOf` and before `FundSection`. Nothing else |
| `web/src/pages/TrialBalance.tsx` | the button's row and its three imports; the word `export` before `entryText` and before `GROUP_TEXT`. The formatter then sets `GROUP_TEXT`'s type on three lines, since the line is longer by the word |
| `web/src/pages/BoardPackets.tsx` | the section is drawn last, by one import and nine lines where the page is drawn. The title, the link, the button, the form, the table and the page's own two reads are as `u5` leaves them |
| `web/src/styles.css` | 85 lines added and none changed or taken out, in three places: `.table-tools` after the filters' rules; after the money pages' rules, two rules for the two reports, each beginning with `.statements-page`, and seven for the list, each beginning with `.board-list`; and `.table-tools` in the block for paper. No colour is written, no value is added to the first block, and no rule stands in a block for a small window |
| `web/src/pages/BoardPackets.test.tsx`, `BoardReports.test.tsx`, `Statements.test.tsx`, `TrialBalance.test.tsx`, `web/src/look.test.tsx`, `words.test.tsx`, `styles.test.ts` | as "Edits to existing tests" says, and the new tests |
| `web/e2e/zz-waits-first.spec.ts`, `zz-money-pages.spec.ts`, `zz-look.spec.ts` | as "Edits to existing tests" says, and the new test of photographs; in `zz-look.spec.ts` also what the join gave `u5`'s photograph `59` |
| `docs/progress/b1-the-boards-monthly-list.md`, `docs/decision-logs/0064-b1-choices.md` | new, the build's own |

Not changed, as the spec's closed list asks: every other file under `server/`, so no command, no model, no migration, `server/packets/`, `server/audit/`, `server/vendors/`, `server/work/`, `server/agents/`, `server/actions/`, `server/tenancy/`, `server/world/`, `server/homeagent/` and `server/conftest.py`; `db/`, `scripts/`, the `Makefile`, the Compose files, the `Dockerfile`s and `docs/hosting/`; `web/src/shell/`, `App.tsx`; `money.ts`, `dates.ts`, `today.ts`, `states.ts`, `commands.ts`, `times.tsx`, `idempotency.ts`, `test/helpers.tsx`, `test/statements.ts`; `board-packet-v1.sample.json`, `BoardPacket.tsx`, `BoardPacket.test.tsx`, `statementTables.tsx`, `packetText.ts`, `MonthControl.tsx`, `Bank.tsx`, `Bills.tsx`, `BoardReports.tsx` and every other page; every other browser file; `web/package.json`, `web/package-lock.json`, `server/pyproject.toml`, `server/uv.lock`, `web/tsconfig.json`, `web/vite.config.ts`; every spec; `CLAUDE.md`.

## Test counts

As the gates counted them: the first on `4cf4986`, this piece alone on `main`; the second on `8328c4f`, the joined tree.

| Suite | `main` at `d657d2e` | This piece alone, `4cf4986` | `u5` alone, by its progress file | The joined tree, `8328c4f` | New with this piece |
|---|---|---|---|---|---|
| Server tests | 2,294: 2,265 side by side, 29 one after another | 2,305: 2,276 and 29 | 2,315: 2,286 and 29 | 2,326: 2,297 side by side, 29 one after another | 11: six in `test_check_register_api.py`, five in `test_general_ledger_api.py`, all rolled back and none marked `serial` |
| Vitest | 683 in 39 files | 720 in 43 files | 738 in 41 files | 775 in 45 files | 37, in 4 new files and 6 that were there: `csv.test.ts` 7, `reportCsv.test.tsx` 7, `ledgerSheets.test.tsx` 6, `packetHolds.test.ts` 1, `Statements.test.tsx` 5, `BoardPackets.test.tsx` 5, `TrialBalance.test.tsx` 2, `words.test.tsx` 2, `look.test.tsx` 1, `styles.test.ts` 1 |
| Browser tests | 64, and the close desk's 1 | 71, and 1 | 69, and 1 | 76, and the close desk's 1 | 7: the six of `zz-monthly-list.spec.ts` and "photographs the board's monthly list" |
| Photographs | 55 | 61 | 61 | 67: sixty-five of `zz-look.spec.ts` and the close desk's two | `62` to `67` |

## The texts of `look.test.tsx`, line by line against `main`'s

`look.test.tsx` holds the whole text of `main` of seven pages. What this piece changes of it, word by word; a line with no mark is as it was, `+` comes, and nothing goes.

### The Trial balance

```
  Trial balance
  Previous month
  Month
  January 2025 / February 2025 / March 2025
  Next month
  Closed
+ Download CSV
  Operating fund
  Code … (every word after it as it was)
```

### Statements, what stands above every statement

```
  Statements
  Balance sheet
  Income statement
  Owners' balances by age
  Vendors' bills by age
+ Check register
+ General ledger
  Previous month
  Month
  January 2025 / February 2025 / March 2025
  Next month
  Closed
+ Download CSV
```

Under it, the texts of the four statements are as they were, to the word: the balance sheet, the income statement, owners' balances by age and vendors' bills by age.

### The check register, new, in a test of its own

Under what stands above every statement:

```
+ Check register
+ For February 2025
+ Amounts in US dollars
+ Operating cash
+ Operating fund · Operating account
+ 3 payments
+ Day / Paid by / Number or reference / Paid to / Invoice / For / Amount
+ Feb 10, 2025 / Check / 1017 / Gonzalez, King and Dodson / GKD-7 / Monthly grounds maintenance / 1,058.74
+ Feb 25, 2025 / Transfer between funds / Transfer to reserve / 23,596.00
+ Feb 28, 2025 / Bank fee / Monthly service fee / 25.00
+ Total / 24,679.74
+ Reserve cash
+ Reserve fund
+ 1 payment
+ Day / Paid by / Number or reference / Paid to / Invoice / For / Amount
+ Feb 19, 2025 / Bank transfer / ACH-000030 / Brown, Phillips and Brown / BPB-2 / Seal coating of the parking lot / 5,092.41
+ Total / 5,092.41
```

### The general ledger, new, in the same test

Under what stands above every statement:

```
+ General ledger
+ For February 2025
+ Amounts in US dollars
+ Operating fund
+ Day / Entry / Posted by / Debit / Credit / Balance
+ 1000 Operating cash
+ Opening balance / 253,077.34 Dr
+ Feb 3, 2025 / Payment received / system / 347.00
+ Feb 10, 2025 / Payment of invoice GKD-7 / accountant1@example.com / 1,058.74
+ Total / 347.00 / 1,058.74
+ Closing balance / 252,365.60 Dr
+ 1200 Assessments receivable
+ Opening balance / 347.00 Dr
+ Feb 3, 2025 / Payment received · Unit 101 / system / 347.00
+ Total / – / 347.00
+ Closing balance / –
+ 2000 Accounts payable
+ Opening balance / 3,000.00 Cr
+ Feb 10, 2025 / Payment of invoice GKD-7 · Gonzalez, King and Dodson / accountant1@example.com / 1,058.74
+ Total / 1,058.74 / –
+ Closing balance / 1,941.26 Cr
+ Total / 1,405.74 / 1,405.74
+ Reserve fund
+ Day / Entry / Posted by / Debit / Credit / Balance
+ 1500 Reserve cash
+ Opening balance / –
+ Total / – / –
+ Closing balance / –
+ Total / – / –
```

No other text of the file changes, and its test of the five pages that write a line of links passes unchanged: no new file of the pages writes one.

## The seven files, and what each was compared with

A file holds what the spec's one rule says and nothing a sheet would run: a text that begins with `=`, `+`, `-`, `@`, a tab or a carriage return gets an apostrophe (`csv.test.ts`), and an amount is digits, one point and at most one minus sign. For each of the seven files, what it was compared with:

| File | Compared with | Where |
|---|---|---|
| `trial-balance` | The page's two tables, drawn by `TrialBalance` from one answer written in the test, with an account's entries open: every row but a group's heading row and the entries, every text, every figure read back as cents, an opening balance as two fields, the empty cells of the page as `0.00`, the openings of the rows of totals empty and no other. Each fund's accounts add up to its "Total" in four columns. And, in a browser, the world's February: 26 rows marked `Item`, and Operating cash's row to the six figures of the spec | `reportCsv.test.tsx`; `zz-monthly-list.spec.ts` (B1-22) |
| `balance-sheet` | The page's one table, drawn by `BalanceSheet` from `balanceSheet()` of `web/src/test/statements.ts`: every row, the section's heading in a column, a column for each fund under its name and one for their total, a dash as `0.00`, a figure in parentheses with a minus sign, the four totals marked `Total`. The total across the funds is the one `balanceSheetOf` gave the table | `reportCsv.test.tsx` |
| `income-statement` | The page's two tables, drawn by `IncomeStatement` from `incomeStatement()` with one account renamed to hold a comma, and again with no budget: every row, each difference as the table shows it, and with no budget the two actuals alone, the five other fields empty | `reportCsv.test.tsx` |
| `owners-balances-by-age` | The page's table, drawn by `Receivables` from `receivables()` with one unit renamed to hold a comma: each unit and the "Total", and the units add up to the total in six columns | `reportCsv.test.tsx` |
| `vendors-bills-by-age` | The page's one table, drawn by `Payables` from `payables()` with the vendor renamed to hold a comma: the vendor and the fund's "Total"; the fund that owes nothing has no table and no row | `reportCsv.test.tsx` |
| `check-register` | The page's two tables, drawn by `CheckRegister` from one answer written in the test, with a vendor's name that holds a comma, a bill's description that holds a quote and a fee whose memo holds a quote: every row, the fund and the bank account from the line the page shows above the table, the code from the answer, the day as the stored day whose words the cell shows. And, in a browser, a real download: the bytes Chromium saved are, byte for byte, those a writer of the test's own writes from the world's files: 40 payments and 2 totals | `reportCsv.test.tsx`; `zz-monthly-list.spec.ts` (B1-22) |
| `general-ledger` | The page's two tables, drawn by `GeneralLedger` from one answer written in the test, with a memo that holds a quote and a vendor's name that holds a comma: for each account its heading row's code and name in two columns, its opening balance, its lines, its "Total" and its closing balance, a balance in two fields, a line's empty side as `0.00`, and each fund's "Total". The lines of the fund that has lines add up to its total | `reportCsv.test.tsx` |

Each of the seven is also held, in the page's own test, to be the bytes `csvBytes` gives the rows of `reportCsv.ts` for the answer the page holds, under the name of the association, the report and the month shown (`TrialBalance.test.tsx`, `Statements.test.tsx`, `ledgerSheets.test.tsx`). No file was opened in a sheet: what a sheet makes of one is not verified.

**Chromium raised a download in the `e2e` service: yes.** Each press on "Download CSV" in the browser test raised one download and no request to the server; its suggested name was `csvName`'s, `taylor-homeowners-association-check-register-2025-02.csv` for the register, and the saved file's bytes were read from where Playwright kept it and were the test's own, byte for byte. It was seen by hand against the world the first gate left, and in the gate.

## Deliberate breaks

After the tests passed, the piece's own code was broken on purpose, one place at a time, and each break was put back. Each break is a set of exact replacements in one committed file, kept as a file under `var/b1/breaks/`, which is not committed, and made by a script there: it stops unless the tree under `web/` and `server/` is as committed, makes the replacements, each of which must find its text exactly once, checks that the tree then differs, runs the tests named below, writes down every test that failed, puts the file back from the commit, and stops unless the tree is as committed again. No gate ran while a break stood. No break failed to apply.

What was run for a break: for a break of the server, the two new test files, in the `tools` service on `homeagent_test`, one after another; for a break of the screens, `tsc` and the whole of Vitest in the `web` service; and, where the spec's table names a browser's criterion, the new browser file, `zz-monthly-list.spec.ts`, in the `e2e` service against the world the first gate left, after the development server had taken the break in. For breaks 49, 54 and 54b the test of `zz-waits-first.spec.ts` that opens the two forms was run as well, which finds the packet form's field by the label "Month". `board-packet.spec.ts`, which also finds it so, issues commands and was not run against that world.

The server's breaks were made on `07bd4aa` and the screens' on `2d9c180`; breaks 47 and 53 were made again, and 54b was made, on `b05ad59`.

**Every break was caught by a test. Two were caught at first only by a test that stood before this piece, and by no test of the criterion the spec's table names for them: 47 and 53.** Both are findings, and the criterion's tests were made stronger (`b05ad59`):

- **Break 47, a packet read again though the page holds it**, made as the list keeping a packet under a key of its own. At first only "a packet opened before is read afresh after a newer version is made" failed, the test that holds `:995-997`: it counts three reads of the packet where it expects two. No test of B1-16 failed: each drew the page of the packets alone, where a packet is read once under either key. The test "the list's month is the address's, and its field puts the month in the address" now opens a packet's own page first and goes from it to the list of that packet's month: the list shows what the packet holds, and the packet is asked for once in all. Made again, the break fails that test as well (`BoardPackets.test.tsx:1919`).
- **Break 53, the list drawn while the page's own reads are on their way.** At first only "is still loading while the months are known and the list is not" failed, the test that holds `:420-422`. The list's own test of where it is drawn held the page with neither read back, where the break draws nothing, since no month is known. The test "the list is drawn where a month is closed, to every role, and nowhere else" now also holds the page with the months back and the packets on their way, and with the packets back and the months on their way: no section, and no read of the list. Made again, the break fails that test as well (`BoardPackets.test.tsx:2232`).

Every other break was caught at the first try by a test of every criterion the table names for it; where the table names a second criterion that is a browser's, both failed. Four things to know:

- **Break 26 has two halves**, a line feed alone and a mark before the header, and was made as two breaks, 26a and 26b. **Break 54 has two forms**, the table named with the word and the section's heading written with it, and was made as 54 and 54b. So the spec's 63 breaks are 65 runs, and with the two made again 67.
- **Break 18, another company's association answered, cannot be made in a reading**: the fence is the database's, and no statement of the app's role sees another company's rows. It was made as what a reading can get wrong: an answer of nothing, 200, where it found no row, in place of 404.
- **Break 31, the button drawn past the limit, changes nothing for the check register unless it is made both ways**: past the limit the register's answer holds no line, and the page offers no file for a register with no payment whatever the limit says. The break turns the test of the limit round for the register and takes it out for the general ledger. The two tests past the limit catch it; each is a test of two criteria, B1-11 with B1-13 and B1-11 with B1-14, and says so in its first line.
- **The four places the table says stand** are in the tests that failed with their breaks: `TrialBalance.test.tsx:814-819` in "the months beside the one shown are a link away, and neither at its end of the ledger" (34), `Statements.test.tsx:1604-1611` in "the three other statements keep their shape" (35), `BoardPackets.test.tsx:420-422` in "is still loading while the months are known and the list is not" (53) and `:995-997` in "a packet opened before is read afresh after a newer version is made" (63).

No break changed no answer. Rows are the spec's, in its order; the rows of 47 and 53 are of the second run. A criterion's name stands for the test that shows it, as "The acceptance criteria" lists them; "(n tests)" says how many tests of that criterion failed.

| # | The break | Caught by |
|---|---|---|
| 01 | a payment dated the day after the month's last day listed in the register | Server: B1-4 (register) |
| 02 | an owner's payment, a debit, listed in the register | Server: B1-1, B1-2 |
| 03 | the register listing entries of the kind vendor_payment alone | Server: B1-1, B1-2, B1-4 (register), B1-6 (register), B1-7 (register). Browser: B1-20, B1-22 |
| 04 | the reserve side of a transfer listed under reserve cash | Server: B1-1, B1-2 |
| 05 | a reversal that puts cash back taken off the register's total | Server: B1-1, B1-2 |
| 06 | one total for both cash accounts | Server: B1-1, B1-2. Browser: B1-20, B1-22 |
| 07 | a payment joined by its vendor and not by its entry, so that it takes another payment's number | Server: B1-1, B1-2 |
| 08 | a register amount sent below zero | Server: B1-1, B1-2, B1-4 (register), B1-5 (register), B1-6 (register), B1-7 (register) |
| 09 | a line left out of an account: the lines joined to a unit, so that a line with no unit is lost | Server: B1-3, B1-4 (ledger), B1-5 (ledger), B1-6 (ledger), B1-7 (ledger) |
| 10 | a debit written as a credit | Server: B1-3, B1-5 (ledger). Browser: B1-21 |
| 11 | an opening balance that takes the month's own lines | Server: B1-3, B1-4 (ledger), B1-7 (ledger) |
| 12 | a closing balance worked out again as the opening plus the debits plus the credits | Server: B1-3, B1-4 (ledger), B1-7 (ledger) |
| 13 | an account with no line left out of the general ledger | Server: B1-3, B1-4 (ledger), B1-7 (ledger) |
| 14 | the lines of a year_end entry left out of January | Server: B1-3 |
| 15 | the ledger's lines ordered by their id alone | Server: B1-3, B1-4 (ledger), B1-5 (ledger) |
| 16 | the trial balance's statement pasted into the general ledger's as a copy, and not taken by its name | Server: B1-4 (ledger) |
| 17 | one statement for each account | Server: B1-6 (ledger), B1-7 (ledger) |
| 18 | another company's association answered: where the reading finds no row it answers with nothing in place of 404 | Server: B1-5 (register), B1-4 (ledger), B1-5 (ledger) |
| 19 | a month past the limit sent cut off, with complete true | Server: B1-7 (register), B1-7 (ledger) |
| 20 | an audit entry written by a reading | Server: B1-6 (register), B1-6 (ledger) |
| 21 | an amount in a file with a thousands separator | Vitest: B1-8 (3 tests), B1-10 (6 tests). Browser: B1-22 |
| 22 | a field with a comma left unquoted | Vitest: B1-8 (3 tests), B1-10 (7 tests). Browser: B1-22 |
| 23 | a double quote not written twice | Vitest: B1-8 (3 tests), B1-10 (2 tests) |
| 24 | a negative amount in a file in parentheses | Vitest: B1-8 (2 tests), B1-10 (2 tests) |
| 25 | a day in a file in words | Vitest: B1-8 (2 tests), B1-10 (2 tests) |
| 26a | lines that end with a line feed alone | Vitest: B1-8 (5 tests), B1-10 (7 tests) |
| 26b | a mark before the header | Vitest: B1-8 (2 tests) |
| 27 | a dash of the table written as an empty field | Vitest: B1-10 |
| 28 | a subtotal marked Item | Vitest: B1-10 |
| 29 | an apostrophe put before a negative amount | Vitest: B1-10 (2 tests), B1-8 (2 tests) |
| 30 | a file made from the month first shown after another is chosen | Vitest: B1-11 (4 tests) |
| 31 | the button drawn past the limit | Vitest: B1-13 and B1-11 (the test past the limit), B1-14 and B1-11 (the test past the limit) |
| 32 | the button asking the server for the file | Vitest: B1-11 (5 tests). Browser: B1-22 |
| 33 | the button printed | Vitest: B1-18. Browser: B1-24 |
| 34 | the button's row drawn as a child of the row of the month | Vitest: B1-11; and of the tests that were there "the months beside the one shown are a link away, and neither at its end of the ledger" |
| 35 | the button's row drawn inside div.statement-view | Vitest: B1-11 (3 tests); and of the tests that were there "shows the balance sheet of the latest closed month, the funds side by side", "the three other statements keep their shape" |
| 36 | the button's row hidden on paper by a rule that begins with .statements-page, so that the Trial balance prints it | Vitest: B1-18. Browser: B1-24 |
| 37 | a rule for the general ledger's table that does not begin with .statements-page | Vitest: B1-18; and of the tests that were there "every rule of the money pages begins with its page's class, and names no class of a packet" |
| 38 | a new tab whose address leaves the month out | Vitest: B1-12 (2 tests), B1-11; and of the tests that were there "shows the balance sheet of the latest closed month, the funds side by side", "each association row links to its statements, which the app shows at its route", "the four statements are tabs with addresses, and Back returns to the statement before", "the tabs are there once the periods are known, whatever the statement does" |
| 39 | the page adding the register's total itself | Vitest: B1-13 |
| 40 | the list saying the general ledger is in a packet | Vitest: B1-16, B1-15. Browser: B1-23 and B1-27 |
| 41 | the list saying the reserve reconciliation is in a packet that holds none | Vitest: B1-15, B1-16 |
| 42 | the list saying the budget is in a packet whose budget is null | Vitest: B1-15 |
| 43 | a packet of an unknown content_version read by the rule of version 1 | Vitest: B1-15, B1-16 |
| 44 | the list reading the month's first packet and not its latest | Vitest: B1-16 (5 tests); and of the tests that were there "test_packets_list_page", "says when a read failed, and reads both again" |
| 45 | the list shown for an open month | Vitest: B1-16 |
| 46 | a link of the list that leaves the month out | Vitest: B1-16 (2 tests). Browser: B1-23 and B1-27 |
| 47 | a packet read again though the page holds it: the list keeps a packet under a key of its own | Vitest: B1-16; and of the tests that were there "a packet opened before is read afresh after a newer version is made" |
| 48 | a statute named in the section: a made-up act's name put into the second sentence | Vitest: B1-16 (2 tests); and of the tests that were there "the packets page links to the drafted reports in every state, and its other words are as they were" |
| 49 | the list's field named Month | Vitest: B1-16 (5 tests); and of the tests that were there "the packets page links to the drafted reports in every state, and its other words are as they were", "test_packets_list_page", "is still loading while the months are known and the list is not", "a read-only user sees the packets and no form", "shows the form to a user of the role admin", "shows the form to a user of the role accountant", "shows the form to a user of the role manager", "sends an empty note as it should be sent", "sends a note of spaces only as it should be sent", "sends a note of a NUL character and spaces as it should be sent", "sends a note with a NUL character in it as it should be sent", "sends a note with white space inside as it should be sent", "shows the message of period_open", "shows the message of a 403", "shows the message of a 403 with no body", "shows the message of another refusal", "shows the message of a 422", "shows the message of a 500 with internal_error", "shows the message of a 400 with no code", "shows the message of a 413 that is not JSON", "the button is disabled while a call is on its way", "the note box takes 5,000 characters and no more", "test_packet_form_keys", "a packet opened before is read afresh after a newer version is made", "each association row links to its packets, which the app shows at their routes", "the form that makes a packet waits behind its button", "the form says which version of the month it would make", "with make in the address the form opens on that month, and closing it takes make out". Browser: B1-23 and B1-27, B1-25. Browser, `zz-waits-first.spec.ts`: B1-27 |
| 50 | the list drawn above the table of packets | Vitest: B1-16; and of the tests that were there "the packets page links to the drafted reports in every state, and its other words are as they were" |
| 51 | the list's button after a failed read named Try again | Vitest: B1-16 |
| 52 | a change of List for that takes make out of the address | Vitest: B1-16 |
| 53 | the list drawn while the page's own reads are on their way | Vitest: B1-16; and of the tests that were there "is still loading while the months are known and the list is not" |
| 54 | the list's table named "What a board reviews each month" | Vitest: B1-16 (5 tests); and of the tests that were there "the packets page links to the drafted reports in every state, and its other words are as they were", "test_packets_list_page", "says when a read failed, and reads both again". Browser: B1-23 and B1-27, B1-25. Browser, `zz-waits-first.spec.ts`: B1-27 |
| 54b | the list's section named by a heading with that word: the heading reads "What a board reviews each month" | Vitest: B1-16 (5 tests); and of the tests that were there "the packets page links to the drafted reports in every state, and its other words are as they were", "test_packets_list_page", "says when a read failed, and reads both again", "the form that makes a packet waits behind its button", "with make in the address the form opens on that month, and closing it takes make out". Browser: B1-23 and B1-27, B1-25. Browser, `zz-waits-first.spec.ts`: B1-27 |
| 55 | the register's lines read without the association's condition, so that it lists another association's payment | Server: B1-1, B1-2, B1-4 (register), B1-6 (register), B1-7 (register) |
| 56 | the ledger's lines joined to their accounts by the code alone | Server: B1-3, B1-6 (ledger), B1-7 (ledger) |
| 57 | the payment, its vendor or its bill asked for once for each line of the register | Server: B1-6 (register) |
| 58 | every line fetched past the limit, and dropped where the answer is made | Server: B1-7 (register), B1-7 (ledger) |
| 59 | the register's statement built when the module is loaded | Server: B1-4 (register) |
| 60 | a zero written as an empty field in the trial balance's file | Vitest: B1-10 |
| 61 | a balance's other side left empty in the general ledger's file | Vitest: B1-10 |
| 62 | a saveFile that throws leaving the page with no word of it | Vitest: B1-11 (4 tests) |
| 63 | the section's read of a packet stale at once, as the client's default is | Vitest: B1-16; and of the tests that were there "a packet opened before is read afresh after a newer version is made" |


**The breaks and the join.** The table above is of the breaks as they were made, before the rename and the join: breaks 40 to 43 in the file that is now `packetHolds.ts`, and the others of the list in `BoardList.tsx` and `BoardPackets.tsx` as they stood then. The join put `u5`'s lines, its rows and its tests on the page the list stands on, so **the list's seventeen breaks, 40 to 54, 54b and 63, were made again on the joined tree** (`a0771ad`), by the same script, each restored, with `tsc` and the whole of Vitest; no browser file was run for them. Break 50, the list drawn above the table, was written anew for the page as `u5` leaves it, since the lines it moves had changed; the sixteen others applied as they were, to the renamed file where they name it. **All seventeen were caught**, each by a test of every criterion of the screens the spec's table names for it, B1-15 and B1-16, and 47 and 53 by the stronger tests of B1-16.

| # | The break, on the joined tree | Caught by |
|---|---|---|
| 40 | the list saying the general ledger is in a packet | Vitest: B1-16, B1-15 |
| 41 | the list saying the reserve reconciliation is in a packet that holds none | Vitest: B1-15, B1-16 |
| 42 | the list saying the budget is in a packet whose budget is null | Vitest: B1-15 |
| 43 | a packet of an unknown content_version read by the rule of version 1 | Vitest: B1-15, B1-16 |
| 44 | the list reading the month's first packet and not its latest | Vitest: B1-16 (5 tests); and of the other tests of the screens, `u5`'s among them, "test_packets_list_page", "says when a read failed, and reads both again", "a line for each month whose drafted report waits leads to that month's draft" |
| 45 | the list shown for an open month | Vitest: B1-16 |
| 46 | a link of the list that leaves the month out | Vitest: B1-16 (2 tests) |
| 47 | a packet read again though the page holds it: the list keeps a packet under a key of its own | Vitest: B1-16; and of the other tests of the screens, `u5`'s among them, "a packet opened before is read afresh after a newer version is made" |
| 48 | a statute named in the section: a made-up act's name put into the second sentence | Vitest: B1-16 (2 tests); and of the other tests of the screens, `u5`'s among them, "the packets page links to the drafted reports in every state, and its other words are as they were" |
| 49 | the list's field named Month | Vitest: B1-16 (5 tests); and of the other tests of the screens, `u5`'s among them, "the packets page links to the drafted reports in every state, and its other words are as they were", "test_packets_list_page", "is still loading while the months are known and the list is not", "a read-only user sees the packets and no form", "shows the form to a user of the role admin", "shows the form to a user of the role accountant", "shows the form to a user of the role manager", "sends an empty note as it should be sent", "sends a note of spaces only as it should be sent", "sends a note of a NUL character and spaces as it should be sent", "sends a note with a NUL character in it as it should be sent", "sends a note with white space inside as it should be sent", "shows the message of period_open", "shows the message of a 403", "shows the message of a 403 with no body", "shows the message of another refusal", "shows the message of a 422", "shows the message of a 500 with internal_error", "shows the message of a 400 with no code", "shows the message of a 413 that is not JSON", "the button is disabled while a call is on its way", "the note box takes 5,000 characters and no more", "test_packet_form_keys", "a packet opened before is read afresh after a newer version is made", "each association row links to its packets, which the app shows at their routes", "the form that makes a packet waits behind its button", "the form says which version of the month it would make", "with make in the address the form opens on that month, and closing it takes make out" |
| 50 | the list drawn above the table of packets | Vitest: B1-16; and of the other tests of the screens, `u5`'s among them, "the packets page links to the drafted reports in every state, and its other words are as they were" |
| 51 | the list's button after a failed read named Try again | Vitest: B1-16 |
| 52 | a change of List for that takes make out of the address | Vitest: B1-16 |
| 53 | the list drawn while the page's own reads are on their way | Vitest: B1-16; and of the other tests of the screens, `u5`'s among them, "is still loading while the months are known and the list is not" |
| 54 | the list's table named "What a board reviews each month" | Vitest: B1-16 (5 tests); and of the other tests of the screens, `u5`'s among them, "the packets page links to the drafted reports in every state, and its other words are as they were", "test_packets_list_page", "says when a read failed, and reads both again", "a line for each month whose drafted report waits leads to that month's draft", "the table lists every closed month, the latest first, and says where a month has no packet" |
| 54b | the list's section named by a heading with that word: the heading reads "What a board reviews each month" | Vitest: B1-16 (5 tests); and of the other tests of the screens, `u5`'s among them, "the packets page links to the drafted reports in every state, and its other words are as they were", "test_packets_list_page", "says when a read failed, and reads both again", "the form that makes a packet waits behind its button", "with make in the address the form opens on that month, and closing it takes make out", "a line for each month whose drafted report waits leads to that month's draft", "the table lists every closed month, the latest first, and says where a month has no packet" |
| 63 | the section's read of a packet stale at once, as the client's default is | Vitest: B1-16; and of the other tests of the screens, `u5`'s among them, "a packet opened before is read afresh after a newer version is made" |

## The gates

### The gates on the joined tree, on `8328c4f`

From a clean state, with `ANTHROPIC_API_KEY` exported empty and the tree committed and clean at `8328c4f`, the joined tree with the rename, by the same script. It was run once. No step was run twice, and ruff did not fail on its cache after the clean.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 4 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 35 |
| `make up` | 0 | 21 |
| `make check` | 0 | 1,460 |
| `make check-prod` | 0 | 203 |
| `make down` | 0 | 4 |

`make check` printed `server tests: 2326 collected, 2297 passed side by side, 29 passed one after another`. No test failed side by side, and none was run again to pass. Vitest: 775 tests in 45 files. Playwright: 76 passed, with no test retried, and then the close desk's 1. Photographs written to `var/look/`: 67, the sixty-five of `zz-look.spec.ts` and the close desk's two. `make types` wrote the two generated files as they are committed. `make check-prod` ended with its browser test, 1 passed, and removed its own `-prod` project.

That is `u5`'s 2,315 server tests, 738 Vitest tests in 41 files, 69 browser tests and 61 photographs, and this piece's 11, 37 in 4 files more, 7 and 6.

Between `8328c4f` and the head stand two commits and no gate: `8614b5a`, the merge of `main` at `9032e61`, which brings four files of record, and the commit that writes this file. The gated tree and the head differ in `CLAUDE.md`, `docs/specs/d1-look-of-the-screens.md`, `docs/specs/u5-rows-that-name-the-thing.md`, `docs/progress/u5-rows-that-name-the-thing.md` and this file, and in nothing else.


### The first gates, on `4cf4986`: this piece alone on `main`, before the rename and the join

From a clean state, with `ANTHROPIC_API_KEY` exported empty and the tree committed and clean at `4cf4986`, by one script (`var/b1/gates.sh`, which is not committed) that runs the seven steps of the brief one after another, stops at the first that does not exit 0, and writes each step's exit and seconds. It was run once. No step was run twice, and ruff did not fail on its cache after the clean.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 4 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 62 |
| `make up` | 0 | 22 |
| `make check` | 0 | 1,617 |
| `make check-prod` | 0 | 278 |
| `make down` | 0 | 4 |

`make check` printed `server tests: 2305 collected, 2276 passed side by side, 29 passed one after another`. No test failed side by side, and none was run again to pass. Vitest: 720 tests in 43 files. Playwright: 71 passed, with no test retried, and then the close desk's 1. Photographs written to `var/look/`: 61. `make check-prod` ended with its browser test, 1 passed, and removed its own `-prod` project.

`main` had 2,294 server tests, 683 Vitest tests in 39 files, 64 browser tests and the close desk's 1, and 55 photographs: this piece adds 11, 37 in 4 files more, 7 and 6. On the untouched branch point, `d657d2e`, before any change, the same laptop gave `make up` exit 0 in 28 seconds and `make check` exit 0 in 1,563 seconds, with the numbers of `main`.

## The photographs

### On the joined tree

The gates on `8328c4f` wrote 67 photographs to `var/look/`: the sixty-five of `zz-look.spec.ts`, `u5`'s `56` to `61` and this piece's `62` to `67` among them, and the close desk's two. These were looked at once more, on a screen:

| Photograph | What was seen |
|---|---|
| `07-packets` | The page as both pieces leave it, in the world of the gate: the title, "Drafted reports", "Make a packet", the table of the four packets, and under it the list, drawn whole: its heading, its two sentences, "List for" with February 2025, "Latest packet: February 2025, version 3" and the first rows of its table. No line of a draft and no row "No packet yet", since no report waits and both closed months have a packet. Beside three side links stand `u5`'s counts, 27, 2 and 2 |
| `59-packets-months` | `u5`'s photograph, from the answers written in the test: the line "A drafted report waits for a decision. Read the draft of January 2025" on its amber ground, the button, the table with February 2025 twice, January 2025 as text with "No packet yet" and December 2024; and under it the list for February 2025, with "Latest packet: February 2025, version 2" as a link and its table drawn. It does not say "Could not load the list." |
| `62-check-register` | As in the first gates, row for row: 39 payments and 81,346.41, one payment and 5,092.41, the rules over the totals. The side navigation has the three counts, and "Lender questionnaires" stands on two lines beside its count |
| `63-general-ledger` | As in the first gates: the six tabs, the button, the heading, "1000 OPERATING CASH", the opening balance 253,077.34 Dr and the first lines |
| `64-general-ledger-paper` | As in the first gates: the name, the heading with its lines, the fund and the table; no navigation, so no count, no tabs, no title, no row of the month and no button |
| `65-board-list` | The whole page: the table of four packets and the list with its eight rows, five "In the packet", "In part" with its two small lines, two "Not in the packet", for version 3 of February |
| `66-check-register-small` | 390 by 844: the row of links with "Work 27", the six tabs in three rows, the month's row, the button, the heading and the first card. Nothing is wider than the window |
| `67-board-list-small` | 390 by 844: the list at the top of the window, its table in its card, which scrolls sideways |

**A packet whole, once more.** After those gates the packet of the first row, February 2025, version 3, was photographed by the same one-off script, and each photograph compared with the one taken on `d657d2e` before any change:

- **Under print media, whole: the same file, byte for byte** (`6d63f27e…`). A printed packet is as it was.
- **The table of packets alone: the same file, byte for byte** (`d4cda143…`).
- **On a screen, whole and as the window shows it: 4,547 pixels differ, all of them inside x 28 to 224 and y 129 to 447, which is the side navigation**: `u5`'s counts beside Work, Invoice inbox and Lender questionnaires, and the links under them, which stand lower since "Lender questionnaires" takes two lines beside its count. No pixel of the packet's own page differs: its cover, its sections and its tables begin at x 288. The gate's own `08-packet.png` differs from the first gate's in the same box, and from the photograph taken by hand in 108 pixels, the digits of Work's count, 27 in the gate's world and 43 after the close desk's month.

So a packet reads as it did; what changed around it is the shell's, and `u5`'s.

### In the first gates, before the rename and the join

The gate on `4cf4986` wrote 61 photographs to `var/look/`: the 55 of `main` and `62` to `67`. Each of the nine below was looked at on a screen. `64` is the page under print media; for paper the two reports and the trial balance were also printed to PDF by Chromium, Letter, by a one-off script against the world the first gate left, and the pages were looked at.

| Photograph | What was seen |
|---|---|
| `62-check-register` | The whole page, 1440 wide. The six tabs in one row, "Check register" marked; the row of the month with "Closed"; "Download CSV" in a row of its own under it; then "Check register", "For February 2025", "Amounts in US dollars". Operating cash: "Operating fund · Operating account", "39 payments", seven columns, every day on one line and every invoice number on one line, "Bank transfer" on two lines in its narrow column. The transfer reads "Transfer between funds", with no number, payee or invoice, "Transfer to reserve", 23,596.00; the fee reads "Bank fee", "Monthly service fee", 25.00. "Total" 81,346.41, with a single rule above the figure and a double rule under it, over the figure's cell and not the label. Reserve cash: "1 payment", check 5002, 5,092.41, and its total. Each table sets its columns for itself, so the columns of the second do not line up with the first's. Nothing overlaps and nothing is cut. The side navigation ends at the window's height, as on every whole-page photograph. |
| `63-general-ledger` | The window, 1440 by 960: "General ledger" marked among the six tabs, the row of the month, the button, the heading and its two lines, the card "Operating fund", six columns, the heading row "1000 OPERATING CASH", "Opening balance" with 253,077.34 Dr under Balance, then lines "Payment received", "system", 347.00 under Debit, the Credit and Balance cells empty. |
| `64-general-ledger-paper` | Under print media: the association's name, "General ledger", "For February 2025", "Amounts in US dollars", "Operating fund", the table's heading row and the account's rows across the page's width. No side navigation, no tabs of the association or of the statements, no title, no row of the month, no button, no card. |
| `65-board-list` | The whole page of the packets with `?period=2025-02`: the title, "Drafted reports", "Make a packet", the table of the four packets, and under it the list: the heading, the two sentences in the muted colour and no wider than a line of reading, "List for" with February 2025, "Latest packet: February 2025, version 3" with its link, and the table in a card: three columns and eight rows. The middle column holds seven links and, for the bank's statements, the sentence as text; the third reads "In the packet" five times, "Not in the packet" twice, and "In part" with its two lines in small muted words under it. Words alone: no pill and no colour but the links'. |
| `66-check-register-small` | 390 by 844: the six tabs in three rows of two, each wholly in the window, "Check register" marked; the month's field between its two links and "Closed" on the line under them; the button; the heading and its lines; the head of the first card with "39 payments". Nothing is wider than the window. The association's tabs scroll in their own row, as on every page. |
| `67-board-list-small` | 390 by 844, with the list brought to the top of the window: the heading, the two sentences, "List for", the line about the packet, and the table in its card. The first column is whole; the second is cut at the card's edge, and the card scrolls sideways to it and to the third. The page is no wider than the window. |
| `03-trial-balance` | As it was but for one row: "Download CSV" under the row of the month and above the first fund's card, which stands 57 pixels lower. The table itself is as it was. |
| `06-statements` | The balance sheet. Six tabs where there were four, in one row; "Download CSV" between the row of the month and the heading. The heading, its lines and the table are as they were, 57 pixels lower. |
| `07-packets` | The title, the link, the button and the table of the packets as they were; under the table the list, drawn whole with its table and not loading: its heading, its sentences, its field, the line about the packet and the first rows are in the window. |

**On paper, in the PDFs.** The check register of February is four pages. The association's name, the heading and its lines stand once; the table's heading row stands at the top of each page; no button, no tab, no title, no row of the month and no navigation is printed. The operating account's total stands once, at the end of its table, with its rules. Two things a reader of paper will see, neither changed: **the reserve account's one line ends the third page and its "Total" stands alone at the top of the fourth**, under the heading row, since a page ended between a table's last line and its foot; and **the general ledger of that month is 132 pages**, about 28 lines to a page, with the heading row on each page, an account's own heading row once where the account begins and not again on the page after, and an account's "Total" and its "Closing balance" parted where a page ends between them. The fund's total stands once, at the end of its table, with its rules. The trial balance prints its title, its month and its tables, and no row of the button.

**A packet reads as it did**: `08-packet.png` is the same file as on `d657d2e`, byte for byte.

**The other photographs.** A one-off script compared each of the 55 with the one the first gate took on `d657d2e`: 36 are the same file. Of the 19 that differ, nine show what this piece changed and nothing else to the eye: `03`, `06`, `07`, `33` (the Statements page after a tab was pressed: six tabs and the button), `35` and `37` (the trial balance: the button's row; `35` is 57 pixels taller), `44` and `47` (a statement: six tabs and the button's row; `44` is 57 pixels taller) and `54` (the packet's form: the list's first lines at the window's foot). Eight show a time of day or an id that is new with every load of the world: `12`, `27` and `41` (the audit log's times), `17`, `18`, `24` and `25` (the runs' times) and `09` (the company's id in the owners' sign-in address). Two differ by a few pixels and look the same: `34` by 52 pixels on the edge of the field "Paid on", and `51` by 38 pixels in a strip two pixels wide at the left edge of the page's content. Neither page is touched by this piece; what moves those pixels was not looked into.

## The join with `u5`

The founder's session asked for this one merge when the build was handed back: `git merge u5-rows-that-name-the-thing`, a merge and not a rebase, with the tree committed and no gate running. Rows that name the thing (`u5`) merges into `main` first, so this piece is the second of the two and the join is its work.

**The merge commit is `c747bd4`**, of `8938187`, this branch after the rename, and `edfb38a`, the head of `u5-rows-that-name-the-thing` when it was merged: `dbeade2` and the one commit after it, which changes `server/work/tests/test_things.py` alone. `u5` was cut from `c87aeff`, the commit of `main` before the one that holds this piece's spec, so nothing but `u5`'s 40 commits came with it. Nothing was pushed, and nothing was merged into `main` or from it.

What was read for it: this spec's "Where this piece meets the others"; and on `u5`'s branch, by `git show` from this worktree and in no other checkout, `docs/progress/u5-rows-that-name-the-thing.md`: "The paths changed", "Edits to existing tests", "What the second of the two to merge joins", "Text proposed for `CLAUDE.md`" and "The gates".

### The conflicts

Git merged 57 of `u5`'s 63 files with no word from the build, six of them files both pieces change: `web/e2e/zz-waits-first.spec.ts`, where no line is common; `web/src/look.test.tsx`, `web/src/words.test.tsx` and `web/src/styles.css`, where each piece's additions stand side by side; and the two generated files. Six files conflicted.

| File | The conflict | How it was resolved |
|---|---|---|
| `web/src/pages/BoardPackets.tsx` | Three places: the file's first comment, where each piece says what it gave the page; one import line, `./BoardList` against `../shell/waiting`; and the end of what the page draws, the table with this piece's list after it against `u5`'s table, which takes the closed months | Both additions stand, as the spec's join list says. The comment says both. Both imports, in the order Biome keeps. From the top the page holds the title, the line of links, `u5`'s lines of drafts that wait, the button or the form, `u5`'s table with a row for every closed month, and last this piece's list. Neither piece's part was changed |
| `web/e2e/board-packet.spec.ts` | `:176-177`: this piece's line that the page has no table named "Board packets" before the first packet, against `u5`'s lines, in which that table has two rows of "No packet yet" and a line of a draft that waits | `u5`'s lines, whole: this piece's edit falls away, as the spec says, and the file is `u5`'s, line for line. `u5`'s rows are looked for inside the table named "Board packets", and its line that the sentence "No packet yet." is not on the page looks for the whole text, so the list's "February 2025 has no packet yet." changes nothing there |
| `web/src/pages/BoardReports.test.tsx` | The words of the state "no packet yet": this piece had the button, the sentence and the list's section; `u5` the button and the table's words | The button's words, then `u5`'s table, "Month", "Version", "Made", "By", "Note", "January 2025", "No packet yet", then the list's section as the last element, as the spec says of `:1279`. The comment says both |
| `web/src/styles.test.ts` | Each piece adds one test and its patterns at the file's end | `u5`'s part first, as `u5` has it, then this piece's. No line of either was changed: the file is `u5`'s file with this piece's 139 lines after it |
| `web/src/pages/BoardPackets.test.tsx` | Each piece adds tests and helpers at the file's end: `u5` three tests, this piece five | `u5`'s three first, then this piece's five. The edits each piece made to the tests that were there merged with no conflict, the one test that holds an edit of each among them |
| `web/e2e/zz-look.spec.ts` | The count in the head comment, whose the numbers are, the names, and each piece's new test before the last | Sixty-five screens, twelve of them on a telephone (`26`, `27`, `32`, `36`, `37`, `41`, `46`, `47`, `55`, `61`, `66`, `67`) and two under print media (`45`, `64`); `56` to `61` are `u5`'s and `62` to `67` this piece's; `NAMES` in the order of the numbers; `u5`'s test first and this piece's after it, both before the last, so that the photographs are taken in order |

**The generated files.** `make types` was run on the merged tree, exit 0: `web/openapi.json` and `web/src/api/schema.d.ts` came out as the merge had left them, byte for byte, with `u5`'s readings and this piece's two. Nothing of either was written by hand.

**Nothing owed in `server/audit/things.py`**: this piece adds no command. `u5`'s test of that table passes on the joined tree.

### The lines of `u5`'s tests the join changed

Each was told to the founder's session first, with the line, and changed only after it had said yes; nothing else of those tests was changed, and no assertion went. Lines are those of `u5`'s branch at `edfb38a`.

| File and test | `u5`'s line | What changed | Why |
|---|---|---|---|
| `web/src/pages/BoardPackets.test.tsx`, "a line for each month whose drafted report waits leads to that month's draft" | `:1419-1423` and `:1464-1471`, the stubs of its first two draws | each gains `...listRoutes(ITEMS)`, the routes of the list's two reads, with a comment | The page is drawn with two closed months, so the list is drawn under the table and reads the bank accounts and February's latest packet. With no route for them the list said that it could not load |
| | `:1453-1457` | waits for the list's table, and holds `seen()` to the page's two readings followed by the list's two reads, the four written out | It held the page to its two readings and no other. With the list on the page the page asks four, as the spec's join list says: "it holds those two and the list's reads" |
| | `:1499` | waits for the list's table, and holds `seen()` to the same four, written out, where it held a length of 2 | The same; the list is whole and no longer a length |
| | `:1415`, its `fails_when` | says the page's two readings and then the list's two reads | The comment says what the test holds |
| the same file, "the table lists every closed month, the latest first, and says where a month has no packet" | `:1552-1555` | waits for the list's table, and holds `seen()` to the page's two readings followed by the bank accounts, the three written out | March, the month the list shows there, has no packet, so the list reads the bank accounts alone |
| | `:1503`, its `fails_when` | says the page's two readings and then the bank accounts | The comment says what the test holds |
| `web/e2e/zz-look.spec.ts`, "photographs rows that name the thing…", photograph `59-packets-months` | before `:1712`, where the page is opened | answers the read of the stub's latest packet of February, `STUB_ID(803)`, with the content of `web/src/pages/board-packet-v1.sample.json` under that id, version 2 and February; the bank accounts are the server's own for `assoc-001` | The photograph answers the page's two readings itself, with packets no world holds. The list reads the latest of them, which the server answers 404, and the photograph showed "Could not load the list." The spec's join list says the photograph answers the list's reads as well |
| | before `:1723`, the photograph | waits for the list's table | So that the photograph shows the list drawn and not loading |
| | `:1`, and after `:39` | `readFileSync` in the import, and the constant `SAMPLE_PACKET_FILE` | Follow the two lines above |

**No lookup of `u5`'s tests had to be held to a table, a region or a section.** Each place where a test of `u5` looks up a text, a heading or a role on the Board packets page already names the table "Board packets", a class of `u5`'s own (`p.waiting-note`, `td.no-packet`) or a whole text. `web/e2e/zz-rows.spec.ts` is as `u5` has it: at 390 by 844 it holds the first card of the page, which is the table of packets, and the list's table is this piece's to hold (B1-25).

**Seen and left, as the founder's session said.** `web/src/pages/BoardReports.test.tsx`, `u5`'s "a rejected draft leaves the packets' list, so the packets page draws no line for it", draws the whole app on the packets page with one closed month and no route for the bank accounts. The list there says that it could not load; the test does not look at the list and passes. It is as `u5` has it.

**The edits by this piece to tests that were there** are those of "Edits to existing tests", on top of `u5`'s edits to the same files. One falls away: `web/e2e/board-packet.spec.ts:177`. In `web/src/pages/BoardReports.test.tsx` this piece's words at `:1277-1279` stand after `u5`'s. In `web/e2e/zz-look.spec.ts` the count of the head comment is the joined one. No other line of this piece's edits moved.

**This piece's own tests on the joined page.** None had to change. The tests this piece adds to `BoardPackets.test.tsx` answer `drafts_to_decide` as empty, through `list`, the helper `u5` gave that field. Each still holds the list as the last element under the page's `section`, after the table "Board packets", which now has `u5`'s rows; the headings of level 2 are still the list's alone before the button is pressed; and the packet the list names is still the packet of the month's first row.

### After the join

- **One permission check refused one command.** The first attempt to make the edits to the two tests of `u5` was one shell command that rewrote the test file in place; this session's automated permission check refused it, with the words "Destructive or Unwanted Actions", before it ran. Nothing was changed by it and no other way was tried. The founder's session was told, gave its word on what the join may change, and the edits were then made with the file tools, one at a time, which the check let through.
- **By hand, before the gates**, on the joined tree: Biome and `tsc` clean; Vitest 775 tests in 45 files, which is `u5`'s 738 in 41 and this piece's 37 in 4. Against the world the last gate had left, the six tests of `zz-monthly-list.spec.ts` passed, and so did this piece's test of photographs and `u5`'s test of the five pages at 390 by 844. Four tests of `u5` failed there on what a finished gate leaves behind, the close desk's month of `assoc-003`: the Audit log holds twelve matchings where the gate's world holds eight, Work has one caption more, and 43 items wait where 27 do. They are not this join's: the gate runs those files before the close desk's month is prepared.
- **The list's seventeen deliberate breaks were made again on the joined tree**: see "Deliberate breaks".
- **The gates from a clean state on the joined tree**: all seven steps with exit 0, at the first run, on `8328c4f`: see "The gates".
- **A packet, once more**: see "The packet, before and after".
- **The photographs, once more**: see "The photographs".

### The merge of `main`, after the gates

Once `u5` was merged into `main` and recorded there, the founder's session asked for one merge more, after the gates on the joined tree and before the hand-back: `git merge main`, at `9032e61`. **The merge commit is `8614b5a`**, of `8328c4f`, the commit the gates ran on, and `9032e61`.

It brought four files and nothing else, with no conflict: `CLAUDE.md`, `docs/specs/d1-look-of-the-screens.md`, `docs/specs/u5-rows-that-name-the-thing.md` and `docs/progress/u5-rows-that-name-the-thing.md`. It was made with `--no-commit` first, so that what it brought could be read before it was committed: no file of code and no test was among them. `main` holds `u5`'s branch as this branch had merged it, at `edfb38a`, and beyond it those files of record alone.

**No gate was run for it, as the founder's session said.** The tree the gates ran on, `8328c4f`, and the head differ in those four files of record and in this progress file, and in nothing else: `git diff --stat 8328c4f` on the head names those five. The two commits between them are `8614b5a`, the merge, and the commit after it, which writes this file.

`CLAUDE.md` was read as it then is: the sentence on rows that name the thing in the paragraph of the specs, look rule 4 with the shell's two readings, look rules 5 and 13, work rules 2 to 10, and the row of `make check` with thirteen files named `zz-…` and fifty-nine photographs. The text proposed for it below is fitted to that file: fourteen files and sixty-five photographs with this piece.

## Proposed text for `CLAUDE.md`

`CLAUDE.md` is the founder's and the build did not change it. This is text for the commit that records the merge, fitted to the file as this branch holds it since `main` was merged at `9032e61` (`8614b5a`), where rows that name the thing (`u5`) is recorded: fifteen look rules, ten work rules, thirteen files named `zz-…` and fifty-nine photographs of `zz-look.spec.ts`, sixty-one with the close desk's two. The file was read there, and each place named below stands in it as it is quoted. With this piece it is fourteen files and sixty-five photographs, sixty-seven with the close desk's two. Each "for … read …" below is against that file. No rule `u5` rewords is reworded here: `u5` changes look rules 4, 5 and 13, work rules 2, 3, 4, 6, 7 and 9, adds a tenth work rule and a sentence to vendor page rule 2, and this piece changes none of those.

- **In the paragraph that begins "The current specs are"**, after the sentence on rows that name the thing: "The board's monthly list is `docs/specs/b1-the-boards-monthly-list.md`: a check register and a general ledger for a month as two more tabs of the Statements page, "Download CSV" on seven tables, each file made in the page from what the page holds, and on the Board packets page what boards commonly review each month, where each thing is in the product and whether the month's latest packet holds it."

- **Bills page rule 6**: for "for the trial balance and for an account's entries alike" read "for the trial balance, for an account's entries, for the check register and for the general ledger alike".

- **Bills page rule 7**: for "The readings of these two pages read" read "The readings of these two pages, the check register and the general ledger read".

- **Money page rule 8** gains: "The row of the button "Download CSV", `table-tools`, stands on the Trial balance as well and is a class of the staff pages, as `filters` is: it is not in that list, and its two rules begin with no page's class. A rule for one of the two reports alone names the report by the class its view has, after `.statements-page`."

- **Money page rule 9**: for "The four statements are links with addresses" read "The four statements, the check register and the general ledger are six links with addresses". And it gains: "A balance of the general ledger is written by `tableCents` with "Dr" or "Cr" after it, as the Trial balance writes an opening balance, and every figure of the two reports is the server's."

- **Look rule 7**: for "the page's title, the tabs of the statements and the row of the month are not printed" read "the page's title, the tabs of the statements, the row of the month and the row of the button "Download CSV" are not printed, and the Trial balance prints no such row either".

- **Packet rule 2** gains: "The list of what boards commonly review reads a packet's content and changes nothing of it."

- **A new section after "Money page rules":**

  ```
  ## Monthly list rules

  1. The check register is every credit of a fund's cash account (`CASH_ROLES`) in a month, whatever posted it. It names no kind of entry and sets no debit off. Its total for an account is that account's Credits on the trial balance, and a test holds it.
  2. The general ledger is one statement, which holds the trial balance's statement whole, by its name and not by a copy. Its figures are the trial balance's and its lines an account's entries, and a test holds both. Its lines are joined to their accounts by the association and the code, never by the code alone. Whoever changes `_TRIAL_BALANCE_SQL`, `build_trial_balance` or `AccountEntryOut` changes the general ledger with it.
  3. Each of the two readings holds at most `MAX_REPORT_LINES` lines, and the limit is the statement's: it looks at no more than one line past the limit and returns no line past it. The answer then says so, and the page shows no table and offers no file.
  4. A file is written by `web/src/csv.ts` and handed over by `web/src/download.ts`, and by nothing else. An amount goes in as cents and a day as stored. A table's rows for a file are made in `web/src/pages/reportCsv.ts` from the answer the page holds. No endpoint makes a file. A file is data: an amount is a plain number, a zero is `0.00`, a negative has a minus sign, and a field is empty only where the table has no figure for that row at all.
  5. The list of what boards commonly review states what the product holds. What a packet holds is read from its content by `web/src/pages/packetHolds.ts`, one rule for each `content_version`; whoever adds a content version adds its rule there, and the page says nothing of a version it has no rule for. The list cites no statute, states no duty and gives no advice, and says that it is not a statement of what any law or any association's documents ask for.
  6. The list stands last on the Board packets page, under the table of the packets: from the top the page holds its title, its line of links, a line for each drafted report that waits, the button or the form, the table with a row for every closed month, and the list. The browser tests find the packet form's field by the label "Month", which answers to every name that holds the word. Nothing on that page but that field is named with it.
  7. The list reads two things more than the page: the bank accounts, and the latest packet of the month it shows. A test that draws the Board packets page with a closed month answers both (`listRoutes` of `web/src/pages/BoardPackets.test.tsx`), or the list says that it could not load; and a test that holds what that page asks holds the page's two readings and then the list's reads.
  8. No two files of a folder of the screens differ only in the case of their names: the development stack reads the tree through a disk that takes such names for one, and an import of the one is then given the other.
  ```

  In rule 2, `build_trial_balance` is this build's word more than the spec's text: the reading makes its figures with that function (decision log `0064`, item 9). Rule 8 is what the rename of `boardList.ts` taught; the founder may think it belongs with the look rules or with "How work is split".

- **In the row of `make check`**, as it now stands:
  - for "Last, thirteen files named `zz-…`, which issue no command:" read "Last, fourteen files named `zz-…`, which issue no command:";
  - for "photograph fifty-nine screens into `var/look/`" read "photograph sixty-five screens into `var/look/`";
  - before "and read the board of every association", after the sentence on the vendors' records that stands there, add "read the check register and the general ledger of February 2025 against the world's files and the trial balance, take two tables away as files and hold their bytes, and read the list of what boards commonly review against the month's latest packet,".

- **The row of `make test`** may gain nothing: the two new server files hold tests that are rolled back, none is marked `serial`, and they pass side by side.

- No word more is needed for look rule 4 as it now stands, with the shell's two readings, since the shell asks nothing more for this piece; for look rule 8, since the look's test still holds seven pages; for work rule 2, since no command is added and so no rule in `server/audit/things.py`; and for the row `make check-prod` and hosting rule 4, since the demo's 61 steps are as they are.

## Deviations

From the spec:

- **The rule of what a packet holds is `web/src/pages/packetHolds.ts`, with its test `packetHolds.test.ts`, where the spec names `boardList.ts` and `boardList.test.ts`.** The founder's session decided the rename when the build was handed back, since the spec's two names differ by their case alone (`8938187`). Until then `BoardList.tsx` was taken with `import.meta.glob`, on which the first gates ran; it is now a plain import. "A name the disk takes for another".
- **The join with `u5` changed lines of two of `u5`'s tests and of its photograph `59`**, each told to the founder's session first and allowed by it: "The join with `u5`".
- **One rule of the style sheet names each report by its view's class**, `.statements-page .statement-check-register` and `.statements-page .statement-general-ledger`, so that a day stays on one line (decision log `0064`, item 27). The spec says the two reports "need no class of their own": none was added, `MONEY_CLASSES` gains no name, and each selector begins with `.statements-page`; but a class the page already gave a view is named by a rule for the first time. `statement-check-register` is no class of the four held groups: a class is named there exactly, and `.statement` is not `.statement-check-register`.
- **The address of a file is given up a minute after the press**, where the spec says "and then gives the address up" (item 17).
- **Eleven server tests, where the spec expected about eighteen**, and 37 new Vitest tests where it expected about sixty (item 12). Each criterion is shown by the test it names.
- **`BoardReports.test.tsx` has three lines after `:1294`** that rule 4 names in words and not by a line: "Where the code differed", point 3.
- **`67-board-list-small` is taken with the list brought to the top of the window** (item 30), where the spec says "the window at 390 by 844".
- **Break 18 was made as an answer of nothing in place of 404** (item 38): no code of a reading can leave the database's fence.
- **Breaks 26 and 54 were each made twice**, once for each of their two halves, so the spec's 63 breaks are 65 runs (item 39). **The breaks were made before the rename and the join**; of them the list's seventeen were made again on the joined tree, with the screens' tests alone.
- **Two breaks, 47 and 53, were caught at first only by tests that stood before this piece.** The tests of B1-16 were made stronger and the breaks made again (`b05ad59`): "Deliberate breaks".

From the brief:

- **One command was refused by this session's automated permission check**, the first attempt to edit the two tests of `u5`, with the words "Destructive or Unwanted Actions". It changed nothing. No other way was tried until the founder's session had given its word; the edits were then made with the file tools. "The join with `u5`".
- **The first hand-back was made before the rename and the join**, which the founder's session then asked for; the build went on after it.
- **`python3` was started once on the laptop**, with an empty script, by a slip in a shell line that then changed a draft under `var/` with `perl`. It ran nothing of the project and read no file of it. Rule 2 says that nothing of the project runs on the host, and nothing did; it is said here because the brief asks for every deviation, however small.
- **The development database of this worktree was given the books of `assoc-036` for January 2025**, by `replay_events` and `reconcile_month`, for the measurement the spec asks for (rule 11). It is this worktree's own project, and the gates begin with a reset of it.
- **The commits are larger than "small"** in two places: the list (`0c3b2f0`) and the two reports with the files and the button (`be54533`) each landed whole with their tests, so that each commit passes.
- **One browser test of `main` failed when it was run by hand against the world a finished gate leaves**, `zz-waits-first.spec.ts:61`, which reads Today's kinds of work: after a whole gate `assoc-003` has books and a closed month, so Today holds more. It is no finding: the gate runs that file before the close desk's month is prepared, and it passed there before and after.
- **The head was not gated.** The gates ran on `8328c4f`, the joined tree. After them `main` was merged at `9032e61` (`8614b5a`), as the founder's session asked, and this file was written: the head differs from the gated tree in four files of record and this file, and no gate was run for them, as the founder's session said.

## Not verified

- **Any browser but Chromium.** That a press saves a file was seen in Chromium, in the `e2e` service, and nowhere else. The address is given up a minute after the press for the sake of a browser that reads it late; no such browser was tried.
- **A sheet.** No file was opened in a spreadsheet. What a sheet makes of an apostrophe before a text, of a code or a check's number that it may read as a number, and of a file with no mark before its header is the spec's known limit, not something the build saw.
- **Paper itself.** Print was read in what Chromium computes under print media, and in two PDFs Chromium printed, which were looked at. No page was printed on a printer.
- **A month past the real limit.** No month of 10,000 lines was built. The limit was tried at 5, with months of five, six and a thousand lines.
- **How the two readings do under load, or on the host.** One read of each was timed on this laptop, five times. The hosted demo was not touched, and holds other months.
- **`u5` itself.** The join was made and the gates passed on the joined tree, but `u5`'s own work was not reviewed: its spec was read only where this spec speaks of it, and its code only where the two pieces meet, the Board packets page, its tests and the photographs' file. `u5`'s test in `BoardReports.test.tsx` that draws the packets page with a list that cannot load was left as it is.
- **The breaks on the joined tree, but for the list's.** The 63 breaks were made before the rename and the join. The list's seventeen were made again after them, with the screens' tests alone; the server's and the files' were not, since the join changes none of the code or the tests they touch, and no browser's half was made again.
- **Every pair of text and ground of the new parts by a test.** The piece adds no value and no pair: the list's words are `--muted` and `--text` on `--page` and on `--surface`, and the button is the button every page has, which the contrast test holds already. The photographs were looked at.
- **That `main`'s other browser files still pass was seen in the gate alone**, once; `board-packet.spec.ts`, which issues commands, was not run by hand.
- **The head itself, by a gate.** The gates passed on `8328c4f`. The head holds, beyond it, `CLAUDE.md`, the look spec, `u5`'s spec and `u5`'s progress file as `main` has them, and this file. No code and no test differs between the two, which `git diff --stat 8328c4f` shows, and no gate was run on the head.
- **The look spec's amendments for this piece.** `docs/specs/d1-look-of-the-screens.md` came with the merge of `main` as the founder's session recorded `u5` in it. It names this piece nowhere, so its seven amendments are still to be made, by the founder's session; the spec itself also still names `boardList.ts`.

## Merged

Merged into `main` on 2026-11-29 as the merge of `94fbbca`, by the founder's session, on the user's word that each new piece is merged as it passes the founder's session's checks. `94fbbca` holds `main` at `9032e61`, with rows that name the thing, on top of which this piece was joined: the merge adds nothing to it.

**Settled by the founder's session, of what the build left to decide:** the rule of what a packet holds is `web/src/pages/packetHolds.ts`, since the spec's `boardList.ts` and `BoardList.tsx` differed by their case alone, and the spec now names it so; the two tests of rows that name the thing that hold what the Board packets page asks hold the page's two readings and then the list's reads, and photograph `59` answers the list's reads; the one style rule that names the two reports by their view's class stands; a file's address is given up a minute after the press; the three lines after `BoardReports.test.tsx:1294` stand.

**The founder's session's own checks, on `94fbbca`:**

- Twenty-four breaks, one at a time, each restored, all caught. Ten through the server's tests of the two readings: the register listing the money that came in; a payment of the register below zero; the register latest day first; a register past the limit saying it is whole; each cash account listing every payment; an account's total as its largest payment; an account's lines latest day first; a ledger line's debit as its credit; every account holding every line of the month; the general ledger holding no line. Fourteen through the screens' tests: a text that begins with a minus left as a formula; a quote inside a field not doubled; a negative amount losing its sign in a file; a line of a file ending with a line feed alone; five cents written with no whole part; the trial balance's opening sides swapped in its file; a figure the table does not have written as a zero in the file; a packet said to hold the check register whole; a packet with no budget said to hold one; a packet of a later version read by the first one's rule; the list's heading holding the word "month"; what a packet does not hold reading "Missing"; the general ledger with no tab; a payment drawn in parentheses.
- The gate from a clean state, with `ANTHROPIC_API_KEY` exported empty: `make check` exit 0 in 1,368 seconds. `server tests: 2326 collected, 2297 passed side by side, 29 passed one after another`; 775 Vitest in 45 files; 76 Playwright and then 1 for the close desk; 67 photographs; the tree unchanged after it.
- `make check-prod`: exit 0 in 197 seconds on the branch, and again on `main` after the merge, before the push.
- The diff was read against the spec's closed lists: on the server one file is changed, `server/ledger/api.py`, with the two new test files; nothing is changed under a `migrations/` folder, `server/actions/`, `server/tenancy/`, `db/`, `server/ledger/commands/`, `server/packets/`, `server/agents/`, `server/work/` or `scripts/`, nor a model, the `Makefile`, a package file, `statementTables.tsx`, a packet's own page, a spec or `CLAUDE.md`. No test is skipped and none is taken out.
- The photographs `62` and `65` were looked at. The check register of February 2025 lists the operating account's 39 payments, a transfer to the reserve and the bank's fee among them, to 81,346.41 under a single and a double rule, and the reserve account's one payment of 5,092.41, under six tabs and the button "Download CSV". The Board packets page ends with "What boards commonly review": two sentences that say what the list is and that it is no statement of what any law or any association's documents ask for, the month, "Latest packet: February 2025, version 3", and eight rows, five "In the packet", the check register "In part" with what the packet lists, and the bank's statements and the general ledger "Not in the packet". The build found a packet on paper byte for byte as before.

**Recorded with this merge:** `CLAUDE.md` takes the proposed text: the spec, Bills page rules 6 and 7, money page rules 8 and 9, look rule 7, packet rule 2, a section "Monthly list rules" of eight, and the fourteenth `zz-` file with sixty-five photographs in the row of `make check`. The look spec takes the seven amendments of this piece's spec, and the spec the name `packetHolds.ts`.

**What stays open:** on paper the reserve account's "Total" falls alone on the register's last page and an account's heading is not repeated after a page break, and February's general ledger is 132 pages; a month of 10,000 lines was held at a limit of five and not made; no file was opened in a spreadsheet; and the list's rule knows packets of content version 1 alone.
