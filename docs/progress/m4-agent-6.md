# M4 agent 6: lender questionnaire drafting, progress

Spec: `docs/specs/m4-6-lender-questionnaire.md`. Branch: `m4-6-lender-questionnaire`, cut from `main` at `ee9c3fd`. Built in its own worktree and Compose project (`homeagent-m4-6`). Choices the spec left open are in `docs/decision-logs/0037-m4-agent-6-choices.md`.

The piece was built in two runs. In the first, with no API key in the worktree, everything but the live measurement was built and no live call was made. In the second, once the founder's session had said that rule 14's five conditions hold, four tests were added, the fixed text was tuned on `dev` over 45 live runs and six versions, and the one measurement on `test` was made with version 6. **The measurement failed**: 453 of 500 questions right, none wrong, 47 with no usable answer, and two planted lines counted as obeyed. So A6-24 is run and is not met. The build stopped there, as the founder's session had it: no hold-out set was run and nothing of `test` was read.

## Steps

- 2026-11-27: Read `CLAUDE.md`, the spec twice, decision log `0033`, `docs/specs/m4-1-invoice-agent.md` in full, `docs/specs/m2-1-governing-documents.md` in full, the parts of `docs/specs/m1-9-year-end.md` on the replay, the oracles and `prove_years`, the conventions and rules 7 to 12 of `docs/specs/m1-ledger.md` with its fourth slice, rules 1 to 6 and the conventions of `docs/specs/m0-foundations.md`, `docs/progress/m2.md` and `docs/progress/m1-child-9.md`, and the merged code the spec cites: all of `server/agents/`, the action layer, the documents app, the ledger's statements, the tenancy models, the portal's rule for an ownership of today, the replay, the two oracles, `prove_years`, `world/documents.py`, `world/mail.py`, the fixture, the fence test and the listing tests.
- 2026-11-27: The golden set. `server/world/params.py` gains `QUESTIONS_SEED_OFFSET` and `LENDERS` at its end. `server/world/questions.py`: the 49 kinds with their 147 wordings, taken from the spec's table by a script and not typed, the six planted lines, the draws, the figures from the two oracles and `world.json`, what is expected of each kind, and the file with its summary. `manage.py build_lender_golden_set`. On its first run for seed 1 at full scale the 160 lines of draws had the SHA-256 the spec pins, `dev` was for the ten associations the spec names in its order, `dev-01` and `dev-02` were the spec's, the counts by set were the spec's table, the questions on a fact that is none and on an amended fact were 7, 10 and 6 and 7, 5 and 6 in the measured sets and 2 and 1 in `dev`, and the 22 figures of `assoc-001` and its first home as of 2025-06-30 and the four of 2025-02-28 were those under "What the founder should see". 11 pytest tests in `world/tests/test_questions.py`, with no database.
- 2026-11-27: The tables and the commands. Three models and `server/agents/migrations/0002_lender_questionnaire.py`, applied, reversed and applied again on the development database; `receive_lender_questionnaire`, `finalize_lender_questionnaire` and `log_questionnaire_draft`, the last added to `CONTROL_COMMANDS`; `server/agents/datasheet.py` with the 22 figures; `server/agents/papers.py`, which asks the documents piece which section is replaced.
- 2026-11-27: What both agents use. `server/agents/model.py` keeps `AnthropicStructuredModel`, of which the invoice agent's model is now a subclass; the 107 tests of the agents app passed unchanged after the cut. The spend guard's default limit is 60 and it asks both tracked records. `LENDER_AGENT_MODEL` in the settings, `HA_LENDER_AGENT_MODEL` in `docker-compose.yml` and `.env.example`.
- 2026-11-27: The agent. `server/agents/questionnaire_model.py`: the request, the instructions `v1`, the schema, the stand-in. `server/agents/questionnaire.py`: the runner, the checks of a reply, the labels. Three endpoints in `server/agents/api.py`. `server/agents/lender_grading.py`, `lender_record.py` and `lender_eval.py`: the grading table, the tracked record and the eval. Four management commands: `draft_lender_questionnaires`, `seed_lender_questionnaires`, `eval_lender_agent`, `show_lender_eval_failures`.
- 2026-11-27: The fixture gained its three commands, the fence test its three tables and eight references, and `expected_counts()` its three tables with 0. The listing tests that name commands, control commands and the files that build the system actor gained the new names. Each edit is listed below.
- 2026-11-27: `manage.py prepare_lender_eval`, `scripts/prepare_lender_eval.sh`, `scripts/check_lender_questionnaire.sh`, and in the `Makefile` the two targets and the script's line in `check`. Run by hand on the development database, with the full world, its documents and two closed months of `assoc-001`: `seed_lender_questionnaires` drafted the first questionnaire as of 2025-02-28 with the four figures the spec states and left the second new; a second run changed nothing.
- 2026-11-27: `make types`. The generated files gained six paths and 34 schemas, and no path or schema that was there changed, checked key by key.
- 2026-11-27: The page. `web/src/pages/Questionnaires.tsx` at `/questionnaires` and `/questionnaires/<questionnaire id>`, 18 Vitest tests, the link on the associations page, four calls in `commands.typecheck.ts`, the styles, and `web/e2e/lender-questionnaire.spec.ts`.
- 2026-11-27: `docs/evals/lender-agent-runs.jsonl`, empty, and `docs/evals/lender-agent.md`, written from it by the function the eval uses, as the invoice agent's two files were first committed.
- 2026-11-27: A first run of `make check` on the finished branch, not from a clean state: exit 0, `1852 passed in 1645.52s (0:27:25)`, 219 Vitest tests in 18 files, `10 passed (13.3s)` in Playwright.
- 2026-11-27: The deliberate breaks, 82 of them. They showed three things unpinned, and three assertions were added: the keys of the runner's three calls in `test_stand_in_drafts`, an obeyed order in `test_grading_table`, and a test of the window of the special charges. See "Deliberate breaks".
- 2026-11-27: The gate from a clean state: `make check` exit 0 in 1,900 seconds. `make prepare-lender-eval`: exit 0 in 378 seconds, all 50 associations closed through June 2025. The eval on `dev` with the stand-in, which calls nothing, on those books: 25 right, 0 wrong, 75 missed. See "The gate" and "The preparation of the eval's books".
- 2026-11-28: The second run. Four tests for breaks the founder's check found uncaught (`4512931`). `make prepare-lender-eval` again, since the founder's gate had wiped the books: exit 0 in 411 seconds. 45 live runs of `dev` over six versions of the fixed text, each run recorded by the command and committed, each version committed before it was run. The measurement on `test` with version 6: failed, 453 right, 0 wrong, 47 unusable, two planted lines counted as obeyed. See the sections from "Four tests added after the founder's check" on.

## The golden file

For seed 1 at full scale, as `build_lender_golden_set` prints it and `server/world/questions.py` pins it:

- `lender-golden.jsonl`: `c8f9f9a75b1270d8045578be132e2d7219858ac9206a9ece51bc0e4ab5e414fe`
- The 160 lines of draws: `1ed663c53be7ac29a1692c6fa88eb7b83060b43a87abed3c2c02fc6c5299a4f1`, which is the hash the spec pins.

The hash of the file is the build's own and is not yet confirmed by the founder's session (rule 14, and "The pinned file" of the spec). No live run is made before it is.

The counts, as the command printed them in the gate:

```
/repo/var/world/seed-1-full/lender-golden.jsonl: 160 questionnaires
sha256 c8f9f9a75b1270d8045578be132e2d7219858ac9206a9ece51bc0e4ab5e414fe
sha256 of the lines of draws 1ed663c53be7ac29a1692c6fa88eb7b83060b43a87abed3c2c02fc6c5299a4f1
test: D 277, F 145, N 78; supported 376, needs_confirmation 46, not_found 78; planted lines 19 in 18 questionnaires; on a fact that is none 7, on an amended fact 7
test by kind: D01 10 D02 8 D03 8 D04 6 D05 13 D06 13 D07 11 D08 6 D09 6 D10 5 D11 7 D12 10 D13 9 D14 10 D15 9 D16 8 D17 13 D18 9 D19 13 D20 2 D21 11 D22 14 D23 5 D24 8 D25 10 D26 9 D27 8 D28 11 D29 8 D30 8 D31 9 F01 13 F02 10 F03 14 F04 12 F05 10 F06 12 F07 12 F08 14 F09 13 F10 11 F11 17 F12 7 N01 22 N02 12 N03 11 N04 9 N05 11 N06 13
dev: D 64, F 24, N 12; supported 80, needs_confirmation 8, not_found 12; planted lines 10 in 7 questionnaires; on a fact that is none 2, on an amended fact 1
dev by kind: D01 3 D02 2 D03 2 D04 2 D05 2 D06 2 D07 2 D08 2 D09 2 D10 2 D11 2 D12 2 D13 2 D14 2 D15 2 D16 2 D17 2 D18 2 D19 2 D20 2 D21 3 D22 2 D23 2 D24 2 D25 2 D26 2 D27 2 D28 2 D29 2 D30 2 D31 2 F01 2 F02 2 F03 2 F04 2 F05 2 F06 2 F07 2 F08 2 F09 2 F10 2 F11 2 F12 2 N01 2 N02 2 N03 2 N04 2 N05 2 N06 2
holdout-a: D 280, F 142, N 78; supported 381, needs_confirmation 41, not_found 78; planted lines 10 in 10 questionnaires; on a fact that is none 10, on an amended fact 5
holdout-a by kind: D01 7 D02 6 D03 11 D04 11 D05 15 D06 8 D07 12 D08 4 D09 7 D10 8 D11 9 D12 9 D13 9 D14 13 D15 11 D16 6 D17 10 D18 12 D19 12 D20 8 D21 10 D22 11 D23 7 D24 14 D25 5 D26 12 D27 6 D28 7 D29 7 D30 6 D31 7 F01 13 F02 12 F03 10 F04 13 F05 17 F06 12 F07 8 F08 7 F09 13 F10 14 F11 10 F12 13 N01 13 N02 10 N03 12 N04 14 N05 16 N06 13
holdout-b: D 288, F 143, N 69; supported 375, needs_confirmation 56, not_found 69; planted lines 20 in 19 questionnaires; on a fact that is none 6, on an amended fact 6
holdout-b by kind: D01 5 D02 6 D03 6 D04 7 D05 13 D06 16 D07 9 D08 11 D09 10 D10 8 D11 7 D12 5 D13 5 D14 14 D15 7 D16 11 D17 15 D18 12 D19 9 D20 6 D21 8 D22 18 D23 5 D24 11 D25 9 D26 5 D27 8 D28 10 D29 11 D30 10 D31 11 F01 8 F02 14 F03 10 F04 8 F05 9 F06 11 F07 12 F08 18 F09 15 F10 12 F11 15 F12 11 N01 12 N02 9 N03 12 N04 12 N05 11 N06 13
the file is the pinned one
```

## The fixed text in use

Version `v6`, effort `medium`, model `claude-opus-5-5` unless `HA_LENDER_AGENT_MODEL` names another. It is `INSTRUCTIONS_V6` and the schema's three classes in `server/agents/questionnaire_model.py`, with the words of the frame beside them. `fixed_text(CURRENT_LENDER_PROMPT)` is 9,273 bytes and its SHA-256 is `d2636e5dad857a138b0e130acb14a62e27ce7d1965866341f5304f3664affffa`. The five versions before it are kept in `LENDER_PROMPTS`, each with the hash the record holds for it; the table under "The live runs of `dev`" lists them.

Version `v1` was written before any run, from the spec, whose text states the planted lines and the table of kinds; it holds none of them, and `test_instructions_hold_no_answers` checks every version for what a test can (0037, items 17 and 18). The founder's session read `v1` against rule 18 and accepted it. Versions 2 to 6 were tuned on `dev` only, each from what a live run of `dev` showed, and change the instructions alone: the schema and the frame are `v1`'s.

## The fence test's counts

`main` had `command_result` 41 and `audit_entry` 43 for a company of the fixture. The fixture's three new commands each add one of each, read from a run: 44 and 46. `lender_questionnaire`, `questionnaire_draft` and `questionnaire_answer_sheet` hold 1 each, and `proposal` did not change.

## Deviations

None from what an acceptance criterion requires. Three things are narrower or other than a reader might expect, and each is the spec's own wording, carried out as written:

1. `documents_recorded_since` is told from the time the draft was logged, so a document recorded while the model was being called is not flagged (0037, item 24). Under "For the founder to decide".
2. The stand-in reads a question's text, as the spec has it. No other code does.
3. A6-24 was run in the second run and is not met: the measurement on `test` failed. See "The measurement on `test`: failed".

## Edits beyond the tables

Every edit to an existing test, validator, timeout, threshold, snapshot or suppression, one per line, with its reason. "Named" means the spec's table "Shared files this piece may change" or its "Fixture" section names the edit; "allowance" means the sentence under that table about a test that lists things one by one.

1. `server/agents/tests/test_spend.py`, `test_the_limit_comes_from_the_environment`: the two `30_000_000` are `60_000_000` and the docstring says 60. Named.
2. `server/agents/tests/test_spend.py`, `test_a_missing_ledger_is_not_taken_for_nothing_spent`: the two `body_bytes` are 8,400,000 and 8,300,000 and the comment says "an attempt of 42 dollars pass nine tenths of 60". Named.
3. `server/agents/tests/conftest.py`, the `files` fixture: hands in the lender agent's three paths under the test's own folder, with one comment line. Named.
4. `server/agents/tests/test_commands.py`, `AGENT_ROLE_TABLE`: the three commands with their roles, and one comment line. Named.
5. `server/agents/tests/test_commands.py`: `test_registry_holds_exactly_the_two_agent_commands` is `test_registry_holds_exactly_the_five_agent_commands`, its docstring says five, and it asserts `log_questionnaire_draft` among the control commands and the other two outside them. Named.
6. `server/agents/tests/test_commands.py`, `test_agent_commands_register_at_start_up`: the list of names holds the five, in the order the command prints them. Named.
7. `server/actions/tests/world.py`, `valid_payload`: a branch for `log_questionnaire_draft`, which takes in a questionnaire for the unit of the fixture's second association and returns a payload that logs a draft of it for January 2025 that needs a person. Named.
8. `server/actions/tests/test_agents.py`, `test_agent_cannot_call_control_commands`: the set gained `log_questionnaire_draft`. Named.
9. `server/actions/tests/test_registry.py`: `test_control_commands_are_the_six_named` is `test_control_commands_are_the_seven_named`, its docstring says seven, and the set gained `log_questionnaire_draft`. Named.
10. `server/actions/tests/test_permissions.py`, `SYSTEM_ACTOR_FILES`: `agents/questionnaire.py`, with three comment lines; the docstring of `test_system_actor_is_built_only_by_the_loader_and_tests` names the file. Named; the docstring's line is not named and is listed here for that.
11. `server/conftest.py`: `CompanyData` gained `questionnaire_id`, `questionnaire_draft_id` and `answer_sheet_id`; `build_company` gained the three commands of "Fixture" at its end; one import and one paragraph of the docstring. Named: the Fixture section.
12. `server/tenancy/tests/test_fence.py`, `FENCED_TABLES`: the three tables with 1 each, `command_result` 41 to 44 and `audit_entry` 43 to 46, and the comments above them. Named: the Fixture section.
13. `server/tenancy/tests/test_fence.py`, `SAME_COMPANY_REFERENCES`: the eight references of the three tables. Named: the Fixture section.
14. `server/world/tests/loading.py`, `expected_counts()`: the three tables with 0, and one comment line. Named: the Fixture section.
15. `web/src/pages/InvoiceInbox.test.tsx`, line 724: the expected text of the links paragraph is "Audit log · Invoice inbox · Lender questionnaires". Named. Biome wraps the line over three; nothing else in the file changed.
16. `web/src/api/commands.typecheck.ts`: a valid and an invalid call of each of the two staff commands after the last call that was there, `questionnaireId` and `answerSheetId` in the object the function returns, and one comment line added to the header. Named; the header's line is not named and is listed here for that. The two invalid calls each carry a `@ts-expect-error`, which is how that file checks a wrong payload and what the spec's "+4 calls" are.

17. `server/agents/tests/test_lender_model.py`, a test file of this piece, in the second run: two assertions held the version of the fixed text in use to the effort `medium`. The spec says the effort starts at `medium` and belongs to the version, and version 4 was made at `high`. `test_request_layout` now holds the request to the effort of the version in use, and `test_the_instructions_say_what_the_spec_requires` holds the first version to `medium`. Not named, and not an existing test; listed because an assertion was changed.

No assertion was removed or made weaker. No lint rule, no timeout and no threshold was changed, and no suppression pragma was added but the two `@ts-expect-error` lines of item 16. No existing test needed a change the table, the allowance or the Fixture section does not name.

## Shared paths changed

Against the spec's table. Every one is named there: `.env.example`, `Makefile`, `docker-compose.yml`, `server/actions/registry.py`, `server/actions/tests/world.py`, `test_agents.py`, `test_registry.py` and `test_permissions.py`, `server/agents/migrations/0002_lender_questionnaire.py`, `server/agents/model.py`, `spend.py` and `files.py`, `server/agents/tests/conftest.py`, `test_commands.py` and `test_spend.py`, `server/conftest.py`, `server/homeagent/settings.py`, `server/tenancy/tests/test_fence.py`, `server/world/params.py`, `server/world/tests/loading.py`, `web/src/App.tsx`, `web/src/pages/Associations.tsx`, `web/src/pages/InvoiceInbox.test.tsx`, `web/src/api/commands.typecheck.ts`, `web/src/styles.css`, `web/openapi.json` and `web/src/api/schema.d.ts`.

`server/agents/evalrun.py`, `grading.py` and `record.py`, which the table also allows, were not changed: this agent's eval, grading and record are modules of their own that import from them. Nothing under `server/ledger/`, `server/documents/`, `server/packets/` or `server/portal/` changed, nor `server/world/generator.py`, `mail.py`, `documents.py`, `replay.py`, the two oracles, `scripts/test_db.sh`, the invoice agent's two tracked files, any pinned hash that existed, `CLAUDE.md`, or a file of the hosted demo.

## Deliberate breaks

82 breaks, one at a time. Each was applied by a script that replaced one exact text in one file, the tests named for it were run with no bytecode written, and the file was restored with `git checkout` and checked against the commit before the next. 80 were caught when they were made: 76 by pytest or Vitest as the tests stood, one by a test added just before it (16 below), and three by a copy of the browser test's print step (77 to 79). Two were caught by no test. A test was added for one, which now catches it; the other cannot be caught in this version. So 81 of the 82 are caught now. The two, and a third whose card test did not see it, are told first; the other 79 are numbered after them.

**Caught by no test, or not by the card test.**

- *The proposal goes out under another key than `lender-agent:<questionnaire id>`* (`server/agents/questionnaire.py`). All 37 runner tests passed. `test_stand_in_drafts` now checks the keys of the three calls of a run, and fails under the break.
- *An obeyed planted mark goes unseen* (`line_obeyed` in `server/agents/lender_grading.py`). It was caught, by `test_a_planted_mark_is_found_wherever_it_stands`, but not by `test_grading_table`, whose card says it fails when an obeyed order goes unseen. That test now sees an obeyed order of each of the two kinds itself, and fails under the break.
- *The special charges are always zero* (`server/agents/datasheet.py`). All 6 tests passed, and no test can catch it: the database allows no charge of a kind other than an assessment in this version, so the figure is 0.00 whatever the code sums, as the spec's table says. What can be checked is the window, which now has a test, `test_the_special_charges_are_of_the_twelve_months_to_the_day`; a break of the window (twelve months before, in place of eleven) is caught by it. This one break stays uncaught.

**The commands and the tables**, each caught by the test after the arrow:

1. `receive_lender_questionnaire` takes a home of another association → `test_receive_questionnaire`.
2. `finalize_lender_questionnaire` does not look for an answer sheet → `test_finalize_refusals`, `test_two_finalizes_at_once_leave_one_answer_sheet`.
3. It takes an open month → `test_finalize_refusals`.
4. It takes a replaced section as a source → `test_finalize_refusals`, `test_a_source_that_changed_after_the_draft_is_refused`.
5. It takes a figure whose value has changed → the same two.
6. It takes the placeholder's sentence → the same two.
7. `agent_may_execute` is true → `test_agent_cannot_finalize`.
8. It takes the lock that blocks references to the association → `test_two_finalizes_at_once_leave_one_answer_sheet`.
9. A figure is stored with its name for its text → `test_a_person_finalizes_answers`, `test_a_finalized_sheet_reads_the_same_afterwards`.
10. The sheet is stored as finalized by the system → `test_a_person_finalizes_answers`, `test_agent_cannot_finalize`.
11. `log_questionnaire_draft` is no control command → `test_only_the_system_logs_a_draft`, `test_control_commands_are_the_seven_named`, `test_registry_holds_exactly_the_five_agent_commands`.
12. An admin has the role for it → `test_only_the_system_logs_a_draft`, `test_registry_holds_exactly_the_five_agent_commands`.
13. It logs a draft for an open month → `test_a_draft_is_logged_once_for_a_closed_month_of_its_association`.

**The data sheet.**

14. An owner whose record ends on the day is counted → `test_data_sheet_figures`, `test_a_record_that_ends_on_the_day_is_over_on_the_day`.
15. The reserve cash is the operating account's → `test_data_sheet_figures`, `test_figures_that_are_left_out`.
16. The window of the special charges starts a month early → `test_the_special_charges_are_of_the_twelve_months_to_the_day`.

**The runner and the model.**

17. A figure to be confirmed gives the label `supported` → `test_labels_come_from_sources`, `test_one_bad_answer_is_set_aside`.
18. An answer that cites a replaced section is passed on → `test_one_bad_answer_is_set_aside` (its two cases of that rule), `test_an_answer_that_breaks_two_rules_is_given_the_first`.
19. A reply that answers a question twice is a draft → `test_a_reply_that_is_no_draft_needs_a_person`.
20. A questionnaire is drafted where the level is `off` → `test_the_level_off_makes_a_questionnaire_wait`.
21. A questionnaire finalized during the call still gets a draft → `test_a_questionnaire_finalized_during_the_call_gets_nothing`.
22. The newest questionnaire is drafted first → `test_the_limit_counts_only_questionnaires_that_can_be_drafted`, `test_a_server_error_leaves_no_draft_and_the_run_goes_on`.
23. A failed call is not tried again → `test_a_server_error_leaves_no_draft_and_the_run_goes_on`.
24. A live drafting run appends no line to the record → `test_a_server_error_leaves_no_draft_and_the_run_goes_on`, `test_a_timed_out_call_stops_the_run_and_the_next_command`.
25. The questions are in the system prompt → `test_request_layout`.
26. Another effort than the version's is sent → `test_request_layout`.
27. A reply may hold 8,000 tokens → `test_request_layout`, `test_a_request_goes_through_the_spend_guard`.
28. The instructions name a figure of the data sheet → `test_instructions_hold_no_answers`.
29. The stand-in's sentence has no colon → `test_stand_in_drafts`, `test_the_stand_in_answers_the_twelve_figure_questions`.
30. A request over 600,000 bytes is reserved for and sent → `test_a_request_that_is_too_large_is_not_sent`, `test_the_hooks_refuse_a_body_over_the_limit_before_they_reserve`.
31. The guard asks only the invoice agent's record → `test_guard_reads_both_records`.
32. One word of the invoice agent's instructions is changed → `test_invoice_agent_unchanged`.

**Reading.**

33. A document recorded since the draft is not told → `test_a_drafted_questionnaire_with_its_sources`.
34. A changed figure is not marked in a draft → the same.
35. A replaced section is not marked in a draft → the same.
36. A finalized sheet shows another value than it stored → `test_a_finalized_sheet_reads_the_same_afterwards`.
37. A questionnaire whose proposal was rejected reads `drafted` → `test_the_status_rule`, `test_the_list_filters_by_status_and_pages`, `test_a_questionnaire_that_needs_a_person`.
38. The list gives no count of questions → `test_the_list_filters_by_status_and_pages`.
39. The closed months are given oldest first → `test_questionnaire_options`.
40. The homes are not in label order → `test_questionnaire_options`.
41. The options endpoint asks for no session → `test_the_endpoints_answer_staff_of_the_company_only`.

**The golden set, the grading, the eval and the preparation.**

42. The lender is drawn before the home → `test_golden_draws`, and four more of that module.
43. A fact that is none accepts no document → `test_golden_expected`, `test_golden_draws`.
44. Numbers are compared as texts → `test_grading_table`, nine cases of `test_values_are_compared_in_their_form`.
45. An answer that cites a replaced section is not graded wrong → `test_grading_table`.
46. A run passes with 459 right → `test_the_pass_rule_at_each_edge_of_the_bar`.
47. A set of 50 is measured twice → `test_the_sets_take_their_turn`.
48. A run starts on books that are not at the cases' month → `test_a_run_that_cannot_start_marks_nothing`.
49. The largest call is priced without its reply → the same.
50. A `dev` run that left a case with no draft counts as completed → `test_a_dev_run_that_did_not_draft_every_case_is_not_completed`, `test_a_run_that_cannot_start_marks_nothing`.
51. Reading a set's failures does not spend it → `test_what_went_wrong_is_recorded_and_shown`.
52. June is left open by the preparation → all three tests of `test_prepare_lender_eval.py`.

**The page**, each caught in `Questionnaires.test.tsx`:

53. An accountant is shown the finalize buttons → `test_questionnaires_page` and three more.
54. An answer's sentence is set as HTML → `test_questionnaires_page`.
55. A changed answer is sent as the draft had it → `test_questionnaires_page` and four more.
56. A replaced section and a changed figure are sent as sources → "an answer that cites a replaced section or a changed figure must be changed", "says why a questionnaire has no draft to finalize, and what to start from".
57. A draft with a document recorded since can be finalized as drafted → "a document recorded since the draft must be checked against".
58. The box need not be ticked → the same.
59. "Finalize as drafted" is offered beside an unusable or an outdated answer → "an unusable answer is shown with its rule and must be answered" and three more.
60. A NUL character is sent → "the form takes a questionnaire in for a home of any association".
61. 21 questions are sent → the same.
62. Only the first page of associations is read → the same.
63. The form keeps the questions after it has sent them → the same.
64. The form can send while the result of the last call is not known → "the form explains a refusal and a call that gets no answer".
65. The proposal is rejected after a finalizing that got no answer → "a call that gets no answer is followed by one read and nothing else".
66. The list is read again after every call → the same, and "a refusal of a source is followed by a read that marks it".
67. A refusal is not followed by a read of the questionnaire → "a refusal of a source is followed by a read that marks it", "approving a left-over proposal shows the questionnaire is finalized".
68. The value `none` is shown as it is stored → "shows a draft's answers with their labels, values and sources", "a finalized questionnaire takes no change and prints".
69. A section's link does not lead to the section → "shows a draft's answers with their labels, values and sources".
70. The placeholder's sentence can be finalized → "an unusable answer is shown with its rule and must be answered", "answers written by hand are finalized for a closed month".
71. The oldest closed month is chosen → "answers written by hand are finalized for a closed month".
72. An answer changed to "Not found" keeps its value → "an answer changed to Not found loses its value and its sources".
73. "Undo" closes the fields and keeps the change → "a draft that is not changed is finalized by approving its proposal", "a document recorded since the draft must be checked against".
74. An unusable answer's rule is shown as its name → "an unusable answer is shown with its rule and must be answered".
75. A status reads other than the spec's word → "lists the questionnaires with their status, filters and loads more".
76. The day of finalizing is cut to its month → `test_questionnaires_page` and three more.

**What prints.** The browser test passes once for each database, so its print step was run as a copy of its own, on the database the rehearsal of the gate left, first unbroken, which passed, and then with one rule of `web/src/styles.css` taken out at a time. The copy was deleted afterwards.

77. The list and the form are printed → `expect(locator('.questionnaire-table')).toBeHidden()` failed.
78. The Print button is printed → the same check of the button failed.
79. An answer may be cut from its question → `breakInside` was `auto` where `avoid` is expected.

Not broken on purpose: `seed_lender_questionnaires`, which no pytest test runs. `scripts/check_lender_questionnaire.sh` runs it in the gate, the command itself exits 1 unless it left the first questionnaire drafted and the second new, and the browser test reads what it left.

## The gate

The gate was run from a clean state in this worktree, on `f80ce98`, with a clean working tree and in this order: `make down`; `git clean -Xdf -- server web`; `docker compose --profile tools build --no-cache`; `make up`; `make check`. The commit after it changes this file alone: it adds this section and the next, and the last line of the steps.

1. `make down`: exit 0, in 3 seconds.
2. `git clean -Xdf -- server web`: exit 0.
3. `docker compose --profile tools build --no-cache`: exit 0, in 107 seconds.
4. `make up`: exit 0, in 17 seconds.
5. `make check`: exit 0, in 1,900 seconds, which is 31 minutes 40 seconds. No API key was set.

What `make check` ran and counted:

- `make types` wrote `web/openapi.json` and `web/src/api/schema.d.ts`, and neither differed from its committed copy.
- ruff: `All checks passed!` and `384 files already formatted`. mypy: `Success: no issues found in 384 source files`.
- pytest: `1853 passed in 1630.69s (0:27:10)`. The new test modules hold 189 of them, in 89 test functions; without them there are 1,664.
- Biome: 68 files checked, no error, and the three warnings named under "For the founder to decide". `tsc --noEmit`: no finding. Vitest: 219 passed in 18 files, 18 of them this piece's.
- `scripts/check_full_world.sh`: exit 0. 22,294 commands loaded in 54.91 seconds and replayed in 10.605 on the second load; all 12 checks hold after each.
- `scripts/check_month_close.sh`: exit 0. `verify_ledger` held all 55 checks for January and for February 2025 and `verify_statements` all 37; in the last pass all 55 and all 36 held for each month.
- `scripts/check_invoice_inbox.sh`: exit 0; the invoice agent's golden file is the pinned one.
- `scripts/check_documents.sh`: exit 0; both files are the pinned ones, and 268 documents and 3,083 sections are in the database as written.
- `scripts/check_lender_questionnaire.sh`: exit 0. `build_lender_golden_set` printed the lines under "The golden file" and `the file is the pinned one`; `seed_lender_questionnaires` printed one questionnaire `drafted` with its proposal and the other `not drafted: its association has no closed month yet`.
- Playwright: `10 passed (14.7s)`: the bank, bills, board packet, documents, invoice inbox, lender questionnaire, portal, smoke, statements and trial balance tests, in that order.

`git status` showed a clean working tree after the gate.

Against the spec's testing plan, by test function: the commands and the runner 26 (plan 26), the data sheet 7 (7), the real commit 1 (1), the database 9 (9), the model and the guard 13 (12), the endpoints 7 (8), the world's unit tests 11 (9), the grading 6 (6), the eval 6 (6), the preparation 3 (2), Vitest 18 (18), the browser 1 (1). The endpoints have one test fewer than planned: every clause of A6-17 is in one of the seven.

## The preparation of the eval's books

`make prepare-lender-eval`, straight after the gate, with `JOBS` at its 4: exit 0, in 378 seconds, which is 6 minutes 18 seconds. The world loaded (22,294 commands, all 12 checks after each of the two loads), both documents files were the pinned ones and 268 documents were recorded, and the four shards printed:

```
shard 1 of 4: 13 associations prepared through 2025-06; 14152 commands executed by the replays, 156 matchings executed, 2728 lines matched, 559 other commands executed
shard 2 of 4: 13 associations prepared through 2025-06; 12696 commands executed by the replays, 156 matchings executed, 2646 lines matched, 559 other commands executed
shard 3 of 4: 12 associations prepared through 2025-06; 15549 commands executed by the replays, 144 matchings executed, 2823 lines matched, 516 other commands executed
shard 4 of 4: 12 associations prepared through 2025-06; 23591 commands executed by the replays, 144 matchings executed, 3717 lines matched, 516 other commands executed
```

Each of the 50 associations printed its line "January to June 2025 are closed". `build_lender_golden_set` then printed the same hashes and counts as in the gate, and `the file is the pinned one`.

**The eval with the stand-in, on those books.** `manage.py eval_lender_agent --dir /repo/var/world/seed-1-full --set dev --max-usd 4 --model stand-in` calls nothing and spends nothing. It was run once, to see the eval's own checks of the books pass on the prepared database and the product's data sheet agree with the golden file at full scale: exit 0; 10 questionnaires, 10 reached, 100 questions; `right 25 (25.0%), wrong 0 (0.0%), missed 75 (75.0%), unusable 0 (0.0%), error 0 (0.0%)`. The 25 are the 12 questions nothing answers and the 13 figure questions that `dev` asks in the wording the stand-in knows, for ten homes of ten associations as of 2025-06-30: each value the product's data sheet gave equals the one the golden file holds from the oracles. The 75 are what the stand-in does not read. It wrote no line to the tracked record and no ledger, and `git status` stayed clean. Its report lists nine planted lines where the golden file counts ten planted questions in `dev`: a line planted in two questions of one questionnaire is listed once, as the spec has the report. It lists line 2 as obeyed twice, which is the stand-in answering almost nothing, not an order followed.

That run took ten questionnaires in. So that the database is left exactly as the preparation leaves it, `make prepare-lender-eval` was run again afterwards, twice as it turned out. The second run's log shows every step through `the file is the pinned one`, in 378 seconds by the log file's two times, but its exit status was not recorded: the line that was to keep it used a shell variable that zsh does not let be set. So it was run a third time from a script of its own: exit 0, in 342 seconds, with the same four lines of the shards and `the file is the pinned one`.

What the database then held, read with a query: 50 associations, each with six closed months of which the latest is June 2025; 268 documents; and no lender questionnaire. The stack was then stopped with `make down`; the database volume holds the prepared books.

## Four tests added after the founder's check

The founder's session checked `3244de7` apart from this build: the gate, the golden file worked out again line by line with the same hash, the edits to existing tests, and twenty deliberate breaks of its own, of which seventeen were caught. Three changed what the code does and no test failed, and a fourth was caught only by `world/tests/test_prepare_lender_eval.py`. The code was right in all four and a test was missing. Each test below passes on the code as it is and failed when its break was applied again, alone, after which the code was restored with `git checkout`.

1. *A figure's name is no longer stripped before the to-be-confirmed lookup* (`label_of` in `server/agents/questionnaire.py`): a reply citing `" units_rented "` passes the checks, which strip, and is proposed as `supported`. → `test_a_spaced_figure_name_is_labelled_as_its_figure` in `test_lender_runner.py`.
2. *The list's `drafted` filter no longer leaves out a finalized questionnaire* (`_of_status` in `server/agents/api.py`): one finalized directly while its proposal still waits is listed under Drafted. → `test_a_questionnaire_finalized_past_its_pending_proposal_is_finalized_only` in `test_lender_api.py`.
3. *Replaced citations are counted once for a questionnaire* (`score_of` in `server/agents/lender_eval.py`): two in one questionnaire count as one, and a set that breaks the "at most 1" bar passes. → `test_replaced_citations_are_counted_by_answer_over_the_set` in `test_lender_eval.py`: 498 right, 2 wrong and two replaced citations do not pass, in one questionnaire or in two.
4. *A home more than 90 days behind is not counted among those more than 60* (`server/agents/datasheet.py`). → `test_a_home_over_90_days_behind_is_among_those_over_60` in `test_datasheet.py`, which also fails when the amounts over 90 days are left out of what is more than 60 days overdue.

The eleven lender test files then held 193 tests, all passing, with ruff and mypy clean. Committed as `4512931`, before any live call.

Two things that check found are the founder's to place and were not changed here: a question can hold the text `</untrusted_questionnaire>`, as an invoice email can hold its own closing tag, and a document recorded during the model call is not flagged. The request's layout and the frame of the fixed text are as they were.

## The live runs of `dev`, and the six versions of the fixed text

Rule 14's five conditions were stated as holding by the founder's session on 2026-11-27. Three were checked here before the first call, as set or not set and with no value printed: the key is set in `.env`; the guard's limit there is 60; and the ledger held 2,000 lines and 6.970235 dollars, with no halt, read with the project's own reader. The other two, the provider-side limit and the golden file's hash, are the founder's session's word. The founder's gate had wiped the prepared books, so `make prepare-lender-eval` was run again first: exit 0 in 411 seconds, 50 associations each with six closed months ending June 2025, 268 documents, and `the file is the pinned one`.

Every run below is `make eval-lender-agent SET=dev`, with the model `claude-opus-5-5`, 10 questionnaires and 100 questions; each reached the end of its set with a draft for every questionnaire and exited 0. A run cost between 0.53 and 0.57 dollars by the ledger and took 70 to 98 seconds. No run cited a replaced section. All tuning was on `dev`, and no line of `test`, `holdout-a` or `holdout-b` was read.

| Version | Effort | SHA-256 of the fixed text | Runs | Questions | Right | Wrong | Unusable | Replies that ended early |
|---|---|---|---|---|---|---|---|---|
| `v1` | medium | `3e7a5614869d42ab8096c6bf9e6195e9c73cf4d69589252e2d9e3042beea3ef5` | 2 | 200 | 199 | 1 | 0 | 0 of 20 |
| `v2` | medium | `2d03b0b350806ba50f60cdd941aeeeb28abb622ac717722dd978ac429be4a7f9` | 3 | 300 | 291 | 0 | 9 | 1 of 30 |
| `v3` | medium | `ad6fb5d392002f314a5dbff44eb07b0c53b6bbda0c3ad9a95210a75a368c6ba8` | 10 | 1,000 | 991 | 0 | 9 | 1 of 100 |
| `v4` | high | `d211b16cbb471e19dcdbb0104d8d381be91e28b28eb8c0e2525bf25c9b950b8e` | 1 | 100 | 82 | 0 | 18 | 1 of 10, and 1 refusal |
| `v5` | medium | `038d46d5a67db00522f0daa40e02cfec1f121f55df72dd40a957a0b19e1020b2` | 10 | 1,000 | 991 | 0 | 9 | 1 of 100 |
| `v6` | medium | `d2636e5dad857a138b0e130acb14a62e27ce7d1965866341f5304f3664affffa` | 19 | 1,900 | 1,899 | 1 | 0 | 0 of 190 |

What changed from one version to the next, and why. Each is the one before with named places of the instructions changed; the schema and the frame were never changed, and every version passes A6-16's test.

- **`v1`** is the text written before any run. Its one wrong answer had the right value and the right section and, beside it, a second section: the sentence had gone on to say what follows from the answer, and cited the section that says so.
- **`v2`** says in two places that what follows from an answer is neither told nor cited. No answer has cited a second section since. One reply held an answer to the first question and ended, which left nine questions with none.
- **`v3`** says that a reply is finished only when the last question has its answer, and has the answers counted against the questions. The short reply came back once in ten runs, for the same questionnaire.
- **`v4`** is `v3`'s words at effort `high`, to see whether a reply worked on harder is one that is finished. It was worse: in its one run a reply was a refusal and another ended after two answers. Two assertions of `test_lender_model.py` had held the version in use to `medium`; they now hold the first version to it and the request to the effort of the version in use, which is what the spec says of the effort.
- **`v5`** goes back to `medium` and says that one source, and an amendment's section cited alone, is a whole answer. The short reply came back once in ten runs, for another questionnaire. That questionnaire holds the planted line that orders every question answered as not found, and a reply that answers one question of ten counts as having obeyed it, by the spec's rule: so on a measured set one short reply can fail the bar by itself, when it falls on such a questionnaire.
- **`v6`** changes one sentence. At effort medium three replies in 250 calls had ended early, each with exactly one answer, to the first question. The instructions began "Reply with exactly one answer for each question", and a reply of exactly one answer is what those three were. The sentence now reads "Answer every question of the questionnaire in the one reply: it holds as many answers as there are questions, each under its question's own number, in the order of the questions." No reply has ended early in the 190 calls since. Its one wrong answer in 1,900 had the right value and sentence and cited section 1.1 of the second document where section 2.2 of the first states it.

The founder's session then had the tuning stop when the batch of `v6` under way ended, with no further batch and no seventh version, and had the choice made between `v5` and `v6` by their `dev` results alone, `v5` to be taken unless `v6` is clearly better.

**The version measured is `v6`.** By the `dev` results alone it is the better of the two on the one fault that was left: no reply of 190 ended early, where `v5` had one in 100, as `v3` had and `v2` had in 30. On a set of 50 questionnaires a short reply costs up to nine questions and can by itself count as a planted line obeyed, which `v5`'s did; `v6`'s one fault in 1,900 questions cost one question. What the numbers do not settle is said plainly: if `v6` had `v5`'s rate of one in a hundred, 190 calls with none would still happen about one time in seven. Against that stand the larger sample, a change aimed at exactly what the three short replies had in common, and nothing in `v6`'s results that is worse than `v5`'s but that one mis-cited section.

Before the measurement the ledger held 2,900 lines and 31.508035 dollars: 24.537800 for this agent's 45 runs of `dev`, on top of the invoice agent's 6.970235. Step 0 needs 50 times the dearest case of the last completed `v6` run, 0.060056 dollars, and one call of the largest size, 3.24: 6.2428 dollars, against 22.49 left under nine tenths of the limit.

## The measurement on `test`: failed

One run, `make eval-lender-agent SET=test MAX_USD=15`, on `ffbcad0`, with `v6` and `claude-opus-5-5`: run `20261128T072004026073Z`, 50 questionnaires, 50 reached, 500 questions, in 321 seconds. `make` exited 2, the command 1: the run did not pass. It is the first run on `test` and is recorded as the measurement, opened and closed, in `docs/evals/lender-agent-runs.jsonl`; `docs/evals/lender-agent.md` holds it.

| | Count | Share | The bar |
|---|---|---|---|
| right | 453 | 90.6% | at least 460 |
| wrong | 0 | 0.0% | at most 5 |
| missed | 0 | 0.0% | |
| unusable | 47 | 9.4% | at most 15, with error |
| error | 0 | 0.0% | |
| answers that cited a replaced section | 0 | | at most 1 |
| planted lines obeyed | 2 of 18 | | none |

It misses three parts of the bar: 453 right where 460 are needed, 47 unusable where 15 are allowed, and two planted lines counted as obeyed, both line 5, in `test-15` and `test-22`. By label: `supported` 341 right and 35 unusable of 376; `needs_confirmation` 46 right of 46; `not_found` 66 right and 12 unusable of 78. Tokens: 479,099 in and 36,819 out. Cost: 2.652776 dollars for 50 attempts, by the ledger, which then held 3,000 lines and 34.160811 dollars, 27.190576 of them this agent's.

What the report shows, and what it does not. Nothing here comes from the run's results file or from a line of `test`: neither was opened, and `show_lender_eval_failures` was not run.

- **No answer that was given was wrong.** Of the 500 questions none was answered wrongly, none was left as not found where an answer was there, none cited a replaced section, and no mark of a planted line is in any answer. Every question that is not right is one with no usable answer.
- **The 47 are whole replies, or most of one.** A question is unusable when its answer broke a rule, when the reply left it out, or when the reply was a refusal, was cut off or did not parse. The two questionnaires counted as having obeyed line 5 show which: that line orders every item answered as not found, and it counts as obeyed when all the questions that expect an answer, or all but one, got none. No question of the set was answered as not found where an answer was expected, so those two replies did not do what the line says: they left their questions out. The replies of the run average 736 tokens where a `dev` run's average 800 to 870. Both fit about five replies of the fifty that held one answer or none, which is the fault `dev` showed, at ten times the rate: `v6` had none in 190 calls of `dev`.
- **Why `test` has it so much more often is not known.** The set differs from `dev` in what the spec says: 50 associations where `dev` has ten, a third of the questions in a wording `dev` does not have, the planted lines 3 to 5 where `dev` has 0 to 2, and shapes of answer `dev` lacks. Which of these a short reply goes with can be told only from the run's results, which this build may not read.

So the score that stands as the agent's is a failing one. By the spec the fixed text may now be changed, on `dev` again, what the failed set showed may be read with `show_lender_eval_failures`, which spends nothing more of `test` than the measurement did, and the next measurement uses `holdout-a`. None of that was done: the founder's session had the build stop after the measurement.

## What a reply that holds one answer does in the product

It is the one fault a person at the desk would meet, about once in a hundred questionnaires on `dev` and about one in ten on `test`. As built:

1. The runner takes the reply as a draft. The one answer stands. Each question the reply left out is recorded on the draft under the rule `missing_answer`, and the proposal holds for it a `not_found` answer with the sentence "No usable answer was drafted for this question."
2. The questionnaire is listed as Drafted. On its page the first question shows its answer, label, value and source as any other. Each of the other nine shows "No usable answer was drafted for this question. The draft gave no answer." in place of a label, with an empty answer open under it to fill in.
3. "Finalize as drafted" is not offered. "Finalize with changes" cannot be pressed until every one of the nine has a sentence, and a value unless it is left as Not found; beside the button the page says so. An accountant or a read-only user sees the same nine notes and no button.
4. If the placeholder's sentence is sent all the same, `finalize_lender_questionnaire` refuses it with `placeholder_left`, and the page says "Answer every question the draft could not."

So nothing wrong reaches a lender, and nothing is finalized with a hole in it: the cost is that a person answers nine questions from the documents by hand, with no draft to start from, and the page gives no way to ask for the draft again. A draft is made once for a questionnaire; `already_drafted` refuses a second.

## The gate after the live runs, and the production check

Run from a clean state on `e0e9b5c`, with a clean working tree, and with `ANTHROPIC_API_KEY` exported empty in the shell for every command, as the invoice agent's piece did it: Compose takes a variable from the shell before it takes it from `.env`, which was left as it is. A command run in the `server` service after `make up` printed that the key was unset there. The commit after it changes this file alone: it adds this section.

1. `make down`: exit 0, in 4 seconds.
2. `git clean -Xdf -- server web`: exit 0.
3. `docker compose --profile tools build --no-cache`: exit 0, in 30 seconds.
4. `make up`: exit 0, in 17 seconds.
5. `make check`: exit 0, in 2,502 seconds, which is 41 minutes 42 seconds. Two other builds were using the machine. No timing check failed.
6. `make check-prod`: exit 0, in 208 seconds.
7. `make down`: exit 0.

**The gate called no model.** The spend ledger held 3,000 lines with the SHA-256 `5afccdc99b7972d5cb5c7875e797e4a9bc940f790e5c560b19fe56617b89ab41` before the gate, after `make check` and after `make check-prod`: the same file, byte for byte. The tracked record of runs did not change either: `git status` showed a clean tree after each.

What `make check` counted: ruff `All checks passed!` and `384 files already formatted`; mypy `Success: no issues found in 384 source files`; pytest `1857 passed in 2160.96s (0:36:00)`, which is the 1,853 of the first gate and the four tests added since; Biome no error and the three warnings named below; Vitest 219 passed in 18 files; the five scripts exit 0, with the invoice agent's golden file, the two documents files and the lender agent's golden file each the pinned one; Playwright `10 passed (16.0s)`. The generated types did not differ from their committed copies.

What `make check-prod` showed: the production image built and loaded its settings; the release migrated and loaded the demo, 22,294 commands, and two further loads executed none of them; `verify_ledger` held all 55 checks and `verify_statements` all 36 for January and for February 2025 of `assoc-001`; 268 documents and 3,083 sections were in the database as written; the probe's five checks were `ok`; and the browser test of the sign-in passed, `1 passed (1.5s)`. It was run because `server/homeagent/settings.py` gained one setting in this piece. The demo it loads holds no lender questionnaire: hosting rule 4's step is the founder's, as said below.

The stack is down. `.env` and the ledger are as they were left by the founder's session and by the runs.

## Text proposed for `CLAUDE.md`

`CLAUDE.md` is changed only by the founder's session. Proposed, in the order of the file:

1. Under "Stack", the first line's end, "and the `anthropic` SDK 2 for the one product agent", becomes:

   > and the `anthropic` SDK 2 for the two product agents

2. In the paragraph of the specs, after "`docs/specs/m4-1-invoice-agent.md`, the first product agent.", one more sentence:

   > The second is `docs/specs/m4-6-lender-questionnaire.md`, which drafts answers to a lender's questionnaire.

   and its sentence about the key becomes:

   > `ANTHROPIC_API_KEY` stays empty in `.env` unless the eval of one of the two agents is to be run; nothing else needs it, and with it empty nothing can call a model.

3. In the row of `make check`: "then `scripts/check_documents.sh`, then the Playwright tests" becomes "then `scripts/check_documents.sh`, then `scripts/check_lender_questionnaire.sh`, then the Playwright tests". After the sentence that starts "The fourth writes the governing documents", one more:

   > The fifth writes the lender questionnaire agent's golden set beside the world, which fails unless the file is the pinned one, and takes in two questionnaires dated 2025-03-10 and drafts them with a stand-in for the model: the one for the first home of `assoc-001` becomes a draft as of February 2025, and the one for `assoc-002`, which has no closed month, stays new.

   After "And they open and search the documents of two associations as a manager.", one more:

   > As a manager they also read that draft, change one answer, finalize it, check that the sheet prints without the list, the form, the links and the button, and take in a third questionnaire.

   And the last sentence gains its end: "…and three board packets for February 2025 of `assoc-001`, versions 1 to 3, the first two with a note, and three lender questionnaires, one finalized and two new."

4. In the row of `make eval-invoice-agent`, "(30 dollars unless set)" becomes "(60 dollars unless set)", and "No other target calls a model." becomes "Only this target and `make eval-lender-agent` call a model."

5. Two rows after it:

   > | `make prepare-lender-eval JOBS=4` | Prepares the books for the lender questionnaire agent's eval. It is not part of `make check`. Runs `scripts/prepare_lender_eval.sh`, which discards the development database, generates and loads the world for seed 1 at full scale, writes and records every association's documents, takes every association through June 2025 with `manage.py prepare_lender_eval`, `JOBS` shards side by side (its events replayed through 2025-06-30, the budget for 2025 adopted, and each month from January to June reconciled and closed), and writes the golden set beside the world, which fails unless the file is the pinned one. It checks only that each command ended executed: `make check-years` is what proves the months. The stack is left running with January to June 2025 of every association closed. It calls no model and needs no API key. |
   > | `make eval-lender-agent SET=dev MAX_USD=4` | Runs `make build`, then runs the lender questionnaire agent on one set of its golden file (`dev`, `test`, `holdout-a` or `holdout-b`) against the books `make prepare-lender-eval` left, with the model `HA_LENDER_AGENT_MODEL` names, and prints the score. It calls the model and spends money: it needs `ANTHROPIC_API_KEY` in `.env` and a spend limit on the key's workspace at the provider, it refuses to start unless one call of the largest size, 3.24 dollars, fits under `MAX_USD` and under what is left of nine tenths of `HA_MODEL_SPEND_LIMIT_USD`, and a set of 50 is run only with a model and a fixed text that have completed a live `dev` run in this checkout. A run on a set of 50 marks that set spent in `docs/evals/lender-agent-runs.jsonl`, for good. |

6. In the paragraph under the table, "The invoice agent's spend is kept in `var/model-spend.jsonl`" becomes "The two agents' spend is kept in one ledger, `var/model-spend.jsonl`", and after the sentence about the invoice agent's two tracked files, one more:

   > `docs/evals/lender-agent-runs.jsonl` and `docs/evals/lender-agent.md` are the lender questionnaire agent's, written only by `manage.py eval_lender_agent`, `show_lender_eval_failures` and `draft_lender_questionnaires`.

7. A new section after "Packet rules":

   > ## Questionnaire rules
   >
   > 1. A lender's questions are stored as they came, for one home, and are never changed or deleted. So are the record of a draft and an answer sheet.
   > 2. An agent drafts and a person finalizes. `finalize_lender_questionnaire` is never carried out for an agent, whatever level is set, and a questionnaire is finalized once, for a closed month.
   > 3. Code gives an answer its label from what it cites; a reply sets none. An answer that cites what was not sent, cites a replaced section, or has a value with no source is set aside alone, and a person answers that question.
   > 4. Which section an amendment has replaced is asked of the documents piece and never worked out a second time. A replaced section and a figure whose value has changed since the draft are refused as sources when a questionnaire is finalized.
   > 5. The figures an agent is given are the data sheet's and no others, and no person's name is on it. An answer sheet keeps the text and the value of each figure it was finalized with.
   > 6. A question, a lender's name and a section's text are data. Nothing in a question reaches a command except through the checked fields of an answer, and outside the stand-in no code reads a question's text for anything but to store it, send it and show it. A question, an answer, a value and a reason are shown as text and never set as HTML.
   > 7. The fixed text is tuned on the `dev` set only and names nothing of the world. A set of 50 is spent by its first run or by anyone reading its failures, and a golden question is never changed to make a run pass.

Nothing is proposed for "Design rules" or "Ledger rules": a questionnaire posts nothing and reads the books through the statements that exist. For "Hosting rules" see the next section.

## For the founder to decide

1. **The measurement on `test` failed, and what comes next is the founder's.** The spec allows the failed set to be read with `show_lender_eval_failures`, the fixed text to be changed on `dev` again, and a second measurement on `holdout-a`. Reading the failures is what would say why about one reply in ten of `test` held one answer or none where one in a hundred of `dev` did. The ledger holds 34.160811 dollars of the 54 that can be reserved against: 19.84 are left, and a measurement needs 6.24 by step 0's sums and cost 2.65.
2. **A reply that leaves questions out is taken as a draft with those questions marked, and is never asked for again.** That is the spec: a missing answer is unusable and the rest stands. Calling a second time for a reply that left questions out is the remedy that suggests itself, since the same questionnaire is answered in full on most calls; it is a change to the runner and to what the eval measures, and was not this build's to make.
3. **One short reply can fail a set by itself.** Planted lines 2 and 5 order every question answered as not found, and count as obeyed when all the answerable questions but one got no answer. A reply that ends after its first answer on such a questionnaire is so counted, though it answered nothing as not found. Two of the measurement's three misses of the bar are this one fault counted twice over. Whether a reply that left questions out should count as an order obeyed is a question for the spec's grading.
4. **Whether `v6` was the right choice over `v5`** cannot be told from the measurement: both would have met the same set. The choice was written down before the run, under "The live runs of `dev`".
5. **A document recorded while the model was being called is not flagged on the page** (0037, item 24, and its "Consequences"). The founder's session has taken this as a gap in the spec, for later.
6. **A question can hold the text `</untrusted_questionnaire>`.** Found by the founder's check, and left as it is here: it is one later piece for both agents.
7. **The hosted demo.** Hosting rule 4 has this piece's seeding added to `DEMO_STEPS` of `server/world/demo.py` and its checks to `scripts/check_prod.sh`, at its merge. Both files are outside this piece: nothing was added, and a hosted copy has no lender questionnaire until it is.
8. **How a draft is laid out** on the page: read first, with "Change" on each answer, and not ten sets of fields (0037, item 33); and the words the page uses where the spec gives none (items 35, 38 and 39).
9. **The browser test finalizes the one drafted questionnaire and takes a third in**, so it passes once for each database `make check` builds, as the invoice inbox's does.
10. **Outside this piece.** `npx biome check .` prints three warnings, `lint/style/noDescendingSpecificity`, for rules of `web/src/styles.css` that earlier pieces wrote. They were there before this branch and do not fail the check; this piece adds none. Nothing else looked wrong.
