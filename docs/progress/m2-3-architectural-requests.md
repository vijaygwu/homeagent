# Progress: architectural requests by hand

Spec: `docs/specs/m2-3-architectural-requests.md`, approved by the founder with its ten decisions and its changes in shared folders on 2026-12-22. The founder added the owner's home page the same day. Branch `m2-3-architectural-requests`, cut from `6babcc6`, which holds part 1b of the homeowner assistant. The builder's choices are in `docs/decision-logs/0088-m2-3-choices.md`.

## What it does

An owner opens **Changes to your home**, says what they want to change and sends it. The staff find the request under **Architectural requests** and on Work, record the day it must be decided by, and record what the committee or the board decided, on a section of the association's documents. The owner reads it. A wrong record is put right by a correction. No model is called, no file is taken in, nothing is emailed, and no request is decided because a day passed.

The owner's home page was made anew: the balance in one sentence, the last payment and the last assessment, three links, and what the owner asked lately.

## The criteria, and what shows each

Server tests are under `server/architectural/tests/`. Page tests are under `web/src/`, those of the staff's page in `pages/architectural-requests/` and the owner's in `portal/`.

| Criterion | Shown by |
|---|---|
| 1 | `test_tables.py` |
| 2 | `test_submit.py`: `test_a_request_needs_an_owners_session`; `test_readings.py`: `test_an_owner_reads_only_what_their_login_sent` |
| 3 | `test_submit.py`: `test_a_home_that_is_not_theirs_answers_one_404` |
| 4 | `test_readings.py`: `test_the_owners_answer_names_nothing_of_the_staffs`, `test_the_owner_reads_the_correction_and_not_what_it_corrects` |
| 5 | `test_decide.py`: `test_an_agent_carries_out_neither`, `test_only_an_admin_and_a_manager_record`; `test_submit.py`: `test_only_the_system_sends_a_request` |
| 6 | `test_submit.py`: `test_each_refusal_and_their_order`; `test_decide.py`: `test_each_refusal_of_a_decision_and_their_order`, `test_each_refusal_of_a_day_and_their_order` |
| 7 | `test_submit.py`: `test_the_same_press_sent_twice_sends_once`, `test_the_sixth_request_of_a_day_is_refused`; `test_real_commit.py`: `test_two_at_once_cannot_both_be_the_fifth` |
| 8 | `test_real_commit.py`: `test_two_who_record_at_once_leave_one`; `DecisionForm.test.tsx`: `a refused decision says why and keeps what was typed` |
| 9 | `test_decide.py`: `test_a_decision_rests_on_a_section_in_force_of_its_association` |
| 10 | `test_submit.py`: `test_a_request_is_sent_again_once`, `test_only_ones_own_finished_request_can_be_followed`; `RequestPane.test.tsx`, `PortalChanges.test.tsx` |
| 11 | `test_decide.py`: `test_a_correction_takes_the_place_of_what_stood`, `test_a_request_put_back_waits_with_the_day_it_had`, `test_a_first_record_cannot_say_nothing_was_decided`; `test_real_commit.py`: `test_a_request_is_sent_again_or_corrected_and_not_both` |
| 12 | `test_rules.py`: `test_the_day_recorded_last_stands_by_either_rule` |
| 13 | `RequestPane.test.tsx`: `a day that has passed is marked and decides nothing`; `ArchitecturalRequests.test.tsx`; the browser file, on all three |
| 14 | `test_readings.py`: `test_the_requests_that_wait_stand_first_due_first`; `test_work_and_log.py`: `test_work_gives_the_first_due_first_and_then_the_oldest` |
| 15 | `test_decide.py`: `test_a_day_blocks_and_decides_nothing`; `test_rules.py`: `test_the_status_and_the_decision_read_no_day_to_decide_by` |
| 16 | `RequestPane.test.tsx`: `the documents are searched at once, and again for other words`. That the search finds the three sections in each of the 50 associations is held by no test: it was read once, on the loaded world, by the search's own ranking, on 2026-12-22, and each stood among the first three results |
| 17 | `test_rules.py`: `test_the_status_of_a_row_is_the_status_of_a_statement`; `test_work_and_log.py`: `test_the_list_work_and_the_count_give_one_number` |
| 18 | `PortalChanges.test.tsx`; `test_readings.py`: `test_a_section_replaced_after_the_decision_is_marked` |
| 19 | The browser file, which holds the owner's page to what the manager was shown |
| 20 | `test_work_and_log.py`: `test_the_log_names_the_home_and_the_day_and_no_text`; `PortalChanges.test.tsx`, `RequestPane.test.tsx` |
| 21 | `test_readings.py`: `test_a_list_sends_as_many_statements_for_fifty_as_for_two` |
| 22 | `test_readings.py`: `test_an_open_request_sends_as_many_statements_with_much_as_with_little` |
| 23 | `test_work_and_log.py`: `test_the_statements_do_not_grow_with_the_requests` |
| 24 | `test_sends_nothing.py` |
| 25 | `web/e2e-architectural-requests/architectural-requests.spec.ts`, and "The gates" below |
| 26 to 31 | `PortalHome.test.tsx`, and `web/e2e/zz-small-window.spec.ts` for the sizes |

## The gates

Both ran on `2af84a3`, on 2026-12-22, on the founder's laptop. The commit after it changes this file alone.

| Gate | Result |
|---|---|
| `make check JOBS=8` | Exit 0 in 30m07s: 5,882 server tests, 5,806 side by side and 76 one after another; 1,796 web tests in 128 files; 116 browser tests and the ten later browser files |
| `make check-prod`, alone | Exit 0 in 2m52s |

Three runs of `make check` before it stopped. The first, on `3a4ca50`, stopped at a browser test that looked for a home by its earlier heading; the stages after it, run by hand, found a second browser file that did the same. The spec names a home by its street without the zeros at its front, so both files were brought to that, and the gate was run again from its start. The two runs after that stopped where Docker could not reach the registries for the base images, with no test failed. The base images were then pulled to the laptop, after which a build asks no registry for them. Nothing in the repository was changed for it.

## What moved from the spec

- `server/documents/api.py` and `server/agents/papers.py` changed, which the spec does not list. Neither is a shared folder. Criterion 22 needs the sections of many records without more statements for each document, so the rule of which amendment stands in a section's place went into one helper, which the old reading and a new one, `read_sections`, both use. `server/documents/tests/test_read_sections.py` holds the two to each other.
- "Nothing was decided" recorded twice in a row is refused as `already_decided`. The spec does not name the case.

## What a review found

One independent review was made before the gate, and found seven things. One was a fault: a day to decide by that this person had recorded before, recorded again, stored nothing and broke the open request. It was mended with a test that fails without the repair. The six others were words, counts, a credit that read as a debt in a small window, and a 401 hidden by another failure, each mended.

## Known and left

A NUL character in the text of a staff decision is refused by the payload's check. From reading the code, and not from a test, the page is expected to get a 500 and not a 422, since the audit entry of the refusal cannot store that character either. It looks the same for every command there is. Mending it means changing the action layer or the audit log, which waits for the founder. **Mended on 2026-12-22:** such a call is refused as `rejected_invalid`, `validation_error`, with one audit entry (`docs/decision-logs/0089-a-nul-character-is-refused.md`).

## For the founder to look at

- The builder's fifteen choices, in `docs/decision-logs/0088-m2-3-choices.md`.
- The photographs `126` and `127` in `var/look/`, and the owner's home page.
