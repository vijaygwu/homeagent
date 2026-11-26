# 0013: Choices made while building M1 child 2, the ledger core

Date: 2026-11-24
Decided by: the implementing agent, inside the room `docs/specs/m1-2-ledger-core.md` leaves. The founder accepted them as they stand on 2026-11-25, on the session's summary and without going through each item.

## Decision

Each item is a place where the spec is silent, or where the spec and the existing code did not fit, and the intent was clear enough to choose. Items 1 and 2 are the ones a reviewer should look at first.

### Where the spec and the existing code did not fit

1. **`vendor` gets its `UNIQUE (company_id, id)` key in `server/ledger/migrations/0001_initial.py`.** The spec makes `journal_line.vendor_id` a same-company reference to `vendor`, and `test_same_company_fk_everywhere` requires the two-column constraint for it. That constraint needs a `(company_id, id)` key on `vendor`, and `vendor` never had one: M0 called `company_unique` for `association`, `unit`, `person`, `staff_user` and `agent` only. The spec names one new key on a tenancy table, the one on `unit`, in `server/tenancy/migrations/0002_unit_association_key.py`. The vendor key is added with `company_unique("vendor")` in the ledger's own migration, which child 2 creates, so no shared file beyond the parent's table is touched and the tenancy migration stays exactly what the spec says it is. Reversing the ledger migration drops the key again.
2. **Django's test teardown runs the deferred constraints.** The parent says a deferred trigger never fires in a pytest-django test unless the test runs `SET CONSTRAINTS ALL IMMEDIATE` or really commits. In this stack that is not quite so: at the end of every `django_db` test, before the rollback, Django's `TestCase._fixture_teardown` calls `check_constraints()`, which is `SET CONSTRAINTS ALL IMMEDIATE`. A test that leaves an invalid entry pending therefore errors in teardown. Nothing was worked around: the tests still run the check themselves where a criterion asks for it, and still commit where it asks for a commit. The practical rule for later children is that a test must not end with a half-written entry outside a savepoint that was rolled back.

### Tables

3. **Names.** Keys that include the association are `<table>_company_association_id_uniq`; the five-column key on `ledger_account` is `ledger_account_line_key_uniq`. References that include the association are `<child>_<column>_same_association`; the five-column reference of a line to its account is `journal_line_account_fund_subledger_match`. The triggers are `journal_line_balanced`, `journal_entry_has_lines`, `journal_entry_period_open`, `ledger_period_only_closes`, and `<table>_immutable` and `<table>_no_truncate` on the two journal tables. The function that makes a table append-only is `ledger_append_only()`, which child 3 reuses.
4. **`journal_line.fund_id` is a Django foreign key too,** with its own same-company constraint, by the rule that every reference to a fenced table is one. The five-column reference is what ties it to the line's account.
5. **Checks the spec does not list but its column rules imply:** the fund code, the account's four-digit code, type and sub-ledger kind, the period status, the entry kind, a memo of 1 to 200 characters, `line_count >= 2`, the entry's actor type, `line_number >= 1` and a line number unique per entry.
6. **A period is one calendar month, by a check:** `first_day` is the first of a month and `last_day` is that month's last day.
7. **"Null while open" is a check in one direction only:** an open period has no `closed_at`, `closed_by_type` or `closed_by_id`. The other direction is left out on purpose, because the spec's own tests close a period with a bare `UPDATE` of `status`. `closed_by_type`, when set, is one of the three actor types.
8. **The period trigger refuses every update that is not a close,** including one that changes nothing and one that sets `closed_at` on a period that stays open or is already closed. The closing update may set the three `closed_*` columns in the same statement.
9. **The database does not require a `reversal` entry to name the entry it reverses,** or forbid another kind from naming one. `reverse_journal_entry` is the only code that sets the column.
10. **Indexes.** Django's default index on every foreign key is kept, which covers the spec's index on `entry_id`. The index on `(association_id, account_id)` is `journal_line_assoc_account_idx`.
11. **`REVOKE ... TRUNCATE` is written out as the spec lists it,** though `db/privileges.sql` never grants `TRUNCATE`. The audit migration does the same.
12. **The trigger messages are part of what the tests check:** `does not balance in fund`, `not the number it was posted with`, `lines, not the <n> it was posted with`, `period is closed`, `is outside its period`, `is not visible`, `a period can only be closed`, `a period is never deleted`, `<table> is append-only`.

### Posting, balances and the chart

13. **`check_lines` checks only what steps 2 and 3 say.** A zero amount, a receivable line without a unit and the like are left to the database, which refuses them, so such a call ends `failed`. Those are bugs in a caller, not something a user can send: the one payload that reaches `post_entry` in this child carries a `PositiveCents` and only accounts with no sub-ledger.
14. **`signed_cents(side, amount_cents)` and the type `Side` live in `server/ledger/posting.py`.** `Line` has exactly the spec's four fields.
15. **`INTERFUND_ROLES` lives in `server/ledger/chart.py`** beside the chart it names two accounts of.
16. **The funds are named "Operating fund" and "Reserve fund".** The spec gives codes only.
17. **`account_balances` and `fund_totals` return every account and every fund of the association,** with zero where no line is dated by `as_of`. A caller that asserts "every fund is zero" is then never looking at an empty answer.
18. **The period of a date is found by range,** `first_day <= date <= last_day`, in one statement with `FOR SHARE`.

### Commands

19. **`ledger/commands/__init__.py` imports its three modules with `import_module`, after `ADMIN_ACCOUNTANT`.** The modules take the role set from the package, as the spec says, so it must exist before they load, and an ordinary import below an assignment is a lint error.
20. **`first_period` later than `2099-01` reports `first_period_too_late`,** a custom error type like the ones in decision log 0007, item 10. A value that is not a `Month` reports Pydantic's `string_pattern_mismatch`.
21. **The line model nested in the payload is `PostJournalEntryLinePayload`.**
22. **`post_journal_entry` checks in this order:** every account belongs to the association (`wrong_association`), then none has a sub-ledger (`subledger_account`), then `post_entry`'s own checks. An account may appear on more than one line. The command takes no lock beyond the period row `post_entry` reads.
23. **`reverse_journal_entry` reads the entry, then locks its association, then checks.** The association is not known before the entry is read, and an entry never changes, so the read needs no lock. `not_reversible` is checked before `already_reversed`. The reversal copies each line's unit and vendor, which a `general` entry never has.
24. **`set_up_ledger` creates the opening entry last,** after the funds, accounts and periods, with the operating fund's two lines before the reserve fund's.

### Tests

25. **Test support that is not in the spec's file list:** `server/ledger/tests/books.py` (one association's books, payload builders, rows written by raw SQL, companies that are really committed) and `server/ledger/tests/conftest.py` (the `world` and `books` fixtures). `CompanyData` in `server/conftest.py` gained no field: the tests read the ledger's ids from the database.
26. **What `build_company` posts:** a debit of 5,000 cents to `expense_landscaping` and a credit of 5,000 to `operating_cash` on 2025-01-15, reversed on 2025-01-16.
27. **The owner role's `TRUNCATE` is a test of its own,** `test_owner_role_cannot_truncate_the_journal`, with the same card as `test_posted_entries_are_immutable`. A `TRUNCATE` waits for every other transaction that has touched the table and fails early in a transaction that has inserted, so it cannot share a test with either (M0 fact 13, and the audit tests are split the same way).
28. **`test_post_and_close_race` runs twice,** once posting through `post_journal_entry` and once by raw SQL. Through the command, the lock that makes the two wait is the `FOR SHARE` in `post_entry`; by raw SQL it is the one in the trigger. Either lock removed fails one of the two runs.
29. **The two L2-16a tests run a third call while the first is held:** a `create_unit`, or a `post_journal_entry`, for the same association. It must finish while the first still holds its lock. That is what tells `select_for_update(no_key=True)` from a plain `select_for_update()`, which the two racing calls alone cannot.
30. **The property test draws most entries so that they balance,** and most dates from open months, so that about a third of the generated calls post. It has one explicit example that ends in every way a call can end, and it requires that set of endings exactly, so no call may end `failed`.
31. **The expected chart is written out a second time in `test_commands.py`,** as the role table is in M0, so a change to the chart has to be made in two places.

## Alternatives considered

- Item 1: adding the vendor key to `server/tenancy/migrations/0002_unit_association_key.py`. Rejected because the parent's table gives that file one change, and its name says which. Stopping the build on it was the other option; the intent (a line of one company cannot name a vendor of another, L2-8) is not in doubt, and the change is one line in a file this child owns.
- Item 7: a check in both directions. It would refuse the bare `UPDATE` of `status` that the spec's tests use to close a period.
- Item 9: a check that `kind = 'reversal'` goes with `reverses_entry_id`. Left out because a later child may reverse entries in ways this one cannot foresee, and a wrong guess would be a constraint to drop.
- Item 13: refusing a zero amount in `check_lines` with a code of its own. No code for it is in the parent's list.
- Item 17: returning only the accounts and funds that have lines. Shorter, and it makes "all zero" true of an empty journal for the wrong reason.

## Tradeoffs accepted

- Item 1 means a ledger migration alters a tenancy table. It is the one place.
- Item 10: seven single-column indexes on `journal_line`. They cost time on every insert; child 4's full-scale replay will show whether any should go.
- Item 13: a caller's bug surfaces as `failed / internal_error`, with the reason in the server log only.

## Revisit

When the founder reviews child 2. Item 10 after child 4's replay is timed. Item 9 in the corrections child.
