# Progress: questions owners ask in the portal (part 1a of the homeowner assistant)

Spec: `docs/specs/m4-3-homeowner-assistant.md`, approved by the founder with its nine decisions on 2026-12-21. Branch `m4-3-1a-owner-questions`, cut from `9347839`. The builder's choices are in `docs/decision-logs/0085-m4-3-1a-choices.md`.

## What it does

An owner opens **Ask a question** in the portal, writes about a home they own, and reads there what became of it. The staff find the question on Work, beside the side link **Owner questions** and on that page, and a person replies or closes it. No model is called, nothing is emailed, and the assistant itself is not built: that is part 1b.

## The criteria part 1a meets

Server tests are under `server/assistant/tests/`, page tests under `web/src/`.

| Criterion | Shown by |
|---|---|
| 1, its two tables | `test_tables.py`: `test_both_tables_are_fenced_with_force`, `test_the_app_role_changes_and_deletes_nothing`, `test_the_triggers_stand_for_every_role`, `test_the_owner_role_is_refused_by_the_triggers`, `test_a_question_is_handled_once`, `test_a_questions_home_is_a_home_of_its_association`, `test_a_row_names_rows_of_its_own_company` |
| 2 | `test_ask.py`: `test_an_owner_asks_only_about_a_home_they_own_today`, `test_no_other_session_opens_the_owners_endpoints`; `test_readings.py`: `test_an_owner_reads_only_their_own_questions`, `test_the_staffs_readings_are_the_companys_staffs_alone`, `test_a_vendors_session_opens_no_reading_of_questions` |
| 3 | `test_ask.py`: `test_the_eleventh_question_of_a_day_is_refused`, `test_the_same_press_sent_twice_asks_once`; `test_real_commit.py`: `test_two_questions_at_once_cannot_both_be_the_tenth`; `portal/PortalAsk.test.tsx`: "a question tried again unchanged goes under the same press" |
| 13, a reply and a closing at once | `test_real_commit.py`: `test_two_endings_at_once_leave_one`; `test_finish.py`: `test_a_question_is_finished_once` |
| 14, its three statuses | `test_finish.py`: `test_the_status_is_one_rule`; `test_readings.py`: `test_an_owner_reads_the_reply_and_who_replied_is_not_said` |
| 15 | `test_work_and_log.py`: `test_a_question_nothing_has_read_waits_on_work`; `test_finish.py`: `test_a_reply_is_stored_with_its_person` |
| 17 | `test_readings.py`: `test_an_owner_reads_the_reply_and_who_replied_is_not_said`; `portal/PortalAsk.test.tsx`: "the page says who replies ... and names no assistant" |
| 20, its share | `web/e2e-owner-questions/owner-questions.spec.ts`, and "The gates" below |

## The gates

Both were run on 2026-12-21 on commit `98f05e1`, on the builder's laptop, with one untracked file beside it, the draft of `docs/specs/m3-6-a-vendor-sends-an-invoice.md`.

| Gate | Result |
|---|---|
| `make check JOBS=8` | Exit 0 in 29 minutes 32 seconds. Server: 5,388 tests collected, 5,328 passed side by side and 60 one after another. Web: 1,627 passed in 112 files. The ten browser runs passed, the owners' questions' own among them |
| `make check-prod` | Exit 0 in 2 minutes 53 seconds, run alone |

An earlier `make check-prod` exited 2. Its checks of the image and of the demo passed, and its last one, that the development project was not touched, failed: the builder's own test runs had started and stopped containers of that project beside it. It was run again with nothing beside it.

## For the founder to look at

- **Four test files in shared folders changed beyond the three changes that were approved with the spec.** The founder approved them on 2026-12-21; `test_fence.py` and `test_api.py` had been changed before they were asked for. `server/tenancy/tests/test_fence.py` lists the two tables and their references; `server/actions/tests/test_api.py` gives a second company a row of each; and `server/actions/tests/test_agents.py` and `test_registry.py` name `ask_owner_question` among the commands an agent can never call. No rule in any is loosened.
- **Four made-up companies stood in the builder's development database** after a first test run without the test settings. They held no real data. `make check` discards that database and builds it again.
- **A day is the database's day, which is UTC's, as the spec's table has it.** A question asked on the evening of December 21 in Los Angeles reads "Dec 22" in the staff's list and on the owner's page, while the opened question gives its time as "Dec 21, 2026, 7:53 PM PST". The ten questions of a day are counted by the same day.

## What part 1b changes here

The five things the spec's "Acceptance criteria" names, and no other test of this part.

