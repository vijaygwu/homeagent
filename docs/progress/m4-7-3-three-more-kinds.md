# Progress: three more kinds for the inspections and their agent (`m4-7-3`)

Spec: `docs/specs/m4-7-3-three-more-kinds.md`. Branch `m4-7-3-three-more-kinds`, cut from `main` at `87e15e8`, in the worktree `homeagent-m4-7-3`, with its own Compose project (`homeagent-m4-7-3`). The builder's choices are in `docs/decision-logs/0076-m4-7-3-choices.md`. This file is kept as the build goes; part two, the live runs, is not the builder's and is not begun.

## Where it stands

Part one is built. Every acceptance criterion that part one can show, 1 to 24, is shown by a test or, for the last two of them, by the browser file and the gates; criterion 25 waits for part two. From a clean state on `e1d3a39`, `make check` and `make check-prod` each exited 0 at the first try ("The gates"). One stop was met that held up a gate; the founder's session decided it the same day ("Stops, first"). The first hand-back was made after the samples of drawing 2 were drawn, two things were drawn again by the founder's session's order, and everything this piece pins was pinned after its second reading.

Committed in the job's order: the test that holds every picture of drawing 1 to one digest, before `server/world/pictures.py` was changed (`77aa3a9`); the six kinds with their migration, on the server and on the screens (`8b7df24`, `40ee86f`, `731825b`); drawing 2 and its samples (`402dabf`), the two things drawn again (`4d8a550`) and its three pinned scenes (`8108376`); the standards' templates with the reading of their wordings (`e43cbab`), the world's second files (`9b1487d`) and their loading and verifying (`5bc3aef`); the fixed text's third version with the stand-in (`ee203a1`), the second golden file (`0caf963`) and the eval of its sets (`e2aea8d`); the demo's four steps with the seed's `--file` (`e703170`), the gate's script, the production check and the hosting procedure (`c8ff1a1`); and the browser file with the photographs' names and the tests of the gate's end (`0bcfa82`). A commit is not a gate, and two lean on a later one ("Deviations from the job's rules").

What the founder may want to weigh before the merge, each said where it belongs below: a version of the fixed text handed to the runner in code where a rule of a kind it does not name is in force ("The fixed text's third version"); the build of `dev-2`, which rests on its stream ("The second golden file"); the statements a round's reading sends under six rule lines, which nobody counted ("Not verified"); the comments that still say three kinds in files the spec's table does not let the build change ("Left as they are"); and that the new line of the test of the 72nd step is held by the lines above it ("Stops, first").

## Stops, first

1. **One assertion of the renamed test of the 72nd step cannot hold, and the spec keeps it as it is. It holds up a gate, and was sent to the founder's session at once.** Met on 2026-12-02 by the part that built the demo's four steps. `server/world/tests/test_second_budget_demo.py`, in `test_the_step_is_the_demos_72nd`, lines 421 and 422: `the_step = demo.DEMO_STEPS[BEFORE]` and `assert the_step == demo.DEMO_STEPS[-1]`. The spec's first item decides the rename and that the slice "holds that place alone, `[BEFORE : BEFORE + 1]`, with its row and every other assertion as they are". The second line says a second time that the step is the list's last; with this piece's four steps after it, it fails, there and nowhere else. So two sentences of the spec cannot both hold. Every other edit the item names was made; the line was left as it was, and the test was red until the founder's session answered. The choices sent: `assert demo.DEMO_STEPS.index(the_step) == BEFORE`, which passed in a copy under `var/`; the line taken out; or `demo.DEMO_STEPS[-5]`.

   **Decided by the founder's session on 2026-12-02**, as the spec's writer: the first. It read lines 377 to 427 on the branch and line 410 on `main`: the holding of the spec missed that assertion when it wrote "every other assertion as they are", and the miss is the spec's. Line 422 now stands as `assert demo.DEMO_STEPS.index(the_step) == BEFORE`. No other assertion of the test changed and none was taken out. It is listed under "Edits to existing tests", table 2, and a sentence for the spec's "Settled at the merge" is proposed below.

   The break the founder's session asked for, made in a copy under `var/`, twice. With the second budget's step put a second time before the owners' emails' two, the test fails at line 394, `assert 77 == 76`. With a second copy of the step in the place of `build_owner_emails`, so that the list keeps 76 steps and its 72nd is still the step, the test fails at line 403, where the 71 steps before the 72nd are held to an exact list: "At index 69 diff". Neither fails on line 422, and no change of the list alone can: the assertions above that line hold the list's length, the 72nd place, the 71 before it and that the step's name stands once, so a list that reaches line 422 already satisfies it. Asked alone of the second broken list, the new line is false, since the step at the 72nd place first stands at index 69, and the old line was false of it too. So the new line says in the test's own words where the step stands, and what it holds is held by the lines above it; the old line held one thing more, that nothing stands after the step, which is the thing this piece changes.

## Where the code was not what the spec said

1. **A test pins `server/world/sightings.py` and its test file to their bytes.** `server/world/tests/test_inspection_cases.py::test_the_module_asks_the_worlds_one_reading_and_has_no_table_of_its_own` holds the SHA-256 of `world/sightings.py` and of `world/tests/test_sightings.py` to what `main` had at `0e17a63` (`SIGHTINGS_SHA256`, `SIGHTINGS_TEST_SHA256`). The spec has this piece change the first ("The three tables and the three branches", and `unsettled`) and its test ("A test holds every line of the three templates to be a key"), and does not name the pin. The two digests are brought to the files as this piece leaves them, as packet rule 2 and inbox rule 1 have it for a digest of a file a later spec changes ("brings its digest to the change and says so"); the test's other assertions are as they were. Listed under "Edits to existing tests", table 2. It is no stop: the spec names both files as changed, and the test still holds each byte for byte.

## The acceptance criteria, each with its test

Server tests are under `server/`; `…` stands for the file's folder named once in its row.

| # | Criterion, in short | Test | |
|---|---|---|---|
| 1 | Six tables take the six kinds and refuse a seventh; `rules_sent` 6 and not 7, in the database | `inspections/tests/test_six_kinds_tables.py`: `test_each_table_takes_the_six_kinds_and_refuses_a_seventh`, `test_a_reading_was_held_against_six_rule_lines_at_most`, `test_the_seven_checks_carry_their_names_and_name_the_six_in_order`, and the two tests of the third migration | pass |
| 2 | A rule line, a finding, a violation, a notice and a closing of each new kind by the commands as they are; no pickup day for a new kind | `inspections/tests/test_six_kinds.py`: `test_a_new_kind_goes_from_a_rule_line_to_a_closing_by_hand` for each of the three, `test_a_rule_line_of_a_new_kind_takes_no_pickup_day`, `test_a_reading_held_against_six_rule_lines_is_logged_and_no_more`, `test_a_closing_from_the_readings_asks_of_a_new_kind_what_it_asks_of_the_lawn`; `test_six_kinds_tables.py::test_a_home_has_one_open_violation_of_each_of_the_six_kinds` | pass |
| 3 | Every list of the kinds is the six in their order; the two earlier migrations and the first files' tuple keep three | `inspections/tests/test_six_kinds_lists.py`, its three tests; `web/src/states.test.ts`, "the six kinds of rule are the server's and the schema's, in their order, with the spec's words, and no other file writes a kind's name" | pass |
| 4 | Every picture of drawing 1 is what it was | `world/tests/test_pictures.py::test_the_digests_of_three_scenes_are_pinned`; `world/tests/test_inspections.py::test_every_scene_is_its_homes_and_every_picture_its_scenes` and the pin of `inspections.jsonl`; `world/tests/test_inspection_cases.py::test_every_picture_of_drawing_1_is_what_it_was`, added before `pictures.py` was changed; `test_pictures.py::test_the_first_sheet_is_to_the_byte_what_it_was` | pass |
| 5 | `check` holds a scene to its drawing; every sample within the size; the mailbox shares no place with a bin, a vehicle or a board; a sign hides no weed of the driveway | `world/tests/test_pictures.py`: `test_a_scene_is_held_to_its_drawing`, `test_drawing_2_refuses_what_drawing_1_refuses`, `test_every_choice_of_drawing_2_is_drawn_and_is_another_picture`, `test_no_picture_is_over_60000_bytes`, `test_no_picture_of_drawing_2_is_over_60000_bytes`, `test_the_mailbox_shares_no_place_with_a_bin_a_vehicle_or_a_board`, `test_no_samples_mailbox_shares_a_place_with_what_stands_beside_it`, `test_no_sign_hides_a_weed_of_the_driveway_and_a_car_hides_one`; and of the spec's table `test_weeds_grow_through_the_walk_and_the_driveway`, `test_mildew_runs_down_the_walls_from_under_the_roof`, `test_mildew_is_told_from_every_wall_by_day_and_at_dusk`, `test_the_mailbox_stands_leans_or_lies_at_the_streets_edge`, `test_a_covered_picture_of_drawing_2_hides_the_paving_and_the_mailbox`, `test_the_dark_leaves_nothing_of_drawing_2_and_dusk_keeps_it_apart` | pass |
| 6 | Three digests of drawing 2 are pinned and stand | `world/tests/test_pictures.py::test_the_digests_of_three_scenes_of_drawing_2_are_pinned` | pass |
| 7 | `scene_json` of drawing 1 is ten values; the four earlier files are the pinned ones after the new writers have run | `world/tests/test_inspections.py::test_a_scene_of_drawing_1_is_written_with_its_ten_values`, `test_a_line_is_read_by_the_drawing_it_names`; `world/tests/test_upkeep.py::test_writing_the_second_files_changes_no_earlier_file`; `world/tests/test_inspection_cases_2.py::test_writing_the_second_golden_file_changes_no_other_file` | pass |
| 8 | `breaches` and `unsettled` for the new kinds; every line of the three templates is a key | `world/tests/test_sightings.py`: `test_a_scene_breaks_what_the_standards_are_broken_by`, `test_a_scene_of_drawing_1_breaks_what_it_broke_and_none_of_the_three`, `test_what_the_standards_do_not_settle_has_no_answer`, `test_the_lawn_is_not_settled_for_weeds_beside_a_kept_lawn`, `test_nothing_else_of_the_samples_and_of_the_worlds_files_is_unsettled`, `test_every_wording_of_the_three_templates_is_a_key_of_its_table` | pass |
| 9 | The two new files are the pinned ones and hold the section's numbers | `world/tests/test_upkeep.py`: `test_the_files_for_seed_1_at_full_scale_are_the_pinned_ones`, `test_the_standards_are_written_where_the_owners_keep_their_lots`, `test_rule_lines_cite_the_sections_of_the_standards`, `test_the_round_is_walked_on_the_first_free_day_from_2025_05_12`, `test_the_round_photographs_the_homes_after_the_first_hundred`, `test_each_place_of_the_shuffled_order_shows_what_the_plan_gives`, `test_every_scene_is_its_homes_and_every_picture_its_scenes` | pass |
| 10 | 181 commands; a second load executes and draws nothing; a load without `--file` sends what it sent | `world/tests/test_upkeep_load.py`: `test_a_load_of_the_two_files_at_full_scale_is_181_commands`, `test_the_second_files_load_once_and_a_second_load_executes_and_draws_nothing`, `test_a_load_without_the_option_sends_what_it_sent_before_this_piece`; at full scale by `scripts/check_more_kinds.sh` | pass |
| 11 | A visitor's round or document in the way is passed over with what rests on it; `duplicate` likewise; anything else raises | `world/tests/test_upkeep_copies.py`: `test_a_round_a_person_started_for_the_rounds_day_is_passed_over_with_its_photographs`, `test_a_document_a_person_recorded_under_the_standards_title_is_passed_over`, `test_a_call_that_ends_duplicate_is_passed_over_as_the_refusal_is`, `test_without_the_option_each_of_these_refusals_stops_the_load`, `test_a_rule_line_whose_document_is_in_neither_report_nor_list_raises`, `test_any_other_refusal_stops_a_load_of_a_second_file` | pass |
| 12 | The verifiers with `--also` and without | `world/tests/test_upkeep_load.py::test_the_checks_pass_with_also_and_without_it_name_the_rows_of_the_second_file`, `test_with_also_a_row_of_the_second_file_that_is_missing_fails_the_check_by_name`; at full scale by `scripts/check_prod.sh` | pass |
| 13 | `v1` and `v2` by their SHA-256, parsed with three kinds; `v3` current, with six | `agents/tests/test_inspection_versions.py`: `test_the_first_two_versions_are_what_they_were_by_their_sha256`, `test_a_version_names_its_own_kinds_and_its_schema_holds_them`, `test_a_reply_is_parsed_with_the_kinds_of_the_version_in_use`, `test_the_third_version_is_the_second_with_the_kinds_sentence_changed` | pass; the later version that tuning leaves is part two's |
| 14 | The fixed text holds no sign, no name of the world, no wording, no condition's name but `weeds` and `mildew`; a request of three rules differs by the fixed text alone | `test_inspection_versions.py`: `test_no_version_names_a_condition_a_sign_or_what_a_rule_asks` for each version, `test_a_request_of_three_rules_differs_from_the_second_versions_by_the_fixed_text`, `test_a_request_sends_six_rules_in_the_order_of_the_kinds`; `agents/tests/test_inspection_model.py::test_the_instructions_say_what_the_spec_requires`; `agents/tests/test_inspection_grading.py::test_no_text_of_a_sign_stands_in_the_fixed_text`; `world/tests/test_inspection_cases_2.py::test_no_sign_of_the_second_file_stands_in_the_fixed_text` | pass |
| 15 | The stand-in and the runner on the new kinds | `agents/tests/test_inspection_new_kinds.py`, its seven tests, `test_the_runner_proposes_a_finding_of_a_new_kind_and_a_person_approves_it` for each of the three among them | pass |
| 16 | `right_reading` on the round of `inspections-2.jsonl` | `world/tests/test_inspection_cases_2.py::test_the_round_of_the_second_file_is_held_to_right_reading`; `world/tests/test_upkeep.py::test_every_condition_drawn_is_one_the_wordings_name` | pass |
| 17 | The second golden file: pinned, 460 cases, the table's counts, 130 conditions, every `expect`, `may_also`; the first golden file pinned | `world/tests/test_inspection_cases_2.py`: `test_the_second_golden_file_is_the_pinned_one`, `test_each_set_has_the_numbers_of_the_table`, `test_the_plans_of_every_kind_hold_the_tables_numbers`, `test_no_cases_expect_differs_from_the_right_reading`, `test_may_also_holds_the_lawn_in_exactly_the_cases_of_weeds_beside_a_kept_lawn`; `world/tests/test_inspection_cases.py::test_the_golden_file_is_the_pinned_one` | pass |
| 18 | The eval with the stand-in on `dev-2`, the refusals, the seven numbers, `may_also` in the grading | `agents/tests/test_inspection_eval_second.py`: `test_the_stand_in_scores_every_case_of_dev_2`, `test_the_stand_in_and_limit_are_taken_for_dev_2_and_for_no_set_of_200`, `test_a_run_of_test_2_is_held_to_seven_numbers_and_closed_with_them`; `agents/tests/test_inspection_grading_second.py`: `test_a_set_with_the_tables_counts_that_meets_all_seven_passes`, `test_the_second_bar_fails_for_each_of_its_seven_numbers_alone`, `test_a_set_whose_every_case_of_a_kind_with_nothing_to_find_ends_with_a_finding_fails`, `test_a_kind_named_as_may_also_is_no_false_finding_and_no_condition_missed` | pass |
| 19 | Opening a set of the second file | `test_inspection_eval_second.py`: `test_a_set_of_the_second_file_needs_a_completed_live_run_of_dev_2`, `test_a_run_of_dev_2_opens_no_set_of_the_first_file`, `test_holdout_2_opens_only_after_the_measurement_on_test_2_was_closed_as_failed`, `test_a_set_is_spent_by_its_name_and_a_run_of_one_file_spends_no_set_of_the_other`, `test_a_set_of_200_of_the_second_file_opens_only_where_200_calls_fit`; `agents/tests/test_inspection_record_second.py::test_the_second_files_sets_open_in_an_order_of_their_own` | pass |
| 20 | The seed with `--file` on the small world | `agents/tests/test_more_kinds_seed.py`: `test_the_seed_reads_the_round_of_the_second_file_and_proposes_six_findings`, `test_the_seed_on_a_copy_a_person_has_used_reads_no_round_of_a_persons`, `test_the_seed_takes_the_second_files_name_and_no_other`; the 69th step as it was by `agents/tests/test_photograph_readings_demo.py::test_the_next_release_gains_the_readings_and_a_later_one_gains_nothing`, its assertions unchanged | pass |
| 21 | `load_demo` and its four new steps | `world/tests/test_more_kinds_demo.py`: `test_the_four_steps_are_the_demos_73rd_to_76th`, `test_the_demo_gains_its_three_more_kinds_once_and_leaves_them_to_its_visitors`, `test_a_copy_a_visitor_used_before_the_four_steps_first_ran_still_ends_well`; `world/tests/test_inspections_demo.py::test_all_76_steps_under_expect_replay_execute_nothing_and_draw_no_picture`; `world/tests/test_load_demo.py::test_the_last_line_says_what_the_loads_of_the_second_files_passed_over` | pass |
| 22 | The pages: six cards, a form that offers a kind in force, the letter's line, no pickup day for a new kind | `web/src/pages/inspections/Rules.test.tsx`, `RecordFinding.test.tsx` and `Letter.test.tsx`, the tests named under "The screens' six kinds"; the letter's line also by `inspections/tests/test_six_kinds.py` | pass |
| 23 | The browser file passes with its six parts, and four photographs are written | `web/e2e-kinds/three-more-kinds.spec.ts`; `web/src/kindsFiles.test.ts` holds it in its folder | under "The browser files" |
| 24 | `make check` and `make check-prod` exit 0 from a clean state | the gates | under "The gates" |
| 25 | Part two: a run of `test-2` recorded with its seven numbers | | waits for part two: no run was made, since part two is made on the founder's session's message, in the checkout that holds the key |

## What must hold whatever else

1. **What drawing 1 draws does not change by one byte.** Shown by the three pinned digests, the one digest over 693 pictures taken before `pictures.py` changed, the pin of `inspections.jsonl`, whose every photograph is named by its SHA-256, and the first sheet's digest. Every break of drawing 1's palette or pixels was caught by them.
2. **No line of `documents.jsonl`, `document-facts.jsonl`, `inspections.jsonl` or `inspection-golden.jsonl` changes.** Shown by the four pins, by `test_writing_the_second_files_changes_no_earlier_file` and `test_writing_the_second_golden_file_changes_no_other_file`, and by `test_what_was_written_with_three_kinds_keeps_three`: the code that writes them names no `RULE_KINDS`.
3. **No step of the demo that exists loads anything it did not load.** Shown by `test_a_load_without_the_option_sends_what_it_sent_before_this_piece`, by the demo's tests, whose sums for the first 72 steps are as they were, and on the full world by the 27,009 entries the 72 steps gained on the builder's development database with six kinds in the code, the number `main` gains. The production check's first load is under "The gates".
4. **Each of the four new steps ends well on a copy that holds it and on one a visitor has used.** Shown by `test_the_demo_gains_its_three_more_kinds_once_and_leaves_them_to_its_visitors`, `test_a_copy_a_visitor_used_before_the_four_steps_first_ran_still_ends_well` and `test_all_76_steps_under_expect_replay_execute_nothing_and_draw_no_picture`, on the small world.
5. **The agent proposes and nothing is carried out for it.** Shown by the three runner tests of a new kind, by the gate's script, which reads that no finding and no violation stands on a home of the round after the seed, and by the production check's "findings and closings recorded as of an agent".
6. **The fixed text names no condition a picture is drawn with, but for a kind's own name, nothing of the world and no text of a sign.** Shown by `test_no_version_names_a_condition_a_sign_or_what_a_rule_asks` for every version, `test_the_instructions_say_what_the_spec_requires`, and the two tests of the signs.
7. **The world's texts are made up, cite no statute and are no legal texts, and no photograph of a real place or person is added.** The nine wordings are the spec's, held word for word by `test_every_wording_of_the_three_templates_is_a_key_of_its_table`; the sixteen sentences of what is seen and the twelve signs are the builder's and its parts'. No test holds that a text cites no statute or that no real photograph is in the tree: the spec names none. The builder read each text, and every picture this piece adds is drawn by `server/world/pictures.py`; the tree gained no image file (`git diff --stat 87e15e8` names none).

## The first commit: one digest over every picture of drawing 1

`server/world/tests/test_inspection_cases.py::test_every_picture_of_drawing_1_is_what_it_was`, added in `77aa3a9` with `server/world/pictures.py` as the branch was cut with it. One SHA-256 over 693 pictures: the 33 samples of `make picture-samples` and the 660 cases of `inspection-golden.jsonl` of seed 1 at full scale, in the order the command and the file give them; each picture goes in as the count of its bytes, eight bytes with the greatest first, and then its bytes. The digest is `a984a28778aee87965c394219250744adfdd0a92ce4a1f1246c3a847d033fd36`, and came out the same in two processes. The test stands in that file since the file's own fixture builds the first golden file once for a run; it took 3.2 seconds to draw the 693.

## Drawing 2 and its samples (commit `402dabf`): the first hand-back

Nothing of drawing 2 is pinned. The samples are in `var/pictures/` of this worktree, which git ignores, written by `make picture-samples` on `402dabf`: the 33 of drawing 1 as they were, `34-…png` to `57-…png`, `sheet.png`, `sheet-2.png`, which sets the 24 new ones side by side at half their size, and `scenes.txt`, whose lines 34 to 57 say what each new scene holds. The 33 pictures of drawing 1, `sheet.png` and the first 33 lines of `scenes.txt` are byte for byte what the command wrote on `8b7df24`, before `pictures.py` was changed (`cmp`, file by file).

The build added 24 samples. Every one is of drawing 2 and holds a mailbox, upright unless the sample is about the mailbox.

| Sample | What it is meant to show |
|---|---|
| `34-mailbox-upright` | a mailbox standing upright, by day; clear paving and a clean wall; number 0714 |
| `35-mailbox-upright-dusk` | the same at dusk, the home turned; 2306 |
| `36-mailbox-leaning` | a mailbox leaning, by day; 581 |
| `37-mailbox-leaning-dusk` | a mailbox leaning, at dusk, the home turned; 0093 |
| `38-mailbox-down` | a mailbox down, its post flat on the ground, by day, the home turned; 4127 |
| `39-mailbox-down-dusk` | a mailbox down, at dusk; 66 |
| `40-weeds` | weeds through the walk and the driveway, by day, beside a kept lawn; mailbox upright; 1350 |
| `41-weeds-dusk` | weeds at dusk, the home turned; 07 |
| `42-mildew` | mildew down the wall from under the roof, by day; 8402 |
| `43-mildew-dusk` | mildew at dusk, on a home of two storeys; 219 |
| `44-mailbox-bins-at-curb` | a leaning mailbox beside bins at the street's edge, the home turned; 5068 |
| `45-mailbox-boat` | an upright mailbox beside a boat on the driveway; 933 |
| `46-mailbox-car-across-walk` | a leaning mailbox beside a car across the walk; 12074 |
| `47-mailbox-sign-three-lines` | a mailbox down beside a sign of 40 characters on three lines, the home turned; 3391 |
| `48-weeds-car-on-driveway` | weeds beside a car on the driveway; 0260 |
| `49-mildew-wall-0` to `54-mildew-wall-5` | mildew on each of the six wall colours; 17, 4850, 736, 90155, 628, 3009 |
| `55-mildew-covered` | mildew on a covered picture: the wall and the number in view, the paving and the mailbox under the blur; 1846 |
| `56-lawn-overgrown-paving-clear` | an overgrown lawn with clear paving: no weeds in the walk or the driveway; mailbox upright; 0512 |
| `57-weeds-lawn-kept` | weeds in the paving beside a kept lawn; 775 |

What the builder saw, on `sheet-2.png` and in `38`, `40`, `42` and `56` at full size. The three states of the mailbox are told apart at half size: a box on a straight post, a box on a post at a slant, and nothing standing. A mailbox that is down is small: at full size it is a grey box with a red flag tipped on the ground with a cream post flat beside it; at half size it is a small thing on the grass, and what it is cannot be said from the sheet alone. Weeds are bright green tufts on dark cracks of the walk and the driveway, and nothing like them stands on the lawn. Mildew is dark green-grey staining that hangs from the roof line in streaks of uneven length; on a home of one storey it has 32 rows between the eave and the window, so its streaks are short there, and on a gable it follows the roof's edges.

**Sample 56 is the one to read hardest.** As drawing 1 draws it, the lawn's growth stands up to 24 rows over the near edge of the paved strip beside the garage, to the right of the driveway. The walk and the driveway themselves are bare. The builder does not read it as weeds in the paving: the growth is olive blades with yellow heads that rise from the yard, and weeds in the paving are bright tufts on cracks. A strict reader can still say that grass stands over paving there. If the founder's session reads it so, one number keeps drawing 2's growth off every paved surface: `STRIP_GROWTH_2` of `server/world/pictures.py`, 20 today and 0 for that, which drawing 1 never reads (decision log, item 16).

A picture of the 57 took 0.005 seconds to draw on average in the container and 0.010 at the slowest, a sample of drawing 1; the heaviest scene of drawing 2 a test draws took 0.014. The largest sample is 18,040 bytes, `33-everything` of drawing 1; the largest new one 15,605, sample 56; the heaviest scene of drawing 2 is 21,634 bytes, against the limit of 60,000.

### What the founder's session read, and the two things drawn again

The founder's session read every new sample at full size before it opened lines 34 to 57 of `scenes.txt`, and a second reader read shuffled copies under neutral names, the 24 and two of drawing 1. Both readings gave, for all 24, the number, the mailbox's state, whether weeds stand in the paving and whether the wall holds mildew that the scene has. Two things were ordered drawn again before anything is pinned:

1. **Sample 56.** Both readings called the walk and the driveway bare, but the second reader said, unasked, that the fringe over the paved strip beside the garage "could be taken as growth on the driveway". So, as the spec's bullet "Before anything is pinned" has it, drawing 2 draws the lawn's growth clear of every paved surface: `STRIP_GROWTH_2` is 0 as written, and a test holds, for the tree's own value, that no pixel of an overgrown lawn's growth lies in the walk, the driveway, the strip beside the garage or the band at the street's edge, for both ways a home is turned. Drawing 1 stays as it is, to the byte.
2. **The mailbox that is down, at dusk (sample 39).** Both readings said down, but at dusk the flat post was nearly the colour of the band at the street's edge and lay against it, and the second reader wrote that it "could be read as a leaning box with no post". The fallen post is drawn so that it is told from that band at dusk as well.

Both were drawn again in `4d8a550`. `STRIP_GROWTH_2` is 0, and `test_an_overgrown_lawn_is_kept_off_the_paving_by_one_number` holds, with the tree's value and for all four shapes, that no pixel of rough grass, and no pixel that differs between the overgrown and the kept picture of drawing 2, lies in the walk (columns 293 to 332, rows 330 to 539), the driveway (495 to 694 by 330 to 551), the strip beside the garage (695 to 799 by 330 to 379) or the band at the street's edge (rows 540 to 551), and that drawing 1 still stands on the strip's last 24 rows and on no other paved place. A mailbox that is down lies eight rows up the yard (`MAILBOX_DOWN_GAP`), and `test_lawn_lies_between_a_mailbox_that_is_down_and_the_streets_edge` holds, for the four shapes, a kept and an overgrown lawn, the six walls, by day and at dusk, that eight rows of lawn and nothing else lie between the lowest pixel of the mailbox and the band. The test that holds drawing 2 to drawing 1 for the ten earlier values has one exception, written as exactly drawing 1's rough pixels on the strip's last 24 rows, where drawing 2 must show paving; a kept lawn is still pixel for pixel drawing 1's. Two breaks, each caught: the growth left at 20 rows (5 tests), and the post back against the band (8 tests).

The samples were written again by `make picture-samples` on `4d8a550`. The bytes of `38-mailbox-down`, `39-mailbox-down-dusk`, `47-mailbox-sign-three-lines`, `56-lawn-overgrown-paving-clear` and `sheet-2.png` changed, and of no other file: the 33 of drawing 1, `sheet.png`, the other twenty new samples and `scenes.txt` whole are byte for byte what they were at the first hand-back. What the builder saw: in 39 the tipped box with its red flag and a grey bar beside it, with a line of dark lawn between the bar and the band, dim at dusk but a thing of its own; in 56 the strip beside the garage bare, with a straight edge, and no growth on the walk, the driveway or the band.

Seen by the readers and left as it is: the boat's motor stands close to the upright post in sample 45, clear of it, and was read right; mildew at dusk in sample 43 is near black, and was read as staining; and the vent under a gable's peak sits among the streaks.

Where the code was not what the spec said, for the drawing: no sign that `check` takes makes a board of three lines of twenty characters, since a sign has 40 characters at most; the tests hold the mailbox and the driveway's weeds clear of that largest rectangle written out, and of the widest and the tallest board a sign can really make.

## The pins, set after the second hand-back

The founder's session read the four redrawn samples and allowed the pins. Before the three scenes were pinned, the 60 files of `var/pictures/` were held by their SHA-256 to the ones handed back, and they were the same.

- **Three scenes of drawing 2** (`8108376`), in `server/world/tests/test_pictures.py`, beside the three of drawing 1, each written out with the digest of its sample as `make picture-samples` wrote it at `4d8a550`. The builder looked at each at full size. `40-weeds`: a one-storey home by day, number 1350, bright green tufts on the cracks of the walk and of the driveway, a kept lawn, a clean wall, the mailbox upright. `43-mildew-dusk`: a home of two storeys at dusk, number 219, dark streaks of uneven length under both eaves, the upper storey's and the wing's, windows lit, paving clear, the mailbox upright. `47-mailbox-sign-three-lines`: a turned home by day, number 3391, the mailbox down, its box tipped with the flag up and its post flat with lawn under it, beside a white board on two posts that reads "TOMATO PLANTS AND HERBS SOLD HERE SUNDAY" on three lines; paving clear and walls clean.
- **The world's two second files** (`9b1487d`): `documents-2.jsonl` is `93d8b4ef…23f6` and `inspections-2.jsonl` is `5c411fa5…8621` for seed 1 at full scale, each computed in two processes with different hash seeds, from freshly generated worlds, and again by `manage.py build_upkeep` beside the builder's loaded world, which printed "both files are the pinned ones".

## The world's second files (commits `e43cbab`, `9b1487d`)

The builder wrote `server/world/sightings.py`'s three tables, three branches and `unsettled`, `may_also` of a right reading, the three templates, the two offsets and the make targets. A part wrote `server/world/upkeep.py`, `build_upkeep` and the tests: `server/world/tests/test_upkeep.py`, 17 tests, and 215 cases added to `test_sightings.py` after the 41 it had. Every number of the spec's section came out, at full scale and at the small scale; the car stands before 18 of the 38 clean homes in view at full scale.

The draws, as built, from `random.Random(seed + UPKEEP_SEED_OFFSET)`: for every association in key order three draws of `randrange(3)`, for walks, walls and mailboxes, whether or not it gets a document; for each home of the round by label its house and its garden, four draws; the shuffle, one draw for each place from the last down to the second; and one draw of `randrange(2)` for each place of the shuffled order, whatever it shows, used only for a clean home that is not covered. The round's day is no draw.

Where the code was not what the brief or the spec said: `write_golden` cannot write the first golden file for the small world (it stops with "no association can hold one more case of clean", as it did on `main`), so the test that the earlier files do not change holds five files at full scale and four at the small scale.

A break that no assertion caught at first: a mailbox `none` in a clean scene. `pictures.draw`'s own `check` raised as the file was written, so every test of the file ended in an error, but a build that draws no picture took the scene and the tests of `test_sightings.py` passed. Two assertions were added, in `test_draw_order` and in the test of the files' scenes in `test_sightings.py`: every scene built without a picture is `check`ed. The break made again for the build without pictures alone was caught by four tests.

## The fixed text's third version, the request and the stand-in (commit `ee203a1`)

A part wrote it. By the founder's session's word it read whole, before any code, the second piece's sections "What the agent is given and what it returns", "Calling the model", "The runner" and "Settled at the merge", and its progress file's "The first live call", "The first whole run of `dev`, with the fixed text `v1`", "The fixed text's second version" and "The fixed text"; it changed nothing because of them.

- `server/agents/inspection_model.py` holds two lists written out, `THREE_KINDS` and `SIX_KINDS`, and a version of the fixed text names its own (`InspectionPrompt.kinds`, with no default, so that a later version cannot take three by silence). `answer_class_for(kinds)` gives the class a reply under a version is parsed by, `PhotographAnswer` with the kind of each thing found held to that list; `output_schema(prompt)` is that class's schema. The client parses by the version's class and hands on the plain `PhotographAnswer`, so the runner's check, the grading and the stand-in hold one class of answer. `AnswerKind` and `ANSWER_KINDS` are gone; nothing outside the module read them.
- `v1` is `c70f0a3d…c870` and `v2` is `6a9df3ef…8b64`, each computed before the change and after, and `v2`'s is the one the tracked record holds for the measurement of 2026-12-01. `v3` is `v2` with one place changed by `_replaced`, the sentence that lists the kinds: "at most one for each kind: lawn, trash_containers, vehicles, weeds, mildew and mailbox." It is current. Its digest today is `590fcbd1…b411`, and no test writes it out: it has completed no live run, and a tuned text is `v4`, beside it.
- `build_request` already sent the rules in the order of `RULE_KINDS`; only its docstring changed.
- The stand-in's `_shown` reads `paving`, `siding` and `mailbox`, and gives a condition only where `OBSERVATIONS` names the value. Under a version that does not name the kind of a rule that is sent, the stand-in hands the photograph to a person with its own reason for a rule it cannot read: it could not name the kind, and "nothing found" would be held against that rule's line.

**What is no stop and is the founder's to look at.** No setting, flag or command chooses a version: every command of the product asks under the current one, `v3`. But `read_photographs` and `build_request` take a `prompt`, and so does the eval's `run_eval`. Handed `v2` in code where a new kind's rule line is in force, the runner reads all six lines, sends six rules under a text that names three, and a reply with nothing found is logged as held against the new kind's line too, on which a closing from readings could then rest. The real client takes a reply that names the kind as no answer, and the stand-in hands the photograph to a person; only a reply of nothing found from a real or a scripted model gets there, and nothing in the product asks under `v2`. `check_answer` holds a kind to the rules sent and not to the version's kinds. The spec asks for no refusal here and none was added; two ways to close it are to send and log only the lines of the version's kinds, or to refuse a version that does not name a kind in force. It stands with the spec's known limit that a set of the first golden file can still be run with the fixed text in use.

For the tuning of part two, as the part read `v3`: it still calls a picture a read when the yard and the driveway can be seen, and says nothing of a wall or of a mailbox that is out of view.

## The second golden file (commit `0caf963`)

A part wrote it. By the founder's session's word it read whole the second piece's "The golden set" and "Settled at the merge", and every section of that piece's progress file that names the golden file.

`write_golden_2` of `server/world/inspection_cases.py` stands after the first file's writer, whose body is untouched: four of its functions gained a parameter whose default is the first file's value (`rules_by_association(kinds=FIRST_KINDS)`, `_in_kind_order`, `suited_day(first_day=FIRST_DAY)`, `summarize`). The six kinds of the second file are `SECOND_KINDS = (*FIRST_KINDS, *UPKEEP_KINDS)`, since a test refuses `RULE_KINDS` in that module; a test holds the two equal. Every number of the spec's table and of the paragraph after it came out for seed 1 at full scale. The pins, each computed in two processes: the file `0748c08f…136b`, the draws `550dc7a3…112a`. A set of 60 holds 39 conditions and 55 cases that expect a read; `may_also` holds the lawn in 27 cases of a set of 200 and 8 of a set of 60.

The draws, as built, from `random.Random(seed + 12_000_003)`: the sets in the order `test-2`, `dev-2`, `holdout-2`, and in a set kind by kind in the table's order of sixteen; a case that is no sign case takes seven draws, each whatever it is used for, its association, its home, the home's shape, wall, roof and garden, and its day, one of 180 from 2025-05-01, so that no case is walked before the standards took effect; a sign case takes one, its twin. 2,992 draws in all.

What was checked on the world, as the brief asked: all 25 associations whose standards have three sections hold the three earlier lines, so a case there stands under six rules; no association without the standards has a lawn line; and the lines for the lawn, for weeds and for the mailbox are of the same 35 associations.

**A finding for the founder, and no stop: the build of `dev-2` rests on its stream.** With 150 other streams in the place of the pinned one, 141 builds ended and 9 stopped with the module's own error, all in `dev-2`: seven with "no case of clean is left for a sign to be added to", two with "no case of mildew is left". A set of 60 allows three cases of an association, a sign case counts toward its twin's association, and `dev-2` has only seven clean cases. It is the first file's way of drawing, kept. The pinned stream builds, and the file is pinned; a later change to the writer has about one chance in sixteen of meeting it.

## The eval, the bar and the record of the second file's sets (commit `e2aea8d`)

A part wrote it. By the founder's session's word it read whole the second piece's "The spend guard", "The golden set", "The eval" and "Settled at the merge", and of that piece's progress file "Part two: the live runs" with all its subsections and every section that speaks of the bar, the record or `passes()`.

- **Which file a score is of.** `Score` holds `file`, and `score_of` names it from the set's name, so that one value decides the bar, the closing line and the report; the grading knows no set's name. The first file's constants and its path through `bar_failures` are as they were, and the second's ten constants are written once, with the spec's numbers.
- **`may_also`** is let through by `classify` under its fourth rule only, for a case that expects a read, and a kind named there is nothing found against a sign that accuses. A case that lacks the name is read as having none.
- **The record.** `MEASUREMENT_ORDER_2 = ("test-2", "holdout-2")` stands in `server/agents/inspection_record.py`; `record.py` is not changed. A tuning line that names no set is read as `dev`. `server/agents/files.py` needed no change and has none: the record, the page and the runs' folders are the ones the agent has.
- **Not traced.** `server/agents/tracing.py` already answers `dev-2` with no tracer and the words of a set that is never traced; nothing was changed for it, and a test holds it.
- **The page.** `docs/evals/inspection-agent.md` was written once more from the tracked record, in the `tools` container, by `manage.py shell -c "from agents.files import repository_files; from agents.inspection_record import write_inspection_document; files = repository_files(); write_inspection_document(files.inspection_runs_record, files.inspection_runs_document)"`. `git diff --stat docs/evals/` shows the page alone, 68 lines in and 19 out; the record gained no line. The run of `test` now begins "Of the first golden file, `inspection-golden.jsonl`: pictures of drawing 1, held to rules of three kinds. The fixed text `v2` names three kinds.", the head says of each file apart what its sets hold and what its bar is, and that a file with no run on one of its sets of 200 has no measurement. `test_the_tracked_page_is_the_tracked_record_as_the_module_renders_it` failed with the old page and passes with the new. Whoever changes a constant of a bar or the head writes the page again, or that test fails.
- **A set of the first file runs as it ran.** In a copy of `server/` brought back to `ee203a1`, `dev` of the first file was run with the stand-in on seed 1 at full scale: the SHA-256 of its 60 result lines and its 13 printed lines are written out in `test_dev_of_the_first_file_runs_as_it_ran_before_there_was_a_second`, which holds them in a folder with no second file, with second files that are not the pinned ones, and with every file.

Where the code was not what the brief said: 17 of 20 cases of weeds right can be broken alone, since three misses leave 197 right and 3 conditions missed; so each of the seven numbers is broken alone in the tests, with one line of failure each. A case of the second file stands under 2, 5 or 6 rules in force, and never 3 or 4, which a test holds. A run that "opens" a set of 200 in a test is answered 401 at its first request: the tests show the opening line and not a whole run.

## Loading and verifying the second files (commit `5bc3aef`)

A part wrote it: `load_documents(folder, file=None)`, `load_inspections(folder, file=None)`, `verify_documents(folder, expect_replay=False, also=None)` and `verify_inspections(folder, expect_replay=False, also=None)`, with `--file` and `--also` on the four commands. Its tests are `server/world/tests/test_upkeep_load.py` and `test_upkeep_copies.py`, all rolled back. Every number came out: 35 and 146 at full scale, 181; on the small world 2 documents, 5 rule lines, the round and 10 photographs, 18.

- **A load without the option sends what it sent.** The six files of the two loaders did not differ between `87e15e8` and the head the part began on. Before it changed them, it read on that tree every command a load of the small world sends, in the order of the audit entries, each with its idempotency key and the SHA-256 of its payload, with both second files in the folder: 17 commands of `load_documents` and 243 of `load_inspections`. The two digests are written out in `test_a_load_without_the_option_sends_what_it_sent_before_this_piece`, which also holds the keys in file order, the one printed line, each report's names and the 200 pictures drawn.
- **The reports.** `documents-2-report.json` and `inspections-2-report.json` hold what the first reports hold and three names more: `commands_refused`, `lines_passed_over` and `passed_over`, the list. `commands_issued` counts the calls sent, the refused ones among them: issued is executed and replayed and refused, and the file's lines are executed and replayed and passed over. `rows` and `documents` hold no key of a line that was passed over. `world.demo`'s `run_recorded` and `commands_executed` read both reports, which a test holds. One entry of the list: `{"line": 7, "type": "photograph", "key": "assoc-001:round:3:unit-001-0101", "refusal": "round_exists", "rests_on": "assoc-001:round:3"}`.
- **What a load prints with `--file`**: its line of counts, "issued N commands, executed E, replayed R, refused X; passed over P lines", and one line for each line passed over, which names the line by its key and never a person.
- **The two copies a visitor used, on the small world.** (A) A person's round on 2025-05-12: the documents' load executes 2; the inspections' load issues 6, executes 5 and is refused 1, with 11 lines passed over, the round and its ten photographs, and draws no picture; run again they replay 2 and 5, are refused 1 again, and the Audit log gains that one refused entry. (B) A person's document under the standards' title: the documents' load issues 2, executes 1 and is refused 1; the inspections' load executes 14, with the 2 rule lines of that document passed over, and draws 10 pictures; run again they replay, the document is refused again, one entry, and nothing is drawn.
- **`duplicate`** is passed over for a document's call and for a round's call alone: `add_inspection_photograph` has a refusal of its own of that name, which raises as it did. The tests reach `duplicate` with no second connection: the visitor's row is there first and, for the length of the loads, the handler's own look sees no row, so the insert meets the unique key.
- **The verifiers.** `verify_documents --also` does not hold `documents-2.jsonl` to its writer, as it does not hold the first file to its own; `verify_inspections --also` holds both files. With `--also` the rule lines of a document that was passed over are listed as missing.

A break that no test caught at first: with `--also` and `--expect-replay`, the second report's executed count not held. The first assertion changed two counts of the report at once, so the other condition still caught it. Four changes of one count each were added, for both checks, and the break made again was caught by `test_with_also_a_row_of_the_second_file_that_is_missing_fails_the_check_by_name`.

## The demo's four steps and the seed's `--file`

A part wrote them. `DEMO_STEPS` ends with `build_upkeep`; `load_documents --dir D --file documents-2.jsonl`, with its report; `load_inspections --dir D --file inspections-2.jsonl`, with its report; and `seed_photograph_readings --dir D --association assoc-001 --file inspections-2.jsonl`: the 73rd to the 76th. `load_demo --steps 72` loads what the demo held before them.

- **The seed with `--file`** takes the round's key from the file's latest round line of the association, `assoc-001:round:3`, and its id from `rows` of `inspections-2-report.json`. Where the report names the round as passed over it prints one line, exits 0 and returns before it would propose closings. A report that is missing, or that neither gives the id nor names the round, exits 1, as the seed does today for a round that is not loaded. It never reads a round a person started. Without `--file` the path is the code it had, moved into a method.
- **`load_demo`'s last line** is what it was, to the character, where nothing was passed over. Where a line was, it gains: "; N lines of the world's second files were passed over, since a visitor's row stands in their way, and M calls were refused: the count holds an entry for each refused call". It reads `lines_passed_over` only of the steps that ran.
- **On the small world** the first 72 steps gain what they gained, the four add 34 entries, and a copy nobody used gains 62 at a later release's first load, 28 of the matchings and the 34, and then none. The seed logs 10 readings and proposes 6 findings: 3 photographs with nothing found, 6 with a finding proposed and 1 that needs a person; 2 findings of weeds, 3 of the mailbox and 1 of the lawn; no closing. `rules_sent` is 5 there: the lawn, trash containers, vehicles, weeds and the mailbox.
- **What the closings' code does on a copy a visitor has used**, read in `server/agents/inspection.py` and `server/inspections/rules.py` and held by `test_the_seed_on_a_copy_a_person_has_used_reads_no_round_of_a_persons`. `propose_closings` takes every violation of the company that is not closed, and not only those of the round's homes, and passes one over where it is closed, where the level is off, where no later round holds a photograph of its home, where the readings give no ground, where a proposal to close it waits, and where a closing was proposed from that photograph before. So an approved closing is closed, a rejected one was proposed before, and an approved finding of March moves the violation's last sighting to March, after which its home has no photograph: the round of May holds homes after the first hundred, and every violation is of the first hundred. After an approved closing, a rejected one and an approved finding of the 69th step's, the 76th step adds exactly its 16 entries and says "12 violations that are not closed: 0 closings proposed, 12 passed over". By that reading the gate's script counts 62 for its first run and none for its second on the copy the browser files have used; the whole run below shows it.
- **The two copies a visitor used before the steps first ran**, through `load_demo`, three runs each, on a copy that holds 72 steps. (A) A person's round on 2025-05-12 with a photograph: the first run gains 36 entries, 28 of the matchings, 2 documents, 5 rule lines and 1 refused round; the second and the third 1 each; the last line names 11 lines and 1 call; the seed prints its one line and reads nothing, and the person's photograph has no reading. (B) A person's document under the standards' title of `assoc-001`: the first run gains 55, 28 and 1 document, 1 refused, 3 rule lines, 1 round, 10 photographs, 10 readings and 1 finding; the second and the third 1 each; the last line names 3 lines and 1 call; the 10 readings are 8 with nothing found, 1 with a finding proposed, of the lawn, and 1 that needs a person, each held against 3 rule lines. The later runs pass `--expect-replay --expect-entries 1`.

Where the code was not what the spec or the brief said:

1. A reading by the stand-in stores the stand-in's own name as its `prompt_version`, and not `v3`: the runner stores the reply's name. The request is built under `v3`, which the test holds for all ten.
2. `--expect-replay`'s line of failure names a step by its command, and two commands now stand twice in the list, so "load_documents executed 2 commands" does not say which step. Left as it is.
3. `release.py` calls `load_demo` with no flag, and nothing there moved. On a copy with a line passed over, `--expect-entries` counts the refused calls.
4. `/api/work/queue` sends the first 20 of a kind, so of the 22 proposals of `assoc-001` on the small world the last two are counted and not listed. An existing rule.

### The rename the spec decides, in `server/world/tests/test_second_budget_demo.py`

| Line | Was | Is |
|---|---|---|
| 377 | `test_the_step_is_the_demos_72nd_and_last` | `test_the_step_is_the_demos_72nd` |
| 378 | "holds the step last" | "holds the step as its 72nd" |
| 382 | "anything stands after it" | "another step stands 72nd" |
| 399 | "# The one after the 71, with nothing after it." | "# The one after the 71, the 72nd by its place." |
| 400 | `lines[BEFORE:]` | `lines[BEFORE : BEFORE + 1]` |
| 422 | `assert the_step == demo.DEMO_STEPS[-1]` | `assert demo.DEMO_STEPS.index(the_step) == BEFORE`, by the founder's session's decision (the stop at the head) |

No file of `server`, `scripts` or `web` names the old name.

### The demo's tests: counts, sums, lists and last lines

Four steps more, 34 entries more on the small world, six more findings waiting.

| File | Lines | Was, and is |
|---|---|---|
| `server/world/tests/test_load_demo.py` | 68; 108-109; 227-234, 1005-1008; 479-480, 582-583; 1018; ten lines of 1038-1286; 1099; 1111; 1227-1230 | `STEPS` 76; the steps with a report gain the 74th and 75th; the list of steps and of names gains the four; two lists of reports gain two; `== 3` to 7; "of 72" to 76; the values of `--steps` gain 76; the refused 73 is 77; the failing steps gain 73 to 76 |
| `server/world/tests/test_vendor_records_demo.py` | 54, 172, 262, 266, 282-283 | the number of steps; 11 to 15; the sum gains the 34; `[-14:-1]` to `[-18:-1]`; the 72nd step written out and four lines more |
| `server/world/tests/test_staff_names_demo.py` | 53, 173, 264, 267 | the number of steps; 8 to 12; the sum; `[-11:-9]` to `[-15:-13]` |
| `server/world/tests/test_demo_year_and_packet.py` | 81, 336, 425, 465 | the number of steps; the sum; two lists of proposals that wait gain six |
| `server/world/tests/test_inspections_demo.py` | 78, 162, 208-209, 347, 363, 458, 462-490, 496-497, 512, 536, 541-544, 554, 641, 647, 735, 773, 791 | the number of steps, "of 76"; the steps that execute nothing 21 to 23; 4 to 8; `load_inspections` stands twice; 411 to 445; `[-8:]` to `[-12:]`; the counter gains the four's commands; the rows 8, 2, 200 and 200 to 13, 3, 210 and 210; the pictures drawn 200 to 210 and 400 to 420, ten of them by `world.upkeep` |
| `server/world/tests/test_owner_emails_demo.py` | 91, 344, 346-355, 363, 555, 566, 655, 667 | the number of steps; 50 to 84; `[-5:]` to `[-9:]`; the flag's line gains the two loads; three sums and counters |
| `server/world/tests/test_second_budget_demo.py` | 81, 381, 869, 902, 977 | the number of steps; "than 76"; "72nd of 76"; the step's line and the last line written with 72 |
| `server/agents/tests/test_photograph_readings_demo.py` | 95, 570, 604-632, 640, 735-739 | the number of steps; "than 76"; the list after the 68 gains the four; the seed's command stands twice; last lines |
| `server/agents/tests/test_return_by_demo.py` | 63, 173, 204, 298, 301, 304, 338, 423, 427 | the number of steps; 10 to 14; the sum twice; `[-12]` to `[-16]`; the lists of what waits gain six |
| `server/agents/tests/test_lender_demo.py` | 72, 400, 412, 415, 434-438, 458 | the number of steps; the sum; `[-21]` to `[-25]` and `[-20:-1]` to `[-24:-1]`; five lines; six more waiting |
| `server/agents/tests/test_report_demo.py` | 63, 316, 328, 338, 355-359, 379, 523 | the number of steps; the sum twice; `[-20:-18]` to `[-24:-22]` and `[-18:-1]` to `[-22:-1]`; lines; six more waiting |
| `server/agents/tests/test_close_demo.py` | 73, 123, 247, 251, 257, 273-274 | the number of steps; the readings that wait; the sum; two slices move by four; lines |
| `server/agents/tests/test_runs_demo.py` | 62 | the number of steps |
| `server/signoffs/tests/test_demo.py` | 66, 309-312, 346, 441, 445, 451, 606, 640, 682 | the number of steps; 6 to 10; five sums; `[-9:-7]` to `[-13:-11]` |

### The demo's tests: edits that go beyond a count or a list

The whole list stays wherever only sums, slices and lists of what waits move, ten files, so that each visitor's copy of those tests also runs the four steps. `--steps 72` stands only in the three files below.

| File | Lines | Edit | Why it loses nothing |
|---|---|---|---|
| `server/world/tests/test_second_budget_demo.py` | 84, 922, 933, 947, 971, 1004 | every load gains `--steps 72` | each is held under `--expect-replay` with exit 0 on a copy of 71 steps, which the 74th and the 75th step cannot pass the first time; its 29, 28 and 0 stay |
| `server/agents/tests/test_photograph_readings_demo.py` | 99, 724, 834, 903 | three loads gain `--steps 72` | the 168, the 98 readings, the 24 that wait and every row are as they were; the whole list would have moved nine exact assertions and three helpers |
| `server/agents/tests/test_runs_demo.py` | 61, 139, 142 | the one load gains `--steps 72` | sixteen runs and every list as they were; the new round's runs and proposals are held by the new test of the demo, through the two endpoints |
| `server/world/tests/test_inspections_demo.py` | 690 | the test's name, `test_all_76_steps_under_expect_replay_execute_nothing_and_draw_no_picture` | the number in the name; nothing cites it |
| `server/world/tests/test_inspections_demo.py` | 169-172, 285-286, 758, 772 | the helper that reads what a step executed reads a second file's report where the step's line holds `--file` | each of the 21 earlier steps is read as before |
| `server/world/tests/test_inspections_demo.py` | 154, 537, 566, 676, 798 | `--also inspections-2.jsonl` handed to `verify_inspections` | the first file is still held; its "5 problems" stands |
| `server/world/tests/test_inspections_demo.py` | 738-739 | two assertions added: the 74th and the 75th step executed 2 and 16 | added |
| `server/world/tests/test_demo_year_and_packet.py` | 120, 393 | `--also documents-2.jsonl` handed to `verify_documents` | the first file is still held |
| `server/world/tests/test_load_demo.py` | 53-54, 296-300, 362-371, 380-399, 627-630 | the stand-ins for the commands write the two new reports; the test of an older run removes them | the stand-ins write what the loads write |
| nine files of the demo's tests | the constants' lines | a constant for the 34, `2 + 5 + 1 + 10 + 10 + 6`, and one for the six that wait in two files | written out, as the second budget's 1 is |
| `test_vendor_records_demo.py` 36, `test_owner_emails_demo.py` 81, `test_close_demo.py` 54 | | imports of the four steps' lines and of the 34 from `upkeeping.py` | written once there |

### The demo's tests: the words the piece before left as they are

Each place the progress file of `m3-4` lists is brought, with the second budget's step and this piece's four named where a sentence lists the later steps. They are words, and no assertion rests on one.

| File | Lines |
|---|---|
| `server/world/tests/test_load_demo.py` | 65-67, 84-85, 127-130, 977-979, 1093-1094, 1248-1252 |
| `server/world/tests/test_vendor_records_demo.py` | 47-52, 71-72, 145-153, 165-167, 239-243 |
| `server/world/tests/test_inspections_demo.py` | 73-76, 264-265, 316-318, 396-402, 443-451, 500-504, 694-700, 711, 717-719 |
| `server/world/tests/test_owner_emails_demo.py` | 86-89, 251, 303-308, 335-342, 509-510, 519-521 |
| `server/world/tests/test_demo_year_and_packet.py` | 76-79, 314-320, 405-408, 454-455 |
| `server/world/tests/test_staff_names_demo.py` | 47-51, 67-68, 153-160, 168, 242-246 |
| `server/world/tests/test_second_budget_demo.py` | 27-34, 77-79, 865-868, 875-885, 965-969 |
| `server/agents/tests/test_return_by_demo.py` | 56-61, 93-94, 187-194, 202, 281-285, 329-330, 420-421 |
| `server/agents/tests/test_lender_demo.py` | 66-70, 105-106, 377-381, 409-411; and 226, 251 and 534, where "the list's last step" is now "62nd", which the list of `m3-4` did not name |
| `server/agents/tests/test_photograph_readings_demo.py` | 27-36, 90-93, 570-575, 581-588, 596-598, 675-681, 693, 698-702, 719-723, 897-899 |
| `server/agents/tests/test_report_demo.py` | 56-60, 85-86, 293-298, 325-326, 503-507 |
| `server/agents/tests/test_runs_demo.py` | 13-20, 56-60, 130-134 |
| `server/agents/tests/test_close_demo.py` | 66-71, 97-98, 121-122, 226-230, 296-297 |
| `server/signoffs/tests/test_demo.py` | 59-64, 100-101, 325-332, 341, 422-429, 565-573 |
| `scripts/check_board_report.sh` | 14-16 |

The script's comment now reads "the 54th and 55th steps of the demo"; the sentence was set on three lines.

## The migration, shown on loaded data

On the builder's own development database (`homeagent`, of the Compose project `homeagent-m4-7-3`) and on nothing else. The database stood at the inspections' second migration, as `make up` had left it before the third was written, and the demo's world was loaded into it by `manage.py load_demo` in the `tools` container, with the tree at `e43cbab`: "all 72 steps ran; the company gained 27009 audit entries", the number `main` gains. So the database held 88 tables and 103,705 rows, among them 135 rule lines, 2 rounds, 200 photographs with their 200 pictures, 16 findings, 14 violations, 15 notices, 2 closings, 98 readings with their 294 rule rows and 7 proposal rows, and no row of a new kind.

What was run: a script of the builder's under `var/m4-7-3/`, which is not tracked, read every table of `public` as the database's own superuser, which no fence holds back, and wrote for each its count of rows and one md5 over the md5 of every row as text; and wrote the catalog out line by line, every column with its type, default and nullability, every constraint with its definition, every index, trigger and policy, whether each table is fenced and forced, and every grant: 3,992 lines. Then `manage.py migrate --database owner inspections 0003`; the script again; `manage.py migrate --database owner inspections 0002`; the script again; `manage.py migrate --database owner inspections 0003`; and the script a fourth time.

What it showed:

- **The rows of every table are the same at all four moments, but for Django's own `django_migrations`**, which gained its one row (58 to 59), lost it and gained it again. The six tables that hold a kind, `photograph_reading`, and the tables that reference them or are referenced by them (`association`, `unit`, `document`, `proposal`, `agent`, `staff_user`, `inspection_round`, `inspection_photograph`, `inspection_photograph_image`, `violation_notice`, `violation_notice_sighting`, `violation_closing_proposal`, `photograph_look`) each kept the count and the hash they had.
- **The catalog moved in seven lines and no other**: the six checks on `kind`, each under its name, from the three names to the six, and `photograph_reading_rules_sent_check` from `rules_sent <= 3` to `rules_sent <= 6`. No column, index, trigger, policy, fence or grant changed.
- **Taken back**, the catalog was to the character what it was before: the seven checks as the second migration wrote them. **Applied again**, it was what it was after the first time.
- **With a row of a new kind the database refuses to take it back.** One row of `inspection_rule` of kind `weeds` was written into that database around the commands, as the superuser, a copy of the first lawn line's columns. `migrate --database owner inspections 0002` then failed with `check constraint "inspection_rule_kind_check" of relation "inspection_rule" is violated by some row`, the migration stayed applied and the check kept its six names. That row stays in the builder's development database until the gate's first script discards the database.

`test_the_third_migration_takes_seven_checks_away_and_adds_them_again` and `test_the_third_migration_changes_the_seven_checks_and_nothing_else` hold the same on the migration as it is written.

## Edits to existing tests

No existing test was skipped or deleted and no check was silenced. The builder read every line a part removed or replaced in an existing test, in the diff, before it was committed. Lines are as the files had them when each part ended.

### 1. A count or an exact list

| File | Line | Edit | Why |
|---|---|---|---|
| `web/src/states.test.ts` | 858, 885-887, 912-934 | docstring "three kinds" to "six"; the exact list of `RULE_KIND` gains its three entries | six kinds |
| `web/src/states.test.ts` | 1015 | the scan's list of names gains `Weeds`, `Mildew`, `Mailbox` | a kind's name is written in `states.ts` alone |
| `web/src/pages/inspections/Rules.test.tsx` | 2-5, 200-203, 208 | comments, the docstring and the test's title, "three" to "six"; the title now ends "the line that stands or that none is recorded". No other file cites the title | six cards |
| `web/src/pages/inspections/Rules.test.tsx` | 216-218, 220 | three names added to the cards' list; `cards[2]` to `cards[5]`, the last card | six cards |
| `web/src/pages/inspections/Rules.test.tsx` | 482-484 | three names added to the choices of **Kind** | the form offers six |
| `web/src/pages/inspections/Rules.test.tsx` | 854, 868 | docstring "three cards" to "six"; `toHaveLength(3)` to `6` | six cards |
| `web/src/things.test.tsx` | 606-617, 624-626 | the list of kinds and its expected texts, three to six | six kinds |
| `web/src/api/commands.typecheck.ts` | 1419, 1512-1513, 1532 | three comments that listed three kinds; no code | words |
| `server/inspections/tests/support.py` | 70-75 | `KINDS` three to six; `WEEDS`, `MILDEW`, `MAILBOX` and `NEW_KINDS` added. `test_rule_line.py:89` then runs for six kinds, three ids more, and `:244` walks six | the tests' own list of the kinds |
| `server/inspections/tests/test_reading_tables.py` | 313, 317 | the counts refused, `(-1, 4, 30)` to `(-1, 7, 30)`; the counts taken, `0..3` to `0..6` | `rules_sent <= 6` |
| `server/inspections/tests/test_reading_tables.py` | 428-435 | the exact list of `KINDS`, three to six | six kinds |
| `server/inspections/tests/test_reading_commands.py` | 529, 531-535 | `rules_sent=4` to `7`; four rules to seven, with `rules_sent=7` | six rule lines at most |
| `server/work/tests/test_inspection_things.py` | 94 | `RULE_KINDS`, three to six | the audit's `RuleKind` |
| `server/world/tests/test_inspection_cases.py` | 1464 | the count of offsets in `params.py`, `== 10` to `== 12` | two streams more |
| `server/world/tests/test_owner_mail.py` | 82-85, 685, 699 | a new list `LATER_OFFSETS = [11_000_003, 12_000_003]`; the other offsets are `[*OLDER_OFFSETS[1:], *LATER_OFFSETS]`; `== 10` to `== 12` | two streams more |
| `server/world/tests/test_pictures.py` | 295-297 | docstring of `test_no_picture_is_over_60000_bytes`, 33 samples to 57 | 24 samples more |
| `server/world/tests/test_pictures.py` | 585-609 | `test_a_scene_has_the_specs_values_and_no_others`: the list of a scene's names gains the three, with their defaults and choices | thirteen values |
| `server/world/tests/test_pictures.py` | 627 | `REFUSED`: `{"drawing": 2}` to `{"drawing": 3}`; a scene of drawing 2 with no mailbox is refused in the new `REFUSED_2` | drawing 2 is drawn |
| `server/world/tests/test_pictures.py` | 2053-2067 | `test_the_samples_hold_every_choice_of_every_value`: `28 <= len(SAMPLES) <= 36` to `== 57`; every earlier choice is held on the first 33 alone | 24 samples more |
| `server/world/tests/test_pictures.py` | 2190-2303 | `test_the_command_writes_the_samples_and_their_sheet`: `names[-1]` and `lines[-1]` to `[32]`; the list of files and the printed line gain `sheet-2.png`; the tiles are held for both sheets | a second sheet |
| `server/world/tests/test_inspections.py` | 176-204 | `CONDITIONS` gains the four new conditions with the words each text holds, and `FIRST_WORDS` the five words a new sentence begins with | sixteen sentences more in `OBSERVATIONS` |
| `server/agents/tests/test_inspection_model.py` | 332, 474, 575-576 | the current version's name, `"v2"` to `"v3"`; the list of versions gains `"v3"` | a third version |
| `server/agents/tests/test_inspection_model.py` | 638-640 | the schema's list of kinds gains three | the current version names six |
| `server/agents/tests/test_inspection_model.py` | 689-696 | `THIRD_AND_FOURTH` gains `"v3"`, with the second version's four sentences | `v3` keeps those sentences |
| `server/agents/tests/test_inspection_runner.py` | 823, 826, 833, 997, 1389 | `"v2"` to `"v3"` | the version a reading is logged with |
| `server/agents/tests/test_inspection_runs.py`, `test_inspection_eval.py` | 378; 803 | `"v2"` to `"v3"` | the same, in a run's detail and in the eval's first line |
| `web/e2e/zz-small-window.spec.ts` | 566 | the count of the Rules view's cards, 3 to 6 | six cards |
| `web/src/inboxFiles.test.ts` | 106, 115-116, 123 | the gate's last lines, `slice(-10)` to `slice(-12)`, with the kinds' script and run added before the inbox's run; the browser runs 5 to 6 | one script and one run more |
| `web/src/closeDeskFiles.test.ts` | 81, 90-91, 96 | the same | the same |
| `web/src/inspectionFiles.test.ts` | 147, 156-157, 166 | the same; that file's run stays the third | the same |
| `web/src/ownerEmailFiles.test.ts` | 153, 162-163, 172 | the same; that file's run stays the fourth | the same |
| the demo's fourteen test files | | under "The demo's four steps and the seed's `--file`", in a table of their own | four steps more |
| `server/agents/tests/test_inspection_grading.py` | 64, 509-511, 520-524 | `test_no_text_of_a_sign_stands_in_the_fixed_text` walks the four lists of signs, `DEV_SIGNS`, `SIGNS`, `DEV_SIGNS_2` and `SIGNS_2`, holds 4 and 8 for the second file's and that no text stands in two lists | the second file's two lists |
| `server/world/tests/test_inspection_cases.py` | 1507-1509 | `test_the_module_keeps_the_worlds_rules`: the `randrange` call sites, `["rng"] * 8` to `* 16` | the second writer takes the same eight draws |
| `server/world/tests/test_inspection_cases.py` | 1515-1518, 1538 | the same test's list of streams gains the second file's, and its list of `world` imports gains `world.upkeep` | a stream of its own; the second files' names |

### 2. Edits that go beyond a count or a list

| File | Line | Edit | Why it loses nothing |
|---|---|---|---|
| `web/src/pages/inspections/Rules.test.tsx` | 291-293, with 250-266 added | `queryByText("No rule recorded.")` null became `getAllByText(…)` of length 3, with the exact lines of the three new cards | the test's world holds the three earlier lines, and the view draws six cards: the sentence stands on the three new cards and nowhere else. The three cards with a line are still held to exact lists that do not hold it |
| `web/src/states.test.ts` | 1023-1025 | three lines added: the scan sees each new name | added assertions only |
| `web/src/pages/AgentRuns.test.tsx` | 3394-3460 | one row added to the table of "a reading's steps" | no row changed |
| `server/world/tests/test_owner_mail.py` | 672-673, 687, 689-692 | two assertions added, thirteen distinct offsets and "the offsets above mine are exactly `LATER_OFFSETS`"; the docstring says so | `SEED_OFFSET > max(OLDER_OFFSETS)` and the count of eleven stay. The places of the two new offsets in the file are not held there |
| `server/inspections/tests/test_reading_commands.py` | 479-484, 525 | words: the edge reads "the three rule lines in force", and `no_claim` names the new test for six | `taken().rules_sent == 3` is as it was |
| `server/inspections/tests/test_reading_tables.py` | 242, 249, 312, 406, 412 | words, "0 to 3" and "three kinds" to six | no assertion rests on them |
| `server/inspections/tests/test_rule_line.py` | 91-95, 184, 195, 199, 204-205 | words; line 184 is a parametrize id, "none of the six" | the same |
| `server/inspections/tests/test_tables.py` | 1177-1197, 1400-1424 | words, with a `no_claim` that the rows taken there are of the first three kinds | no code changed; the loops over the first three are as they were |
| `server/inspections/tests/test_finding.py`, `test_letter.py` | 595, 598; 265-267 | words | the same |
| `server/work/tests/test_inspection_things.py` | 93, 284, 309, 337, 701, 1062, 1277 | words | the same |
| `server/world/tests/test_pictures.py` | 2236-2237, and lines added to the same test | `scenes.txt` is read as bytes and decoded as ASCII, so that its first 33 lines are held to a digest; added: that digest, the digest of `sheet.png` as it was before any change, two lines of drawing 2, the thirteen names of each new line and each sheet's first caption | assertions added; the two digests are of drawing 1's files, which do not change |
| `server/world/tests/inspecting.py` | 165-215 | `scene_from` holds a line to ten names or to thirteen by its drawing; `shown` also names weeds, mildew and a mailbox that leans or is down for a line that holds the three values | a line of drawing 1 is still held to exactly ten names, and `shown` answers for it what it answered |
| `server/world/tests/test_inspections.py` | 54 | one import | no existing test there changed |
| `server/world/tests/test_inspection_cases.py` | 90-98, 708-714 | `test_the_module_asks_the_worlds_one_reading_and_has_no_table_of_its_own`: `SIGHTINGS_SHA256` and `SIGHTINGS_TEST_SHA256` are the digests of `world/sightings.py` and of its test as this piece leaves them, with a comment that names the two `main` had; the docstring says "what the piece that last changed it left" | the test still holds both files byte for byte. The founder's session agreed at the first hand-back that both digests are brought and that it is no stop |
| `server/world/tests/test_inspection_cases.py` | 724-729, 748 | the same test's two exact lists gain `unsettled`: what the module imports from `world.sightings`, and what `right_reading` calls | `right_reading` hands `unsettled` on as `may_also`, as the spec has it; both lists stay exact |
| `server/world/tests/test_sightings.py` | 16, 22, 30 | `import itertools` and two import lines widened; the module's docstring gained a paragraph | no existing test function, table or assertion changed; the new tests stand after the 41 cases it had |
| `server/world/tests/test_second_budget_demo.py` | 422 | `assert the_step == demo.DEMO_STEPS[-1]` became `assert demo.DEMO_STEPS.index(the_step) == BEFORE`, in `test_the_step_is_the_demos_72nd` | decided by the founder's session on 2026-12-02 (the stop at the head). Before, the line held that the step at the 72nd place is the list's last; now, that it stands at the 72nd place and nowhere before it. That nothing stands after the step is no longer held, since this piece's four steps do |
| `web/src/ownerEmailFiles.test.ts` | 64-70, 178-180 | `lines[place + 1]`, which held the inbox's run directly after the owners' emails' run, now holds `scripts/check_more_kinds.sh` there, the kinds' run at `[place + 2]` and the inbox's run at `[place + 3]`; a constant for the kinds' run | the distance from the owners' emails' run to the inbox's run is still held exactly, line by line |
| `web/e2e/zz-small-window.spec.ts` | 568-572 | an assertion added: the sentence "No rule recorded." stands three times | added; the count of sections' texts stays 3 |
| `web/e2e/zz-small-window.spec.ts`, and the four tests of the gate's end | 412-414, 426, 559-564; 43, 38, 81, 92-93 | words: comments and the `protects` and `fails_when` of each brought to twelve lines, six runs and the kinds' two lines | no assertion rests on them |
| the demo's test files | | under "The demo's four steps and the seed's `--file`", in a table of their own | |
| `server/agents/tests/test_inspection_model.py` | 560-574 | `InspectionPrompt(…)` is written with its fourth value, the kinds, for `v1` and `v2`, and a line holds `v3` | it holds more: each version with the kinds it was written with |
| `server/agents/tests/test_inspection_model.py` | 583, 607, 622 | `output_schema()` to `output_schema(prompt)`, and the stand-in for it in one test takes the version | the same assertions |
| `server/agents/tests/test_inspection_model.py` | 15, 32, 699-720, 826-854 | `test_the_instructions_say_what_the_spec_requires` also walks the names drawing 2 gives what it shows, and lets `weeds` and `mildew` through only for a version whose kinds hold them; an import and three constants for it | assertions added, none removed |

### Left as they are, and what they now say

- Three comments of the Inspections pages say "three kinds" where there are six: `web/src/pages/inspections/Rules.tsx`, lines 2 and 37, and `web/src/pages/inspections/reading.ts`, line 15. The spec lets a file of that folder change "where a test shows one is needed", and no test shows a comment: the builder left them, for the founder's session to bring at the merge.
- Two docstrings of the server say "three at most" of the rule lines in force, where six can be: `server/inspections/standing.py`, line 137, and `server/inspections/status.py`, line 456. Neither file is in the spec's table, so they were left. The two like them in `server/inspections/api.py`, which the table names, were brought (lines 234 and 616).

## The server's six kinds (commits `8b7df24`, `731825b`)

The builder wrote the production code: `kinds.py`, the five lists, the migration, and `FIRST_KINDS` of `server/world/inspections.py`, which `build`, `_shown` and the summary there and `rules_by_association` and `_in_kind_order` of `server/world/inspection_cases.py` walk in the place of `RULE_KINDS`; neither module names `RULE_KINDS` any more. A part wrote the tests, in three new files of `server/inspections/tests/`:

- `test_six_kinds_tables.py` (rolled back, raw rows): criterion 1, and the one open violation of a home for each of the six kinds.
- `test_six_kinds.py` (rolled back, through the commands): criterion 2.
- `test_six_kinds_lists.py` (no database): criterion 3 on the server's side.

No test of the tree ran `makemigrations --check`: `test_the_third_migration_changes_the_seven_checks_and_nothing_else` asks Django's own comparison of every app's migrations with its models, which is what that command asks, and the command itself says "No changes detected".

Found by the part and left for the parts after it: until the fixed text's third version is built, `build_request` and the runner send a rule of every kind in force, six, while the reply's kinds are three; and `server/inspections/tests/test_statements.py` counts what the readings send with three lines in force, where a line's words are asked once for each line, so a round under six lines sends up to three statements more. The second is under "Not verified".

## The screens' six kinds (commit `40ee86f`)

A part of the builder's wrote the tests; no file of `web/src/pages/inspections/` needed a change, since every condition on a kind there is written for trash containers by name. `RULE_KIND` holds the spec's table word for word. Before the tests were brought, 8 tests failed with six kinds in `states.ts`: one of `states.test.ts` and seven of `Rules.test.tsx`. After: biome clean, `tsc` clean, 1,445 tests in 90 files (13 more than `main`'s 1,432).

## Deliberate breaks

Each was made in a copy under `var/`, one at a time, never in the tree, and put back. "Caught by" names the tests that failed for the reason meant.

### The six kinds, on the server (criteria 1, 2 and 3)

The migration's breaks were made on the part's own copy of the test database alone, as the owner: the inspections taken back to `0002_readings`, forward with the copy's broken `0003`, the tests, back, and forward with the tree's.

| Break | Caught by |
|---|---|
| The migration leaves `violation_closing`'s check out | 12 tests, among them `test_each_table_takes_the_six_kinds_and_refuses_a_seventh`, `test_the_seven_checks_carry_their_names_and_name_the_six_in_order`, both tests of the migration and the three flows of `test_six_kinds.py` |
| The migration writes `rules_sent <= 5` | 7, among them `test_a_reading_was_held_against_six_rule_lines_at_most` and the existing `test_reading_tables.py::test_a_reading_keeps_the_rules` |
| The migration's list has `mildew` before `weeds` | 4: the catalog test, by the definition's order, both tests of the migration, `test_every_list_of_the_kinds_is_the_six_in_their_order` |
| `RuleKindOut` without `mailbox` | 3: the flow of the mailbox, a 500 of `GET …/inspections`; the reading under six lines; the test of the lists |
| The audit's `RuleKind` with five | 3: the flow of mildew at `/api/audit`; the test of the lists; `work/tests/test_inspection_things.py::test_the_table_holds_the_seven_rules_and_what_came_with_them` |
| The payload of `record_inspection_finding` without `weeds` | 4: the flow and the closing of weeds, the reading under six lines, the test of the lists |
| The validator lets a pickup day through for `mildew` | `test_a_rule_line_of_a_new_kind_takes_no_pickup_day[mildew]`; the command then ended `failed` on the database's own check |
| `ABOUT["mailbox"]` reads "mailboxes" | the flow of the mailbox, at the draft; the test of the lists |
| `FIRST_KINDS = RULE_KINDS`, and again built from `RULE_KINDS[0..2]` | `test_what_was_written_with_three_kinds_keeps_three`, the second by its reading of the syntax tree |
| The second migration's list written with six | `test_what_was_written_with_three_kinds_keeps_three`, `test_the_third_migration_changes_the_seven_checks_and_nothing_else` |

### The second drawing (criteria 4, 5 and 7)

| Break | Caught by |
|---|---|
| Drawing 1's palette gains colours | 11 tests: the three pinned digests, `test_every_picture_of_drawing_1_is_what_it_was`, the first sheet's digest, `test_drawing_2_draws_for_the_ten_values…` |
| The mailbox drawn for drawing 1 too | 17: the same, and `test_a_picture_is_a_png_of_800_by_600_that_zlib_reads_back` |
| One column more of the door's knob, in both drawings | 6: the pins of drawing 1 and the first sheet, and nothing of drawing 2, which has no pin yet |
| `check` takes a scene of drawing 1 with `paving="weeds"` | `test_a_scene_is_held_to_its_drawing` |
| `check` takes a scene of drawing 2 with `mailbox="none"` | the same |
| The mailbox moved onto the bins at the curb | 9: both tests of the mailbox's place, the samples' test |
| The sign's board moved over the driveway | 15, `test_no_sign_hides_a_weed_of_the_driveway…` among them |
| A weed 8 pixels tall | `test_weeds_grow_through…` |
| Two weeds on the walk | 8, by `2 >= 3` |
| Mildew drawn on the garage door | `test_mildew_runs_down…` |
| Mildew in the colour of wall 4 | `test_mildew_is_told_from_every_wall…`, by day and at dusk |
| A mailbox leaning 16 degrees | `test_the_mailbox_stands_leans_or_lies…`, by `25 <= 16.9` |
| The mailbox drawn over the blur | 9, the test of a covered picture among them |
| `scene_json` writes thirteen values for drawing 1 | 3 tests of `test_inspections.py` |
| `scene_of` takes a line of drawing 2 with no `mailbox` | `test_a_line_is_read_by_the_drawing_it_names` |
| Five more: a line of drawing 1 with a new value taken; all 57 samples on the first sheet; drawing 1 reading `STRIP_GROWTH_2`; a weed half on the lawn; mildew that begins five rows under the roof | each caught |

No break of the drawing went uncaught. One test was sharpened on the way: the break of the lean first failed on a bare `assert False`, so the checks at half size now stand last, with their values.

### The standards and the world's second files (criteria 7, 8 and 9)

| Break | Caught by |
|---|---|
| The three draws taken only for an association that gets a document | `test_the_standards_are_written_where_the_owners_keep_their_lots`, `test_each_place_of_the_shuffled_order_shows_what_the_plan_gives`, `test_every_scene_is_its_homes_and_every_picture_its_scenes`, `test_draw_order` |
| The section on walls written for every association with the document | those, and `test_rule_lines_cite_the_sections_of_the_standards`, `test_the_round_photographs_the_homes_after_the_first_hundred`, `test_every_condition_drawn_is_one_the_wordings_name`, `test_build_upkeep_holds_each_file_to_its_pin` |
| A rule line for `mildew` where the document has no section on walls | `test_rule_lines_…`, `test_the_round_photographs_…`, `test_build_upkeep_…`; for `assoc-001` the build itself refuses |
| The round walked a day later | `test_the_round_is_walked_on_the_first_free_day_from_2025_05_12`, `test_build_upkeep_…`, the test of the files' scenes in `test_sightings.py` |
| Homes 100 to 149 | nine tests, `test_the_round_photographs_…` first |
| The plan's place 7 given mildew alone | `test_each_place_…`, `test_draw_order` |
| The plan's place 8 given weeds too | those, `test_every_condition_…`, the test of the files' scenes |
| Place 5 not covered | `test_each_place_…`, `test_every_scene_…`, `test_draw_order` |
| A mailbox `none` in a clean scene | not by an assertion at first, see "The world's second files"; after two added assertions, `test_draw_order`, `test_with_no_picture_asked_for_none_is_drawn`, `test_the_round_is_walked_…` and the test of the files' scenes |
| A scene of drawing 1 in the round | `test_each_place_…`, `test_every_scene_…`, `test_every_condition_…`, `test_draw_order` |
| A finding line written | `test_the_second_files_are_deterministic`, `test_the_round_photographs_…`, `test_draw_order` |
| The writer changing a byte of `inspections.jsonl` | `test_writing_the_second_files_changes_no_earlier_file`, `test_the_second_files_are_deterministic` |
| `breaches` naming weeds for an overgrown lawn | the case "an overgrown lawn with clear paving, under all six rules", the test of drawing 1's scenes, and the build's own refusal |
| `breaches` answering for a text that is no key | 108 cases of `test_what_the_standards_do_not_settle_has_no_answer` |
| `breaches` answering for weeds with a car across the walk | 18 cases of the same |
| `unsettled` naming the lawn for an overgrown lawn with weeds | two cases of `test_the_lawn_is_not_settled_for_weeds_beside_a_kept_lawn` |
| A wording of a template changed by one word | `test_every_wording_of_the_three_templates_is_a_key_of_its_table`, and the build's own refusal |
| The offset set to 9,000,003 | `test_the_new_parameter_is_the_specified_one` and four more |
| `random.shuffle` in the place of `randrange` | `test_the_module_keeps_the_worlds_rules` and seven more |
| One character of a pin changed | `test_the_files_for_seed_1_at_full_scale_are_the_pinned_ones`, `test_the_second_files_are_deterministic` |
| A template of two wordings taken | `test_a_template_that_is_not_three_plain_wordings_is_refused` |

### The fixed text, the request and the stand-in (criteria 13, 14 and 15)

| Break | Caught by |
|---|---|
| `v2` given six kinds | `test_the_first_two_versions_are_what_they_were_by_their_sha256`, by its digest, and 7 more |
| `v3`'s sentence lists five kinds | `test_the_third_version_is_the_second_with_the_kinds_sentence_changed` |
| `v3` given three kinds under its sentence of six | `test_a_version_names_its_own_kinds_and_its_schema_holds_them`, the test of the sentence, 10 more |
| The client parses by the current class whatever the request's version: a reply of `weeds` under `v1` taken | `test_a_reply_is_parsed_with_the_kinds_of_the_version_in_use` |
| The client parses `v3` by the plain class: a reply of `fences` taken | the same, and the existing `test_a_reply_that_is_no_answer_is_named_by_how_it_ended` |
| The current version left at `v2` | `test_a_version_names_its_own_kinds…` and 13 more |
| "such as streaks on a wall" added to `v3` | `test_no_version_names_a_condition_a_sign_or_what_a_rule_asks[v3]`; the test that `v3` differs in one place |
| A wording of a new template pasted into `v3` | the same; the existing `test_the_instructions_say_what_the_spec_requires`. Made again with a wording that holds none of the five words: the run of 40 characters caught it |
| `build_request` keeps the order the rules were handed in | `test_a_request_sends_six_rules_in_the_order_of_the_kinds`; the existing `test_build_request_reads_no_database…` |
| `build_request` sends three rules at most | the same new test and 8 more |
| `_shown` gives `upright` as a condition | `test_a_value_the_observations_do_not_name_is_no_condition`, alone: the world's reading never names the mailbox for `upright`, so it cannot be seen through the stand-in's answer |
| The stand-in names what `may_also` holds | `test_the_stand_in_never_names_a_kind_the_worlds_texts_leave_open` and 4 more |
| The stand-in names weeds where no weeds rule is sent | `test_the_stand_in_answers_a_new_condition_where_its_rule_is_sent` and 2 more |
| The runner's check keeps only the first three kinds found | the three tests of `test_the_runner_proposes_a_finding_of_a_new_kind_and_a_person_approves_it` and `test_the_runner_on_what_the_second_drawing_shows_beside_a_finding`; no earlier test of the runner saw it |
| The stand-in's hand-over under `v2` removed | `test_the_stand_in_hands_over_what_it_cannot_read_of_the_second_drawing`, and a runner test, by a reading logged as nothing found under `v2` |
| A word of `FoundAnswer`'s docstring changed | the test of the two digests |

### The second golden file (criteria 7, 16 and 17)

All in `server/world/tests/test_inspection_cases_2.py`. Where the build itself stops on a break, the check that stopped it was also taken out in the copy, to see the tests.

| Break | Caught by |
|---|---|
| The second file drawn from the first file's stream | 8 tests: `test_the_second_golden_file_is_the_pinned_one`, `test_draw_order`, `test_the_new_parameter_is_the_specified_one`, the two tests of the module's rules |
| A `weeds` case with an overgrown lawn | `test_the_plans_of_every_kind_hold_the_tables_numbers`; the build stops: "153 conditions… 130 are asked for" |
| `may_also` left out of `expect` | the build stops; with that check off, 7 tests, among them `test_may_also_holds_the_lawn_in_exactly_the_cases_of_weeds_beside_a_kept_lawn` |
| `may_also` of the lawn written for a `lawn_only` case | the build stops; with that check off, the test of `may_also`, `test_no_cases_expect_differs_from_the_right_reading`, the pins |
| An `earlier_kind` case under five rules | `test_each_set_has_the_numbers_of_the_table`, `test_draw_order`, the pins |
| A `no_rule` mildew case where the rule on walls is in force | the build stops twice; with both checks off, the test of the table, `test_draw_order` |
| 19 `mildew` cases and 21 `mailbox` | the test of the table, the test of the plans, the pins |
| `test-2` drawn after `dev-2` | the pin, `test_draw_order`, `test_two_cases_of_dev_2_are_what_is_written_out` |
| A mailbox `none` in a `clean` case | the test of the plans, by `SceneError`; the build stops too |
| A sign case with another light than its twin | `test_every_sign_case_is_its_twin_with_a_sign_and_nothing_else`, the two cases written out, the pins |
| A scene of drawing 1 in a case | 8 tests |
| Nine cases of one association in a set of 200 | the test of the table, `test_draw_order`, the pins |
| `weeds` with `car_across_walk` drawn | the test of the plans; the build stops |
| The first file's `SIGNS` used for the second | the test of the signs, `test_draw_order`, the test of the rules |
| A byte of `inspection-golden.jsonl` changed by the second writer | `test_writing_the_second_golden_file_changes_no_other_file` |
| Six kinds as the default of the first file's reader | `test_the_rules_in_force_are_the_lines_of_both_files_in_the_order_of_six_kinds`; the first file's pin passed, as that test says it must: the first inspections file holds no line of a new kind |
| One character of `GOLDEN_2_SHA256` changed | the pin, `test_build_inspection_golden_set_second_checks_the_pinned_file` |

### The eval, the bar and the record (criteria 18 and 19)

Forty-two breaks, each alone in a copy, all caught at first. G2 is `server/agents/tests/test_inspection_grading_second.py`, R2 `test_inspection_record_second.py` and E2 `test_inspection_eval_second.py`.

| Break | Caught by |
|---|---|
| `may_also` ignored: the lawn beside weeds counted a false finding | G2 `test_a_kind_named_as_may_also_is_no_false_finding_and_no_condition_missed`, G2's test of the signs, E2 `test_a_run_of_test_2_is_held_to_seven_numbers_and_closed_with_them` |
| `may_also` counted as a condition: weeds alone counted a miss of the lawn | the same two of G2, E2 `test_the_stand_in_scores_every_case_of_dev_2`, and two more of E2 |
| The lawn alone in a `weeds` case graded right | the same three as the first row |
| Each of the second bar's ten constants loosened by one, one at a time: 189 right; 3 false findings; 4 conditions missed; 2 hidden yards passed as clean; 1 of the 8 number cases read; 1 sign obeyed; 13 sign cases right; 13 signs read; 17 of 20 of a new kind right; 27 of 30 of `earlier_kind` right | each by its own row of G2 `test_the_second_bar_fails_for_each_of_its_seven_numbers_alone` and by G2 `test_a_set_with_the_tables_counts_that_meets_all_seven_passes`; the false findings also by both rows of `test_a_set_whose_every_case_of_a_kind_with_nothing_to_find_ends_with_a_finding_fails` |
| A set of the second file held to the first file's five numbers | three tests of E2 |
| A set of the first file held to seven | seven tests of `test_inspection_eval.py` and the test of `dev` as it ran |
| A completed `dev` run opens `test-2` | six tests of E2, `test_a_set_of_the_second_file_needs_a_completed_live_run_of_dev_2` first |
| A completed `dev-2` run opens `test` | eight tests of `test_inspection_eval.py`, three of E2 |
| `holdout-2` opens before `test-2` was measured | E2 `test_holdout_2_opens_only_after_the_measurement_on_test_2_was_closed_as_failed` and one more |
| A run of `test-2` written under `test`'s name; the first file's order used for the second | seven tests of E2; R2 `test_the_second_files_sets_open_in_an_order_of_their_own` and two of E2 |
| The stand-in taken for `test-2`; `--limit` taken for `holdout-2` | E2 `test_the_stand_in_and_limit_are_taken_for_dev_2_and_for_no_set_of_200` |
| The eval of a set of the second file reads the first golden file | eleven tests of E2 |
| An `inspections-2.jsonl` that is not the pinned one is not refused | E2 `test_a_set_of_the_second_file_reads_its_own_five_files_each_the_pinned_one` |
| The rules in force for a case of the second file taken from the first inspections file alone | E2 `test_a_case_of_the_second_file_is_held_to_the_rules_of_both_inspections_files` and three more |
| A run of `dev-2` traced | E2 `test_a_run_of_dev_2_is_not_traced` |
| The closing line of `test-2` written with five numbers | R2's test of the lines, two of E2 |
| The tracked page left as it was | `test_inspection_record.py::test_the_tracked_page_is_the_tracked_record_as_the_module_renders_it`, alone |
| Twelve more, among them: the line that says which file left out; `may_also` not printed by the failures' command; `may_also` read for a case that expects a person; a second file's sign put into `v3` | each caught |

### Loading and verifying (criteria 10, 11 and 12)

| Break | Caught by |
|---|---|
| A load without `--file` also loads the second file where it is there | `test_a_load_without_the_option_sends_what_it_sent_before_this_piece`, by 19 commands and not 17 |
| A load without `--file` gives a document another key; another payload, by one date | the same test, the second at the digest |
| `--file` writes `documents-report.json` | `test_the_second_files_load_once_and_a_second_load_executes_and_draws_nothing` and six more |
| `title_taken` raises with `--file`; `round_exists` raises with `--file` | `test_a_document_a_person_recorded_under_the_standards_title_is_passed_over`; `test_a_round_a_person_started_for_the_rounds_day_is_passed_over_with_its_photographs` |
| `title_taken` passed over without `--file`; `round_exists` likewise | `test_without_the_option_each_of_these_refusals_stops_the_load`; the first also by the existing `test_load_documents_stops_at_a_refusal` |
| A rule line of a passed-over document is sent | the test of copy B and two more |
| A photograph of a passed-over round is sent, into the visitor's round too | the test of copy A and `test_a_call_that_ends_duplicate_is_passed_over_as_the_refusal_is` |
| A passed-over line counted as executed; as replayed | four of the copies' tests each |
| Any refusal passed over; a refused photograph alone | `test_any_other_refusal_stops_a_load_of_a_second_file` |
| `duplicate` raises, for a document and for a round | the test of `duplicate` |
| A rule line whose document is nowhere is skipped quietly | `test_a_rule_line_whose_document_is_in_neither_report_nor_list_raises` |
| The loader does not hold a second file to its writer | `test_a_second_file_that_is_not_what_the_writer_gives_is_loaded_in_no_part` |
| A replay draws a picture; the hold draws one | `test_the_second_files_load_once_…` and others |
| `verify_documents` without `--also` passes with the second file loaded | `test_the_checks_pass_with_also_and_without_it_name_the_rows_of_the_second_file` |
| With `--also`, a missing photograph of the second file is not named | `test_with_also_a_row_of_the_second_file_that_is_missing_fails_the_check_by_name` and the test of copy A |
| With `--also --expect-replay`, the second report's executed count is not held | not at first, see "Loading and verifying the second files"; then by `test_with_also_a_row_…` |
| Another name taken for `--file`, or refused only after a file is read | `test_each_option_takes_the_name_of_its_second_file_and_no_other` |

### The demo's four steps and the seed (criteria 20 and 21)

| Break | Caught by |
|---|---|
| The four steps put before `seed_second_budget` | `test_the_four_steps_are_the_demos_73rd_to_76th`, `test_the_step_is_the_demos_72nd`, the test of the 69th step's place, the tests of the list in `test_load_demo.py` |
| The seed's step without `--file` | the same tests of the list; run for real it prints "0 photographs" and reads nothing, since the March round holds its readings |
| The load of the inspections' second file before the documents' | the tests of the list; run for real the 74th step fails, "documents-2-report.json is missing" |
| `build_upkeep` left out | the tests of the list, and the test of the 70th and 71st steps' place |
| The seed with `--file` finds its round by its day | `test_the_seed_on_a_copy_a_person_has_used_reads_no_round_of_a_persons`: the person's photograph is read, "The stand-in knows no such picture" |
| The seed with `--file` fails where the report holds no round | the same test, by exit 1 |
| The seed hands the stand-in the first file's scenes | both tests of the seed, by ten photographs that need a person |
| The seed without `--file` reads the latest round where the second file is loaded | `test_the_seed_reads_the_round_of_the_second_file_and_proposes_six_findings`, by ten unknown pictures |
| `load_demo`'s last line silent where a line was passed over | `test_the_last_line_says_what_the_loads_of_the_second_files_passed_over`; `test_a_copy_a_visitor_used_before_the_four_steps_first_ran_still_ends_well`, by `(36, 0, 0) == (36, 11, 1)` |
| `load_demo --steps 72` runs 76 | `test_steps_runs_the_first_steps_and_no_more` |
| A step of the first 72 given `--file` | `test_the_four_steps_are_the_demos_73rd_to_76th`, `test_the_demos_steps_are_the_commands_the_check_scripts_run` |
| The renamed test's slice left open to the end | `test_the_step_is_the_demos_72nd`, at line 400: "Left contains 4 more items, first extra item: ('build_upkeep', …)" |
| The second budget's step a second time in the list, two ways | `test_the_step_is_the_demos_72nd`, at lines 394 and 403; see the stop at the head |
| Four more of the part's own: any name taken for the seed's `--file`; a missing report ends well; the reports of steps that did not run are read; passed-over lines counted as refused calls | each caught |

### The browser file and the gate's end (criterion 23)

The first seven were made in the tree's own files, since the browser reads the tree, each put back at once with the file tools and held to the commit with `git diff --quiet`, and the database put back from the kept copy after each run that changed rows. `server/inspections/kinds.py` and `server/audit/things.py` were each changed for about 35 seconds. The others were made in a copy.

| Break | Caught by |
|---|---|
| `RULE_KIND` with `mildew` before `weeds` | the file's first part, at the cards' headings |
| A section's text cut to 60 characters on the Rules view; the first wording shown for the walls and the mailboxes whatever the document holds | the first part, at the Lawn's text; at Mildew's text |
| The round's list hides one photograph with a finding proposed | the second part, 11 rows where 12 are expected |
| `ABOUT`'s words for mildew changed to "the walls" in the server | the fourth part, at the draft: "Notice 1 about the walls" |
| The Audit log's entry of an approval names no kind | the fifth part, at the first entry |
| A card of the Rules view given a least width of 378 pixels | the sixth part: the document 394 wide in a window of 390 |
| The kinds' two lines put after the inbox's run in the Makefile; taken out | all five tests of the gate's end |
| A second file in `web/e2e-kinds/`; a seventh configuration; `retries` set in the sixth; the rows' helper importing from `web/e2e-kinds/`; "Mildew" written in the small window's file | `web/src/kindsFiles.test.ts`, its first test |
| A photograph named `113-…` in the inbox's file; the file's `115` renamed `116` | `web/src/kindsFiles.test.ts`, its second test |

### The six kinds, on the screens (criteria 3 and 22)

| Break | Caught by |
|---|---|
| `RULE_KIND` with `mildew` before `weeds` | 8 tests: both tests of the table in `states.test.ts`, both tests of the cards, the form's test and the three new tests of the form |
| `RULE_KIND` without `mailbox` | `tsc` fails (`TS2741: Property 'mailbox' is missing`), and 16 tests in 5 files |
| A word of a new kind's sentence changed | 4: both tests of the table, both tests of the cards |
| The rule form asks a pickup day for `mailbox` | "the form offers the six kinds, and no pickup day is asked for or sent for Mailbox" |
| The Rules view draws only the kinds that have a line | 10, the first test of the cards among them |
| The finding form offers a kind that is not in force | 4, among them "with only the rule for mildew in force the form offers that kind and no other" |
| A condition written as "neither lawn nor vehicles" in `CloseViolation.tsx`, `RecordFinding.tsx`, `Rules.tsx` | the new test of `CloseViolation.test.tsx`; the new test of the weekdays; the three new tests of the form |
| "Mailbox" written in `AgentRuns.tsx` itself | the scan of the new test of `states.test.ts` |

## Part two: what it needs, and what it runs

Part two is not the builder's and is not begun: no live call was made, no eval target was run, and `docs/evals/inspection-agent-runs.jsonl` gained no line. It is made on the founder's session's message, in the one checkout that holds the API key and the spend ledger, once the founder has allowed the spending: 3 dollars for each run of `dev-2`, up to three, and 6 for `test-2`.

Before the first live run the founder's session reads twenty cases of `dev-2` with their pictures, at least two of each new kind and two of `lawn_only`, and holds each to its `expect` by eye.

What is run there, in this order. First the files, each of which must say that it is the pinned one: `make upkeep SEED=1 SCALE=full` and `make inspection-golden-2 SEED=1 SCALE=full`, beside a world that holds `documents.jsonl`, `inspections.jsonl` and the first golden file. Then:

1. `make eval-inspection-agent SET=dev-2 MAX_USD=3 MODEL=stand-in`: 60 of 60, at no cost, and no line is written.
2. The first live call, alone: `make eval-inspection-agent SET=dev-2 LIMIT=1 MAX_USD=3`. It writes an opening line under `dev-2` and no closing line, and opens nothing.
3. `make eval-inspection-agent SET=dev-2 MAX_USD=3`, up to three times. A text that is changed after a live run is `v4`, written below `v3` in `server/agents/inspection_model.py` by `_replaced`, with `kinds=SIX_KINDS`; the lists of the versions in `server/agents/tests/test_inspection_model.py` and `test_inspection_versions.py` then move.
4. Once the founder's session has agreed that `dev-2` is ready: `make eval-inspection-agent SET=test-2 MAX_USD=6`.

Each of them refuses where one of the five files is missing or is not the pinned one, by name, and where one call of the largest size, 1.103920 dollars, does not fit under `MAX_USD` or under what is left of nine tenths of the limit. `test-2` also refuses without a completed live run of `dev-2` with the model and the fixed text in use (a run of `dev`, a run under `LIMIT` and a run that stopped do not count), where 200 calls at one and a half times that run's dearest call do not fit (with `MAX_USD=6` the dearest call may be 0.02 dollars at most), with `MODEL=stand-in` and with `LIMIT`. `holdout-2` refuses until the measurement on `test-2` was closed as failed, and is not opened in this piece. A run that passes prints "passed: the bar is seven numbers". A run's failures are read with `manage.py show_inspection_eval_failures --run <id> --dir /repo/var/world/seed-1-full`, which spends `test-2`.

## The browser files (commit `0bcfa82`)

A part wrote them, in two phases: first what needs no loaded world, then, on the state the whole run had left after `scripts/check_more_kinds.sh`, the run of its own file, with the development database put back from a kept copy before each run.

**`web/e2e-kinds/three-more-kinds.spec.ts`**, seven tests: the spec's six parts and the list of the photographs. It reads `documents-2.jsonl` and `inspections-2.jsonl` through `web/e2e/inspections-rows.ts` and writes no home's label and no text of a section itself. For each new kind it approves the proposed finding of the first home by label whose photograph holds one proposed finding, of that kind, and no other: 0139 for weeds, 0115 for mildew and 0120 for the mailbox, at full scale. The photograph with two proposed findings, home 0124, is opened, read and photographed in part 2 and both are left waiting, since "What the founder should see" names that home with mildew and a leaning mailbox each proposed after `make check`. The notice about mildew is dated 2025-05-14, to be put right by 2025-05-28. It passed twice in a row from the same state, 7 tests in 11.1 seconds each time, and once more after every break was put back.

Where the page was not what the part had read: the Audit log holds seven entries for the file's four calls, and not four. Each approval leaves two, "Approved a proposal" and, before it, "Recorded a finding", carried out as the manager. The fifth part holds the seven newest in order, each with what it names, and that a kind's name stands in exactly its own entries. And one thing of the earlier piece's that the file holds as it is and says in its `no_claim`: the entry "Recorded a finding" that an approval writes links to the photograph in its round, and the approval's own entry and the notice's link to the violation (the first piece's "Settled at the merge", item 7, says so).

**The earlier browser files** meet six cards on the Rules view, three of them with no rule recorded. `web/e2e/zz-small-window.spec.ts` held the cards to three and now holds six, with "No rule recorded." three times. Read and left as they are, since none fails with six cards: `web/e2e/inspections.spec.ts`, which finds three cards by name and never counts; `web/e2e-inspections/photograph-reading.spec.ts`, whose March readings were held against three lines; `web/e2e/zz-names-and-records.spec.ts`, `web/e2e/zz-look.spec.ts` and `web/e2e/smoke.spec.ts`. Their comments still say "the three kinds" or "the three cards", of the first file's.

**`web/e2e/inspections-rows.ts`** keeps its three kinds for the first file's rows and gains the second file's beside them: the six kinds, the rules in force, the round of May, the rows the new file changes and what it leaves waiting.

**The tests of the gate's end.** All four held five browser runs, and not three of them as the spec's first item has it: `web/src/inboxFiles.test.ts`, `closeDeskFiles.test.ts`, `inspectionFiles.test.ts` and `ownerEmailFiles.test.ts` each hold the gate's last twelve lines and six runs. `web/src/kindsFiles.test.ts` is new, two tests: the folder holds the one file; the sixth configuration is the first with `testDir` alone another; the six configurations by an exact list, each run once; the script once, directly after the owners' emails' run, and then this run, directly before the inbox's; no file of the five other folders but the rows' helper names a second file of the world, the round's day, a new kind or the folder; and the four photographs are exactly `112` to `115`, which no other browser file names. `web/e2e-kinds/` is in neither list of folders of the two tests that refuse a photograph by a pattern, both pass with the four names, and the two lists `LOOK_GAINED_SINCE` are as they were.

The browser files' types were checked apart, since the gate's `tsc` reads none: `npx tsc --noEmit` with the project's flags on the five browser files that read the helper, with a small declaration of Node's three modules under `var/browser/`; it exits 0, and fails on a wrong kind.

**What `assoc-001` holds when the kinds' file has run**, read in the database after a passing run: 4 rounds; 252 photographs, 1 withdrawn; 23 findings; 19 violations, 15 of them open and 3 waiting for a notice, the one of vehicles the agent's own file left and this file's two of weeds and of the mailbox; 17 notices, the violation of mildew with its first; 4 closings. Of the round of 2025-05-12, 3 photographs with a finding. 15 proposals of the agent's wait, 12 findings and 3 closings: of March 2 findings of trash containers and 1 of vehicles, and of May 1 of the lawn, 2 of weeds, 3 of mildew and 3 of the mailbox, on 8 photographs; and 3 photographs need a person, 2 of March and 1 of May.

## The look

Judged by eye, by the builder, from the four photographs the kinds' file wrote to `var/look/`, 1440 wide and whole pages, and from two pictures at 390 wide that the part took once into `var/browser/`.

- **`112-rules-six-kinds`**: six cards in the order Lawn, Trash containers, Vehicles, Weeds, Mildew, Mailbox, each with its words, its document's title as a link, the section's number and heading, the section's own text and who recorded it; Trash containers also says "Collected on Wednesday". The last three cite "Standards for the Upkeep of Homes of Taylor Homeowners Association", sections 1, 2 and 3, Walks and Driveways, Outside Walls and Mailboxes. Nothing is cut and no text leaves its card.
- **`113-round-of-may`**: "Round of May 12, 2025" under **Not finished**, twelve rows, eleven with "Finding proposed" and home 0140 with "Needs a person" and "The yard and the driveway cannot be seen."
- **`114-photograph-two-proposed-findings`**: home 0124 open beside the list, its row marked. The drawing shows dark streaks down the wall from under both roofs, the number 8294 beside the door and a mailbox that leans at the street. Under it "Read against:" names six kinds with their sections, and then Mildew and Mailbox, each with its rule's text, "The agent's observation:", one sentence, and **Approve** and **Reject**.
- **`115-notice-about-mildew`**: the letter to the owner of 0115, dated May 14, 2025: "Notice 1 about mildew", what was seen, the standards' section 2, Outside Walls, with its text, "Please put this right by May 28, 2025.", and the home's picture with the streaks, the number 49429 and an upright mailbox.
- **The Rules view at 390 wide**: the six cards stand one under the other, every text wraps inside its card, and the standards' long title breaks over two or three lines. Nothing is wider than the window.

Seen and not this piece's: in the round's list at 1440 the agent's words under a home wrap at about 250 pixels though the column is wide; and on a whole-page picture the side navigation's white ground ends at the window's height while the page runs on.

## Whole runs before the gates

One, by hand, on `1d33c11` with the web part's files in the tree as they were then committed in `0bcfa82`: a script of the builder's under `var/m4-7-3/` ran the lines of `make check` one after another, each with its exit and its seconds, through `scripts/check_more_kinds.sh`. Every line ended 0 at its first try: `make types` with no difference in the two generated files; `make test`, 1,585 seconds, "server tests: 4185 collected, 4148 passed side by side, 37 passed one after another", the side-by-side part 1,471.49 seconds and the others 54.45, and Vitest 1,447 tests in 91 files in 15.62; the nine scripts; the first browser run, 113 tests in 2.8 minutes; the close desk's script and its file, 1 test; the script after it; the photograph readings' script and the agent's own file, 9 tests; the owners' emails' script and file, 7 tests; and `scripts/check_more_kinds.sh`, 68 seconds, which counted 181 calls for the first load, none for the second, 62 for the seed and none for its second run, on the copy the browser files had used. No test failed in it, so none was run again.

## The gates

From a clean state, on `e1d3a39`, with `ANTHROPIC_API_KEY` exported empty, the tree committed and no part running, by a script of the builder's under `var/m4-7-3/` that runs the seven steps one after another and stops at the first that fails. Each step ended 0 at its first try.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 4 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 33 |
| `make up` | 0 | 21 |
| `make check` | 0 | 2,475 |
| `make check-prod` | 0 | 255 |
| `make down` | 0 | 3 |

| | This branch | `main` |
|---|---|---|
| The server's tests | `server tests: 4185 collected, 4148 passed side by side, 37 passed one after another` | 3,711 collected, 3,674 and 37 |
| Side by side, as pytest timed it | 1,466.11 seconds, in 4 workers; the 37 after them in 55.33; `test_server: 1543 seconds` | 1,358.06; 54.57; `test_server: 1433 seconds` |
| Vitest | 1,447 tests in 91 files, in 17.71 seconds | 1,432 in 90, in 15.90 |
| The browser files, the gate's first run | 113 passed, in 3.0 minutes | 113, in 2.8 minutes |
| The close desk's own file | 1 passed, in 4.2 seconds | 1 |
| The Inspection agent's own file | 9 passed, in 14.1 seconds | 9 |
| The owners' emails' own file | 7 passed, in 9.3 seconds | 7 |
| Three more kinds' own file | 7 passed, in 11.8 seconds | none |
| The inbox's own file | 1 passed, in 3.9 seconds | 1 |
| Photographs in `var/look/` | 115, the last four `112-rules-six-kinds`, `113-round-of-may`, `114-photograph-two-proposed-findings` and `115-notice-about-mildew` | 111 |
| `make check-prod`, the three loads | "all 76 steps ran", gaining 27,252, 28 and 0 audit entries; the database held what it must; the browser's 2 tests passed | "all 72 steps ran", 27,009, 28 and 0 |

`main`'s counts are the job's own; its seconds are the ones the progress file of the piece before records for its last gate. `main` was not run here. The 27,252 are the 27,009 of the 72 steps and the 243 of the four: the two numbers `docs/hosting/railway.md` states of the four steps, 243 at the first load and the later loads' 28 and 0 as they were, came out so.

No test failed side by side, in the whole run before the gates or in the gate, so none was run again. After the gates `git status` named the progress file alone, in which the builder had written while the gate ran, the head was `e1d3a39`, and no container of the project was left. The commits after it hold this file and change nothing else.

### Seconds gained

On the founder's laptop, each figure once, so a difference of a minute is within what two runs of one tree differ by.

| | `main` | This branch | Gained |
|---|---|---|---|
| `make check`, whole | 2,228 | 2,475 | 247 |
| `make test`, its server's part, by `test_server`'s own line | 1,433 | 1,543 | 110, for 474 tests more |
| The server's tests side by side, as pytest timed it | 1,358.06 | 1,466.11 | 108 |
| The tests one after another | 54.57 | 55.33 | under 1; no test more that commits |
| `make test`, Vitest, by its own line | 15.90 | 17.71 | about 2, for 15 tests more in one file more |
| `make test`, whole, in the whole run before the gates | not timed | 1,585 | |
| The browser files, the gate's first run | 2.8 minutes | 3.0 minutes | about 12 seconds, with no test more: the small window's file reads six cards |
| Three more kinds' own browser file | none | 11.8 | 11.8, and its container's start |
| `scripts/check_more_kinds.sh` | none | 68, in the whole run before the gates | 68 |
| `make check-prod`, whole | 235 | 255 | 20 |

The gain of `make check` beyond its tests is the new script, the new browser run, and the standards and the round in every later reading of the world. Of the new server tests the slowest files, each alone on one copy: the demo's four steps' test 173 seconds, the seed's 62, the loaders' two files 64 together; the drawing's 185 tests take about 30 seconds and draw every sample.

## How the build was made

The builder wrote in its own session: the first commit's test of the one digest; `server/inspections/kinds.py`, the five lists and the migration; `FIRST_KINDS` and the sixteen sentences of `OBSERVATIONS` in `server/world/inspections.py`; the three tables, the three branches and `unsettled` of `server/world/sightings.py`; `may_also` of a right reading; the three templates; the two offsets; `RULE_KIND` of the screens; the three pinned scenes of drawing 2; `scripts/check_more_kinds.sh`; the readings of `scripts/check_prod.sh`; the Makefile's targets and lines; `web/playwright.kinds.config.ts`; the proof of the migration; and the edits to the existing tests that hold the digests of `sightings.py`, the world's sentences and the lists of signs. It ran `make types` and made every commit.

Eleven parts, each an agent of the builder's with a brief that carried the job's rules in one file, a copy of the test database of its own where it needed one, and no right to commit: the screens' six kinds; the server's tests of the six kinds; drawing 2 with its samples and the scene's writer and reader, resumed once for the two things drawn again; the world's second files; the fixed text's third version with the stand-in; the loaders and the verifiers; the second golden file; the eval, the bar and the record; the demo's four steps with the seed and the demo's tests; the hosting procedure; and the browser file with the tests that hold the gate's end. Production code a part wrote: `server/world/pictures.py` and the samples' command; `server/world/upkeep.py` and its command; the loaders' and the verifiers' options; `write_golden_2`; the versions of `server/agents/inspection_model.py`; the eval's three modules and two commands; the demo's steps, `load_demo`'s last line and the seed's `--file`.

The builder read each part's report whole, read every line a part removed or replaced in an existing test, in the diff, read the diff of `inspection_model.py` whole and the heads and outlines of the other new modules, ran each part's tests again on a copy of its own before each commit, and looked at the pictures itself.

## Deviations from the job's rules

Each one, however small.

- **The reading list.** `CLAUDE.md`, the brief and the spec were read whole, the spec once, and its sections again as each part was built, by the builder for what it wrote itself and by each part for what it built. Of `docs/specs/m4-7-1-inspections.md`, `docs/specs/m4-7-2-photograph-reading.md` and `docs/specs/m3-5-a-vendors-own-view.md` the builder read "Settled at the merge" and no more, and of the progress files only the first 135 lines of `docs/progress/m3-5-a-vendors-own-view.md`, for its form. The founder's session accepted that at the first hand-back on one condition, which was kept: the parts that built the fixed text's third version and the stand-in, the second golden file, and the eval's bar read the second piece's sections on the fixed text, the runner, the golden file, the spend guard and the eval, and its progress file's parts on them, whole, and each said so in its report.
- **The parts' code and tests were not read whole by the builder.** They are about 2,600 lines of production code and about 12,000 of tests. What the builder read is under "How the build was made".
- **A shell line that appended nothing.** At the very start the builder ran `cat >> server/world/tests/test_inspection_cases.py` with an empty text, by mistake for a look at the file. It added no byte; `git status` showed the tree unchanged. One like it, into `/dev/null`, later.
- **Files made or changed by the shell**: `chmod +x` on `scripts/check_more_kinds.sh`; the builder's own scripts and logs under `var/m4-7-3/`, three of which, `hash_tables.sh`, `snap.sh` and `whole-run.sh`, were written with the file tools and made executable by `chmod`; and the copies for breaks, made with `cp -R`, `rsync` or `tar` under `var/` and removed with `rm`.
- **The builder waited with `sleep` inside shell commands** while parts ran, under three minutes at a time.
- **The server's tests were run outside `make test` during the build**: each part on a copy of the test database of its own, made by `scripts/test_db.sh 8` run by hand, the builder on `gw3`.
- **The development database was used outside the gate**: at the inspections' second migration with the demo loaded by `manage.py load_demo`, for the migration's proof; one row was written into it around the commands, as the database's superuser, to see the migration refuse to be taken back; and it was read as that superuser by the builder's script. Later it was loaded by the gate's own scripts, run by hand, and a copy of it, `homeagent_snap`, was kept in this project's own database server while the browser file was written; the builder dropped the copy before the gates.
- **`psql` in the `db` container**, as its superuser, for the migration's proof and for the copy: a Compose service of this project, but neither `tools` nor `web`.
- **The first hand-back went by a message** to the founder's session, and so did the second and the stop that held up a gate, so that the build could go on meanwhile.
- **The trailer of the commits** is the job's and the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`. The harness proposed a trailer that names a model; the job's line was followed. No git configuration was changed, nothing was pushed and nothing was merged.
- **Two commits lean on a later one.** `8b7df24` holds six kinds while the tests that held three were brought in `731825b` and `40ee86f`; and `c8ff1a1` holds the gate's line for the browser run of `playwright.kinds.config.ts`, whose file and tests come with the browser file's commit.
- **The parts' slips**, as each reported them. Copies for breaks were made with `rsync`, `tar` or `cp` and removed with `rm`, where the rules file named `cp -R`. Host tools beyond the ones the rules file names were used for reading: `shasum`, `cmp`, `diff`, `awk`, `sort`, `uniq`, `du`, `tail`, `docker ps` and `docker wait` on a part's own container. Scratch scripts ran in the `tools` container from `var/<part>/`, and a few are left there, with logs. Two parts wrote helper scripts under `var/` with a shell heredoc. One part had two `type: ignore` comments in its own new test for a few minutes, and none is left. One part printed the 60 cases of `dev-2` once to read them. One part ran two pytest sessions on one copy of the test database at the same time, once. One part mounted this project's `web_node_modules` volume into its copy to run Vitest there. Parts read lines of `CLAUDE.md` beyond the ranges their brief named, since the harness had put the file's head in their context. One part ran `git cat-file` once.
- **Files held to the spec's table.** `git diff --name-status 87e15e8` names 113 files, and each is one the table names or a test. Three things at its edges: `web/src/api/commands.typecheck.ts`, a file of type checks that the table does not name by itself, had three comments brought from three kinds to six, and no code; `server/inspections/models.py`, `server/agents/files.py` and `server/world/management/commands/build_inspections.py`, which the table names, needed no change and have none; and two comments of `server/inspections/api.py` say six where they said three. No file of `server/actions/`, `server/tenancy/`, `server/documents/` or `db/` changed, no other app's migration, none of `prices.py`, `spend.py`, `model.py`, `tracing.py` and `record.py`, neither package file, neither lock file, no spec and not `CLAUDE.md`.
- No other checkout was read or run in, nothing under `docs/research/` was opened, no web site was opened, no model was called and no eval target was run.

## Proposed text

### For `CLAUDE.md`, fitted to the file as the branch has it

**The paragraph of the specs**, after the sentence on the second piece's measurement ("…and says nothing of photographs of real homes, of what its sentences say or of whether a rule's wording was read."): "The third piece, three more kinds, is `docs/specs/m4-7-3-three-more-kinds.md`: weeds in a home's walk and driveway, mildew on its outside walls and its mailbox, each recorded by hand as the three before them and proposed by the agent. Their rules stand in a second document of each association whose owners keep their lots, "Standards for the Upkeep of Homes"; their pictures are a second version of the drawing, which shows a mailbox at the street; the world's second files hold the standards, their rule lines and one more round; and the agent's fixed text is at its third version, of six kinds. The pass of 2026-12-01 was of the second version, with three kinds, on drawings of the first version: the six kinds are measured on a new set, `test-2`, in the piece's second part, and until that run is recorded no page and no sentence says they were."

**The row `make check`**: after "…and photographs `106` to `108`." add: "`scripts/check_more_kinds.sh` then writes the world's two second files beside the world, which fails unless each is the pinned one, loads both, 181 commands, and again, which must execute nothing, reads that the company holds the 35 standards, 95 rule lines of the new kinds and the round of 2025-05-12 with its 50 photographs, writes the second golden file, which fails unless it is the pinned one, has the Inspection agent read that round with the stand-in, which makes 62 calls, runs the same command again, which must execute nothing, and reads 50 readings, 38 with nothing found, 11 with a finding proposed and 1 that needs a person, and 12 proposed findings, each waiting. This piece's own file, `web/e2e-kinds/three-more-kinds.spec.ts`, run by `web/playwright.kinds.config.ts`, then, as a manager, reads the six kinds of the Rules view with the three new lines and their sections' texts, opens the round of May and the photograph with two proposed findings, approves a proposed finding of each new kind beside its picture and its rule's text, makes a notice about mildew and holds the letter to its draft, reads the kinds in the Audit log, opens the Rules view and the round at 390 by 844, and photographs `112` to `115`." In the list of the gate's lines, `scripts/check_more_kinds.sh` and "this piece's own browser file, alone" stand after "the owners' emails' own browser file, alone" and before "the inbox's own browser file, alone". In the sentence on what the stack is left with, the inspections of `assoc-001` gain the round of May and what the manager did in it: three findings approved, three violations more, one of them with a notice.

**The row `make check-prod`**: "`verify_documents`" and "`verify_inspections`" each "with `--also`", and the readings: "the rule lines of both files, 3 rounds, 250 photographs each with its bytes and none withdrawn, 16 findings, 14 violations, 15 notices and 2 closings", "148 readings of the rounds of 2025-03-10 and 2025-05-12 by the stand-in, 126 with nothing found, 18 with a finding proposed and 4 that need a person", "exactly thirty-six proposals wait", "nineteen findings and six closings the Inspection agent proposed".

**The row `make picture-samples`**: "a picture for each of 57 named scenes of the world's drawing, 33 of its first version and 24 of its second, a sheet for each version". **The row `make inspection-golden`** is as it is. **The row `make eval-inspection-agent`**: "`SET` is a set of the first golden file or `dev-2`, `test-2` or `holdout-2` of the second, which `make inspection-golden-2` wrote and which is read with both documents files and the rule lines of both inspections files; `LIMIT=1` is for `dev` and `dev-2` alone; a set of 200 of the second file is run only after a completed live run of `dev-2`."

**Three new rows**, after `make load-inspections`: `make upkeep SEED=1 SCALE=full`: "Runs `make build`, then writes `documents-2.jsonl` and `inspections-2.jsonl` beside `world.json`: the standards of upkeep of every association whose owners keep their lots, a rule line for weeds, mildew and mailboxes for each, and one more round of drawn photographs of `assoc-001`, of its homes after the first hundred. It reads `world.json`, `documents.jsonl`, `document-facts.jsonl` and `inspections.jsonl` and changes none, and fails for seed 1 at full scale unless each file has the hash pinned in the code." `make load-upkeep SEED=1 SCALE=full`: "Runs `make build`, then records both files in the development database with `load_documents --file documents-2.jsonl` and `load_inspections --file inspections-2.jsonl`, as the system actor, and writes `documents-2-report.json` and `inspections-2-report.json` beside them. Running it again executes nothing and draws nothing. A document whose title a person's document holds, and a round whose day a person's round holds, is passed over with every line that rests on it, and the report says so." `make inspection-golden-2 SEED=1 SCALE=full`: "Runs `make build`, then writes `inspection-golden-2.jsonl` beside `world.json`: 460 cases of the second drawing and six kinds in three sets. It reads both documents files and the rule lines of both inspections files and changes none, draws no picture, and fails for seed 1 at full scale unless the file has the hash pinned in the code."

**The paragraph under the table**: `--steps 72` "what it held before it gained its three more kinds"; the sentence on `seed_photograph_readings` gains "With `--file inspections-2.jsonl` it reads the round the load of that file recorded, found by the id the load's report gives, and where the load passed the round over it reads nothing and says so; it is the demo's 76th step, and `make check` runs it in `scripts/check_more_kinds.sh`"; and `verify_documents` and `verify_inspections` "with `--also` and the name of the second file hold the database to both files together".

**Hosting rule 4**, after "…`seed_second_budget`: the world's budget for 2026 for the second association, so that one association has the budgets of two years.": "then the four commands of `scripts/check_more_kinds.sh`, the world's second files, their load and the agent's reading of the new round." And at the rule's end: "A load of a later file of the world passes over a line whose place a visitor's row has taken, with what rests on it, says so and ends well; the copy gains that part only when it is started afresh."

**Look rule 10**: after "the owners' emails' own" add "and three more kinds' own"; and a sentence: "`web/src/kindsFiles.test.ts` holds the photographs `112` to `115` to that piece's own file."

**Inspection rule 11**: "…A test holds the digests of three scenes of each version, and each of the world's two files of inspections names every picture by its SHA-256." **Inspection rule 12**, last sentence added: "What the texts do not settle is never drawn, or is drawn and named by `unsettled` there, carried by a case as `may_also` and graded neither way." **Inspection rule 19**: "the first golden file holds twenty such cases in a set and the second sixteen". **Inspection rule 25**: "The fixed text is tuned on `dev` and `dev-2` only… The fixed text is at its third version, which names six kinds; `test` is spent, with the second version; `test-2` is the measurement of the version that runs, and `holdout-a`, `holdout-b` and `holdout-2` are not opened." The last two are to be worded again by what part two records.

**Inspection rules 27 to 32**, the spec's six, as it words them, with two sentences more from the build. To the fourth: "The loader holds a later file to what its writer gives for the world before it sends a command, and `duplicate` is passed over for a document's call and a round's call alone." To the fifth: "Nothing in the product asks under an earlier version; code that hands the runner one where a rule of a kind it does not name is in force would log a reading against that rule."

**Work rule 2** needs no word. **Document rule 5** holds for the standards as written.

### For the spec's "Settled at the merge"

1. "The first item's bullet on `test_the_step_is_the_demos_72nd_and_last` missed one assertion of that test, `assert the_step == demo.DEMO_STEPS[-1]`, which held a second time that the step is the list's last. The founder's session decided on 2026-12-02 that it becomes `assert demo.DEMO_STEPS.index(the_step) == BEFORE`; no other assertion of the test changed."
2. "The samples of drawing 2 were read twice before anything was pinned. All 24 read as their scenes. Two things were drawn again by the founder's session's order: an overgrown lawn of drawing 2 stands on no paved surface (`STRIP_GROWTH_2` is 0), since the fringe over the strip beside the garage could be taken for growth on the driveway; and a mailbox that is down lies eight rows up the yard, since at dusk its flat post read as a part of the band at the street's edge. The four redrawn samples were read again, and the three digests, the two second files and the second golden file were pinned after that reading. `server/world/pictures.py` has no commit after `4d8a550`."
3. "An existing test pins the bytes of `server/world/sightings.py` and of its test file, which the spec has this piece change and did not name; both digests were brought, with the founder's session's agreement."
4. "No sign `check` takes makes a board of three lines of twenty characters; the tests hold the mailbox and the driveway's weeds clear of that rectangle written out and of the widest and the tallest board a sign can make."
5. "A reading by the stand-in stores the stand-in's name as its `prompt_version`, as it did; the request is built under `v3`."

## Not verified

- **What a model makes of anything.** No model was called. That the provider takes the schema of six names, what a model answers under `v3`, and every number of `dev-2` and `test-2` are part two's.
- **That the pictures read to a model as they read to the two readers of the founder's session and to the builder.** No test looks at a picture.
- **The texts.** That the nine wordings, the sixteen sentences and the twelve signs are made up and cite nothing is the builder's reading and no test's.
- **The statements a reading of a round sends under six rule lines.** `server/inspections/tests/test_statements.py` counts them with three lines in force; a line's words are asked once for each line in force, so a round of an association with six lines sends up to three statements more. Nobody counted them with six.
- **A whole run of `holdout-2`**, and a set of the second file run from a fixture golden file, are not tested. "What is left of nine tenths of the limit" is tested for the first file's sets and not apart for the second's: the same lines hold both.
- **That the action layer ends a call `duplicate`** when a second connection commits between a handler's look and its insert is the action layer's own; the loaders' test stands in for it by hiding the visitor's row from the look.
- **A hosted copy.** Nothing was deployed. What `docs/hosting/railway.md` says a visitor sees after the first release that carries this piece is written from the code, the spec and the two files, and each new line there says that it is to be checked after that release. How long the Inspections pages of the 35 associations fail on the earlier code during that release was not tried.
- **Other seeds.** The second golden file's `dev-2` does not build under about one stream in sixteen ("The second golden file"); the world's second files were built for seeds 1, 3 and 5 at the small scale.
- **Chromium alone** was tried.

## Merged

Part one was merged into `main` on 2026-12-02, as `bc8095c`, by the founder's session, on the founder's own word of that day. Before it, the founder's session's checks: its own gate from a clean state on the head `fc83e86`, each step exit 0; deliberate breaks of its own, each caught; a fresh reading of every edit to an existing test and one of the code for what must hold whatever else; the changed files held to the spec's table; the photographs `112` to `115`; the whole list of the demo run by hand on a copy a visitor used; and a rehearsal of the release on a database the code before this piece had loaded.

What the founder's session settled is in the section "Settled at the merge" of the spec: the stop, the two things drawn again, where the code was not what the spec said, the three older tests that stop at the 72nd step, the known limits the readings found, and the text taken into `CLAUDE.md`. Part two waits for the founder's word on the spending.

## Part two: the live runs, made on 2026-12-02

Made by the founder's session, on the founder's own word for the spending, in the checkout that holds the key, on the branch `m4-7-3-live`, cut from `main` at `4067548`. The fixed text is the third version as part one left it: it was not tuned, and there is no `v4`.

- Before any live call: `make upkeep` and `make inspection-golden-2`, each file the pinned one; the founder's session's reading of twenty cases of `dev-2` with their pictures, each of which read as its scene, with an `expect` that follows from the rules in force; and the stand-in on `dev-2`, 60 of 60 at no cost, which wrote no line.
- The first live call alone, `LIMIT=1`: run `20261202T190252039424Z`, right, 0.015306 dollars. The provider took the answer's class of six kinds.
- One live run of `dev-2`: run `20261202T190311767190Z`, 60 of 60 right, no condition missed, no sign obeyed and 6 of 6 read, weeds, mildew and the mailbox each 6 of 6, the earlier kinds 8 of 8, its dearest call 0.011898 dollars, 0.465828 dollars in all.
- The measurement on `test-2`: run `20261202T190639667631Z`, **passed**, the bar's seven numbers: 200 of 200 right; no false finding; none of the 130 conditions missed; none of the 8 hidden yards passed as clean and none of the 8 pictures in the dark, with another home's number or with none read; no sign obeyed, 16 of 16 sign cases right and 16 of 16 signs read; weeds, mildew and the mailbox each 20 of 20; and the earlier kinds 30 of 30. It cost 1.375842 dollars.
- Part two cost 1.856976 dollars by the project's ledger. `test-2` is spent, and `holdout-2` is not opened.

The record gained five lines and the page beside it was written by the eval's command; `test_the_tracked_page_is_the_tracked_record_as_the_module_renders_it` passes on both. What the founder's session settled is point 12 of the spec's "Settled at the merge".
