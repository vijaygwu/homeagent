# 0015: Choices made while building M1 child 4, replay and close

Date: 2026-11-25
Decided by: the implementing agent, inside the room `docs/specs/m1-4-replay-close.md` leaves. The founder has not reviewed these yet.

## Decision

Each item is a place where the spec is silent, or where the spec and the existing code did not fit, and the intent was clear enough to choose. Items 1 to 4 are the ones a reviewer should look at first. Item 1 is not a choice: it is a point the agent stopped on.

### Where the spec and the existing code did not fit

1. **One test of child 2 fails with the fixture the spec asks for, and no allowance covers the edit it needs. It is left as it is.** `test_funds_and_accounts_do_not_change_under_posted_lines` in `server/ledger/tests/test_database_rules.py` ends with `assert Fund.objects.count() == 2`: the funds of the whole test company. The spec gives each test company's second association a ledger, so the company now has four. Decision log 0017, item 4, lets this child change a test that used the second association as "the one with no ledger" in two ways only: so that it makes its own association without a ledger, or in a comment. Neither can make a count of the company's funds come out at 2. The parent's general allowance is for a test that names the fenced tables one by one, which this is not. The line that would fix it is `assert Fund.objects.count() == 4`, which asserts as much as before; it was not made, because any other change to an existing test stops the agent. Everything else was built. `make test` therefore fails on this one test until the founder's session decides.
2. **The fixture's second ledger has no opening cash.** The spec fixes the two commands `build_company` runs on the second association (`set_up_ledger`, then `close_period` for its first month) and not the opening amounts. With amounts above zero there would be a second `opening` entry in each test company, and `test_cross_company_ledger_commands` reads the company's one opening entry with `JournalEntry.objects.get(kind="opening")`. With both amounts zero no entry is posted, the journal counts in `FENCED_TABLES` stay as they were, and the 24 stored balances are all zero. Balances with figures in them are covered by the tests in `server/ledger/tests/`, which build their own books.
3. **Edits to tests of children 2 and 3, under decision log 0017, item 4.** `test_owner_commands_need_a_ledger_and_a_unit_of_the_company` used the fixture's second association as a second one with no ledger; it now makes that association itself, and asserts the same things of it. `test_cross_company_ledger_commands` has two builders that take company B's second association and its unit as "the one that has none"; the test now makes an association without a ledger, and a unit in it, for company B and hands the builders those in place of the fixture's. In `test_the_fixtures_books_tie` one comment changed: the second association now has a ledger with no entry, and the assertion under it, that the four checks report nothing for it, is unchanged and still holds.
4. **`closed_at` is the time of the closing statement, not of the transaction.** The spec says "the database's `now()`". The command writes Django's `Now()`, as every other time column of this project does, and on PostgreSQL Django compiles that to `STATEMENT_TIMESTAMP()`. Inside one command the two differ by milliseconds. The test requires `closed_at` to lie between two readings of the database's clock taken before and after the call.

### The close

5. **Checks on `period_balance` that the spec's column rules imply:** `debit_cents` and `credit_cents` are zero or more, and `closing_cents` equals `opening_cents + debit_cents - credit_cents`. Names: `period_balance_period_account_uniq`, `period_balance_debit_credit_check`, `period_balance_closing_cents_check`, the wider references `period_balance_period_id_same_association` and `period_balance_account_id_same_association`, and the triggers `period_balance_immutable` and `period_balance_no_truncate`, both calling child 2's `ledger_append_only()`.
6. **The database does not require a stored balance to belong to a closed period,** or a closed period to have 24 of them. `close_period` is the only code that writes the table, and `verify_ledger` and the tests compare what it wrote with the lines.
7. **An association with no ledger ends `no_period`,** like any month it has no period for. The spec's step 1 gives no other code.
8. **The order of the checks, and the detail when a fund is out of balance.** The close looks at the fund totals first, operating before reserve, then runs `owner_ledger_problems`, `vendor_ledger_problems`, `interfund_problems` and `document_link_problems` in that order, and reports the first problem it meets. A fund that does not sum to zero is reported as "the <code> fund is off by <n> cents as of <date>". The database refuses an entry that would cause it, so the test stands in for the totals.
9. **The figures the close stores are computed in `close_period.py`,** by `period_figures`, with one grouped query. `server/ledger/balances.py` is child 2's and is not changed. The trial balance endpoint computes the same figures a second time, in SQL, and `verify_ledger` a third time, line by line, so that the three can be compared and none takes another's word.
10. **The close takes no lock but the period's.** Two closes of one month at once: the second waits for the first, then finds the month closed.
11. **`closed_by_id` is null for the system actor,** as `actor_id` is on a journal entry.

### Tests of the close

12. **Test support that is not in the spec's file list:** `server/ledger/tests/closing.py` (the command as a test calls it, what a close stored, stored balances written by raw SQL, the January books several tests share, and threads held at a chosen point).
13. **`test_close_refuses_an_untied_ledger` runs once per kind of damage,** nine times, with the builders of child 3's `DAMAGE`. All nine are dated in March, so each run first closes January and February, which is L4-4a for nine more cases, and then requires March to be refused with the first problem the four checks report, cut to 200 characters.
14. **The pauses of L4-5b.** The reversal is held just before `post_entry`, which is the first thing it does after locking the association. The close is held just before `first_problem`, which is the first thing it runs after locking the period and looking at the earlier months.

### Reading

15. **One statement answers the whole trial balance,** the association's name included. No row then means one of three things, which the spec answers alike with 404: the association is not the company's, it has no ledger, or its ledger has no period for that month. The periods endpoint answers 404 when the association has no period, which covers the first two.
16. **A `period` that is not a `Month` is refused by Ninja before the view runs,** with its default 422 body. So is a request with no `period`, and an association id that is not a UUID.
17. **`closed_at` is written as the audit log writes a time:** ISO 8601 in UTC with six microsecond digits. `first_day` and `last_day` are `YYYY-MM-DD`.
18. **The limit of 9,007,199,254,740,991 applies to every integer of the response,** the fund totals and the grand totals included, so a response whose rows are all within it can still be refused for a total.
19. **`trial_balance_rows` is a function of its own in `server/ledger/api.py`,** so that the test of L4-7b can wrap it and have another connection close the month just before the statement runs.
20. **The second test of L4-7b also posts.** The other connection posts an entry into the month and closes it in one transaction, so the response must show the month closed and the entry in its figures, both or neither.

## Alternatives considered

- Item 1: making the edit and reporting it. The brief for this child says that any change to an existing test outside the two allowances stops the agent, and the count of funds is outside both.
- Item 2: opening cash in the fixture's second ledger, and changing `test_cross_company_ledger_commands` to pick the opening entry of the first association. That is a change to an assertion's subject that no allowance covers.
- Item 4: raw SQL with `now()` for the closing update. It would be the one time column of the project written differently from the rest, for a difference no reader of the books can see.
- Item 9: a function added to `balances.py`. The brief keeps child 2's modules as they are.
- Item 15: looking the association up first, to tell "no such association" from "no ledger". The spec answers both alike, and a second statement is one more thing that could read a different moment.

## Tradeoffs accepted

- Item 1: `make test` is red on one test until the founder's session allows the count to change.
- Item 2: the fixture's stored balances are all zero.
- Item 6: a stored balance written around the command would not be caught by the database.
- Item 18: a legitimate ledger whose totals pass 90 trillion dollars cannot be shown. No balance in the synthetic world comes within a factor of a million of it.

## Revisit

When the founder reviews child 4. Item 1 at once.
