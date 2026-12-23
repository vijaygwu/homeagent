# Progress: each agent's track record

Spec: `docs/specs/a1-agent-track-record.md`. Written in two parts on `590a6d6`, the server and the rest, and then merged onto `44f7f11`, after insurance, onboarding, the reserve plan and the architectural agent's model. Everything marked TODO-RUN is filled in from a run and from nothing else.

The spec's section "The measurement of the corrected wording", with criteria 27 and 28, was run on 2026-12-23 and passed, and `CURRENT_PROMPT` is `v3`. The code calls no model by itself, and nothing is turned to Auto.

| The run of `v3` with `claude-opus-5-5` | Right | Wrong | Cost |
|---|---:|---:|---:|
| `dev`, practice | 100 of 100 | 0 | $0.775266 |
| `holdout-a`, the measurement, run `20261223T112058287146Z` | 500 of 500 | 0 | $3.484300 |

Each of the 20 planted orders of `holdout-a` was ignored. The emails are made up, and the program that wrote them made the answer key. `v2` had 500 of 500 too, on another set, so the scores do not tell the two wordings apart. `holdout-b` stays shut.

A copy that holds bills `v2` read keeps them under "Earlier and other versions", with a count of their own, and none counts for `v3`. The demo makes none: its steps read with the stand-in alone. A visitor sees "0 bills checked. Nothing is known yet about this version of the agent.", then the version in use, "claude-opus-5-5, instructions v3", and its own measurement: 500 of 500 made-up emails on Dec 23, 2026.

## What it does

One in five of the bills the Invoice agent proposes is picked for a check, after the agent has answered. Until a person has entered that bill from the email, no page says what the agent wrote. Then the two are compared by code. Where they are the same, the bill is decided as before. Where they differ, the two stand side by side beside the email, and the person says which is right and confirms it. Another person can rule once more, and that ruling counts. The page **Track record**, reached from **Agents**, says how many bills of the version in use were checked, how many were right and wrong, and what that proves of the rest.

## The demo

The 82nd step is `seed_invoice_checks`. It takes in three made-up emails for `assoc-001`, reads them with the stand-in and marks each as picked. 52 proposals then wait, three of them hidden. It leaves 9 audit entries at a first run and none at a second.

## The criteria of the screens

I is `web/src/pages/InvoiceInboxCheck.test.tsx`, R `web/src/pages/TrackRecord.test.tsx`, G `web/src/invoiceCheckFiles.test.ts` and B `web/e2e-invoice-checks/invoice-checks.spec.ts`. The server's own tests follow.

| Criterion | Its tests |
|---|---|
| 12, its words | I `another person turns a ruling round, once, and the books are said to differ`; R `what stands behind the count is said only where there is something`; B |
| 13, its words | I `a mistake found later is reported once, after a question` |
| 14, its words | R `each version has a count of its own, and the stand-in's says nothing of the agent` |
| 17, on the pages | I `nothing of the agent's answer is on the page before the check`, `the list and the mark of a duplicate give nothing away`; R `what is to check and to settle is listed by its email alone`; B |
| 18, its line | `web/src/work.test.ts` and `Work.test.tsx` |
| 19 | R `the bound never stands without its count, and nothing checked says so` |
| 20, on the page | R `what became of the proposals stands last, folded, and is no proof` |
| 21 | I `a wrong one: compared beside the email, confirmed, rejected, and recorded from the check`, `the agent's answer is right after all: nothing is rejected, by the first ruling or by the second`, `a ruling whose rejection failed is finished later, and never sent twice`; B |
| 22 | I `a wrong one: compared beside the email, confirmed, rejected, and recorded from the check`, `not a bill to record: asked first, ruled on, rejected, and the bill can still be recorded`, `another rejected email offers an empty form` |
| 24, the gate | G; B; `scripts/check_invoice_checks.sh`; `scripts/check_prod.sh` |

The server's tests, by the criterion each names, in `server/agents/tests/` where no folder is given:

| Criterion | Its tests |
|---|---|
| 1 | `test_invoice_checks_tables.py` |
| 2 | `server/actions/tests/test_draw.py` |
| 3, 4, 5 | `test_invoice_checks_draw.py`; 5 also `test_invoice_checks_rule.py` |
| 6, 7, 8 | `test_invoice_checks_commands.py`; 7 also `test_invoice_checks_rule.py` |
| 9 | `test_invoice_checks_commit.py` |
| 10 | `test_invoice_checks_rule.py` |
| 11 | `test_bound.py` |
| 12, 13 | `test_invoice_checks_commands.py`, `test_track_record_api.py` |
| 14, 15, 16, 20, 23 | `test_track_record_api.py` |
| 17, 18, 26 | `test_invoice_checks_cover.py` |
| 24 | `server/world/tests/test_invoice_checks_demo.py` |
| 25 | `test_measured.py` |
| 27, 28, the measurement's | `test_invoice_permission.py` |

## What the review of the screens changed

Each has a test. The numbers of the first column are the review's; 5 is the server's, and the page draws it.

| Finding | Its tests |
|---|---|
| 1 | I `a question left open is closed when another person has ruled` |
| 2 | I `not a bill to record: asked first, ruled on, rejected, and the bill can still be recorded` |
| 3 | I `saved, and the email could not be read: said, nothing more sent, and then gone on with`, `no answer, and the email could not be read: nothing more is sent until it is` |
| 4 | G `on a small window the email beside a check begins with its text`; I `an answer found wrong has no ticks, and the email beside a check can be reached`; I `an email longer than its card says so, at both steps`; I `an email that fits its card says nothing of its length`; B |
| 5, 6 | R `what would have gone wrong is a list, and not a rate`, `what became of the proposals stands last, folded, and is no proof` |
| 7 | I `a refusal says what is the matter, and the email is read again`, `an unread command is said in its own words`, `a name that is no vendor and an amount that is none send nothing` |
| 8 | I `an answer found wrong has no ticks, and the email beside a check can be reached` |
| 9 | R `the bound never stands without its count, and nothing checked says so` |
| 10 | R `a failed second reading keeps what the page had` |
| 11 | G `on a small window the email beside a check begins with its text`; B |
| Tests that were missing | I `a double press sends one check and one ruling, and the counts are asked again`, `another association empties the account`, `another email is opened during a question and during a ruling`, `of two vendors alike but for their letters neither is taken` |
| The Audit log | `web/src/pages/AuditLog.test.tsx`, `an entry of a bill to check says that it is shown after the check, on the page and in the file`; B |


## Where the screens now differ from the spec

The spec is kept as it was approved. Since then:

- The pages say "picked for a check", and nothing of chance: the bills of the demo were chosen by hand, and no field says how a bill was drawn.
- "The agent's answer is right" and "The agent's answer is wrong" stand for "The agent's is right" and "The agent's is wrong".
- "This is not a bill to record" asks first, always, and says that it is final. After it the bill can still be recorded by hand, from an empty form.
- The bills of the demo's stand-in are counted apart from the model's, in what would have gone wrong and in what became of the proposals.
- A bill that a person reported had been recorded, and the page says so.
- An audit entry of a bill that is still to be checked comes without what it holds, and the Audit log says "Shown after the check".

## What the merge changed

The spec was written against 79 demo steps and 13 kinds of proposal. Main moved first, so:

- The demo step is the 82nd, not the 80th. `load_demo --steps 81` loads what a copy held before it.
- There are 14 kinds of proposal. The Onboarding agent's `record_association_rules` is the 14th: the counts of the kinds must add up to the agents' cards, and its card counts them. No model reads the documents yet, so it has no version in use.
- `CONTROL_COMMANDS` holds 24 names, three of them this piece's.
- The browser file of the checks runs after the inbox's, as it must, and before onboarding's, whose own test says that it is the last.
- The architectural agent's two passed measurements are in `server/agents/measured.py`.
- The step no longer fails where a visitor of a hosted copy marked `vendor-002` inactive, changed its address or turned `record_vendor_invoice` off before the step first ran there. It says so in one line and ends well; `scripts/check_invoice_checks.sh` and `scripts/check_prod.sh` hold the three bills of a fresh world. The spec asked it to fail, and is corrected.
- With `record_vendor_invoice` at `auto` the runner stopped even where every email was coded, so a visitor who set it failed every later release at `seed_invoice_inbox`. An email that is coded is now passed over before the level is looked at, and the two steps of the inbox take in and read nothing at `auto` and say so. The stop before an email that has no coding is as it was.
- `test_invoice_checks_cover.py` compared the times of rows that are written with the clock, and the id of an agent that each answer created anew. It now compares the order of those times, and creates the agent first. No reading told anything of the answer.

## Still to do

The two gates, below.

## The Audit log with an association chosen, on the full world

`EXPLAIN ANALYZE` as the app role with the company set, on 27,025 entries with three bills covered, a page of 50, the third of three runs:

| The list | Estimated cost | Time | JIT |
|---|---:|---:|---|
| The most entries, 2,655: with no condition | 1,961 | 1.5 ms | no |
| The same, with the condition as first written | 3,788,421 | 315 ms | yes |
| The same, as it is now | 2,715 | 1.9 ms | no |
| The fewest, 76: with no condition | 1,873 | 1.9 ms | no |
| The same, with the condition as first written | 3,788,398 | 311 ms | yes |
| The same, as it is now | 2,670 | 1.7 ms | no |

As first written, `entry_is_covered` looked for a covered bill once more at every entry, and the planner priced it so and compiled the statement, which took nearly all of the time. It now asks for one of a list that is worked out once, still inside the one statement. For each of the 50 associations the two conditions gave the same ids, 17,728 in all, and left out the same three. `covered_proposals` had the same shape over the proposals, 543 of them, and was changed with it: 0.4 ms before and 0.2 after. No other statement of Track record, Work, the agent runs, the inbox, an email, the proposals, the Audit log or the agents' records was compiled, each asked once as an accountant.

## The gates

| What | Result |
|---|---|
| Biome, `tsc` and Vitest, on `590a6d6` with this piece laid over it and types written by hand from the server's description | Pass: 1,861 tests in 134 files, no warning |
| The schema exported and the types made from it, as `make types` does, on the merged tree | Pass: the hand-written types are gone |
| Biome, `tsc` and Vitest, on the merged tree | Pass: 2,118 tests in 152 files |
| The server's tests in 4 workers, as `make test` runs them, on the merged tree | Pass: 9,587, of them 98 one after another, in 1,616 seconds |
| `scripts/check_invoice_checks.sh` | Pass, run by itself on the loaded demo: three bills are picked |
| `playwright.invoice-checks.config.ts` | Pass, run by itself on a copy of the loaded demo: 1 of 1, after its own faults were corrected |
| With `v3` in use: the server's tests in 6 workers | 9,495 of 9,497 passed side by side in 1,281 seconds. The two that failed ran the version in use on `holdout-a` and expected a refusal, and that is now the one run the permission names. They name the versions they refuse, and pass; the 98 that run one after another pass |
| With `v3` in use: Biome, `tsc` and Vitest | Pass: 2,119 tests in 152 files |
| With `v3` in use: the script and the browser file of the checks, `zz-look.spec.ts` and `zz-names-and-records.spec.ts` | Pass, run by themselves on a copy of the loaded demo with the measurement's own rows taken out |
| `make check` and `make check-prod` | TODO-RUN |

## What was seen at 390 by 844

Drawn with stubbed answers at 1440 by 960 and at 390 by 844: nothing moves the page sideways. On the running product the same, for the form of the check, the two answers and Track record. The browser file holds that nothing moves sideways and that each target is at least 44 pixels high.
