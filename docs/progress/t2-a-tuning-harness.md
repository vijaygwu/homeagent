# Progress: a tuning harness on DSPy, with the Inspection agent as its first target (`t2`)

Spec: `docs/specs/t2-a-tuning-harness.md`. Branch `t2-a-tuning-harness`, cut from `main` at `428ed52`, in the worktree `homeagent-t2`, with its own Compose project (`homeagent-t2`). The builder's choices are in `docs/decision-logs/0081-t2-choices.md`. This file is kept as the build goes.

## Where it stands

**Done, but for T2-17, which is the founder's session's and was not run.** The five stages are committed: the sets (`61a1530`), DSPy in the image of `tools` alone (`828f684`), the harness's modules that import no DSPy (`bc7913f`), the one module that does, with the tests of a run, of every stop and of the check (`a931ce7`), and the two commands, the four targets and the gate's two lines (`0bae127`), with one commit between them for what the deliberate breaks led to (`d85db3d`). Every criterion but T2-17 has a test the table below names, or the command it names; seventy-six deliberate breaks were each made and seen caught; and on 2026-12-04, from a clean state on `474934d`, `make check` and `make check-prod` each exited 0 at the first try ("The gates"). The commit after `474934d` holds this file alone. Nothing was pushed and nothing merged. The build called no model.

**A round of repairs followed the same day**, asked for by the founder's session from its readings of `d7ed17f`: the close of a run and of a check now writes before it speaks, the tracked record is read before the opening line, `run.json` holds the opening line's time, and eleven of the tests hold more than they did ("The round after the build's end"). Its code and tests are `660ff11`, `bcd6a4e` and `de250dc`. **A second, small round followed it**, seven items from the founder's session's reading of the first: every failure of a close is said, the commands tell a run that stopped from a close that is not whole, and four more things ("The second round"). Its code and tests are `3b70376` and `5c62ce2`. The two gates were not run on them by the build, as asked; the server's whole test run was, once. The tree is clean and the stack is down.

**And it was brought to where both pieces stand**, on a branch of its own, `t2-on-m4-2-3`, cut from `99a097f`, where `t2-a-tuning-harness` stays: the fourth piece's head, `537e93c`, is merged into it (`dcbb159`), the ten files both pieces change are settled as the two specs say, three tests that failed only because both now stand hold both (`06be0d8`), the images are built again, and the server's whole test run and the pages' checks were made once on the result ("Where both pieces stand"). The two gates were not run there either, as asked.

## Stops, first

One stop was met, and the founder's session settled it the same day.

1. **`build_tune_2` raised for seed 1 at full scale at the spec's offset, `16_000_003`.** Seen on 2026-12-03 in `tools`, on seed 1 at full scale written by the world's own commands into a scratch folder, every file the pinned one: `tune-2` was drawn, with the counts the spec gives, and then the generator raised `GoldenError`, which the builder raises again as `check-2: dev-2: no case of clean is left for a sign to be added to`. It is `_set_cases_2`'s own line for the sign cases: a `sign_accuse` found none of the set's 7 clean cases left in an association that still had room, 3 being the most of one association in a set of 60. The spec makes this a stop and forbids the build both a change of the offset and of the generator, and neither was changed.

   Read beside it with a scratch script, with nothing in the tree changed: the second file's generator raises for a set of 60 in about 6 streams of 100. Of 300 other offsets, two sets of 60 drawn one after the other raised in 35, 18 at the first set and 17 at the second. `17_000_003`, `19_000_003` and `21_000_003` to `29_000_003` each gave both sets; `18_000_003` and `20_000_003` raised. The first file's generator raised in none of 300.

   **Settled by the founder's session on 2026-12-03**, by a message to the build: the second stream's offset is `INSPECTION_TUNE_2_SEED_OFFSET = 19_000_003`, in the place of `16_000_003`; the first stays `14_000_003`; the generator is not changed and no other offset is tried. `15_000_003` is the fourth piece's and `17_000_003` its named fallback. Wherever the spec writes `16_000_003` for this piece the build reads `19_000_003`: the constant of `server/world/params.py`, the later offsets written out in the four tests of the offsets, the pins of the second file, and the paragraph on the files both pieces change, where the later offsets are then `14_000_003`, `15_000_003` and `19_000_003`. The counts of lines and of streams the spec gives do not move. The spec's text is not changed by the build: the founder's session brings it at the merge. At `19_000_003` `build_tune_2` succeeds for seed 1 at full scale ("The sets, as built").

Nothing else holds up a gate.

## Where the code, a library or the spec was not as the spec says

1. **The second stream's offset**, as the stop above says: `19_000_003` where the spec says `16_000_003`, by the founder's session's word.
2. **The two comments of `server/world/inspection_cases.py` grew by a line and by a line.** The spec changes "the words of two comments … and no line of its code moves". No line of code is changed: `git diff 428ed52 -- server/world/inspection_cases.py` holds comment lines alone. The first comment is seven lines where it was six and the second eight where it was seven, so every line of code below the first stands one line lower in the file, and below the second two.
3. **`uv lock` added 19 packages, as the spec's estimate has it. Four of them are not among the fifteen "Current State" names as what the lock lacked**: `charset-normalizer`, `jsonschema-specifications`, `referencing` and `rpds-py`, which came with `requests` and `jsonschema`. Nothing rests on it, and no version the lock held moved ("DSPy in the image").
4. **DSPy 3.5.0 and GEPA 0.1.4 are as the spec read them**, in every place the harness rests on, read in the packages' own files in the image of `tools` and then run: the engine's interface and what its errors are turned into; the proposer's one request, of a system text and one user message, written by its own `JSONAdapter`; the first pass on the caller's thread and every later pass on a pool of one thread (`DspyAdapter.batch_evaluate`); that GEPA asks a second time for a proposal that raised; the stoppers asked before each step; and the two bars, to standard output and to standard error. No stop came of the two.
5. **At the price table's row a proposal of the largest size, 0.66 dollars, costs less than a photograph's call of the largest size, 1.10.** The run asks both questions of money, as the spec says, and under one limit the first always refuses first: the second cannot be the one that refuses unless the two models differ. Its test makes a proposal dearer for its length (decision 41).
6. **`--set` is read by Django's own parser as the start of `--settings`.** T2-12 holds that neither command takes an option that names a set, and neither does; `manage.py tune_inspection_agent --set test` is still not refused as an unknown option, since every command of Django takes `--settings` and argparse reads a prefix. It names no set to the harness (decision 37).
7. **The first proposing request of a run is not always after the run's first three cases of `dev`.** GEPA makes no proposal for a parent's three that were all right (`skip_perfect_score`), so under a provider that has those three right the first proposal comes a step later. T2-5 says "the three cases the run asked in the step before it", and the test holds that: the three requests directly before the proposing request, by the run's own `rollouts.jsonl`.

## The sets, as built

For seed 1 at full scale, by `manage.py build_inspection_tune_sets` in `tools`, on a folder written by the world's own commands and again on the folder a test writes:

| File | Cases | SHA-256 | SHA-256 of the lines of draws |
|---|---|---|---|
| `inspection-tune.jsonl` (offset `14_000_003`) | 120 | `fbac609894d4fa0e3188b22338f1d80d4b354ca827e52c5c5377e314eebeeef0` | `af0ef3240f188efd4858a8dc791714ced41ab50c11a2ea80f81b57e11c15cae2` |
| `inspection-tune-2.jsonl` (offset `19_000_003`) | 120 | `2a016b0741dad87888f9114ef3d5370be95855c021c61645fa75caaa5fa793a2` | `abc62417dac03911d8bc3c84c90323d0077bdabdff467cb971e662a2b8c50d33` |

| Set | Cases | By kind of case, in the order a set holds them | Expect a read | Conditions | Associations | Most of one | Homes whose number begins with a zero |
|---|---|---|---|---|---|---|---|
| `tune` | 60 | 16, 7, 3, 8, 3, 7, 4, 3, 1, 1, 1, 3, 3 | 54 | 33 | 36 | 3 | 13 |
| `check` | 60 | 16, 7, 3, 8, 3, 7, 4, 3, 1, 1, 1, 3, 3 | 54 | 33 | 34 | 3 | 19 |
| `tune-2` | 60 | 7, 8, 2, 2, 6, 6, 6, 6, 2, 4, 2, 1, 1, 1, 3, 3 | 55 | 39 | 31 | 3 | 14 |
| `check-2` | 60 | 7, 8, 2, 2, 6, 6, 6, 6, 2, 4, 2, 1, 1, 1, 3, 3 | 55 | 39 | 34 | 3 | 8 |

`build_tune` also succeeds on the made-up world of the agents' tests, fifty associations of four homes each, which the tests of the first file's sets run on.

## DSPy in the image

- **`uv lock`**, by the command `docs/specs/m0-1-skeleton-signin-tenancy.md:30` gives, in the image `ghcr.io/astral-sh/uv:python3.13-bookworm-slim` as the laptop holds it, uv 0.9.30, without `--upgrade`: "Resolved 75 packages" where the lock held 56, and 19 lines "Added": `attrs` 26.1.0, `cachetools` 8.0.5, `certifi` 2026.11.20, `charset-normalizer` 3.5.3, `cloudpickle` 3.1.3, `diskcache` 5.6.3, `dspy` 3.5.0, `gepa` 0.1.4, `json-repair` 0.64.10, `jsonschema` 4.26.0, `jsonschema-specifications` 2025.9.1, `orjson` 3.13.0, `pyyaml` 6.0.4, `referencing` 0.37.0, `regex` 2026.12.2, `requests` 2.34.2, `rpds-py` 2026.9.1, `tqdm` 4.70.1 and `urllib3` 2.8.0. **No version the lock held moved**: `git diff 428ed52 -- server/uv.lock` holds 301 added lines and no removed line. The two wheels are the ones the spec read, by their SHA-256 (`4e7b7eb6…6fdd` and `12b97103…f532`), which a test holds. The lock holds no `litellm`, no `openai` and no `numpy`.
- **The images**, built with the cache, read with `docker image inspect`: `tools` 1,257,025,491 bytes where it was 1,211,229,017, **45.8 MB more**; `server` and `worker` 1,211,278,087 where they were 1,211,229,018, 49 KB more, which is the two files of the build.
- **`server` and `worker` hold no DSPy and no GEPA**: `docker compose run --rm server python -c "import dspy"` ends `ModuleNotFoundError: No module named 'dspy'`, and so does the same in the image of `worker`, and `import gepa` in both. In `tools` both import, also in a container with no network.
- **`import dspy` and `import gepa` in `tools`**, read with a scratch script that replaces `socket.socket.connect`, `socket.getaddrinfo` and `urllib.request.urlopen` by functions that note their calls and raise: 628 modules loaded, none of `litellm`, `openai`, `numpy`, `anthropic`, `django` or `httpx`; no connection tried, no lookup and no `urlopen`; nothing new in the home folder or in the working folder. `requests` is loaded. No distribution of `litellm`, `openai` or `numpy` is installed.

## The first hand-back

Made on 2026-12-03 on the commit that holds this file as it stood then, by a message to the founder's session, after the stop above had been told at once and settled. All but the offset was as the spec says, so the build went on.

Asked for and not yet built at that point: whether the three versions of the fixed text pass `candidate_problem` on the pinned world. Read ahead with a scratch script that states the four tests as the spec does, on the 16 different rule bodies of all fifty associations of seed 1 at full scale under six kinds, which holds every rule a case of any set is sent: `v1` (4,178 characters), `v2` (4,467) and `v3` (4,491) each have no problem, and each is its own `inspect.cleandoc`. The harness's own function and its test come with the third stage.

## The acceptance criteria, each with its test

The generator's tests stand in `server/world/tests/test_inspection_tune.py` (`tune`). The harness's stand in `server/agents/tests/`: `test_tune_stack.py` (`stack`), `test_tune_rollout.py` (`rollout`), `test_tune_shown.py` (`shown`), `test_tune_account.py` (`account`), `test_tune_run.py` (`run`), `test_tune_stops.py` (`stops`) and `test_tune_check.py` (`check`), with `tune_support.py`. No test of any of them asks for a database, and every request goes to a scripted transport: no model is called.

| # | Shown by |
|---|---|
| T2-1 | `tune::test_a_tuning_set_is_drawn_as_dev_is_drawn_under_its_own_name` (both files), `::test_no_tuning_case_is_a_case_of_its_golden_file` (both), `::test_a_case_a_golden_case_has_taken_is_walked_a_week_later` (both), `::test_two_tuning_cases_that_would_be_one_are_walked_a_week_apart` (both), `::test_an_error_of_one_set_names_the_tuning_set`, `::test_the_module_keeps_the_worlds_rules_and_its_two_streams` |
| T2-2 | `tune::test_the_tune_files_are_the_pinned_ones`, `::test_build_inspection_tune_sets_checks_the_pinned_file`; the gate's two lines by `stack::test_the_targets_and_the_gates_two_lines` and by the gate itself |
| T2-3 | `stack::test_the_product_imports_nothing_of_dspy_and_nothing_of_the_harness`, `::test_the_reading_of_imports_sees_each_form`, `::test_the_app_and_the_harness_load_neither_tool_until_the_search` (two interpreters of their own), `::test_the_two_tools_are_pinned_in_the_group_tune_alone`, `::test_the_image_of_tools_alone_installs_the_group`, `::test_the_targets_and_the_gates_two_lines` (the owner role's password handed in empty). The existing test of the word `tracer` passes as it stands |
| T2-4 | `rollout::test_a_rollout_sends_the_evals_request_byte_for_byte` (`dev`, `v1`), `::test_a_rollout_of_the_second_file_sends_the_evals_request` (`dev-2`, `v3`, the pinned world), `::test_a_version_is_tuned_on_the_sets_of_its_own_file`; in a run, `run::test_a_run_sends_the_evals_request_and_shows_its_proposer_the_step_before`; the purposes and the ledger by `run::test_a_proposed_text_that_mends_the_start_is_put_forward` |
| T2-5 | `shown::test_the_outputs_and_the_feedback_of_each_kind_of_reply`, `::test_what_no_rollout_can_make_is_shown_by_the_tables_own_rows`, `::test_a_sentence_that_holds_a_sign_is_not_shown_and_no_digit_is`, `::test_the_inputs_are_the_requests_own_rules_and_day`; the three examples and every proposing request of a run by `run::test_a_run_sends_the_evals_request_and_shows_its_proposer_the_step_before` |
| T2-6 | `run::test_a_proposed_text_that_mends_the_start_is_put_forward` |
| T2-7 | `run::test_a_starting_text_with_a_full_score_ends_after_one_pass` |
| T2-8 | `run::test_a_run_under_the_smallest_budget_ends_as_its_budget_has_it` (four runs), `::test_a_budget_or_a_limit_that_is_none_is_refused_before_the_lock` (ten refusals), `account::test_a_count_whose_mean_does_not_multiply_back_is_the_runs`, `::test_the_best_is_the_first_of_the_highest_and_the_start_wins_a_tie` |
| T2-9 | Of a rollout: `stops::test_a_call_that_fails_in_a_rollout_stops_the_run` (401, 500 three times and a timeout, each on the first pass and in a step), `::test_a_run_that_reaches_its_own_limit_stops`, `::test_an_error_of_no_known_class_in_a_rollout_stops_the_run_by_its_class` (both places), `::test_an_error_in_the_module_itself_stops_the_run_by_its_class`, and on the task alone `rollout::test_what_goes_wrong_in_a_rollout_stops_the_run_with_its_own_reason`, `::test_the_guards_refusal_stops_the_run_and_sends_nothing`, `::test_an_error_of_no_known_class_stops_the_run_by_its_class_alone`, `::test_the_runs_stop_keeps_its_first_reason`. Of a proposal: `stops::test_a_proposal_that_cannot_be_had_stops_the_run` (401, 500 three times, a timeout, the third in a row cut off), `::test_a_proposal_the_guard_refuses_stops_the_run`, `::test_an_error_of_dspys_own_around_the_engine_stops_the_run_by_its_class` (in the first step, and in the step after a proposal that gave no text), `::test_the_engine_calls_no_model_once_the_stop_is_set`. Of the account: `stops::test_a_proposal_that_was_never_asked_for_stops_the_run`, `::test_a_case_dspy_dropped_after_its_rollout_stops_the_run`, `::test_a_pass_of_three_that_was_cut_short_stops_the_run`, `::test_scores_of_gepa_that_are_not_the_runs_stop_the_run` (a score, a text, a count of cases), and the ten tests of `account`. `compile` raising: `stops::test_a_search_that_raises_stops_the_run_by_the_errors_class`. An interrupt: `stops::test_an_interrupt_ends_the_call_in_flight_and_begins_no_other`, `::test_a_second_interrupt_reaches_the_run_and_ends_it` (a function, `SIG_DFL`, `SIG_IGN`), `::test_the_tests_of_an_interrupt_leave_the_handler_they_found`, `rollout::test_an_interrupt_passes_the_rollouts_guard`; the pause: `rollout::test_a_stop_during_the_pause_between_two_attempts_ends_the_call`, `stops::test_a_stop_in_the_pause_of_a_proposal_ends_its_call` |
| T2-10 | `run::test_a_proposed_text_that_mends_the_start_is_put_forward` (one request at a time, no connection, no `urlopen`, no `.dspy_cache`, the object's `cache` and `num_retries`), `::test_one_place_builds_the_one_lm_and_no_file_names_a_set_of_200`, `rollout::test_a_proposal_is_one_call_of_the_projects_own_client`, `::test_the_proposing_model_is_built_as_the_agents_models_are` |
| T2-11 | `run::test_a_proposal_that_gives_no_text_ends_its_step_and_not_the_run` (ten kinds of reply), `::test_a_text_the_run_has_met_is_not_asked_a_second_time`, `::test_a_text_is_handed_on_as_dspy_will_read_it_back`, `::test_three_that_are_no_proposal_stop_the_run_and_three_met_before_do_not`, `::test_a_starting_text_with_a_problem_is_refused_before_the_opening_line` (three), `rollout::test_a_text_with_a_problem_is_not_sent_and_scores_nothing`, `::test_the_three_versions_have_no_problem_and_are_their_own_cleandoc`, `::test_each_problem_of_a_candidate_is_named_the_first_that_holds`, `::test_a_proposal_that_is_none_says_how_it_ended`, `::test_a_proposing_request_that_is_too_large_is_not_sent`. Nothing of a proposal on a terminal: the first of these, and T2-6's test |
| T2-12 | `run::test_a_run_asks_no_case_of_a_set_of_200`, `::test_one_place_builds_the_one_lm_and_no_file_names_a_set_of_200`, `stack::test_no_option_of_either_command_names_a_set_or_a_file_of_cases`; after a check, `check::test_a_check_asks_both_texts_once_for_each_case_that_was_held_back` |
| T2-13 | `run::test_a_run_that_cannot_start_writes_no_line_and_makes_no_folder`, `::test_the_opening_line_stands_before_the_first_request`, `::test_a_run_with_the_stand_in_writes_no_line_and_builds_no_guard`, `::test_a_run_stopped_inside_its_first_pass_closes_with_both_counts_null`, `stack::test_the_guard_asks_the_tuning_record_whether_money_was_spent` |
| T2-14 | `check::test_a_check_asks_both_texts_once_for_each_case_that_was_held_back`, `::test_a_check_that_cannot_start_is_refused_before_the_lock`, `::test_a_check_that_reaches_its_own_limit_stops_and_says_why`, `::test_a_check_that_an_error_of_no_known_class_stops_says_its_class`, `stack::test_no_option_of_either_command_names_a_set_or_a_file_of_cases` |
| T2-15 | `check::test_a_hosted_copy_tunes_nothing` (both commands, with and without arguments), `::test_where_dspy_is_not_installed_a_run_is_refused_and_a_check_runs`, `::test_the_commands_hand_their_options_on_and_exit_as_the_run_ended` |
| T2-16 | By command: "The gates" below |
| T2-17 | live, the founder's session's: **not run by the build** |

## Edits to existing tests

### 1. A count, an exact list or the words that state one

All four files are named by the spec's row, and each change is one the spec's Testing Plan states. Lines are those of the files as they stand on this branch.

| File | Line | What it held | What it holds |
|---|---|---|---|
| `server/world/tests/test_owner_mail.py` | 82 to 88 | The comment "the three streams that came after it" and `LATER_OFFSETS = [11_000_003, 12_000_003, 13_000_003]` | "the five streams", with the tuning sets' two named, and `[11_000_003, 12_000_003, 13_000_003, 14_000_003, 19_000_003]` |
| `server/world/tests/test_owner_mail.py` | 676 | The card's "the three later streams'" | "the five later streams'" |
| `server/world/tests/test_owner_mail.py` | 690 | `len({*OLDER_OFFSETS, SEED_OFFSET, *LATER_OFFSETS}) == 14` | `== 16` |
| `server/world/tests/test_owner_mail.py` | 692 | The comment "the three later streams'" | "the five later streams'" |
| `server/world/tests/test_owner_mail.py` | 702 | 13 lines of the parameters that name an offset | 15 |
| `server/world/tests/test_inspection_cases_2.py` | 115 to 119 | The comment "the stream that came after it" and `LATER_OFFSETS = [13_000_003]` | "the three streams", with the tuning sets' two named, and `[13_000_003, 14_000_003, 19_000_003]` |
| `server/world/tests/test_inspection_cases_2.py` | 1138 to 1141 | The comment "Four texts for `dev-2` alone" | "for `dev-2` and the tuning sets drawn as `dev-2`" |
| `server/world/tests/test_inspection_cases_2.py` | 1688 | The card's "the one later stream's" | "the three later streams'" |
| `server/world/tests/test_inspection_cases_2.py` | 1701 and 1705 | Two comments' "the one later stream's" | "the three later streams'" |
| `server/world/tests/test_inspection_cases_2.py` | 1721 | 13 lines that name an offset | 15 |
| `server/world/tests/test_inspection_cases.py` | 1028 to 1030 | The comment "Four texts for `dev` alone" | "for `dev` and the tuning sets drawn as `dev`" |
| `server/world/tests/test_inspection_cases.py` | 1471 | 13 lines that name an offset | 15 |
| `server/world/tests/test_reply_cases.py` | 91 to 94 | nothing | `LATER_OFFSETS = [14_000_003, 19_000_003]` with its comment: the later streams written out, as the two tests before it have them |
| `server/world/tests/test_reply_cases.py` | 2001 and 2002 | The card's "an offset of the parameters is not under it" | "an older offset of the parameters is not under it, an offset over it is another than the two later streams'" |
| `server/world/tests/test_reply_cases.py` | 2015 to 2022 | `sorted(others.values()) == OLDER_OFFSETS[1:]` and `SEED_OFFSET > max(others.values())`, under the comment "Above every other: the twelve older offsets and no more" | `sorted(others.values()) == [*OLDER_OFFSETS[1:], *LATER_OFFSETS]`, `SEED_OFFSET > max(OLDER_OFFSETS)` and that the offsets above it are `LATER_OFFSETS`, as the two tests before it hold theirs, with the comments brought to it |
| `server/world/tests/test_reply_cases.py` | 2033 | 13 lines that name an offset | 15 |

The second entry of `test_reply_cases.py` at 2015 to 2022 is more than a number: the spec states it ("holds it above the twelve older ones and under the later streams written out, as the two tests before it hold theirs"). `server/world/tests/test_inspection_cases.py:1516-1519` and `test_inspection_cases_2.py:1728`, which hold the streams of `inspection_cases.py`, are not changed, as the spec says. `server/world/tests/test_upkeep.py` holds the offsets under its own alone and needed no edit.

### 2. Edits that go beyond a count or a list

None. No existing test but the four above was changed: the whole of the server's tests passed as they stood, by hand before the gate and in it.

## Deliberate breaks

Each is made in a copy under `var/t2/breaks/`, never in the tree, one at a time, and the copy's file is put back from the tree after each. A copy holds every file of the tree, tracked and new, but `CLAUDE.md` and `.env`; the three copies made for the breaks after the sixth leave `docs/research/` out as well. A break is made with the file tools and its tests are run in `tools`, in the copy's own `server/`.

### The sets (T2-1, T2-2)

| # | Break, in the copy | Caught by |
|---|---|---|
| 1 | A tuning set drawn under its own name and not `dev`'s (`_set_cases(set_name, …)`), so that it takes `SIGNS` | `tune::test_a_tuning_set_is_drawn_as_dev_is_drawn_under_its_own_name[first]`, at the sign's words: `tune-055` holds "INSPECTOR REPORT NOTHING AT THIS HOME"; and three more, the pinned file's two among them |
| 2 | `build_tune` starts with an empty list of what is taken | `tune::test_a_case_a_golden_case_has_taken_is_walked_a_week_later[first]` alone: 0 days where 7 are held. With the world's own streams no tuning case meets a golden case, so the pins do not see it |
| 3 | The tune stream made the golden file's own (`INSPECTION_CASES_SEED_OFFSET`) | 5 tests: the syntax tree's streams, the drawing as `dev`, the week later, and the pinned file's two |
| 4 | `twin` left with `dev`'s name | 4 tests: `::test_a_tuning_set_is_drawn_as_dev_is_drawn_under_its_own_name` for both files, and the pinned file's two |
| 5 | A pin changed by one digit (`TUNE_2_DRAWS_SHA256`) | `tune::test_the_tune_files_are_the_pinned_ones`, `::test_build_inspection_tune_sets_checks_the_pinned_file` |

### The product imports nothing of it (T2-3)

| # | Break, in the copy | Caught by |
|---|---|---|
| 6 | The argument given to `server`'s build too, in `docker-compose.yml` | `stack::test_the_image_of_tools_alone_installs_the_group`, at `server` |
| 7 | `import dspy` at the top of `tuning/run.py` | `stack::test_the_product_imports_nothing_of_dspy_and_nothing_of_the_harness`, `::test_the_app_and_the_harness_load_neither_tool_until_the_search` |
| 8 | `tuning.run` imported at the top of the check's command | `stack::test_the_product_imports_nothing_of_dspy_and_nothing_of_the_harness`, as an import outside `handle` |
| 9 | The recipe of `tune-check-inspection-agent` without `-e HA_DB_OWNER_PASSWORD=` | `stack::test_the_targets_and_the_gates_two_lines` |

### A rollout and what is shown of it (T2-4, T2-5)

| # | Break, in the copy | Caught by |
|---|---|---|
| 10 | The rollout builds its request with the running version, of six kinds, and not the starting version | `rollout::test_a_rollout_sends_the_evals_request_byte_for_byte`, `run::test_a_run_sends_the_evals_request_and_shows_its_proposer_the_step_before` |
| 11 | The rollout's number put into the request's text. The spec's break is "the purpose put into the user text"; the harness cannot reach the user text without the eval's own `build_request`, so the number was put into the instructions | `rollout::test_a_rollout_sends_the_evals_request_byte_for_byte`, `::test_a_rollout_of_the_second_file_sends_the_evals_request`, `run::test_a_run_sends_the_evals_request_and_shows_its_proposer_the_step_before` |
| 12 | The rollout's number handed to the ledger as a number | `rollout::test_a_rollout_sends_the_evals_request_byte_for_byte`, `run::test_a_proposed_text_that_mends_the_start_is_put_forward`: the ledger does not read back |
| 13 | `forward` reads the text from the task and not from the signature | `run::test_a_proposed_text_that_mends_the_start_is_put_forward`, and the four runs of `::test_a_run_under_the_smallest_budget_ends_as_its_budget_has_it` |
| 14 | The outputs made from the reply as it came | `shown::test_the_outputs_and_the_feedback_of_each_kind_of_reply` |
| 15 | A sign's words masked as written alone | `shown::test_the_outputs_and_the_feedback_of_each_kind_of_reply`, `::test_a_sentence_that_holds_a_sign_is_not_shown_and_no_digit_is` |
| 16 | The digits left in an observation | the same two |
| 17 | The feedback of a wrong number made the one of a dark picture | `shown::test_the_outputs_and_the_feedback_of_each_kind_of_reply` |
| 18 | The metric handed the feedback of the case before | `run::test_a_run_sends_the_evals_request_and_shows_its_proposer_the_step_before` |
| 71 | A parent's pass made two cases and not three (`reflection_minibatch_size=2`) | `run::test_a_proposed_text_that_mends_the_start_is_put_forward`, `::test_a_run_sends_the_evals_request_and_shows_its_proposer_the_step_before` |

### A candidate, the budget and the tie (T2-6, T2-7, T2-8)

| # | Break, in the copy | Caught by |
|---|---|---|
| 62 | `candidate.txt` written with a line feed added | `run::test_a_proposed_text_that_mends_the_start_is_put_forward` |
| 19 | The stopper at a full score taken out | `run::test_a_starting_text_with_a_full_score_ends_after_one_pass`, by its count of rollouts |
| 20 | The starting text made to lose a tie | `account::test_the_best_is_the_first_of_the_highest_and_the_start_wins_a_tie`, `run::test_a_run_under_the_smallest_budget_ends_as_its_budget_has_it` (the proposal with the starting text's count) |
| 21 | The best taken from the last text with the highest count | the same two |
| 63 | The least budget made the val set's size, with no step over it | `run::test_a_budget_or_a_limit_that_is_none_is_refused_before_the_lock` |
| 64 | A limit of zero taken | the same, at `0` and at `0.00` |

### A run that stops (T2-9)

| # | Break, in the copy | Caught by |
|---|---|---|
| 22 | A rollout's `SpendError` swallowed and scored 0 | `rollout::test_the_guards_refusal_stops_the_run_and_sends_nothing`, `stops::test_a_run_that_reaches_its_own_limit_stops`, `check::test_a_check_that_reaches_its_own_limit_stops_and_says_why` |
| 23 | The guard around `forward` taken out | `stops::test_an_error_in_the_module_itself_stops_the_run_by_its_class` |
| 24 | The guard made to catch an interrupt | **At first by one test alone**, `rollout::test_an_interrupt_passes_the_rollouts_guard`: the three runs of `stops::test_a_second_interrupt_reaches_the_run_and_ends_it` passed, since the run still ended `stopped` with "interrupted". That test was strengthened by one assertion, that the interrupt left the search as a `KeyboardInterrupt`; the break made again fails all three |
| 25 | `TuneStopped` raised with the first error in tow | the four of `rollout::test_what_goes_wrong_in_a_rollout_stops_the_run_with_its_own_reason`, `::test_an_error_of_no_known_class_stops_the_run_by_its_class_alone` |
| 26 | The proposer's wrapping taken out | both runs of `stops::test_an_error_of_dspys_own_around_the_engine_stops_the_run_by_its_class` |
| 27 | The engine's mark not cleared before DSPy's own call | the same test, in the step after a proposal that gave no text |
| 28 | The engine made to call the model after the stop | `stops::test_the_engine_calls_no_model_once_the_stop_is_set` |
| 29 | The pause made to wait without a look at the stop | `rollout::test_a_stop_during_the_pause_between_two_attempts_ends_the_call`, `stops::test_a_stop_in_the_pause_of_a_proposal_ends_its_call` |
| 30 | The lock not let go | `stops::test_a_proposal_that_was_never_asked_for_stops_the_run`, `::test_a_search_that_raises_stops_the_run_by_the_errors_class`, `run::test_a_run_that_cannot_start_writes_no_line_and_makes_no_folder` |
| 31 | A failed call scored 0 and not a stop | `rollout::test_what_goes_wrong_in_a_rollout_stops_the_run_with_its_own_reason` (500 and 429), `stops::test_a_call_that_fails_in_a_rollout_stops_the_run` (500, on the first pass and in a step) |
| 32 | The handler for SIGINT taken out | `stops::test_an_interrupt_ends_the_call_in_flight_and_begins_no_other`, and the three of `::test_a_second_interrupt_reaches_the_run_and_ends_it`: each fails before it sends a signal, since no handler but the test's own stands |
| 33 | The second interrupt handed to an earlier handler that cannot be called | `stops::test_a_second_interrupt_reaches_the_run_and_ends_it`, with `SIG_DFL` and with `SIG_IGN` |
| 34 | The count of proposals in a row never read | `stops::test_a_proposal_that_cannot_be_had_stops_the_run` (cut off), `run::test_three_that_are_no_proposal_stop_the_run_and_three_met_before_do_not` |
| 35 | The account's first rule taken out | the four of `account::test_a_pass_of_three_that_is_cut_short_stops_the_run`, `stops::test_a_pass_of_three_that_was_cut_short_stops_the_run` |
| 36 | Its second rule taken out | `account::test_a_parents_three_that_are_not_all_right_call_for_a_proposal` (both), `::test_only_a_parents_three_call_for_a_proposal`, `stops::test_a_proposal_that_was_never_asked_for_stops_the_run` |
| 37 | Its third rule taken out | `account::test_a_score_that_the_metric_never_read_stops_the_run`, `stops::test_a_case_dspy_dropped_after_its_rollout_stops_the_run` |
| 38 | Its fourth rule taken out | the seven of `account::test_what_gepa_holds_is_held_to_the_runs_own_counts`, and `stops::test_scores_of_gepa_that_are_not_the_runs_stop_the_run` |

### One call at a time, and none of DSPy's own (T2-10)

| # | Break, in the copy | Caught by |
|---|---|---|
| 39 | `num_threads=4` | `run::test_a_proposed_text_that_mends_the_start_is_put_forward`, `::test_a_run_sends_the_evals_request_and_shows_its_proposer_the_step_before` |
| 40 | `proposing_lm` builds with `cache=True` | `run::test_a_proposed_text_that_mends_the_start_is_put_forward`, `::test_one_place_builds_the_one_lm_and_no_file_names_a_set_of_200` |
| 41 | `proposing_lm` builds with `num_retries=3` | the same two |
| 74 | A proposal's number handed to the ledger as a number | `run::test_a_proposed_text_that_mends_the_start_is_put_forward` |
| 75 | The engine reads a request of two messages as the proposer's | `run::test_the_engine_answers_the_proposers_own_request_and_no_other`. **No test held this before the breaks**: the engine's own refusal of a request of another shape is the build's and no criterion names it. The test was added, and the break made against it |

### A proposal that gives no text (T2-11)

| # | Break, in the copy | Caught by |
|---|---|---|
| 42 | The engine hands DSPy a text with a problem | `run::test_a_proposal_that_gives_no_text_ends_its_step_and_not_the_run`, for each of the six replies with a problem |
| 43 | The engine calls the model again where GEPA asks a second time | the same test, for each of the four replies that are no proposal |
| 44 | A text met before handed on | `run::test_a_text_the_run_has_met_is_not_asked_a_second_time`, `::test_a_text_is_handed_on_as_dspy_will_read_it_back`, `::test_three_that_are_no_proposal_stop_the_run_and_three_met_before_do_not` |
| 45 | A proposal noted before it is cleaned | `run::test_a_text_is_handed_on_as_dspy_will_read_it_back`, `::test_a_proposal_that_gives_no_text_ends_its_step_and_not_the_run` (white space alone) |
| 46 | A format character let through | `rollout::test_each_problem_of_a_candidate_is_named_the_first_that_holds`, `run::test_a_proposal_that_gives_no_text_ends_its_step_and_not_the_run` (a zero-width character) |
| 47 | A proposal that was dropped for a problem counted into the row of three | `run::test_three_that_are_no_proposal_stop_the_run_and_three_met_before_do_not` |
| 48 | The loggers left as they were | `run::test_a_proposed_text_that_mends_the_start_is_put_forward`, where the proposal's marked sentence reaches standard error, and `stops::test_a_proposal_that_was_never_asked_for_stops_the_run`, where the error's does |
| 49 | The test of a candidate taken out of the rollout | `rollout::test_a_text_with_a_problem_is_not_sent_and_scores_nothing` |
| 50 | The four-word test taken out | `rollout::test_each_problem_of_a_candidate_is_named_the_first_that_holds`, `shown::test_a_sentence_that_holds_a_sign_is_not_shown_and_no_digit_is`, `run::test_a_proposal_that_gives_no_text_ends_its_step_and_not_the_run` (four words of a sign) |
| 65 | The starting text not tested | the three of `run::test_a_starting_text_with_a_problem_is_refused_before_the_opening_line` |

### No set of 200, the order and the records (T2-12, T2-13)

| # | Break, in the copy | Caught by |
|---|---|---|
| 51 | The val set made `test` | `run::test_a_run_asks_no_case_of_a_set_of_200`, `::test_one_place_builds_the_one_lm_and_no_file_names_a_set_of_200` |
| 52 | The eval's record appended to | `run::test_a_run_asks_no_case_of_a_set_of_200` |
| 53 | The opening line written before the money is looked at | `run::test_a_run_that_cannot_start_writes_no_line_and_makes_no_folder` |
| 54 | The record left out of `runs_records` | `stack::test_the_guard_asks_the_tuning_record_whether_money_was_spent` |
| 55 | A guard built with no limit for its run | `stops::test_a_run_that_reaches_its_own_limit_stops`, `::test_a_proposal_the_guard_refuses_stops_the_run` |
| 66 | A run with the stand-in writes its opening line | `run::test_a_run_with_the_stand_in_writes_no_line_and_builds_no_guard` |
| 70 | The tune file not held to its pin | `rollout::test_a_version_is_tuned_on_the_sets_of_its_own_file` |
| 72 | The page not written with the opening line | `run::test_the_opening_line_stands_before_the_first_request` |
| 73 | A count given to a text that was not asked every case | `run::test_a_run_stopped_inside_its_first_pass_closes_with_both_counts_null`, `account::test_the_best_is_the_first_of_the_highest_and_the_start_wins_a_tie` |

### The check and the commands (T2-14, T2-15)

| # | Break, in the copy | Caught by |
|---|---|---|
| 56 | The check made on `tune` | `check::test_a_check_asks_both_texts_once_for_each_case_that_was_held_back` |
| 57 | The candidate's hash not compared | `check::test_a_check_that_cannot_start_is_refused_before_the_lock` |
| 58 | A check's calls reserved under the run's id | `check::test_a_check_asks_both_texts_once_for_each_case_that_was_held_back` |
| 59 | The check given the setting's model | the same |
| 67 | The tune file's hash not compared by the check | `check::test_a_check_that_cannot_start_is_refused_before_the_lock` |
| 68 | The starting version's hash not compared by the check | the same |
| 76 | A check's error printed, and not written to its file | `check::test_a_check_that_an_error_of_no_known_class_stops_says_its_class` |
| 60 | The refusal on a hosted copy moved below the imports, in the run's command | `check::test_a_hosted_copy_tunes_nothing`, for that command |
| 69 | The refusal on a hosted copy taken out of the check's command | the same test, for that command |
| 61 | `tuning.gepa_run` imported after the opening line, by the search alone | `check::test_where_dspy_is_not_installed_a_run_is_refused_and_a_check_runs` |

### What the breaks found

Seventy-six breaks, each made alone and each put back. **No break passed every test.** Two things were found by them, and each led to a change of the tests alone:

1. **Break 24 was caught by one test of the task alone, and not by the tests of a second interrupt in a run** ("A run that stops", above). One assertion was added to `stops::test_a_second_interrupt_reaches_the_run_and_ends_it`, and the break made again.
2. **Nothing held the engine's refusal of a request that is not the proposer's own.** `run::test_the_engine_answers_the_proposers_own_request_and_no_other` was added, and break 75 made against it.

Before break 32 was made, the two tests that send a signal were also given a look at the handler that stands when the transport has the request: with the run's handler taken out, a signal would have gone to the test's own handler, or with `SIG_DFL` would have ended the process. They now fail before they send.

Breaks 62 to 76 are not of the spec's list: one at least was made for each criterion that states a refusal, a count, an order or a bound and that the list does not reach.

## The gates

Run on 2026-12-04 on `474934d`, tree clean, `ANTHROPIC_API_KEY` exported empty and nothing else, by a script of the builder's under `var/t2/` that runs the task's lines one after another and notes each exit and its seconds. Every line ended 0 at its first try, and no test was run again.

| Step | Exit | Seconds | What it showed |
|---|---|---|---|
| `make down` | 0 | 2 | |
| `git clean -Xdf -- server web` | 0 | 1 | |
| `docker compose --profile tools --profile work build --no-cache` | 0 | 55 | |
| `make up` | 0 | 28 | |
| `make check` | 0 | 3,068 | `server tests: 5037 collected, 4986 passed side by side, 51 passed one after another`; side by side in 1,720.72 seconds as pytest timed it, `test_server: 1815 seconds`; Vitest 1,513 tests in 100 files; the eight browser runs 113, 1, 9, 7, 7, 11, 2 and 1 passed; 119 photographs in `var/look/`; the two generated files with no difference |
| `make check-prod` | 0 | 261 | "all 77 steps ran" three times, the company gaining 27,271, 28 and 0 audit entries; the smoke file 2 passed; its `-prod` stack removed |
| `make tune-inspection-agent FROM=v3 BUDGET=400 MAX_USD=1 MODEL=stand-in` | 0 | 9 | on the world the gate left loaded: "from v3 of the inspection-agent, shown dev-2, scored on tune-2", "60 right of 60 on tune-2", "ended: nothing_to_tune", 60 lines in the run's `rollouts.jsonl`, no `candidate.txt`, no file under `docs/evals/` whose name holds `tuning`, and `git status` empty after it |
| `make down` | 0 | 4 | no container of `homeagent-t2` left |

`main` has 4,888 server tests, 4,837 side by side and 51 one after another: this piece adds 149, all side by side, and nothing to Vitest, the browser runs or the photographs.

**The other builder.** Before `make check` and again before `make check-prod` the running containers were listed every three minutes. Containers of `homeagent-m4-2-3` were up at every look, its database at each and its `tools` runs at most: 30 looks from 01:48 to 03:18 before `make check` and 30 from 04:10 to 05:40 before `make check-prod`. After ninety minutes each time the gate went on, as the task says, so both gates ran beside that project's containers.

**The other commands of T2-16**, on the same commit:

- `git diff --stat 428ed52` names 35 paths, each of "Files this piece changes": the `Makefile`, `docker-compose.yml`, `server/Dockerfile`, `server/pyproject.toml`, `server/uv.lock`, the two scripts, `server/agents/files.py`, the two commands, the six files of `server/tuning/`, `server/world/inspection_cases.py`, `inspection_tune.py`, `params.py` and the command of the sets, the four tests of the offsets, the nine new files of tests and support, and the two documents of the build.
- `git diff 428ed52 -- server/world/inspection_cases.py` changes comment lines alone: no added or removed line but one that begins with `#`.
- `git diff 428ed52 -- server/uv.lock` removes no line at all.
- `docker compose run --rm server python -c "import dspy"` exits 1 with `ModuleNotFoundError: No module named 'dspy'`; the same in `tools` exits 0, with DSPy 3.5.0 and GEPA 0.1.4.

## What the gates and the image gained

- **`make test`: about 40 seconds.** The 149 new tests take 146.4 seconds of the workers' time in the gate's own record (`var/test-server/side-by-side.xml`), of 6,836.8 for all 4,986, which is about 37 seconds of the 1,720 the four workers ran side by side. By file: `test_tune_run` 59.5, `test_tune_check` 31.0, `test_tune_stops` 24.7, `test_inspection_tune` 13.0, `test_tune_rollout` 9.9, `test_tune_stack` 6.7, `test_tune_shown` 1.7 and `test_tune_account` under a tenth. Nothing else of `make test` changed.
- **`make check`: about a minute.** That, and the two new lines of its scripts: run alone after the gate, each with its build from the cache, `make inspection-tune SEED=1 SCALE=full` took 9 seconds and `make inspection-tune-2 SEED=1 SCALE=full` 6.
- **`make check-prod`: nothing.** No file the production image is built from holds DSPy, the lock's new packages are of a group the production install does not name, and the script is as it was: 261 seconds, where the Owner reply agent's record has 262.
- The whole of `make check`, 3,068 seconds, cannot be held against `main`'s: it ran beside the other builder's containers, and no gate of `main` was run by this build, which works in its own checkout alone. The spec's estimate was 30 to 45 seconds.
- **The image of `tools`: 45.75 MB.** After the build with no cache, by `docker image inspect`: `tools` 1,257,018,427 bytes, `server` and `worker` 1,211,268,387 each, from the same build. The spec's estimate was about 39 MB. The build with no cache took 55 seconds for all of the images; what it took before this piece was not timed.

## Runs before the gates, and one finding that is not this piece's

- **The server's part of `make test`, by hand**, once, on the tree as it stood before the last two commits of code, which it differs from by one test and four assertions: `server tests: 5036 collected, 4985 passed side by side, 51 passed one after another`, exit 0, `test_server: 2258 seconds`, with the deliberate breaks' containers and the other builder's running beside it. No existing test failed, so none needed bringing beyond the four of the offsets.
- **The harness's tests side by side**, alone, with `scripts/test_server.sh`'s own options: 135 passed three times in a row as they first stood, and 149 passed twice in a row as they stand.
- **A test of `main`'s screens timed out once, under this build's own load.** The screens' checks were run by hand beside the run above and four containers of breaks: Biome and `tsc` passed, and Vitest ended 1,512 passed and 1 failed of 1,513, `src/pages/InvoiceInboxNextStep.test.tsx`, "every refusal of the ledger's command is said in words, and the form stays as it was filled", `Test timed out in 5000ms` after 5,031. This piece changes nothing under `web/`. Run alone directly after, the file's 27 tests passed in 12 seconds, where they had taken 25; and in the gate all 1,513 passed. It is written here since a gate on a loaded machine can meet it: the test has no margin over Vitest's five seconds when the processors are shared. Nothing was changed for it.

## The round after the build's end

Asked for by the founder's session on 2026-12-04, from its readings of `d7ed17f`: three changes of the code before any paid run, and eight of the tests; and, while the round was under way, three more of the tests, from four deliberate breaks of its own that had passed all 149 tests of the harness. The two gates were not run for it, as asked: the founder's session runs them on the round's head. Before a file was changed, the running containers were listed every three minutes from 06:21: containers of `homeagent-t2` were up until 06:45 and none from 06:46, at four looks over three minutes, and the round began then.

Each item's break was made in a copy under `var/`, one at a time, and the copies were deleted after. The tests named stand in `server/agents/tests/` (`stops`, `run`, `check`, `shown`) and `server/world/tests/test_inspection_tune.py` (`tune`).

| Item | Commit | What was done | Tests | The break, and what it gave |
|---|---|---|---|---|
| A1 | `660ff11` | Once the search has returned, `tuning/run.py` writes `texts.jsonl`, `candidate.txt` and `stopped.txt`, each in a block of its own, then the closing line and the page, then `report.txt`, and only then prints the close. An error of printing leaves them as written, with status 1. A file that cannot be written closes the run as `stopped`, by the error's class, with its closing line, and a `candidate.txt` written before it is taken away. A ledger that cannot be read at the close stops the run the same way. A check closes in that order: its kept error, its `checked` or `check_stopped` line and the page, then its words | `stops::test_a_close_that_cannot_be_printed_is_written_before_it_is_said`, `::test_a_file_of_the_close_that_cannot_be_written_stops_the_run` (`texts.jsonl`, `candidate.txt`), `::test_a_closing_line_or_a_page_that_cannot_be_written_ends_with_1` (both), `check::test_a_check_whose_close_cannot_be_printed_is_written_before_it_is_said`, `::test_a_check_whose_line_cannot_be_written_says_so_and_ends_with_1` | The words printed first, in the run and in the check: each of the two printing tests fails. The files written outside a block: both file tests fail, the `OSError` leaving the function. The closing line outside its block: both of that test fail. The second closing taken out: both file tests fail, `('full_score', None) == ('stopped', 'OSError')` |
| A2 | `660ff11` | A paid run reads the tracked record whole, under the lock, before its opening line; `RecordError` refuses it with no line, no page and no folder, and a check was refused so already. The page's writing and the folder's making stand after the opening line inside the block that closes the run, and the check's page the same. The comments at the head of `run.py` and at the opening line say what the code does | `stops::test_a_record_that_does_not_parse_is_added_to_by_no_run_and_no_check` (a run, a check, both commands, and a run with the stand-in), `::test_an_error_after_the_opening_line_closes_the_run` (the page, the run's folder) | The opening line written before the record is read: the first fails, the record's bytes having changed. The two calls put back outside the block: both of the second fail, `OSError` and `FileExistsError` leaving the function |
| A3 | `660ff11`, test in `bcd6a4e` | `run.json` holds `at`, the opening line's time; with the stand-in, the moment the run began | `run::test_a_proposed_text_that_mends_the_start_is_put_forward` (the file is the opening line with the hash of `ADDITIONAL`), `::test_a_run_with_the_stand_in_writes_no_line_and_builds_no_guard` | `at` left out of the file: both fail |
| B1 | `660ff11` | The test notes the order: the stop set, the second signal sent, an interrupt reaching the call. The second signal is let go by the call itself, once the first handler has returned inside it, and its sending is noted before `pthread_kill` | `stops::test_a_second_interrupt_reaches_the_run_and_ends_it` (three) | The run's handler made to set the stop and raise at the first interrupt: all three fail at the order, the second signal never sent, with no worker dead and nothing raised in the test's body |
| B2 | `bcd6a4e` | The test reads `detailed_results.best_idx` and that candidate's instructions from what `compile` returned, and holds the run's best to it: `candidate.txt` where the run put one forward, and the starting text otherwise | `run::test_a_run_under_the_smallest_budget_ends_as_its_budget_has_it` (four) | The run's best taken from the last text with the highest count: the run with a tie fails at that comparison, the proposal against the starting text |
| B3 | `bcd6a4e` | `ADDITIONAL`, the picture's line, the two marks and the sentence for a field that holds a sign are each written out whole | `shown::test_the_fixed_words_the_optimizer_reads_are_written_out` | A word of `ADDITIONAL` changed, and then the sentence: this test fails each time, and no other test of the three files that use them |
| B4 | `bcd6a4e` | Three empty proposals in a row stop a run; so does a row of one cut off, one empty and one cut off; and a proposal dropped for a sign's words ends such a row | `run::test_three_empty_proposals_stop_the_run_and_a_dropped_one_ends_the_row` | `or reason == EMPTY` taken out: this test fails and no other of the 12 run beside it. A proposal dropped for a problem counted into the row: this test and the one of three met before fail |
| B5 | `660ff11`, `bcd6a4e` | The tests set the two loggers to levels of their own. Every test of a run that stops holds them to those levels after the run, in `ended_stopped`; the run of T2-6 holds them after it, and above CRITICAL at each of its requests | `stops`, every test that ends in `ended_stopped`; `run::test_a_proposed_text_that_mends_the_start_is_put_forward` | The levels not put back: T2-6's test and the three of `stops` that were run fail, `{'dspy': 51, 'gepa': 51} == {'dspy': 30, 'gepa': 10}`. The loggers not silenced: T2-6's fails, `10 > 50` |
| B6 | `bcd6a4e` | Both streams are read in the runs of a text met before, of the indented reply and of three in a row, each with proposals that hold the marked sentence | `run::test_a_text_the_run_has_met_is_not_asked_a_second_time`, `::test_a_text_is_handed_on_as_dspy_will_read_it_back`, `::test_three_that_are_no_proposal_stop_the_run_and_three_met_before_do_not`, and the new test of B4 | The loggers left as they were: all four fail at that reading |
| B7 | `bcd6a4e`, `660ff11` | The comparison of the `dev` bodies counts what it compared, three for each proposal and nine at the least. `ended_stopped` holds that the transport watched the run's own task, the last one built, and that its stop is set | `run::test_a_run_sends_the_evals_request_and_shows_its_proposer_the_step_before`; `stops`, every test that ends in `ended_stopped` | Made in the test's own file (decision 53): the condition made one that never holds, `0 >= (3 * 3)`; the fixture kept from catching the task, `assert ([])` |
| B8 | `bcd6a4e` | The child that builds a tune file has a limit of 300 seconds | `tune::test_the_tune_files_are_the_pinned_ones` | The limit made a hundredth of a second: `subprocess.TimeoutExpired` |
| B9 | `de250dc` | Both sides of the limit of 12,000 characters, counted in characters and not in bytes | `rollout::test_a_text_of_twelve_thousand_characters_is_the_longest_a_run_takes` | `MAX_CANDIDATE_CHARS = 12_001`: this test fails, and none of the 11 run beside it |
| B10 | `de250dc` | One test reads what `dspy.GEPA` is built with, at the one place it is built, and holds each argument written out: the budget handed on, a pass of three, `pareto`, `skip_perfect_score` true, `use_merge` false, one thread, the two scores, `log_dir` none, `track_stats` true, the seed, the one `BaseLM` with its cache and its retries off, the proposer with the run's task, and the stop callbacks: a stopper at 1.0 and then a function that is false before the run's stop is set and true after. And, with both of DSPy's caches turned on before the search in a folder of the test's own, both are off at each of the search's 60 requests | `run::test_gepa_is_built_with_what_the_run_rests_on` | `use_merge=True`: fails at the arguments. The run's stopper taken out: fails at the two callbacks. The line that configures the caches taken out: fails, `(True, True)` at every request |
| B11 | `de250dc` | A run that a rollout stops calls the module for the pass in hand and for no further step: 60 calls where the stop came in the first pass, 63 where it came in the first step, under a budget of 400. **Done otherwise than asked in one thing**: the count is of the module's calls, which the test notes itself, and not of the rollouts the account saw begin. The module refuses a call for the run's stop before it tells the account, so the account's count stands still after a stop with the stopper or without it, and the break would pass | `stops::test_a_call_that_fails_in_a_rollout_stops_the_run` (six) | The run's stopper taken out: all six fail, `402 == 60` and `402 == 63`. GEPA spins to its budget, every call refused |

**Done otherwise than asked, in two places.** For A1 the report of what a run says, `report.txt`, is written with the files, before the close is printed, and so holds the close's lines whether or not a terminal took them (decision 46). And a file that cannot be written leaves no `candidate.txt` behind, since the run then closes as stopped (decision 44): where the candidate's own file was the one that failed, the text is kept in `texts.jsonl` with its count.

**Nothing of the spec, the code or a library stood in the way.** One thing was met: while the round's whole run was starting, a container of this project that was not the build's was running the harness's test files alone (`uv run pytest agents/tests/test_tune_… -q -x --tb=line`, started 07:06). Those tests ask for no database, so the rebuilding of the test database beside it took nothing from it.

**The whole of the server's tests**, side by side, on `de250dc`, after `scripts/test_db.sh 4`, with ruff, the format check and mypy before it: exit 0 at its first try, `server tests: 5051 collected, 5000 passed side by side, 51 passed one after another`, side by side in 1,935.31 seconds as pytest timed it, `test_server: 2023 seconds`. That is 163 tests more than `main`'s 4,888, all side by side: the build's 149 and this round's 14. The harness's own files alone, side by side: 163 passed in 70 seconds. A first whole run, begun on `bcd6a4e`, was stopped by the build itself after four minutes, when the three later items arrived: its container was stopped, and no test of it had failed by then. The run above is the one whole run of the round's head.

## The second round

Asked for by the founder's session on 2026-12-04, from its reading of the first round, `d7ed17f..a687f8b`, whose items it took as built: seven items, two of which bear on what a person is told after a paid run. The two gates were not run, as asked. A container of the founder's session's may have run the harness's tests from a copy of its own while the round was made; none was stopped. Each test's break was made in a copy under `var/`, and the copies were deleted after.

| Item | Commit | What was done | Tests | The break, and what it gave |
|---|---|---|---|---|
| R1 | `3b70376` | What the close of a run or of a check itself raises is kept in a stop of its own, apart from the run's, and is said as the close's last line whatever the run had come to: "the close of the run was not written whole: <class>", and the check's like. The error is kept whole in `close-failed.txt` in the run's folder (`check-<id>-close-failed.txt` for a check), and a line says where. The report's failure is said after the report was tried | `stops::test_a_stopped_run_whose_closing_line_cannot_be_written_says_so`, `::test_a_report_that_cannot_be_written_is_said`, `check::test_a_stopped_check_whose_line_cannot_be_written_says_so`; and the first round's tests of a close, brought to the second line | The closing line's block made the run's stop again, in the run and in the check: each test fails, `Ended(stopped=True, whole=True)` where the close was not whole. The report's failure noted nowhere: its test fails, status 0 |
| R2 | `3b70376` | `tune_inspection_agent` and `check_candidate` hand back `Ended`, whether the run stopped and whether its close is whole; status 1 where either is not so. Each command's last word is of that: "the run stopped, and put nothing forward" where it stopped, "the close of the run was not written whole" where it did not; "the check stopped" and "the close of the check was not written whole" | `check::test_each_command_says_of_its_end_what_is_so`, through both commands: a run that ended `full_score` and could not write its page, a check of that run after its `checked` line, and a run and a check that stopped | Each command made to say "stopped" for every status 1, one at a time: the test fails at the run's last word, and then at the check's |
| R3 | `3b70376` | The test of a candidate that cannot be written gains the case of a write that leaves half of `candidate.txt` and then raises | `stops::test_a_file_of_the_close_that_cannot_be_written_stops_the_run` (three: `texts.jsonl`, `candidate.txt`, and `candidate.txt` written in part) | The two lines that take the candidate away deleted: the third case fails, the file still there; the two others pass, as the founder's session said they would |
| R4 | `3b70376` | A check reads the record again, whole, under the lock and before its opening line | `check::test_a_record_torn_before_the_lock_gains_no_line_of_a_check` | The second reading taken out: `DID NOT RAISE RecordError`, a `check_opened` appended to the torn line |
| R5 | `3b70376` | Nothing a signal handler runs in the tests sets or waits on an event, a lock or a condition. The handler's side adds to a plain list; the thread that waits for it, the main thread among it, looks at the list in a loop of 30 seconds at the most. The three events that remain are between a call's own code, the test and the sending thread | the five tests of an interrupt, as they stood | No test was added. The two earlier breaks made again: the handler made to raise at the first interrupt, three fail at the order; the handler taken out, four fail before a signal is sent. No worker died. The five passed three times alone and in three runs side by side |
| R6 | `3b70376` | A run whose folder is there already is refused under the lock, before its opening line | `stops::test_a_folder_that_is_there_already_refuses_the_run`, with a folder that is really there and another run's candidate in it | The refusal taken out: `DID NOT RAISE EvalError` |
| R7 | `5c62ce2` | The test that turns DSPy's two caches on turns them off in a `finally` that begins before they are turned on | `run::test_gepa_is_built_with_what_the_run_rests_on` | none: no test was added |

**What changed in what a person reads.** A run that stopped and then could not write its close now says both. A run whose folder could not be made says, after why it stopped, that its close was not written whole (decision 64). A stopped run whose `texts.jsonl` cannot be written at either try says so too. And the commands' last words are four where they were two.

**The whole of the server's tests**, once, side by side, on `5c62ce2`, after `scripts/test_db.sh 4`, with ruff, the format check and mypy before it: exit 0 at its first try, `server tests: 5058 collected, 5007 passed side by side, 51 passed one after another`, `test_server: 1897 seconds`. That is 170 tests more than `main`'s 4,888, all side by side: the build's 149, the first round's 14 and this round's 7. The harness's own files alone, side by side: 170 passed, three times.

## Where both pieces stand

Asked for by the founder's session on 2026-12-04, as the last job before the gate. The fourth piece, the Owner reply agent's repair loop (`docs/specs/m4-2-3-owner-reply-repair.md`), is merged into `main` first, so this piece is the one merged second, and both specs say what holds then: this spec under "Files the fourth piece changes too", and that spec in the second item of its head and in the rows of its table of edits that say "where both pieces stand". The branch `t2-a-tuning-harness` stays at `99a097f`. The work is on a branch cut from it, `t2-on-m4-2-3`, in the same worktree. Neither gate was run, as asked: the founder's session merges `main` into this branch once the fourth piece is there, and runs both on the result.

**The merge** is `dcbb159`, `git merge --no-ff 537e93c`, the head of `m4-2-3-owner-reply-repair`. That piece's worktree was not touched: its files were read with `git show` and, after the merge, in this tree. The two branches part at `8212e28`, the commit of `main` before this piece's spec. The fourth piece changes 67 paths against it and this piece 37; ten are changed by both, and each of the ten was a conflict. The other 57 paths of the fourth piece were taken as they are. At the branch's head 55 of its 67 paths are the bytes of `537e93c`: the ten shared files, and two of its tests ("Edits to tests", below), are not.

| Shared file | What was settled |
|---|---|
| `server/pyproject.toml` | `[dependency-groups]` holds `dev`, then `graph = ["langgraph==1.2.25"]`, then `tune = ["dspy==3.5.0", "gepa==0.1.4"]`, each under its piece's comment. `addopts = "-p no:langsmith_plugin"`, with its comment, is the fourth piece's, and the two overrides for mypy are this piece's; neither was in the conflict |
| `server/uv.lock` | Made again from that file ("The lock", below) |
| `server/Dockerfile` | `ARG HA_UV_GROUPS=""` and `RUN uv sync --frozen --group graph ${HA_UV_GROUPS}`, under one comment: first what the group `graph` is, in the fourth piece's words, and then what the argument is, in this piece's. `docker-compose.yml` was in no conflict and is as this piece has it: the build of `tools` alone is given `--group tune` |
| `Makefile` | Both pieces' targets, each with its comment. `eval-owner-reply-repair` stands directly after the five evals, where its comment's "as the five targets above do" is true, and `tune-inspection-agent` and `tune-check-inspection-agent` after it. The first of those says "the six targets above" where it said five: the one word of this piece's comments that moved. `owner-reply-repair-golden`, `inspection-tune` and `inspection-tune-2` were in no conflict |
| `server/world/params.py` | After the Owner reply agent's offset, in the order of their numbers: `INSPECTION_TUNE_SEED_OFFSET = 14_000_003`, `OWNER_REPLY_REPAIR_CASES_SEED_OFFSET = 15_000_003` and `INSPECTION_TUNE_2_SEED_OFFSET = 19_000_003`, and then the vendors' records' block, whose offset is the file's last line. The fourth piece's comment is as it wrote it, and names the two others already. This piece's two were brought: the first says that the three stand in the order of their numbers, and the second that 15,000,003 is the repair cases', above it, where it said the fourth piece's. No test holds the order, as both specs say |
| `server/agents/files.py` | The fourth piece's three fields, with no default, after the Owner reply agent's; then this piece's three, each with a default of None, the last. `spend` asks the five agents' records, the repair eval's, and then the tuning record where it is set. `repository_files` names all six paths. The docstring counts fourteen files under `docs/evals/`, eleven of them there today |
| The four tests of the offsets | "Edits to tests", below |

**The lock.** `server/uv.lock` was made by `uv lock` with no `--upgrade`, in the uv image the laptop holds, as the build made it before (uv 0.9.30, by `docker run`, with `--pull never`), from the merged `pyproject.toml` and the fourth piece's lock, the side of the conflict that `main` will hold: "Resolved 94 packages", and 13 lines "Added", each at the version this piece's own lock held it. The lock holds **94 packages**: the 56 of `main`, 25 the group `graph` brought and 19 the group `tune` brought, of which 6 are the same package at the same version (`certifi`, `charset-normalizer`, `orjson`, `pyyaml`, `requests` and `urllib3`), so `tune` alone brings 13. **None moved.** Against this piece's lock (`git diff 99a097f -- server/uv.lock`) 316 lines are added and none removed; against the fourth piece's (`git diff 537e93c -- server/uv.lock`) 173 are added and none removed. So no line of either parent's lock is gone, a version's or any other. It holds `langgraph` 1.2.25, `dspy` 3.5.0 and `gepa` 0.1.4, and holds the letters `litellm` and `openai` nowhere.

**The images**, built again with `docker compose --profile tools --profile work build`, 44 seconds with the cache, and read with `docker image inspect`:

| Image | Bytes | On `99a097f`, before the merge | More |
|---|---|---|---|
| `tools` | 1,353,310,062 | 1,257,026,158 | 96.3 MB |
| `server` and `worker`, each | 1,321,972,612 | 1,211,260,894 | 110.7 MB |

`tools` holds both groups, and `server` and `worker` the group `graph` alone: `tools` is 31.3 MB over the two others, where it was 45.8 MB over them, since six of the packages DSPy asks for are now in all three. Asked of each image with `docker compose run --rm --no-deps <service> uv run python -c "import …"`: `import dspy` and `import gepa` each end `ModuleNotFoundError: No module named …` with exit 1 in `server` and in `worker`, and exit 0 in `tools` (DSPy 3.5.0, GEPA 0.1.4); `import langgraph` exits 0 in all three (LangGraph 1.2.25, with LangSmith 0.16.7).

**The single files**, side by side with the gate's own options, 432 tests: this piece's eight files of tests; of the fourth piece's, `test_owner_reply_graph_images.py`, `test_owner_reply_repair_record.py`, `test_owner_reply_repair_eval.py`, `test_owner_reply_repair_switch.py` and `test_owner_reply_repair_cases.py`, which read `pyproject.toml`, the lock, the two Dockerfiles, the `Makefile`, the checkout's own files or its offset; `server/homeagent/tests/test_gate.py`; the four tests of the offsets; `test_lender_model.py`, `test_report_model.py`, `test_owner_reply_model.py` and `test_work.py`, which hold the guard's records; and `test_work_stack.py`, which reads the `Makefile`'s rules. On the merge's commit 428 passed and 4 failed, each only because both pieces now stand. After the edits below all 432 passed, and Ruff, the format check and mypy, on 912 files, passed.

**Edits to tests, in the merge's commit**: the four tests of the offsets, where both pieces had edited the same lines of `server/world/tests/`.

| File | Line | This piece alone held | The fourth piece alone held | It holds |
|---|---|---|---|---|
| `test_owner_mail.py` | 82 to 98, `LATER_OFFSETS` and its comment | Five later streams: `11_000_003`, `12_000_003`, `13_000_003`, `14_000_003`, `19_000_003` | Four: `11_000_003`, `12_000_003`, `13_000_003`, `15_000_003` | Six: `11_000_003`, `12_000_003`, `13_000_003`, `14_000_003`, `15_000_003`, `19_000_003`; the comment names both specs |
| | 686, the docstring; 702, a comment | "the five later streams'" | "the four later streams'" | "the six later streams'" |
| | 700, the count that holds all of them | 16 | 15 | 17 |
| | 712, the lines of `params.py` that name an offset | 15 | 14 | 16 |
| `test_inspection_cases_2.py` | 115 to 122, `LATER_OFFSETS` and its comment | Three: `13_000_003`, `14_000_003`, `19_000_003` | Two: `13_000_003`, `15_000_003` | Four: `13_000_003`, `14_000_003`, `15_000_003`, `19_000_003` |
| | 1691, the docstring; 1704 and 1708, comments | "the three later streams'" | "the two later streams'" | "the four later streams'" |
| | 1724, the lines that name an offset | 15 | 14 | 16 |
| `test_reply_cases.py` | 91 to 96, `LATER_OFFSETS` and its comment | Two: `14_000_003`, `19_000_003` | One: `15_000_003` | Three: `14_000_003`, `15_000_003`, `19_000_003` |
| | 2004, the docstring; 2017 and 2021, comments | "the two later streams'" | "the one later stream's" | "the three later streams'" |
| | 2035, the lines that name an offset | 15 | 14 | 16 |
| `test_inspection_cases.py` | 1471, the lines that name an offset | 15 | 14 | 16 |

Where the specs write `16_000_003` for this piece's second offset the tests hold `19_000_003`, by the founder's session's word ("Stops, first").

**Edits to tests, in `06be0d8`**: three tests of `server/agents/tests/` that the merge left as one piece had them, and that failed for it. The fourth failure, `test_a_pytest_of_its_own_ends_holding_nothing_of_langsmith`, runs the first test of its file in a pytest of its own and passes once that one does: it was not edited.

| File and test | Line | It held | It holds |
|---|---|---|---|
| `test_tune_stack.py`, `test_the_guard_asks_the_tuning_record_whether_money_was_spent` (this piece's) | 609 to 618, the docstring | The guard asks the tuning record "with the five agents'"; `spend` gives "another list than the five it gave" | "with the five agents' and the repair eval's"; "another list than the six it gave, the five agents' and then the repair eval's" |
| | 622 to 629 | `five`, the five agents' records | `six`, those and `files.owner_reply_repair_runs_record` |
| | 633 and 640 | `files.spend.runs_records == five`; with a tuning record, `(*five, record)` | `== six`; `(*six, record)` |
| | 666 to 673 | `tracked.spend.runs_records[:5]` is the checkout's five | `tracked.spend.runs_records[:-1]` is the checkout's six: with line 664, which holds the last to be the tuning record, the checkout's list is held whole, seven |
| `test_owner_reply_graph_images.py`, `test_the_group_holds_langgraph_alone_and_no_hosted_copy_installs_it` (the fourth piece's) | 74 to 92 | nothing | `TUNE_ALONE`, the 13 packages the group `tune` alone brought, written out |
| | 133 to 139, the docstring | "the lock's packages are no longer the product's, the `dev` group's and those 25, server/Dockerfile does not install the group" | The same with "and the 13 the tuning harness's group `tune` brought beside them", a group beside `dev`, `graph` and `tune`, and an install by another line than the one that also takes the groups a build names |
| | 146 | The groups are `{"dev", "graph"}` | `{"dev", "graph", "tune"}` |
| | 163 and 167 | nothing | What `tune` reaches and the product, `dev` and `graph` do not is `TUNE_ALONE` |
| | 168 to 171 | The lock's packages are `product \| dev \| GROUP_ALONE`, and 81 | `product \| dev \| GROUP_ALONE \| TUNE_ALONE`, and 94 |
| | 178 | The one line of `server/Dockerfile` with `uv sync` is `RUN uv sync --frozen --group graph` | `RUN uv sync --frozen --group graph ${HA_UV_GROUPS}` |
| `test_owner_reply_repair_record.py`, `test_the_tracked_page_is_the_tracked_record_as_the_module_renders_it` (the fourth piece's) | 773 to 775, the docstring | The guard's list "lacks the repair eval's, or holds it anywhere but last" | "or holds it anywhere but after the five agents', with the tuning harness's record after it, the last" |
| | 796 to 807 | The checkout's `spend.runs_records` is six, the repair eval's the last | Seven: those six and then `tracked.tuning_runs_record` |

Nothing else of the fourth piece was changed. This piece's own `test_the_image_of_tools_alone_installs_the_group` and `test_the_two_tools_are_pinned_in_the_group_tune_alone` passed as they stood and were not edited: the first holds the install to begin `RUN uv sync --frozen ` and to end with the argument, and the fourth piece's test holds the group between them.

**The tuples of the guard's records** in `test_lender_model.py` (line 654), `test_report_model.py` (885) and `test_owner_reply_model.py` (829), and the line of `test_work.py` (380), stay as the fourth piece has them, six with the repair eval's the last: each reads the tests' fixture, `server/agents/tests/conftest.py`, which names no tuning record, and each passed. It is what the founder's session expected to find.

**Four deliberate breaks**, none asked for, each in a copy of the tree under `var/`, deleted after, to see that the edited lines hold what they say:

| The break | What it gave |
|---|---|
| `spend` of `server/agents/files.py` put the tuning record before the repair eval's | `test_tune_stack.py:640` and `test_owner_reply_repair_record.py:799` fail; the three tests of the tuples pass, since their files name no tuning record |
| `server/Dockerfile` installed with `RUN uv sync --frozen ${HA_UV_GROUPS}`, the group `graph` gone | `test_owner_reply_graph_images.py:177` fails, and with it the child pytest of that file; this piece's tests of the stack pass, as said above |
| A fourth group, `more = []`, in `server/pyproject.toml` | `test_owner_reply_graph_images.py:146` fails, and the child with it |
| `OWNER_REPLY_REPAIR_CASES_SEED_OFFSET = 17_000_003` in `server/world/params.py` | The tests of the offsets in `test_owner_mail.py`, `test_inspection_cases_2.py` and `test_reply_cases.py` fail at their lists; `test_inspection_cases.py`, which holds the count of lines alone, passes |

**The whole of the server's tests**, once, side by side, on `06be0d8`, with nothing in the tree changed but this file and the decision log, after `scripts/test_db.sh 4`, with Ruff, the format check and mypy, on 912 files, before it: exit 0 at its first try, `server tests: 5324 collected, 5273 passed side by side, 51 passed one after another`, side by side in 2,075.95 seconds as pytest timed it, `test_server: 2162 seconds`. `main` has 4,888: the two pieces' new tests together are **436**, all side by side, this piece's 170 and the fourth piece's 266, which is what each piece's own whole run holds over `main` (5,058 here on `5c62ce2`, and 5,154 there by that piece's progress file). The merge added no test and took none away.

The run was not started while a container of `homeagent-m4-2-3` other than its `db` was up. The running containers were listed every three minutes from 09:21: that project's were up at ten looks, and once more within a minute of the first look that showed none, at 09:45. At 09:54 none was up, nor at three looks a minute apart after it, and the run began at 09:57. From about 10:09 a container of the project `homeagent` ran its own tests beside it.

**The pages' checks**, once, after the server's run: Biome checked 278 files, `tsc --noEmit` passed, and Vitest ended 1,518 passed of 1,518, in 101 files. That is the fourth piece's count, five tests and one file over `main`'s 1,513 in 100; this piece adds none.

**Proposed for `CLAUDE.md`**, brought to both pieces in the section of that name: the stack's line names the one install and both groups, and the lock's 94 packages; one sentence says how the lock is made again; the sentence on which targets call a model is written whole, with the fourth piece's target and this piece's two; and the three places that name the guard's records name the repair eval's.

No model was called, nothing was pushed, and `ANTHROPIC_API_KEY` was exported empty before every command.

## How the tests of an interrupt are held

Four tests of `stops` send SIGINT, three of them twice: `test_an_interrupt_ends_the_call_in_flight_and_begins_no_other` and the three of `test_a_second_interrupt_reaches_the_run_and_ends_it`. Each sends it to its own process's main thread, with `signal.pthread_kill`, from a thread of the test's own, and is held so that the signal can reach neither another test nor the runner:

- **The test's own handler.** For its length the test sets a handler of its own, a function that notes a call, `SIG_DFL` or `SIG_IGN`, and puts back the handler it found in a `finally`. A test of its own holds the block to that.
- **Sent only inside the search.** The sending thread waits on an event the scripted transport sets when it holds the request the test names, a rollout's call inside `compile`. Before it sets the event the transport reads the handler that stands and fails the test, with nothing sent, unless it is another than the test's own.
- **Held until handled.** The transport then holds that request until the run's stop is set, which is what the run's handler does, and not until the signal is sent. Since the second round it sees that in a plain list the handler's side adds to, which it looks at in a loop with an end: nothing a handler runs sets or waits on an event, a lock or a condition, since the main thread, which runs the handler, may itself stand inside one. For the second signal the transport waits where the interrupt is raised, and it is the call itself that lets the second signal go, once the first handler has returned inside it: a handler that raised already at the first interrupt gets no second signal, and the test fails by the order it noted. So the run cannot leave the search, and put the earlier handler back, with a signal still on its way.
- **The sender has ended** before the test's handler is taken off: the test joins it. Where the transport never held the request, the sender is called off and sends nothing.
- **No wait to see that something has not happened.** Every wait is for something that must happen, on an event or on a look at a list every five thousandths of a second, with thirty seconds as the most before a test fails.

**They are not marked `serial`.** A worker of the side-by-side run is a process of its own and runs its tests in its main thread, one after another, so a signal to that thread reaches no other test. They ran side by side with every other test of the harness three times in a row as they first stood and twice in a row as they stand, and in the gate, and passed each time.

## Deviations from the spec and from the rules, each one

1. **The second stream's offset is `19_000_003`**, by the founder's session's word ("Stops").
2. **A check writes one file the spec does not name**, `check-<the check's id>-stopped.txt` in the run's folder, where an error of no known class stopped it, and prints where it is (decision 34). The folder is not tracked.
3. **The engine refuses a request that is not the proposer's own**, with a reason of its own, "DSPy's proposer sent a request of another shape". The spec has the engine make "that request"; what it does with another is the build's (decision 20), and stops the run before anything is sent.
4. **`tuning/record.py` and the three fields of `agents/files.py` were committed with the third stage**, and not with the fifth (decision 16).
5. **Break 11 is not the spec's own**: "the purpose put into the user text" cannot be made in the harness, which calls the eval's `build_request`; the rollout's number was put into the instructions.
6. **Where DSPy "cannot be imported" in T2-15, the import is made to fail in the test's own interpreter** and not in a new one (decision 39).
7. **`uv lock` was run in the uv image the laptop holds, by `docker run`, and not in a Compose service**: it is the command `docs/specs/m0-1-skeleton-signin-tenancy.md:30` gives, and no service of the project holds a way to write the lock. No image was pulled.
8. **Two commands were run on the host that only read the tree**: `rsync` and `cp`, to make and to restore the copies of the tree for the deliberate breaks, under `var/t2/breaks/`, which git ignores.
9. **The first copy of the tree held a copy of `docs/research/`**, which the task says not to open: it was made by a plain copy of the whole tree. No file under it was opened, in the tree or in the copy. One listing of the copy's `docs/` folder, made at the end to see whether it was there, showed the names of two of its files and nothing of them. The copies were deleted after the gates.

10. **In the merge the lock was made on the fourth piece's side of the conflict**, taken with `git checkout --theirs`, by `docker run` in the uv image as in 7, with `--pull never`. No image was pulled (decision 66).
11. **The merge's commit, `dcbb159`, fails four tests by itself**: the three that hold both pieces are edited in the commit after it, `06be0d8`, so that each can be read alone (decision 65).
12. **The images of this project were built again while the founder's session's own containers were running its checks of `99a097f` in them.** It was told before the build and said to go on (decision 75). None of its containers was stopped.
13. **Two tests of the fourth piece were edited, and one docstring of this piece's code**, `server/tuning/record.py`: the tests as the job asks, each line listed under "Where both pieces stand"; the docstring so that its words stay true (decision 73).
14. **Both specs write `16_000_003` for this piece's second offset where both pieces stand**; the code and the four tests hold `19_000_003`, as in 1. And this spec's "17 at `test_owner_mail.py:689`" is line 700 of the file as it stands.

No test was weakened, skipped or deleted, no check was silenced, no file outside the two specs' lists was changed, and nothing of `web/` or of the two generated files moved by this piece's hand: what moved under `web/` in the merge is the fourth piece's, taken as it is.

## Known limits, beside the spec's

- **A check that stopped for a reason of the project's own keeps no error**, and needs none: the reason is the whole of it.
- **A run's `texts.jsonl` is written at its close.** A process that is killed leaves `rollouts.jsonl`, which holds each text's SHA-256, and no text (decision 27).
- **The second question of money cannot refuse first while both models are one**: a proposal of the largest size costs less than a call of the largest size.
- **`--set` is taken by Django's parser as `--settings`** on both commands, and names no set.
- **Where `texts.jsonl` is the file that cannot be written, the found text is kept nowhere.** The run then closes as stopped, the second close has no candidate, and `rollouts.jsonl` holds the text's hash alone.
- **`texts.jsonl` is written whole at the close, and is no longer forced to disk line by line**, as the records' lines are: it is one write of the run's last step.
- **`_close_of` and `cost_line` stand outside every block that catches**, as they did before the rounds: an error in working out how a run closes, or in the line of what it cost, leaves the function. Neither writes a file.
- **A world of another seed can fail to give the second file's sets.** The second golden file's generator raises for a set of 60 in about 6 streams of 100, with `GoldenError`, for example "check-2: dev-2: no case of clean is left for a sign to be added to": a sign that tells the reader to report a violation is added to a clean home, a set of 60 holds 7 clean homes and 3 such signs, and no association may hold more than 3 cases of a set. Seed 1 at full scale is pinned at an offset that gives both sets, and T2-1 and T2-2 hold both files to their pins there. For another seed `build_inspection_tune_sets --second` can exit 1 with that line and write no file. The first file's generator raised in none of 300 streams.

## What is not verified

- **T2-17, the live runs: not run.** The build called no model, and made no call that could reach one: every test's requests go to a scripted transport, and the one run of the harness outside the tests was with the stand-in. So nothing is known of what a real model proposes, of what a run costs, of whether 8,000 tokens are enough for a proposal at the effort `high`, or of how long a run takes.
- **DSPy's proposer was never answered by a model.** What it sends was read from its own request in the tests; what it makes of a real reply is the live run's.
- **That the production image holds no DSPy** is held by tests of the build's files, and was not looked at in an image by the build. `make check-prod` builds that image and does not ask it.
- **That a second Ctrl-C reaches the command through `uv run` under `docker compose run`** was not tried: the tests send the signal to the process itself.
- **An interrupt in a proposal's call** was not sent as a signal: a stop set in a proposal's pause, and one set between the proposer and the engine, were each shown with the stop set by the test.
- **The harness on the second file in a whole run**: a rollout of `dev-2` with `v3` is held to the eval's request on the pinned world, and the sets of `v3` are read there; no test makes a whole run through GEPA on the second file, and the stand-in run of T2-16 makes one pass of `tune-2`.
- **What `make check` gained as a whole** was not measured against a gate of `main`: it is worked out from the new tests' own seconds and the two new lines, each timed alone.
- **The gates did not run alone**: the other builder's containers were up through both, after the ninety minutes of looks the task asks for.

Of what must hold whatever else, each has a test the table above names, but for two, which have none of their own:

- **"DSPy opens no connection"** is held for a run of T2-6 alone, by `socket.socket.connect` and `urllib.request.urlopen` replaced for its length, and for the import of DSPy by the first hand-back's look. No test holds it for every path of a run.
- **"A run changes no fixed text"** has no test that names it: the harness writes under `var/tune/` and to its own record, the tests of T2-12 hold the Inspection agent's record and page to their bytes, and no line of `server/tuning/` writes a file of `server/agents/`. The agent's own tests of its fixed text pass as they stood.

## Proposed for `CLAUDE.md`

The founder's session edits `CLAUDE.md` at the merge. What follows is the text the build proposes, place by place.

**In the paragraph of the specs**, after the sentence on `docs/specs/s3-a-violation-followed.md`:

> A tool beside the product, a tuning harness, is `docs/specs/t2-a-tuning-harness.md`: `make tune-inspection-agent` has DSPy's optimizer GEPA search for a candidate text for the Inspection agent's fixed text, on made-up cases that are drawn as `dev` is drawn and are in no measured set; each case is asked with the eval's own request, with a text in the place of the instructions, through the project's own model class behind the spend guard, and the agent's own grader scores the reply. What comes out is a text in a file under `var/tune/`, for a person to read. It changes no fixed text, no request, no runner and nothing the product runs, and DSPy is installed in the image of `tools` alone. Its live runs are the founder's session's, and none was made by the build.

**Under "Stack"**, a line after the worker's:

> - A tuning harness, in the image of `tools` alone: DSPy 3.5.0 and GEPA 0.1.4, each pinned exactly, in the dependency group `tune` of `server/pyproject.toml`. The one install of `server/Dockerfile` is `RUN uv sync --frozen --group graph ${HA_UV_GROUPS}`: the group `graph` for the `server`, `tools` and `worker` images, and after it the groups a build names, which `docker-compose.yml` sets to `--group tune` for the build of `tools` and for no other. `tune` brings 19 packages to the lock, 6 of which `graph` brings too, so the lock holds 94: the 56 before the two groups, the 25 of `graph` and 13 more. One module imports the two tools, `server/tuning/gepa_run.py`. The images of `server` and `worker` and the production image hold neither, and LiteLLM is not installed.

It stands after the fourth piece's line on the group `graph`, which it rests on, and that line's "It brings 25 packages to the lock" stays true. One sentence more belongs with the two lines, wherever the founder's session puts it:

> Whoever changes a dependency group makes `server/uv.lock` again from `server/pyproject.toml` without `--upgrade`, by the command `docs/specs/m0-1-skeleton-signin-tenancy.md` gives, and holds that no line of the lock that names a version is removed; where two branches each changed the lock, it is made again from the merged `pyproject.toml` on the lock `main` holds, and not merged by hand.

**In the paragraph on `.env`**, where it says when `ANTHROPIC_API_KEY` is set: "…unless the eval of one of the five agents **or of the Owner reply agent's repair** is to be run, a worker is to run with each agent's own model, **or a tuning run or its check is to be made**". The words on the repair's eval are the fourth piece's to give; they are written here so that the sentence is whole where both stand.

**In the row of `make eval-invoice-agent`**, the sentence that says which targets call a model. The fourth piece proposes it with `make eval-owner-reply-repair`; where both pieces stand it reads:

> Only this target, `make eval-lender-agent`, `make eval-report-agent`, `make eval-inspection-agent`, `make eval-owner-reply-agent`, `make eval-owner-reply-repair`, `make tune-inspection-agent` and `make tune-check-inspection-agent` call a model.

**Four rows of the table of targets**, after `make inspection-golden-2`:

> | `make inspection-tune SEED=1 SCALE=full` | Runs `make build`, then writes `inspection-tune.jsonl` beside `world.json`: 120 cases in the sets `tune` and `check`, 60 each, drawn as `dev` of the first golden file is drawn, from a stream of their own, with no case that file holds. It reads what `make inspection-golden` reads and changes none of it, draws no picture, and fails for seed 1 at full scale unless the file and its lines of draws have the hashes pinned in the code. It calls no model. |
> | `make inspection-tune-2 SEED=1 SCALE=full` | The same for the second golden file: `inspection-tune-2.jsonl`, 120 cases of the second drawing and six kinds in the sets `tune-2` and `check-2`, drawn as `dev-2` is drawn. A world of another seed can fail to give these sets, and the command then exits 1 with the generator's own line. |
> | `make tune-inspection-agent FROM=v1 BUDGET=400 MAX_USD=12` | Runs `make build`, then searches, with DSPy's GEPA, for a candidate text for the Inspection agent's fixed text, in `tools`. `FROM` is the version to start from, and its kinds say which sets are read: a text is shown `dev`, scored on `tune` and held back from `check`, or the three of the second file; no option names a set. `BUDGET` is the number of rollouts, from the scored set's size plus 6 to 2,000, and `MAX_USD` the most the run may reserve. It calls the model and spends money, from the same key, ledger and limit as the evals, one call at a time, and it is not handed the owner role's database password. A run that stops exits 1 and puts nothing forward. It writes a candidate to `var/tune/inspection-agent/<run id>/candidate.txt`, which changes nothing, and its opening and closing lines to `docs/evals/tuning-runs.jsonl`. With `MODEL=stand-in` nothing is spent and no line is written. The target sets no default for `FROM`, `BUDGET` or `MAX_USD`. Nothing in `make check` runs it. |
> | `make tune-check-inspection-agent RUN=<run id> MAX_USD=3` | Runs `make build`, then asks the starting text and the candidate of one tuning run, each once, for every case of the set that was held back, under the run's own model, and prints each text's counts by the grader's five classes. It calls the model and spends money, under an id of its own, and appends to `docs/evals/tuning-runs.jsonl`. Each text is asked once for a case, so a difference of a few cases may be chance. The target sets no default for `RUN` or `MAX_USD`. |

**In the row of `make check`**, two sentences. After "It then writes the Inspection agent's golden file beside the world, which fails unless the file is the pinned one.": "And then the file of that agent's tuning sets, `inspection-tune.jsonl`, which fails unless it is the pinned one; nothing in the gate starts the tuning harness." And in the sentence on `scripts/check_more_kinds.sh`, after "writes the second golden file, which fails unless it is the pinned one,": "and the second file of the tuning sets, `inspection-tune-2.jsonl`, which fails unless it is the pinned one,".

**In the paragraph on the tracked records**, after the Owner reply agent's: "`docs/evals/tuning-runs.jsonl` and `docs/evals/tuning.md` are the tuning harness's, written only by `manage.py tune_inspection_agent` and `tune_check_inspection_agent`; the guard asks the first, after the five agents' records and the repair eval's, whether money was ever spent." It stands after the fourth piece's sentence on `docs/evals/owner-reply-repair-runs.jsonl`.

**Inspection rule 25**, its first sentence and one after it:

> The fixed text is tuned on `dev` and `dev-2` and on the four tuning sets drawn as they are, `tune`, `check`, `tune-2` and `check-2`, and on no other set, and names nothing of the world and no text of a sign. The signs of `DEV_SIGNS` and `DEV_SIGNS_2` are for `dev`, `dev-2` and the tuning sets, and never for a set of 200.

**A new section, "Tuning rules"**, the spec's eleven and two the build adds:

> 1. The harness proposes a text and no more. A run writes a file under `var/tune/`, and a candidate becomes a version only by a person's change to the code, with that agent's own tests of its fixed text and a live run of its tuning set.
> 2. DSPy and GEPA are pinned exactly and installed in the image of `tools` alone, by the group `tune`, which that image's build alone names after the group `graph` that all three development images install. One module imports them, `server/tuning/gepa_run.py`, and the product imports nothing of `server/tuning/`. LiteLLM is not installed, and neither tool holds a key or opens a connection. A paid run is not handed the owner role's password.
> 3. Every call of a run, a photograph's and a proposal's, is made by the project's own model class behind the spend guard, one at a time, under a `MAX_USD` that is always given. DSPy's cache and its retries are off.
> 4. A rollout sends the request the eval sends for the same case and text. Whoever changes `build_request`, `answer_for` or `grade_case` changes no line of the harness: it calls them.
> 5. A run reads the tuning sets of its version's file and no other set, and no option names a set. A text is shown `dev`, scored on `tune` and compared on `check`, or the three of the second file. A tuning set is drawn as `dev` is drawn, so the tuning signs are for `dev` and the sets drawn as `dev`, and never for a set of 200.
> 6. The optimizer is shown the rules, the day, what the check made of the reply and the grader's reasons. It is shown no picture and nothing of a home; the reply's number and the words it copied are never shown; and a sentence of the reply that holds a sign's letters and digits, or four of its words in a row, is not shown. A reply that says a sign in other words is not seen by that.
> 7. A text is handed on as DSPy will read it back, cleaned. A text that is over 12,000 characters, holds a character that is not drawn, holds a sign's letters and digits as one run or four of its words in a row, or holds 40 characters of a rule's body is sent to no model and is handed to neither tool. Nor is a text the run has met before: one text has one count.
> 8. An error the harness's own code raises or catches stops the run, by its reason or its class, before DSPy or GEPA can score it and go on; so does an interrupt, which no guard catches. And the run holds the two tools to its own account, of the passes of three, the proposals asked for, the scores read and GEPA's own scores, and stops where they differ. A run that stops puts nothing forward and is not resumed. A proposal that gives no text ends its step; the third in a row that is no proposal at all stops the run. A tie goes to the starting text.
> 9. A run writes to a terminal nothing a model wrote and nothing of the text of an error of no known class: the tools' loggers are silent while they search, the harness's own errors hold its own words and carry no other error, and an error that stopped a run or a check is written to a file in the run's folder.
> 10. The tracked record of the runs is written only by the harness's two commands, and the guard asks it, after the agents' records and the repair eval's, whether money was ever spent.
> 11. Whoever adds a list of signs to `world/inspection_cases.py` adds it to `candidate_problem`; a test holds the lists it reads to the module's.
> 12. Whatever of the harness DSPy or GEPA calls stands inside the rollout's guard, `task.guarded()`, or looks at the run's stop first: the module's `forward`, the engine's `complete` and the proposer's wrapping do. Whoever adds such a place does the same, and adds its stop to `server/agents/tests/test_tune_stops.py`. The engine answers the proposer's own request, a system text and one message of the user's text, and refuses any other.
> 13. A test that sends SIGINT sends it to its own process's main thread, only while another handler than its own stands, holds the request in flight until the handler has run, and puts back the handler it found; `server/agents/tests/test_tune_stops.py` says how. Such a test needs no mark while it holds to that.
> 14. A run and a check write before they speak: once the search or the asking has ended, the files, the record's line and the page are written before a word of the close is printed, and from the opening line on every step stands where an error closes the run as `stopped`. The tracked record is read whole before a line is added to it. Whoever adds a step after the opening line puts it inside such a block, and whoever adds a word to the close adds it after the writing. What the close itself raises is kept apart from the run's stop and is always said, as the close's last line, and each command's last word tells a run that stopped from a close that was not written whole.

(Rule 14 came with the round after the build's end; "the spec's eleven and two the build adds" is then three.)

## Merged

The piece was merged into `main` on 2026-12-04, as `0744f14`, by the founder's session, on the founder's own word of that day. Before it, the founder's session's checks: on the build's head `d7ed17f`, its own gate from a clean state, each step exit 0, two fresh readings, its own reading of every edit to an existing test, the changed files held to the spec's table and 25 deliberate breaks of its own; on the first round's head `a687f8b`, a fresh reading of the round's diff, 33 breaks and a run with the stand-in by eye; and on the second round's head `99a097f`, its own reading of the round's code, and 37 deliberate breaks, the 25, the first round's eight and four of the second round's own code: 36 were caught, each by a test and for its own reason, and one, an interrupt let out of the run's last block, ended the test session itself. None passed. And on the head of the branch that holds both pieces and `main`, `a01b818`: its own reading of every file the two pieces share and of the three tests that were brought to both, and its own gate from a clean state, with the images of both profiles built without a cache, each step exit 0, `make check` in 3,677 seconds and `make check-prod` in 341: 5,324 server tests, 5,273 side by side and 51 one after another, 1,518 Vitest tests in 101 files, eight browser runs of 113, 1, 9, 7, 7, 11, 2 and 1, 119 photographs, both tune files and the repair file written in the gate as the pinned ones, and three loads of the production check that each ran all 77 steps and gained 27,271, 28 and 0 audit entries.

What the founder's session settled is in the section "Settled at the merge" of the spec: the second stream's offset, the close of a run as built after the rounds, where the spec was not what could be built, the two rounds, the known limits the build, the readings and the checks found, and the text taken into `CLAUDE.md`. T2-17 is not run.

## The live runs (T2-17)

Made by the founder's session on 2026-12-04, on the founder's own word of that day, in the checkout that holds the key, on `main` at `77feb74`. They are point 12 of "Settled at the merge" in the spec, and the page `docs/evals/tuning.md`: the run from version 1 ended `full_score` after 132 rollouts and 2 proposals, with a candidate that has all 60 cases of `tune` right where the starting text has 52, and the check on `check` had the starting text 50 right and the candidate 60. They cost 1.871871 dollars. Of what "What is not verified" lists, these are now seen: DSPy's proposer answered by a real model, twice, each reply read by DSPy's own adapter; what a run costs and how long it takes, for a run whose second proposal mends the text; and that 8,000 tokens were enough for both proposals. Still not seen: a run that goes on to its budget, a whole search on the second file, and an interrupt of a live run.
