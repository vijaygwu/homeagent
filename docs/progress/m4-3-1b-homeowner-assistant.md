# Progress: the homeowner assistant, part 1b

Spec: `docs/specs/m4-3-homeowner-assistant.md`. Plan: `docs/plans/2026-12-22-m4-3-1b-homeowner-assistant.md`. Branch `m4-3-1b-homeowner-assistant`, cut from `34911ad`. The builder's choices are in `docs/decision-logs/0087-m4-3-1b-choices.md`.

## What it does

An owner's question is read by an assistant, which proposes an answer where a section of the association's documents or a figure of the home's account states it. The answer is quotations and figures that code checks and words that code writes. A person approves it or replies, and the owner reads the result in the portal and can ask for a person once after an answer.

By default, and on a hosted copy, code answers six suggested questions inside the request and no model is called. **The assistant has not been measured: no live run has been made, and it proposes alone.** Part two is the measurement and part three the switch.

## The criteria

Tests are under `server/assistant/tests/` (A), `server/agents/tests/` (G), `server/world/tests/` (W) and `web/src/`.

| Criterion | Shown by |
|---|---|
| 1 | A `test_tables.py`; `server/tenancy/tests/test_fence.py` |
| 2, 3, 15 | The tests part 1a names, and A `test_work_and_log.py`: `test_an_answer_that_waits_stands_once_and_leads_to_its_question` |
| 4 | G `test_homeowner_assistant_model.py`: `test_a_transport_is_sent_what_build_request_names_and_nothing_else`, `test_the_frame_is_written_byte_for_byte`; G `test_answer_owner_questions.py`: `test_a_request_holds_one_homes_figures_and_one_associations_documents` |
| 5 | G `test_homeowner_assistant_checks.py`, one test for each rule; G `test_homeowner_assistant_runner.py`: `test_a_part_left_out_and_a_code_are_recorded_beside_the_proposal` |
| 6 | G `test_homeowner_assistant_runner.py`: `test_a_reply_with_nothing_usable_goes_to_a_person` |
| 7 | G `test_answer_owner_questions.py`: `test_no_character_of_a_models_own_sentence_is_kept_or_shown` |
| 8 | A `test_post_answer.py`: `test_each_refusal_has_its_own_code`, `test_a_proposal_whose_quotation_was_altered_is_refused` |
| 9 | A `test_post_answer.py`: `test_a_draft_approved_after_a_payment_is_refused_and_posted_anew`, `test_the_day_alone_moving_on_is_no_change` |
| 10 | A `test_post_answer.py`: `test_an_agent_proposes_and_no_more` |
| 11 | G `test_homeowner_assistant_runner.py`: `test_a_question_that_needs_no_call_is_recorded_with_none`, `test_off_after_the_second_look_throws_the_reply_away`; G `test_answer_owner_questions.py`: `test_a_pass_that_only_settles_leaves_the_agent_with_no_rest` |
| 12 | G `test_homeowner_assistant_runner.py`: `test_what_moved_during_the_call_throws_the_reply_away`, `test_an_ending_that_says_something_moved_throws_the_reply_away`; G `test_answer_owner_questions.py`: `test_a_failed_call_costs_a_pass_one_question` |
| 13 | G `test_homeowner_assistant_real_commit.py`; A `test_answers_real_commit.py`; A `test_reading_and_person.py`: `test_a_person_who_did_not_see_the_answer_is_told` |
| 14 | A `test_finish.py`: `test_the_status_is_one_rule`, `test_a_draft_leads_to_a_status` |
| 16 | A `test_reading_and_person.py`: `test_a_draft_that_cannot_be_approved_says_why`, `test_an_owner_asks_for_a_person_once`; `pages/owner-questions/Draft.test.tsx` |
| 17 | A `test_answers_shown.py`: `test_an_owner_reads_the_answer_and_nothing_of_how_it_was_made` |
| 18 | G `test_homeowner_assistant_model.py`: `test_the_stand_ins_picks_are_the_answer_keys_for_every_association`; A `test_answered_at_once.py`: `test_a_failure_leaves_the_question_stored_and_new` |
| 19 | G `test_quoting.py`: `test_the_owner_reply_agent_sends_the_bytes_it_sent` |
| 20 | "The gates" below |

21 and 22 are parts two and three, and are not built.

## The demo

The 78th step, `seed_owner_questions`: W `test_owner_questions_demo.py`. On the builder's development database it left 22 audit entries at a first run and none at a second. The accounts app's sixth migration and the assistant app's second were applied to that database with the loaded world in it.

## Tests of earlier pieces that changed

Each writes out something the product has one more of, or a text part 1a said would change. None was removed and no rule was loosened.

- **Part 1a's:** `portal/PortalAsk.test.tsx` (the text at the top of the page), two of `QuestionPane.test.tsx` (the line on a question nothing has read), `OwnerQuestions.test.tsx` ("the two choices are kept in the address and asked with"), `owner-questions/styles.test.ts`, A `test_ask.py`, `test_finish.py`, `test_readings.py` and `test_tables.py`. A `conftest.py` has the stand-in read nothing in the tests that meet a new question.
- **The lists of commands, names and tables:** `server/actions/tests/test_agents.py` and `test_registry.py`; `server/accounts/tests/test_names.py`, `test_staff_name.py` and `test_owner_reply_agent_name.py`; `test_fence.py`; `server/portal/tests/test_signin.py` and `test_tables.py`; `server/work/tests/test_things.py`; `commands.test.ts`, `states.test.ts`, `words.test.tsx`, `pills.test.tsx`.
- **The agents, their runs and their cards:** G `test_runs_kinds.py`, `test_runs_api.py`, `test_records_api.py` (eleven statements for ten), `test_inspection_runs.py`, `test_inspection_card.py`, `test_owner_reply_runs.py`, `test_owner_reply_card.py`, `test_owner_reply_repair_record.py`, `test_tracing.py`, `test_tune_stack.py`, `test_work.py`, `test_work_command.py`, `test_work_temporal.py`, `test_work_temporal_commit.py` and the three `test_*_model.py` of the lender, report and owner reply agents; `AgentRuns.test.tsx` and `AgentRunsOwnerReply.test.tsx`; W `test_inspection_cases.py`, `test_inspection_cases_2.py`, `test_owner_mail.py`, `test_reply_cases.py` and `test_staff_names.py`, and the table counts of `loading.py`.
- **The demo's number of steps, 78 for 77:** eight files of W, eight of G and `server/signoffs/tests/test_demo.py`. W `test_owner_reply_demo.py` now stops at `--steps 77`, where it ran the whole list, since its counts are of the Owner reply agent's step, and one of its tests was renamed to say so. The whole list is run by W `test_owner_questions_demo.py` and `test_inspections_demo.py`.
- **The gate's order:** the nine `*Files.test.ts` of `web/src/` that write out the last lines of `make check`.
- **Browser files:** the seventh card in `web/e2e/zz-look.spec.ts`, `zz-names-and-records.spec.ts`, the Inspection agent's and the Owner reply agent's; and `web/e2e-owner-questions/owner-questions.spec.ts`, which is this piece's own.

## What two reviews found

The finished change was read by two reviewers who had not built it, the server and the screens apart. Neither found an owner who could read what is not theirs, or an answer nobody approved. Their smaller findings were mended: two runs could take two locks in opposite orders; the owner's page lost the line on a question that had changed, and the keyboard's place, when the button went; the staff's page could say from an old reading that a draft was left; and a reading that fails while the page waits for an answer had no test. One was left as the spec has it: each pass first looks at every new question, so its work before the first call grows with the questions that wait.

## The gates

Both were run on 2026-12-22 on commit `f822d57`, on the builder's laptop, with this piece's documents not yet committed beside it.

| Gate | Result |
|---|---|
| `make check JOBS=8` | Exit 0 in 30 minutes. Server: 5,757 tests collected, 5,684 passed side by side and 73 one after another. Web: 1,713 passed in 120 files. Every browser run passed, the owners' questions' own among them |
| `make check-prod` | Exit 0 in 2 minutes 55 seconds, run alone |

An earlier `make check` exited 2 with 11 server tests failed. Each writes out a number of the product's tables, streams or reserved names, which this piece adds to; the numbers were brought up to date. The steps after the server's tests were then run by themselves, and the whole gate again from its start.

## For the founder to look at

- **`holdout-a` can be run after `test` whether `test` passed or not** (choice 7), so part three must hold both passes to one model and one text.
- **The measurement is the next step.** It spends money and needs the founder: the steps are below.

## The first measurement, ready to run

Part two of the spec. Nothing below has been run. Each step spends money but the first two, and is the founder's to start.

1. **Start the spend ledger.** No checkout on this laptop holds `var/model-spend.jsonl`, and the tracked records say that money was spent, so every eval refuses to start. The founder reads what the key's workspace has spent in the provider's cost report and runs `docker compose run --rm server uv run manage.py start_model_spend_ledger --already-spent-usd <amount>`. By the spec that was near 49 dollars.
2. **Fill in `.env`:** `ANTHROPIC_API_KEY`, and for traces `BRAINTRUST_API_KEY` and `HA_BRAINTRUST_PROJECT`. `HA_MODEL_SPEND_LIMIT_USD` is 60 here, so calls stop at 54 in all. That is enough for `dev`, and not for `test`: the founder raised the limit to 80 on 2026-12-02, in the checkout that then held the key.
3. **One case:** `make eval-homeowner-assistant SET=dev MAX_USD=3 LIMIT=1`. It reserves at most 1.08 dollars and is thought to cost about 1 cent. With the two Braintrust settings a line that begins `tracing:` says how many calls were sent.
4. **`dev`, 40 cases:** `make eval-homeowner-assistant SET=dev MAX_USD=3`, about 40 cents. The fixed text may be changed after it and `dev` run again.
5. **`test`, 200 cases, once:** `make eval-homeowner-assistant SET=test MAX_USD=15`, about 2 dollars. It opens only after a completed run of `dev` with the same model and text, and only where 200 calls at one and a half times that run's dearest call fit under `MAX_USD` and under the limit. It spends the set for good, whatever the score. The bar is in the spec: at least 190 of 200 right, at most 2 with a wrong pick.
6. **Empty `ANTHROPIC_API_KEY` again**, and commit the records the runs wrote under `docs/evals/`.

The golden file and the world the eval reads are left in `var/world/seed-1-full/` by `make check`.
