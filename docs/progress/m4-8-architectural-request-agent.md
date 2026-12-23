# Progress: the architectural request agent

Spec: `docs/specs/m4-8-architectural-request-agent.md`. Build 1, the card with the stand-in, is on `main`. Build 2, the model and its measurement, passed its one run of `test` on 2026-12-22: 119 of 120 right, none wrong, one missed, and then its one run of `holdout-a`, 117 of 120 right, none wrong, three missed (`docs/evals/architectural-request-agent.md`).

**Version 4 of the fixed text is in use since 2026-12-23** (`docs/specs/m4-8-4-instructions-after-the-trial.md`, section 7). On a second golden file it had 116 of 120 right and none wrong, and beside version 2 on 68 of those cases it alone had 13 right and version 2 alone 1. All cases are made up. The gain is only in the two kinds that were added after practice results were seen; on the 42 cases first planned the two did the same. The mistakes seen on real declarations were not reproduced by these cases, so nothing shows them mended. What stands below is of versions 1 and 2, but for the money.

## What the founder agreed to spend

On 2026-12-22, in the session that wrote the spec, the founder agreed to a run of 2 to 4 dollars. Later that day the founder raised it to **20 dollars for all of this agent's runs together**, those on `dev` among them, inside the overall limit of 60. The builder stops at 20 dollars by the ledger; no code holds that figure. Build 1 calls no model and spends nothing.

| Run | Set | Spent | Left of 20 dollars |
|---|---|---|---|
| `20261223T022124687150Z`, one case, version 1 | `dev` | 0.05 | 19.95 |
| `20261223T022142916112Z`, version 1: 24 of 30 right, 6 missed | `dev` | 0.94 | 19.01 |
| `20261223T022639253530Z`, version 2: 30 of 30 right | `dev` | 0.96 | 18.05 |
| `20261223T022925753326Z`, version 2: passed | `test` | 3.99 | 14.06 |
| `20261223T025519543476Z`, version 2: passed | `holdout-a` | 4.00 | 10.06 |

The founder raised the 20 dollars to **28** on 2026-12-22. By the ledger the trial on real declarations then cost 1.90 dollars and one reading 0.06. The second golden file:

| Run | Set | Spent | Left of 28 dollars |
|---|---|---|---|
| `20261223T091435425084Z`, version 2: 25 of 30 right | `dev-2` | 0.98 | 15.13 |
| `20261223T091729452057Z`, version 3: 27 of 30 right | `dev-2` | 1.01 | 14.11 |
| `20261223T180254228047Z`, version 2, with the wider file: 25 of 30 right | `dev-2` | 0.99 | 13.13 |
| `20261223T180546396106Z`, version 4: 29 of 30 right | `dev-2` | 1.01 | 12.12 |
| `20261223T180849605956Z`, version 4: passed | `test-2` | 4.00 | 8.12 |
| `20261223T182010735735Z`, version 2: 52 of 68 right | `compare-2` | 2.30 | 5.82 |

Nearly every case has documents of its own, which are written to the cache and not read from it. Before `dev` had run, the estimate was 0.70 to 0.95 dollars for `dev` and 2.90 to 3.90 for `test`, from byte counts and the homeowner assistant's recorded run. `dev` is run with `MAX_USD=2`. `test` is run with the least it asks room for: 180 times the dearest call of the completed run of `dev`, rounded up to a cent, by the estimate 5.20 to 6.70.

## The golden file and the fixed text

The golden file was read on 2026-12-22 by an agent that did not write it. It asked for ten changes, all made before any model saw the set, and the file was then pinned. The founder has not read it.

After reading `test` the same reader suggested two changes to the "silence" paragraph of the fixed text. They were seen and not made, for that reason: a text changed by what somebody read in `test` is no longer measured by it. They may be made only if a run of `dev` shows the need. They were: that a request nobody decides can be spoken of where no length of time is set, and that only something more than time passing with no decision is a condition.

Known limits: the golden file and the first version of the fixed text were written by one hand.

Version 2 of the fixed text was written on 2026-12-22 from the six cases of `dev` that version 1 missed: three quoted a second sentence that held a time of its own, and three did not take a step left out before the decision for silence. Its change to "silence" makes the same two points as the two suggestions above, which came from a reader of `test` and which the session that wrote version 2 had been told earlier. A run of `dev` had shown the need, as was asked, in `dev-016`, `dev-018` and `dev-030`. Still, the result on `test` for what silence means is not fully independent of `test`. The change to the limit has no such history. So the founder agreed, before the run, to one exception: `holdout-a` was run once with the same version. It passed: 117 of 120 right, none wrong, three missed, 102 of 102 days, 108 of 110 meanings of silence, 48 of them confirmed. Both sets are spent, which ends the measuring.

## An unconfirmed meaning of silence

The founder approved it on 2026-12-22, before any run (decision log `0091`; the spec, "What silence means, confirmed or not"). Where the strict rule of `silence.py` cannot tell and the looser one of `silence_words.py` agrees with the model, the meaning stands, marked "Unconfirmed: read the sentence". Everything else is for a person. **The test counts a right one as found and a wrong one as wrong**, as it does a confirmed one; a run's report, its closing line and the results page give the four numbers apart. On `test` 53 were confirmed and right, 57 unconfirmed and right, and none was wrong.

| What is held | Test, in `server/` unless said |
|---|---|
| A meaning the looser rule does not bear or the strict one is against is `other`; `other` stays `other`; no text of the reviews is confirmed; onboarding rests on the strict rule alone | `agents/tests/test_silence_held.py` |
| The looser rule answers as it did while it was the one rule | `agents/tests/test_silence_words.py` |
| Every other check of the quotation stands | `test_an_unconfirmed_meaning_needs_a_quotation_in_force` |
| Nothing takes it as settled, and the owner sees nothing | `architectural/tests/test_found.py`, `test_log_reading.py` |
| The mark beside the sentence | `web/src/pages/architectural-requests/FoundInDocuments.test.tsx` |
| The grading, the four numbers, the closing line | `test_architectural_request_grading.py`, `_eval.py`, `_record.py` |
| The golden file does not hang on the strict rule and keeps its hash; a key its sentence does not bear stops the build; all 138 true meanings of `test` and `dev` are shown, 73 confirmed | `world/tests/test_architectural_cases.py` |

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
