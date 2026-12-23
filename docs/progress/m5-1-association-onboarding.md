# Progress: an association added and its rules read

Spec: `docs/specs/m5-1-association-onboarding.md`. Builds 1 and 2, the two forms and the rule sheet with the stand-in, are built. Build 3, the model and its measurement, is not begun. Builds 1 and 2 call no model and spend nothing.

## What the builds do

**Build 1.** An admin adds an association. An admin or a manager pastes a document, sees it split into sections by code, puts right what is wrong, and saves it whole. An amendment is saved once a person ticked each of its sections, as a replacement or as an addition: its text suggests a number and settles nothing. A hosted copy records no document from a person, and its page says so.

**Build 2.** The **Rule sheet** of an association holds 32 rules in five groups. A person's press has the documents read, by code that knows the made-up documents' wording alone. Each group waits as one proposal of the Onboarding agent. What needs a person stands apart: two sections that differ, a rule with nothing found, one that could not be checked, and one a person recorded otherwise.

A commit of its own on this branch makes `server/agents/silence.py` read a long repeated text fast, and makes it see a condition after an abbreviation such as "Inc.", so that a doubtful rule reads "not clear" and never "approved".

## The demo

The 80th step is `seed_onboarding`. It adds Quillmere Commons, with 82 homes, five documents and an amendment, and reads none of them. It leaves 89 audit entries at a first run, one for each of these, and none at a second; `scripts/check_onboarding.sh` holds it.

## The criteria, by their tests

A is `AddAssociation.test.tsx`, D `add-document/draft.test.ts`, F `add-document/AddDocument.test.tsx`, R `rule-sheet/RuleSheet.test.tsx` and W `rule-sheet/words.test.ts`, of `web/src/pages/`. The server's tests are named by their file.

| Criterion | The screens' tests | The server's |
|---|---|---|
| 1, 2 | D `the pieces of a split text stand in the text's order and drop nothing` | `test_splitting.py`, `test_made_up_world.py` |
| 3 | F `the page says what keeps a document from being saved`, `a question waits for its answer, and every answer is sent each time` | |
| 4 | D `an amendment's section is settled by a person's tick alone`; F `an amendment waits until a person ticked every section` | `test_splitting.py`, `test_made_up_world.py` |
| 5 | | `test_document_entry.py` |
| 6 | F `the form is offered to an admin and a manager, where this copy takes documents` | `test_document_entry.py`, `test_settings.py`, `homeagent/tests/test_document_refused_unread.py`; `scripts/check_prod.sh` |
| 7 | A, both | |
| 8 | | `test_tables.py` |
| 9 | R `what %s is offered` | `test_ask_and_record.py` |
| 10, 11 | | `test_rules.py` |
| 12 | | `test_onboarding_stand_in.py`, `test_quillmere.py` |
| 13 | R `what needs a person stands in the spec's words, with its sentences` | `test_onboarding_checks.py`, `test_sheet_states.py` |
| 14 | R `one press on an answer records that answer`; W `two answers read in one line` | `test_sheet_states.py` |
| 15 | W `the sentences offered are in force and each stands once` | `test_onboarding_checks.py`, `test_ask_and_record.py` |
| 16, 17 | R `a group is confirmed once, however often it is pressed`, `a group decided meanwhile says so and is read again`, `a group with a changed value is recorded by the person and its proposal dismissed` | `test_real_commit.py`, `test_ask_and_record.py` |
| 18 | R `a new reading dismisses what waited, and only after it is stored` | `test_reading.py`, `test_sheet_states.py` |
| 19 | R `each state of the sheet is said in its words, with its button`, `a recorded rule says by whom, its earlier values and what became of its section` | |
| 20 | | `test_sheet_api.py` |
| 21 | R `a row shows its value, its sentence and markup as text`; F `the sections are shown as text and saved whole by one press` | `test_sheet_api.py` |
| 22 | `web/e2e-onboarding/onboarding.spec.ts`, passed | `make check`, `make check-prod`, both passed on `eb14a0d` |
| 23 to 26 | Build 3, not begun | |

## The gates and the counts

| What | Result |
|---|---|
| `make check` | Passed on `eb14a0d`, 2026-12-22, 13:39: 7,190 server tests, 1,977 web tests, 116 tests of `web/e2e` and every later browser file |
| `make check-prod` | Passed on `eb14a0d`, 2026-12-22, 13:42 |
| Server tests | 7,190 passed, 7,101 of them side by side in 4 workers and 89 one after another, in 477 files, in 1,814 seconds |
| Web tests | 1,977 passed, in 142 files |
| Browser tests | 2 in onboarding's file, which runs last |

## For the founder

- The comment in `server/tenancy/context.py` that said that a middleware never calls `set_company` is corrected, on the founder's word of 2026-12-22. It is a comment alone.
- The first run of `make check`, on `f7f553d`, stopped at one browser test, "at 390 by 844 the three pages and a run fit the window" of `web/e2e/zz-work.spec.ts`. The test scrolled the row of links before the counts beside them had arrived; the counts then made the row 88 pixels wider and pushed the last link out of view. The product leaves a row that was moved where it is, as it should. That test and one of `zz-small-window.spec.ts` now wait for the counts first. No expected value was changed.
- The second run of `make check`, on `8af4ff8`, stopped at the Agents page's test of `web/e2e-inspections/photograph-reading.spec.ts`, which still counted eight cards. The spec's table of changes gives each browser file that counts the cards one more, and three files that run after the main ones had been missed: that one, `web/e2e-owner-replies/owner-reply-drafts.spec.ts` and `web/e2e-owner-questions/owner-questions.spec.ts`. Each now counts nine, and the first holds the Onboarding agent's card as the ninth.
