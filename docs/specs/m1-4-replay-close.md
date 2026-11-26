# M1 child 4: replay and close, version 1

Amended by `docs/specs/m1-6-vendor-payments.md`: the replay, the oracle and the January figures now include approvals and vendor payments. Amended by `docs/specs/m1-7-bank-reconciliation.md`: the replay, the oracle and the month-close check now cover two months, 26 accounts and the bank.

Parent: `docs/specs/m1-ledger.md`. Branch: `m1-4-replay-close`. Depends on children 1 and 3 merged.

## Context

This child is the 2026-12-06 assignment itself. It runs one association's January 2025 events through the ledger commands, closes the month, and proves the result two ways: the ledger's own checks pass, and a separate calculation made straight from the event file agrees with every account to the cent. It adds the one page the founder looks at.

## Current State

After children 1 and 3 merge (to be re-read on the merged code before starting):

- `events.jsonl` carries `reserve_cents` on `assessment_due` and `fund` on `vendor_invoice_received`, and each association in `world.json` carries `opening_operating_cash_cents` and `opening_reserve_cash_cents` (child 1).
- `set_up_ledger`, `bill_assessment`, `record_owner_payment` and `record_vendor_invoice` exist, and `server/ledger/checks.py` has the four check functions (children 2 and 3).
- `ledger_period` rows can be closed by an `UPDATE`, but no command closes one.
- `make check` generates and loads the full world for seed 1 through `scripts/check_full_world.sh`, leaves it loaded, then runs the Playwright test. `id-map.json` beside `world.json` maps every world key to its database id.
- `test_system_actor_is_built_only_by_the_loader_and_tests` in `server/actions/tests/test_permissions.py:74` allows `Actor.system(` only in `world/loader.py` and `tests/` folders.
- `web/src/App.tsx:82` has three routes: `/signin`, `/associations`, `/audit`.

For `assoc-001`, seed 1, full scale, through 2025-01-31: 272 assessments, 466 payments and 42 vendor invoices, three of them for the reserve fund. With the set-up command that is 781 commands.

## Proposed Change

### `close_period`

Command in `server/ledger/commands/close_period.py`. Roles `admin`, `accountant`. `moves_money = False`.

Payload: `{association_id, period: Month}`, with `Month` from child 2's `server/ledger/types.py`.

1. Find the association's period whose first day is the first of that month, with `select_for_update(no_key=True)`. This still conflicts with the `FOR SHARE` that every post takes on the period, so posts and the close wait for each other. None: `no_period`. Already closed: `period_closed`. Everything below is read after this lock is held, so a post that committed while the close was waiting is in the checks and in the stored balances.
2. Any earlier period of the association still open: `earlier_period_open`.
3. As of the period's last day: `fund_totals` is zero for every fund, and `owner_ledger_problems`, `vendor_ledger_problems`, `interfund_problems` and `document_link_problems` are empty. Otherwise `CommandError("not_tied", detail=<the first problem, cut to 200 characters>)`.
4. Insert one `period_balance` row for every account of the association, 24 in all, with zeros for an account that has no lines.
5. Set the period's `status` to `closed`, `closed_at` to the database's `now()`, and `closed_by_type` and `closed_by_id` from `ctx.actor`.

Result: `{period_id, accounts, closing_debit_cents, closing_credit_cents}`: the number of rows written, which is 24, and the totals of the closing balances on each side. The two totals are equal.

**`period_balance`** (`server/ledger/migrations/0003_period_balance.py`): the usual base columns and fence, `association_id`, `period_id`, `account_id` (composite references that include `association_id`), and four `bigint` columns:

| Column | Meaning |
|---|---|
| `opening_cents` | signed sum of the account's lines dated before the period's first day |
| `debit_cents` | sum of its positive lines dated in the period |
| `credit_cents` | sum of the absolute value of its negative lines dated in the period |
| `closing_cents` | `opening_cents + debit_cents - credit_cents` |

Unique: `(company_id, period_id, account_id)`. Append-only like the journal: the app role is left with `SELECT, INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role.

Because nothing can post into a closed month and months close in order, the lines a closed month's balances were computed from can never change.

Fixture: `build_company` runs `set_up_ledger` on each test company's second association, then `close_period` for its first month, so that `period_balance` holds rows for both companies. The first association's months stay open for the other tests. `expected_counts()` in `server/world/tests/loading.py:115` gains `period_balance` with a count of 0.

### Read endpoints

`server/ledger/api.py`, a router added in `server/homeagent/api.py`. Both need a staff session; every role may read. For both, an association that is not visible or has no ledger answers 404 `{"detail": "not found"}`. For the trial balance only, a `period` that is not a `Month` (child 2: `YYYY-MM` with a year from 2000 to 2099) answers 422, and a `Month` for which the association has no period answers the same 404.

`GET /api/associations/{association_id}/periods` returns `{"items": [{"label", "first_day", "last_day", "status", "closed_at"}]}` in date order.

`GET /api/associations/{association_id}/trial-balance?period=YYYY-MM` returns:

```
{
  "association": {"id", "name"},
  "period": {"label", "first_day", "last_day", "status", "closed_at"},
  "funds": [
    {"code", "name",
     "accounts": [{"code", "name", "type",
                   "opening_debit_cents", "opening_credit_cents",
                   "debit_cents", "credit_cents",
                   "closing_debit_cents", "closing_credit_cents"}],
     "debit_cents", "credit_cents", "closing_debit_cents", "closing_credit_cents"}
  ],
  "closing_debit_cents", "closing_credit_cents"
}
```

Every amount is a JSON integer of cents. A browser reads JSON numbers exactly only up to 9,007,199,254,740,991, so the endpoint refuses to answer with a larger figure: if any figure in the response exceeds that, it answers 500 `{"detail": "figure too large"}`. No balance in the synthetic world comes within a factor of a million of it.

The period's `status` and `closed_at` and every account's figures come from one SQL statement, so that the response is one moment of the database even though requests run at READ COMMITTED: a post that commits while the response is being built is either wholly in it or wholly out of it, and the totals always balance.

Funds are in `code` order, accounts in `code` order, and every account of the chart is listed, with zeros if it has no lines. A balance appears in exactly one of its debit and credit fields; the other is 0. The figures are computed from the journal lines, for open and closed periods alike. For a closed period they equal its `period_balance` rows, which a test asserts.

### The page

Route `/associations/:associationId/trial-balance`, component `web/src/pages/TrialBalance.tsx`. Each row of the associations page gains a link "Trial balance" to it.

- Loads the periods, then the trial balance for the period in the `?period=` query parameter. Without one it shows the latest closed period, or the first period if none is closed.
- Shows the association's name, a `<select>` labelled "Month" listing every period, and the word "Closed" or "Open".
- One table per fund, captioned with the fund's name. Columns: Code, Account, Opening, Debits, Credits, Closing debit, Closing credit. "Opening" shows the opening balance followed by "Dr" or "Cr". A zero is shown as an empty cell. A totals row ends each table: its Code and Opening cells are empty, its Account cell reads "Total", and its other four cells show the fund's `debit_cents`, `credit_cents`, `closing_debit_cents` and `closing_credit_cents`.
- Below the tables: "In balance" when the two closing totals are equal, otherwise "Out of balance by <amount>" with `role="alert"`.
- A 404 from the periods endpoint shows "This association has no ledger yet." A `?period=` value that is not in the list of periods is ignored and the default period is shown.
- Money is formatted from integer cents with string and integer arithmetic only, as `1,234.56`. No floating point.

### Replay

`server/world/replay.py` and `manage.py replay_events --dir <dir> --association <key> --through YYYY-MM-DD [--batch-size <n>]`. The batch size defaults to 500.

1. Read `world.json` and `id-map.json` from `<dir>`. A missing or unparseable file prints its path and exits 1 with nothing changed. An association key that is not in the world exits 1.
2. Run `set_up_ledger` for the association in a transaction of its own, committed before the first batch: `first_period` is `2025-01`, the opening amounts are the two fields of `world.json`. Idempotency key `world:<seed>:<scale>:set_up_ledger:<association key>`. It counts as one of `commands_issued`, and as executed or replayed like any other. It is not part of a batch, so the batch size counts event commands only. An outcome other than `executed` prints `set_up_ledger`, the association key and the outcome, and exits 1.
3. Read `events.jsonl` line by line. For each event of that association dated on or before `--through`, in file order, run one command as `Actor.system(<company id>)`, in batches of one transaction each:

| Event | Command | Payload |
|---|---|---|
| `assessment_due` | `bill_assessment` | `unit_id` from the id map; `period_label` = `period`; `due_date`; `amount_cents`; `reserve_cents` |
| `payment_received` | `record_owner_payment` | `unit_id`; `received_date` = `date`; `amount_cents`; `method`; `reference` null |
| `vendor_invoice_received` | `record_vendor_invoice` | `association_id`; `vendor_id` from the id map; `invoice_number`; `invoice_date` = `date`; `amount_cents`; `expense_account_id` = the account with role `expense_<trade>`; `description` |
| any other type | none | counted as skipped |

Idempotency key: `world:<seed>:<scale>:<command>:<event type>:<seq>`. The invoice's `weight` is not sent.

4. Before a `record_vendor_invoice`, the event's `fund` must equal the fund code of the chosen expense account. If not, raise, which rolls back the current batch, print the event type, `seq`, and the two fund codes, and exit 1.
5. Any outcome other than `executed` raises, which rolls back the current batch, prints the event type, `seq`, command and outcome, and exits 1.
6. Append one object to the array in `<dir>/replay-report.json`, written through a `.tmp` sibling like the loader's files: `{run, association, through, commands_issued, commands_executed, commands_replayed, events_skipped, elapsed_seconds}`. `run` is 1 for the first object in the file and rises by one with each. `elapsed_seconds` is the wall time of steps 2 to 5, measured with a monotonic clock and rounded to three decimals. It leaves out the image build, container start and file reading of step 1.

The event file is sorted by date, then type, so on any day a unit's assessment is billed before its payment is recorded. The oracle below relies on that.

`generate_world` also deletes `replay-report.json` when it deletes the loader's two files. `LOADER_FILES` in `server/world/generator.py:33` stays the two names it is, because `server/world/loader.py:43` unpacks exactly two and a test asserts the pair. A new tuple beside it, `SIDE_FILES = (*LOADER_FILES, "replay-report.json")`, is what `write_world` deletes.

`manage.py close_month --dir <dir> --association <key> --period YYYY-MM` runs `close_period` as the system actor with key `world:<seed>:<scale>:close_period:<association key>:<period>`, prints the result, and exits 1 unless the outcome is `executed`. A replay of an earlier successful call is `executed` and exits 0.

`test_system_actor_is_built_only_by_the_loader_and_tests` gains `world/replay.py` beside `world/loader.py`. Both management commands build their actor through one function in `world/replay.py`.

### The oracle

`server/world/oracle.py` computes what the books should show from `world.json` and `events.jsonl` alone. It imports nothing from `ledger`, `actions` or `django.db`, and shares no code with `replay.py`. This independence is the point: a mistake in the commands and the same mistake in the check would cancel out.

`expected(world, events, association_key, through) -> Expected` counts only that association's events dated on or before `through`. `Expected` is a frozen dataclass:

| Field | Content |
|---|---|
| `balances: dict[str, int]` | signed cents for each of the 24 account roles, by the table below |
| `charges: list[tuple[str, str, str, int, int]]` | one `(unit key, period, due_date, amount_cents, reserve_cents)` per `assessment_due`, sorted |
| `payments: list[tuple[str, str, int, str]]` | one `(unit key, date, amount_cents, method)` per `payment_received`, sorted |
| `bills: list[tuple[str, str, str, int, str]]` | one `(vendor key, invoice_number, date, amount_cents, trade)` per `vendor_invoice_received`, sorted |
| `unit_balances: dict[str, int]` | for every unit key of the association, `b` = its assessments less its payments, zero for a unit with neither |
| `vendor_payables: dict[str, int]` | for each vendor key with an invoice, the sum of its invoices |

The balances:

| Role | Expected balance |
|---|---|
| `operating_cash` | opening operating cash + all payments |
| `reserve_cash` | opening reserve cash |
| `assessments_receivable` | the sum over units of `max(b, 0)`, where `b` = that unit's assessments less its payments |
| `prepaid_assessments` | minus the sum over units of `max(-b, 0)` |
| `due_to_reserve` | minus the sum of `reserve_cents` |
| `due_from_operating` | the sum of `reserve_cents` |
| `operating_assessment_revenue` | minus the sum of `amount_cents - reserve_cents` |
| `reserve_assessment_revenue` | minus the sum of `reserve_cents` |
| `expense_<trade>` | the sum of that trade's invoices |
| `operating_payable` | minus the sum of invoices with `fund` operating |
| `reserve_payable` | minus the sum of invoices with `fund` reserve |
| `operating_fund_balance` | minus opening operating cash |
| `reserve_fund_balance` | minus opening reserve cash |


`manage.py verify_ledger --dir <dir> --association <key> --period YYYY-MM [--max-seconds N] [--expect-replay]` prints every check as `ok` or `FAILED` with expected and found, and exits 1 if any fails:

- the period is closed;
- for each of the 24 roles, the account's balance as of the period's last day equals the oracle's;
- every fund's total is zero, and the four check functions return no problem;
- the period has 24 `period_balance` rows, and each equals the figures computed from the lines;
- the association's `owner_charge` rows with `due_date` on or before the period's last day, written as `(unit id, period_label, due_date, amount_cents, reserve_cents)` and sorted, equal the oracle's `charges` with each unit key turned into its id through `id-map.json`. The same for `owner_payment` rows by `received_date` as `(unit id, received_date, amount_cents, method)`, and for `vendor_bill` rows by `invoice_date` as `(vendor id, invoice_number, invoice_date, amount_cents, role of the expense account)` against `bills` with the trade written as `expense_<trade>`. These are comparisons of whole lists, so a transaction recorded against the wrong unit or vendor fails even when every total agrees. Documents dated later, in months still open, do not affect the result;
- for every unit, the receivable lines dated by the last day sum to `max(b, 0)` and the prepaid lines to `-max(-b, 0)`, with `b` from `unit_balances`; for every vendor, the payable lines in both funds together sum to minus its figure in `vendor_payables`;
- with `--max-seconds N`: of the objects in `replay-report.json` for this association with `through` equal to the period's last day, the first has `commands_replayed` of 0, `commands_issued` equal to one more than the oracle's charges, payments and bills together, and `elapsed_seconds` below `N`;
- with `--expect-replay`: the latest such object has `commands_executed` of 0 and `commands_replayed` equal to `commands_issued`, which again equals one more than the oracle's count.

### Makefile and the month-close check

| Target | Commands |
|---|---|
| `make replay ASSOC=assoc-001 THROUGH=2025-01-31 SEED=1 SCALE=full` | `make build`, then `docker compose run --rm server uv run manage.py replay_events --dir /repo/var/world/seed-$(SEED)-$(SCALE) --association $(ASSOC) --through $(THROUGH)` |
| `make check` | Every step it has today through `scripts/check_full_world.sh`, then `scripts/check_month_close.sh`, then the Playwright tests |

`scripts/check_month_close.sh` runs on the host with `set -eu`, after the full world is loaded, one command per line:

```
make replay ASSOC=assoc-001 THROUGH=2025-01-31 SEED=1 SCALE=full
docker compose run --rm server uv run manage.py close_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01
docker compose run --rm server uv run manage.py verify_ledger --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01 --max-seconds 30
make replay ASSOC=assoc-001 THROUGH=2025-01-31 SEED=1 SCALE=full
docker compose run --rm server uv run manage.py close_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01
docker compose run --rm server uv run manage.py verify_ledger --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01 --expect-replay
```

The two flags do the checking of `replay-report.json`, inside the container, so the script itself reads no JSON. For `assoc-001` the count they require is 781: one set-up, 272 assessments, 466 payments and 42 invoices.

`verify_world` counts every executed audit entry, so it passes only before a replay. `scripts/check_full_world.sh` runs it before this script, on a database it has just rebuilt, and nothing runs it afterwards.

### What the founder should see

If children 1 to 3 are built as specified, the trial balance of `assoc-001` for January 2025 is the table below. It was computed on 2026-11-24 from the event file and child 1's formulas, by a script that shares nothing with the code to be built. The oracle is the authority; a difference from this table means the world or the spec changed and is reported, not hidden.

| Fund | Account | Debit | Credit |
|---|---|---|---|
| operating | 1000 Operating cash | 303,278.00 | |
| operating | 1200 Assessments receivable | 1,388.00 | |
| operating | 2000 Accounts payable | | 61,585.36 |
| operating | 2100 Prepaid assessments | | 68,706.00 |
| operating | 2900 Due to (from) reserve fund | | 23,596.00 |
| operating | 3000 Operating fund balance | | 141,576.00 |
| operating | 4000 Assessments | | 70,788.00 |
| operating | 6100 to 6240, nine expense accounts | 61,585.36 | |
| operating | **Total** | **366,251.36** | **366,251.36** |
| reserve | 1500 Reserve cash | 802,264.00 | |
| reserve | 1900 Due from (to) operating fund | 23,596.00 | |
| reserve | 2500 Accounts payable, reserve | | 22,931.47 |
| reserve | 3500 Replacement fund balance | | 802,264.00 |
| reserve | 4500 Reserve assessments | | 23,596.00 |
| reserve | 7300 Paving | 22,931.47 | |
| reserve | **Total** | **848,791.47** | **848,791.47** |

Four units owe one month each (1,388.00). 198 units end the month in credit by one month each (68,706.00): 206 February payments arrived in January, and 8 of them went to units that had not yet paid January, settling it.

## Acceptance Criteria

Closing.

- **L4-1.** `close_period` on a month whose checks pass ends `executed`, sets the period closed with the actor and a time, and writes 24 `period_balance` rows, one per account, whose four figures equal those computed from the lines and are all zero for an account with no lines. The two totals in the result are equal.
- **L4-2.** After the close, a command dated in that month ends `rejected_invalid / period_closed` and posts nothing; the same command dated in the next month ends `executed`.
- **L4-3.** `close_period` ends `period_closed` on a closed month, `earlier_period_open` when an earlier month is open, and `no_period` for a month with no period. Each changes nothing.
- **L4-4.** `close_period` ends `rejected_invalid / not_tied`, with a detail naming the problem, and changes nothing, for each of the nine kinds of damage in L3-14 of child 3, among them the wrong reserve split, the exchanged prepaid lines, and the documents that point at a `general` entry.
- **L4-5.** Roles: `admin` and `accountant` get `executed`; `manager` and `read_only` get `denied_permission`; an agent at the default level gets `proposed` and the month stays open.
- **L4-5a.** The real `close_period` command against a post into the same month, in two real connections, in both forced orders. Post first, uncommitted, then close: the close waits, ends `executed`, and every `period_balance` row includes the post. Close first, uncommitted, then post: the post waits and ends `rejected_invalid / period_closed`, and the stored balances do not include it. No other result occurs.
- **L4-5b.** No deadlock between a reversal and a close. In two real connections: one runs `reverse_journal_entry` dated in the month and is paused straight after it has locked the association; the other runs `close_period` for that month to the end. The close finishes without waiting on the association lock and ends `executed`; the reversal, resumed, ends `rejected_invalid / period_closed`. In the other order, with the close paused straight after it has locked the period, the reversal waits; when the close commits, the reversal ends `period_closed`. Neither order raises a deadlock error.
- **L4-6.** `period_balance` refuses `UPDATE`, `DELETE` and `TRUNCATE` for both roles and is fenced.

Reading.

- **L4-7.** The trial balance endpoint lists both funds and all 24 accounts in code order, each balance in exactly one of its debit and credit fields, with fund totals and grand totals that are the sums of the rows. For a closed period every account's figures equal its `period_balance` row.
- **L4-7a.** Opening balances, with figures written out in the test and not computed by ledger code. On one association: `set_up_ledger` for 2025-01 with opening cash of 100,000 operating and 200,000 reserve; in January a `bill_assessment` of 30,000 with 6,000 reserve due January 1 and a `record_owner_payment` of 30,000 on January 10; `close_period` for January; in February a `bill_assessment` of 30,000 with 6,000 reserve due February 1, a `record_owner_payment` of 10,000 on February 5 and a `record_vendor_invoice` of 4,000 to `expense_landscaping` on February 9. The trial balance for 2025-02 then shows exactly, in cents, as opening / debits / credits / closing:

  | Account role | Opening | Debits | Credits | Closing |
  |---|---|---|---|---|
  | `operating_cash` | 130,000 Dr | 10,000 | 0 | 140,000 Dr |
  | `assessments_receivable` | 0 | 30,000 | 10,000 | 20,000 Dr |
  | `operating_payable` | 0 | 0 | 4,000 | 4,000 Cr |
  | `due_to_reserve` | 6,000 Cr | 0 | 6,000 | 12,000 Cr |
  | `operating_fund_balance` | 100,000 Cr | 0 | 0 | 100,000 Cr |
  | `operating_assessment_revenue` | 24,000 Cr | 0 | 24,000 | 48,000 Cr |
  | `expense_landscaping` | 0 | 4,000 | 0 | 4,000 Dr |
  | `reserve_cash` | 200,000 Dr | 0 | 0 | 200,000 Dr |
  | `due_from_operating` | 6,000 Dr | 6,000 | 0 | 12,000 Dr |
  | `reserve_fund_balance` | 200,000 Cr | 0 | 0 | 200,000 Cr |
  | `reserve_assessment_revenue` | 6,000 Cr | 0 | 6,000 | 12,000 Cr |

  Every other account is zero throughout. The operating fund closes at 164,000 on each side and the reserve fund at 212,000. After `close_period` for February, its 24 `period_balance` rows hold the same figures.
- **L4-7b.** While the trial balance response is built, exactly one SQL statement reads `journal_line`, and that statement also reads `ledger_period`. The test records the statements with Django's `CaptureQueriesContext`. The `status` and `closed_at` in the response are taken from the rows that statement returns, never from an earlier lookup of the period. A second test, with two real connections, proves it: the function that runs the statement is wrapped so that, just before it runs, the other connection closes the month and commits; the response then says `closed`, carries that close's `closed_at`, and its figures equal the stored `period_balance` rows.
- **L4-4a.** A later month's damage does not stop an earlier close. With the invalid February application of L3-14a in place, `close_period` for January ends `executed`, and `close_period` for February ends `rejected_invalid / not_tied`. With the January 31 application against a February 1 charge of L3-14a in place instead, `close_period` for January ends `not_tied`.
- **L4-8.** Both endpoints answer 401 without a session, and 404 for another company's association and for an association with no ledger. The trial balance endpoint also answers 404 for a `Month` with no period (`2030-01`) and 422 for anything that is not a `Month` (`2025-13`, `1999-12`, `0000-01`, `2025-1`). All four roles can read both.

Replay and oracle, at small scale.

- **L4-9.** For each of the three small-scale associations (one monthly, one quarterly, one annual), after `load_world`: `replay_events` through 2025-01-31, then `close_month` for 2025-01, then `verify_ledger`, all exit 0.
- **L4-10.** A second `replay_events` reports every command replayed and none executed, and no table's row count changes.
- **L4-11.** With `--batch-size 50`, a replay is stopped by a raised exception at the 121st event command, when the set-up and two batches of 50 event commands have been kept and 20 more are rolled back. A rerun finishes it, reporting 101 commands replayed. `close_month` then exits 0, and `verify_ledger` after it exits 0.
- **L4-12.** When one command returns anything but `executed` (an invoice number made to repeat), `replay_events` exits 1 and its output names the event type, `seq`, command and outcome.
- **L4-12b.** With `--batch-size 50`, one invoice event in a copy of `events.jsonl` has its `fund` changed from `operating` to `reserve`. `replay_events` exits 1; its output names `vendor_invoice_received`, that event's `seq`, and both fund codes; no command of the batch that held the event is kept; and every batch before it is kept.
- **L4-12a.** After January is replayed, closed and verified, one `bill_assessment` and one `record_owner_payment` dated in February are run; `verify_ledger` for January still exits 0.
- **L4-13.** `verify_ledger` exits 1 when one event's amount is changed in a copy of `events.jsonl` after the replay; when one balanced entry (debit `operating_cash`, credit `operating_assessment_revenue`) is added by raw SQL before the close; and when the replay was run with two units' ids exchanged in a copy of `id-map.json`, and `verify_ledger` is then run with the true `id-map.json`. The two units are chosen so that their payment events through the month end differ in date, amount or method; every account total is then unchanged, and only the unit-by-unit comparison can fail.
- **L4-14.** `world/oracle.py` imports nothing from `ledger`, `actions` or `django.db`, and nothing from `world.replay`.

Full scale and the browser.

- **L4-15.** `scripts/check_month_close.sh` exits 0: `assoc-001` closes January 2025, the oracle agrees with all 24 accounts to the cent, and the second run replays all 781 commands.
- **L4-16.** The first replay at full scale reports `elapsed_seconds` below 30. `verify_ledger --max-seconds 30` exits 1 when it does not, which a test shows with `--max-seconds 0.001` at small scale; and `verify_ledger --expect-replay` exits 1 when run after a first replay only.
- **L4-17.** Playwright, against that database: sign in as `admin@example.com`; follow "Trial balance" on the row of `assoc-001`'s name, which the test reads from `/repo/var/world/seed-1-full/world.json` in the `e2e` container; the page shows "Closed" and "In balance"; the operating fund's table has 16 account rows and the reserve fund's has 8; the operating totals row shows equal closing debit and credit; choosing the next month shows "Open".

Tests and regressions.

- **L4-18.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **L4-19.** No degradation of existing functionality: `make check` exits 0 from a clean state, including every earlier test, the full-world check and the existing browser test. After this child merges, `make check` exits 0 on `main`.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Unit | The oracle on a hand-written world of 2 units, 3 assessments, 3 payments and 2 invoices, with every expected figure written out; money formatting on the page, with each expected string written out: 0 gives an empty cell, 5 gives `0.05`, 100 gives `1.00`, 123456 gives `1,234.56`, 100000000 gives `1,000,000.00`, 9,007,199,254,740,990 cents (2^53 - 2) gives `90,071,992,547,409.90` and 9,007,199,254,740,991 cents (2^53 - 1) gives `90,071,992,547,409.91` (floating-point division gets the last two wrong); the response builder accepts a figure of exactly 9,007,199,254,740,991 and refuses 9,007,199,254,740,992 | +8 |
| Integration, commands | L4-1 to L4-6, with L4-4a | +13 |
| Real commit | L4-5a and L4-5b with two connections, both orders each; the concurrent close of L4-7b | +5 |
| Integration, API | L4-7, L4-7a, L4-7b, L4-8 | +10 |
| Integration, replay | L4-9 to L4-14, with L4-12a, L4-12b and the exchanged-units case of L4-13 | +12 |
| Vitest | The page: loading, closed and open months, out-of-balance alert, no ledger, month change; a month with non-zero opening balances, where each account's Opening cell shows the amount with "Dr" or "Cr" and the totals row's Opening cell is empty | +8 |
| Script | `scripts/check_month_close.sh` (L4-15, L4-16) | +1 |
| E2E | `web/e2e/trial-balance.spec.ts` (L4-17) | +1 |
| Type check | `close_period` added to `web/src/api/commands.typecheck.ts` | +1 call |

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_close_locks_the_month` | a closed month accepts nothing more | a command dated in the closed month posts | one association |
| `test_close_refuses_an_untied_ledger` | a month cannot close while the books do not tie | a ledger broken in one of nine ways closes | nine kinds of damage only |
| `test_reversal_and_close_do_not_deadlock` | a reversal and a close of the same month always both finish | either order ends in a deadlock error, or the reversal lands in a closed month | two connections on one machine; each pause is forced by the test at the first lock |
| `test_trial_balance_carries_opening_balances` | a later month's trial balance opens with the earlier month's closing figures, for debit and credit balances alike | any of the written-out February figures differs, in the response or in the stored balances | one association, two months, figures chosen by hand |
| `test_close_command_and_post_race` | the balances a close stores are the balances of everything that got into the month | a post commits into the month and is missing from the stored balances, or a post lands after the close | two connections on one machine; the order is forced with a lock, not random |
| `test_small_world_months_close_and_agree` | billing, payments and invoices for a month, replayed through the commands, give the balances and the documents an independent calculation expects, unit by unit and vendor by vendor, for monthly, quarterly and annual billing | any account, unit balance, vendor balance or document differs from the oracle, or a check reports a problem | seed 1, small scale, January 2025 only |
| `test_replay_resumes_after_crash` | a replay that stops part way can be finished without posting anything twice | the rerun fails, or a figure differs from the oracle afterwards | stopped by a raised exception, not a killed process |
| `test_verify_ledger_can_fail` | the oracle check is able to fail, including when every account total is right | a changed event amount, an extra balanced entry, or transactions recorded against the wrong unit pass `verify_ledger` | three kinds of difference only |
| `scripts/check_month_close.sh` | one full-scale association closes one month and agrees with the oracle to the cent, unit by unit and vendor by vendor | any account, unit, vendor or document differs, a check fails, the first replay takes 30 seconds or more, or the second replay executes a command | `assoc-001`, January 2025, seed 1; timing is for the founder's laptop only |
| `web/e2e/trial-balance.spec.ts` | a person can open the closed month's trial balance in a real browser and see it in balance | any step in L4-17 fails | Chromium only; one admin user |

## Rollback Plan

Revert the merge commit. The migration has reverse SQL. `make reset` discards the database, and `make check` rebuilds it.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| `close_period`, `period_balance` | 1 day | 1 hour |
| Read endpoints and the page | 1.5 days | 1.5 hours |
| Replay, `close_month`, oracle, `verify_ledger` | 1.5 days | 2 hours |
| Script, Makefile, browser test, tests, gate | 1 day | 1.5 hours |

## Files Reference

| File | Change |
|---|---|
| `server/ledger/models.py`, `server/ledger/migrations/0003_period_balance.py` | `PeriodBalance` |
| `server/ledger/commands/close_period.py` | The command |
| `server/ledger/api.py` | Two read endpoints |
| `server/homeagent/api.py:17` | The ledger router added |
| `server/world/replay.py` | Replay, and the system actor for both management commands |
| `server/world/oracle.py` | Expected balances |
| `server/world/management/commands/replay_events.py`, `close_month.py`, `verify_ledger.py` | Three management commands |
| `server/world/generator.py:33`, `:738` | `SIDE_FILES` added beside `LOADER_FILES`; `write_world` deletes `SIDE_FILES` |
| `server/actions/tests/test_permissions.py:82` | `world/replay.py` allowed to build the system actor |
| `server/conftest.py:131`, `server/tenancy/tests/test_fence.py:23` | Each test company's second association gets a ledger and its first month closed, so `period_balance` has 24 rows per company; counts updated |
| `web/src/pages/TrialBalance.tsx`, `TrialBalance.test.tsx`, `web/src/money.ts` | The page and money formatting |
| `web/src/App.tsx:82`, `web/src/pages/Associations.tsx` | Route and link |
| `web/e2e/trial-balance.spec.ts` | Browser test |
| `scripts/check_month_close.sh`, `Makefile` | The check, `make replay`, `make check` extended |
| `web/src/api/commands.typecheck.ts`, `web/openapi.json`, `web/src/api/schema.d.ts` | New operations |
| `docs/decision-logs/0015-m1-child-4-choices.md` | Choices the spec left open |
| `docs/progress/m1.md` | Progress lines, deviations, and proposed `CLAUDE.md` rows for `make replay` and `make check` |

## Out of Scope

- Reopening a month, year-end closing entries, and periods after the first twelve.
- Replaying more than one association or more than one month at full scale.
- Balance sheet, income statement, budgets, aging reports, and any export.
- Any screen that changes the ledger.
- Vendor payments, bank reconciliation, late fees.

## Related

- `docs/specs/m1-ledger.md`: parent.
- `docs/specs/m1-1-world-money.md`: the event fields this reads.
- `docs/specs/m1-3-owner-vendor-ledgers.md`: the commands this replays and the checks the close runs.
- `docs/specs/m0-3-synthetic-world.md`: the loader this follows for files, keys and reruns.
