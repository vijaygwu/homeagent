# 0027: Choices made while building M1 child 8, budgets and statements

Date: 2026-11-26
Decided by: the implementing agent, inside the room `docs/specs/m1-8-budgets-statements.md` leaves. None of these items has been reviewed by the founder. The items under "Where the spec and the existing code did not fit" are the ones to look at first: each is an edit to an existing test that the spec's tables name only in part, or a place where the spec and the merged code did not fit.

## Decision

Each item is a place where the spec is silent, or where the spec and the code as merged did not fit, and the intent was clear enough to choose. No item changes a figure of the spec's tables under "What the founder should see": the second oracle gave every one of them on its first run.

### Where the spec and the existing code did not fit

1. **`test_registry.py` changed in four places the spec's row covers and two it does not name.** The row allows `LEDGER_ROLE_TABLE`, `LEDGER_MOVES_MONEY`, `LEDGER_AGENT_MAY_NOT_EXECUTE`, the cross-company builders and the count of calls to gain `adopt_budget`, and the comment above `LEDGER_AGENT_MAY_NOT_EXECUTE` to gain the second reason. Five builders were added, so `calls == 33` became `calls == 38`. Not named: the two docstrings that say "sixteen" commands now say "seventeen", and the comment above `LEDGER_ROLE_TABLE` names this spec among the specs the table is copied from. No assertion was removed or loosened.
2. **`SAME_COMPANY_REFERENCES` in `test_fence.py` gained the four references of the two budget tables.** The spec's row for the file speaks of "the fixture and the counts". The parent's table allows it in so many words: "New same-company references added where the test lists them." The set is compared with `<=`, so leaving them out would have passed; they are listed so that the table stays what its comment says it is.

### Tables

3. **The models are `Budget` and `BudgetLine`,** in `server/ledger/models.py`, on the tables `ledger_budget` and `ledger_budget_line`.
4. **Names.** Unique keys: `ledger_budget_association_first_month_uniq` and `ledger_budget_line_budget_account_month_uniq`. The wider key on `ledger_budget`: `ledger_budget_company_association_id_first_month_uniq`. References that include the association: `ledger_budget_line_budget_id_same_association`, which is the four-column one and so also carries `first_month`, and `ledger_budget_line_account_id_same_association`. Triggers: `<table>_immutable` and `<table>_no_truncate`, both calling child 2's `ledger_append_only()`.
5. **Checks the spec's column rules imply.** A budget's `first_month` is the first of a month; its actor's type is one of the three and its actor's id is null exactly when the type is `system`, as on `vendor_bill_approval`. A line's `month` is the first of a month, not before `first_month` and before `first_month` plus one year; its amount is from 0 to 10^12 in the database as well as in the payload.
6. **What the database does not enforce, on purpose.** That an account of a budget has twelve lines, that a line's account is a revenue or an expense account, and that a budget's first month is the association's `fiscal_year_start_month`. L8-8 needs rows that break each of these to be accepted, so that `budget_problems` can be shown to catch them.
7. **Every reference of the two tables is `PROTECT`,** like the ledger's others except the two to a bill.
8. **`REVOKE ... TRUNCATE` is written out,** as in the earlier migrations, though `db/privileges.sql` never grants it.

### The command

9. **An account named twice ends `validation_error` with the type `repeated_account`.** The existing `unique_ids` validator takes a list of ids; here the ids are inside the lines, so the payload has a validator of its own.
10. **`adopted_on` is required.** The spec's payload gives it no default. It may be any date, also one before the fiscal year.
11. **"No ledger" is decided by the absence of a fund,** as the bills endpoint and the bank accounts endpoint decide it.
12. **The insert is a function of its own, `insert_budget`,** called last by the handler, so that the test of two adoptions at once can hold the first call there: after it has locked the association and found no budget for the year, and before it writes.
13. **The twelve months are worked out with `month_spans` of `set_up_ledger`.** A year that starts in July 2099 ends in June 2100, which is a date like any other: `Month` limits the first month, not the twelfth.
14. **Lines are stored in the payload's order, accounts first and months within.** Nothing reads that order: the statements and the check order by account code and month.

### Fixture and existing tests

15. **`CompanyData` did not grow.** The cross-company builders for `adopt_budget` need an association and accounts, which `Books` already gives them.
16. **The five builders** put company B's association with a ledger, B's association with none, one of B's accounts among the caller's own, B's accounts alone, and a payload that is all B's and would be valid had B made it. They ask for the fiscal year from 2026-01, which neither company has adopted, so `not_found` is not `already_adopted` in disguise.

### The check

17. **`budget_problems` reports a line on an account a budget may not name once for each such line,** which is the spec's wording, and an account that does not have twelve lines once. An asset account with one line is therefore two lines of text. The order is by the budget's first month, then the wrong first month, then the accounts in code order.
18. **The types a budget may name are written twice,** once in the command and once in `checks.py`, which shares no code with the commands that write.
19. **Twelve lines are the twelve months.** The check counts an account's lines and does not look at their months: the database keeps a line's month inside the budget's twelve and allows one line for an account and a month.

### Tests of the budget

20. **Where the tests are.** Test support in `server/ledger/tests/budgeting.py`. `test_budget_commands.py` (L8-1 to L8-4 and L8-6), `test_budget_real_commit.py` (L8-5), `test_budget_tables.py` (L8-7) and `test_budget_checks.py` (L8-8), all under `server/ledger/tests/`. The damage of L8-8 is in a file of its own and not a fourth table of `test_checks.py`, so that an existing test file is not edited where the spec does not ask for it.
21. **Every test of `test_budget_commands.py` begins and ends with `budget_problems` reporting nothing for every association of the company,** by an autouse fixture; the test of two adoptions at once asks it at its end.
22. **The card `test_budget_tables_refuse_changes` is one test for the app role and for the rows outside the rules.** The owner role's `UPDATE` and `DELETE`, and its `TRUNCATE`, are two more tests beside it: a `TRUNCATE` must run in a test with no fixture and no insert, for the reason `test_owner_role_cannot_truncate_the_journal` gives. That test asks for the message `ledger_budget is append-only` for the two tables truncated together, with and without `CASCADE`, which only the trigger on `ledger_budget` writes.
23. **A list of 100 lines cannot be adopted,** because the chart has 16 accounts a budget may name. The test of "101 lines" shows that 100 lines pass the payload's rules by their ending `not_found`, which is the next step.
24. **Tests beyond the plan.** The plan estimates 27 for the budget (14, 1, 9, 3); there are 27, counting each parametrized case: 14, 1, 8 and 4.

## Alternatives considered

- Item 5: leaving the upper bound of an amount to the payload. A row written around the command could then hold an amount no payload could, and the endpoint's check for a figure too large would be the only thing between it and the page.
- Item 6: a trigger that counts a budget's lines at commit, like the journal's line count. A budget is not part of the books, and the spec gives the rule to the check.
- Item 12: holding the first call at `month_spans`, which exists already. The call would then be held before it has looked for a budget, which proves less.

## Tradeoffs accepted

- Item 6: a budget is whole and on the right accounts because the command makes it so and the check says when it is not, not because the database does.

## Revisit

Item 6 when a budget can be changed or replaced, which is out of scope here.
