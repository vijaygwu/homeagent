# M1 child 2: ledger core, version 1

Parent: `docs/specs/m1-ledger.md`. Branch: `m1-2-ledger-core`. Depends on nothing beyond `main`; may be built while child 1 is built.

## Context

Nothing in homeagent can hold a debit or a credit. This child adds the general ledger: funds, a chart of accounts, monthly periods and a journal, with the ledger rules enforced by the database so that a wrong entry from any caller, person or agent, fails loudly. It adds three commands. It has no owner or vendor documents and no screen.

## Current State

Verified 2026-11-24 on `main` at `827a8f2`:

- `INSTALLED_APPS` in `server/homeagent/settings.py:26` ends `"accounts", "tenancy", "actions", "audit", "world"`. There is no `ledger` app.
- A command is a class decorated with `@register` (`server/actions/registry.py:104`). `server/actions/apps.py` imports `actions.commands` when the app is ready, and `server/actions/api.py:102` adds `POST /api/commands/<name>` for every command registered by the time the URL configuration loads.
- A handler receives `ctx: CommandContext` with `actor`, `company_id` and `request_id` (`server/actions/actor.py:45`). It does not receive the command's name.
- `Cents` in `server/actions/registry.py:216` is a strict integer from 0 to 10^12.
- `execute()` runs the handler in a nested `transaction.atomic()`. An exception other than `CommandError` or `CommandDenied` ends the call as `failed / internal_error` with the handler's rows rolled back and the audit entry kept.
- `unit` has `UNIQUE (company_id, id)` and no key that includes `association_id` (`server/tenancy/migrations/0001_initial.py:458`).
- `server/tenancy/tests/test_fence.py:227` requires every table with a `company_id` column to be in `FENCED_TABLES`, and `test_cross_company_commands` in `server/actions/tests/test_api.py:158` requires every such table to hold rows for both test companies.
- Three tests compare the registry with the 14 commands of `server/actions/commands/`: `test_registry_holds_the_14_commands_and_test_spend` and `test_test_spend_is_registered_only_under_testing` in `server/actions/tests/test_registry.py`, and `_commands_that_take_an_id` in `server/actions/tests/test_api.py:145`.

## Proposed Change

Add the Django app `ledger` at `server/ledger/`, listed in `INSTALLED_APPS` after `"audit"`. `LedgerConfig.ready()` imports `ledger.commands`, which registers the commands, in the same way `ActionsConfig` does.

### Tables

Every table has `id uuid` (primary key, `db_default=UUID7()`), `created_at timestamptz` (`db_default=Now()`) unless another time column is named, `company_id`, the fence policy with `FORCE`, and `UNIQUE (company_id, id)`. Every reference to another fenced table is a Django `ForeignKey` with the two-column same-company constraint from `same_company_fk`, as the parent's conventions require. The wider references named in the tables below are added on top of those.

**`ledger_fund`**

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | same-company reference to `association` |
| `code` | text | `operating` or `reserve`; unique per association |
| `name` | text | |

Extra key: `UNIQUE (company_id, association_id, id)`.

**`ledger_account`**

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | |
| `fund_id` | uuid | `(company_id, association_id, fund_id)` references `ledger_fund (company_id, association_id, id)` |
| `code` | text | four digits; unique per association |
| `role` | text | unique per association |
| `name` | text | |
| `type` | text | `asset`, `liability`, `equity`, `revenue` or `expense` |
| `subledger` | text | `none`, `owner` or `vendor` |

Extra keys: `UNIQUE (company_id, association_id, id)`, which later tables reference, and `UNIQUE (company_id, association_id, id, fund_id, subledger)`, which `journal_line` references.

**`ledger_period`**

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | |
| `first_day`, `last_day` | date | the first and last day of one calendar month; `first_day` unique per association |
| `status` | text | `open` or `closed`, default `open` |
| `closed_at` | timestamptz | null while open |
| `closed_by_type`, `closed_by_id` | text, uuid | the actor that closed it; null while open |

Extra key: `UNIQUE (company_id, association_id, id)`.

**`journal_entry`**

| Column | Type | Rule |
|---|---|---|
| `posted_at` | timestamptz | `db_default=Now()`; replaces `created_at` |
| `association_id` | uuid | |
| `period_id` | uuid | `(company_id, association_id, period_id)` references `ledger_period` |
| `entry_date` | date | inside the period |
| `kind` | text | `opening`, `general`, `reversal`, `assessment`, `owner_payment`, `prepaid_application` or `vendor_invoice` |
| `memo` | text | 1 to 200 characters |
| `line_count` | smallint | the number of lines the entry was posted with; at least 2 |
| `actor_type`, `actor_id` | text, uuid | from `ctx.actor`; `actor_id` is null for the system actor |
| `command_name` | text | the command that posted it |
| `request_id` | uuid | `ctx.request_id`, the same value as the call's audit entry |
| `reverses_entry_id` | uuid | null, or the entry this one reverses: `(company_id, association_id, reverses_entry_id)` references `journal_entry`, so a reversal is in the same association; unique when not null |

Extra key: `UNIQUE (company_id, association_id, id)`.

**`journal_line`**

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | |
| `entry_id` | uuid | `(company_id, association_id, entry_id)` references `journal_entry` |
| `line_number` | smallint | from 1; unique per entry |
| `account_id`, `fund_id`, `subledger` | uuid, uuid, text | `(company_id, association_id, account_id, fund_id, subledger)` references `ledger_account (company_id, association_id, id, fund_id, subledger)` |
| `unit_id` | uuid | null, or `(company_id, association_id, unit_id)` references `unit (company_id, association_id, id)` |
| `vendor_id` | uuid | null, or a same-company reference to `vendor` |
| `amount_cents` | bigint | `CHECK (amount_cents <> 0)`; positive is a debit |

Checks: `(subledger = 'owner') = (unit_id IS NOT NULL)` and `(subledger = 'vendor') = (vendor_id IS NOT NULL)`. Index on `entry_id`, and on `(association_id, account_id)`.

`server/tenancy/migrations/0002_unit_association_key.py` adds `UNIQUE (company_id, association_id, id)` to `unit`, which the `unit_id` reference needs.

### Rules enforced by the database

All in `server/ledger/migrations/0001_initial.py` as `RunSQL` with reverse SQL. This section is the authority for what each trigger must do, and it is complete without any other file. The prototype in `../homeagent-spike/m1/` is outside the repository and is optional reading: if it is present, `schema3.sql` is the version that matches this section, `tests3.sql` and `tests4.sql` show lines being refused on a committed entry, and `schema.sql` and `schema2.sql` are earlier versions, of which `schema2.sql` has the hole described next and must not be copied.

| Rule | How |
|---|---|
| 1 and 2: an entry balances inside every fund | Constraint trigger `journal_line_balanced`, `AFTER INSERT ON journal_line`, `DEFERRABLE INITIALLY DEFERRED`: for the new line's entry, any fund whose `amount_cents` do not sum to zero raises. |
| An entry has exactly the lines it was posted with | The same trigger raises unless the entry's number of lines equals its `line_count`. The comparison is `IS DISTINCT FROM`, never `<>`: if the trigger cannot see the entry, because `app.company_id` was changed or cleared after the insert, the count it reads is null and the commit must still fail (prototype fact 13). Constraint trigger `journal_entry_has_lines`, `AFTER INSERT ON journal_entry`, deferred in the same way, makes the same comparison, so an entry with no lines is caught too. Together with rule 4 this means no line can be added to an entry once its transaction has committed, in an open month or a closed one (prototype fact 12). |
| 4: posted entries are never edited or deleted | `REVOKE UPDATE, DELETE, TRUNCATE ON journal_entry, journal_line FROM homeagent_app`, and `BEFORE UPDATE OR DELETE` row triggers and a `BEFORE TRUNCATE` trigger that raise for every role, as `audit_entry` has. |
| 5: nothing posts into a closed period | `BEFORE INSERT` trigger on `journal_entry`: reads the period `FOR SHARE`; raises if it is not visible, not `open`, or `entry_date` is outside it. |
| A period only closes | `REVOKE DELETE, TRUNCATE ON ledger_period FROM homeagent_app`, and a `BEFORE UPDATE OR DELETE` trigger on `ledger_period`: `DELETE` raises; an update must change `status` from `open` to `closed` and leave `id`, `company_id`, `association_id`, `first_day` and `last_day` as they were. |
| 6: integer cents | `bigint`, and the non-zero check. |
| 7: who, through what, when | `actor_type`, `command_name`, `request_id` and `posted_at` are `NOT NULL`. |
| 8: one association, one company | The composite references above, and the fence. |
| Funds and accounts do not change under posted lines | `ledger_fund` and `ledger_account`: `REVOKE UPDATE, DELETE, TRUNCATE` from the app role. Renaming an account is a later child. |

`db/privileges.sql` grants the app role `SELECT, INSERT, UPDATE, DELETE` on every new table by default. The migration revokes what the rules above name, so that the app role is left with `SELECT, INSERT` on all five tables and `UPDATE` on `ledger_period` only. `SELECT ... FOR SHARE` needs the `UPDATE` privilege, which is why only the period row is read that way.

### Posting

`server/ledger/posting.py` holds the one function that writes entries. Every ledger command in every child calls it and nothing else inserts into the two journal tables.

```python
@dataclass(frozen=True)
class Line:
    account: Account
    amount_cents: int            # signed; positive is a debit
    unit_id: UUID | None = None
    vendor_id: UUID | None = None

def post_entry(
    ctx: CommandContext, *, association_id: UUID, entry_date: date, kind: str,
    memo: str, command_name: str, lines: Sequence[Line],
    reverses: JournalEntry | None = None,
) -> JournalEntry: ...
```

In order:

1. Find the period of `association_id` that contains `entry_date`, reading the row with raw SQL and `FOR SHARE`. None: `CommandError("no_period")`. Closed: `CommandError("period_closed")`.
2. Fewer than two lines, or any fund whose lines do not sum to zero: `CommandError("unbalanced")`.
3. The lines on the accounts with roles `due_to_reserve` and `due_from_operating`, taken together, must sum to zero, so that what one fund owes always equals what the other is owed. Otherwise `CommandError("unbalanced")`. Steps 2 and 3 are one module-level function, `check_lines(lines)`, which `post_entry` calls and a test can replace.
4. Insert the entry with `line_count` set to the number of lines, then the lines with `line_number` in the order given, each line taking `fund_id` and `subledger` from its account.
5. Run `SET CONSTRAINTS journal_line_balanced, journal_entry_has_lines IMMEDIATE`, then the same statement with `DEFERRED` (prototype facts 3 and 4). A database error here means step 2 or 4 has a bug; it is not caught, so the call ends `failed`.

Step 3 is a rule of `post_entry`, not of the database. A line written around `post_entry` could break it, and child 4's close would then refuse the month.

### Commands

Role set `ADMIN_ACCOUNTANT = frozenset({"admin", "accountant"})` is defined in `server/ledger/commands/__init__.py`. `server/ledger/types.py` defines `PositiveCents = Annotated[int, Field(strict=True, ge=1, le=10**12)]`, the type of every amount in a ledger payload that must be above zero, here and in children 3 and 4. An amount that may be zero uses the existing `Cents`. The same file defines `Month`, a string matching `^20[0-9]{2}-(0[1-9]|1[0-2])$`, that is a year from 2000 to 2099 and a month from 01 to 12. It is the type of every `YYYY-MM` field in a payload; anything else ends `validation_error`. `set_up_ledger` also refuses a `first_period` later than `2099-01` with `validation_error`, so that all twelve periods it creates are themselves a `Month` and can be closed and read. Payload and result class names follow the existing pattern (`SetUpLedgerPayload`, `SetUpLedgerResult`). Every ledger payload, and every model nested in one such as a journal line, subclasses `CommandPayload`, which `test_every_payload_forbids_unknown_fields_and_strips_strings` requires of every registered command. All three: `permission_roles = ADMIN_ACCOUNTANT`, `moves_money = False`, `association_of` returns the association.

**`set_up_ledger`**

Payload: `{association_id, first_period: Month, opening_operating_cash_cents: Cents, opening_reserve_cash_cents: Cents}`.

Creates the two funds and 24 accounts of the parent's chart (kept as data in `server/ledger/chart.py`), and 12 consecutive monthly periods starting at `first_period`, all open. If either opening amount is above zero it posts one `opening` entry dated the first day of `first_period`, memo "Opening balances": per fund with an amount, debit that fund's cash and credit that fund's balance account.

The handler first locks the association row with `select_for_update(no_key=True)`, so that of two calls at the same time with different idempotency keys the second waits, then finds the funds and ends `already_set_up`.

Errors: `already_set_up` if the association has a fund. Result: `{operating_fund_id, reserve_fund_id, first_period_id, opening_entry_id}` with `opening_entry_id` null when both amounts are zero.

**`post_journal_entry`**

Payload: `{association_id, entry_date: IsoDate, memo: Text, lines: [{account_id, side: "debit" | "credit", amount_cents: PositiveCents}]}` with 2 to 100 lines.

`references` names the association and every account, so an unknown id or another company's id ends `not_found`. Then: an account of another association ends `wrong_association`; an account whose `subledger` is not `none` ends `subledger_account`. An association with no ledger has no accounts, so it is covered by `not_found` and `wrong_association`. Posts a `general` entry through `post_entry`. Result: `{entry_id}`.

**`reverse_journal_entry`**

Payload: `{entry_id, entry_date: IsoDate, memo: Text}`. `references` names the entry, so an unknown id or another company's id ends `not_found`; `association_of` returns the entry's association.

The handler first locks the entry's association row with `select_for_update(no_key=True)`. Journal rows cannot be locked, because the app role has no `UPDATE` privilege on them. Of two reversals of one entry at the same time, the second waits, then ends `already_reversed`. The lock must be the no-key kind: a plain `FOR UPDATE` on the association would block the foreign-key check of any insert that references it, and a close that holds the period lock and then inserts its balances would deadlock with a reversal that holds the association and then asks for the period.

Errors: `not_reversible` unless the entry's kind is `general`; `already_reversed` if an entry already reverses it. Posts a `reversal` entry dated `entry_date` with every line's amount negated, in the same line order, and `reverses_entry_id` set. `entry_date` need not be in the original's period, so an entry in a closed month is corrected in an open one. Result: `{entry_id}`.

### Balances

`server/ledger/balances.py` holds read functions used by tests here and by children 3 and 4. Each takes `association_id` and an `as_of` date and counts lines of entries dated on or before it:

- `account_balances(association_id, as_of) -> dict[UUID, int]`: signed sum per account.
- `fund_totals(association_id, as_of) -> dict[UUID, int]`: signed sum per fund. Always zero for every fund if the rules hold.

### Edits to existing tests

These keep three tests about the 14 commands of `server/actions/commands/`, which is what they were written to check. They are reported under rule 3.

- `test_registry_holds_the_14_commands_and_test_spend`: build `commands` from the registered commands whose class `__module__` starts with `actions.commands.`.
- `test_test_spend_is_registered_only_under_testing`: the script run in the fresh process prints only the names of commands whose class `__module__` starts with `actions.commands.`.
- `_commands_that_take_an_id`: the same filter.

The ledger's commands get the same protection from new tests in `server/ledger/tests/`: a registry test listing exactly the ledger's command names and roles, and `test_cross_company_ledger_commands`, which makes the assertions of `test_cross_company_commands` for every ledger command that takes an id.

`expected_counts()` in `server/world/tests/loading.py:115` gains the five new tables, each with a count of 0, so that the loader tests' exact comparison of table counts still holds.

`build_company` in `server/conftest.py` runs, for each test company: `set_up_ledger` on its first association with `first_period` 2025-01 and opening amounts of 100,000 and 200,000 cents, one balanced `post_journal_entry` dated 2025-01-15, and one `reverse_journal_entry` of it dated 2025-01-16. `FENCED_TABLES` gains the five tables with the resulting row counts, and the counts for `command_result` and `audit_entry` rise by three.

## Acceptance Criteria

Database rules. Each is checked with rows written by raw SQL as the app role, and each refusal is also checked for the owner role where the table says "every role".

- **L2-1.** An entry whose lines are off by one cent in total is refused at `SET CONSTRAINTS ALL IMMEDIATE`, and, in a test that really commits, at `COMMIT`.
- **L2-2.** An entry that balances in total but not inside each fund is refused the same two ways.
- **L2-3.** An entry with no line, an entry with one line, and an entry with fewer or more lines than its `line_count` are refused. A balanced pair of lines added to an entry that is already committed is refused at `COMMIT`, both while its month is open and after the month is closed, and also when `app.company_id` is set to another company or to the empty string between the insert and the `COMMIT`. An entry off by one cent is refused under the same switch.
- **L2-4.** `UPDATE`, `DELETE` and `TRUNCATE` on `journal_entry` and `journal_line` are refused for the app role and for the owner role.
- **L2-5.** An entry dated in a closed period, an entry dated outside its period, and an entry naming another company's period are refused.
- **L2-6.** A period refuses reopening, a change to its dates, and deletion.
- **L2-7.** A line is refused when its account belongs to another association, when its `fund_id` is not its account's, when its `subledger` is not its account's, when it is an owner line without a unit or a non-owner line with one, when it is a vendor line without a vendor or a non-vendor line with one, when its unit belongs to another association, and when its amount is zero.
- **L2-8.** With company A set, no ledger row of company B is visible or writable, and a line of A cannot name an account, period, unit or vendor of B.

Commands.

- **L2-8a.** `first_period` of `2000-01` and `2099-01` are accepted and give twelve periods each, the last being December 2099 in the second case. `2099-02`, `2099-12`, `1999-12`, `2100-01`, `0000-01`, `2025-13`, `2025-1` and `2025-01-01` end `rejected_invalid / validation_error` and create nothing.
- **L2-9.** `set_up_ledger` on a fresh association creates 2 funds, 24 accounts with exactly the codes, roles, names, types, funds and sub-ledger kinds of the parent's chart, 12 open periods, and one opening entry of four lines when both amounts are above zero. A second call ends `rejected_invalid / already_set_up` and changes nothing. With both amounts zero there is no entry.
- **L2-10.** `post_journal_entry` with balanced lines in two funds ends `executed`, and the stored lines have the signs, funds and line numbers of the payload.
- **L2-11.** `post_journal_entry` ends `rejected_invalid` with the stated code and writes no entry for each of: unbalanced in total; unbalanced inside a fund; balanced inside each fund but moving `due_from_operating` without `due_to_reserve` (debit `due_from_operating`, credit `reserve_fund_balance`), which ends `unbalanced`; an account of another association; a sub-ledger account; a date with no period; a date in a closed period. It ends `not_found` for an unknown account.
- **L2-12.** `reverse_journal_entry` posts the negated lines; the original and the reversal together sum to zero per account. A second reversal ends `already_reversed`. Reversing an `opening` entry ends `not_reversible`.
- **L2-13.** Every entry records the calling actor's type and id, the command's name and the request id of its audit entry. An entry posted by a staff user over HTTP and one posted by the system actor in process both satisfy this. An entry posted when a proposal is approved records the approving staff user, the name of the proposed command (not `approve_proposal`), and the request id of the approval, because `approve_proposal` runs the stored command's handler with its own context (`server/actions/commands/approve_proposal.py:116`).
- **L2-14.** Roles: `admin` and `accountant` get `executed` for all three commands; `manager` and `read_only` get `denied_permission`; an agent at the default level gets `proposed` and no entry, and approving the proposal posts the entry.
- **L2-15.** A replayed call (same idempotency key and payload) returns the stored result and posts nothing more.
- **L2-15a.** The early check is what keeps a failed call's audit entry. In a test that really commits, `check_lines` is replaced by a function that accepts anything, and `post_journal_entry` is called with lines that are off by one cent. The call ends `failed / internal_error`; after the commit there is exactly one audit entry for it, with outcome `failed`, and no journal entry or line. With the `SET CONSTRAINTS ... IMMEDIATE` of step 5 removed, the same test fails, because the error would surface at the outer `COMMIT` and take the audit entry with it.
- **L2-16.** Property: for any sequence of `post_journal_entry` and `reverse_journal_entry` calls with randomly generated lines, every call that ends `executed` leaves `fund_totals` at zero for every fund, and every call that ends otherwise leaves the journal unchanged.
- **L2-16a.** Two `set_up_ledger` calls for one association with different idempotency keys, run at the same time in two real connections: one ends `executed`, the other `rejected_invalid / already_set_up`, and the association has 2 funds and 24 accounts. Two `reverse_journal_entry` calls for one entry, the same way: one `executed`, the other `already_reversed`, and one reversal exists.
- **L2-17.** A post into a period and a close of that period, run at the same time in two real connections, give one of two results and no other: the entry is in and the close saw it, or the post failed with the period closed. The close here is the `UPDATE` of `status` by raw SQL, which tests the trigger and the lock; the real `close_period` command gets the same test in child 4 (L4-5a). "The close saw it" is observed like this: straight after its `UPDATE`, in the same transaction, the closing connection counts the entries of that period and the test keeps the number. When the post wins, that number includes the posted entry; when the close wins, it does not, and the post fails.

Tests and regressions.

- **L2-18.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **L2-19.** No degradation of existing functionality: `make check` exits 0 from a clean state. The three edited tests still assert everything they asserted about the 14 commands. After this child merges, `make check` exits 0 on `main`.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Unit | The chart data: 24 rows, unique codes and roles, every expense role names a vendor trade; `Line` sign handling; the per-fund balance check in `post_entry` | +6 |
| Integration, database | L2-1 to L2-8 by raw SQL | +14 |
| Integration, commands | L2-8a to L2-15, in process and over HTTP | +18 |
| Property | L2-16 with Hypothesis | +1 |
| Real commit | L2-1 and L2-3 at `COMMIT`; L2-15a; L2-16a and L2-17 with two connections | +6 |
| Type check | Three commands added to `web/src/api/commands.typecheck.ts` | +3 calls |

The close command is child 4. Where a test here needs a closed period, it closes one with an `UPDATE` of `status` as the app role, which the period trigger allows.

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_unbalanced_entry_cannot_commit` | an entry that does not balance inside every fund never reaches the database | a one-cent difference, or a cross-fund imbalance, commits | one association; raw SQL, not a command |
| `test_database_refusal_inside_a_command_keeps_the_audit_entry` | a posting bug the database catches ends the call as `failed` and leaves its audit entry | the audit entry is missing after the commit, the outcome is not `failed`, or journal rows remain | the bug is simulated by replacing `check_lines`; one command |
| `test_lines_cannot_be_added_to_a_posted_entry` | a posted entry keeps exactly the lines it was posted with | a balanced pair added to a committed entry commits, in an open or a closed month, with or without the company setting being switched before the commit | really commits; one entry |
| `test_posted_entries_are_immutable` | posted entries and lines cannot be edited or deleted by any role | an `UPDATE`, `DELETE` or `TRUNCATE` succeeds for the app role or the owner role | the owner role can still drop the triggers |
| `test_closed_period_refuses_entries` | nothing posts into a closed month | an insert dated in a closed period succeeds | does not cover the close command, which is child 4 |
| `test_line_references_stay_in_one_association` | a line touches only its own association's accounts and units | a line naming another association's account or unit, or another company's row, is accepted | vendors are company-wide by design |
| `test_post_and_close_race` | closing a month and posting into it cannot both win | the entry is in a closed period that did not see it, or both fail | two connections on one machine; timing is forced with a lock, not random |
| `test_ledger_commands_keep_funds_balanced` | no sequence of commands unbalances a fund | after an executed call a fund's total is not zero, or a refused call changed the journal | generated lines on one association; 100 examples |
| `test_cross_company_ledger_commands` | no ledger command changes or reveals another company's rows | a command with company B's ids returns anything but `not_found`, or a row of B changes | covers the ledger commands that take an id |

## Rollback Plan

Revert the merge commit. The two new migrations have reverse SQL. `make reset` discards the database.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| App, models, two migrations with triggers and fence | 2 days | 2 hours |
| `post_entry`, balances, three commands | 1.5 days | 1.5 hours |
| Fixture and existing-test edits, type check file | 0.5 day | 30 minutes |
| Tests, deliberate breaks, gate | 2 days | 2 hours |

## Files Reference

| File | Change |
|---|---|
| `server/ledger/__init__.py`, `apps.py`, `models.py` | New app and five models |
| `server/ledger/migrations/0001_initial.py` | Tables, keys, triggers, grants, fence |
| `server/tenancy/migrations/0002_unit_association_key.py` | One unique key on `unit` |
| `server/ledger/chart.py` | The standard chart as data |
| `server/ledger/posting.py` | `Line`, `post_entry` |
| `server/ledger/types.py` | `PositiveCents`, `Month` |
| `server/ledger/balances.py` | `account_balances`, `fund_totals` |
| `server/ledger/commands/__init__.py`, `set_up_ledger.py`, `post_journal_entry.py`, `reverse_journal_entry.py` | Three commands |
| `server/ledger/tests/` | The tests above |
| `server/homeagent/settings.py:26` | `"ledger"` in `INSTALLED_APPS` |
| `server/conftest.py:131` | `build_company` extended |
| `server/tenancy/tests/test_fence.py:23` | `FENCED_TABLES` extended |
| `server/world/tests/loading.py:115` | Five tables added to `expected_counts()` with 0 |
| `server/actions/tests/test_registry.py:34`, `:69`; `server/actions/tests/test_api.py:145` | The three edits |
| `web/src/api/commands.typecheck.ts`, `web/openapi.json`, `web/src/api/schema.d.ts` | New operations; the two generated files regenerated by `make types` |
| `docs/decision-logs/0013-m1-child-2-choices.md` | Choices the spec left open |
| `docs/progress/m1.md` | Progress lines and deviations |

## Out of Scope

- Owner charges, payments, applications and vendor bills (child 3).
- Closing a period, the trial balance endpoint and page, replay (child 4).
- Read endpoints for the chart or the journal.
- Renaming or adding accounts, a third fund, periods beyond the first twelve months.
- Reversing any entry that is not `general`.

## Related

- `docs/specs/m1-ledger.md`: parent, with the chart and the prototype facts.
- `docs/specs/m0-2-actions-audit.md`: the command path this uses.
- `../homeagent-spike/m1/`: the prototype SQL.
