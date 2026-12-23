# Progress: the reserve fund planner

Spec: `docs/specs/f1-reserve-fund-planner.md`. Built in two halves, the server's and the screens', against one contract. They were joined on `ffaee3c`, the commit of the insurance a vendor must carry, and merged again onto `eb14a0d`, which adds an association with its documents and its rule sheet. What only the two full checks could give was filled in by the commit after them.

## What it does

The page **Reserve plan** of an association shows its reserve fund year by year, from a closed month and from what a person types, with raising dues, a special assessment and waiting side by side. A plan is saved under a name, opened at its own address and printed. No model is called and nothing is posted.

## Where the screens stand

| What | Where |
|---|---|
| Every sentence | `web/src/pages/reserve-plan/planWords.ts` |
| What is sent of what was typed | `typed.ts`, beside it |
| The form, the plan, the drawing, the page | `PlanForm.tsx`, `PlanSheet.tsx`, `FundLines.tsx`, `ReservePlan.tsx` |
| The one example both halves are held to | `server/reserves/tests/plan_example.json`, which the screens' tests read |
| The browser file, last in its folder | `web/e2e/zzz-reserve-plan.spec.ts`, held by `web/src/reservePlanFiles.test.ts` |

## Where it departs from the spec

- The table of what each option asks has a row more than the founder's: **The plan counts**, the amount a raise or a special assessment brings in.
- Each option's own answer stands after "None of these is recommended", in the sentences of the first answer. "The least that keeps every year at or above" stands under each option it is true of, and not once for all.
- The saved plans are not listed while the form is open: a press on a name would lose what was typed.
- `web/src/pages/Work.tsx` is not changed: a proposal of this command leads to the Audit log, as the server's target says.

## The criteria of the screens

W is `planWords.test.ts`, T `typed.test.ts`, S `PlanSheet.test.tsx`, F `PlanForm.test.tsx`, P `ReservePlan.test.tsx` and Y `styles.test.ts`, of `web/src/pages/reserve-plan/`.

| Criterion | Its tests |
|---|---|
| 11, its words | W `the money of a year` |
| 15, its sentences | S `the homes' parts, and why there are none` |
| 27 | W; Y `no file of the page advises` |
| 28 | T `a percent becomes hundredths from its text`, `the form opens empty, and an empty rate is not sent`; F `nothing is sent while a rate is empty or no percent` |
| 29 | S `figures that do not agree are each drawn as they were sent`; Y `no file of the page works out an amount` |
| 30 | F `a plan is saved under a name, as it was worked out` |
| 31 | S `a name that holds markup is drawn as text`; P `the list holds the plans, and marks the one that is open`, `a saved plan has its name, its version, Print and Close`; `web/src/things.test.tsx` |
| 32 | S `the drawing is hidden, and the table holds what it shows`, `the %s drawing puts each amount at its height` |
| 33 | T `a source asks which year's dollars, and only a source does`; F `a source asks which year's dollars, with nothing chosen`; S `a cost shows its basis and its source, and a section its own words` |
| 34 | Y `on paper the form, the list and the buttons are left out`; the browser file |

## To be filled in by a run

- On `d76fd2e`, 2026-12-22: `make check` exit 0 at 16:18:38 and `make check-prod` exit 0 at 16:21:45; the two began at 15:42.
- Done on 2026-12-22, before the commit: the whole of `web/e2e` on a freshly loaded world, 117 tests passed, `zzz-reserve-plan.spec.ts` the last of them; and a look at the photographs `132` and `133`, at 1440, 1100 and 390 wide.
- The demo prints `load_demo: all 81 steps ran`. The step left 1 audit entry when the hosted demo loaded it.
- 7,331 server tests, 2,078 web tests and 117 browser tests of the main run.

## What the review found

An independent review on 2026-12-22 worked 2,500 random plans out a second time and found no difference, and no fault in the money, the rules or the merge. One remark is open: that the demo's plan takes its study's costs as 2023 prices is said among the assumptions and not beside the first answer.

The files `zz-association-in-view.spec.ts` and `zz-navigation.spec.ts` fail when they are run without the files before them: they open a board packet that `board-packet.spec.ts` makes, and count what the earlier files leave waiting. Run the folder whole.

## Counts, by reading

On `eb14a0d`, each worked out from the files and held by a test where one counts it.

| What | Count |
|---|---|
| Commands registered; names in `web/src/commands.ts`; phrases | 90; 96; 192 |
| Commands with `agent_may_execute = False` | 49 |
| State words | 119 |
| Kinds of thing | 25 |
| Steps of the demo | 81, the plan the last |
| Tabs of an association | 11 |
| Server test files, `tests/` folders and `def test_` | 484, 21 and 3,914 |
| Web test files; browser files | 149; 43, of them 31 in `web/e2e` |
| Browser runs, unchanged | 13 |
| Photographs of this piece | `132` and `133` |
