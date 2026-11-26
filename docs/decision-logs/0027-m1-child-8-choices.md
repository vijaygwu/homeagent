# 0027: Choices made while building M1 child 8, budgets and statements

Date: 2026-11-26
Decided by: the implementing agent, inside the room `docs/specs/m1-8-budgets-statements.md` leaves. None of these items has been reviewed by the founder. The items under "Where the spec and the existing code did not fit" are the ones to look at first: each is an edit to an existing test that the spec's tables name only in part, or a place where the spec and the merged code did not fit.

## Decision

Each item is a place where the spec is silent, or where the spec and the code as merged did not fit, and the intent was clear enough to choose. No item changes a figure of the spec's tables under "What the founder should see": the second oracle gave every one of them on its first run.

The spec was amended on `main` at `ad9c645` while this child was being built, after the tables, the command, the check, the statements and their endpoints were committed. The amended text was taken into the branch as a file copy (`40d47af`) and is the text these items refer to. Where an item was first built to the earlier text and changed, the item says so.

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

17. **`budget_problems` reports once for a budget and an account,** as the amended spec words it: once when the account does not have twelve lines, and once when it is not a revenue or an expense account, however many lines it has. An asset account with one line is therefore two lines of text. The order is by the budget's first month, then the wrong first month, then the accounts in code order. Before the amendment of `ad9c645` the second was reported once for each line, which was the first text's wording; the function and its test were changed.
18. **The types a budget may name are written twice,** once in the command and once in `checks.py`, which shares no code with the commands that write.
19. **Twelve lines are the twelve months.** The check counts an account's lines and does not look at their months: the database keeps a line's month inside the budget's twelve and allows one line for an account and a month.

### Tests of the budget

20. **Where the tests are.** Test support in `server/ledger/tests/budgeting.py`. `test_budget_commands.py` (L8-1 to L8-4 and L8-6), `test_budget_real_commit.py` (L8-5), `test_budget_tables.py` (L8-7) and `test_budget_checks.py` (L8-8), all under `server/ledger/tests/`. The damage of L8-8 is in a file of its own and not a fourth table of `test_checks.py`, so that an existing test file is not edited where the spec does not ask for it.
21. **Every test of `test_budget_commands.py` begins and ends with `budget_problems` reporting nothing for every association of the company,** by an autouse fixture; the test of two adoptions at once asks it at its end.
22. **The card `test_budget_tables_refuse_changes` is one test for the app role and for the rows outside the rules.** The owner role's `UPDATE` and `DELETE`, and its `TRUNCATE`, are two more tests beside it: a `TRUNCATE` must run in a test with no fixture and no insert, for the reason `test_owner_role_cannot_truncate_the_journal` gives. That test asks for the message `ledger_budget is append-only` for the two tables truncated together, with and without `CASCADE`, which only the trigger on `ledger_budget` writes.
23. **A list of 100 lines cannot be adopted,** because the chart has 16 accounts a budget may name. The test of "101 lines" shows that 100 lines pass the payload's rules by their ending `not_found`, which is the next step.
24. **Tests beyond the plan.** The plan estimates 27 for the budget (14, 1, 9, 3); there are 27, counting each parametrized case: 14, 1, 8 and 4.

### The four statements

25. **`S` is worked out inside each statement,** by `make_date` from the period's first day and the association's `fiscal_year_start_month`, so that a function still runs one SQL statement. Every statement starts from one common table expression, `head`, which is the association, the period and `S`. No row of it means no such association, ledger or period, and then the function returns nothing.
26. **A fund is in a statement even when it has no account of the kinds listed and no row.** The statements join outward from `head` to the funds, so an empty fund is one row with nulls, which the function turns into a fund with empty lists and zero totals.
27. **A fund's payable account is found by role,** `operating_payable` or `reserve_payable`, as the commands find it, and not by its sub-ledger kind.
28. **A unit is listed when any of its four age amounts or its prepaid amount is not zero.** On sound books an open amount and a prepaid amount are never below zero, so this is "an open charge or unapplied money". On damaged books a negative amount is shown, not left out. `units_owing` counts the rows whose `owed_cents` is above zero and `units_in_credit` those whose `prepaid_cents` is.
29. **The budget's year so far is its lines for the months up to `P`.** The database keeps a budget's lines inside its twelve months, so those are the months from `S` to `P`.
30. **A fiscal year's `last_month` is its twelfth month,** the eleventh after `first_month`.
31. **`api.py` lost two underscores and changed in nothing else:** `period_out`, which `statements.py` imports, and `largest_magnitude`, which `statements_api.py` imports together with `MAX_SAFE_CENTS`, `FigureTooLarge`, `DetailOut`, `PeriodOut` and `AssociationRef`, as the amended spec lists them. The check is a function of the endpoints' module, `readable`, which raises `FigureTooLarge` the way the two builders of `api.py` do.
32. **The four endpoints share one function, `_answer`,** which turns the month into its first day, calls the statement, and answers 404 for no body and 500 for a figure too large. The response schemas are named `BalanceSheetOut`, `IncomeStatementOut`, `ReceivablesAgingOut` and `PayablesAgingOut`, with `FiscalYearOut`, `AdoptedBudgetOut`, `IncomeFiguresOut`, `IncomeAccountOut`, `IncomeFundOut`, `BalanceSheetAccountOut`, `FundBalanceOut`, `BalanceSheetFundOut`, `AgedOut`, `ReceivablesFiguresOut`, `ReceivablesItemOut`, `StatementUnitOut`, `StatementVendorOut`, `PayablesItemOut` and `PayablesFundOut` inside them.

### Tests of the statements

33. **Where the tests are.** Test support in `server/ledger/tests/reporting.py`: the statements as a test reads them, books of three months whose statements are written out by hand, an association whose year starts in July, and the one helper of L8-10, `assert_statements_tie`. `test_statements.py` (L8-9 to L8-12 and L8-14), `test_statement_properties.py` (L8-13) and `test_statements_api.py` (L8-15).
34. **`assert_statements_tie` asks more than L8-10 names.** Besides the three ties, as of every month end: every total of the four statements is the sum of its rows, each fund's three rows of the income statement are the sums and the difference for all five figures, every asset, liability and equity account of the chart is on the balance sheet, and every balance a statement shows is the one `ledger/balances.py` gives. So the helper does not hold the statements only against themselves. Every test of `test_statements.py` and `test_statements_api.py` that builds books calls it last.
35. **The six ages are seven cases:** an age of zero days, a charge due or a bill invoiced on the month's last day, is tried as well, and each case also holds that a charge or a bill dated the day after is not in the month.
36. **Whole bodies are compared where a statement is first shown.** February of the income statement, of the balance sheet and of vendors' bills by age, and January of owners' balances by age and of vendors' bills by age, are written out in full, so that a key that is missing, misnamed or in the wrong place fails.
37. **The property test runs two explicit sequences before the generated ones.** The first carries out each of the seven commands, in both funds and with dates out of order, and is refused in six ways. The second is one roofing invoice, so that a fund shows a loss. Together they make the statements show a unit that owes, a unit in credit, a vendor owed and a loss, which the test asserts, so that the property is not about empty statements. The ties are asked as of every month end of the ledger, also the months after the last entry, where only the ages move.
38. **A figure too large is put into a real body by replacing the statement's function for one request,** as the trial balance's test does: no books a test can build hold 2^53 cents. Each endpoint is tried with a row's own figure and with a total, each one cent over the limit and exactly at it, positive and negative.
39. **`test_the_exported_schema_holds_the_four_operations` reads `web/openapi.json` and `web/src/api/schema.d.ts` from the test.** The gate already fails when either differs from what `make types` writes; this test holds what L8-15 names, that the four operations are in them.
40. **Tests beyond the plan.** The plan estimates 22 for the statements, 1 property and 8 for the API; there are 28, 1 and 11, counting each parametrized case.

### The world's budget and its adoption

41. **`world_budget` raises `KeyError`** for an association that is not in the world and for a year whose figures the world does not hold. `adopt_world_budget` turns that into a `ReplayError` that names what is missing. It raises one as well when the association's ledger lacks an account the budget names, which is the case of an association that was loaded and not replayed: `<key> has no account with the role <role>; run replay_events first`.
42. **The sixteen accounts are read from the association's ledger by role and ordered by code,** in the one transaction that makes the call, with the company set, as `close_month` does it.
43. **The command's one line is `<key> <year>: adopt_budget ended <outcome>`,** followed by ` (<code>)` for a refusal, ` (replayed)` for a stored result and `: <detail>` when the call has one, which is how `reconcile_month` words a step. The wording is written again in the management command: `replay.py`'s own `_ended` is private, and the spec's table lets nothing that exists in that file change. After the line, an ending other than `executed` and a call that `--expect-replay` found carried out each raise an error with its own sentence, so the exit code is 1.
44. **`replay.py`'s module docstring is as it was.** It does not mention the adoption. The text proposed for it is in the progress file, for the founder's session.

### The second oracle and `verify_statements`

45. **What the second oracle takes from an event.** An event counts when its `date` is on or before the month's last day, as in the first oracle. A charge's age is counted from its `due_date` and an invoice's from its `date`. A unit's charges are taken by due date and then by `seq`. An invoice's fund is the event's `fund`, as in the first oracle, and an invoice is paid when a payment event names its vendor and its invoice number.
46. **A month's and a year's revenue and expenses are worked out from the events,** not as the difference of two balances of the first oracle. Only the balances as of the month's last day come from `world.oracle.expected`.
47. **`expected_statements` returns `ExpectedStatements(income, position, receivables, payables)`,** leaves only: `Aged` holds the four age amounts and no sum. The budget rule is the function `budget(world, association_key, year)` of the same module, which gives the three budget figures of each role and which `verify_statements` calls for the stored budget. `age_column(days)` says which of the four columns an age falls in. Before the amendment of `ad9c645` the result also carried the monthly budget and `Aged` a property that summed its four amounts; both were taken out.
48. **`verify_statements` prints 36 checks, and 37 with `--max-seconds`:** that each of the four statements is there; the income statement's fiscal year, its accounts, its funds and three rows of totals for each fund; the balance sheet's accounts, its funds, and for each fund its six totals as one check and that it is in balance; owners' balances by unit, their totals, the two counts, the two control accounts, and agreement with the books; the vendors' funds, and for each fund its rows, its totals, its payable account and agreement with the books; the budget as the statement names it, its 192 lines, and `budget_problems`. Rows are compared by id, and a row on one side only fails whatever it holds. Every total is worked out in the command from the oracle's leaves.
49. **`--max-seconds` times the four calls of `ledger.statements` and nothing else.** A month that has no period fails the four checks that a statement is there, and nothing else is checked. The command does not ask whether the month is closed: `verify_ledger` does.

### Tests of the world

50. **Where the tests are.** `server/world/tests/test_budget.py` (the rule on a hand-written association, and the two copies of the rule against each other for every association of both scales and both years), `test_oracle_statements.py` (a hand-written world of two units, two vendors and three months with every leaf written out; the spec's tables on the full world; the oracle's imports) and `test_replay_statements.py` (L8-17 and L8-18).
51. **The full-world test sums the oracle's leaves itself** where the spec's tables show a total, and asserts all of them: the sixteen monthly budget amounts and the four yearly totals, the twelve rows of the income statement table, Pool, Plumbing and Paving for January, the four rows of the balance sheet table with each fund in balance and no results of earlier years, and the two rows of the age table.
52. **L8-18's four cases fail exact lists of checks.** One name is allowed beside the list for the owner payment: `units owing and in credit` fails only when the changed payment moves a unit across zero.
53. **That the generator, its parameters and the first oracle are unchanged is shown by `git diff` against `0b4862e`** and by the tests that pin the world's hashes, which pass as they are. No new pin of those three files was added: it would fail on the next child's first legitimate change to them.
54. **Tests beyond the plan.** The plan estimates 8 unit tests of the world and 7 of the replay; there are 16 and 7, counting each parametrized case. Eight of the 16 are the eight ages of `age_column`.

### The page

55. **Which rows are in a table's `<tfoot>`.** The spec says "every totals row of every table is in its `<tfoot>`", and it also gives the rows of the balance sheet and of the income statement in an order in which "Total assets", "Total liabilities", "Total revenue" and "Total expenses" come before later rows. A table has one foot, and it comes last. So the foot holds the row that closes each table: "Total liabilities and fund balance", "Net income", and the totals row of each of the two tables by age, which are the two rows the spec itself calls "a totals row". The four totals inside a table stay in the body, where the spec's order puts them, with the class the foot's rows are styled by. The body of the owners' table therefore holds the units and nothing else, which is what L8-20 counts.
56. **A fund is a `<section>` named by its `<h3>`,** through `aria-labelledby`, and its table carries the fund's name as `aria-label`, as the spec asks. A test finds the fund as a region and the table inside it.
57. **What the page shows beyond the spec's list:** the heading "Statements"; links to the associations page, the trial balance, the bills and the bank page of the association; the association's name; the word Closed or Open for the month; "As of" and the month's last day above the balance sheet and the two statements by age; and "Fiscal year" with its first and last month above the income statement.
58. **The two selects stay while a statement loads, fails or has no books,** so that a person can choose another month or statement from there. The association's name and the month's state come with the statement, so they are shown under the selects, once it has arrived.
59. **An account is shown by its name, without its code.** The trial balance, one link away, shows the codes.
60. **"No budget has been adopted for this year." is said once,** above the funds' tables. With no budget the three budget cells and the two difference cells of every row are empty, the totals' among them.
61. **The owners' table is shown also when no unit owes or is in credit,** with its headings and an empty totals row. "Nothing is owed." is the vendors' text, as the spec gives it.
62. **`chooseView` is exported from `Statements.tsx`,** as `choosePeriod` is from the trial balance page, and a view that is none of the four is not written back into the address: the page shows the balance sheet and leaves the address as it was typed until a select is used.
63. **The styles** are one block appended to `web/src/styles.css`: `.statement`, `.statement-fund`, `.statement-scope` and `.statement-note`, with the heading rows of the balance sheet, the two column groups of the income statement, and the weight of a totals row.

### Tests of the page and the browser

64. **The card `test_statements_page_views` is one Vitest test of that name,** as child 6 named `test_bills_page_actions`. It holds what the card's `fails_when` names in all four views: a fund out of balance by a cent beside one in balance, a difference with its sign and a difference of zero, a statement by age a cent away from its control account, and a fund that lists nothing while its payable account is not zero. Thirteen more tests hold the rest of L8-16, one behaviour each.
65. **`web/src/pages/Bank.test.tsx` changed one expectation, outside the spec's table.** Its last test requires the links of a row of the associations page to be exactly a list, which held three. The list gained the fourth, `Statements`. The spec's row for the associations page names `Associations.test.tsx`; this is the same fact asserted in a second file, and the test fails without the edit.
66. **The browser test holds more than L8-20 names:** the Ledger cell's text, each fund's total assets and its total liabilities and fund balance from the spec's balance sheet table for February, "Units that owe: 5. Units in credit: 193.", one row in the foot of the owners' table, and that a reload keeps the month and the statement. It asserts that the number of rows it works out from `events.jsonl` is 198.
67. **The four views were looked at once in Chromium,** by screenshots of the page against the full world with two months closed, which were not kept. The figures on them were the spec's.

## Alternatives considered

- Item 5: leaving the upper bound of an amount to the payload. A row written around the command could then hold an amount no payload could, and the endpoint's check for a figure too large would be the only thing between it and the page.
- Item 6: a trigger that counts a budget's lines at commit, like the journal's line count. A budget is not part of the books, and the spec gives the rule to the check.
- Item 12: holding the first call at `month_spans`, which exists already. The call would then be held before it has looked for a budget, which proves less.

## Tradeoffs accepted

- Item 6: a budget is whole and on the right accounts because the command makes it so and the check says when it is not, not because the database does.

## Revisit

Item 6 when a budget can be changed or replaced, which is out of scope here.
