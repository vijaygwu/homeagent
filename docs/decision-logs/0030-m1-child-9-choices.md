# 0030: Choices made while building M1 child 9, year end and all 24 months

Date: 2026-11-26
Decided by: the implementing agent, inside the room `docs/specs/m1-9-year-end.md` leaves. The items were not put to the founder one by one.

## Decision

Each item is a place where the spec is silent, or where the spec and the code as merged did not fit, and the intent was clear enough to choose. No item changes a figure of the spec's tables under "What the founder should see": the two oracles gave every one of them on their first run.

### The oracles

1. **The first oracle keeps what it computed and moves the closed years on top.** `expected` adds every balance up from the first event as before, and then, for each revenue and expense role, takes what the events dated before the first of January of the year of `through` gave it out of that role and puts it, with its sign, into the fund balance role of its fund. For a `through` in the world's first year nothing is dated before the year and nothing moves, which is why every figure of 2025 stays.
2. **Which fund a role belongs to is written out in the oracle,** as `RESULT_FUNDS`: roofing, painting and paving are the reserve fund's and the other nine trades the operating fund's, from the parent's chart. It is not taken from an event's `fund` field, so `expected_year_end` and the year-end rule of `expected` read one table. The second oracle keeps its own copy, `INCOME_ROLES`, and imports exactly what it imported before.
3. **One function says what an event earns or spends,** `_results`, and both `expected` and `expected_year_end` call it. It is written from the spec's table of balances, with the standard library alone.
4. **`expected_year_end` reads only the events dated in that calendar year.** The years before it were closed by entries of their own, so they are not its business. It returns the lines as signed cents with a debit positive, as `Expected.balances` is signed: a revenue role gets a debit, an expense role a credit, and a fund balance role a credit for a result above zero and a debit for a loss.
5. **An association the world does not hold raises `StopIteration` from `expected_year_end`,** as it does from `expected`, which finds the association the same way. The `world` argument has no other use there.
6. **`_day_before` left the second oracle,** since nothing calls it once `prior_years_net` is zero.

### The table

7. **The model is `FiscalYearClose`,** in `server/ledger/models.py`, on the table `ledger_fiscal_year_close`. Every reference is `PROTECT`.
8. **Names.** Unique keys: `ledger_fiscal_year_close_association_first_month_uniq` and `ledger_fiscal_year_close_closing_entry_uniq`. The second is on `closing_entry_id` alone where it is not null, as `journal_entry_reverses_entry_uniq` is on its column. The reference that includes the association: `ledger_fiscal_year_close_closing_entry_id_same_association`. Triggers: `ledger_fiscal_year_close_immutable` and `ledger_fiscal_year_close_no_truncate`, both calling child 2's `ledger_append_only()`.
9. **Checks the spec's column rules imply.** `first_month` is the first of a month (`..._first_month_check`); `last_day` is `first_month` plus one year less one day (`..._last_day_check`); the actor's type is one of the three and the actor's id is null exactly when the type is `system` (`..._closed_by_type_check`, `..._closed_by_id_check`), as on `ledger_budget`.
10. **What the database does not enforce, on purpose.** That a closing entry is of the kind `year_end` and dated the day after the year's last day, that a year starts in the association's `fiscal_year_start_month`, that years follow one another with no gap, and that a `year_end` entry closes a year and touches only revenue, expense and fund balance accounts. L9-12 needs rows that break each of these to be accepted, so that `year_end_problems` can be shown to catch them.
11. **`REVOKE ... TRUNCATE` is written out,** as in the earlier migrations, though `db/privileges.sql` never grants it.

### The commands

12. **`open_next_year` has its own copy of the validator that keeps twelve months inside the years a `Month` can name,** built on `LAST_FIRST_PERIOD` of `set_up_ledger`, so the rule has one constant. The other module's function is private to it.
13. **"No ledger" is decided by the absence of a fund,** as `adopt_budget` decides it. A ledger with a fund and no period cannot be made through the commands; `open_next_year` answers `not_set_up` for it as well.
14. **`too_many_open` counts the open months before any is added:** more than twelve open, and twelve more would make more than 24.
15. **`close_fiscal_year` finds its months by their days.** `no_period`: no period of the association ends on the year's last day. `year_open`: a period that begins on or after the year's first day and ends on or before its last day is open. `next_year_not_open`: no period begins the day after. The checks run in the spec's order, so a year with open months and no next year ends `year_open`.
16. **The fund's balance account is the fund's account of the type `equity`,** the one with the lowest code if a chart ever had two. The standard chart gives each fund exactly one. A fund that needed the line and had no such account would make the command end `failed`, with nothing posted.
17. **An account whose lines add up to zero gets no line, and a fund whose revenue and expense lines add up to zero gets no line on its balance account.** The result still lists every fund of the association, with `net_cents` 0 for such a fund.
18. **`insert_periods` and `closing_lines` are functions of their modules,** called by the handlers after the association is locked and the refusals are past, so that the tests of L9-3 and L9-8 can hold one call there while the other waits, as `test_concurrent_adoptions` holds `insert_budget`.
19. **The memo is `Close of fiscal year YYYY-MM`,** with the year as the payload names it.
20. **Step 2a of `close_period` reads the association's first month in a query of its own,** after the period's lock is held and after `earlier_period_open`. Nothing else in the command changed.
21. **No change to `server/actions/api.py`.** A handler's code other than `validation_error` and `not_found` already answers 409.

### The check

22. **`year_end_problems` reports in this order:** for each closed year, oldest first, what is wrong with its closing entry (kind 1), the accounts it leaves with a balance in account code order (kind 4), its first month (kind 5) and the gap before it (kind 6); then every `year_end` entry that closes no year (kind 2); then every line of a `year_end` entry on an account of another type (kind 3). A closing entry of the wrong kind and with the wrong date is two lines of text. An account left with a balance is one line for the year and the account.
23. **A closed year with no closing entry must have nothing to close:** kind 4 then requires every revenue and expense account to be at zero as of the year's last day.
24. **The types a year end touches are written out again in `checks.py`,** as `YEAR_END_RESULT_TYPES` and `YEAR_END_LINE_TYPES`, and not taken from the command, as `BUDGETABLE_TYPES` is.

### The statements

25. **Two conditions in SQL carry the rule.** The income statement's `actual` leaves out the lines of an entry of the kind `year_end`. The balance sheet's first sum takes a line dated before the fiscal year, or a `year_end` line dated by the month's last day; its second sum takes a line dated in the year so far that is not a `year_end` line. Nothing in the Python that builds either body changed.

### Tests

26. **`test_year_end_problems_reports` has seven cases for the six kinds:** the first kind is tried with a closing entry of another kind and with one of another date, as L9-12 asks.
27. **The property of L9-15 closes the two months and the year in every example,** at a point the generator draws: before the first call, between two calls or after the last. Each of the three is required to end `executed` every time, since the commands leave books that tie. After the close a call of a kind that posts an entry and is dated before 2025-03-01 must not end `executed`, a call dated later must not end `period_closed`, and an approval never ends `period_closed`. Two examples are written out by hand: one whose year closes with seven lines, and one whose year has nothing to close.
28. **The tests of the two commands share one module of helpers,** `server/ledger/tests/year_end.py`, with the books of one year whose closing entry is written out by hand.
29. **`web/src/api/commands.typecheck.ts` gained its four calls and three results and nothing else.** Its header comment, which counts the commands the file calls, was left as it is: the spec's table names the calls and the results, and the other two branches add to the same header.

## Why

The spec fixes what is built and what must hold. These are the choices it left to the builder, written down so that the next reader does not have to work them out from the code.

## Revisit

- When an association of the world gets a fiscal year that does not start in January: both oracles take the calendar year.
