# Clean-up piece 1: the three agents in view, and small repairs, progress

Spec: `docs/specs/c1-agents-in-view-and-small-repairs.md`. Branch: `c1-agents-in-view-and-small-repairs`, cut from `main` at `d080b0d`. Built in one run by one agent, in its own worktree, `homeagent-c1`, with its own two Compose projects, `homeagent-c1` and `homeagent-c1-prod`. No other checkout was read, no website was opened, and nothing calls a model: `ANTHROPIC_API_KEY` was exported empty in the shell before every command. Choices the spec left open are in `docs/decision-logs/0049-c1-choices.md`.

## Steps

- 2026-11-28: Read the brief, `CLAUDE.md`, the spec, decision log `0047`, `docs/specs/m2-2-work-in-view.md`, `docs/progress/m2-2-work.md`, the end of `docs/progress/join-three-pieces.md`, `docs/specs/d1-look-of-the-screens.md`, "The join with `main`" in `docs/progress/m4-agent-4.md`, `docs/specs/m0-foundations.md`, the rules of `docs/specs/m1-ledger.md`, and the code the spec names. What was read whole and what in part is under "Not verified".
- 2026-11-28: `make up` in this worktree's own project: the images built, the stack healthy.
- 2026-11-28: `_AFTER_CURSOR_SQL` is `AFTER_CURSOR_SQL` in its four places, with the test that reads the vendor module's imports. Commit `e74d369`.
- 2026-11-28: The runs of the two newer agents in `server/agents/api.py`, with `server/agents/tests/test_runs_kinds.py`, and the edits rule 4 lists in `test_runs_api.py`. The eight new tests passed at their first run. Commit `58f5140`.
- 2026-11-28: The two targets and `questionnaire_id` in `server/work/`, with the test in `test_items.py`. Commit `604636e`.
- 2026-11-28: The demo's six runs and its two associations' proposals, in `server/agents/tests/test_runs_demo.py`: one load, 26 seconds. Commit `de1ea5f`.
- 2026-11-28: The hosting procedure, six places, and `server/world/tests/test_hosting_procedure.py`. Commit `8d3fda9`.
- 2026-11-28: `make types`: `web/openapi.json` and `web/src/api/schema.d.ts`, in a commit of their own, `7810af5`. With the new types and no screen changed, `tsc` refused two places of the tests: `Work.test.tsx:40`, the helper rule 4 names, and `AgentRuns.test.tsx:488` (decision log `0049`, item 20).
- 2026-11-28: The Work page's two addresses (`7c78a01`), the Agents page for three kinds with the six constants exported (`6d7a846`), and the row of links with `ROUTES` and its test (`2b41152`). 393 Vitest tests in 28 files passed at their first run.
- 2026-11-28: The world was built by the six check scripts of `make check`, and every browser file was run against it, in the order of the names: 32 passed and 1 failed, a new one, on a figure of its own that was stricter than the spec and than a browser can meet (see "Deviations"). Put right, the four changed files pass.
- 2026-11-28: The photographs were looked at, with scratch photographs of the row enlarged, of the two runs at 390 by 844 and 820 wide, and of runs the world does not hold. Two things were put right from them (see "What the photographs changed"). Commits `a1ec2f4` and `d52adf1`.
- 2026-11-28: Two additions to the server's tests, each for a break that would not have been caught: the cursor where one table alone has runs left, and a report's agent read from its proposal. Commit `97d1b59`.
- 2026-11-28: The deliberate breaks, 58, one at a time, each put back. One was caught by no test, and a test was added for it: see "Deliberate breaks". Commit `9acf96b`.
- 2026-11-28: Decision log `0049`, and this file. This file was written at the end and not as the work went: while the breaks ran, the script that makes them stops unless the working tree is as committed, so the notes were kept under `var/scratch/` until then.
- 2026-11-28: The two gates from a clean state: see "The two gates".
- 2026-11-28: After the founder's session read the report and made seven breaks of its own, of which one was caught by no test: three tests of a call of the agent that the action layer refused, one for each kind of run, and that break made again for each kind. See "After the founder's session's check". Commit `e6bbdc9`.

## What the photographs changed

- **A hairline of the shade under its cover.** At 390 wide the row of links is 39.5px tall. Enlarged eight times, an end of the row showed a line of the shade, a part of a pixel tall, along the row's foot under the cover: Chromium draws what moves with the links a part of a pixel shorter than the row's box. A taller cover is cut at the same place and changed nothing. A shade now stops a pixel short of the row's top and of its foot (`12px calc(100% - 2px)`), and the hairline is gone at 390, 600 and 860 wide, at scales of 1, 2, 3 and 8. The spec says each of the four backgrounds is as tall as the row: decision log `0049`, item 15.
- **A run that names no agent.** With no second heading the tinted box stood against the title. It stands 18px under it now (`h1 + .run-trigger`), as the list stands off from the title: item 16.

Looked at and left as it is, because the rule is not this piece's to change: see "For the founder to decide", items 4 and 5.

## Edits to existing tests

Every changed line of an existing test, one to a line, with the line it had on `d080b0d`, the commit the branch was cut from. For `test_runs_api.py`, `support.py`, `Work.test.tsx`, `AgentRuns.test.tsx` and `zz-work.spec.ts` that is also the line on `2f429c4`, which the spec's rule 4 counts by; `Shell.test.tsx`, `styles.test.ts` and `zz-look.spec.ts` gained lines at the board report agent's merge. Each is a change rule 4 lists. No assertion was removed or made weaker, no test was skipped or deleted, and no timeout, threshold, snapshot or suppression was touched.

1. `server/agents/tests/test_runs_api.py:121-122`: the card's `no_claim` says seven runs, four codings made by the runner and the fixture's three, one of each kind, where it said five runs, all of the one kind there is.
2. `server/agents/tests/test_runs_api.py:126`, four lines added after it: the ids of the fixture's two other runs, its board report draft and its questionnaire's draft, with a comment.
3. `server/agents/tests/test_runs_api.py:132`: the comment says the fixture's three follow the four, where it said the fixture's coding.
4. `server/agents/tests/test_runs_api.py:136-137`: the whole list's ids end with the fixture's three, and its outcomes with `needs_person`, `finalized`, `needs_person`: the fixture's two drafts are runs now.
5. `server/agents/tests/test_runs_api.py:149`: the fixture's coding is the list's seventh item, where it was the fifth.
6. `server/agents/tests/test_runs_api.py:167`: the comment says eight runs.
7. `server/agents/tests/test_runs_api.py:169`: the whole list holds 8 runs, where it held 6.
8. `server/agents/tests/test_runs_api.py:184`: two to a page they come in 4 pages, where they came in 3.
9. `server/agents/tests/test_runs_api.py:433`: each role's list holds 7 runs, where it held 5.
10. `server/agents/tests/test_runs_api.py:467`: the other company's list holds its fixture's three runs, where it held its one coding.
11. `server/work/tests/support.py:92`, one line added after it: the helper `target` writes `questionnaire_id` as null. Rule 4 names the helper by its first lines, 85 and 86.
12. `web/src/pages/Work.test.tsx:45`, one line added after it: the helper `target` writes `questionnaire_id` as null. Rule 4 names it by its first line, 39.
13. `web/src/pages/Work.test.tsx:563-566`: the test's card and name say eight addresses; the card names the questionnaire among what an address may lack, and says that no browser test meets the two new links.
14. `web/src/pages/Work.test.tsx:571`, one line added after it: the target every address is made from holds a questionnaire's id as well, so that the six addresses that existed are held to leave it out.
15. `web/src/pages/Work.test.tsx:590`, added after it in the same test: the two new addresses, each twice.
16. `web/src/pages/AgentRuns.test.tsx:488`: `fields.trigger?.subject === null` is `fields.trigger?.kind === "invoice_email" && fields.trigger.subject === null`. `tsc` refuses the first, since a trigger is one of three shapes now. The stubs and what the test checks are as they were (decision log `0049`, item 20).
17. `web/src/shell/Shell.test.tsx:15`, two lines added after it: a made-up run's id, with a comment.
18. `web/src/shell/Shell.test.tsx:41`: the comment says twenty-one routes, where it said seventeen.
19. `web/src/shell/Shell.test.tsx:85`, five lines added after it: `ROUTES` gains `/today`, `/work`, `/agents` and a run's address, with a comment.
20. `web/src/styles.test.ts:261`, two lines added after it: the pair `--text` on `--faint`, with a comment.
21. `web/src/styles.test.ts:276`: the card says seventeen pairs, where it said sixteen.
22. `web/e2e/zz-work.spec.ts:44-45`: the card says the five runs of the three agents, and what fails when the list is not those five with their agents' names in order.
23. `web/e2e/zz-work.spec.ts:180`: the comment says five runs, newest first, and whose.
24. `web/e2e/zz-work.spec.ts:186`: the list holds 5 runs, where it held 3.
25. `web/e2e/zz-work.spec.ts:187`, two lines added after it: the list of the agents' names begins with the board report agent's and the lender questionnaire agent's, before the invoice agent's three.
26. `web/e2e/zz-work.spec.ts:329`: at 390 by 844 the list holds 5 runs, where it held 3.
27. `web/e2e/zz-look.spec.ts:14`: the head comment says twenty-seven screens, the last two in a window of 390 by 844.
28. `web/e2e/zz-look.spec.ts:47`, four lines added after it: `NAMES` gains `24-agent-run-questionnaire`, `25-agent-run-report`, `26-links-start` and `27-links-end`.
29. `web/e2e/zz-look.spec.ts:322`, a test added after it, before the last: "photographs the runs of the two newer agents and the row of links".

Lines of an existing test file that are not a test's, added for the new tests of that file: imports in `server/work/tests/test_items.py` (after lines 10, 29, 31 and 44, and line 16), `web/src/pages/AgentRuns.test.tsx` (line 5, and after line 10) and `web/src/shell/Shell.test.tsx` (after line 7, and line 9), and one constant in `web/src/pages/Work.test.tsx` (after line 20). New tests were added to the files the spec's Testing Plan names.

Not changed, though they read the runs or the row: `web/src/look.test.tsx`, `web/src/pills.test.tsx`, `web/src/pages/Today.test.tsx`, `web/e2e/zz-navigation.spec.ts`, the existing tests of `web/e2e/zz-small-window.spec.ts`, `server/work/tests/test_access.py` with the test of the number of queries, and the tests of the bills and of the vendors. All pass as they are. The head comment of `web/e2e/zz-work.spec.ts` still tells of the inbox's three emails alone: rule 4 does not list it.

## Paths changed, against the spec's table

By `git diff --name-only d080b0d`:

| Path | The table's row |
|---|---|
| `server/agents/api.py` | the comment above `RUN_KINDS`, and from `RUN_KINDS` to the end of the runs' two endpoints; five imports at the head of the file. Nothing else above `RUN_KINDS`, and nothing of the drafted reports' endpoint, which stands after the runs' section as it stood |
| `server/work/items.py`, `server/work/api.py` | the two targets and `questionnaire_id` |
| `server/ledger/api.py`, `server/ledger/vendors_api.py` | the one name, in four places |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types`, in a commit of their own |
| `web/src/pages/AgentRuns.tsx`, `web/src/pages/Work.tsx` | as parts 1 and 2 say |
| `web/src/pages/Questionnaires.tsx`, `web/src/pages/BoardReports.tsx` | `export` before six constants, and nothing else |
| `web/src/shell/Shell.tsx` | the row's position: `rowPositionFor`, and the shell's effect |
| `web/src/styles.css` | the row's backgrounds, in the block for windows under 900px; one rule for the box of a run that names no agent, with no colour |
| `server/agents/tests/test_runs_api.py`, `server/work/tests/support.py`, `web/src/pages/Work.test.tsx`, `web/src/pages/AgentRuns.test.tsx`, `web/src/shell/Shell.test.tsx`, `web/src/styles.test.ts`, `web/e2e/zz-work.spec.ts`, `web/e2e/zz-look.spec.ts` | the existing tests rule 4 names, as listed above |
| `server/agents/tests/test_runs_kinds.py`, `server/agents/tests/test_runs_demo.py`, `server/world/tests/test_hosting_procedure.py` | new: the test files the Testing Plan names |
| `server/work/tests/test_items.py`, `web/e2e/zz-small-window.spec.ts`, and the Vitest files above | new tests in the files the Testing Plan names |
| `docs/hosting/railway.md` | the six places |
| `docs/progress/c1-repairs.md`, `docs/decision-logs/0049-c1-choices.md` | new |

One path the table does not name by its name: `server/ledger/tests/test_vendors_names.py`, new. The Testing Plan puts C1-18 "beside the vendors' tests" and names no file; the vendors' own test file is not changed.

Not changed: `server/agents/questionnaire.py`, `questionnaire_model.py`, `models.py`, every migration, `server/agents/commands/`, `server/agents/management/`, `server/agents/lender_*.py`, the lender agent's tests and `lender_support.py`, `server/conftest.py`, everything under `docs/evals/`, `docs/progress/m4-agent-6.md`; `server/agents/report*.py`, `server/audit/`, `server/actions/`, `server/tenancy/`, `db/`, `scripts/`, the `Makefile`, both Compose files, both `Dockerfile`s, `server/world/` but for its one new test, `web/src/pages/Today.tsx`, `web/src/pages/InvoiceInbox.tsx`, `web/src/look.test.tsx`, `web/src/App.tsx`, `web/package.json`, `web/package-lock.json`, `server/pyproject.toml`, `server/uv.lock`, every spec and `CLAUDE.md`. No table, column, migration, command or write was added, and no font, image or icon file.

## The lines of `docs/hosting/railway.md` that changed

By the file's lines as they are now:

- Line 11, section 1: two sentences added after "and one board packet, of February 2025 of the first.", on the two lender questionnaires and the two drafted board reports.
- Line 14, section 1: "The invoice inbox, the lender questionnaire's draft and the two drafted reports show what a stand-in wrote, not a model."
- Line 147, section 6: `all 55 steps ran`, where it said 52.
- Line 156, section 6, a paragraph of its own after the three lines of "What each service needs": the demo has since gained three steps, which add ten commands to the first load, and no file records the memory or the megabytes with them.
- Lines 179 to 182, section 7: lines 9 to 12 of the list, as the spec words them.
- Line 184, section 7, a paragraph of its own: lines 9 to 12 are to be checked after the first release that carries them.
- Line 205, section 8: the paragraph "One release is not like the others" begins as the spec words it and quotes `all 55 steps ran`; its other sentences are as they were.

Nothing was added about the host. No sentence that begins "Found on" was changed: line 98, which quotes `all 12 steps ran`, is as it was, and the new test holds that.

## Test counts

For comparison, `main` runs 2,030 server tests, 371 screen tests in 28 files, 29 browser tests and 23 photographs. This piece adds 16 server tests, 22 screen tests and 4 browser tests, and four photographs: 13 server tests at the gates, and three more after the founder's session's check. The gate's own counts are under "The two gates".

| Layer | New | Where |
|---|---|---|
| The three kinds and what is no run; the list across the three tables; a report's agent; the one cursor; a questionnaire draft's run; a drafted report's run; the trails; a call of the agent that was refused, for each of the three kinds; one rule, one place; who may read, and that reading writes nothing (C1-1 to C1-8) | 12 | `server/agents/tests/test_runs_kinds.py` |
| Where a waiting draft's proposal leads (C1-11) | 1 | `server/work/tests/test_items.py` |
| The demo's six runs and its proposals' targets (C1-13) | 1 | `server/agents/tests/test_runs_demo.py` |
| The vendor module's imports (C1-18) | 1 | `server/ledger/tests/test_vendors_names.py` |
| The hosting procedure's number of steps (C1-19) | 1 | `server/world/tests/test_hosting_procedure.py` |
| The list for three kinds; a run of each new kind; every step in words; no agent, and text shown as text (C1-9, C1-10) | 11 | `web/src/pages/AgentRuns.test.tsx` |
| A waiting draft's row (C1-12); the eight addresses are in the existing test | 1 | `web/src/pages/Work.test.tsx` |
| Four routes more in the test of every route; `ROUTES` against `App.tsx`; `rowPositionFor`; nothing scrolled into view; the row with a layout (C1-14, C1-17) | 8 | `web/src/shell/Shell.test.tsx` |
| One pair more; the row's backgrounds (C1-16) | 2 | `web/src/styles.test.ts` |
| The row at the marked link; the row's backgrounds (C1-15, C1-16) | 2 | `web/e2e/zz-small-window.spec.ts` |
| The runs of the two newer agents (C1-20) | 1 | `web/e2e/zz-work.spec.ts` |
| Four photographs more (C1-21) | 1 | `web/e2e/zz-look.spec.ts` |

Each new test states its card: what it protects, when it fails, and what its passing does not show. A pytest test states it in its docstring, a Vitest or Playwright test in a comment above it.

## Deliberate breaks

After the tests passed, the piece's own code was broken on purpose in 58 places, one at a time, and each was put back. Each break is one exact replacement in one committed file, made by a script run in the `tools` service that stops unless its text is found exactly once; the script that runs them stops unless the working tree is as committed before a break and after it, and stops when a break does not apply. Before the run every break's text was counted in its file: each was there once. After a break of the server, 71 tests were run: `test_runs_kinds.py`, `test_runs_api.py`, `test_runs_demo.py`, all of `server/work/tests/`, the two tests of the vendors' names and of the hosting procedure, and the existing tests of the vendors, the bills, the drafted reports' endpoint and the questionnaires' endpoints. After a break of the screens, `tsc`, Biome and all of Vitest; after a break that needs a browser, all of Vitest and the four browser files `zz-small-window`, `zz-work`, `zz-look` and `zz-navigation`, on the world as the gate's scripts and browser files leave it.

57 were caught at once. One, s13, was caught by no test, and a test was added for it. The sixteen the spec names are s01, s02, s03, s05 and s06, s07, s08, s09, s10 and s11, s12 and s13, s15, s17, b01, b02, b04, w17, and s26.

**The server, 29.**

| # | The break | Caught by |
|---|---|---|
| s01 | A kind left out of the list: the drafted reports are not merged in | six tests of `test_runs_kinds.py`, two of `test_runs_api.py`, the demo's |
| s02 | The list in order inside each kind and not across them | the list's test and the cursor's in `test_runs_kinds.py`, two of `test_runs_api.py`, the demo's |
| s03 | A run lost at a page boundary: the cursor is the last row fetched, not the page's last | `test_the_list_is_paged_with_one_cursor_across_the_kinds`, `test_the_list_gives_the_runs_newest_first_and_paged`, the demo's |
| s04 | No cursor when one table alone has more than a page left | the demo's test alone, by its list paged one run at a time |
| s05 | A questionnaire's outcome taken from the draft alone, in the list | `test_the_list_holds_the_runs_of_every_kind_newest_first`, `test_a_runs_outcome_is_its_agents_own_state`, `test_the_list_gives_the_runs_newest_first_and_paged` |
| s06 | A questionnaire's outcome taken from the draft alone, in a run | `test_a_questionnaire_drafts_run_shows_what_the_record_holds`, `test_a_runs_outcome_is_its_agents_own_state` |
| s07 | An answer set aside counted as not found | `test_a_questionnaire_drafts_run_shows_what_the_record_holds` |
| s08 | A rejected proposal shown as done | the two tests of the new kinds' steps, and `test_a_run_shows_what_the_record_says_was_established` |
| s09 | A key matched by its beginning | `test_a_new_kinds_trail_holds_its_runners_entries_and_its_proposals` |
| s10 | Another company's questionnaire draft not refused: the check that it was found is dropped. The fence cannot be taken away from the app's code, so the request fails with 500 where 404 is due | `test_the_three_kinds_and_what_is_no_run`, `test_who_may_read_the_new_kinds_and_that_reading_writes_nothing` |
| s11 | The same for another company's drafted report | the same two |
| s12 | A report with no proposal given no agent where the company has one, in a run | the list's test, `test_a_drafted_report_names_its_proposals_agent`, `test_a_drafted_reports_run_shows_what_the_record_holds` |
| s13 | The same in the list: the agent is not looked up by the runner's name | **no test**, as the tests then stood: see below. Now `test_the_list_holds_the_runs_of_every_kind_newest_first` |
| s14 | A drafted report named by the company's agent of the runner's name, and not by its proposal's, in a run | `test_a_drafted_report_names_its_proposals_agent` |
| s15 | A questionnaire's proposal led to the audit log | `test_a_waiting_drafts_proposal_leads_to_where_it_is_decided`, the demo's |
| s16 | A drafted report's proposal led to the audit log | the same two |
| s17 | A target with no `questionnaire_id` | the same two |
| s18 | A target of the drafted reports names no association | the same two |
| s19 | What was done with the proposal is left out of the trail | the trail's test, the test of a questionnaire draft's run, and `test_a_runs_trail_holds_its_audit_entries_oldest_first` |
| s20 | Who finalized is named by the actor's type, also for a staff member | `test_a_questionnaire_drafts_run_shows_what_the_record_holds` |
| s21 | A step holds an answer's sentence | the same test, and the demo's |
| s22 | A drafted report's outcome is pending whatever was decided | `test_a_drafted_reports_run_shows_what_the_record_holds`, `test_a_runs_outcome_is_its_agents_own_state` |
| s23 | The kinds of `write_report` in the order of their names, not the report's | `test_a_drafted_reports_run_shows_what_the_record_holds`, the demo's |
| s24 | An id in upper case answered | `test_the_three_kinds_and_what_is_no_run`, `test_who_may_read_the_runs_and_what_is_not_one` |
| s25 | The row of another kind's table answered: a report's id is read from the codings | seven tests of `test_runs_kinds.py`, the demo's |
| s26 | The hosting file quoting 53 | `test_the_hosting_procedure_quotes_the_demos_number_of_steps` |
| s27 | The vendor module imports a private name again | `test_the_vendor_module_imports_no_private_name` |
| s28 | The list writes: it changes the row of the staff member who asks | `test_who_may_read_the_new_kinds_and_that_reading_writes_nothing`, `test_reading_the_runs_changes_nothing` |
| s29 | A run calls the runner's own lookup of its agent, which creates one | `test_the_list_holds_the_runs_of_every_kind_newest_first` |

**The screens, 19.** Under each, the tests of Vitest named failed. `tsc` also refused w09, and Biome also refused w05, w08, w10 and w11.

| # | The break | Caught by |
|---|---|---|
| w01 | A drafted report's outcome worded as the invoice inbox words it | `AgentRuns.test.tsx`, four tests |
| w02 | A questionnaire draft's outcome in the invoice inbox's pill | `AgentRuns.test.tsx`, five tests |
| w03 | One question written as "1 questions" | `AgentRuns.test.tsx`, "a questionnaire's draft that waits, with one answer set aside" |
| w04 | A count set aside shown at zero | `AgentRuns.test.tsx`, "a questionnaire draft's run shows its box, its steps and its trail" |
| w05 | The system named as the server names it | `AgentRuns.test.tsx`, "a questionnaire's draft that needs a person, finalized by the system" |
| w06 | A run with no agent draws an empty second heading | `AgentRuns.test.tsx`, "a run with no agent has no second heading" |
| w07 | A new kind's subject with a comma between its two values | `AgentRuns.test.tsx`, the list of every kind |
| w08 | A kind of statement shown as the server names it | `AgentRuns.test.tsx`, three tests |
| w09 | A rejected proposal of a new kind worded as approved | `AgentRuns.test.tsx`, three tests, one of them an existing one |
| w10 | The box of a questionnaire leaves out the home | `AgentRuns.test.tsx`, two tests |
| w11 | A lender's name set as HTML | `AgentRuns.test.tsx`, the test of text shown as text; `Today.test.tsx`, the page's source |
| w12 | A questionnaire's work item leads to the list of the questionnaires | `Work.test.tsx`, the eight addresses and the waiting draft's row |
| w13 | A drafted report's work item leads to the packets | the same two |
| w14 | The row's position leaves no room around the link | `Shell.test.tsx`, `rowPositionFor` and the row with a layout |
| w15 | The row's position rounded down towards its end, which cuts the link | `Shell.test.tsx`, `rowPositionFor` |
| w16 | The row is sent before its start | `Shell.test.tsx`, `rowPositionFor` |
| w17 | A route taken out of `ROUTES` | `Shell.test.tsx`, "ROUTES holds every route of App.tsx that draws a page in the shell" |
| w18 | A route added to `App.tsx` that `ROUTES` does not hold | the same test |
| w19 | The faint value made darker, so that a link's words over the shade fall short of 4.5 to 1 | `styles.test.ts`, the pair `--text` on `--faint`, and the first block's values |

**The browser, 10.**

| # | The break | Caught by |
|---|---|---|
| b01 | The row moved with `scrollIntoView` | `zz-small-window.spec.ts`, the row at the marked link; `Shell.test.tsx`, the test that nothing is scrolled into view and the row with a layout |
| b02 | The row not moved when the address changes: it is looked at once, when the shell is first drawn | `zz-small-window.spec.ts`, the row at the marked link; `Shell.test.tsx`, the row with a layout |
| b03 | The row not moved at all | the same two |
| b04 | The shade drawn above 900px | `zz-small-window.spec.ts`, the row's backgrounds; `styles.test.ts`, the row's backgrounds |
| b05 | The covers listed after the shades | the same two |
| b06 | The covers do not move with the links | the same two |
| b07 | One photograph not taken, the row at its start | `zz-look.spec.ts`, "leaves every photograph of the list in var/look". Vitest passed |
| b08 | The room taken from the wrong side, so that the marked link is cut | `zz-small-window.spec.ts`, the row at the marked link; `Shell.test.tsx`, two tests |
| b09 | The runs' list shows no agent's name | `zz-work.spec.ts`, both tests of the runs; `zz-look.spec.ts`, twice; `AgentRuns.test.tsx`, twice |
| b10 | The shades as tall as their covers | `zz-small-window.spec.ts`, the row's backgrounds; `styles.test.ts`, the row's backgrounds. Both read the sizes; neither sees the hairline itself |

**The one that showed a gap, and what was added.** Break s13 took the lookup by the runner's name out of the list, and every test passed: every page of runs the tests drew held, beside the month with no proposal, a drafted report whose proposal names that same agent, so the agent was among the page's agents anyway. `test_the_list_holds_the_runs_of_every_kind_newest_first` now also reads the list one run to a page, where that month stands alone. The break was made again and the test fails. Commit `9acf96b`.

**Two more that would not have been caught, found while the breaks were written and before they were run.** s04, for which the demo's test now pages its list one, two and four runs at a time: only there does one table alone hold what is left. And s14, for which `test_a_drafted_report_names_its_proposals_agent` was written. Commit `97d1b59`.

Not held by any test, by the look's own rule that the look is judged by eye: that the hairline is gone, and that the box of a run with no agent stands off from its title. Not broken on purpose, because they are held by a command and not by a test: a dependency added, and a path outside the spec's table changed. Both are shown by `git diff --name-only d080b0d`, under "Paths changed".

## The photographs

The twenty-seven are in `var/look/`, which git ignores. The four of this piece were each looked at, as an earlier run of the browser tests wrote them and again as the gate's own run did:

- `24-agent-run-questionnaire.png`, the whole page at 1440 wide. The side navigation with Agents filled; "Agents", and under it "Lender questionnaire agent"; the box on the primary tint, "A lender's questionnaire was taken in", "From Larkmoor Home Loans · 2025-03-10", "Taylor Homeowners Association · 0001"; a green "Finalized"; five steps, four with a tick on the green tint and "Propose the answers" with the warning sign on the amber tint, "Rejected by manager1@example.com on" the day; "3 Supported · 1 Needs confirmation · 1 Not found"; the line that says the steps are worked out from the record; and a trail of three.
- `25-agent-run-report.png`, the whole page at 1440 wide. "Board report agent"; the box, "A month was closed", "Taylor Homeowners Association · 2025-01"; a grey "Not used"; three steps, of which "Write the report" says "Cash · Result · Over budget · Over budget · Owners · Bills waiting" and "Propose the packet" is amber, rejected by the manager; and a trail of three.
- `26-links-start.png`, the window at 390 by 844 on the board. The row stands at its start: Today filled, then Work, Associations and Vendors, whole; at the row's right edge a narrow grey shade, darkest at the edge; no shade at its left.
- `27-links-end.png`, the window at 390 by 844 on the audit log. The row stands at its end: Lender questionnaires, Agents and Audit log, whole, with Audit log filled; at the row's left edge the shade, with the last letter of "Invoice inbox" over it; no shade at its right.

In scratch photographs, under `var/scratch/c1/`, which git ignores: the bar at 390 wide on each of the eight places, loaded afresh, with the marked link whole on each; the row moved by hand to its middle, with a shade at both edges; the row's four corners enlarged eight times at 390, 600 and 860 wide, before and after the shade was made shorter; both runs at 390 by 844 and at 820 wide, loaded afresh and after the window was made smaller; and, with made-up answers, a questionnaire's draft that waits with one answer set aside, one that needs a person, a drafted report that waits, one made as drafted, one that names no agent, and the list with all eleven pairs of a kind and an outcome and an empty cell for no agent. The browser that takes them has one weight of its own font, so nothing in them is bold.

What the scratch test measured of the row at 390 by 844, each page loaded afresh: the row is 366 wide and what it scrolls 831. It stands at 0 on the board, the work, the associations and the vendors, at 116 on the invoice inbox, at 288 on the lender questionnaires, at 372 on the agents and at 465, its end, on the audit log. The marked link ends 4.1, 4.4 and 4.7px inside the row's edge on the three in the middle, and 3.6px on the audit log: there the row cannot go on by the part of a pixel the function asks for.

## Proposed text for `CLAUDE.md`

`CLAUDE.md` is the founder's and was not changed. Proposed, against the file as it is on `d080b0d`:

- **In the paragraph that begins "The current specs are"**, after the sentence on the look of the screens: "A round of repairs to what is on `main`, the three agents' runs on the Agents page among them, is `docs/specs/c1-agents-in-view-and-small-repairs.md`."

- **In the row of `make check`**, the sentence that begins "Last, six files named" becomes:

  ```
  Last, six files named `zz-…`, which issue no command: as the admin they follow the eight links of the side navigation and the tabs of that association, read a packet under print media, open three screens at 390 by 844, hold the row of links there to the marked link on four places and after a link and the browser's Back, photograph twenty-seven screens into `var/look/`, which git ignores, find a vendor in the list of the vendors, hold its page to figures worked out from the world's files, and open the list and that page at 390 by 844 and under print media, and read the board of every association, the work of that association and the five runs of the three agents, the invoice agent's approved one, the lender questionnaire agent's and the board report agent's each with its steps and its trail, on a wide window and at 390 by 844.
  ```

- **Look rule 4** gains two sentences after "Below 900px the links of **Main** scroll sideways in the bar's own row.": "The row opens with the marked link wholly in view and moves to it when the path changes, by its own `scrollLeft` alone: where it stands is `rowPositionFor` of `web/src/shell/Shell.tsx`, and nothing there scrolls an element into view or moves the keyboard's place. Where the row goes on past an edge a shade stands at that edge, from the style sheet alone."

- **Work rule 3**, its last sentence, which says a new agent's runs are one more name in `RUN_KINDS`, could say what the name brings with it: "A new agent's runs are one more name in `RUN_KINDS` of `server/agents/api.py`, with its table in the list, its trigger, its steps, its runner's two keys for the trail and the rule of its outcome there, its words on the Agents page taken from the agent's own page, and, where its draft waits as a proposal, the page that proposal's work item leads to in `server/work/items.py`."

- **Work rule 2** could name the two newer rules beside an email's status: "a questionnaire's status and the outcome of a drafted report's run are in `server/agents/api.py`".

## Where the code differed from the spec's "Current State"

Nothing that changes what is built.

- The spec's lines are of `2f429c4`, and have moved as it says. The drafted reports' endpoint stands after the runs' section in `server/agents/api.py`, so "to the end of the runs' two endpoints" ends before it.
- Rule 4 names the two `target` helpers by their first lines, `support.py:86` and `Work.test.tsx:39`; the line each gained stands at 92 and 45. It names lines 125 to 126 of `test_runs_api.py`, which are as they were: four lines were added after 126. It names lines 44 to 46 of `zz-work.spec.ts`: lines 44 and 45 changed.
- C1-14's third case, a link from 741 to 831.375, is not the row's last link as a browser lays it out: at 390 by 844 "Audit log" stands from 737.3 to 827.4 in a row that scrolls 831. `rowPositionFor` gives 466 for it and the row goes to 465, so the link has 3.6px of room at the row's end and not 4. It is wholly in the window, which is what C1-15 asks.
- The spec's estimate was 16 server tests, 14 Vitest tests and 3 browser tests. There are 13, 22 and 4: several criteria share one server test, and the page's steps took more.

## Deviations

- **A shade is two pixels shorter than the row**, where the spec's part 3 says each of the four backgrounds is as tall as the row: "What the photographs changed", and decision log `0049`, item 15. Every criterion holds; C1-16 pins the attachments and the four gradients, not the heights.
- **A rule for the box of a run that names no agent** (`h1 + .run-trigger`), which the spec's table allows "if one is needed": item 16.
- **One line of an existing test of the Agents page was narrowed so that it compiles**: "Edits to existing tests", item 16.
- **A new browser test first asked more than the spec**: that the marked link stand 4px inside the row to a hundredth of a pixel. A row at its end cannot be moved by a part of a pixel, so the test failed on the audit log by 0.375px in the first run of the browser tests. It holds 3px now; "wholly in the window", which C1-15 asks, was never in doubt.
- **This file was not kept up to date as the work went.** It was written after the deliberate breaks, from notes kept under `var/scratch/`: the script that makes the breaks stops unless the working tree is as committed.
- **Two counts of lines of `.env` were printed**: how many lines are exactly the Compose project's name the brief states, and how many are the API key's line with nothing after it. Each printed the figure 1. No part of the file, no environment and no output of `docker compose config` was read or printed. The `e2e` service's lines of `docker-compose.yml` were read with the staff password's line masked.
- **The development database and the test database were built outside the gate**: the six check scripts and every browser file once, to have the world to photograph and to run the browser tests against; `scripts/test_db.sh` twice.
- **A temporary file was written under `web/e2e/` five times and removed each time, never committed**: `zz-scratch-c1.spec.ts`, which took the scratch photographs. It signed in as the admin, which writes a session, answered some requests itself with made-up values, and issued no command.
- **The harness named another checkout as the working directory** throughout, `/Users/vraghavan/homeagent/server/agents`. Every command was run in this worktree, by its full path. Nothing was read or run in another checkout.
- **Commands run on the host.** git, docker, make and a shell, and `grep`, `sed`, `awk`, `cut`, `sort`, `wc`, `head`, `tail`, `cat`, `ls`, `cp`, `rm`, `mkdir`, `chmod` and `date`, to read files and command output, to put the new section of `server/agents/api.py` in its place, and to move the scratch test in and out of `web/e2e/`. Every Python and Node command ran in a Compose service, the script that applies a break among them.
- **Scratch files** are in `var/scratch/` of this worktree, which git ignores: logs, the scripts of the breaks and their results, and the scratch photographs.
- **The trailer of the commits** is the brief's, `Co-Authored-By: Claude <noreply@anthropic.com>`. The harness suggested a trailer that names a model; the brief was followed. No git configuration was changed.

## Not verified

- **The gates on the commit that records them.** Both gates ran on `cf2e780`. The commit after it changes this file alone and was not gated.
- **`make check-years`.** Not run. The piece changes no command, no oracle and nothing of the replay.
- **The hosted demo.** Nothing was pushed, and the host was not touched. Lines 9 to 12 of the hosting file's section 7 are what the code and the small demo show; nobody has looked at a hosted copy.
- **The demo at full scale through the two endpoints.** C1-13 loads seed 1 at the small scale. `make check-prod` loads the full one and does not read the runs or the queue.
- **The sibling piece.** `docs/specs/m4-6-2-lender-second-reply.md` and its branch were not read. That this piece's tests pass after it is by following the Testing Plan: no test calls `log_questionnaire_draft`, an answer is set aside by a value with no source, and a questionnaire's draft that needs a person is the fixture's own or one whose scripted reply is `too_large`. It was not run against that branch.
- **The two new links of a work item in a browser.** After `make check` both drafts are decided. Vitest holds the addresses, the server's test and the demo's hold the targets.
- **A run whose proposal waits, in the world.** Seen with made-up answers in scratch photographs, and in Vitest; the world as `make check` leaves it holds none.
- **The row after the window is resized.** By the spec's known limit it is not moved. A scratch photograph taken after a window was made smaller shows the row at its start with the marked link out of sight.
- **The keyboard.** A link brought into view by the Tab key was not tried, and no photograph shows a link in focus over a shade.
- **Paper, another browser than Chromium, and a screen reader.** The runs' pages were not looked at under print media.
- **Widths between 390 and 900** but for 600 and 860 for the row's corners and 820 for the two runs.
- **A large company.** The number of queries of the list is held for two pages; how long the list or a trail takes on a large audit log was not measured.
- **Two rows of different tables written at one microsecond.** No test makes such a pair.
- **The other photographs of the gate's run** than the four of this piece and `17-agents`.
- **What was read in part.** Read whole: the brief, `CLAUDE.md`, the spec, decision log `0047`, `docs/specs/m2-2-work-in-view.md`, `docs/progress/m2-2-work.md`, `docs/specs/d1-look-of-the-screens.md`, `docs/specs/m0-foundations.md`, `docs/hosting/railway.md`; `server/agents/api.py`, `models.py`, `questionnaire.py`, `report.py`, `server/work/items.py` and `api.py`, `server/audit/api.py`, `server/conftest.py`; the tests `test_runs_api.py`, `lender_support.py`, `report_support.py`, `test_lender_api.py`, `test_report_api.py`, `test_report_demo.py`, and of the work `support.py`, `conftest.py`, `test_items.py` and `test_access.py`; `AgentRuns.tsx`, `Work.tsx`, `Shell.tsx`, `App.tsx` and their tests, `styles.test.ts`, `web/src/test/helpers.tsx`; `zz-small-window.spec.ts`, `zz-work.spec.ts`, `zz-look.spec.ts` and `zz-staff.ts`. Read in part: `docs/progress/join-three-pieces.md` (from the photographs to the end), `docs/progress/m4-agent-4.md` (the join), `docs/specs/m1-ledger.md` (its rules), `docs/specs/m4-6-lender-questionnaire.md` and `docs/specs/m4-4-board-report-agent.md` (searched for what they say of finalizing, of a draft's states and of the pages' words), `server/ledger/api.py` and `vendors_api.py` (the bills' lists and the imports), `server/world/demo.py` (its head), `web/src/styles.css` (its first 400 lines and from the work's pages to its end), `Questionnaires.tsx` and `BoardReports.tsx` (their constants, and the line that says who finalized), `test_lender_runner.py` and `test_lender_demo.py` (their heads), `actions/tests/world.py` and `agents/tests/support.py` (the helpers used). Not read: the other tests under `server/agents/tests/` and `server/work/tests/`, `web/src/pages/Today.tsx`, `InvoiceInbox.tsx`, the other pages and the other browser files. None of those is changed, and every test of them passes.

## For the founder to decide

1. **The text for `CLAUDE.md`** above.
2. **A shade two pixels shorter than the row** (decision log `0049`, item 15). If the spec's words are to stand, the shades go back to `12px 100%` and a hairline of the shade shows under the cover at an end of the row at 390 wide, on a screen with more than one pixel to a point.
3. **The rule for the box of a run that names no agent** (item 16), and that the lines of the two new boxes are set as an email's subject is (item 14).
4. **The runs' list on a telephone.** The table keeps a least width of 40rem and scrolls inside its card, and an agent's name and a time do not wrap, by the rules of the three screens. With "Lender questionnaire agent" and a subject of two parts, at 390 by 844 a subject takes four or five lines and the outcome stands to the right of the card's edge until the table is moved. The rules of `.runs` are not this piece's to change. A wider least width would do.
5. **A step's result on a telephone.** The first column of a run's steps keeps its words on one line, so at 390 by 844 the result has some 120px: "Rejected by manager1@example.com on 2026-11-28" takes four lines and breaks the address inside a word. That is the rule the invoice agent's run had; the two newer kinds have longer results.
6. **The row is not moved when the window is resized**, by the spec's known limit. Seen in a scratch photograph.
7. **One month, two items**, as found at the board report agent's join: by that join's record, December 2025 of Boone Townhomes is counted twice in the demo, as a proposal to decide and as a packet to make. This piece changes no count, and the board was not counted again here. What it changes is where the first of the two leads: the proposal to the drafted reports, while the packet to make leads to the packets, as it did. Nothing else was found about it.
8. **A link's words for an item of no association.** The Work page names such a link "Invoice inbox" for the inbox and "Audit log" for everything else. A proposal that led to a questionnaire and had no association would be named "Audit log". It cannot be today: both drafts' proposals carry their association.
9. **The merge with the lender piece.** Both pieces have `make types` write `web/openapi.json` and `web/src/api/schema.d.ts`: whoever merges second runs `make types` again. This piece reads `unusable` and the proposal's stored answers, and no field the lender piece adds.
10. **A hosted copy.** This piece adds no data and no step. After a push of `main` with it the demo's Agents page lists six runs, and the work of Taylor Homeowners Association three proposals whose links lead to the invoice inbox, to the questionnaire and to the drafted reports; lines 9 to 12 of `docs/hosting/railway.md`, section 7, are to be checked then.
11. **The head comment of `web/e2e/zz-work.spec.ts`** tells of what the world holds without the two drafts. Rule 4 does not list it, so it was left.

## The two gates

Both were run once, from a clean state, on `cf2e780`, the commit that holds everything but this section. The working tree was as committed before the first step and after each gate. `ANTHROPIC_API_KEY` was exported empty in the shell for every command. The commit after `cf2e780` changes this file alone: it adds this section and rewords three lines above, on the photographs, on the gates under "Not verified", and on the month counted twice.

**`make check`, from a clean state**, in this worktree's own Compose project, `homeagent-c1`, in this order and without `make reset`:

| Step | Result |
|---|---|
| `make down` | exit 0, in 4 seconds |
| `git clean -Xdf -- server web` | exit 0, in under a second |
| `docker compose --profile tools build --no-cache` | exit 0, in 44 seconds |
| `make up` | exit 0, in 25 seconds |
| `make check` | exit 0, in 3,392 seconds, which is 56 minutes 32 seconds |

Seven containers of other builds were running on the machine when this run began and twelve when the gate ended: the server's tests took 49 minutes where `main`'s record is 33, and the world's load 77 seconds where it is 53. No timing check failed, so none was run a second time, and nothing was measured on a quiet machine. What `make check` ran and counted:

- `make types` wrote `web/openapi.json` and `web/src/api/schema.d.ts`, and neither differed from its committed copy.
- ruff: `All checks passed!`, `435 files already formatted`. mypy: `Success: no issues found in 435 source files`.
- pytest: `2043 passed in 2940.75s (0:49:00)`: `main`'s 2,030 and this piece's 13.
- Biome: `Checked 96 files in 143ms. No fixes applied.` `tsc --noEmit`: no finding. Vitest: 393 passed in 28 files: `main`'s 371 and this piece's 22.
- `scripts/check_full_world.sh`: 22,294 commands loaded in 76.973 seconds and replayed in 15.892 on the second load; all 12 checks hold after each.
- `scripts/check_month_close.sh`: all 55 and all 37 checks hold for January and for February 2025, and in the last pass, which executed none of its 1,507 commands, all 55 and all 36 for each.
- `scripts/check_invoice_inbox.sh`: the file is the pinned one.
- `scripts/check_documents.sh`: both files are the pinned ones; 268 documents and 3,083 sections are in the database as written, both times.
- `scripts/check_lender_questionnaire.sh`: the file is the pinned one; one questionnaire `drafted` with its proposal, the other `not drafted: it is left for a person`.
- `scripts/check_board_report.sh`: `assoc-001 2025-01: drafted, proposal …`, then `skipped: it has a draft already`, then `one draft: January 2025 of assoc-001, drafted, with its proposal of make_board_packet pending`.
- Playwright: `33 passed (37.9s)`: `main`'s 29 and this piece's 4.
- The run left twenty-seven photographs in `var/look/`, `01` to `27`, each written by that run. The four of this piece and `17-agents` were looked at as that run wrote them: they show what "The photographs" says, and the agents' list its five runs.

**`make check-prod`**, on the same commit, under `homeagent-c1-prod`: exit 0, in 257 seconds.

- The three loads gained 25,120, 28 and 0 audit entries, each ending `load_demo: all 55 steps ran`. The first printed `assoc-001 2025-01: drafted, proposal …` and `assoc-002 2025-12: drafted, proposal …`, and each of the other two `skipped: it has a draft already` for the questionnaire and for both months. These are the figures of `main` after the board report agent's merge: this piece adds no step and no entry.
- `verify_ledger` held all 55 checks and `verify_statements` all 36 for January and February 2025 of `assoc-001` and for December 2025 of `assoc-002`; `verify_year_end` held all 6 for 2025 of `assoc-002`; 268 documents and 3,083 sections were in the database as written; the packet made once more was a replay.
- The database held what the script asks, line for line: the one packet, March 2025 of `assoc-001` open, `'pending proposals': 4`, the two lender questionnaires with the one draft and no answer sheet, and the two drafted board reports, each `drafted`, by `stand-in`, with a pending `make_board_packet`.
- The probe's five lines each said `probe: ok`, and `web/e2e/smoke.spec.ts` signed in through Chromium against the production image's built screens: `1 passed (1.5s)`.
- Afterwards no container and no volume of `homeagent-c1-prod` was left, the development project's three containers were running, and the working tree was as committed.

Then `make down`.

## After the founder's session's check

On 2026-11-28 the founder's session read the report, read every removed line of the existing tests against the list above, looked at photographs 24 and 27, and made seven breaks of its own on `f0098db`. Six were caught. One was caught by no test: with the key of the agent's own call, `lender-agent:<questionnaire id>`, taken out of the keys a questionnaire draft's trail is read by, every test passed. Where a draft has a proposal the agent's entry names it and is found by the proposal's id, so the key added nothing to any trail the tests drew; and C1-6's draft that needs a person is one whose request was too large to send, for which the agent is never called.

**What was added**, in `server/agents/tests/test_runs_kinds.py`, commit `e6bbdc9`. Tests alone: no line of the product changed.

- `test_a_refused_call_of_the_lender_agent_is_in_its_drafts_trail`. A scripted model sets `finalize_lender_questionnaire` to `off` for the association while it answers, with a reply that answers every question, so the lender agent's second piece will not ask for it again. The runner's call then ends `blocked_off`, as the runner's own code meets it, and the draft needs a person with the disposition `blocked`. The trail holds two entries, oldest first, each once: `Lender questionnaire agent`, `finalize_lender_questionnaire`, `blocked_off`; then `system`, `log_questionnaire_draft`, `executed`. The first names no proposal and is found by the key alone. The run's steps are the questions read, the month's figures read, and "Draft the questionnaire", flagged, with the reason `blocked_off`. A second questionnaire, drafted once the level is `suggest` again, has its own two entries and neither of these.
- `test_a_refused_call_of_the_board_report_agent_leaves_no_run`. For this kind such an entry cannot come to be. `_propose` of `server/agents/report.py` raises `RunStopped` for a call that ends anything but `proposed` (report rule 2), inside the transaction that would hold the proposal and the logging, and the action layer writes a call's audit entry in the caller's transaction: the month is rolled back whole, with no draft, no proposal and no entry. And a month that needs a person is one whose reply was no report, for which the agent is not called. So the agent's entry is there exactly when the proposal it names is, and the key finds nothing that the proposal's id does not. The test shows what does happen: with the level set to `off` while the model writes, the run stops with `ended blocked_off`; the association has no draft and no proposal; no audit entry holds either of the runner's two keys; and the list holds no run of it. The spec still has the trail read by that key, matched whole, and the same test holds it with an entry written by hand: for a month that needs a person, a command of the admin under exactly `report-agent:<association id>:2025-01` stands in the trail after the logging, and one under the next month's key does not. No run of the runner leaves such an entry, and the test's card says so.
- `test_a_refused_call_of_the_invoice_agent_is_in_its_codings_trail`. The same gap held for the invoice agent's runs, whose trail the same function reads: no test of `test_runs_api.py` draws a coding that was blocked. With `record_vendor_invoice` at `off` for the association the stand-in's coding is handed to a person, and its trail holds `Invoice agent`, `record_vendor_invoice`, `blocked_off`, and then `system`, `log_invoice_coding`, `executed`. The founder's session did not ask for this one.

**The break made again**, for each kind, at `e6bbdc9`, by the script of the other breaks, with 74 tests run after each and the working tree as committed before and after:

| # | The break | Result |
|---|---|---|
| s30 | The lender agent's key taken out of the keys of a questionnaire draft's trail | `1 failed, 73 passed`: `test_a_refused_call_of_the_lender_agent_is_in_its_drafts_trail` |
| s31 | The board report agent's key taken out of the keys of a drafted report's trail | `1 failed, 73 passed`: `test_a_refused_call_of_the_board_report_agent_leaves_no_run`, on the entry written by hand |
| s32 | The invoice agent's key taken out of the keys of a coding's trail | `1 failed, 73 passed`: `test_a_refused_call_of_the_invoice_agent_is_in_its_codings_trail` |

Each is caught by its new test and by no other, so before `e6bbdc9` none of the three would have been caught. With these the breaks are 61.

**`make test`**, on `e6bbdc9`, with `ANTHROPIC_API_KEY` exported empty:

- ruff: `All checks passed!`, `435 files already formatted`. mypy: `Success: no issues found in 435 source files`.
- pytest: `2046 passed in 2981.19s (0:49:41)`: `main`'s 2,030 and this piece's 16.
- Biome: `Checked 96 files in 119ms. No fixes applied.` `tsc --noEmit`: no finding. Vitest: 393 passed in 28 files.
- It took 3,009 seconds, by the first and the last write of its log.
- **Its exit status was not captured.** The line that ran it kept the status in a variable named `status`, which the shell that ran it, zsh, refuses to assign; the line stopped there, after `make test` had ended and before it wrote the status down. The log holds no line `make: ***`, and ends with Vitest's summary after pytest's. It was not run a second time.

`make check` and `make check-prod` were not run again: the commits after `cf2e780` change this file and one test file. The browser tests were last run on `cf2e780`.

**Decided by the founder's session on 2026-11-28**, on what "For the founder to decide" asks: the shade two pixels shorter than the row is accepted, and so is the rule for a run that names no agent (items 2 and 3); edit 16 to `AgentRuns.test.tsx` is accepted; the runs' list and a step's result at 390 wide, the row after a resize and the head comment of `zz-work.spec.ts` are left for a later piece (items 4, 5, 6 and 11); and at the merge the founder's session runs `make types` again where the lender piece's generated files meet this one's (item 9).

Then `make down`.

## Merged

- 2026-11-28: merged to `main` as `37eb566`, by the founder's word given ahead that the piece is merged once the founder's session's gate and checks pass. Before the merge the founder's session: read every line the piece removed from existing tests; looked at photographs `24` and `27`; and ran seven deliberate breaks of its own, of which one was not caught: with the lender agent's key taken out of a trail's keys every test passed, since a draft with a proposal finds the agent's entry by the proposal. The piece then gained a test of a draft whose agent's call was refused, for the lender agent, for the invoice agent, whose key had the same gap, and one that shows no such entry can come to be for the board report agent and holds its key all the same; the break made again is caught for each. The merge with the lender agent's second piece had no conflict, and `make types` on the result changed nothing. The founder's session's gate from a clean state on the merged `main`: `make check` exit 0 in 3,127 seconds, with 2,080 server tests, 393 screen tests in 28 files, 33 browser tests and 27 photographs. Two earlier starts of that gate stopped within twenty seconds, one in ruff and one in mypy, each on its cache folder under the bind mount while three new builds were starting beside it; mypy run by itself then found no issue in 436 files, and the third start ran through. `make check-prod` was run on the commit that holds this record. `CLAUDE.md` takes the text proposed above, the two sentences offered for work rules 2 and 3 among them.
- Accepted as built: a shade two pixels shorter than the row, the rule for the box of a run that names no agent, and the one line of `AgentRuns.test.tsx` narrowed so that it compiles.
- Left for later pieces: the runs' list and a step's result at 390 wide, which wrap badly with the longer names; the row of links after a window is resized; the head comment of `zz-work.spec.ts`; that a month whose drafted report waits is counted twice on the board; and, on the hosted copy, a look at lines 9 to 12 of section 7 of `docs/hosting/railway.md` after the first release that carries this piece.
