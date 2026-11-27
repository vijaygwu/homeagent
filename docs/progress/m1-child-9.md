# M1 child 9: year end and all 24 months, progress

Spec: `docs/specs/m1-9-year-end.md`. Branch: `m1-9-year-end`, cut from `main` at `817204a`. Built in its own worktree and Compose project (`homeagent-m1-9`), at the same time as `m2-1-governing-documents` and `m3-2-board-packet`, whose worktrees and branches were not read.

## Steps

- 2026-11-26: Read `CLAUDE.md`, the spec twice, the parent with its second, third and fourth slice and rules 7 to 12, the M0 parent's rules 1 to 6 and conventions, decision log 0029, the specs of children 7 and 8, `docs/progress/m1-child-8.md`, and the code the spec cites: `server/ledger/` (models, the commands that set a ledger up, close a month, adopt a budget, post and reverse a general entry, `posting.py`, the checks, the statements, migrations 0001 to 0006), `server/actions/` (registry, execute, the API's status codes), `server/world/` (the replay, both oracles, `verify_ledger`, `verify_statements` and the four small management commands), the fixture, the fence test, the registry test and the test helpers. The spec's "Current State" holds on `817204a`.
- 2026-11-26: Before anything was changed, on `817204a` with a clean tree: the 26 balances of `assoc-001` at each of the twelve month ends of 2025 were computed by the unchanged `world.oracle.expected` on the full world for seed 1 and kept, to be written into the test of L9-17.
- 2026-11-26: The oracles' year end. `server/world/oracle.py`: `expected` takes what the years before the year of `through` earned and spent out of the revenue and expense balances and puts it into the balance of its fund, and `expected_year_end` gives the lines of one year's closing entry. `server/world/oracle_statements.py`: `prior_years_net` is zero for both funds for every month. Run on the generated worlds before anything else existed, the two give every figure of both tables under "What the founder should see" and the company's four totals on their first run, no fund of any of the 50 associations has a loss in either year, the money events are 128,462 and 121,689 (`assoc-001`: 8,153 and 7,784; small scale: 6,314 and 5,800; `assoc-002` at small scale: 1,242 in 2025 and 241 in January 2026), and the 312 pinned balances of 2025 are unchanged. 4 pytest tests in `world/tests/test_oracle_year_end.py` (L9-17), and the one edit to `test_oracle_statements.py` that "Fixture" names.

## Deviations

Choices the spec left open are in `docs/decision-logs/0030`.

## Edits beyond the tables

Every edit to an existing test, validator, timeout, threshold, snapshot or suppression, one per line, with its reason. "Named" means the spec's table "Shared files this child may change" or its "Fixture" section names the edit.

1. `server/world/tests/test_oracle_statements.py`, `test_the_second_oracle_keeps_associations_and_years_apart`: for `2026-01` of its hand-written world it expected a `prior_years_net` of 39,925 and 7,223; it expects zero for both funds, and two assertions were added beside it: the two fund balance roles of `position` hold 100,000 + 39,925 and 50,000 + 7,223. Its docstring's last clause, which said the earlier year is each fund's result of earlier years, says that the year is taken to be closed and its result is in the fund balance accounts; a comment above the three assertions says the same. Named: the fifth of the five edits under "Fixture". The docstring and the comment are not named there: they would otherwise state what the test no longer asserts.

## Measured times

## Text proposed for `CLAUDE.md`
