# M4 agent 5, first piece: the close desk, progress

Spec: `docs/specs/m4-5-1-close-desk.md`. Branch: `m4-5-1-close-desk`, cut from `main` at `beb450b`. Built in its own worktree and Compose project (`homeagent-m4-5-1`). Choices the spec left open are in `docs/decision-logs/0053-m4-5-1-choices.md`.

This piece calls no model. The worktree's `.env` holds no API key, `ANTHROPIC_API_KEY` was exported empty in every shell before every command, and nothing looked for a key. The piece has no golden file and no eval.

**State: the piece is built and joined with `main` at `6961723`. Its gates before the join and after it are under "The gates" and "The join with `main`".** Nothing was pushed, and nothing was merged into `main`.

Five commits were given the project's last line after they were made (see "The join with `main`"), so their names changed: `acd9d81` is now `ebf1e7f`, `7308d77` is `b099977`, `6b692b4` is `5798622`, `613be35` is `42e46be` and `25595bf` is `c1b5e57`. Their trees are the same. Below, a commit is named as it is now.

## Steps

- 2026-11-28: Read the brief, `CLAUDE.md`, the spec twice, decision log `0050`, the board report agent's spec, its decision log `0046` and its progress file (its first 275 lines in full, the rest by its headings), and the code the spec cites: all of `server/actions/`, the ledger's `close_period`, the four bank commands, `bank.py`, `status.py`, `bank_problems` of `checks.py`, the bank's endpoints of `api.py`, all of `server/world/replay.py` and `demo.py`, `load_demo`, `reconcile_month`, `close_month`, `adopt_world_budget`, `replay_events`, the board report agent's runner, command, table, migration, endpoint and its two management commands, `server/conftest.py`, `test_fence.py`, the `Makefile`, the scripts, `docker-compose.yml`, `web/playwright.config.ts`, `Shell.tsx`, `App.tsx`, `Bank.tsx`, `BoardReports.tsx` and its test, the style sheet and its tests, and the browser files that hold the tabs, the photographs and the bank. Of the specs `m1-7`, `m1-4`, `m1-5`, `h2` and `d1`, the parts this piece touches were read, not every line: `m1-7` from "Rule 9, in figures" to "Replay", and `d1` from "Proposed Change" to its rules. `m1-4`, `m1-5` and `h2` were read by their headings and through the code they describe.
- 2026-11-28: `close_conditions` in `server/ledger/commands/close_period.py`, and the handler reading its four checks from it. The 28 existing tests of `test_close.py`, `test_bank_close.py` and `test_close_real_commit.py` passed unchanged before anything else was written.
- 2026-11-28: The month's sheet (`server/agents/close_sheet.py`), the table `ClosePreparation` with `server/agents/migrations/0005_close_desk.py`, written from Django's own draft of it, `log_close_preparation`, added to `CONTROL_COMMANDS`, the runner (`server/agents/close.py`) with `prepare_closes` and `seed_close_desk`, `import_statements` in `server/world/replay.py` with its command, and the endpoint (`server/agents/close_api.py`) with its router.
- 2026-11-28: The fixture's one row, and the tests that list things one by one.
- 2026-11-28: The server's tests: CD-1 in `server/ledger/tests/test_close_conditions.py`; CD-2 to CD-7 and CD-9 in `server/agents/tests/test_close_*.py`; CD-8 and CD-11 in `server/world/tests/test_close_desk_world.py`; CD-10 in `server/agents/tests/test_close_refused.py`; the small-world part of CD-15 in `server/agents/tests/test_close_demo.py`.
- 2026-11-28: `make types`. The generated files gained two paths and sixteen schemas, and no path or schema that was there changed, checked key by key against `beb450b`.
- 2026-11-28: The page (`web/src/pages/CloseDesk.tsx`) with its Vitest file, the tab and the route, the style sheet's rules and their two tests, `web/playwright.close.config.ts`, `web/e2e-close/close-desk.spec.ts`, and the eighth tab in the two browser files that hold the tabs.
- 2026-11-28: `scripts/check_close_desk.sh`, `scripts/check_close_desk_closed.sh` and the three lines of `make check`; the demo's four steps, the production check's new checks and the tests of the demo's list.
- 2026-11-28: The deliberate breaks: 79 in all. See "Deliberate breaks".
- 2026-11-28: The two scripts and the desk's browser file tried by hand on the full world, the desk looked at in each of its states, and one read of the endpoint timed. See "The photographs" and "One read of the desk's endpoint at full scale".
- 2026-11-28: A first whole run of `make check`, not from a clean state, which passed; then `protects=`, `fails_when=` and `no_claim=` on the ten new server tests that had a plain docstring (`ebf1e7f`), with no assertion changed.
- 2026-11-28: The gates. See "The gates".
- 2026-11-28: The join with `main` at `6961723`, on the word of the founder's session: the last line of five commits reworded, `main` merged into the branch, the five changes the join needed, and the gates again. See "The join with `main`".

## What is built, criterion by criterion

Each with the test or command that proves it. "Passes" means the test passed in the gate recorded below.

- **CD-1, the close's conditions: passes.** `server/ledger/tests/test_close_conditions.py`: `test_the_conditions_in_the_handlers_order_and_no_further_than_asked` (the order; nothing is read for a condition before it is asked for, held by the queries each `next` makes and by a stand-in for `first_problem`); `test_the_close_refuses_with_the_first_condition_that_does_not_hold` (an earlier month open, a first month whose year before is open, books that do not tie, an account with no reconciliation, an association with no bank account, and a month with two); `test_the_handler_and_the_desk_read_the_one_function` (a made-up condition in place of `close_conditions`: the close refuses with it and the endpoint lists it alone). Every existing test of `close_period` passes unchanged: no file under `server/ledger/tests/` but the new one is changed.
- **CD-2, the places and the figures: passes.** `server/agents/tests/test_close_sheet.py`: `test_each_line_has_the_place_the_table_gives_it`, `test_interest_on_the_operating_account_matches_no_rule`, `test_the_figures_after_the_steps_are_what_a_reconciliation_stores`.
- **CD-3, the readiness, the steps and the hash: passes.** Same file: `test_the_readiness_of_a_month`, `test_the_readiness_in_its_order_for_figures_handed_over`, `test_an_association_with_no_open_month`, `test_the_steps_in_their_order_with_none_that_is_not_needed`, `test_the_hash_changes_with_the_books_and_not_with_the_steps`.
- **CD-4, the runner: passes.** `server/agents/tests/test_close_runner.py`: `test_a_ready_month_is_prepared_and_nothing_is_carried_out`, `test_a_month_that_waits_is_not_logged_and_one_that_needs_a_person_is_once`, `test_an_association_at_off_waits_and_nothing_is_written` (four cases, one for each command), `test_auto_anywhere_stops_the_run_before_a_call`, `test_a_level_changed_between_two_calls_rolls_the_month_back` (three cases), `test_the_runner_takes_each_association_in_its_order` (the order and `--limit`), `test_a_month_whose_steps_were_all_rejected_is_prepared_again`; and two runs at once in `test_close_real_commit.py`.
- **CD-5, the table: passes.** `server/agents/tests/test_close_tables.py`, six tests, with rows written by raw SQL; and `server/tenancy/tests/test_fence.py`, which knows the table and its two references.
- **CD-6, `log_close_preparation`: passes.** `server/agents/tests/test_close_commands.py`: `test_only_the_system_logs_a_preparation`, `test_the_log_refuses_its_four_cases`, `test_a_payload_has_the_fields_of_its_outcome`.
- **CD-7, the endpoint: passes.** `server/agents/tests/test_close_api.py`: `test_the_desk_of_a_month_that_is_prepared` (every field), `test_the_month_in_each_readiness`, `test_the_state_of_a_preparation`, `test_each_cause_of_out_of_date_alone`, `test_who_reads_the_desk` (401, 404, the four roles, no row and no audit entry written), `test_a_figure_a_browser_cannot_read_is_not_sent`.
- **CD-8, the proof: passes.** `server/world/tests/test_close_desk_world.py::test_a_month_closed_through_the_desk_is_the_month_the_commands_leave`. On the small world, January 2025 of `assoc-003` is first reconciled and closed by `reconcile_month` and `close_month`, read and undone; then prepared by the runner and approved by an accountant. Every entry, every match, each reconciliation's four figures, the months' statuses and the 26 stored balances are equal between the two ways, and so is what `verify_ledger` and `verify_statements` print. Two audit entries for each step by the accountant; February closed on top passes `verify_ledger`. **No difference of any kind was found between a month closed through the desk and one closed by the two management commands, but for who did it.**
- **CD-9, who may, and in what order: passes.** `test_close_runner.py::test_who_may_approve_a_step_and_in_what_order` and `test_an_agent_of_the_company_cannot_carry_a_step_out`.
- **CD-10, refused part of the way: passes.** `server/agents/tests/test_close_refused.py::test_a_close_refused_part_of_the_way`, the three ways on from one loaded small world, each undone before the next.
- **CD-11, `import_statements` and `seed_close_desk`: passes.** `test_close_desk_world.py`: `test_import_statements_takes_in_what_reconcile_month_takes_in`, `test_seed_close_desk_prepares_a_named_month_and_ends_well`, `test_seed_close_desk_logs_a_month_that_needs_a_person_once`.
- **CD-12, the page: passes.** `web/src/pages/CloseDesk.test.tsx`, 30 cases in 15 tests, four of them tables of cases.
- **CD-13, the shell: passes.** `web/src/shell/Shell.test.tsx` (the eight tabs in order at every route of an association, the route drawn in the shell with **Close** marked, and `ROUTES` holding it).
- **CD-14, `make check`: passes.** Exit 0 from a clean state with its three new lines, leaving photographs `28` and `29` (see "The gates"). Its first run of the browser files ran the 17 spec files under `web/e2e/` and no other, 29 tests as on `main`; that it reads nothing of the close desk is also held by `web/src/closeDeskFiles.test.ts`. Of the existing browser files two are changed: `git diff --name-only beb450b -- web/e2e` names `zz-navigation.spec.ts` and `zz-small-window.spec.ts` and no other. The two generated files are the generated ones: `make check` regenerates them and fails on a difference.
- **CD-15, the demo: passes.** `make check-prod` exit 0 with the four new steps and its new checks, the three loads gaining 25,790, 28 and 0 audit entries (see "The gates"); the small-world part passes in `server/agents/tests/test_close_demo.py::test_the_demo_gains_the_month_at_the_close_desk_and_leaves_it_to_its_visitors`.
- **CD-16, `make check-years SCALE=small`: passes**, exit 0 in 176 seconds with four shards (see "The gates"). The full one is the founder's session's to run before the merge.

## Edits to existing tests

Every edit to an existing test, one per line, with its file, its line as the file is now, and its reason. "Named" means the spec's table "Shared files this piece may change" or its "Fixture" section names the file; "allowance" means the sentence under that table about a test that lists things one by one.

The table, the command and the fixture:

1. `server/conftest.py`, lines 719 to 734: `build_company` gained the one command of "Fixture", as its last: `log_close_preparation` as the system actor, for the second association's open February 2025, `needs_person`, `not_tied`, number 1, with four comment lines. Nothing else of the file changed: `CompanyData` has no new field and the fixture's docstring is as it was. Named: the Fixture section.
2. `server/tenancy/tests/test_fence.py`, line 34: the comment says 46 commands; lines 52 to 54: three comment lines; lines 59 and 60: `command_result` 45 becomes 46 and `audit_entry` 47 becomes 48; lines 141 to 145: `close_preparation` with 1, and its comment. Named.
3. `server/tenancy/tests/test_fence.py`, lines 252 to 255: `SAME_COMPANY_REFERENCES` gained the table's two references, with two comment lines. Named.
4. `server/world/tests/loading.py`, lines 179 and 180: `expected_counts()` gained `close_preparation` with 0, and one comment line. Named.
5. `server/actions/tests/world.py`, lines 325 to 352: `valid_payload` gained a branch for `log_close_preparation`, which makes an association with a ledger and returns a payload that logs a preparation of its open January 2025 that needs a person. Named: `server/actions/tests/`.
6. `server/actions/tests/test_agents.py`, line 271: the set in `test_agent_cannot_call_control_commands` gained `log_close_preparation`. Named, and allowance: the control commands.
7. `server/actions/tests/test_registry.py`, lines 87 to 92: `test_control_commands_are_the_eight_named` is `test_control_commands_are_the_nine_named`, and its docstring says nine and names the command; line 102: the set gained `log_close_preparation`. Named, and allowance: the control commands.
8. `server/actions/tests/test_permissions.py`, lines 92 to 95: `SYSTEM_ACTOR_FILES` gained `agents/close.py`, with three comment lines; lines 102 and 103: the docstring of `test_system_actor_is_built_only_by_the_loader_and_tests` names the file. Named, and allowance: the files that may use the system actor.
9. `server/agents/tests/test_commands.py`, lines 39 and 40: `AGENT_ROLE_TABLE` gained the command with no role, and one comment line. Named.
10. `server/agents/tests/test_commands.py`, lines 52 to 56: `test_registry_holds_exactly_the_six_agent_commands` is `test_registry_holds_exactly_the_seven_agent_commands`, and its docstring says seven commands and four that log; line 66: it asserts `log_close_preparation` among the control commands. Named.
11. `server/agents/tests/test_commands.py`, line 96: the list of names in `test_agent_commands_register_at_start_up` gained the command, in the order the registry prints them. Named.

The tab, the route and the page's rules:

12. `web/src/shell/Shell.test.tsx`, line 34: the comment says eight tabs; line 39: `TAB_LINKS` gained **Close** after **Bank**; line 46: the comment counts the routes, twenty-two since the join; lines 56 and 57: `ROUTES` gained the close desk's address, with **Close** marked and the heading "Close desk", and one comment line; line 142: the test's `protects` line says eight tabs. Named.
13. `web/e2e/zz-navigation.spec.ts`, line 15: the comment says eight tabs; line 21: `TABS` gained **Close**, `close` and "Close desk" after **Bank**; line 101: a comment says eight tabs. Named.
14. `web/e2e/zz-small-window.spec.ts`, line 92: a comment says eight tabs; line 99: the tabs are held to 8, where they were held to 7. Named.
15. `web/src/styles.test.ts`, lines 632 to 679: one new test of the page's rules, at the file's end, after the test `main` gained there. No test that was there changed. Named.
16. `web/src/pills.test.tsx`, line 17: the page's import; lines 620 to 736: one new test of the page's pills, at the file's end. No test that was there changed. Named.

The demo's four steps:

17. `server/world/tests/test_load_demo.py`, lines 51 to 54: the comment, and `STEPS = 59`; line 58: `REPORT_STEPS = 55`, the count with the two drafted board reports; lines 60 to 64: `REPORTING` and `REPLAYS` gained step 56, the third association's replay, with their comment. Named.
18. `server/world/tests/test_load_demo.py`, lines 71 to 73: the docstring of `expected_steps` names this spec; line 77 and lines 139 to 143: `expected_steps` gained the four steps, as its last. Named.
19. `server/world/tests/test_load_demo.py`, lines 292 to 294 and line 300: under `--expect-replay` the steps that adopt a budget are 4, 14 and 57, where they were 4 and 14. Named.
20. `server/world/tests/test_load_demo.py`, lines 763 to 767: the steps held to a replay gained `(57, "adopt_world_budget")`; lines 774 and 775, 784 to 787, 789 and 790: the list's last names gained the four, the two of the board reports are held to `lines[LENDER_STEPS:REPORT_STEPS]` and the four of the close desk to `lines[REPORT_STEPS:]`. Named.
21. `server/world/tests/test_load_demo.py`, lines 810, 813, 856, 858, 860, 872, 922, 959 and 1008: the lines the command prints say "of 59" and "all 59 steps". Named.
22. `server/world/tests/test_load_demo.py`, line 866: `--steps` is tried with 59, 55, 53, 52, 1 and 13, where it was 55, 53, 52, 1 and 13. Named.
23. `server/world/tests/test_load_demo.py`, line 878 and lines 884 and 885: the numbers refused are 0, -1, 60 and 520, and the refusal says 59 steps and "from 1 to 59". Named.
24. `server/world/tests/test_load_demo.py`, lines 964 to 966: the steps that are made to fail gained 56 to 59; lines 973 and 974: the docstring says so. Named.
25. `server/world/tests/test_demo_year_and_packet.py`, lines 56 to 58: `THIRD = "assoc-003"`; lines 65 to 68: `ALL = 59`, with its comment; lines 76 to 86: `CLOSE_STEPS`, the seven commands of the proposals the last step leaves; lines 167 to 184: `close_desk_commands`, which counts from the events what the four steps execute. Named.
26. `server/world/tests/test_demo_year_and_packet.py`, lines 241 to 251: the load on the twelve's database gains `close_desk_commands(events)` more audit entries. Named.
27. `server/world/tests/test_demo_year_and_packet.py`, lines 312 to 315 and 324 to 332: the proposals that wait are the four that waited and the seven steps of the close; lines 358 and 361 to 368: after the invoice is approved, the three that waited and the seven. Named.
28. `server/agents/tests/test_lender_demo.py`, line 34: an import; lines 54 to 56 and 59: `ALL = 59`, with its comment. Named.
29. `server/agents/tests/test_lender_demo.py`, lines 284 to 318: the whole load gains `close_desk_commands(folder)` more audit entries; the lender's step is held to the eighth line from the load's end, where it was the fourth; the six lines after it to the two of the board reports and the four of the close desk, where they were the two; the last line to the new gain; and the proposals that wait gained the seven. Named.
30. `server/agents/tests/test_report_demo.py`, line 29: an import; lines 44 to 49: `PLACES = (54, 55)` and `ALL = 59`, with their comment; line 205: the docstring's `fails_when` says "are not the 54th and the 55th" where it said "are not the last two". Named.
31. `server/agents/tests/test_report_demo.py`, lines 241 to 280: the whole load gains `close_desk_commands(folder)` more audit entries; the two steps' lines, each whole, are held to the seventh and the sixth line from the load's end, where they were the third and the second; the four lines after them to the four steps of the close desk; the load's last line, which stood third in the list that was compared, is compared by itself, with the new gain; and the proposals that wait gained the seven. Named.
32. `server/agents/tests/test_report_demo.py`, lines 392 to 395: the load on a copy where a packet was made by hand gains `close_desk_commands(folder)` more. Named.

In the join with `main`, two tests that came with `c1`:

33. `web/src/shell/Shell.test.tsx`, line 426: `ROUTES` is held to 22 rows, where `c1`'s test of the routes held 21. Allowance: the routes.
34. `server/agents/tests/test_runs_demo.py`, lines 32 to 34: `ALL = 59`, where it was 55, with two comment lines; line 111: a comment says "the 54th and 55th steps' reports", where it said "the last two steps' reports". Named: a test of `c1` that loads the demo. Its six runs and the proposals of its two associations are as they were.

The line numbers above are those of the files after the join.

Every one of these replaces a count, a place or a list by the new exact count, place or list, or adds a name to a list. No assertion was removed or made weaker, no test was skipped or deleted, no lint rule, timeout or threshold was changed, and no suppression was added. Two tests were renamed for their new counts (items 7 and 10), as the board report's piece renamed them.

Of this piece's own tests, three changed after they were first committed, each to hold a break the tests had not caught: see "Deliberate breaks".

## Shared paths changed

Against the spec's table, every changed path is one it names: `server/ledger/commands/close_period.py`; `server/actions/registry.py`; `server/agents/models.py` and `server/agents/migrations/0005_close_desk.py`; `server/agents/commands/__init__.py` and `server/homeagent/api.py`; `server/world/replay.py`; `server/conftest.py`; `server/actions/tests/` (four files), `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py` and `server/agents/tests/test_commands.py`; the `Makefile`; `server/world/demo.py`, `server/world/management/commands/load_demo.py`, `scripts/check_prod.sh`, `server/world/tests/test_load_demo.py`, `test_demo_year_and_packet.py`, `server/agents/tests/test_lender_demo.py` and `test_report_demo.py`; `web/src/App.tsx`, `web/src/shell/Shell.tsx` and `Shell.test.tsx`; `web/e2e/zz-navigation.spec.ts` and `zz-small-window.spec.ts`; `web/openapi.json` and `web/src/api/schema.d.ts`; `web/src/styles.css`, `web/src/styles.test.ts` and `web/src/pills.test.tsx`.

**No path was changed that the table does not name.** Before the join `docs/hosting/railway.md` was not changed, since the branch did not hold `c1`. In the join it was, with `server/agents/tests/test_runs_demo.py`, the test of `c1` that loads the demo: the table's row for when `main` holds `c1`.

New files, each named by the table or a new test file: `server/agents/close.py`, `close_sheet.py`, `close_api.py`, `commands/log_close_preparation.py`, `management/commands/prepare_closes.py` and `seed_close_desk.py`; `server/world/management/commands/import_statements.py`; `scripts/check_close_desk.sh` and `scripts/check_close_desk_closed.sh`; `web/src/pages/CloseDesk.tsx` and `CloseDesk.test.tsx`; `web/playwright.close.config.ts` and `web/e2e-close/close-desk.spec.ts`; the new test files `server/ledger/tests/test_close_conditions.py`, `server/agents/tests/test_close_sheet.py`, `test_close_runner.py`, `test_close_commands.py`, `test_close_tables.py`, `test_close_api.py`, `test_close_real_commit.py`, `test_close_refused.py`, `test_close_demo.py`, their support `close_support.py` and `close_world.py`, `server/world/tests/test_close_desk_world.py` and `web/src/closeDeskFiles.test.ts`; this file and decision log `0053`.

Not changed: `server/work/`, `server/agents/api.py`, `web/src/pages/AgentRuns.tsx` and `Work.tsx`; the other agents' modules; `server/ledger/bank.py` and every other command of the ledger; the two oracles, the verify commands and `prove_years`; anything else under `server/actions/` or `server/tenancy/`; `db/`; `scripts/test_db.sh`; `web/playwright.config.ts`; every existing browser file but the two; a Compose file; a `Dockerfile`; every spec; `CLAUDE.md`; `.env`; `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock`.

## Deviations

None from what an acceptance criterion requires. Five things are other than the spec's or the brief's words, or narrower than a reader might expect:

1. **The router takes two lines in `server/homeagent/api.py`**, its import and its `add_router`, where the spec's table says "one line for the new router" (0053, item 9).
2. **`preparation_state` makes three comparisons for the four causes of "out of date".** A sheet that is not `ready` gives no step, so the comparison of the steps already makes such a card `changed`; a comparison of the readiness by itself changed nothing, was caught by no test, and was taken out. `test_each_cause_of_out_of_date_alone` holds a sheet that is not ready to `changed`.
3. **`seed_close_desk` exits 1 for a `--period` that is not written as a month**, beside the two cases the spec names (0053, item 19).
4. Once, early in the run, a shell line piped an empty here-document into `python3` on the host, by mistake, against the brief's rule that every Python command runs in a Compose service. The interpreter was given no code: it read nothing, wrote nothing and reached nothing. Every other Python and Node command of the build ran in a service.
5. **Five commits were made with another last line, and reworded before the join.** The brief asks that every commit message end with `Co-Authored-By: Claude <noreply@anthropic.com>`, and the first fifteen commits of the branch, through `697ea25`, did. Part of the way through the run the session's own tooling gave another line for commits "from here on", one that names the model, and said that only the person's own written rule outranks it; five commits were made with it. The project's rule is written down, in decision log `0027`, item 69, and the founder's session asked for it: the five messages were reworded and nothing else of them changed (see "The join with `main`"). Every commit of the branch now ends with the project's line.

## Where the code differed from the spec's "Current State"

Nothing that changes what is built. What was found:

- The spec's figures for January 2025 of `assoc-003` at full scale are the code's: `import_statements` printed 57 lines for the operating account and 3 for the reserve account, and the desk shows closing balances of 202,200.44 and 596,595.88, a fee of 23.00 and interest of 829.10.
- `server/world/tests/test_load_demo.py` holds, beside the count of steps, which steps are run with `--expect-replay`: steps 4 and 14, the two adoptions of a budget. The third adoption, step 57, is one more of the same kind (item 19 above). The spec's table names the file for "the four steps, the count of steps".
- `docs/hosting/railway.md` quotes `load_demo: all 52 steps ran` in two places, which was the count when it was written. It is not this piece's to change; a line is proposed below.
- The fixture's first association has a ledger, no bank account and an open January, so its month is `ready` with one step, the close. A run of `prepare_closes` over a company of the fixture prepares it. Nothing rests on that but this piece's own test of the runner's order.

## Deliberate breaks

79 breaks in all, one at a time, each by a script that replaces one exact text in one file (or moves one file), runs the tests named for it, puts the file back and compares it with what it was, and stops when a break does not apply. 75 were caught as the tests stood. Four were not: for three a test or an assertion was added and now catches the break, and one changed nothing and its line was taken out of the code. No break is left uncaught.

The four that were not caught at first:

- *The check of `auto` is left out of the run* (`server/agents/close.py`, where the associations are listed). `prepare_month` looks at `auto` again for each association, so the run still stopped, at the first association and not before it. `test_auto_anywhere_stops_the_run_before_a_call` now holds that no association is looked at, and fails under the break.
- *A month that is no longer the earliest open one keeps its card waiting* (`server/agents/close_api.py`). The hash holds the month, so another month always had another hash. `test_each_cause_of_out_of_date_alone` now hands the rule a sheet whose month has the same name and another id, and fails under the break.
- *A month that is not ready keeps its card waiting* (`server/agents/close_api.py`). The break changed nothing: a sheet that is not ready gives no step, so the steps differ. The comparison was taken out (deviation 2).
- *Every step goes out under one key* (`web/src/pages/CloseDesk.tsx`: the key's scope was the preparation, not the step's proposal). A step sent again after another step then had a new key. "a second press sends the same key for a step" now sends two steps twice, and fails under the break.

**The server, 49 breaks** (`var/scratch/breaks_server.py`), each with the first test that failed:

1. Two conditions of the close in the other order (`close_period.py`) → `test_the_conditions_in_the_handlers_order_and_no_further_than_asked`.
2. The handler goes on after a condition that does not hold (`close_period.py`) → `test_the_close_refuses_with_the_first_condition_that_does_not_hold`.
3. Every condition is worked out at once (`close_period.py`) → `test_the_conditions_in_the_handlers_order_and_no_further_than_asked`.
4. The first problem of the books is not cut (`close_period.py`) → `test_the_close_refuses_with_the_first_condition_that_does_not_hold`.
5. The taken lines are left out of the reading of places (`close_sheet.py`) → `test_each_line_has_the_place_the_table_gives_it`.
6. A fee on the reserve account is to record (`close_sheet.py`) → `test_each_line_has_the_place_the_table_gives_it`.
7. A count of places is put in the hash (`close_sheet.py`) → `test_the_hash_changes_with_the_books_and_not_with_the_steps`.
8. The bank's items are counted among the entries (`close_sheet.py`) → `test_the_hash_changes_with_the_books_and_not_with_the_steps`.
9. A month whose last day is the day handed over has ended (`close_sheet.py`) → `test_the_readiness_of_a_month`.
10. An unplaced line is looked at before books that do not tie (`close_sheet.py`) → `test_the_readiness_of_a_month`.
11. A month out of balance is ready (`close_sheet.py`) → `test_the_readiness_in_its_order_for_figures_handed_over`.
12. An interest line to record lowers the books' balance (`close_sheet.py`) → `test_the_figures_after_the_steps_are_what_a_reconciliation_stores`.
13. The deposits in transit keep what a rule's match takes (`close_sheet.py`) → `test_the_figures_after_the_steps_are_what_a_reconciliation_stores`.
14. An account is reconciled again although it is reconciled (`close_sheet.py`) → `test_the_steps_in_their_order_with_none_that_is_not_needed`.
15. The sheet is of the latest open month (`close_sheet.py`) → `test_each_line_has_the_place_the_table_gives_it`.
16. The check of `auto` is left out of the run (`close.py`) → not caught at first; now `test_auto_anywhere_stops_the_run_before_a_call`.
17. The check of `auto` is left out of a month (`close.py`) → `test_auto_anywhere_stops_the_run_before_a_call`.
18. A stored `auto` for `record_bank_item` stops the run (`close.py`) → `test_auto_anywhere_stops_the_run_before_a_call`.
19. A call that ended `executed` is kept (`close.py`) → `test_a_level_changed_between_two_calls_rolls_the_month_back`.
20. A month with an open preparation is prepared again (`close.py`) → `test_a_ready_month_is_prepared_and_nothing_is_carried_out`.
21. An association at `off` is prepared (`close.py`) → `test_an_association_at_off_waits_and_nothing_is_written`.
22. A month that needs a person is logged at every run (`close.py`) → `test_a_month_that_waits_is_not_logged_and_one_that_needs_a_person_is_once`.
23. A step's key does not hold the preparation's number (`close.py`) → `test_a_ready_month_is_prepared_and_nothing_is_carried_out`.
24. Associations are taken in the order they were made (`close.py`) → `test_the_runner_takes_each_association_in_its_order`.
25. The limit counts every association looked at (`close.py`) → `test_the_runner_takes_each_association_in_its_order`.
26. The agent is made before the month is looked at (`close.py`) → `test_a_month_that_waits_is_not_logged_and_one_that_needs_a_person_is_once`.
27. An admin may log a preparation (`log_close_preparation.py`) → `test_only_the_system_logs_a_preparation`.
28. The log is no control command (`server/actions/registry.py`) → `test_only_the_system_logs_a_preparation`.
29. A preparation is logged for a closed month (`log_close_preparation.py`) → `test_the_log_refuses_its_four_cases`.
30. A preparation is logged beside an open one (`log_close_preparation.py`) → `test_the_log_refuses_its_four_cases`.
31. A decided proposal is taken for a step's (`log_close_preparation.py`) → `test_the_log_refuses_its_four_cases`.
32. Another association's proposal is taken for a step's (`log_close_preparation.py`) → `test_the_log_refuses_its_four_cases`.
33. Another command's proposal is taken for a step's (`log_close_preparation.py`) → `test_the_log_refuses_its_four_cases`.
34. The last step need not be the month's close (`log_close_preparation.py`) → `test_the_log_refuses_its_four_cases`.
35. The hash need not be the sheet's (`log_close_preparation.py`) → `test_the_log_refuses_its_four_cases`.
36. A card is closed once a step is approved (`close_api.py`) → `test_the_state_of_a_preparation`.
37. A rejected step with others pending is not said (`close_api.py`) → `test_the_state_of_a_preparation`.
38. A changed hash does not make a card out of date (`close_api.py`) → `test_the_state_of_a_preparation`.
39. Changed steps do not make a card out of date (`close_api.py`) → `test_the_state_of_a_preparation`.
40. A month that is no longer the earliest open one keeps its card waiting (`close_api.py`) → not caught at first; now `test_each_cause_of_out_of_date_alone`.
41. A month that is not ready keeps its card waiting (`close_api.py`) → changed nothing; the line is gone.
42. An association with no ledger answers 200 (`close_api.py`) → `test_who_reads_the_desk`.
43. The preparations are listed oldest first (`close_api.py`) → `test_the_state_of_a_preparation`.
44. A figure too large for a browser is sent (`close_api.py`) → `test_a_figure_a_browser_cannot_read_is_not_sent`.
45. `import_statements` runs under a key of its own (`server/world/replay.py`) → `test_a_month_closed_through_the_desk_is_the_month_the_commands_leave`, whose reference month could then not be reconciled; `test_import_statements_takes_in_what_reconcile_month_takes_in` fails under it as well.
46. The seed exits 0 for a month the ledger does not have (`seed_close_desk.py`) → `test_seed_close_desk_prepares_a_named_month_and_ends_well`.
47. The seed prepares another month than the one named (`close.py`) → `test_seed_close_desk_prepares_a_named_month_and_ends_well`.
48. The demo's last two steps are in the other order (`server/world/demo.py`) → `test_load_demo_runs_its_steps_in_order`.
49. The demo's month is another association's (`server/world/demo.py`) → `test_load_demo_runs_its_steps_in_order`.

**The screens, 30 breaks** (`var/scratch/breaks_web.mjs`), each with the first test that failed:

1. The page goes on after a refusal → "a refusal stops the steps, and the page says the step and the code".
2. The page approves a card that is out of date → "pressed on a card the next read gives as out of date, it sends nothing".
3. The page approves a card whose pending steps are others → "pressed on a card the next read gives as waiting with other pending steps, it sends nothing".
4. A manager is offered the approval → "who is offered which button, on which card".
5. A read-only member is offered the rejection → the same test.
6. The approval is offered on a card that is out of date → the same test.
7. The steps are rejected the first one first → "Reject sends reject_proposal for the pending steps, the last first, with the reason".
8. An empty reason is sent as an empty text → "a rejection with no reason, a cancelled one and a refused one".
9. A step sent again has a key of its own → "a second press sends the same key for a step".
10. Every step goes out under one key → not caught at first; now the same test.
11. The desk is not read again after the last step → "Approve and close sends approve_proposal for the pending steps in order, and nothing else".
12. The page does not say which step it is at → the same test.
13. A 403 reads as a refusal with a code → "for a 403 the page says its sentence and stops".
14. A description is set as HTML → "what stops the close, the lines no rule places, and text shown as text".
15. The month's sentence shows beside a card that waits → "the desk of a month whose close is prepared".
16. The sentence gives way to a card of another month → "the month's sentence is left out only beside a card of it that waits or is out of date".
17. A card that is out of date does not say so → "every pill of a card and of a step".
18. A card that waits is blue → "the states of the close desk are pills of the look's colours" (`pills.test.tsx`).
19. A condition that stops the close is grey → the same test.
20. The detail of the books stands under every condition → "the desk of a month whose close is prepared".
21. The figures have no heading of their own → the same test.
22. An account out of balance says In balance → "what stops the close, the lines no rule places, and text shown as text".
23. A 404 reads as a failed read → "says that it is loading, that it could not load, that there is no ledger, no open month and nothing prepared".
24. The tab **Close** stands before **Bank** (`Shell.tsx`) → the shell's test at a route of an association.
25. The close desk has no route (`App.tsx`) → the shell's test at the close desk's address.
26. A preparation keeps its border on paper (`styles.css`) → "a preparation of a close is a card of the look, and no card on paper".
27. The steps inside a card are a card of their own (`styles.css`) → the same test.
28. The desk's browser file is put under `web/e2e/` → "the desk's browser file stands outside the first run, and runs alone after it" (`closeDeskFiles.test.ts`).
29. The desk's config changes the number of workers too (`playwright.close.config.ts`) → the same test.
30. `make check` runs the desk's browser file before its month is prepared (`Makefile`) → the same test.

Not broken on purpose: the migration's checks, which a migrated database no longer reads from the file; they are tried from outside, by rows written in raw SQL in `test_close_tables.py`. The two scripts and the desk's browser file were not broken either: they are what the gate runs.

## The gates

Every command ran with `ANTHROPIC_API_KEY` exported empty in its shell. For comparison, `main` at `beb450b` runs 2,030 server tests, 371 screen tests in 28 files and 29 browser tests, and leaves 23 photographs.

**A first whole run, not from a clean state**, at `697ea25`, on a machine busy with other builds: `make check` exit 0 in 3,100 seconds. 2,084 server tests passed in 2,700 seconds; 405 screen tests passed in 30 files; the first run of the browser files, 29 passed; the close desk's own run, 1 passed; and the two scripts each ended well. `var/look/` then held the 23 photographs and `28` and `29`. After it, the desk's endpoint read over HTTP as an accountant gave `assoc-003` at February 2025, `no_statement`, with one preparation, and `assoc-001` at March 2025, `no_statement`, with none: what the spec's "What the founder should see" says of the two. That read was not made again after the run from a clean state, whose database `make check-years` then replaced.

**From a clean state**, before the join, at `b099977` with a clean working tree, one command after another:

| Command | Exit | Time |
|---|---|---|
| `make down` | 0 | 3 seconds |
| `git clean -Xdf -- server web` | 0 | under a second |
| `docker compose --profile tools build --no-cache` | 0 | 88 seconds |
| `make up` | 0 | 19 seconds |
| `make check` | 0 | 3,568 seconds |

What `make check` printed, in its order:

- ruff "All checks passed!"; mypy "no issues found in 451 source files".
- **2,084 server tests passed**, in 3,111 seconds: 54 more than `main`'s 2,030. 48 are the cases of the ten new test files; the other six are cases of existing tests that run once for each command, table or reference, and were not listed one by one.
- Biome checked 101 files; **405 screen tests passed in 30 files**: 34 more than `main`'s 371, in two more files.
- The first run of the browser files: **29 passed**, as on `main`, in 40 seconds. The files it ran are the 17 spec files under `web/e2e/` and no other, read from the run's own lines.
- `scripts/check_close_desk.sh`: the replay of `assoc-003` through 2025-01-31, the budget, the two statements of 57 and 3 lines, then `assoc-003 2025-01: prepared as number 1, 7 steps proposed`; the seed run again printed `not prepared: it has a preparation whose steps wait for a person`.
- The close desk's own browser file: **1 passed**, in 4 seconds.
- `scripts/check_close_desk_closed.sh`: `verify_ledger` printed `assoc-003 2025-01: all 52 checks hold` and `verify_statements` `all 36 checks hold`; then `January 2025 of assoc-003 was closed by an accountant, who approved each of the seven steps`; the seed run again printed `not prepared: 2025-01 is not its earliest open month`.
- `var/look/` then held 25 photographs: the 23, and `28` and `29`.

**From the same commit, tree clean:**

| Command | Exit | Time |
|---|---|---|
| `KEEP=1 make check-prod` | 0 | 262 seconds |
| `make check-prod` | 0 | 253 seconds |
| `make check-years SCALE=small JOBS=4` | 0 | 176 seconds |

- `make check-prod`, both times: **the three loads gained 25,790, 28 and 0 audit entries.** Of the first load's, 670 are the four new steps': the 658 commands of the replay of `assoc-003`, the budget, the two statements, the agent, the seven proposals and the log. The second load's 28 are the matchings of the fourteen reconciled months, as before this piece; the four new steps add none to it. The database then held **eleven proposals that wait**; January 2025 of `assoc-003` open; one preparation, `prepared`, number 1, its seven proposals pending in the order of the steps; and no match, no reconciliation and no bank's item in that association's books. The browser's sign-in: 1 passed. After the plain run no container and no volume of `homeagent-m4-5-1-prod` was left, and the development project's three containers ran as before.
- Between the two, the waiting desk was looked at on the stack the first run left up. See "The photographs".
- `make check-years SCALE=small JOBS=4`: `4 shards: 3 associations, 72 months closed, 6 years closed, 144 statements reconciled, 3744 ledger checks, 2592 statement checks, 36 year-end checks, 12123 commands executed by the replays`; `the summary holds`; and `assoc-002` run again executed 0 commands.

No timing check failed in any of these runs, so none was run a second time. Every commit after `b099977` and before the join changes this file alone.

## The join with `main`

On the word of the founder's session, which approves no merge into `main`. `main` was at `6961723`: since `beb450b` it had gained the lender agent's second piece, with its migration `0004_questionnaire_draft_calls`, the round of repairs (`c1`) and the side-by-side gate (`g1`).

**1. The last line of five commits.** `git filter-branch -f --msg-filter` with one `sed` over `beb450b..HEAD` put `Co-Authored-By: Claude <noreply@anthropic.com>` in place of the line that names the model, as decision log `0027`, item 69, has it. Messages only: `git diff 25595bf HEAD` was empty afterwards, the first fifteen commits kept their names, and all twenty carry the project's line. The five new names are at the top of this file.

**2. The merge.** `git merge main`, as a merge and not a rebase: `c0aab09`. Ten files were changed on both sides. Eight merged by themselves: the `Makefile`, `server/agents/models.py`, `server/conftest.py`, `web/e2e/zz-small-window.spec.ts`, the two generated files, `web/src/shell/Shell.tsx` and `web/src/styles.css`. Two conflicts, both in tests that each side added to:

- `web/src/shell/Shell.test.tsx`: a comment counted the routes drawn in the shell, eighteen here and twenty-one on `main`. With the close desk's route they are twenty-two, and the comment says so.
- `web/src/styles.test.ts`: each side added a test at the file's end. `main`'s stands first, as on `main`, and this piece's after it. The first 631 lines are `main`'s file and the last 48 are this piece's test, each compared and found unchanged.

**3. What the join needed after the merge**, each in a commit of its own:

- `b219a7c`: `server/agents/migrations/0005_close_desk.py` depends on `("agents", "0004_questionnaire_draft_calls")` in place of `0003_board_report`, and its opening comment says so. Nothing else of the migration changed. `manage.py makemigrations --check --dry-run` printed `No changes detected` and exited 0, which it does not with two leaves, and `showmigrations agents` listed the five applied in order. This branch's own development database had applied `0005` before `0004`, which `migrate` refuses, so it was discarded with `make reset` before the first `make up` of the join.
- `e3fa52d`: `server/agents/tests/test_close_real_commit.py::test_two_runs_at_once_leave_one_preparation` carries `@pytest.mark.serial` directly under a comment that begins `# serial:` with its reason, as `main` marks the board report agent's. It is this piece's only test that holds a thread blocked for a second, and its file holds no other test. The nine other new test files hold rolled-back tests only, by their marks and arguments, and `server/homeagent/tests/test_gate.py` holds that for the fixtures they ask for as well, in the gate's own run.
- `d223885`: the two counts in `c1`'s tests, items 33 and 34 under "Edits to existing tests".
- `4ccb386`: `docs/hosting/railway.md`. See "`docs/hosting/railway.md`, changed in the join".

`make types` after the merge left both generated files equal to their merged copies. `scripts/check_prod.sh` and the four tests of the demo needed nothing: `main` had not changed them, and they hold the 55 steps `main` has and this piece's four after them. The eighth tab merged into `c1`'s shell and its browser files by itself; `c1`'s photographs end at `27`, and this piece's are `28` and `29`.

**4. What else was found.**

- With `c1` on `main`, what this piece leaves undone shows more: the close agent's runs are not on the Agents page, and the seven proposals of a close lead to the audit log from the Work page (`server/work/items.py`, `page_of`), where the other three agents' lead to the page they are decided on. This piece's table forbids both files. See item 5 under "For the founder to decide".
- The session's working directory was reported as another piece's checkout while the join was made. Nothing was read or run there: every command of the join ran in this worktree.

**5. The gates after the join**, from a clean state at `8504f5f` with a clean working tree, `ANTHROPIC_API_KEY` exported empty, the default of 4 workers, and another piece's gate running in its own Compose project at the same time. For comparison, `main` at `6961723` has 2,085 server tests, 393 screen tests in 28 files and 33 browser tests.

| Command | Exit | Time |
|---|---|---|
| `make down` | 0 | 4 seconds |
| `git clean -Xdf -- server web` | 0 | under a second |
| `docker compose --profile tools build --no-cache` | 0 | 97 seconds |
| `make up` | 0 | 22 seconds |
| `make check` | 0 | 1,476 seconds |
| `make check-prod` | 0 | 209 seconds |
| `make check-years SCALE=small` | 0 | 171 seconds |
| `make down` | 0 | 3 seconds |

- `make check` printed `server tests: 2139 collected, 2110 passed side by side, 29 passed one after another`: 54 more than `main`'s 2,085, one of them among the 29, this piece's test of two runs at once. No test failed side by side, and none was run a second time. Then **427 screen tests in 30 files**, 34 more than `main`'s 393 in two more files; the first run of the browser files, **33 passed**, as on `main`, from the 17 spec files under `web/e2e/` and no other; `scripts/check_close_desk.sh`, which printed `assoc-003 2025-01: prepared as number 1, 7 steps proposed` and, for the seed run again, that the steps wait; the close desk's own file, **1 passed**; and `scripts/check_close_desk_closed.sh`, with `all 52 checks hold`, `all 36 checks hold` and `January 2025 of assoc-003 was closed by an accountant, who approved each of the seven steps`. `var/look/` then held 29 photographs: `c1`'s 27, and `28` and `29`, and `28` was looked at again and is as before the join.
- `make check-prod`: 59 steps, each load ending `load_demo: all 59 steps ran`; **the three loads gained 25,790, 28 and 0 audit entries**, as before the join; **eleven proposals wait**; January 2025 of `assoc-003` is open with no match, no reconciliation and no bank's item; the browser's sign-in, 1 passed.
- `make check-years SCALE=small`: `4 shards: 3 associations, 72 months closed, 6 years closed`, `the summary holds`, and `assoc-002` run again executed 0 commands.
- No container was killed for memory, and no Docker setting was changed.

Not verified in the join: `make check-years SCALE=full`, which the founder's session runs; the waiting desk on the production stack, which was looked at before the join and not again; the hosted demo; and `make check JOBS=1`, which was not run.

**6. `main` merged once more, after the gates.** While the gates of `8504f5f` ran, `main` moved to `6f999e6`, which adds the tracing piece (`t1`): 17 files, `CLAUDE.md` among them, none of which this branch changes. It was merged into the branch as `cdcde1c`, with no conflict: what the merge changed here is exactly those 17 files, each as `main` has it. No gate was run on the result by this build, on the word of the founder's session: the clean gate, the production check and the full `make check-years` on that tree are the founder's session's. The gates recorded above are those of `8504f5f`, before this merge. The places the text proposed for `CLAUDE.md` names were looked for again in `CLAUDE.md` as `6f999e6` has it, and each still stands there word for word.

## One read of the desk's endpoint at full scale

`GET /api/associations/<assoc-003>/close-desk` over HTTP, as `accountant1@example.com`, against the development server with the full world loaded and January 2025 of `assoc-003` waiting (624 entries by the month's end, 60 statement lines, one preparation of seven pending steps). Five reads, one after another, in seconds: 0.182, 0.202, 0.175, 0.178, 0.167. The machine was busy with other builds at the time. Nothing holds the read to a time.

## The photographs

`make check` leaves two in `var/look/`, written by `web/e2e-close/close-desk.spec.ts`, each of the whole page at a window of 1440 by 960:

- `28-close-desk-waiting.png`: Gallagher Townhomes with **Close** marked; January 2025; the five conditions, three "Holds" in green and two "Stops the close" in amber; each account's card with the four figures under "After the prepared steps" and "In balance"; the numbers of its lines; the fee of 23.00 and the interest of 829.10 to record; and the card "January 2025, preparation 1", "Waiting", with its seven steps "Proposed" and the buttons "Approve and close" and "Reject".
- `29-close-desk-closed.png`: the desk after the press. February 2025 with "A bank statement of this month is not in." and "No statement for this month." under each account; under it the card of January, "Closed" in green, with seven steps "Approved" and no button.

Both were looked at. What was looked at beside them, by photographs of the build's own under `var/scratch/look/`, with the desk's endpoint answered by the scratch file and a real sign-in, at 1440 by 960 and at 390 by 844:

- **Waiting**: as `28`.
- **Out of date**: the amber pill "Out of date", the amber box with the sentence that the books changed, three steps "Approved" and four "Proposed", and "Reject" alone.
- **Needs a person**: the month's sentence "The books do not tie."; the first problem of the books under "The books tie", wrapped over two lines; an account "Out of balance by 29,100.00" in red; the table "Lines that match no rule"; an account with "No statement for this month."; the card "Needs a person" with its reason on the amber ground; and under it a card "Not used", in grey, with three steps "Approved" and four "Rejected".
- **Closed**: as `29`.
- **Not used**: a waiting card of number 2 above a grey card of number 1 with seven steps "Rejected".
- Nothing prepared, no open month, the rejection's form open, the desk as a manager sees it (the sentence "An accountant or an admin approves a close." and "Reject" alone), and the waiting desk under print media (no navigation, no card, nothing cut off).

At 390 by 844 the document is no wider than the window in every state (the scratch file measured it). The table of steps and the tables of lines scroll sideways inside their cards, as the other pages' tables do.

Three things were off and were fixed (`697ea25`): the step's number stood right-aligned in a wide column; at 390px a condition's words did not wrap, so its pill was cut off; and a photograph taken after a press at the page's foot drew the side navigation in the middle of the page.

**The demo's desk on the production stack.** After `KEEP=1 make check-prod`, a scratch browser file run in the development project's `e2e` service signed in at the stack's published port as `accountant1@example.com`, opened **Close** of Gallagher Townhomes by its tab, and found the card "January 2025, preparation 1", "Waiting", with seven steps "Proposed" and both buttons. It pressed nothing of the desk: its one request that was not a GET was the sign-in. Its photograph, `var/scratch/look/prod-waiting.png`, is byte for byte photograph `28`. The plain `make check-prod` after it removed the stack. No Compose command was issued on the `-prod` project but through `make check-prod`: the browser reached the stack through the port it publishes on the laptop, with Chromium told that the host `prod-app` is the laptop. For that, the one value `HA_PROD_PORT` was read from the worktree's `.env` into a shell variable; it was printed nowhere, and the run's output was shown with the number masked.

One thing is as it is: in a photograph of the whole page the side navigation is as tall as the window, 960px, and the page goes on beside nothing below it. That is the shell's navigation, which stays where the window is; the other photographs of the look are of the window alone and do not show it.

## Not verified

- **`make check-years SCALE=full`** was not run. The spec leaves it to the founder's session before the merge, since `server/world/replay.py` and `close_period.py` change. The small one passed.
- **The join with the three pieces built beside this one** was not tried: the lender piece's migration `0004`, on which this piece's `0005` or the other must be made to depend; `c1`'s row of links, its `RUN_KINDS` and its browser files; `g1`'s side-by-side tests, under which `test_close_real_commit.py` needs `serial`. Every count in this file is of this branch alone.
- **The hosted demo** was not touched, deployed or looked at. What a release does with the four new steps was seen on the laptop's production stack and on the small world only.
- **The time of a read of the desk** was measured once, by five reads on a busy machine, for one association and one month. Nothing holds it to a time, and no association with more than 60 statement lines in a month was read.
- **The look** was judged from photographs of Chromium, at 1440 by 960 and 390 by 844 and under print media. No other browser, no screen reader and no real sheet of paper. The states other than waiting and closed were photographed with the endpoint answered by a scratch file, not by books brought to that state.
- **The first load's gain before this piece**, 25,120, is this run's 25,790 less the 670 entries of the four steps. `make check-prod` was not run on `main` here.
- **A break of the migration's checks, of the two scripts and of the desk's browser file** was not made (see "Deliberate breaks").
- Of the specs the brief lists, `m1-4`, `m1-5` and `h2` were read by their headings and through the code they describe, and `m1-7` and `d1` in the parts this piece touches.

## Text proposed for `CLAUDE.md`

`CLAUDE.md` is not this build's to change. Each item gives where the text goes and the text. The places were read again in `CLAUDE.md` as `main` has it at `6961723`, after `c1` and `g1` changed its rows and rules: every sentence quoted below as the place still stands there word for word. The row of `make test` needs nothing from this piece: its one test that holds a thread blocked for a second is marked `serial`, as that row asks.

**1. The paragraph of the current specs**, after the sentence on the board report agent ("It proposes and no more, whatever it scored."):

> The fourth is `docs/specs/m4-5-1-close-desk.md`, the first piece of the month-end close assistant: a runner that is code and calls no model works out the steps that close an association's earliest open month and proposes each one, and an accountant or an admin approves them in order on the close desk, with one press. It has no golden file and no eval, since it calls no model.

**2. The row of `make check`.** For "then `scripts/check_board_report.sh`, then the Playwright tests in the `e2e` service." read:

> then `scripts/check_board_report.sh`, then the Playwright tests in the `e2e` service, then `scripts/check_close_desk.sh`, then the close desk's own browser file, alone, then `scripts/check_close_desk_closed.sh`.

The sentence on `make check JOBS=1` that `g1` put after it stands as it is. After the sentence that ends "and reads that the company holds that one draft with its proposal waiting.", a new sentence:

> The seventh and the eighth run after the browser tests, which meet a world in which `assoc-001` alone has books: the seventh replays the events of `assoc-003` through January 2025, adopts its budget for 2025, takes in its two bank statements with `manage.py import_statements` and prepares the month's close with `manage.py seed_close_desk`, seven steps that are each proposed by the close agent and wait; runs the seed again, which must execute nothing; and reads that the company holds that one preparation and that nothing of the close is carried out.

For "as the admin they follow the eight links of the side navigation and the tabs of that association" the words stand; the tabs are eight since this piece. The twenty-seven photographs and the five runs of the three agents that the sentence names since `c1` stand too: this piece's two photographs are its own file's, and its agent has no run on the Agents page. After the sentence on the six files named `zz-…`, a new one:

> After them, and after the seventh script, the close desk's own file, `web/e2e-close/close-desk.spec.ts`, run by `web/playwright.close.config.ts`: as an accountant it reads the desk of `assoc-003` against the month's two statements in the world's files, closes January 2025 with one press, which sends seven approvals and nothing else, finds the month reconciled and closed on the bank's page and the trial balance, and photographs the desk as `28` and `29`. The eighth script then checks that month's books and statements against the two oracles and reads that an accountant closed it.

At the end of the row, for "beside one board packet of that month, made with a changed report." read:

> beside one board packet of that month, made with a changed report, and January 2025 of `assoc-003` closed from the close desk by an accountant, with its budget for 2025 adopted and one preparation of the close agent, its seven steps approved.

**3. The row of `make check-prod`.** For "that exactly four proposals wait, the invoice's, the draft of a lender questionnaire and the packets of two drafted board reports" read:

> that exactly eleven proposals wait, the invoice's, the draft of a lender questionnaire, the packets of two drafted board reports and the seven steps of a prepared close

and after "each by the stand-in, each with its proposal waiting;" add:

> and that January 2025 of `assoc-003` is open and holds the one preparation of the demo's last step, `prepared`, number 1, its seven proposals pending in the order of the steps, with no match, no reconciliation and no bank's item in that association's books;

**4. The paragraph of one-off commands.** After the sentences on `load_demo --steps`, for "and `--steps 53` what it held before it gained its two drafted board reports; without `--steps` every step runs." read:

> and `--steps 53` what it held before it gained its two drafted board reports, and `--steps 55` what it held before it gained its month at the close desk; without `--steps` every step runs.

And at the paragraph's end:

> `manage.py import_statements --dir D --association A --period YYYY-MM` takes in a month's two bank statements of a replayed association, under the keys `reconcile_month` gives them, and nothing after: no line is matched, no fee or interest recorded and no account reconciled. Run again it executes nothing, and `reconcile_month` run after it finds both taken in. `manage.py seed_close_desk --dir D --association A --period YYYY-MM` prepares the close of one named month of a loaded world, by the close agent's own code, which calls no model: each step is proposed and waits. It writes nothing and exits 0 where `match_bank_statement`, `reconcile_bank_account` or `close_period` is at `auto` anywhere, where one of the four commands is at `off` for the association, and when the month's steps still wait, the month is closed or not the next to close, a statement is not in, or the month is logged already as needing a person; it prepares a month again once its steps were rejected. It is the demo's last step, and `make check` runs it on the development database in `scripts/check_close_desk.sh`. `manage.py prepare_closes --company C` does the same for the earliest open month of every association of a company that has a ledger.

**5. A new section, after "Report rules":**

> ## Close rules
>
> 1. Code works the steps out, the agent proposes them, a person approves, and each command of the ledger still decides for itself. The close agent calls no model.
> 2. The agent proposes and no more. Its runner does not start while `match_bank_statement`, `reconcile_bank_account` or `close_period` is at `auto` for agents anywhere, and a call of it that ends anything but `proposed` rolls the month back and stops the run. Nothing of this agent runs one of the four commands as the system actor.
> 3. What stops a close has one rule, `close_conditions` of `server/ledger/commands/close_period.py`. The handler refuses with the first condition that does not hold, and the desk and the runner ask it through the module. Whoever adds a check to the close adds it there.
> 4. A statement line's place is read with `journal_lines_for` and `accounts_for` of `server/ledger/bank.py`, in line order, as `match_bank_statement` reads it, and what a preparation has come to has one rule, `preparation_state` of `server/agents/close_api.py`. A test holds the figures the sheet works out ahead to the ones `reconcile_bank_account` stores.
> 5. A step is carried out by the person who approved it, through the ledger's own command, in a request and a transaction of its own. An accountant or an admin approves a close; a manager may reject one. A close can stop part of the way: the steps before a refusal stay, and are right by themselves.
> 6. A preparation is never changed or deleted. A month is prepared again, under the next number, only when no step of an earlier preparation of it still waits.
> 7. `figures_sha256` holds no count of places, and the bank's items are not among `entries`: carrying a step out leaves the hash as it was. Whoever adds a value to what is hashed keeps that so, and a test holds it.
> 8. The close desk's endpoint reads. It writes no row and no audit entry and takes no lock.
> 9. The browser files under `web/e2e/` meet a world in which `assoc-001` alone has books. The desk's month gets its books after they have run, and the desk's own browser file stands in `web/e2e-close/`; a test holds it there. A browser file that needs that month goes there too.

**6. Hosting rule 4.** For "then the command of the sixth, twice, two drafted board reports." read:

> then the command of the sixth, twice, two drafted board reports, then the four commands of the seventh, a month of a third association that waits at the close desk.

**7. Look rule 10**, as the spec gives it:

> The look is judged by eye, from the photographs `web/e2e/zz-look.spec.ts` and the close desk's own browser file write to `var/look/`. No test compares pictures.

**8. Work rule 3** needs no new words, and names what this piece leaves undone. As `c1` wrote it, a new agent's runs are one more name in `RUN_KINDS`, and where its draft waits as a proposal the page that proposal's work item leads to is in `server/work/items.py`. This piece adds neither, as its spec's known limits say and its table forbids: the close agent's runs are not on the Agents page, and each of the seven proposals of a close is an item of "Proposals to decide" that leads to the audit log, not to the close desk. A piece after this one adds the kind and the page.

## `docs/hosting/railway.md`, changed in the join

`main` holds `c1`, so the file is this piece's to change (`4ccb386`). The two lines that quote a load's last line quote `all 59 steps ran`, which `server/world/tests/test_hosting_procedure.py` holds. The sentence on what the demo has gained since its figures were recorded names the four steps and their 670 commands. The paragraph on the release that carries new steps says what these four load, and what every later release does with them: it replays the month's events as replays, prepares nothing while a step still waits or once the month is closed, and prepares the steps still needed again where a visitor rejected those that waited. "How to see that it worked" has a thirteenth line, the month that waits under **Close** of Gallagher Townhomes, marked as tried on a laptop on the image a host runs and to be checked after the first release that carries it. Nothing was added about the host.

## For the founder to decide

1. **The router's two lines** in `server/homeagent/api.py`, where the spec's table says one (deviation 1).
2. **The comparison taken out of `preparation_state`** (deviation 2): the rule makes three comparisons for the spec's four causes, and a test holds the fourth.
3. **The migration's place**, settled in the join: `0005_close_desk` depends on `0004_questionnaire_draft_calls`. It is not changed again once it is on `main`. A database that applied `0005` before `0004` is refused by `migrate`; only this branch's own development database was one, and it was discarded.
4. **`serial` for `server/agents/tests/test_close_real_commit.py`**, done in the join.
5. **`RUN_KINDS` and the work items.** `main` now holds `c1`, and this piece's table still forbids `server/agents/api.py` and `server/work/`: the close agent's runs are not on the Agents page, and each of the seven proposals of a close leads to the audit log from the Work page, where the three other agents' proposals lead to the page they are decided on. A small piece of its own.
6. **The hosted demo.** A push of `main` with this piece deploys it: the release executes the four new steps once, and eleven proposals then wait there.
7. **A manager cannot approve a close.** The page says so; changing it is a change to the ledger's roles.

## Merged

Merged into `main` on 2026-11-28 as the merge of `9eff4ec`, by the founder's session, on the user's word of that evening that each of the four waiting pieces is merged as it passes the founder's session's checks. The merge changes no file of the branch: `git diff 9eff4ec` against the merge is empty, so the tree that was checked is the tree on `main`.

**The founder's session's own checks, on `9eff4ec`:**

- Fourteen breaks, one at a time, each restored. Twelve through the close's own tests, the ledger's tests of the close and the tests of the registry, all caught: a month prepared while a command is at `auto`; a month prepared where agents are switched off; a month prepared again while steps wait; a step that was carried out not stopping the run; "needs a person" logged on every run; changed figures leaving a preparation "waiting"; a rejected step leaving it "waiting"; a month closing before an earlier one; a month closing with a bank account not reconciled; a month closing with books that do not tie; the sheet's difference adding the outstanding payments; an agent allowed to log its own preparation. Two through the page's tests, both caught: a manager offered **Approve**, and **Approve** offered for a preparation that is out of date.
- The gate from a clean state, with `ANTHROPIC_API_KEY` exported empty: `make check` exit 0 in 1,431 seconds. `server tests: 2196 collected, 2167 passed side by side, 29 passed one after another`; 427 Vitest in 30 files; 33 Playwright and then 1 for the close desk; the tree unchanged after it.
- `make check-prod`: exit 0 in 199 seconds, with 59 steps and the three loads gaining 25,790, 28 and 0 audit entries; and again on `main` after the merge.
- `make check-years`, full: exit 0 in 1,673 seconds. Every association's 24 months and two years closed and verified, and the second run of `assoc-002` executed no command. The piece changes `server/world/replay.py` and `close_period.py`, which is why the full proof was run.
- The edits to existing tests are counts brought to what the piece adds (59 steps for 55, eight tabs for seven, 22 routes for 21, nine control commands for eight, seven commands of the agents for six, one more command of the fixture) and the names of the new steps in the demo's tests. No assertion was taken out without its like put in its place.

**Settled by the founder's session, of what the build left to decide:** the router's two lines stand; the comparison taken out of `preparation_state` stays out, since a test holds the fourth cause; a manager cannot approve a close, as the ledger's roles have it.

**What stays open, for a later piece:** the close agent's runs are not on the Agents page, and each of the seven proposals of a close leads to the audit log from the Work page and not to the desk. `docs/specs/m4-5-1-close-desk.md` still describes the page with its own links and name line, which the piece that puts a header on every association's page takes away at its merge.

`CLAUDE.md` takes the twelve places of "Text proposed for `CLAUDE.md`" with this merge.
