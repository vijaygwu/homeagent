# M1 child 9: year end and all 24 months, version 1

Parent: `docs/specs/m1-ledger.md`, including its "Second slice", "Third slice" and "Fourth slice". Branch: `m1-9-year-end`, cut from the commit of `main` that holds this spec, the parent's "Fourth slice" and `docs/decision-logs/0029`. Depends on child 8 merged, which it is. It does not depend on `m2-1-governing-documents` or on `m3-2-board-packet`, which are built at the same time, and uses nothing from either.

The founder's session makes the worktree and its `.env`, with a Compose project name and three ports of its own. Do not change them, and never run a Compose command against another project: `make check` and `make check-years` wipe the database of the project they run in.

## Context

The books can bill, pay, reconcile and close a month, and every month of 2025 closes for the three associations tried. They stop there. A ledger has twelve months and no way to get a thirteenth, so the first charge of January 2026 is refused. And revenue and expenses are never carried into the fund balances, so a balance sheet shows every earlier year's result as a figure of its own for ever.

This child adds the two things a year end needs: opening the next twelve months, and closing a fiscal year, which carries its revenue less its expenses into each fund's balance. It then proves the plan's success line for M1: the whole made-up company, 50 associations, closes all 24 months with the trial balance tying to the cent and every bank reconciliation clearing.

It adds no page. A year is opened and closed through commands, as a month is closed today.

## Current State

Verified 2026-11-26 on the code of `main` at `f31ed3b`, to be re-read before starting:

- `set_up_ledger` creates twelve months and nothing creates more (`PERIODS_CREATED`, `server/ledger/commands/set_up_ledger.py:22`). `month_spans` in the same file gives the first and last day of consecutive months.
- `close_period` (`server/ledger/commands/close_period.py:119`) locks the period, refuses `earlier_period_open` when an earlier month is open, runs the five checks, requires each bank account's reconciliation, stores one `PeriodBalance` per account and locks the month. A closed month never reopens.
- A journal entry has a `kind`, one of the ten of `ENTRY_KINDS` (`server/ledger/models.py:31`), kept by the check `journal_entry_kind_check`. `reverse_journal_entry` reverses only an entry of kind `general` (`server/ledger/commands/reverse_journal_entry.py:76`). `post_journal_entry` refuses an account of another association and an account with a subledger, and no other kind of account, so a general entry may name a fund balance account today.
- Each fund has one account of type `equity`: `3000` "Operating fund balance" and `3500` "Replacement fund balance", roles `operating_fund_balance` and `reserve_fund_balance` (`server/ledger/chart.py:73`, `:139`).
- The balance sheet (`server/ledger/statements.py:142`, `:415`) shows a fund's balance in three parts: the fund balance accounts, `prior_years_net_cents` (revenue less expenses dated before the fiscal year) and `net_income_ytd_cents`. The income statement (`:88`) sums the lines dated from the fiscal year's first day to the month's last. Neither looks at an entry's kind.
- The trial balance is computed from the journal lines for open and closed months alike (`server/ledger/api.py:285`).
- The replay (`server/world/replay.py:416`) sets a ledger up from `FIRST_PERIOD = "2025-01"` (`:77`) and records the money events dated on or before a day. `reconcile_month`, `close_month` and `adopt_world_budget` (`:560`, `:756`, `:774`) do one month's or one year's step each, and each has a management command.
- The first oracle (`server/world/oracle.py:137`) gives every account's balance as of a date from the events alone. Its revenue and expense balances add up from the first event for ever. The second (`server/world/oracle_statements.py:266`) takes the fiscal year to be the calendar year and gives each fund's result before the year and in it. It imports `Json` and `expected` from the first and takes its asset, liability and fund balance figures from it; a test fixes its imports (`server/world/tests/test_oracle_statements.py:599`).
- `verify_ledger` and `verify_statements` are management commands that read `world.json` and `events.jsonl` each time they run. Their checks are already functions that take what was read: `ledger_checks` (`server/world/management/commands/verify_ledger.py:132`) and `statement_checks` (`verify_statements.py:440`). For `assoc-001`, `assoc-005` and `assoc-041` at full scale they are 52 and 36 checks for every month of 2025. `scripts/check_month_close.sh` runs the two commands for January and February 2025 of `assoc-001`.
- `replay`, `reconcile_month`, `close_month` and `adopt_world_budget` each read `world.json` again, and the first two scan `events.jsonl`, which is 65 MB at full scale. A replay's report counts `commands_issued` from the first event on every run and `commands_executed` for what the run added. A second `reconcile_month` of a month is all replays except its two `match_bank_statement` calls, whose idempotency key holds counts read at the time of the call: they run again and match nothing (`server/world/tests/test_replay_bank.py:225`).
- Every association of the world has `fiscal_year_start_month` 1 (`server/world/params.py:89`). Of the 50 at full scale for seed 1, 35 bill monthly, 10 quarterly and 5 once a year. The world's events cover 2025-01-01 to 2026-12-31: 128,462 money events dated in 2025 and 121,689 in 2026, 2,400 bank statements, and 2,400 fees and interest lines.
- An experiment of the founder's session on 2026-11-26, on a fresh database: `assoc-001` (monthly), `assoc-005` (quarterly) and `assoc-041` (once a year) were each replayed through 2025-12-31 (8,156, 3,009 and 1,269 commands, in 64, 17 and 7 seconds), the budget adopted, and each of the twelve months reconciled, closed and verified with `verify_ledger` and `verify_statements`. All 36 months passed every check. A replay through 2026-01-31 then stopped at the first charge of 2026: `bill_assessment ended rejected_invalid (no_period)`.
- The fixture (`server/conftest.py:148`) builds two associations per company with the default fiscal year. The second has a ledger from `2025-01` with one bank account, and its January is reconciled and closed. `server/tenancy/tests/test_fence.py:23` lists every fenced table with the number of rows the fixture leaves in it per company.

## Decisions made by the founder on 2026-11-26

| Decision | Choice |
|---|---|
| What is built | Year end, and the proof that the whole made-up company closes all 24 months, as one piece. |
| Where the proof for all 50 associations runs | In a check of its own, `make check-years`, which the founder's session runs before it merges anything that touches the books. It is not part of `make check`. |
| How it is built | In its own worktree, at the same time as the governing documents and the board packet. |

Design decisions that follow. The reasons are in `docs/decision-logs/0029`:

| Area | Decision |
|---|---|
| Opening months | `open_next_year` adds the twelve calendar months after a ledger's last month. It may be called while months of the current year are still open, because January's charges are billed before December is closed. No more than 24 months are ever open at once. |
| Closing a year | `close_fiscal_year` posts one entry that brings every revenue and expense account to zero as of the year's last day, against the fund balance account of the same fund, and records that the year is closed. Years close in order, and a closed year never reopens. |
| The entry's date | The first day of the next fiscal year, and its kind is `year_end`. Every month of the year being closed is already locked, and nothing posts into a closed month (ledger rule 5), so the entry cannot be dated in it. It is the first entry of the new year and carries the old year's result forward. |
| What forces the order | The first month of a fiscal year does not close until the year before it is closed. So the entry's month is always open when the entry is posted. |
| Statements | A line of a `year_end` entry counts as before the fiscal year it is dated in. So closing a year changes no statement of that year or of an earlier one, and in a later one it moves the earlier years' result out of `prior_years_net_cents` and into the fund balance account. No total moves. The trial balance shows the entry in the month it is dated, as it shows every entry. |
| Who closes | An admin or an accountant. An agent may propose closing a year and no more, whatever level is set: it cannot be undone, and it is the accountant's sign-off on the year. An agent may open months at the level `auto`, as it may close a month. |
| A prior-period adjustment | A general journal entry in the open year that names a fund balance account. `post_journal_entry` already allows it. This child proves that it changes the fund balance and not the new year's result, and adds no command for it. |
| The oracles | Both expect every fiscal year that ended before the date asked about to be closed. Nothing is read from the database to decide it. |
| Proof at full scale | All 50 associations, both years, in `make check-years`. In `make check`: one association of the small world through one year end and one month more, inside pytest, run by the same function the long check runs. The merge check grows by some minutes; how many is not promised here, and the growth of `make test` is measured and reported. |

## Proposed Change

One table, two commands, one refusal added to `close_period`, one check, a rule in two statements, the oracles' year end, four management commands, and one long check.

### Table

In `server/ledger/migrations/0007_year_end.py`. Same base columns, fence with `FORCE`, `UNIQUE (company_id, id)` and two-column same-company constraints as the other ledger tables. Append-only like `ledger_budget`: the app role has `SELECT, INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role, with the text `ledger_fiscal_year_close is append-only`. In the model every reference is `PROTECT`.

**`ledger_fiscal_year_close`**: an association closed a fiscal year.

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | same-company reference to `association` |
| `first_month` | date | the first day of the fiscal year's first month; the day is 1 |
| `last_day` | date | the day before the same day one year later: `first_month + 1 year - 1 day` |
| `closing_entry_id` | uuid, null | `(company_id, association_id, closing_entry_id)` references `journal_entry`; null when the year had nothing to close |
| `closed_by_type`, `closed_by_id` | text, uuid | as `adopted_by` on `ledger_budget` |

Unique: `(company_id, association_id, first_month)`, and `closing_entry_id` where it is not null. The row's `created_at` is when the year was closed.

The same migration adds `year_end` to the kinds `journal_entry_kind_check` allows, and to `ENTRY_KINDS`.

### The commands

**`open_next_year`**, in `server/ledger/commands/open_next_year.py`. Roles `admin`, `accountant`. It does not set `moves_money` and leaves `agent_may_execute` as it is by default.

Payload: `{association_id, first_period: Month}`. `first_period` is the month the caller expects to be the first new one, so that two callers who each mean "the next year" cannot open two. It follows the rule `set_up_ledger` has: a month after `2099-01` ends `validation_error`.

`references` names the association. `association_of` returns it.

1. Lock the association row with `select_for_update(no_key=True)`, as `set_up_ledger` does, so that two calls take turns.
2. `not_set_up` if the association has no ledger.
3. `not_next` if `first_period` is not the month after the association's latest period.
4. `too_many_open` if more than twelve of the association's periods are open.
5. Insert the twelve months from `first_period`, open.

Result: `{first_period_id, periods_created}`, where `periods_created` is 12.

**`close_fiscal_year`**, in `server/ledger/commands/close_fiscal_year.py`. Roles `admin`, `accountant`. It does not set `moves_money`. It sets `agent_may_execute = False`, with everything that follows from the flag for `adopt_budget`: `set_autonomy_level` refuses `auto` for it with `level_not_allowed`, a stored `auto` is read as `suggest` and ends `proposed`, and `off` ends `blocked_off`.

Payload: `{association_id, fiscal_year: Month}`. A fiscal year is named by its first month, as a budget's is.

`references` names the association. `association_of` returns it. In what follows `S` is the first day of `fiscal_year`, `E` the year's last day and `N` the day after `E`, which is the first day of the next fiscal year.

1. Lock the association row with `select_for_update(no_key=True)`.
2. `not_set_up` if the association has no ledger.
3. `not_fiscal_year_start` if the month number of `fiscal_year` is not the association's `fiscal_year_start_month`.
4. `year_already_closed` if the association has a `ledger_fiscal_year_close` row with `first_month` `S`.
5. `no_period` if the association has no period for the month of `E`. The books do not reach the end of that year, or begin after it.
6. `year_open` if any of the association's periods from `S` to `E` is open.
7. `next_year_not_open` if the association has no period for the month of `N`.
8. For every revenue and expense account of the association, add up the signed amounts of its lines whose entry is dated on or before `E`. Lines of earlier `year_end` entries are among them, which is what leaves only this year's result. For each account whose sum is not zero the entry gets one line of the opposite amount. For each fund whose lines so far do not add up to zero it gets one more line, on that fund's account of type `equity`, for the difference. The lines are in account code order. If no account has a sum, no entry is posted.
9. Post the entry with `post_entry`: dated `N`, kind `year_end`, memo `Close of fiscal year YYYY-MM` with the year's name, command name `close_fiscal_year`. `post_entry` finds the period of `N` and refuses a closed one with `period_closed`; rule 2a of `close_period` below keeps that from happening.
10. Insert the `ledger_fiscal_year_close` row with the caller as `closed_by`.

The command does not ask whether the year before is closed. It cannot be open: step 6 needs this year's first month closed, and rule 2a below closes that month only after the year before it. `year_end_problems` reports a gap all the same.

Result: `{fiscal_year_close_id, closing_entry_id, funds: [{code, net_cents}]}`. `closing_entry_id` is null when no entry was posted. `funds` holds every fund of the association in code order, and `net_cents` is the revenue less the expenses carried into that fund's balance: a signed whole number of cents, negative for a loss, zero for a fund with nothing to close.

**`close_period`** gains one refusal, between its steps 2 and 3:

2a. If the period's month number is the association's `fiscal_year_start_month`, and the association has a period before it, and no `ledger_fiscal_year_close` row of that association has the day before the period's first day as its `last_day`: `prior_year_open`.

Nothing else in `close_period` changes. The row is read after the period's lock is held.

New error codes, each answering 409 over HTTP: `not_next`, `too_many_open`, `year_already_closed`, `year_open`, `next_year_not_open`, and `prior_year_open`, which only `close_period` gives. `no_period`, `not_set_up`, `not_fiscal_year_start` and `period_closed` exist.

### The check

`year_end_problems(association_id) -> list[str]` in `server/ledger/checks.py`, beside `budget_problems`. It returns one line of text for each of these:

1. A `ledger_fiscal_year_close` row whose `closing_entry` is not of kind `year_end` or is not dated the day after the row's `last_day`. That it belongs to the row's association is kept by the database.
2. An entry of kind `year_end` that is no row's `closing_entry`.
3. A line of a `year_end` entry on an account whose type is not `revenue`, `expense` or `equity`.
4. For a row, a revenue or expense account whose lines dated on or before the row's `last_day`, together with its lines in the row's closing entry, do not add up to zero.
5. A row whose `first_month` is not the association's `fiscal_year_start_month`.
6. A row that is not the association's earliest and has no row ending the day before its `first_month`.

It is not one of the five checks `close_period` runs. The tests call it, and `verify_year_end` does.

### The two statements

In `server/ledger/statements.py`. The shape of both responses stays as it is, and so does the page.

- **Income statement.** A line of an entry of kind `year_end` is in no figure: not in the month's and not in the year's.
- **Balance sheet.** A line of an entry of kind `year_end` dated on or before the month's last day counts in the "before the fiscal year" sum of its account, whatever its date. A line of any other kind counts as today. So for a month of the year after a closed one, each revenue and expense account's "before" sum is zero, `prior_years_net_cents` is zero, and the fund balance account holds the earlier result. For a month of the closed year or before it, the entry is dated after the month's last day and is not counted at all.

Each function still runs exactly one SQL statement. The module's opening text and the docstring of `balance_sheet` say what a `year_end` line is. `receivables_aging` and `payables_aging` do not change.

### The world: replay, oracles and `verify_year_end`

`server/world/replay.py` gains two functions beside `close_month` and `adopt_world_budget`, each with a management command of the same name in `server/world/management/commands/`:

- `open_year(folder, association_key, first_period)` executes `open_next_year` as the system actor.
- `close_year(folder, association_key, year)` executes `close_fiscal_year` for the fiscal year `<year>-01`, also as the system actor, as `close_month` closes a month.

The keys are `idempotency_key(world, "open_next_year", "<association key>:<first period>")` and `idempotency_key(world, "close_fiscal_year", "<association key>:<year>")`, so a second run is a replay. Each prints one line in the three forms `adopt_world_budget` has, such as `assoc-001 2026-01: open_next_year ended executed`, the same with ` (replayed)`, and `assoc-001 2025: close_fiscal_year ended rejected_invalid (year_open)`, and exits 1 unless the command ended `executed`. Usage: `manage.py open_year --dir D --association A --first-period 2026-01` and `manage.py close_year --dir D --association A --year 2025`.

`replay` gains one keyword argument that names the report file, with today's file as the default, so that two replays running at once need never write one file.

**The first oracle**, `server/world/oracle.py`. `expected(world, events, association_key, through)` keeps its signature. With `Y` the calendar year of `through`: the revenue and the expenses of events dated before `Y`-01-01 are not in the revenue and expense balances. They are in the fund balance of their fund instead: `operating_fund_balance` and `reserve_fund_balance` each hold the opening amount plus that fund's revenue less its expenses of every earlier year. For a `through` in 2025 nothing changes, so every figure pinned for 2025 stays. A new function `expected_year_end(world, events, association_key, year)` returns the lines the closing entry of that calendar year should have, as signed cents by account role, with no role whose amount is zero: for each revenue and expense role the opposite of its balance from the year's events, and for each fund balance role the amount that brings its fund's lines to zero.

**The second oracle**, `server/world/oracle_statements.py`. `prior_years_net` is zero for both funds for every month: the world's first year has nothing before it, and every later year follows a closed one. The two fund balance roles of `position` already come from `expected`, so they follow the first oracle's new rule with no change here. The rest is unchanged, and its imports stay exactly those of today.

Both oracles still import nothing from `ledger`, `actions` or `django`.

One thing follows for the two verify commands. For a month of a year after the first they now expect the year before to be closed. `verify_ledger` already needs its month closed, which rule 2a allows only after that. `verify_statements`, which also checks an open month, fails for a month of 2026 until 2025 is closed. The text proposed for `CLAUDE.md` says so where it describes `verify_statements`.

**`verify_year_end`**, a management command: `manage.py verify_year_end --dir D --association A --year 2025`. Each of the six numbered items below is exactly one check, named in this order `year closed`, `closing entry`, `year-end problems`, `next January`, `December statements` and `December balances`. As `verify_ledger` does, it prints one line for every check, held or not, with the check's name. It exits 0 and ends with `A 2025: all 6 checks hold` when each holds, and otherwise exits 1. A check whose row, entry, period, statement or stored balances are not there fails and is printed; the command never raises for books that are not ready:

1. The association has one `ledger_fiscal_year_close` row for `<year>-01`, closed by the system actor.
2. Its closing entry is dated `<year+1>-01-01`, is of kind `year_end`, and its lines, by account role, are exactly those of `expected_year_end`.
3. `year_end_problems` returns nothing.
4. The balance sheet of `<year+1>-01`: each fund's `prior_years_net_cents` is zero, and each fund balance account's amount is the first oracle's balance of its role as of `<year+1>-01-01`, with the sign turned to the natural side.
5. The four statements of `<year>-12`, read now, after the close, still hold every check of `statement_checks`, and the balance sheet among them shows, for each fund, an `end_cents` equal to the fund balance account's amount of check 4: closing the year changed no statement of its last month, and the total did not move.
6. The stored `PeriodBalance` rows of `<year>-12` have closing balances equal to the first oracle's balances as of `<year>-12-31`: closing the year changed nothing in a closed month.

**`verify_ledger` and `verify_statements`** keep their arguments, their output, their exit codes and their checks: 52 and 36 for a month. `prove_years` calls `ledger_checks` and `statement_checks` with what it has read. Their existing tests pass unchanged.

### The proof: `prove_years` and `make check-years`

`manage.py prove_years --dir D (--association A | --shard I/N | --summary N) [--through YYYY-MM] [--expect-replay]`. With `--association` or `--shard` it runs everything below for one association, or for every association whose place in key order, counted from 1, leaves a remainder of `I mod N` when divided by `N`; a shard with no association writes an empty list and exits 0. For each association, in this order, stopping at the first step that fails:

1. `replay` through 2025-12-31, then `adopt_world_budget` for 2025.
2. For each month of 2025 in order: `reconcile_month`, `close_month`, the checks of `verify_ledger`, the checks of `verify_statements`.
3. `open_year` with 2026-01, then `adopt_world_budget` for 2026 and `replay` through 2026-12-31.
4. `close_year` for 2025 and the checks of `verify_year_end` for 2025. The year is closed with the next year's entries already in the books, as it is in life.
5. For each month of 2026 in order, the same four steps as in 2.
6. `open_year` with 2027-01, `close_year` for 2026, the checks of `verify_year_end` for 2026.

A shard whose `I` is not from 1 to `N`, and a `--through` that is not a month of 2026, are refused as a bad argument is, before anything runs. `--through` names a month of 2026 to stop after: the second replay then goes to that month's last day, step 5 ends with that month, and step 6 is left out. Without it the run goes to the end. The tests use it; the long check does not.

One function does those steps for one association, and the command calls it for each. It reads `world.json` and `id-map.json` once for a run and `events.jsonl` once for each association, and hands every step what it has read. For that, `replay`, `reconcile_month`, `close_month`, `adopt_world_budget`, `open_year` and `close_year` may each take, by keyword, a `Target` and a list of events already read; called without them they read the files as today. A step counts as failed when its command ends in anything but `executed`, when it raises `ReplayError`, or when any one of its checks does not hold: the function looks at every check of `ledger_checks`, of `statement_checks` and of the year-end checks, for the month or the year the step is for.

It writes two files into the folder `years/` beside `world.json`, both removed at the start of a run, the first written again at once as an empty list, and named for the shard, `<I>-of-<N>`, or for the association when one is named:

- `years/<name>.json`, a JSON list with one entry per association finished, written again after each association so that a run that fails keeps the entries before the failure: `{association, commands_executed: [first replay, second replay], months: [the months closed and verified, in order], years: [the years closed and verified], statements_reconciled, checks: {ledger, statements, year_end}, matchings: {executed, lines_matched}, other_commands_executed, seconds, step_seconds}`. `step_seconds` gives, for each of the nine kinds of step, the seconds its runs took in all. Each of the three under `checks` is the number of checks that ran and held. A month or a statement counts whether this run executed its command or found it done. `matchings` counts the `match_bank_statement` calls this run executed and the lines they matched; `other_commands_executed` counts every other command this run executed outside the two replays, so that a second run can be told from a first. To count them, `Step` gains three fields: its command's name, whether the command was a replay, and the number of lines a matching matched.
- `years/<name>-replay.json`, which the two replays write their report entries into in place of `replay-report.json`.

It prints one line per association and exits 1 at the first failure, with a line that holds the association, the step and what the step was for: the month for `reconcile_month`, `close_month`, `verify_ledger` and `verify_statements`; the year for `adopt_world_budget`, `close_year` and `verify_year_end`; the first new month for `open_year`; the last day for `replay`. Those nine are the steps. The wording of the two lines is the builder's, written in decision log 0030.

With `--expect-replay` it also exits 1 unless, for every association of the run, both replays executed nothing, `other_commands_executed` is 0, and no matching it executed matched a line. A second run executes the two matchings of each month again and a third none, and both pass.

`manage.py prove_years --dir D --summary N` exits 0 only when all of these hold, and prints the totals: associations, months, years, statements, checks and commands executed. It is meant for shards run once on a database fresh from `make reset`, as the script runs them: after a run that was started again, the replays have executed fewer commands than the world has events, and the summary fails though the books are right.

- The files. The `N` shard files exist and together hold every association of `world.json` exactly once, each with the 24 months from 2025-01 to 2026-12 in order, the years 2025 and 2026, 48 statements reconciled, 24 × 52 ledger checks, 24 × 36 statement checks and 2 × 6 year-end checks.
- The commands. The commands the replays executed, summed over the files, are three for each association and one for each money event of `events.jsonl`, which the summary counts from the file itself.
- The database. For every association of `id-map.json`, read now and not from the files: 24 closed periods from 2025-01 to 2026-12, 2 rows of `ledger_fiscal_year_close`, and 48 bank statements that each have a reconciliation.

`scripts/check_all_months.sh`, run by a new target `make check-years`. The target gives two variables a value for itself alone when none is set, `check-years: SCALE ?= full` and `check-years: JOBS ?= 4`, and runs `SCALE=$(SCALE) JOBS=$(JOBS) scripts/check_all_months.sh`, so that no other target gets a default it did not have. The script, after its comment block:

```sh
set -eu
cd "$(dirname "$0")/.."
D=var/world/seed-1-"$SCALE"
make reset
make up
make world SEED=1 SCALE="$SCALE"
make load-world SEED=1 SCALE="$SCALE"
rm -rf "$D"/years
seq 1 "$JOBS" | xargs -P "$JOBS" -I{} docker compose run --rm -T server uv run manage.py prove_years --dir /repo/"$D" --shard {}/"$JOBS"
docker compose run --rm server uv run manage.py prove_years --dir /repo/"$D" --summary "$JOBS"
docker compose run --rm server uv run manage.py prove_years --dir /repo/"$D" --association assoc-002 --expect-replay
```

It is committed executable, mode 755, as the other check scripts are. It starts with the comment block they have (`protects=`, `fails_when=`, `no_claim=`) and stops at the first failing command. Its `no_claim` says that the commands and the oracles read the same two files, so the proof says nothing about whether the files themselves are right, and that timing is for the founder's laptop only. The last line runs one association a second time, which must change nothing in the books. The shards are not equal in work: with four, the money commands of the full world fall 53,487, 48,646, 59,376 and 88,642, and the run takes as long as the last. That is left as it is unless the 60 minutes of L9-21 are missed. It leaves the stack running with every month of every association of that world closed. It calls no model and needs no API key. `make check` does not run it.

`make check-years SCALE=small` is the same proof on the small world's three associations, in a few minutes. It is what tells a builder, and later the founder's session, that the whole of `prove_years` works before the long run is started: both years, step 6 and a summary that passes; with `JOBS=4` a shard with no association, since three associations fall one to a shard; and with `JOBS=2` a shard that holds two, `assoc-001` and `assoc-003`.

### Fixture

`build_company` in `server/conftest.py` changes in two places, so that the new table holds a row for each company without twelve more months being closed in every test:

- The second association is created with `fiscal_year_start_month` 2. Its ledger still starts in `2025-01`, so its fiscal year `2024-02` has one month in the books, January 2025, which the fixture already closes.
- After that `close_period`, one more command as the admin: `close_fiscal_year` for the second association and `2024-02`. January holds the one line of interest the fixture records, so the closing entry has two lines and is dated 2025-02-01.

Counts in `server/tenancy/tests/test_fence.py`: `command_result` 37 becomes 38, `audit_entry` 39 becomes 40, `journal_entry` 8 becomes 9, `journal_line` 19 becomes 21, and `ledger_fiscal_year_close` is added with 1. `SAME_COMPANY_REFERENCES` gains the new table's two references. The comments above those counts say what was added. `expected_counts()` in `server/world/tests/loading.py`, which lists every table, gains `ledger_fiscal_year_close` with 0, which is what a loaded world leaves in it.

Five existing tests are known to meet the change, and each gets the one edit named here. The five are the founder's exception to the parent's rule that an existing test only gains rows, names and counts: each is forced by what this child changes on purpose, and none loses a check:

- `server/ledger/tests/test_budget_commands.py:236` adopts a budget for `2025-01` on the second association, to show that the state of the months does not matter. It names `2024-02` instead, the year that holds the closed January and is now itself closed.
- `server/ledger/tests/test_database_rules.py:347` truncates `journal_entry` together with every table that references it and expects the trigger's refusal. The new table references `journal_entry` too, so that statement gains `ledger_fiscal_year_close`, and the statement as it stands today moves to the group below it, of statements that are refused before a trigger is asked, as children 3, 6 and 7 each did.
- `server/ledger/tests/test_bank_tables.py:675` asserts the last two of `ENTRY_KINDS` and that there are ten. It asserts the last three, ending in `year_end`, and eleven.
- `server/ledger/tests/test_bank_tables.py:365` takes the one journal line of the second association that is not the bank's matched line. The association now has the closing entry's two lines as well, so the query also asks for a line of an entry of kind `bank_item`.
- `server/world/tests/test_oracle_statements.py:370` expects, for `2026-01` of its hand-written world, a `prior_years_net` of 39,925 and 7,223. It expects zero for both funds, and two assertions are added beside it: the two fund balance roles of `position` hold their opening amounts plus 39,925 and 7,223.

### What the founder should see

Worked out on 2026-11-26 by a script of the founder's session that reads only `world.json` and `events.jsonl`, with no code of the repository. For seed 1.

`assoc-001` at full scale:

| | Operating fund | Reserve fund |
|---|---|---|
| Fund balance account at 2025-01-01 | 141,576.00 | 802,264.00 |
| Revenue less expenses of 2025 | 110,131.80 | 239,162.40 |
| Fund balance account once 2025 is closed | 251,707.80 | 1,041,426.40 |
| Revenue less expenses of 2026 | 115,652.25 | 165,886.72 |
| Fund balance account once 2026 is closed | 367,360.05 | 1,207,313.12 |

The whole company at full scale, 50 associations: revenue less expenses of 2025 is 1,700,754.29 in the operating funds and 3,532,294.41 in the reserve funds; of 2026, 1,759,570.72 and 3,656,699.57. No fund of any association has a loss in either year. The replays of all 50 execute 150 set-up commands and 250,151 money commands: 128,462 dated in 2025 and 121,689 in 2026. `assoc-001` has 8,153 and 7,784.

`assoc-002` at small scale, which bills once a year:

| | Operating fund | Reserve fund |
|---|---|---|
| Fund balance account at 2025-01-01 | 66,361.68 | 231,739.20 |
| Revenue less expenses of 2025 | 47,433.98 | 37,396.71 |
| Fund balance account once 2025 is closed | 113,795.66 | 269,135.91 |

Its replay through 2025-12-31 executes 3 set-up commands and 1,242 money commands, and a replay through 2026-01-31 on top of it 241 more. The small world's three associations have 6,314 money events dated in 2025 and 5,800 in 2026, so their replays execute 12,123 commands in all.

## Acceptance Criteria

Opening months.

- **L9-1.** `open_next_year` with `2026-01` on a ledger set up from `2025-01` ends `executed`, and the association then has 24 periods, the new twelve open, each with the first and last day of its month. In a ledger set up from `2027-01`, the months opened with `2028-01` include a February of 29 days. On the first of those two ledgers, a second call, with `2027-01`, ends `executed` only once twelve of its 24 months are closed.
- **L9-2.** Each refusal ends with its code and changes nothing but the one audit entry every call leaves: `not_set_up`; `not_next` for `2026-02`, for `2025-12` and for `2026-01` given a second time under a new idempotency key; `too_many_open` when thirteen months are open. `2099-02` ends `validation_error`. An unknown association ends `not_found`. Roles: `admin` and `accountant` get `executed`, `manager` and `read_only` `denied_permission`. An agent's call at the level `auto` ends `executed`.
- **L9-3.** Two `open_next_year` calls for one association with the same `first_period` at the same time, under two idempotency keys, in two real connections: one ends `executed`, the other `not_next`, and the association has 24 periods.

Closing a year, on books built by commands in the tests.

- **L9-4.** In an association with revenue and expenses in both funds through 2025, all twelve months closed and 2026 opened, `close_fiscal_year` for `2025-01` ends `executed`. The entry is dated 2026-01-01, of kind `year_end`, with the memo `Close of fiscal year 2025-01` and the command name `close_fiscal_year`; it has one line for each revenue and expense account with a balance and one for each fund's balance account, in account code order; every revenue and expense account's lines dated on or before 2025-12-31, together with its lines in the entry, add up to zero; each fund's lines in the entry add up to zero; and the result's `net_cents` for each fund is that fund's revenue less its expenses of the year. The row stores the caller, `first_month` 2025-01-01 and `last_day` 2025-12-31.
- **L9-5.** A fund with a loss gets a debit on its balance account and a negative `net_cents`. A fund with no revenue and no expense gets no line and `net_cents` 0. A year with nothing in either fund ends `executed` with `closing_entry_id` null, posts no entry and stores the row.
- **L9-6.** Each refusal ends with its code and changes nothing but the audit entry: `not_set_up`; `not_fiscal_year_start` for `2025-02`; `no_period` for `2026-01` before 2026 is opened and for `2024-01`; `year_open` with December open; `next_year_not_open` with all twelve months closed and 2026 not opened; `year_already_closed` for a second call under a new key. A replayed call returns the stored result and posts nothing. An unknown association ends `not_found`.
- **L9-7.** Roles: `admin` and `accountant` get `executed`; `manager` and `read_only` get `denied_permission`. An agent's call ends `proposed` at the default level and nothing is posted; `set_autonomy_level` with `auto` for `close_fiscal_year` ends `validation_error`; with a stored row of `auto` written by raw SQL the agent's call still ends `proposed`, and with the level `off` it ends `blocked_off`. When a staff member approves the proposal the year is closed with that staff member as `closed_by`.
- **L9-8.** Two `close_fiscal_year` calls for one association and year at the same time, under two idempotency keys, in two real connections: one ends `executed` and the other `year_already_closed`, and the journal holds one `year_end` entry.
- **L9-9.** `close_period` for January 2026 ends `prior_year_open` while 2025 is not closed, with every other condition for closing met, also when another association of the same company has closed its 2025, and ends `executed` once the association's own 2025 is closed. `close_period` for the first month of a ledger, which has no period before it, is not refused for this reason. A `year_end` entry cannot be reversed: `reverse_journal_entry` ends `not_reversible`.
- **L9-10.** A fiscal year that does not start in January. In an association whose year starts in July and whose ledger starts in `2025-06`: once June is closed, `close_fiscal_year` for `2024-07` ends `executed` with an entry dated 2025-07-01 that carries June's result; `2025-07` for the same association ends `no_period`, since the books stop in May 2026; after `open_next_year` with `2026-06` it ends `year_open`; and with the twelve months to June 2026 closed, `close_fiscal_year` for `2025-07` ends `executed` with an entry dated 2026-07-01 that carries only those twelve months' result. The balance sheet of July 2026 then shows a `prior_years_net_cents` of zero in each fund and each fund balance account at its opening amount plus both years' results.
- **L9-11.** The table refuses `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role, with the text `ledger_fiscal_year_close is append-only` for the owner role's `TRUNCATE` with and without `CASCADE`, and is fenced. Each of these, inserted by raw SQL, is refused by the database: a second row for one association and `first_month`; a `first_month` that is not the first of a month; a `last_day` that is not the day before one year later; a `closing_entry_id` of another association; a second row with the same `closing_entry_id`. An entry of a kind that is not one of the eleven is refused, and `year_end` is accepted.
- **L9-12.** `year_end_problems` returns nothing after the fixture and at the end of every test of L9-4 to L9-10, and reports each of its six kinds of problem, made by rows the database accepts: for the first kind, a closing entry of another kind and one with another date.

The statements.

- **L9-13.** In the books of L9-4, before and after the year is closed: the four statements of every month of 2025 are equal, figure for figure. After it, for January 2026: each fund's `prior_years_net_cents` is zero, each fund balance account shows its amount before plus the year's result, `end_cents` and every total are what they were before the close, and each fund's assets equal its liabilities and fund balance. The income statement of January 2026 shows only January's own revenue and expenses in the month and in the year to date. The trial balance of January 2026 shows the closing entry's debits and credits, and its closing balances of revenue and expense accounts are January's own.
- **L9-14.** With 2025 closed and 2026 open, a general entry dated in March 2026 that debits the operating fund balance account and credits operating cash, a prior-period adjustment, lowers that fund balance account by its amount on the balance sheet of March, leaves the income statement of every month of 2026 as it was, and leaves each fund in balance.
- **L9-15.** Property: in an association whose fiscal year starts in March and whose ledger starts in `2025-01`, so that its first year in the books has two months, for any generated sequence of the seven commands of L8-13 with dates from January to June 2025, where at one point the generator chooses January and February and then the year `2024-03` are closed, where `period_closed` joins the endings allowed, as of every month end from January to June every fund's balance sheet is in balance, both aging statements agree with the books, each fund's `net_income_ytd_cents` equals the income statement's, and `year_end_problems` returns nothing, whichever calls were refused. A call that would post an entry dated in a closed month ends `period_closed` unless it is refused earlier for another reason, and an approval dated in a closed month is still carried out, since it posts nothing. Over the run each of the seven commands, each of the two closes and `close_fiscal_year` ends `executed` at least once, as the existing property requires of its commands, and one example is written out by hand in which the two months and the year close with a closing entry of at least two lines.
- **L9-16.** Each of the four functions of `server/ledger/statements.py` still runs exactly one SQL statement: the existing test passes unchanged.

The world.

- **L9-17.** A test of the two oracles on the full world for seed 1, with no database, asserts every figure of the first table under "What the founder should see" and the company's four totals: the two fund balance roles as of 2026-01-01 and as of 2027-01-01, for each fund the sum of its revenue and expense lines of `expected_year_end` for 2025 and for 2026, which is the year's result, and a `prior_years_net` of zero for `2026-01`. On a hand-written world of two units, two vendors and two years, `expected_year_end` gives the lines worked out by hand in the test, a loss in one fund among them, and `expected` for a date of the second year holds the first year's result in the fund balance roles. `expected` for any `through` in 2025 returns what it returned before this child: for `assoc-001`, the 26 balances at each of the twelve month ends of 2025 equal values computed by the unchanged function at the branch's first commit and written into the test.
- **L9-18.** At small scale, in pytest, in one test, on a freshly loaded folder, with `prove_years --association assoc-002 --through 2026-01` run twice. First with one of the six year-end checks made to fail by a stub: it exits 1 and reports `verify_year_end` for 2025; in the database twelve periods are closed and the row for 2025 exists; and its `years/assoc-002-replay.json`, read before the next run removes it, shows 1,245 commands executed by its first replay and 241 by its second. Then with no stub: it exits 0, and its entry in `years/assoc-002.json` has the thirteen months from 2025-01 to 2026-01 in order, the year 2025, 26 statements reconciled, 13 × 52 ledger checks, 13 × 36 statement checks and 6 year-end checks; its `commands_executed` is 0 and 0, since the run before had done both replays; its `other_commands_executed` is 7, the two statements taken in, the fee and the interest recorded, the two reconciliations and the close of January 2026, which the run before never reached; it executed 26 matchings, the two of January and the 24 of 2025 again; the two fund balance accounts hold the figures of the second table above; and `replay-report.json` was not written. After that, on the same books: `open_year` with `2026-01` and `close_year` for 2025, run as commands, each print a line that ends ` (replayed)` and exit 0; `verify_year_end --year 2025` exits 0 with `all 6 checks hold`; it exits 1 against a copy of `world.json`, `id-map.json` and `events.jsonl` in which one vendor invoice of 2025 has another amount; it exits 1 and names its third check when a stub makes `year_end_problems` return one line; and it exits 1 and names its fifth when a stub adds one cent to December's `end_cents`. The test is expected to take less than 180 seconds. That bound is not asserted in the test: the builder measures the time and writes it in the progress file, and if it is longer, reports it with the slowest step and does not trim the test.
- **L9-19.** The summary and the shards, with no replay. On hand-written shard files for a hand-written world of three associations, the file half of `--summary 2` passes for a complete set, and fails for a missing file, a missing association, a doubled one, a month missing from an association's list, a month listed twice in place of another, a missing year, and each of the four counts off by one. The database half is one function that is told the months and the numbers to expect: for the fixture's second association it passes when told January 2025 alone, 1 year and 1 statement, and fails when told the 24 months, 2 years and 48 statements of the world. `--shard 5/4`, `--shard 0/4`, `--through 2025-06` and `--through 2027-01` are each refused as a bad argument, with nothing run and nothing written. With a stub in place of the function that runs one association, which succeeds for the first of a shard's two and fails for the second, the run exits 1 naming the second, and the shard's file holds the first one's entry. For the three keys of the small world and `N` of 1, 2 and 4, every key is in exactly one shard. The check behind `--expect-replay` passes for an entry of 48 matchings that matched no line and nothing else executed, and for one of no matching at all, and fails with a command executed by a replay, with one other command executed, and with one line matched. The file half also fails when the commands the files report are one more or one fewer than the world's events give.
- **L9-20.** `prove_years` exits 1 and names the association, the step and what it was for, tried three times at small scale on `assoc-002`. With the amount of one owner payment dated from the 5th to the 20th of January 2025 raised by one cent in a copy of `events.jsonl` before the run, the bank's deposit no longer agrees with the books: it reports `reconcile_month` for `2025-01`, and January is open. On those books `verify_year_end --year 2025` exits 1 and lists its first check as failed; `close_year --year 2025` prints `assoc-002 2025: close_fiscal_year ended rejected_invalid (year_open)` and exits 1; and `open_year --first-period 2026-01` prints `assoc-002 2026-01: open_next_year ended executed` and exits 0. With one check of `ledger_checks` made to fail by a stub for `2025-02`, it reports `verify_ledger` for `2025-02`. Run again on the same books with that stub gone and one check of `statement_checks` made to fail for `2025-02`, it reports `verify_statements` for `2025-02`. In both January and February are closed. All three stop early on purpose, so that none runs a whole year, and the last two share one load and one replay.
- **L9-20a.** `make check-years SCALE=small` exits 0 from a clean state twice, once with `JOBS` 4, where one shard has no association, and once with `JOBS=2`, where the first shard runs two associations one after the other. Each time its last line passes too, and its summary prints 3 associations, 72 months closed, 6 years closed, 144 statements reconciled, 3,744 ledger checks, 2,592 statement checks, 36 year-end checks and 12,123 commands executed by the replays. The times are written in the progress file. These runs are the only test of four things: step 6, a shard run with real associations, the summary passing on real books, and `--expect-replay` on a whole run.
- **L9-21.** `make check-years` exits 0 from a clean state on the founder's laptop, its last line included, and its summary prints 50 associations, 1,200 months closed, 100 years closed, 2,400 statements reconciled, 62,400 ledger checks, 43,200 statement checks, 600 year-end checks and 250,301 commands executed by the replays. If a month of any association has another number of checks than 52 and 36, report it; do not change the summary's numbers to fit. The time it took, with `JOBS` 4 and with `JOBS` 1 if that was also run, is written in the progress file. The progress file also holds, for the association that took longest, the seconds each of the nine kinds of step took in all. If the run takes longer than 60 minutes with `JOBS` 4, stop and report before changing anything to make it faster.
- **L9-22.** `server/world/oracle.py` and `server/world/oracle_statements.py` import nothing from `ledger`, `actions`, `django`, `world.replay` or `world.budget`, and the second imports from the same modules as today: the two existing tests that read their imports (`server/world/tests/test_oracle.py:1183`, `test_oracle_statements.py:599`) pass unchanged, so `expected_year_end` is written with the standard-library imports the first oracle has. `server/world/generator.py` and `server/world/params.py` are unchanged, and every pinned hash of the world's files and of the invoice golden set is unchanged.

All of it.

- **L9-23.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **L9-24.** No degradation of existing functionality: `make check` exits 0 from a clean state, and `scripts/check_month_close.sh` is unchanged. The time `make test` takes on the branch's first commit and on its last, measured on the same machine one after the other, is written in the progress file. `replay-report.json` after it still shows 842 commands issued through January and 1,507 through February for `assoc-001`. That `make check` also exits 0 on `main` after the merge is checked by the founder's session.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Integration, command | L9-1, L9-2, L9-4 to L9-7, L9-9, L9-10, in process and over HTTP | +20 |
| Real commit | L9-3, L9-8 | +2 |
| Integration, database | L9-11 | +7 |
| Integration, check | L9-12 | +6 |
| Integration, statements | L9-13, L9-14 | +5 |
| Property | L9-15 with Hypothesis, 100 examples | +1 |
| Unit, world | L9-17, L9-19, L9-22, and `expected_year_end` on a hand-written world with two units, two vendors and two years | +10 |
| Integration, replay | L9-18, and L9-20 in two tests: its first try needs books of its own, since a changed payment under the same key would end `key_reuse_mismatch` | +3 |
| Script | `scripts/check_all_months.sh` (L9-20a, L9-21) | new |
| Type check | `open_next_year` and `close_fiscal_year` added to `web/src/api/commands.typecheck.ts` | +4 calls |

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_open_next_year_adds_twelve_months` | a ledger gets the twelve months after its last, each with the right days | a month is missing, doubled or has the wrong last day | one association |
| `test_open_next_year_refusals` | months are opened only next in line and never more than 24 at once | a refused call adds a month, or a gap or a 25th open month is accepted | one association per case |
| `test_concurrent_openings` | two openings at once leave twelve new months | 24 are added, or one ends `duplicate` | two connections on one machine |
| `test_close_fiscal_year_carries_results` | a year's revenue less expenses lands in each fund's balance, dated the first day of the next year | an account is left with a balance, a fund's lines do not balance, or the result is in the wrong fund | hand-built books of one year |
| `test_close_fiscal_year_loss_and_empty` | a loss lowers the fund balance and an empty year closes with no entry | a sign is turned, or an empty entry is posted | hand-built books |
| `test_close_fiscal_year_refusals` | a year closes only when it is over, its months are locked and the next year is open | a refused call posts or stores anything, or a year closes out of order | one association per case |
| `test_agent_cannot_close_year` | an agent can propose closing a year and never close one | an agent's call is carried out at any level | one agent; the stored `auto` row is written by raw SQL |
| `test_concurrent_year_closes` | two closes at once leave one closing entry | two entries are posted | two connections on one machine |
| `test_first_month_waits_for_prior_year` | the first month of a year stays open until the year before is closed | January closes with the earlier year open | one association |
| `test_fiscal_year_from_july` | a year that starts in July closes at the end of June, also when the books start mid-year | the calendar year is used, or the part year is skipped | one association |
| `test_year_close_table_refuses_changes` | a closed year cannot be changed or damaged through the database | an update, a delete, a truncate or a row outside the rules is accepted | the owner role can still drop a trigger |
| `test_year_end_problems_reports` | each way a year end can be wrong in the tables is reported | a wrong row or entry goes unreported | rows written by raw SQL |
| `test_statements_before_and_after_close` | closing a year changes no statement of that year and no total of a later one | a figure of the closed year moves, or the earlier result is counted twice or dropped | hand-built books of two years |
| `test_prior_period_adjustment` | a correction to a closed year changes the fund balance and not this year's result | it shows on the income statement, or a fund goes out of balance | one entry |
| `test_statements_hold_across_year_end` | the statements stay in balance and agree with the books across a year end, after any sequence of commands | any tie fails as of any month end of either year | three units, two vendors, generated data |
| `test_oracle_year_end_figures` | the independent calculation carries each year's result into the fund balances, a loss included | a figure differs from the founder's or from the hand-worked one, or a 2025 figure moved | seed 1 and a hand-written world, no database |
| `test_small_world_year_end` | the proof's own program takes one association of the small world through a year end and one month more, writes what it did, stops at a failed year-end check, and on a second run executes no command of either replay; each way a year end can be wrong for the world is caught | a step or check fails or is skipped, the entry or a figure differs, a failed check or a changed invoice goes unnoticed, or a second run replays an event again | `assoc-002`, seed 1, small scale; thirteen months, not 24; `verify_year_end` for 2026 runs only in `make check-years` |
| `test_summary_and_shards` | the long check's last word cannot be yes when an association is missing, doubled or short of a month | a broken set of files, or books that are not closed, pass the summary; a key lands in no shard or in two | hand-written files; the fixture's books |
| `test_prove_years_stops_at_a_failed_reconciliation` | a month whose bank does not agree stops the proof and is named, and the world's own commands say why the year cannot close | it goes on, or names the wrong step or month | one payment changed by a cent |
| `test_prove_years_stops_at_a_failed_check` | a failed check of the books or of the statements stops the proof and is named | it goes on past a check that did not hold, or names the wrong step or month | two stubbed checks; of the nine steps four are made to fail by a test, and the other five rest on the one rule the function has for all |

## Shared files this child may change

On top of the parent's tables, and reported under rule 3:

| File | Change |
|---|---|
| `server/ledger/migrations/0007_year_end.py` | Created. |
| `server/ledger/models.py` | `ENTRY_KINDS` gains `year_end`; the new model. |
| `server/ledger/commands/close_period.py` | Step 2a and its code. Nothing else. |
| `server/ledger/commands/__init__.py` | The two imports. |
| `server/ledger/statements.py` | The two SQL statements and the texts named under "The two statements". |
| `server/ledger/checks.py` | `year_end_problems` added, and the module's opening text, which counts the functions, says so. Nothing else that is there changes. |
| `server/ledger/tests/test_registry.py` | `LEDGER_ROLE_TABLE`, `LEDGER_MOVES_MONEY` and the cross-company builders gain the two commands, `LEDGER_AGENT_MAY_NOT_EXECUTE` gains `close_fiscal_year`, and the count of calls the cross-company test asserts (`calls == 38`) rises by the builders added. The two docstrings that say seventeen commands say nineteen, and the comments above the tables name this spec. |
| `server/conftest.py`, `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py`, `server/ledger/tests/test_budget_commands.py`, `server/ledger/tests/test_bank_tables.py`, `server/ledger/tests/test_database_rules.py`, `server/world/tests/test_oracle_statements.py` | What "Fixture" names. |
| `server/world/tests/replaying.py` | `copy_dir` passes over a folder inside the one it copies, such as `years/`, which it cannot copy today. |
| `server/world/replay.py` | `open_year` and `close_year` added; the keyword argument of `replay` that names its report file; the keyword arguments through which a caller hands a function a `Target` and events already read; the three fields `Step` gains; and the module's docstring. Called as today, every function behaves as today. |
| `server/world/oracle.py`, `server/world/oracle_statements.py` | The year-end rule and `expected_year_end`. |
| `Makefile` | The target `check-years`, which takes `SCALE`, added after `check`. No other target changes. |
| `web/src/api/commands.typecheck.ts` | Two calls for each new command, added after the last call that is there, before the file's `return`, with their results added to what it returns. |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Regenerated with `make types`. |

An existing test that fails only because it lists, one by one, the ledger's commands, the kinds of entry, the fenced tables, the references between them or the files that may use the system actor, or because it adopts a budget for or names a fiscal year of the fixture's second association, may gain the new names, pairs and counts, or name the year from February, also where this table does not name it. An existing test that closes the first month of a fiscal year in a ledger with earlier months, and now ends `prior_year_open`, may close the earlier year first. Each such edit is listed under "Edits beyond the tables". Any other change to an existing test or to a shared path is a reason to stop and report, as the parent says.

The board packet's branch adds to the fixture a packet for the second association's January. After both are merged that packet's fiscal year is the one from February 2024; no count of either piece changes for it, and the founder's session checks the merged fixture.

Two other branches are open at the same time and also touch `server/conftest.py`, `test_fence.py`, `loading.py`, `test_registry.py`, `Makefile`, `commands.typecheck.ts` and the two generated files. Do not read or use those branches. In each of those files change only what this table and "Fixture" name, and otherwise add lines and leave what is there in its place: no reordering, no reformatting. The founder's session resolves the overlap when it merges.

This child does not change `docker-compose.yml`, `.env.example`, `server/homeagent/settings.py`, `server/world/generator.py`, `server/world/params.py`, `scripts/check_month_close.sh`, anything under `web/src/pages/` or `web/e2e/`, or any pinned hash.

## Rules for the implementing agent

The parent's rules 1 to 12 apply. In addition:

13. Progress goes in a new file, `docs/progress/m1-child-9.md`, not in `docs/progress/m1.md`, so that branches built at the same time do not edit one file. It has one line per finished step, a "Deviations" list, an "Edits beyond the tables" list, the measured times of L9-18, L9-20a, L9-21 and L9-24, and the text proposed for `CLAUDE.md`, which includes a row for `make check-years` and when it is run: the small one whenever `server/world/replay.py`, an oracle, a verify command or `prove_years` changes, and the full one before anything that touches the books is merged.
14. Choices this spec left open go in `docs/decision-logs/0030-m1-child-9-choices.md`.
15. Break your own code on purpose in at least twenty places, not ten. At least five of them are in the oracles' year-end rule and in `verify_year_end`, and at least two in `prove_years`, checked with `make check-years SCALE=small`.
16. No new dependency, in Python or in Node.
17. There is no deadline. If the work takes longer than the estimate, no criterion and no deliberate break is cut to finish sooner: what is not done is reported as not done.
18. If a month of either year fails a check at full scale for a reason that lies in the world's events and not in this child's code, stop and report the association, the month and the check. Do not change the generator, an oracle's figure or a check to get past it.

## Rollback Plan

Revert the merge commit. The migration has reverse SQL. `make reset` discards the database, and `make check` rebuilds it. Nothing is deployed and there is no real data.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| Model, migration, fence, triggers, the new kind | 1 day | 1 hour |
| `open_next_year`, `close_fiscal_year`, the refusal in `close_period`, `year_end_problems` | 3 days | 3 hours |
| The two statements | 1 day | 1 hour |
| The oracles, `open_year`, `close_year`, `verify_year_end` | 2.5 days | 2.5 hours |
| `prove_years`, the in-process checks, the long check and its runs | 3 days | 3.5 hours |
| Fixture, tests, deliberate breaks, gate | 3 days | 3.5 hours |

About 13.5 days for a human team and 14.5 hours with a coding agent. These are estimates, not measurements.

## Files Reference

| File | Change |
|---|---|
| `server/ledger/models.py`, `server/ledger/migrations/0007_year_end.py` | One model, one kind |
| `server/ledger/commands/open_next_year.py`, `close_fiscal_year.py`, `close_period.py`, `__init__.py` | Two commands and one refusal |
| `server/ledger/checks.py` | `year_end_problems` |
| `server/ledger/statements.py` | The rule for `year_end` lines |
| `server/world/replay.py`, `server/world/oracle.py`, `server/world/oracle_statements.py` | Two steps and the oracles' year end |
| `server/world/management/commands/open_year.py`, `close_year.py`, `verify_year_end.py`, `prove_years.py` | Four management commands |
| `scripts/check_all_months.sh`, `Makefile` | The long check |
| `server/conftest.py` and the tests named under "Fixture" | One more command and its counts |
| `web/src/api/commands.typecheck.ts`, `web/openapi.json`, `web/src/api/schema.d.ts` | Two commands |
| `docs/decision-logs/0030-m1-child-9-choices.md` | Choices the spec left open |
| `docs/progress/m1-child-9.md` | Progress lines, deviations, times |

## Out of Scope

- A page or a button to open months or close a year.
- Reopening a closed year or a closed month, and voiding a `year_end` entry (the corrections child).
- A command of its own for prior-period adjustments, and a list of them on a statement. Reversing, in the new year, a general entry of a closed year is still allowed and lands in the new year's result, as any entry dated in it does; how such a reversal should be classed is for the corrections child.
- Late fees, reserve policies and month-end adjustments, which stay later children. The world has no event for any of them, so the 24 months close without them.
- A statement of changes in fund balances, and comparison with the prior year.
- Changing or replacing an adopted budget.
- Running the proof in CI. There is no CI yet.
- Running the small proof inside `make check`. Step 6, a real shard run, the summary on real books and `--expect-replay` on a whole run are therefore proved by `make check-years` alone, and five of the nine steps are never made to fail by a test.
- More than two funds. The closing entry is written for any number, and only two exist.

## Related

- `docs/specs/m1-ledger.md`: parent.
- `docs/specs/m1-4-replay-close.md`, `m1-7-bank-reconciliation.md`, `m1-8-budgets-statements.md`: the close, the reconciliation and the statements this extends.
- `docs/decision-logs/0029`: the founder's choices for this slice and the design.
- `docs/specs/m2-1-governing-documents.md`, `docs/specs/m3-2-board-packet.md`: the other two pieces of this slice.
