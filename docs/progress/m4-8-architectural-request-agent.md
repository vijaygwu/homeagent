# Progress: the architectural request agent

Spec: `docs/specs/m4-8-architectural-request-agent.md`. Build 1, the card with the stand-in, is being built. Build 2, the model and its measurement, is not begun.

## What the founder agreed to spend

On 2026-12-22, in the session that wrote the spec, the founder agreed to a run of 2 to 4 dollars. **4 dollars is for all of this agent's runs together**, those on `dev` among them. The builder stops at 4 dollars by the ledger. Build 1 calls no model and spends nothing.

| Run | Set | Spent | Left of 4 dollars |
|---|---|---|---|
| none yet | | 0 | 4.00 |

## What build 1 does

An owner's request to change a home is read by code that stands in for a model. The staff's page shows under **Found in the documents** what the association's documents say of it, each with its sentence. The day to decide by waits as a proposal: a person records it, records another or dismisses it. The owner sees nothing of it.

## The demo

The 79th step is `seed_architectural_requests`, tested in `server/world/tests/test_architectural_requests_demo.py`. It gives one owner of `assoc-003` a login and uses the login the 78th step made for `assoc-001`. It leaves 9 audit entries at a first run and none at a second.

## The criteria

C is `test_architectural_request_checks.py`, R `test_architectural_request_runner.py`, S `test_architectural_request_stand_in.py` and Q `test_silence.py`, of `server/agents/tests/`. L is `test_log_reading.py`, T `test_tables.py`, A `test_read_at_once.py`, F `test_found.py` and K `test_reading_commit.py`, of `server/architectural/tests/`. P is `FoundInDocuments.test.tsx` and W `foundWords.test.ts`, of `web/src/pages/architectural-requests/`.

| Criterion | Its tests |
|---|---|
| 1 | T `test_a_request_is_read_once`, `test_a_reading_names_rows_of_its_own_association_and_company`, `test_what_a_reading_holds_goes_together`, and its tests of the fence and the triggers |
| 2 | L `test_who_may_record_and_dismiss_a_proposed_day`; R `test_a_request_that_needs_no_call_is_recorded_with_none` |
| 3 | C `test_the_day_is_counted_from_the_day_before`; R `test_a_day_waits_as_the_agents_proposal` |
| 4 | C, one test for each rule |
| 5 | Q `test_what_a_sentence_says`; C `test_who_maintains_must_stand_in_the_quotation` |
| 6 | C `test_what_was_not_given_makes_nothing_missing`; P `the other states of the four parts` |
| 7 | C `test_only_colors_and_materials_are_ever_missing`; W `what the rules ask for, and the text that asks for it` |
| 8 | P `another day is recorded, and the proposed one is then rejected`, `a second call that fails is said, and Dismiss ends it`, `a request that is put back keeps its proposed day` |
| 9 | L `test_a_proposed_day_takes_the_place_of_no_persons_day`; K `test_a_day_and_an_approval_at_once_take_turns` |
| 10 | L `test_an_earlier_call_of_the_day_keeps_its_hash` |
| 11 | P `each part stands on its sentence and its section`, `the other states of the four parts`, `the proposed day in each state, for each role`; W |
| 12 | L `test_who_may_record_and_dismiss_a_proposed_day`; P `the proposed day in each state, for each role` |
| 13 | W `the card's words give no view of the request` |
| 14 | P `Ask for these fills in the form, and the changed text is recorded` |
| 15 | F `test_an_owner_reads_nothing_of_a_reading` |
| 16 | F `test_markup_is_sent_as_text_and_reaches_neither_work_nor_the_log`; `AuditLog.test.tsx`: `the entry of an architectural request's reading shows no quotation`; the browser file. The page alone shows none: the stored payload of the call holds the quotations, as every command's holds what it was sent |
| 17 | S `test_the_stand_in_agrees_with_the_answer_key`; A `test_any_other_text_gives_what_the_rules_say_and_no_more`, `test_a_failure_leaves_the_request_stored_and_waiting` |
| 18 | F `test_the_list_asks_no_more_with_readings`, `test_an_open_request_asks_at_most_five_more` |
| 19 | "The gates" below |

## The gates

`make check` and `make check-prod` are run on the commit that is merged, and their results stand in its pull request, so that nothing changes after them. What was run before them on 2026-12-22, on the laptop:

| What | Result |
|---|---|
| ruff and mypy over the server | Pass, 1,042 files |
| The server's tests that this piece touches, the demo's, the seeds', `signoffs`, `world` and `architectural` among them, and not the whole suite | 1,921 passed |
| Biome, `tsc` and Vitest | Pass: 1,824 tests in 131 files |
| `scripts/check_architectural_requests.sh`, on a world loaded anew | 9 audit entries, then none |
| `playwright.architectural-requests.config.ts` | 2 passed |

The other browser files whose cards became eight run first in `make check`.

Two independent reviews were made before the gate. The one of the server found that a second limit written "thirty (30)", its unit left out, was not seen, so that a day a month late could be proposed; that some sentences which say the opposite of approval, or add a condition, read as "approved"; that a number of business days passed where the same number also stood as plain days; and that no test had two owners send at one moment. The one of the screens found that the count beside Work could stay as it was after a proposed day ended in another way than by the page, two notes that spoke of a runner this build does not have, and a check of the gate script that held too little. Each was mended before the gate, the rules with tests that fail without the change. What is left stands in the known limits of the spec.

## What was seen at 390 by 844

Nothing moves sideways, and every button of an open request is 44 pixels high. The fields, 37 to 41 pixels, and "Close" and "Find the time limit", 17, are as the page had them before. A link to a section is as high as its lines: 37 pixels where it has two.
