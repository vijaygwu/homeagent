# 0034: no autovacuum in the test database

Date: 2026-11-27
Decided by: the founder, on the measurements of the founder's session below. The build of M1 child 9 raised the question and suggested the remedy.

## Decision

`scripts/test_db.sh` switches autovacuum off for every table of `homeagent_test`, once the migrations have made them: `ALTER TABLE … SET (autovacuum_enabled = false)` for each table of the `public` schema. Nothing else changes. The development database keeps autovacuum, and so does any database a host runs.

## Why

The build of M1 child 9 found that one of its tests, `test_small_world_year_end`, took 85 to 102 seconds on its own and up to 510 seconds inside a whole run. It saw the cause in the test database and not in its own code: after autovacuum had come by in the middle of a run, the planner's figures for the tables said they held pages and no rows, and the statements of the long tests were planned badly from then on. Most tests fill the tables inside a transaction that is rolled back, so what autovacuum finds committed is nearly nothing.

The founder's session measured it on 2026-11-27, on the founder's laptop:

| What was run | Autovacuum on | Autovacuum off |
|---|---|---|
| `world/tests/test_prove_years.py` on a test database just built, twice each | 116 s and 115 s | 119 s and 116 s |
| The same file after five other test files had used the database | 335 s | 61 s |
| The whole pytest suite on `main` at `8d28cfe`, 1,433 tests | 1,743 s, inside the gate of that commit | 1,265 s, run alone |
| The whole pytest suite inside the gate on `main`, 1,495 tests: at `09d1907` without the change and at `6343091` with it | 1,766 s | 1,453 s |
| `make check` as a whole, at those two commits | 2,016 s | 1,701 s |

Every test passed in every run. The two figures of the third row were not taken the same way, one inside `make check` and one alone. The last two rows were, on the same code but for this change: the gate is about five minutes shorter.

With autovacuum off the planner has no statistics for these tables and uses its defaults. That is no model of a real database, and no test here depends on a plan: the tests check answers, and the one that counts statements, `test_statement_is_one_query`, counts them and does not read a plan.

Two other remedies were not taken. Leaving it meant a gate that is sometimes ten minutes longer, on a laptop that runs it many times a day. Rewriting the statements' SQL to be less sensitive would have changed queries the product runs for the sake of a test database.

## Revisit

- If a test is ever written that depends on a plan, on table statistics or on autovacuum itself.
- If the gate moves to a machine where the figures above do not hold.
