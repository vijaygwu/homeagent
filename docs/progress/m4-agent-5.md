# M4 agent 5, first piece: the close desk, progress

Spec: `docs/specs/m4-5-1-close-desk.md`. Branch: `m4-5-1-close-desk`, cut from `main` at `beb450b`. Built in its own worktree and Compose project (`homeagent-m4-5-1`). Choices the spec left open are in `docs/decision-logs/0053-m4-5-1-choices.md`.

This piece calls no model. The worktree's `.env` holds no API key, `ANTHROPIC_API_KEY` was exported empty in every shell, and nothing looked for a key.

**State: in progress.** The server side is built and tested. The page, the scripts, the demo's steps, the gates and the deliberate breaks are still to come. This file is brought up to date as each lands.

## Steps

- 2026-11-28: Read the brief, `CLAUDE.md`, the spec twice, decision log `0050`, the board report agent's spec, its decision log `0046` and its progress file (its first 275 lines in full, the rest by its headings), and the code the spec cites: all of `server/actions/`, the ledger's `close_period`, the four bank commands, `bank.py`, `status.py`, `bank_problems` of `checks.py`, the bank's endpoints of `api.py`, all of `server/world/replay.py` and `demo.py`, `load_demo`, `reconcile_month`, `close_month`, `adopt_world_budget`, `replay_events`, the board report agent's runner, command, table, migration, endpoint and its two management commands, `server/conftest.py`, `test_fence.py`, the `Makefile`, the seven scripts, `docker-compose.yml`, `web/playwright.config.ts`, `Shell.tsx`, `App.tsx`, `Bank.tsx` and `BoardReports.tsx`. Of the specs `m1-7`, `m1-4`, `m1-5`, `h2` and `d1`, the parts this piece touches were read, not every line: `m1-7` from "Rule 9, in figures" to "Replay", and `d1` from "Proposed Change" to its rules.
- 2026-11-28: `close_conditions` in `server/ledger/commands/close_period.py`, and the handler reading its four checks from it. The 28 existing tests of `test_close.py`, `test_bank_close.py` and `test_close_real_commit.py` passed unchanged before anything else was written.
- 2026-11-28: The month's sheet (`server/agents/close_sheet.py`), the table `ClosePreparation` with `server/agents/migrations/0005_close_desk.py`, written from Django's own draft of it, `log_close_preparation`, added to `CONTROL_COMMANDS`, the runner (`server/agents/close.py`) with `prepare_closes` and `seed_close_desk`, `import_statements` in `server/world/replay.py` with its command, and the endpoint (`server/agents/close_api.py`) with its router.
- 2026-11-28: The fixture's one row, and the tests that list things one by one. See "Edits to existing tests".
- 2026-11-28: The server's tests: CD-1 in `server/ledger/tests/test_close_conditions.py`; CD-2 to CD-7 and CD-9 in `server/agents/tests/test_close_*.py`; CD-8 and CD-11 in `server/world/tests/test_close_desk_world.py`; CD-10 in `server/agents/tests/test_close_refused.py`.

## What is built, criterion by criterion

To be filled in at the end, with the test or command that proves each.

## Edits to existing tests

Every edit to an existing test, one per line, with its file, its line as the file is now, and its reason. "Named" means the spec's table "Shared files this piece may change" or its "Fixture" section names the file; "allowance" means the sentence under that table about a test that lists things one by one.

1. `server/conftest.py`, lines 651 to 666: `build_company` gained the one command of "Fixture", as its last: `log_close_preparation` as the system actor, for the second association's open February 2025, `needs_person`, `not_tied`, number 1, with four comment lines. Nothing else of the file changed: `CompanyData` has no new field and the fixture's docstring is as it was. Named: the Fixture section.
2. `server/tenancy/tests/test_fence.py`, line 34: the comment says 46 commands; lines 52 to 54: three comment lines; lines 59 and 60: `command_result` 45 becomes 46 and `audit_entry` 47 becomes 48; lines 141 to 145: `close_preparation` with 1, and its comment. Named.
3. `server/tenancy/tests/test_fence.py`, lines 252 to 255: `SAME_COMPANY_REFERENCES` gained the table's two references, with two comment lines. Named.
4. `server/world/tests/loading.py`, lines 179 and 180: `expected_counts()` gained `close_preparation` with 0, and one comment line. Named.
5. `server/actions/tests/world.py`, lines 325 to 352: `valid_payload` gained a branch for `log_close_preparation`, which makes an association with a ledger and returns a payload that logs a preparation of its open January 2025 that needs a person. Named: `server/actions/tests/`.
6. `server/actions/tests/test_agents.py`, line 271: the set in `test_agent_cannot_call_control_commands` gained `log_close_preparation`. Allowance: the control commands. Named: `server/actions/tests/`.
7. `server/actions/tests/test_registry.py`, lines 87 to 92: `test_control_commands_are_the_eight_named` is `test_control_commands_are_the_nine_named`, and its docstring says nine and names the command; line 102: the set gained `log_close_preparation`. Allowance: the control commands.
8. `server/actions/tests/test_permissions.py`, lines 92 to 95: `SYSTEM_ACTOR_FILES` gained `agents/close.py`, with three comment lines; lines 102 and 103: the docstring of `test_system_actor_is_built_only_by_the_loader_and_tests` names the file. Allowance: the files that may use the system actor.
9. `server/agents/tests/test_commands.py`, lines 39 and 40: `AGENT_ROLE_TABLE` gained the command with no role, and one comment line. Named, and allowance: the registered commands.
10. `server/agents/tests/test_commands.py`, lines 52 to 56: `test_registry_holds_exactly_the_six_agent_commands` is `test_registry_holds_exactly_the_seven_agent_commands`, and its docstring says seven commands and four that log; line 66: it asserts `log_close_preparation` among the control commands. Named, and allowance.
11. `server/agents/tests/test_commands.py`, line 96: the list of names in `test_agent_commands_register_at_start_up` gained the command, in the order the registry prints them. Named, and allowance.

The edits to the tests of the tabs, the routes and the demo's steps are added here as they are made.

No assertion was removed or made weaker, no test was skipped or deleted, no lint rule, timeout or threshold was changed, and no suppression was added.

## Deviations

1. Once, early in the run, a shell line piped an empty here-document into `python3` on the host, by mistake, against the brief's rule that every Python command runs in a Compose service. The interpreter was given no code: it read nothing, wrote nothing and reached nothing. Every other Python and Node command of the build ran in a service.

More are added here as they arise.

## Where the code differed from the spec's "Current State"

To be filled in.

## Deliberate breaks

To be filled in.

## The gates

To be filled in.

## The photographs

To be filled in.

## Not verified

To be filled in.

## Text proposed for `CLAUDE.md`

To be filled in.
