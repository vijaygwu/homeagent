# M1 child 8: budgets and statements, progress

Spec: `docs/specs/m1-8-budgets-statements.md`. Branch: `m1-8-budgets-statements`, cut from `main` at `0b4862e`. Built in its own worktree and Compose project (`homeagent-m1-8`), at the same time as `m4-1-invoice-agent` and `m3-1-owner-portal`, whose worktrees and branches were not read.

## Steps

- 2026-11-26: Read `CLAUDE.md`, the spec, the parent with its second and third slice and rules 7 to 12, the M0 parent's rules 1 to 6 and conventions, decision log 0026, the specs of children 6 and 7, the section of child 7 in `docs/progress/m1.md`, and the code the spec cites: `server/ledger/` (models, the read endpoints, the checks, the commands, migrations 0004 and 0005), `server/actions/` (registry, execute, the autonomy command, approval of a proposal), `server/world/` (the oracle, the replay, `verify_ledger`, the generator's money), the fixture and the fence test, and the trial balance, bank and associations pages. The spec's "Current State" holds on `0b4862e`.
- 2026-11-26: The second oracle, `server/world/oracle_statements.py`, was written first and run on the generated full world before anything else existed. For `assoc-001`, January and February 2025, it gives every figure of the spec's three tables under "What the founder should see" and the budget figures above them, on its first run: the twelve rows of the income statement, the four rows of the balance sheet with "Results of earlier years" at zero and every fund in balance, the two rows of the age table, Pool, Plumbing and Paving for January, and the yearly budget totals.
- 2026-11-26: Two models, `Budget` and `BudgetLine`, and `server/ledger/migrations/0006_budget.py`: the two tables with their unique keys, the wider key on `ledger_budget`, the references that keep a line inside its budget's association and year, the checks, the append-only triggers on child 2's `ledger_append_only()`, the revoke and the fence. `dependencies` and `operations` are tuples.
- 2026-11-26: `adopt_budget` in `server/ledger/commands/adopt_budget.py`, registered when the app is ready, with `agent_may_execute = False`. `build_company` adopts a budget for the first association as its last command; `FENCED_TABLES`, `SAME_COMPANY_REFERENCES`, `expected_counts()` and the registry tables were edited as the spec's tables allow.
- 2026-11-26: `budget_problems` in `server/ledger/checks.py`, apart from the five checks the close runs. 27 pytest tests of the budget, counting each parametrized case: 14 on the command in process and over HTTP (`test_budget_commands.py`, L8-1 to L8-4 and L8-6), 1 that really commits (`test_budget_real_commit.py`, L8-5), 8 on the two tables by raw SQL (`test_budget_tables.py`, L8-7) and 4 on the check (`test_budget_checks.py`, L8-8). All 27 passed on their first run.

## Deviations

Choices the spec left open are in `docs/decision-logs/0027`.

## Edits beyond the tables

Every edit to an existing test, validator, timeout, threshold, snapshot or suppression, one per line, with its reason. "Named" means the spec's table "Shared files this child may change" or its "Fixture" section names the edit.

1. `server/conftest.py`, `build_company`: one more command at its end, `adopt_budget` for the first association (2025-01, adopted 2025-01-01, assessments at 100,000 and landscaping at 50,000 in each month), and three lines added to the docstring of `two_companies`. Named: the Fixture section.
2. `server/tenancy/tests/test_fence.py`, `FENCED_TABLES`: `ledger_budget` with 1 and `ledger_budget_line` with 24 added; `command_result` 33 to 34 and `audit_entry` 34 to 35; the comment above them says 34 commands. Named: the Fixture section.
3. `server/tenancy/tests/test_fence.py`, `SAME_COMPANY_REFERENCES`: the four references of the two tables added. Not named by this spec; allowed by the parent's table ("New same-company references added where the test lists them"). Reason: the table lists every reference between fenced tables (0027, item 2).
4. `server/world/tests/loading.py`, `expected_counts()`: both tables added with 0. Named: the Fixture section.
5. `server/ledger/tests/test_registry.py`: `LEDGER_ROLE_TABLE`, `LEDGER_MOVES_MONEY` and `LEDGER_AGENT_MAY_NOT_EXECUTE` gained `adopt_budget`; `CROSS_COMPANY` gained five builders for it, with the helper `_budget_payload`; `calls == 33` became `calls == 38`; the comment above `LEDGER_AGENT_MAY_NOT_EXECUTE` gained the second reason. Named: the table's row for the file.
6. `server/ledger/tests/test_registry.py`: the docstrings of `test_registry_holds_exactly_the_ledger_commands` and `test_ledger_commands_register_at_start_up` say "seventeen" where they said "sixteen", and the comment above `LEDGER_ROLE_TABLE` names this spec. Not named. Reason: the ledger now registers seventeen commands, and the docstrings would otherwise state a wrong count (0027, item 1).

No assertion was removed or made weaker. No suppression pragma, no lint rule, no timeout and no threshold was changed.

## Text proposed for `CLAUDE.md`

`CLAUDE.md` is changed only by the founder's session. The text is added at the end of the build.
