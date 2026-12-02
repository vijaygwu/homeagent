# Progress: where the assessments go, for an owner (`m3-4`)

Spec: `docs/specs/m3-4-where-the-assessments-go.md`. Branch `m3-4-where-the-assessments-go`, cut from `main` at `8b5f84a`, in the worktree `homeagent-m3-4`, with its own Compose project (`homeagent-m3-4`). The builder's choices are in `docs/decision-logs/0074-m3-4-choices.md`.

## Where it stands

Built, with every acceptance criterion shown by a test. One stop was met and lifted by the founder's session the same day; no stop is open. The gates' results are under "The gates".

Committed in the job's order: `dues.py` and the reading with its tests and the two generated files (`899fe33`); the seed, the demo's step and the tests of the demo brought to 72 steps (`958d6a3`); the production check's reading and the hosting sentence (`52a3ed5`); the page, its route, the header both pages draw, the two texts, the link on the owner's home and the page's tests (`9c1c9fa`); and the browser files, the photograph's name and the two tests that hold the browser files' photographs to their numbers (`9360813`).

What the founder may want to weigh before the merge, each said where it belongs below: the comments and docstrings of the demo's tests that now say what is no longer so, which the builder left since they are words and no counts ("Left as they are, and what they now say"); a count of one, which reads "1 assessment of $347.00 each" as the spec's words have it; at 390 wide the first three tables of the photographed page end flush after the second column of figures, with nothing to show that two more stand to the right ("The look"); and the row of the years, which has no rule for paper ("What the spec did not say").

## Stops, first

1. **The photograph `109` could not be named in `web/e2e/zz-look.spec.ts` without making two assertions of two existing tests looser, in files the spec's table does not name. Lifted by the founder's session the same day: "Decided by the founder's session on 2026-12-01", below.** Met on 2026-12-01 while the browser files were being planned, and sent to the founder's session at once, since it held up a gate.

   The spec, item 1 of "For the builder, before anything else": "`main` holds 108 photographs. The page's is `109`, written by `web/e2e/zz-look.spec.ts`, which then writes a hundred; the owners' emails' own browser file still writes `106` to `108`, after it." And criterion 12: "the photograph is written".

   The code, in two tests of the screens that read the browser files as text, as `main` has them:

   - `web/src/inspectionFiles.test.ts`, "the browser file of the readings names its four photographs, numbered after the look's last": `expect(Math.max(...numbers)).toBe(101);`, of the numbers `zz-look.spec.ts` lists; and no file of `e2e`, `e2e-close` or `e2e-inbox` matches `/"1(0[2-9]|[1-9]\d)-/`: none names a photograph numbered 102 or above.
   - `web/src/ownerEmailFiles.test.ts`, "the browser file of the owners' emails names its three photographs, numbered after the Inspection agent's last": no file of `e2e`, `e2e-close`, `e2e-inspections` or `e2e-inbox` matches `/"1(0[6-9]|[1-9]\d)-/`: none names a photograph numbered 106 or above.

   Every number from 01 to 108 is taken: `zz-look.spec.ts` holds 01 to 27 and 30 to 101, the close desk's file 28 and 29, the Inspection agent's 102 to 105 and the owners' emails' 106 to 108. So no number passed both tests, and with `"109-…"` in the look's list both failed, and `make check` with them. Neither is a count or an exact list: each is a pattern, and letting the one name through makes its assertion looser by that name, which the job's rule 5 makes a stop. The builder changed neither file until the decision came.

Smaller, and none holds up a gate: the words of the demo's tests that the builder did not bring, since they are no counts, are listed under "Left as they are, and what they now say".

## Decided by the founder's session on 2026-12-01

The builder sent the stop above with three choices. The founder's session answered while the build went on. The decision is as it was sent; what the builder then did stands under it.

> Decision of the founder's session on your stop about photograph `109`: your choice 1, in the exact form below. I read both tests on `main` and what you say of them is so.
>
> The photograph stands as the spec has it: `109`, written by `web/e2e/zz-look.spec.ts`. The two tests were written to hold that no other browser file names a photograph of a piece's own; "or above" was a wider net than that rule needs, and it stays for every file but the look's, which now holds one name after them.
>
> 1. In each of the two test files, `web/src/inspectionFiles.test.ts` and `web/src/ownerEmailFiles.test.ts`, add one constant that writes out, by name, the photographs `web/e2e/zz-look.spec.ts` gained after that piece's own: a list of exactly one name, your `"109-…"` name. A comment beside each says that the other file holds the same list and that a later piece that adds a photograph to the look's file adds its name to both.
> 2. In each test, assert that every name of that list stands in `e2e/zz-look.spec.ts` exactly once, so the list cannot go stale.
> 3. In `inspectionFiles.test.ts`: the look's numbers are read as they are; the numbers of the names in the list are set apart before the greatest is held, and `expect(Math.max(...)).toBe(101)` stays as it is for the rest. `expect(numbers.length).toBeGreaterThan(90)` stays.
> 4. In both tests the pattern stays as it is, to the character, for every file of every folder it reads. For `e2e/zz-look.spec.ts` alone it is held against the file's text with exactly the names of the list taken out, each with its quotation marks. Nothing else is taken out, so `102` to `108` in the look's file, or `110`, still fails, and any such number in any other file still fails.
> 5. Bring the `fails_when` comment of each of the two tests to what it now holds, and nothing else of either file changes. No assertion is removed.
> 6. Write this decision in the progress file under a heading "Decided by the founder's session on 2026-12-01", as sent, with what you did under it, and list each edit in the table of edits that go beyond a count or a list, by file and line. The two files are now files this piece may change, for these edits only.
> 7. One deliberate break for each of the two tests, in a copy: a second name numbered `110` in the look's file, and the name `109-…` put into a file of another folder. Each must fail the test; record both.
>
> Go on as you were. Run the gates with the photograph in.

What the builder did:

1. **The constant.** Each of the two files holds `const LOOK_GAINED_SINCE = ["109-owner-assessments"];`, under a comment that says the other file holds the same list and that a later piece that adds a photograph to the look's file adds its name to both.
2. **Exactly once.** Each test reads `e2e/zz-look.spec.ts` and holds, for every name of the list, that the name with its quotation marks stands in the file's text exactly once. So that it does, the look's file writes the name once, as a line of its list `NAMES`, and the test that takes the photograph hands `photographWhole` the list's last name, `OWNER_ASSESSMENTS = NAMES[NAMES.length - 1]`; the file's own last test, which holds what a run took to the list in its order, fails if a later name is ever put after it.
3. **The greatest.** In `inspectionFiles.test.ts` the look's numbers are read by the line that read them, `expect(numbers.length).toBeGreaterThan(90)` is as it was, the numbers of the list's names are taken out of them into `rest`, and `expect(Math.max(...rest)).toBe(101)` holds the rest.
4. **The pattern.** In both tests the pattern is as it was, to the character, and is held against every file of every folder it read. For `e2e/zz-look.spec.ts` alone the text it is held against is the file's with each name of the list, in its quotation marks, taken out by `replaceAll`, and nothing else.
5. **The comments.** The `fails_when` line of each of the two tests says what it now holds. Nothing else of either file changed, and no assertion was removed.
6. **The table.** Each edit is in "Edits that go beyond a count or a list", by file and line.
7. **The two breaks**, each in the builder's copy under `var/copy-m/`, one at a time, each put back by a fresh copy of the tree:
   - A second name, `"110-second-name",`, added to the look's list after the page's. Both tests failed: `inspectionFiles.test.ts` with "expected 110 to be 101", and `ownerEmailFiles.test.ts` with "e2e/zz-look.spec.ts: expected '…' not to match /"1(0[6-9]|[1-9]\d)-/".
   - The name put into a file of another folder, as `const BREAK = "109-owner-assessments";` in `web/e2e-close/close-desk.spec.ts`. Both tests failed: `inspectionFiles.test.ts` with "close-desk.spec.ts: expected '…' not to match /"1(0[2-9]|[1-9]\d)-/", and `ownerEmailFiles.test.ts` with "e2e-close/close-desk.spec.ts: expected '…' not to match /"1(0[6-9]|[1-9]\d)-/".

   With the tree as it is both tests pass, 4 of 4 in the two files.

## The demo's counts, held to the code as it stands

The spec's first item asks that every count of the demo this piece moves be held to the code and written here.

- `DEMO_STEPS` held 71 steps on `main` and holds 72: the 72nd is `DemoStep("seed_second_budget")`, with the folder as its one argument, no report and no `--expect-replay`. `load_demo --steps 71` loads what the demo held before it.
- On a copy that does not hold it the step executes one command, `adopt_budget` as the system actor, and prints one line of its own; `load_demo` prints one line for the step. So a first whole load gains one audit entry more than it did, and its output one line more than the piece before's builder's lists held, not two: `load_demo` hands a step no output of its own in the lines a test reads.
- At the full scale, in the production image (the trial of `make check-prod`, below): the three loads gained 27,009, 28 and 0 audit entries, where `main`'s gain 27,008, 28 and 0. The step said "assoc-002 2026: adopt_budget ended executed" in the release and "assoc-002 2026: a budget of that year is there, so nothing was sent" in each later load.
- `main` holds 108 photographs; this branch 109: the hundred of `zz-look.spec.ts`, `109-owner-assessments` the last of them, the close desk's `28` and `29`, `102` to `105`, and `106` to `108`.
- `scripts/check_prod.sh` reads what it read, the 17 emails of owners among it, and the company's budgets beside them.
- The old name of the owners' emails' test stood in exactly six docstrings and the definition, as the spec says, and nowhere else in `server/`, `scripts/` or `web/`.

## Where the code was not what the spec said

1. **Two tests refuse a photograph numbered 102, or 106, or above in any other browser file.** "Stops, first", and the decision under it.
2. **The spec's table names `server/portal/tests/` for `OWNER_ENDPOINTS` "with its ids", and one more line of that file counts the endpoints**: the comment "the four owner endpoints answer 401" at line 668 of `server/portal/tests/test_signin.py` says five. It is in the table of counts.
3. **The help of `load_demo` said more than `--expect-replay` holds, once the step is in.** It said the flag exits 1 "unless the loader, the replays, the adoptions of the budgets, … executed no command". The spec gives the 72nd step no `--expect-replay`, so on a copy that holds the 71 a load under the flag adopts the budget and exits 0, and a test pins that. The help is the piece's to change: it now says "the adoptions of the budgets for 2025", and that the step of the second budget is not held by the flag.
4. **`tsc --noEmit` reads no browser file.** `web/tsconfig.json` includes `src` and `vite.config.ts` alone, so the gate's type check says nothing of `web/e2e/`. The part that wrote the browser files found it; nothing was changed for it. Biome reads them, and Playwright compiles them as it runs them.
5. **The database hands the groups of a home's charges back in an order that hides a part of the order the code left out.** The statement of `dues.py` puts its rows in no order, and PostgreSQL here groups by sorting on the group's own columns, the amount and the reserve part among them. With the reserve part taken out of the code's order the test of the groups' order still passed. The order now has a function of its own, `groups_in_order`, and a test hands it rows in every order: "Deliberate breaks", not caught at first.
6. **Seen outside the piece and not changed**: `scripts/check_board_report.sh`, line 14, calls its command "the last two steps of the demo"; they are the 54th and the 55th, and were not the last before this piece either.

Nothing else of the spec's "Current State" was found to be otherwise: the four endpoints, the budgets' two tables, the income statement's figures and its null budget, the chart's sixteen accounts, `owner_charge`, `adopt_world_budget`'s three endings and `formatCents` are as it says. The spec's "What the founder should see" was held to the full world's file by the world's own rule: of the sixteen lines of `assoc-002` the budget of 2026 is the same as 2025's on Interest income and Bank fees and above it on the other fourteen.

## What the spec did not say

1. **Paper.** The spec says nothing of the page on paper. The page has no rule in the block for paper, and its block's comment says so; the row of the years is a bordered box on the surface, as the statements' tabs are, which are not printed. The test of the style sheet holds that no rule of the page stands in the block for paper; if the row gains a rule there, that assertion moves with it.
2. **What a small window shows of a table of five columns.** The spec has each table "in a card that scrolls sideways", and so it is. See "The look".
3. **An address with an empty `first_month`.** `?first_month=` is sent as it is, answered 422 and shown as the text for a failure, as an address with a `first_month` that is no month is.
4. **A reading that sends a figure for a column it does not name.** The page's guard refuses it as it refuses a missing one: decision log `0074`, item 14.
5. **With no session, or a staff session, a `first_month` that is no month is 401 and not 422**: the session is asked before the parameter is read. The spec's 422 "also for an association not owned" is an owner's, and a test holds both.
6. **The mock's figures.** `web/e2e/zz-portal-mock.ts` gives the operating fund a second line of revenue, "Clubhouse rental", which the world's chart lacks, so that a table of what comes in has two lines and a total to add up; and its year 2025 is closed through March with three monthly charges, while its home's balance is as of 2025-02-28. Both are made up, and neither is on one page with the other.

## How the build was made

The builder wrote the production code in its own session: `server/portal/dues.py` and the endpoint with its schemas, the seed, the demo's step and the texts of `demo.py` and `load_demo.py`, the production check's reading, the hosting sentences, the page, the header, the two texts, the route, the link and the style sheet's rules. Four parts, each an agent of the builder's with a brief that carried the job's rules and no right to commit, wrote the tests: the server tests of the reading, on a copy of the test database of its own; the tests of the seed and the counts of the demo's thirteen test files with the rename, on a copy of its own; the page's tests, the look's list and the test of the style sheet; and the four browser files, against the development database, put back from a kept copy before each run of the file that changes rows. The builder read each part's report and its changes, ran its tests again and made every commit. It wrote itself: the case of an ownership that ended yesterday, which criterion 1 names and the part had shown with one that ended today; `groups_in_order` and its test; the edits of the founder's decision to the two tests of the browser files with their two breaks; and one rule of the style sheet after looking at the photograph, which gives the columns of figures one width in a year's four tables.

## Deviations from the job's rules

Each one, however small.

- **The reading list.** `CLAUDE.md` was read whole. The spec was read whole once, and a second time from "Proposed Change" to the end of the acceptance criteria, with its first forty-five lines and its table of files read once. Of `docs/specs/m3-1-owner-portal.md` the builder read from the top through "What the founder should see", and of `docs/progress/m3.md`, which is that piece's progress file, the first sixty lines; of `docs/specs/m1-8-budgets-statements.md` the sections on the tables, the command, the check and the world's budget; of `docs/specs/h2-demo-year-and-packet.md` the section on the steps and the new command; of `docs/specs/m4-2-1-owner-emails.md` "Settled at the merge"; and of `docs/progress/m4-2-1-owner-emails.md` its first eighty lines, lines 174 to 302 and "The gates". The code they describe was read instead: the portal's `api.py`, `ownership.py` and `balances.py`, the ledger's models and `statements.py`, `server/world/demo.py`, `load_demo.py`, `adopt_world_budget` and a seed of the sign-offs.
- **Files outside the worktree.** The builder opened none but the brief. The harness kept one long output of a shell command in a file of its own, outside the worktree; the builder did not open it, and read the two files it had printed again in parts. One part read the harness's file of its own background run.
- **`CLAUDE.md` was read a second time unasked**: the harness attached the copy under `var/copy-m/` when the builder opened a file there. The builder then kept no `CLAUDE.md` in its copy, and told the last part to open no file of a copy.
- **`make check-prod` was run once before the gates, as a trial, while parts were running**, and failed at the script's last check: "Whole runs before the gates". Its `-prod` stack was left up and the builder removed it with the command the script's own comment gives, `docker compose -p homeagent-m3-4-prod -f docker-compose.prod.yml --profile release --profile e2e down -v`.
- **A copy of the development database, `homeagent_snap`, was kept while the browser files were written**, in this project's own database server, so that the file that gives two owners a login could be run more than once from what the gate leaves before its first browser run. The development database was loaded outside the gate for it, by `make world`, `make load-world` and the gate's scripts from `check_month_close.sh` to `check_inspections.sh`, run by hand; it was dropped and made again from the copy before each run, with the server stopped, by a script of the builder's under `var/`. The builder dropped the copy before the gates.
- **The server's tests were run outside `make test` during the build**: each part on a copy of the test database of its own, `homeagent_test_gw5` and `gw6` of a `scripts/test_db.sh 8` run by hand, the builder on `gw4`; and once whole, side by side, by `scripts/test_server.sh 4` by hand after `scripts/test_db.sh 4`: "Whole runs before the gates".
- **The copies of the tree under `var/` were made with `rsync`.** Breaks were made in them with the file tools. Nothing of the tree was changed by a break.
- **Two pictures were taken for looking that no browser file takes**: the owner's home and the page at 390 by 844, by a scratch Playwright file of the builder's under `var/m3-4/pw/`, with the mock the browser files use, into `var/m3-4/shots/`. Neither is tracked or kept in `var/look/`.
- **The builder waited with `sleep` inside shell commands** while parts ran, a few minutes at a time.
- **One file of a copy was written by a shell redirect**: `git show HEAD:web/src/styles.css > var/copy-m/web/src/styles.css`, to count the linter's warnings on `main`'s style sheet in the builder's copy. No file of the tree was written by a shell command.
- **The parts' slips.** The part of the browser files printed five lines of `docker-compose.yml` with `grep`, variable names and no value, ran two existing tests that draw the mock, which left `var/look/14-owner-home.png`, ran one read-only `node -e` in the `e2e` service to look at the world's files, and wrote the mock whole with the file tool. The part of the reading's tests ran `homeagent/tests/test_gate.py` once beside the portal's folder, made one break twice, and made two breaks by `OR true` in a statement where the brief said to drop the condition. The part of the demo's tests ran its thirteen files in one pytest process and not one file at a time, and once named one test of the gate's own file by its id, which then failed at its own first line, having no neighbour collected; run with its file whole it passed. The part of the page's tests read the harness's file of its own run, ran `PortalApp.test.tsx` in its copy, and made two breaks more than its brief named. Each left its copy under `var/` in place, with no break in it.
- **The trailer of the commits** is the job's and the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`. The harness suggested a trailer that names a model; the job's line was followed. No git configuration was changed, nothing was pushed, and nothing was merged.
- **One rule of `web/src/styles.css` is the owner's home's and not the page's**, `.portal-unit > .portal-where`, where the spec's table says "the page's rules" of that file: decision log `0074`, item 13.
- No other checkout was read or run in, and nothing under `docs/research/` was opened.

## Edits to existing tests

No existing test was skipped or deleted, no assertion was taken out, and no check was silenced. The builder read every line the parts removed or replaced in an existing test, in the diff, before it was committed. Lines are as the files have them at the head. The first table holds counts and exact lists that moved only because of what this piece adds. The second holds every edit that goes beyond a count or a list. The third holds the rename the spec's first item decides.

### 1. A count or an exact list

Why, for every row of the demo's files: the demo has one step more, which executes one `adopt_budget` on a copy that lacks it and adds one line to what `load_demo` prints.

| File | Lines | Was, and is |
|---|---|---|
| `server/portal/tests/test_signin.py` | 57, 63, 668, 700 | `OWNER_ENDPOINTS` gains the reading; "four" is "five" in two comments; the ids of the test of the mark gain `association_id`, as the test of the two sessions has it. An endpoint of the portal |
| `server/world/tests/test_load_demo.py` | 65, 217-218, 947, 957, 977, 980, 1023, 1025, 1027, 1037, 1043, 1049, 1055-1056, 1093, 1130, 1164, 1217 | `STEPS = 71` is 72; `expected_steps` and the list of names gain the step; `len(lines[READING_STEPS:]) == 2` is 3; "of 71", "all 71" and "has 71 steps … from 1 to 71" are 72 in the lines `load_demo` prints; the values of `--steps` gain 72, the refused one is 73 where it was 72, and the steps a failure is tried at gain 72 |
| `server/world/tests/test_vendor_records_demo.py` | 50, 72-74, 146, 156, 242, 246, 261-262 | `ALL`; a constant `SECOND_BUDGET = 1`; "ten" is "eleven" and `== 10` is 11; the sum gains the constant; `said[-13:-1]` is `[-14:-1]`; `step {ALL} (load_owner_emails)` is `step 71`, and the list gains the 72nd step's line |
| `server/world/tests/test_inspections_demo.py` | 76, 122-125, 130, 271, 273, 298, 399, 402, 410-412, 432, 610, 612, 653 | `ALL`; the constant; the pattern's "of 71" is 72; "than 71" is 72; "three" is "four" and `== 3` is 4; `… == 410` is `… + SECOND_BUDGET == 411`; `said[-7:]` is `[-8:]`; the 71st step written out, the 72nd's line, "gained 410" is 411; the counter gains `adopt_budget`; "71 steps" is 72, three times |
| `server/world/tests/test_owner_emails_demo.py` | 87, 100-102, 223, 290, 326, 328, 330-332, 338, 527, 530-536, 625, 634 | `ALL`; the constant; "than 71" is 72; "than 49" is 50 in the docstring; `MATCHINGS + OWNER_EMAILS == 49` is `… + SECOND_BUDGET == 50`; `[-4:]` is `[-5:]`; the printed lines as above, "gained 49" is 50; three counters gain `adopt_budget`; `MATCHINGS + 20` and `MATCHINGS + 19 + 1` each gain the constant |
| `server/world/tests/test_demo_year_and_packet.py` | 78, 105-107, 319 | `ALL`; the constant; the sum |
| `server/world/tests/test_staff_names_demo.py` | 51, 70-72, 156, 161, 242-248, 251 | `ALL`; the constant; "seven" is "eight" and `== 7` is 8; the sum; `said[-10:-8]` is `[-11:-9]` |
| `server/agents/tests/test_return_by_demo.py` | 60, 95-98, 162, 187, 189, 272-279, 282, 285 | `ALL`; the constant; "than 71" is 72; "nine" is "ten" and `== 9` is 10; the sum, twice; `said[-11]` is `[-12]` |
| `server/agents/tests/test_lender_demo.py` | 70, 108-111, 388, 399, 402, 420-421 | `ALL`; the constant; the sum; `[-20]` is `[-21]` and `[-19:-1]` is `[-20:-1]`; `step {ALL} (load_owner_emails)` is `step {PLACE + 18}`, and the list gains the 72nd step |
| `server/agents/tests/test_photograph_readings_demo.py` | 83, 112-115, 554, 579, 627, 672-674, 680-682, 686-691, 781-786 | `ALL`; the constant; "than 71" is 72; the list after the 68 gains the step; "than 167" is 168 in the docstring; `… == 167` is `… + SECOND_BUDGET == 168` and `gained(ran) == 167` is 168; `[-4:]` is `[-5:]`; the printed lines, 167 is 168; two counters gain `adopt_budget` |
| `server/agents/tests/test_report_demo.py` | 60, 87-90, 302, 313, 323, 339-340, 498 | `ALL`; the constant; the sum, twice; `[-19:-17]` is `[-20:-18]` and `[-17:-1]` is `[-18:-1]`; the 71st step written out, and the list gains the 72nd |
| `server/agents/tests/test_runs_demo.py` | 50 | `ALL` |
| `server/agents/tests/test_close_demo.py` | 69, 98-101, 232, 236, 242, 257-258 | `ALL`; the constant; the sum; `[-17:-13]` is `[-18:-14]` and `[-13:-1]` is `[-14:-1]`; the printed lines as above |
| `server/signoffs/tests/test_demo.py` | 63, 102-104, 300, 303, 328, 333, 417-419, 422, 428-429, 574-576, 602-604, 638-640 | `ALL`; the constant; "than 71" is 72; "five" is "six", twice, and `== 5` is 6; the sum, five times; `said[-8:-6]` is `[-9:-7]` |
| `web/src/look.test.tsx` | 1055, 1072, 1081, 1087 | the exact list of the owner's home's words gains "Where the assessments go" after each home's association's name, four times. The home's one link |

### 2. Edits that go beyond a count or a list

| File | Lines | What | Why nothing is lost |
|---|---|---|---|
| `web/src/inspectionFiles.test.ts` | 70-74, 170, 189-216 | by the founder's decision: the constant `LOOK_GAINED_SINCE` with its comment; the `fails_when` line; the name held to stand in the look's file exactly once; the numbers of the list's names set apart before `toBe(101)`; the pattern held against the look's file with exactly those names taken out | the pattern is as it was, to the character, for every file; `102` to `108` and `110` in the look's file still fail, and any such number in any other file; two breaks show it |
| `web/src/ownerEmailFiles.test.ts` | 79-83, 186, 214-232 | by the founder's decision: the same constant and comment; the `fails_when` line; the name held to stand exactly once; the pattern held against the look's file with exactly those names taken out | the same; the same two breaks fail this test too |
| `server/world/tests/test_inspections_demo.py` | 606 | the test's name holds 72 where it held 71: `test_all_72_steps_under_expect_replay_execute_nothing_and_draw_no_picture` | the number is the count of the steps, in a name; the piece before moved it from 69, and nothing cites the name |
| the demo's thirteen test files but `test_load_demo.py` and `test_runs_demo.py` | the lines of the constant, in the first table | a constant `SECOND_BUDGET = 1` with its comment | what the sums and the counters gain, written out, as the files write `OWNER_EMAILS` |
| `web/e2e/portal.spec.ts` | the types `World` and `WorldEvent`, `inviteAndRead` and its two calls, the test's three lines of comment | the types gain the fields the budget's rule and the charges read; `inviteAndRead` gains one argument, what both owners must read of the page, and calls the new reading of the page after the home is read; the comment says what the test now holds | the test's title and every expectation it had are as they were; what it holds of the home is asked before and after the page |
| `web/e2e/zz-portal-mock.ts` | whole | the home's association's id and name are constants, of the values they had; `answerPortal` answers the new reading, and a status of its own for a year with no budget | every answer it gave is as it was, and a request the page was not expected to make is still answered 500 |
| `web/e2e/zz-look.spec.ts` | 22-26, 203-213 | the header's "ninety-nine screens" is "a hundred screens", with a sentence on `109`; the list `NAMES` gains the name, and a constant holds its last | the list's other names and their order are as they were |

### 3. By the spec's first item

| File | Line | Was | Is |
|---|---|---|---|
| `server/world/tests/test_owner_emails_demo.py` | 219 | `def test_the_two_steps_are_the_demos_last` | `def test_the_two_steps_are_the_demos_70th_and_71st` |
| `server/world/tests/test_owner_emails_demo.py` | 224-225 | "the two stand anywhere but last, as the 70th and the 71st" | "the two stand anywhere but as the 70th and the 71st" |
| `server/world/tests/test_owner_emails_demo.py` | 241, 263 | `lines[BEFORE:]`, `demo.DEMO_STEPS[BEFORE:]` | `[BEFORE : BEFORE + 2]`, both |
| `server/world/tests/test_vendor_records_demo.py` | 137 | the old name, cited | the new name |
| `server/world/tests/test_inspections_demo.py` | 283-285 | the old name, cited | the new name, on three lines where the longer name made the sentence wrap |
| `server/world/tests/test_staff_names_demo.py` | 146-148 | the old name, cited | the new name |
| `server/agents/tests/test_return_by_demo.py` | 177-179 | the old name, cited | the new name |
| `server/agents/tests/test_photograph_readings_demo.py` | 564 | the old name, cited | the new name |
| `server/signoffs/tests/test_demo.py` | 317-319 | the old name, cited | the new name |
| `scripts/check_owner_emails.sh` | 35 | "the last two steps of the demo" | "the 70th and 71st steps of the demo" |

### Left as they are, and what they now say

Words of the demo's tests that are no counts, which the builder did not bring: each says of the owners' emails' two steps that they are the list's last, or lists the later steps and stops at them, or breaks a load's total down without the adoption. No assertion rests on one. What each needs is the 72nd step named after the owners' emails' two, or "and the 1 of the second budget" after a breakdown.

- `server/world/tests/`: `test_load_demo.py` 121, 922, 1032, 1183; `test_vendor_records_demo.py` 46-47, 67, 136, 151, 223; `test_inspections_demo.py` 70-73, 346, 390; `test_owner_emails_demo.py` 84-85, 290, 321, 484, 493, and 240, "# The two after the 69, with nothing after them.", above the slice that now holds the two places alone; `test_demo_year_and_packet.py` 75-76, 301; `test_staff_names_demo.py` 47-48, 65, 230.
- `server/agents/tests/`: `test_return_by_demo.py` 57, 90, 266; `test_lender_demo.py` 66, 103, 369, 397; `test_photograph_readings_demo.py` 79-80, 555-556, 573-574, 627, 668; `test_report_demo.py` 57, 82, 284, 311, 482; `test_runs_demo.py` 48; `test_close_demo.py` 66, 93, 215.
- `server/signoffs/tests/test_demo.py` 60, 97, 409, 542.
- The most misleading two: `test_owner_emails_demo.py` 290 now says "other audit entries than 50, the 28 matchings and the 21 of the two steps", and `test_photograph_readings_demo.py` 627 "than 168, the 28 matchings, the 118 of the step" and what follows: the count is brought and the breakdown after it is one short, the adoption.

## The acceptance criteria, each with its test

Server tests are in `server/portal/tests/test_dues.py` unless another file is named; page tests in `web/src/portal/PortalDues.test.tsx`, named by the first words of their titles.

| Criterion | Test |
|---|---|
| 1 | `test_an_association_not_owned_is_one_404`: no home, an ownership that ended yesterday, one that ended today, another company's and an id that names nothing, each with no year, a year it has a budget of, one it has none of and a month that is no first month: one status, one body, one content type |
| 2 | `test_a_staff_session_is_refused_and_every_answer_is_marked_not_to_be_stored` (the 200, the 401 with no session and with an admin's and a read-only member's, both 404s, the 422 owned, not owned and with an id that is none, and the 500); `test_a_figure_too_large_is_not_sent` (a budget's figure, a year so far below zero and a charge's amount, each sent at the limit and refused one under it); `test_the_reading_writes_nothing`; `test_signin.py::test_sessions_do_not_cross` and `::test_every_portal_answer_is_marked_not_to_be_stored`, with five endpoints |
| 3 | `test_an_owner_reads_two_years_line_by_line`: the whole body written out |
| 4 | `test_the_budget_and_the_year_so_far_are_the_income_statements`; `test_world_balances.py::test_a_world_owner_reads_the_worlds_budget`, sixteen lines equal to `annual_budget_cents` and to twelve times `world_budget` |
| 5 | `test_one_budget_and_no_closed_month_leave_the_figures_null`; `test_no_budget_and_no_ledger_read_as_no_year`; `test_the_year_in_view_is_the_latest_that_has_begun`; `test_a_year_is_read_by_its_own_months_and_its_own_year_before`; `test_the_day_handed_in_is_counted_itself` |
| 6 | `test_an_account_budgeted_in_one_year_alone_changes_by_the_whole_amount` |
| 7 | `test_a_year_with_no_budget_is_its_own_404`; `test_the_year_in_view_is_the_latest_that_has_begun`; `test_a_fiscal_year_that_starts_in_july`; the page's "a fiscal year from July to June is named by its first and last month…" |
| 8 | `test_a_new_owner_reads_none_of_an_earlier_owners_charges`; `test_a_charge_due_tomorrow_is_in_no_group`; `test_a_charge_due_on_the_first_or_the_last_day_of_a_year_is_of_that_year`; `test_each_home_is_read_from_its_own_first_day_in_the_homes_own_order`; `test_the_groups_stand_by_earliest_due_date_then_amount_then_reserve_part`; `test_the_groups_are_put_in_order_whatever_order_their_rows_come_in`; the years oldest first in the test of criterion 3 |
| 9 | `test_the_statements_do_not_grow_with_the_accounts_the_charges_or_the_homes` |
| 10 | the page's twenty tests: a wait; a failed reading, for a 500, a 422 and no answer; the 404 of an association; the 404 of a year; no budget; one year with nothing closed; one year with a closed month; two years; the page in its order; every figure the reading's own; the homes; the three cases at the year's first and last day; a year from July to June; its one reading and nothing else; the header and Sign out; a 401; a visitor with no session; the link on the owner's home; a name that holds markup; and a reading that lacks a figure of a column it names. `web/src/look.test.tsx`, "the owner's home says what it said before the look", holds the home's words with the one link |
| 11 | `server/world/tests/test_second_budget_demo.py`: `test_the_seed_adopts_the_worlds_budget_and_run_again_executes_nothing`; `test_the_seed_sends_nothing_where_a_person_adopted_a_budget_of_that_year`; `test_an_adoption_between_the_look_and_the_call_is_no_failure_of_the_seed`; `test_any_other_ending_exits_1_with_one_line`; `test_the_step_is_the_demos_72nd_and_last`; `test_the_demo_gains_the_second_budget_once_and_leaves_a_visitors_budget` |
| 12 | `web/e2e/portal.spec.ts`, its one test; `web/e2e/zz-look.spec.ts`, "photographs where the assessments go, with a year before and a change", and its last test, which holds the photograph to the list; `web/e2e/zz-small-window.spec.ts`, "at 390 by 844 the page of where the assessments go fits the window"; `web/src/styles.test.ts`, "every rule of the page of where the assessments go begins with the page's class…"; and the gates |

## What must hold whatever else

| What | Held by |
|---|---|
| An owner reads the reading only for an association in which they own a home today, and the one 404 tells nothing of another association, its years among it | `test_an_association_not_owned_is_one_404`; in the browser, `portal.spec.ts` for an association the owner owns no home in, with and without a year named |
| A staff session opens no part of it, and an owner's session still opens no staff endpoint | `test_a_staff_session_is_refused_…`; `test_signin.py::test_sessions_do_not_cross` |
| What was billed to a home is shown from the owner's own first day, never an earlier owner's charges | `test_a_new_owner_reads_none_of_an_earlier_owners_charges`; `test_each_home_is_read_from_its_own_first_day_…` |
| Every answer of the reading is marked not to be stored | `test_a_staff_session_is_refused_and_every_answer_is_marked_not_to_be_stored`; `test_signin.py::test_every_portal_answer_is_marked_not_to_be_stored` |
| Every figure is a stored budget line, the income statement's own year-to-date figure, or a sum or a difference of those worked out by the server | `test_an_owner_reads_two_years_line_by_line`; `test_the_budget_and_the_year_so_far_are_the_income_statements`; on the page, "every figure is the reading's own: a total that is no sum and a change that is no difference are drawn as they were sent" |
| Nothing divided and nothing rounded | The spec names no test for it, and none was written: "Not verified" |
| No reading crosses companies | `test_an_association_not_owned_is_one_404`, for an association of a second company that has a budget of the year asked for; every statement of the reading runs inside the company's fence, and names no company itself |
| Nothing the server sends is set as HTML | the page's "a name that holds markup is shown as its text…" |

## Deliberate breaks

Each in a copy of the tree under `var/`, one at a time, the copy put back after each; never in the tree. Server lines are of `server/portal/tests/test_dues.py` and of `server/world/tests/test_second_budget_demo.py` as their parts ended; page lines of `web/src/portal/PortalDues.test.tsx`.

**The reading** (criteria 1 to 9), in `server/portal/api.py` and `server/portal/dues.py`:

| Break | Caught by |
|---|---|
| the ownership check replaced by a lookup of the association in the fence | `…not_owned_is_one_404`: 200 for "no home in it" |
| the year's 404 put before the ownership check | the same test: "No budget of that year" for an association not owned |
| `never_cache` taken off | `…marked_not_to_be_stored` |
| `auth=StaffSessionAuth()` | the same test, and eighteen more |
| the check of `MAX_SAFE_CENTS` taken out | `test_a_figure_too_large_is_not_sent` |
| a month dropped from a budget's sum; the two years swapped in the statement; the change the other way round; a total over all lines but one | `…two_years_line_by_line`, each, with other tests |
| `so_far` from the month's figure and not the year's | `…two_years_line_by_line`; `…are_the_income_statements` |
| `through` of any year; `through` closed or open | `…by_its_own_months…` and the July test; `…two_years_line_by_line` |
| the default year the latest of all; the earliest of all | `…latest_that_has_begun`, each |
| `previous` the year before in the list | `test_a_year_with_no_budget_is_its_own_404` |
| the condition on `owned_since` dropped; `>` for `>=` on the first day | `…earlier_owners_charges` |
| the condition on the database's date made always true | `test_a_charge_due_tomorrow_is_in_no_group` |
| the year's bounds made always true | `…by_its_own_months…` and the July test |
| the groups by amount first; by reserve part before amount | `…groups_stand…` |
| the homes by id; the years in descending order | `…homes_own_order`; `…two_years_line_by_line` |
| the charges read one home at a time; a statement more for each budgeted account | `…statements_do_not_grow…`, each |

**The seed and the step** (criterion 11), in `seed_second_budget.py` and `server/world/demo.py`: the look never asked (four tests; a second run says "(replayed)", a visitor's budget is refused, a load gains 29 where 28); `already_adopted` no longer forgiven (`…between_the_look_and_the_call…`, exit 1); every refusal forgiven (`…any_other_ending…`, exit 0 on `key_reuse_mismatch`); `YEAR` for `YEAR + 1` (five tests); `ASSOCIATION` for `YEAR_ASSOCIATION` (five); the look asks for a budget of any year (five); the step moved before the owners' emails' two (the list's test and the load's); the step handed `--expect-replay` (both); the step taken out (both). All nine caught at first.

**The page** (criteria 10 and 12), in `PortalDues.tsx`, `PortalApp.tsx`, `PortalHome.tsx` and `styles.css`: the two 404s swapped; a heading on the association's 404; the `nav` drawn with one year; `aria-current` on every link; Change without a year before; So far without a closed month; a change without its `+`; `formatCents` in the place of `amountText`; "assessments" for a count of one; the reserve clause kept for a reserve part of zero; `<` for `<=` at the year's first day; the comparison with the year's last month dropped; the year in words always the first month's year; `/api/portal/units` asked as well; the reading asked twice; the query sent without `first_month`; the page drawn with no owner; the home's link with the unit's id; `dangerouslySetInnerHTML` on the association's name; `holdsItsColumns` always true; and in the style sheet a rule of the page that begins with another class, a colour written as a number and as a word, and a rule moved into the block under 900px. Each caught by a test of the page or of the style sheet.

**The browser files**, each by one value changed in the test or the mock, since the page's own code is broken in the page's tests: one budget figure off by a cent (`portal.spec.ts`, "Operating fund, What it pays for: Pool"); one figure of So far off by a cent ("Reserve fund, What comes in: Interest income"); a billed group's count off by one; a column Change expected; and a total of the mock that is not the sum of its lines (`zz-look.spec.ts`, where the cells of each table's lines are added up in whole cents). All five caught.

**The two tests of the browser files' photographs**: the two breaks of the founder's decision, above.

### Not caught at first

- **The reserve part taken out of the groups' order**, in the builder's copy: `test_the_groups_stand_by_earliest_due_date_then_amount_then_reserve_part` passed, since the database handed the rows back by the group's own columns. The order was given a function of its own, `groups_in_order` of `server/portal/dues.py`, and `test_the_groups_are_put_in_order_whatever_order_their_rows_come_in` hands it five rows in each of their 120 orders. The break made again: that test failed, "At index 2 diff", and the older test passed as before.
- **Three breaks of the part's own in the reading**, each caught now. `first_month < today` in `year_in_view`: all passed; `test_the_day_handed_in_is_counted_itself` hands the reading's own function a day and fails. The year's last day left out of the charges: all passed; `test_a_charge_due_on_the_first_or_the_last_day_of_a_year_is_of_that_year` fails. The homes ordered by label without `COLLATE "C"`: all passed, since this database orders text by code point anyway; a new assertion on the words of the statement fails.
- **On the page, a visitor sent back to this page after sign-in by `signedIn` alone**: all passed, since the sign-in route's own redirect to the home runs after it. With that redirect broken too, the test of a visitor with no session caught it. Three assertions of the page's tests were moved earlier in their tests after it was seen which fired first; none was removed.

### Not broken, and why

- The filter on a charge's kind: the database allows `assessment` alone, so no test can write a charge of another kind.

## Statements the reading sends

Counted in `test_the_statements_do_not_grow_with_the_accounts_the_charges_or_the_homes`, with the numbers written out: **13** for a request while no month of the year in view is closed, and **14** with one. The reading's own are 8 and 9: two for the homes the person owns today, one for the person's homes of this association, one for the database's date, one for the years, one for the latest closed month, one for every line of both budgets, one for the charges of every home, and the income statement's one where a month is closed. The other five are the request's savepoint and its release, the session, the fence and the login. The numbers are the same for a budget of one account and of sixteen, for a home of two charges and of twelve, and for one home and two.

## The look

The builder looked at four pictures: `109-owner-assessments` and `14-owner-home` as the browser file wrote them at 1440 wide, with the mock, and the same two pages at 390 by 844, taken by a scratch file of its own.

- **`109` at 1440.** The heading, the association's name in the quiet colour under it, the link back, the two years in a row of their own with 2025 filled, four sentences, and under each fund's name two cards, **What comes in** and **What it pays for**, each with Account, Budget 2025, Budget 2024, Change and So far and a row of totals on the head's ground. A change reads `+7,488.00`, `-600.00` or `0.00`, and what the books hold below zero `-150.00`. As first photographed the columns of the four tables did not line up from table to table, each table taking its widths from its own figures; the builder gave each column of figures one share of a table's width, 17%, by one rule of the page, and photographed again: the figures now stand under one another down the page. The second sentence of what was billed reads "1 assessment of $120.00 each."
- **The owner's home at 1440.** The link stands close under the association's name and as far above the balance's card as the name stood; nothing else of the page moved.
- **The owner's home at 390.** The link under the name, one line; the balance's card and the activity's card under it, as before.
- **The page at 390.** The heading, the name, the link, the years and the sentences fit and wrap; each table scrolls inside its card, and the page does not move sideways. The first three tables end flush after Budget 2024, so that nothing shows that Change and So far stand to the right until a card is moved; the fourth shows a part of its third column of figures. The spec has the tables in cards that scroll sideways, and nothing was built for it.

## The gates

Run once, from a clean state, with `ANTHROPIC_API_KEY` exported empty and the tree committed, on `3c76cb3`, on 2026-12-01. Every step exited 0, at the first try.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 4 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 92 |
| `make up` | 0 | 19 |
| `make check` | 0 | 2,174 |
| `make check-prod` | 0 | 233 |
| `make down` | 0 | 4 |

What `make check` printed, beside what `main` has:

| | This branch | `main` |
|---|---|---|
| The server's tests | `server tests: 3587 collected, 3551 passed side by side, 36 passed one after another` | 3,558: 3,522 and 36 |
| Side by side, as pytest timed it | 1,335.05 seconds, in 4 workers; the 36 after them in 51.80; `test_server: 1405 seconds` | 1,277.57; 51.55; `test_server: 1347 seconds` |
| ruff, its format check and mypy | clean, 753 files | 748 |
| Biome | clean, 245 files | 241 |
| Vitest | 1,381 tests in 87 files, in 16.43 seconds | 1,360 in 86 |
| The browser tests | 109 passed, in 2.7 minutes | 107 |
| The close desk's own file | 1 passed | 1 |
| The Inspection agent's own file | 9 passed, in 13.9 seconds | 9 |
| The owners' emails' own file | 7 passed, in 8.3 seconds | 7 |
| The inbox's own file | 1 passed | 1 |
| Photographs in `var/look/` | 109: the hundred of `zz-look.spec.ts`, `109-owner-assessments` the last of them, the close desk's `28` and `29`, `102` to `105`, and `106` to `108` | 108 |

`main`'s counts of tests and of photographs are the job's own; its seconds and its counts of files are the ones the progress file of the piece before records for its last gate. `main` was not run here.

The 29 server tests more are this piece's 28 and one case more of a parametrized test, as the whole run before the gates had them; the two browser tests more are the look's and the small window's. No test failed in the gate and none was run twice. ruff did not fail on its cache after the clean. The gate's first step, `make types`, wrote both generated files as they are committed.

What `make check-prod` printed of this piece: the three loads each said "all 72 steps ran" and gained 27,009, 28 and 0 audit entries, where `main`'s gain 27,008, 28 and 0. The 72nd step said "assoc-002 2026: adopt_budget ended executed" in the release and "assoc-002 2026: a budget of that year is there, so nothing was sent" in each of the two later loads. The script's own reading held the four budgets with everything it held on `main`, the probe passed, and the smoke test passed its 2. The script removed its own stack.

After the gates `git status` named nothing, the head was `3c76cb3`, and no container of the project ran. The commit after it holds this section and the seconds below, and changes nothing else. The builder looked again at `14-owner-home` as the gate wrote it, which is as "The look" says; `109-owner-assessments` as the gate wrote it has the bytes' count of the one looked at before, 247,304.

### Seconds gained

On the founder's laptop, each figure once, so a difference of a minute is within what two runs of one tree differ by. `main`'s figures are the ones the progress file of the piece before records for its last gate; `main` was not run here.

| | `main` | This branch | Gained |
|---|---|---|---|
| `make check`, whole | 2,105 | 2,174 | 69 |
| `make test`, its server's part, by `test_server`'s own line | 1,347 | 1,405 | 58, for 29 tests more |
| The server's tests side by side, as pytest timed it | 1,277.57 | 1,335.05 | 57 |
| The tests one after another | 51.55 | 51.80 | none that one run shows |
| `make test`, Vitest, by its own line | 16.19 | 16.43 | under 1, for 21 tests more |
| The browser files, the gate's first run, by its own line | 2.6 minutes, 107 tests | 2.7 minutes, 109 tests | about 5: `portal.spec.ts` alone took 3.3 seconds before its additions and 5.9 with them, the look's new test 1.2 and the small window's 1.5 |
| `make check-prod`, whole | 229 | 233 | 4, which one run does not tell from none |

`make test` was not timed alone: its parts are the lines above. Of the server's 57 seconds about 20 are the reading's file, as its part timed it alone, and about 97 the seed's and the step's, 73 of them its one load of the demo at the small scale, as its part timed it alone; side by side they share four workers, and the run of the demo's thirteen older files gains the one step each. The browser files' figures were measured by Playwright's own line, each file alone, against the development database put back from the kept copy. `make check-prod` took 270 seconds in the trial, with parts' runs sharing the machine, and 233 in the gate, where the piece before had 221 to 231: its one new step executes one command, and its one new check reads four rows.

## Whole runs before the gates

Not from a clean state, and none of them a gate.

- **`make check-prod`, once as a trial**, since the script's new lines had never run, while parts were running tests: exit 2 in 270 seconds, at the script's last check but one, `[ "$(docker compose ps -aq | sort)" = "$dev_containers" ]`: a part's `docker compose run` in the development project was alive at that moment, so the list of that project's containers was not the one the script read at its start. Everything before that line passed: the three loads each said "all 72 steps ran" and gained 27,009, 28 and 0 audit entries; the 72nd step said "assoc-002 2026: adopt_budget ended executed" in the release and "a budget of that year is there, so nothing was sent" in each later load; the script's own reading printed the four budgets it must hold and held them, with everything it held on `main`; the probe passed; and the smoke test passed its 2. The stack was left up, as a failed run leaves it, and the builder removed it with the command of the script's comment.
- **The server's tests, whole, side by side, once**, by `scripts/test_db.sh 4` and then ruff, its format check, mypy and `scripts/test_server.sh 4`, by hand, on the tree as committed at `9360813`: exit 0 in 1,399 seconds. ruff and its format check clean, 753 files; mypy clean, 753 files; "3551 passed in 1310.79s" side by side in 4 workers, "36 passed, 3551 deselected in 52.05s" after them, and `server tests: 3587 collected, 3551 passed side by side, 36 passed one after another`. No test failed, so there was none to run again. The 29 more than `main`'s 3,558 are the 21 tests of the reading, the one of the world's balances, the 6 of the seed and the step, and one case more of a parametrized test of `test_load_demo.py`, whose list of the steps a failure is tried at gained 72.
- **The screens' checks, whole**, on the same tree: Biome clean, 245 files; `tsc --noEmit` clean; Vitest 1,381 tests in 87 files, where `main` has 1,360 in 86: the page's 20 and the style sheet's one.
- **The four browser files, each alone**, against the development database put back from the kept copy: `portal.spec.ts` "1 passed (5.9s)", where it took 3.3 seconds before its additions; the page's test of `zz-look.spec.ts` "1 passed (1.2s)", which wrote `109-owner-assessments.png`; and the page's test of `zz-small-window.spec.ts` "1 passed (1.5s)". The two long files were not run whole before the gates.

## Proposed text for `CLAUDE.md`

Fitted to the file as this branch has it. Each is one sentence or one rule to add, or a number to bring, at the place named.

1. **The paragraph of the specs**, after "Its third piece, the vendors and a vendor's page for staff, is `docs/specs/m3-3-vendor-page.md`.": "Its fourth piece, where the assessments go, is `docs/specs/m3-4-where-the-assessments-go.md`: a second page of the owner's portal, which shows an owner of a home of an association the adopted budget of a fiscal year line by line, the year before's with the change where one was adopted, what the books hold through the year's latest closed month, and what was billed to the owner's own homes for that year. It states figures, gives no advice, and adds no table, no command and no model call."
2. **The row `make check`**, after "They also invite two owners of that association as a manager, and as each owner set a password, read the home's balance, sign out and sign in again.": "Each owner also follows **Where the assessments go** from the home, reads the budget of 2025 line by line against figures worked out from the world's files, the column **So far** against the staff's income statement of February 2025, and what was billed to the home against the world's events, finds no column **Change**, and is refused the page of an association in which they own no home."
3. **The same row**: "photograph ninety-nine screens into `var/look/`" is "photograph a hundred screens into `var/look/`, the last of them `109`, the owner's page of where the assessments go, drawn from made-up values"; and after "open three screens at 390 by 844": ", and the owner's page of where the assessments go there, by the home's link".
4. **The row `make check-prod`**, after "and that the company holds 17 emails of owners, 4 replied, 1 set aside and 12 not finished, by the one rule of an email's status;": "and that the company holds exactly four budgets, of 2025 and of 2026 for `assoc-002` and of 2025 alone for `assoc-001` and for `assoc-003`, each adopted by the system actor on the first day of its year;".
5. **The paragraph under the table**: "and `--steps 69` what it held before it gained its owners' emails; without `--steps` every step runs." is "and `--steps 69` what it held before it gained its owners' emails, and `--steps 71` what it held before it gained its second budget; without `--steps` every step runs." And, after the sentence on `build_owner_emails` and `load_owner_emails`: "`manage.py seed_second_budget --dir D` adopts the world's budget for 2026 for `assoc-002`, whose year 2025 the demo closes, as the system actor, and takes neither an association nor a year; it sends nothing where that association holds a budget of that year, the demo's own or one a person adopted, and a person's adoption between its look and its call is no failure. It is the demo's 72nd step, is not held by `--expect-replay`, and is not run on the development database by `make check`, whose browser tests meet the owner's page with one year."
6. **Portal rules**, after rule 5, as the spec proposes them:
   - "6. An owner reads an association's adopted budgets, and what its books hold through a closed month, only for an association in which they own a home today. Every figure of the association on that page is a stored budget line, the income statement's own year-to-date figure, or a sum or a difference of those worked out by the server. The page divides nothing, rounds nothing, shows no share and no percent, and gives no advice and no reason for a change."
   - "7. What was billed to a home is shown to its owner from their own first day, as rule 5 has it for everything else of a home."
   - And one the build found a later builder needs: "8. The reading of where the assessments go has one place, `server/portal/dues.py`, and sends a number of statements that does not grow with the accounts, the homes or the charges: 13 while no month of the year in view is closed and 14 with one, which a test counts. The statement of a home's charges puts its rows in no order: the order of the groups is `groups_in_order`'s alone, and a test hands it rows in every order, since the database hands them back by the group's own columns. An association the owner owns no home in is answered before anything of a budget is read, so that a year asked for tells nothing of it. Whoever adds a page to the portal draws `PortalHeader` and takes the two texts for a wait and a failure from `web/src/portal/texts.ts`."
7. **Hosting rule 4**, after "then the two commands of `scripts/check_owner_emails.sh`, the world's owners' emails.": "Then one command that no script of `make check` runs, `seed_second_budget`: the world's budget for 2026 for the second association, so that one association has the budgets of two years."
8. **Look rule 10**, at its end: "`web/src/inspectionFiles.test.ts` and `web/src/ownerEmailFiles.test.ts` each write out, by name, the photographs the look's file gained after their own piece's, in `LOOK_GAINED_SINCE`: whoever adds a photograph to `web/e2e/zz-look.spec.ts` adds its name to both, and writes it once in that file."
9. **Look rule 8** stands as it is: `web/src/look.test.tsx` still holds the text of seven pages, the owner's home among them with its one link.

## Not verified

- **Nothing divided and nothing rounded.** No test holds it. The builder read the code: `server/portal/dues.py` adds and subtracts whole cents and has no division of an amount, the only `//` and `%` being those of a month's number in `months_after`; the page writes each figure it is sent and works none out, which a page test holds for a sum and a difference.
- **The page on a hosted copy with two years**, as the spec's "What the founder should see" has it: no owner holds a login there, and no test signs in as an owner of `assoc-002`. The reading with two years is held by the server's tests on fixtures, the page with two years by the page's tests and the mock, and the two budgets of `assoc-002` by the production check. That 2026 differs from 2025 on fourteen lines and is the same on two was worked out from the full world's file.
- **The full world in `seed_second_budget`'s own tests**: they run at the small scale; the full world is the production check's.
- **A sentence with an amount below zero**: the reading sends none, since a charge's amount is above zero and its reserve part is not below it.
- **The page on paper**, and **a double mount under React's strict mode**.
- **`web/e2e/` under `tsc`**: the gate's type check does not read the browser files.
- **An ownership that ended on a day before yesterday** in criterion 1: shown with one that ended yesterday and one that ended today.
- **The world test of criterion 4**: seed 1 at the small scale, January 2025 replayed and not closed.

## Merged

Merged into `main` on 2026-12-01, as `7815c73`, by the founder's session, on the founder's own word given that day, to merge this piece when it was done, after the founder's session's checks: its own gate from a clean state on the head `b7ee65f`, each step exit 0; eight deliberate breaks of its own, each caught; a fresh reading of every edit to an existing test and one of the code for what must hold whatever else; the changed files held to the spec's table; and the photographs `109` and `14`.

What the founder's session settled is in the section "Settled at the merge" of the spec: the stop decided while the build ran, where the code was not what the spec said, the words left as they are, the known limits the readings found, and the text taken into `CLAUDE.md`.
