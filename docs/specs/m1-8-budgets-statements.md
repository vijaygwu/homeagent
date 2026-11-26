# M1 child 8: budgets and statements, version 1

Parent: `docs/specs/m1-ledger.md`, including its "Second slice" and "Third slice". Branch: `m1-8-budgets-statements`, cut from the commit of `main` that holds this spec, the parent's "Third slice" and `docs/decision-logs/0026`. Depends on child 7 merged, which it is. It does not depend on `m4-1-invoice-agent` or on `m3-1-owner-portal`, which are built at the same time, and uses nothing from either.

The founder's session makes the worktree and its `.env`, with a Compose project name and three ports of its own. Do not change them, and never run a Compose command against another project: `make check` wipes the database of the project it runs in.

## Context

The books can bill, pay, reconcile and close a month. The only statement a person can read from them is a trial balance, which is a working paper, not something a board reads. Every month a board reads three other things: a balance sheet, an income statement against the budget, and who owes and is owed what, and for how long. This child adds a budget per fiscal year, those four statements as read-only endpoints, and one page that shows them. The board packet agent, later, needs exactly these figures.

Nothing here posts an entry. A budget is a plan, kept beside the books. The statements only read.

## Current State

Verified 2026-11-26 on the code of `main` at `e6acd75`, to be re-read before starting. The commits after it add only documents:

- The one statement over the journal is the trial balance (`server/ledger/api.py:276`). It is computed by one SQL statement (`server/ledger/api.py:163`), so that the response is one moment of the database. `MAX_SAFE_CENTS` and `FigureTooLarge` (`server/ledger/api.py:35`, `:98`) keep a figure a browser cannot read exactly from being sent.
- There is no budget in the ledger. The generator's `month_budget` (`server/world/generator.py:226`) is what an association may be invoiced in a month. It sizes invoices and is written nowhere.
- Revenue and expense accounts are never closed into the fund balance accounts: there is no year end yet. `set_up_ledger` creates twelve months (`PERIODS_CREATED`, `server/ledger/commands/set_up_ledger.py:22`).
- `Association.fiscal_year_start_month` exists, from 1 to 12 (`server/tenancy/models.py:56`). It is 1 for every association of the world (`server/world/params.py:89`).
- A charge's entry is dated its due date (`server/ledger/commands/bill_assessment.py:115`). An application of a payment to a charge carries an `effective_date` (`server/ledger/models.py:346`). A bill has an `invoice_date` and no due date (`server/ledger/models.py:370`), and is paid in full by one payment with a `paid_date`.
- `owner_ledger_problems` and `vendor_ledger_problems` (`server/ledger/checks.py:113`, `:191`) already require the documents to agree with the control accounts as of any date.
- The oracle (`server/world/oracle.py:137`) gives every account's balance, every unit's balance and every vendor's payable as of a date. It knows nothing of a month's activity, of age, or of a budget.
- `scripts/check_month_close.sh` closes January and February 2025 of `assoc-001` and leaves them closed. The associations page shows three links in the "Ledger" cell of each row: Trial balance, Bills and Bank (`web/src/pages/Associations.tsx:73`).
- `formatCents` (`web/src/money.ts:12`) already writes a negative amount with a leading minus sign and a zero as an empty string.

## Decisions made by the founder on 2026-11-26

| Decision | Choice |
|---|---|
| Which statements | A balance sheet and an income statement by fund against the budget, owners' balances by age, and vendors' bills by age. |
| Where they are read | On screen only. No download and no PDF. |
| The budget in the made-up world | A yearly budget for each association, in twelve equal months. |
| How it is built | In its own worktree, at the same time as the owner portal, while agent 1 is not yet merged. |

Design decisions that follow. The reasons are in `docs/decision-logs/0026`:

| Area | Decision |
|---|---|
| What a budget is | One per association and fiscal year: an amount for each month of the year, for each revenue and expense account it names. It is adopted once and never changed. It posts nothing. |
| A fiscal year | Twelve months from a month whose number is the association's `fiscal_year_start_month`. A budget and a statement name a fiscal year by its first month, written `YYYY-MM`. No year has a label of its own. |
| Who adopts | An admin or an accountant. An agent may propose a budget and no more, whatever level is set. |
| Signs | A statement figure is a signed whole number of cents on the natural side of its section: debits less credits for an asset or an expense, credits less debits for a liability, a fund balance or revenue. A negative figure is a real thing the reader must see, such as a loss. This is a stated exception to the parent's rule that a response never shows a sign, which stays true of journal lines. |
| The fund balance | Since nothing is closed at year end, a fund's balance at a month end is its fund balance accounts, plus revenue less expenses of every month before the fiscal year, plus revenue less expenses of the year so far. The three are shown apart. |
| Age | Counted in days from a charge's due date, or a bill's invoice date, to the last day of the month shown: 0 to 30, 31 to 60, 61 to 90, and over 90. |
| One moment | Each statement is read by one SQL statement, as the trial balance is. |
| The world's budget | Worked out from figures `world.json` already holds, by the rule under "The world's budget". The generator, `world.json` and `events.jsonl` do not change by a byte, so no pinned hash moves. |
| Proof at full scale | `assoc-001`, January and February 2025, inside `scripts/check_month_close.sh`. |

## Proposed Change

Two tables, one command, one check, four read endpoints, one page, and the world's budget, a second oracle and `verify_statements`.

### Tables

In `server/ledger/migrations/0006_budget.py`. Same base columns, fence, `UNIQUE (company_id, id)` and two-column same-company constraints as the other ledger tables. Both are append-only like `vendor_bill`: the app role has `SELECT, INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role. In the models every reference is `PROTECT`, as the ledger's others are.

**`ledger_budget`**: an association adopted a budget for a fiscal year.

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | same-company reference to `association` |
| `first_month` | date | the first day of the fiscal year's first month; the day is 1 |
| `adopted_on` | date | the day the adoption counts from |
| `adopted_by_type`, `adopted_by_id` | text, uuid | as `approved_by` on `vendor_bill_approval` |

Unique: `(company_id, association_id, first_month)`, and `(company_id, association_id, id, first_month)` for the key below.

**`ledger_budget_line`**: one account's amount for one month of a budget.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `budget_id`, `first_month` | uuid, uuid, date | `(company_id, association_id, budget_id, first_month)` references `ledger_budget` |
| `account_id` | uuid | `(company_id, association_id, account_id)` references `ledger_account` |
| `month` | date | the day is 1; not before `first_month` and less than twelve months after it |
| `amount_cents` | bigint | from 0 to 10^12 |

Unique: `(company_id, budget_id, account_id, month)`.

### The command

**`adopt_budget`**, in `server/ledger/commands/adopt_budget.py`. Roles `admin`, `accountant`. It does not set `moves_money`. It sets `agent_may_execute = False`, so `set_autonomy_level` refuses `auto` for it with `level_not_allowed` and an agent's call is never carried out, as child 6 built it: a stored `auto` is read as `suggest` and ends `proposed`, and `off` ends `blocked_off`.

Payload: `{association_id, first_month: Month, adopted_on: IsoDate, lines: [{account_id, monthly_cents: [Cents × 12]}]}`. `lines` holds 1 to 100 items. Each `monthly_cents` holds exactly twelve amounts, each from 0 to 10^12; the first is for `first_month` and the twelfth for the eleventh month after it. An account named twice, a list of another length, a negative amount, a float and an amount above 10^12 each end `validation_error`.

`references` names the association and every account. `association_of` returns the association.

1. Lock the association row with `select_for_update(no_key=True)`, so that two adoptions take turns.
2. `not_set_up` if the association has no ledger.
3. `not_fiscal_year_start` if the month number of `first_month` is not the association's `fiscal_year_start_month`.
4. `wrong_association` if any account belongs to another association. Only then, `not_budgetable` if any account's type is not `revenue` or `expense`.
5. `already_adopted` if the association has a budget with that `first_month`.
6. Insert the budget with the caller as `adopted_by`, and twelve lines for each account.

Result: `{budget_id}`. No entry is posted, so the state of the months does not matter, and `adopted_on` may be any date.

New error codes, each answering 409 over HTTP: `not_fiscal_year_start`, `not_budgetable`, `already_adopted`.

### The check

`server/ledger/checks.py` gains `budget_problems(association_id)`. It returns one line of text for each of: a budget with no line at all; a budget and account that do not have exactly twelve lines; a budget and account whose account is not a revenue or an expense account; a budget whose `first_month` is not in the association's `fiscal_year_start_month`. It takes no date and is not one of the five checks the close runs: a budget is not part of the books. The module's docstring, which says every check takes a date and that the close runs them all, is amended to say so. `verify_statements` and the tests call it.

### The four statements

All four are computed in a new module, `server/ledger/statements.py`, which holds the SQL, returns each statement as a plain dictionary, and holds no endpoint. Each of its four functions takes an association id and the first day of a month, runs exactly one SQL statement, and returns the body, or nothing when the association has no period for that month. The endpoints and `verify_statements` call the same four functions. The check that no figure is too large is made by the endpoint, on the body the function returned, with the helper the reconciliation endpoint uses (`_largest_magnitude`, `server/ledger/api.py:718`). The endpoint answers the 500 itself; nothing is raised. In `server/ledger/api.py` the two helpers `_period_out` and `_largest_magnitude` lose their leading underscore, in their definitions and where that file uses them, and nothing else there changes. `statements.py` then imports `period_out` from it, and `statements_api.py` imports `MAX_SAFE_CENTS`, `largest_magnitude`, `DetailOut`, `PeriodOut` and `AssociationRef`.

In what follows `P` is the month asked for, `D` its last day, and `S` the first month of `P`'s fiscal year: the latest month, not after `P`, whose number is the association's `fiscal_year_start_month`. `S` is plain calendar arithmetic and may be before the ledger's first month, in which case the earlier months simply hold no line. A line counts on its entry's `entry_date`. "Natural" is as under "Signs" above. Funds are in code order and accounts in code order. Every account of the chart of the kinds a statement lists is in it, with zeros when it has no line. Where rows are ordered by a label or a name, the order is by code point, which is `COLLATE "C"` in the database, and then by id.

**Income statement.** For each fund, each of its revenue accounts and then each of its expense accounts, with five figures:

| Figure | What it is |
|---|---|
| `month_actual_cents` | the account's lines dated in `P`, natural |
| `month_budget_cents` | the amount of the budget whose `first_month` is `S`, for this account and `P` |
| `ytd_actual_cents` | the account's lines dated from the first day of `S` to `D`, natural |
| `ytd_budget_cents` | that budget's amounts for this account for the months from `S` to `P` |
| `annual_budget_cents` | that budget's twelve amounts for this account |

Each of the three budget figures is 0 where there is no budget for that year, and where the budget has no line for the account.

Each fund has three rows of totals with the same five figures: `revenue`, `expenses`, and `net`, which is revenue less expenses. The body says which fiscal year it is and whether a budget was found.

**Balance sheet.** For each fund, as of `D`:

- `assets`: each asset account with its natural balance, and their total.
- `liabilities`: each liability account with its natural balance, and their total.
- `fund_balance`: each equity account with its natural balance; `prior_years_net_cents`, which is revenue less expenses of the fund's lines dated before the first day of `S`; `net_income_ytd_cents`, which is revenue less expenses of its lines dated from then to `D`; and `end_cents`, the sum of all of them.
- `total_liabilities_and_fund_balance_cents`.

A fund is in balance when its total assets equal its total liabilities and fund balance. While ledger rule 2 holds it always is. The body carries both totals and the page says which.

**Owners' balances by age.** As of `D`, one row for each unit that has an open charge or unapplied money:

- A charge counts if its `due_date` is on or before `D`. Its open amount is its amount less its applications whose `effective_date` is on or before `D`. Its age is the days from its `due_date` to `D`, and its open amount goes into `days_0_30_cents`, `days_31_60_cents`, `days_61_90_cents` or `days_over_90_cents`.
- `owed_cents` is the sum of the four.
- `prepaid_cents` is the unit's payments received on or before `D`, less their applications effective on or before `D`.

Rows are in unit label order, then id. The body also carries the totals of the six columns; `units_owing`, the number of rows with `owed_cents` above zero; `units_in_credit`, the number with `prepaid_cents` above zero, where a unit may count in both; and the natural balances as of `D` of the `assessments_receivable` and `prepaid_assessments` accounts. The statement agrees with the books when the total owed equals the first and the total prepaid equals the second.

**Vendors' bills by age.** As of `D`, for each fund, one row for each vendor with a bill of that fund that is unpaid: its `invoice_date` is on or before `D` and it has no payment whose `paid_date` is on or before `D`. A bill's fund is the fund of its expense account. A bill's age is the days from its `invoice_date` to `D`, in the same four columns, with `owed_cents` their sum. Rows are in vendor name order, then id. Every fund of the association is in the body, with no row when nothing is owed. Each fund carries its totals and the natural balance as of `D` of its payable account, and agrees with the books when the total owed equals it.

### Reading

Four endpoints in a new file, `server/ledger/statements_api.py`, with a router of its own that `server/homeagent/api.py` adds after the ledger's:

| Endpoint | Statement |
|---|---|
| `GET /api/associations/{association_id}/balance-sheet?period=YYYY-MM` | Balance sheet |
| `GET /api/associations/{association_id}/income-statement?period=YYYY-MM` | Income statement |
| `GET /api/associations/{association_id}/receivables-aging?period=YYYY-MM` | Owners' balances by age |
| `GET /api/associations/{association_id}/payables-aging?period=YYYY-MM` | Vendors' bills by age |

A staff session is needed and every role may read. Each answers 404 `{"detail": "not found"}` when the association is not visible, has no ledger, or has no period for that month; 422 for a period that is not a `Month`; and 500 `{"detail": "figure too large"}` when the absolute value of any figure is above `MAX_SAFE_CENTS`.

Every body starts with `"association": {"id", "name"}` and `"period"`, the same object the trial balance returns. Then:

```
income statement:
{"fiscal_year": {"first_month": "YYYY-MM", "last_month": "YYYY-MM"},
 "budget": null | {"first_month": "YYYY-MM", "adopted_on": "YYYY-MM-DD"},
 "funds": [{"code", "name",
            "revenue_accounts": [{"code", "name", <the five figures>}],
            "expense_accounts": [{"code", "name", <the five figures>}],
            "revenue": {<the five figures>}, "expenses": {<the five figures>}, "net": {<the five figures>}}]}

balance sheet:
{"fiscal_year": {"first_month", "last_month"},
 "funds": [{"code", "name",
            "assets": [{"code", "name", "amount_cents"}], "total_assets_cents",
            "liabilities": [{"code", "name", "amount_cents"}], "total_liabilities_cents",
            "fund_balance": {"accounts": [{"code", "name", "amount_cents"}],
                             "prior_years_net_cents", "net_income_ytd_cents", "end_cents"},
            "total_liabilities_and_fund_balance_cents"}]}

owners' balances by age:
{"items": [{"unit": {"id", "label"}, "days_0_30_cents", "days_31_60_cents", "days_61_90_cents",
            "days_over_90_cents", "owed_cents", "prepaid_cents"}],
 "totals": {<the same six>}, "units_owing", "units_in_credit",
 "receivable_account_cents", "prepaid_account_cents"}

vendors' bills by age:
{"funds": [{"code", "name",
            "items": [{"vendor": {"id", "name"}, "days_0_30_cents", "days_31_60_cents",
                       "days_61_90_cents", "days_over_90_cents", "owed_cents"}],
            "totals": {<the same five>}, "payable_account_cents"}]}
```

Neither aging list is paged: one association's units and vendors fit in one answer.

### The page

Route `/associations/:associationId/statements`, component `web/src/pages/Statements.tsx`. On the associations page the "Ledger" cell of each row gains a fourth link, "Statements", after "Bank", with the text " · " before it.

- The page is laid out as the trial balance page is (`web/src/pages/TrialBalance.tsx:156`): an `<h1>` that reads "Statements", the same link back to the associations page, and then what follows. The two selects below are shown as soon as the periods are known, and stay while a statement loads, fails or answers 404. When a statement has loaded, an `<h2>` above them holds the association's name, and the text "Closed" or "Open" stands beside the month, both from the statement's body. Changing either select keeps the other's value in the URL.
- A `<select>` labelled "Month" lists the association's periods and chooses as the trial balance page does, with `choosePeriod` (`web/src/pages/TrialBalance.tsx:16`): a `period` in the URL that the list does not hold falls back as that function does. A `<select>` labelled "Statement" offers "Balance sheet", "Income statement", "Owners' balances by age" and "Vendors' bills by age". Both are in the URL: `?period=YYYY-MM&view=balance-sheet|income-statement|receivables|payables`. With no `view`, or one that is none of the four, the balance sheet is shown.
- In the three views that are by fund, each fund is a section headed by an `<h3>` with the fund's name, and its table carries the same name as `aria-label`, as on the bank page (`web/src/pages/Bank.tsx:175`). The line that says whether the fund is in balance or agrees with the books, and the text "Nothing is owed.", sit inside that section. The one table of owners' balances has the `aria-label` "Owners' balances by age". The last row of each table is the one row of its `<tfoot>`: "Total liabilities and fund balance", "Net income", and the totals row of each aging table. The other totals rows named below are rows of the body, in the order given.
- Balance sheet: one table per fund. Rows: the heading "Assets", each asset account, "Total assets"; "Liabilities", each liability account, "Total liabilities"; "Fund balance", each equity account, "Results of earlier years", "Net income, year to date", "Fund balance, end of month"; "Total liabilities and fund balance". Under each table the text "In balance", or "Out of balance" with `role="alert"`.
- Income statement: one table per fund. Columns: Account; under "Month": Actual, Budget, Difference; under "Year to date": Actual, Budget, Difference; Annual budget. Rows: the revenue accounts, "Total revenue", the expense accounts, "Total expenses", "Net income". A difference is the actual less the budget, worked out on the page. When `budget` is null the page says "No budget has been adopted for this year." and the budget and difference cells are empty.
- Owners' balances by age: a table with Unit, 0 to 30 days, 31 to 60 days, 61 to 90 days, Over 90 days, Owed, Credit, and a totals row. Above it: "Units that owe: N. Units in credit: M." Under it: "Agrees with the books", or "Does not agree with the books" with `role="alert"`. With no row, the text "No unit owes and none is in credit." stands in place of the table, and the two lines above and under it are still shown.
- Vendors' bills by age: one table per fund with Vendor, the same four columns and Owed, a totals row, and the same line under it. A fund with no row shows "Nothing is owed." in place of its table, and still shows the line under it, which then says whether the payable account is zero.
- Money is formatted with `formatCents`. A zero is an empty cell and a negative figure has a leading minus sign, as it writes them today.
- While a statement loads the page says "Loading statement…". When a request fails it says "Could not load the statement." with the retry the trial balance page offers. A 404 from the periods request shows "This association has no ledger yet.", as that page does. A 404 from a statement request itself shows "No books for that month."; since the month always comes from the list, the page's test reaches it with a stubbed answer.

### The world's budget

`server/world/budget.py` holds one function, `world_budget(world, association_key, year)`, which returns the monthly cents for each of sixteen account roles. With `U` the association's number of units, `a` its `assessment_cents_<year>` and `r` its `reserve_cents_<year>`:

| Role | Monthly cents |
|---|---|
| `operating_assessment_revenue` | `U × (a − r)` |
| `reserve_assessment_revenue` | `U × r` |
| `reserve_interest_income` | `opening_reserve_cash_cents × reserve_interest_bps // 120000` |
| `expense_bank_fees` | `operating_bank_fee_cents` |
| each of the nine trades paid from the operating fund | `(U × (a − r) × operating_spend_percent // 100) // 9` |
| `expense_roofing`, `expense_painting`, `expense_paving` | `(U × r) // 6` |

The assessment figures are monthly whatever the billing frequency. So an association billed quarterly budgets a twelfth of its revenue each month and shows the whole quarter's revenue in the month it bills, which is the kind of difference a budget column exists to show. Every month of the year gets the same amount.

`adopt_world_budget(folder, association_key, year)` sits in `server/world/replay.py` beside `reconcile_month` and `close_month`, and builds the system actor the way they do. It calls `adopt_budget` once, with `first_month` `<year>-01`, `adopted_on` `<year>-01-01`, the sixteen accounts found by role and listed in account code order, and twelve equal amounts each. The order is fixed because a replayed call must carry the same payload. The idempotency key is `world:<seed>:<scale>:adopt_budget:<association key>:<year>`. It returns the call's `CommandOutcome`, and raises `ReplayError` when the folder, the association or its ledger cannot be read, as its neighbours do, and when `world.json` holds no assessment figures for that year.

`manage.py adopt_world_budget --dir <folder> --association <key> --year <year> [--expect-replay]` runs it and prints one line, worded like a step of `reconcile_month` (`server/world/replay.py:614`) but with no detail after the code. The command builds the line itself from the outcome. There are exactly three forms: `assoc-001 2025: adopt_budget ended executed`, `assoc-001 2025: adopt_budget ended executed (replayed)`, and, for a refusal, the outcome and then its code, as in `assoc-001 2025: adopt_budget ended rejected_invalid (already_adopted)`. It exits 1, through a `CommandError` that repeats the line, when the call ended as anything but `executed`, and, with `--expect-replay`, when the call was not a replay. The call is committed before the exit code is decided, as `close_month` does it: a first run with `--expect-replay` adopts the budget and then exits 1. It is not part of `replay_events`: `SET_UP_COMMANDS` and the replay's command counts stay as they are.

### The second oracle and `verify_statements`

`server/world/oracle_statements.py` computes what the four statements should show from `world.json` and `events.jsonl` alone. It imports nothing from `ledger`, `actions`, `django`, `world.replay` or `world.budget`: the budget rule is written out again there from the table above, so that a mistake in one copy shows. It may call `world.oracle.expected`. `expected_statements(world, events, association_key, period)` takes the events as a list, since it reads them for more than one date, and returns these leaves and no totals:

- `income`: for each of the sixteen revenue and expense roles, the five figures in this order: month actual, month budget, year to date actual, year to date budget, annual budget.
- `position`: for each of the ten asset, liability and equity roles, the natural balance as of the period's last day; and for each fund, `prior_years_net` and `net_income_ytd`.
- `receivables`: for each unit that owes or is in credit, the four age amounts and the prepaid amount. A unit's charges dated by that day are taken oldest first, and the total of its payments dated by that day is used against them in that order; what is left of a charge is open, and money left over is prepaid.
- `payables`: for each fund and vendor, the four age amounts of the vendor's invoices dated by that day that have no payment dated by that day.

It returns them as one frozen dataclass with the fields `income`, `position`, `prior_years_net`, `net_income_ytd`, `receivables` and `payables`: dictionaries keyed by role, by fund code, by unit key, and by fund code and then vendor key, whose values are whole numbers of cents or tuples of them in the order given above. The world's fiscal year starts in January, so the year so far runs from the January of the period's year.

`manage.py verify_statements --dir <folder> --association <key> --period <YYYY-MM> [--max-seconds N]` computes the four statements through `ledger.statements`. It turns unit and vendor keys into ids through `id-map.json`, and matches an account's role to the code a statement shows through the association's `ledger_account` rows, which it reads. It checks: every figure of every account, unit and vendor equals the oracle's, with none on one side only; every total a statement carries, `owed_cents`, `end_cents`, `units_owing` and `units_in_credit` among them, equals the sum the command works out from the oracle's leaves; every fund is in balance; both aging statements agree with the books; the stored budget for the period's fiscal year has exactly the sixteen accounts and twelve months of the oracle's own copy of the rule, with its amounts; `budget_problems` returns nothing. The month may be open or closed. A statement function that returns nothing, because the books have no such month, is a failed check that says so, as `verify_ledger` reports a missing period. A unit or a vendor that `id-map.json` does not hold ends the command with a `CommandError` naming it, as `verify_ledger` does. With `--max-seconds` it also checks that computing the four statements took less than that. It prints its checks the way `verify_ledger` does and exits 1 if any fails.

`scripts/check_month_close.sh` gains six lines, each starting `docker compose run --rm server uv run manage.py` and each naming `--dir /repo/var/world/seed-1-full --association assoc-001`, and its header comment says what they add:

| After the line | New line |
|---|---|
| the first `make replay`, through 2025-01-31 | `adopt_world_budget ... --year 2025` |
| `verify_ledger ... --period 2025-01 --max-seconds 30` | `verify_statements ... --period 2025-01 --max-seconds 10` |
| `verify_ledger ... --period 2025-02 --max-seconds 30` | `verify_statements ... --period 2025-02 --max-seconds 10` |
| the third `make replay` | `adopt_world_budget ... --year 2025 --expect-replay` |
| `verify_ledger ... --period 2025-01 --expect-replay` | `verify_statements ... --period 2025-01` |
| `verify_ledger ... --period 2025-02 --expect-replay` | `verify_statements ... --period 2025-02` |

### Fixture

`build_company` adopts a budget for the first association as the admin, as its last command, so that both tables hold rows for both test companies: `first_month` 2025-01, `adopted_on` 2025-01-01, `operating_assessment_revenue` at 100,000 cents in each month and `expense_landscaping` at 50,000. `FENCED_TABLES` gains `ledger_budget` with 1 and `ledger_budget_line` with 24, and the fixture's one more command raises `command_result` from 33 to 34 and `audit_entry` from 34 to 35, with the comment above them. `expected_counts()` in `server/world/tests/loading.py` gains both tables with 0.

### What the founder should see

If the build follows this spec, these are the statements of `assoc-001`. They were computed on 2026-11-26 by a script of the founder's session that reads only `world.json` and `events.jsonl`, and they agree with the trial balances of child 7. The oracle is the authority; a difference from these tables is reported, not hidden.

The budget for 2025, each month: Assessments 70,788.00; each of the nine operating trades 6,842.84; Bank fees 25.00; Reserve assessments 23,596.00; Interest income 2,513.76; each of Roofing, Painting and Paving 3,932.66. For the year: operating revenue 849,456.00 and expenses 739,326.72; reserve revenue 313,317.12 and expenses 141,575.76.

Income statement, totals by fund:

| Month | Fund | Row | Month actual | Month budget | Year to date actual | Year to date budget |
|---|---|---|---|---|---|---|
| 2025-01 | operating | Revenue | 70,788.00 | 70,788.00 | 70,788.00 | 70,788.00 |
| 2025-01 | operating | Expenses | 61,610.36 | 61,610.56 | 61,610.36 | 61,610.56 |
| 2025-01 | operating | Net income | 9,177.64 | 9,177.44 | 9,177.64 | 9,177.44 |
| 2025-01 | reserve | Revenue | 26,140.71 | 26,109.76 | 26,140.71 | 26,109.76 |
| 2025-01 | reserve | Expenses | 22,931.47 | 11,797.98 | 22,931.47 | 11,797.98 |
| 2025-01 | reserve | Net income | 3,209.24 | 14,311.78 | 3,209.24 | 14,311.78 |
| 2025-02 | operating | Revenue | 70,788.00 | 70,788.00 | 141,576.00 | 141,576.00 |
| 2025-02 | operating | Expenses | 61,610.36 | 61,610.56 | 123,220.72 | 123,221.12 |
| 2025-02 | operating | Net income | 9,177.64 | 9,177.44 | 18,355.28 | 18,354.88 |
| 2025-02 | reserve | Revenue | 26,209.70 | 26,109.76 | 52,350.41 | 52,219.52 |
| 2025-02 | reserve | Expenses | 0.00 | 11,797.98 | 22,931.47 | 23,595.96 |
| 2025-02 | reserve | Net income | 26,209.70 | 14,311.78 | 29,418.94 | 28,623.56 |

In January, Pool is 2,952.95 against 6,842.84 and Plumbing 10,908.17 against 6,842.84. Paving is 22,931.47 against 3,932.66.

Balance sheet:

| As of | Fund | Total assets | Total liabilities | Fund balance accounts | Net income, year to date | Fund balance, end of month |
|---|---|---|---|---|---|---|
| 2025-01-31 | operating | 254,465.34 | 103,711.70 | 141,576.00 | 9,177.64 | 150,753.64 |
| 2025-01-31 | reserve | 810,565.65 | 5,092.41 | 802,264.00 | 3,209.24 | 805,473.24 |
| 2025-02-28 | operating | 265,767.93 | 105,836.65 | 141,576.00 | 18,355.28 | 159,931.28 |
| 2025-02-28 | reserve | 831,682.94 | 0.00 | 802,264.00 | 29,418.94 | 831,682.94 |

"Results of earlier years" is zero in both months. Every fund is in balance.

Age:

| As of | Owners: units owing | 0 to 30 days | Older | Units in credit | Credit | Operating vendors owed | 0 to 30 days | Reserve vendors owed | 0 to 30 days |
|---|---|---|---|---|---|---|---|---|---|
| 2025-01-31 | 4 | 1,388.00 | 0.00 | 198 | 68,706.00 | 18 | 35,005.70 | 1 | 5,092.41 |
| 2025-02-28 | 5 | 1,735.00 | 0.00 | 193 | 66,971.00 | 25 | 38,865.65 | 0 | 0.00 |

Nothing in these two months is older than 30 days, so the three older columns are proved by the tests of L8-11 and L8-12, not at full scale.

## Acceptance Criteria

The budget.

- **L8-1.** `adopt_budget` for a set-up association, with one revenue and one expense account and twelve unequal amounts each, ends `executed` and stores one budget with its `first_month`, its `adopted_on` and the caller, and 24 lines, each amount in the month its place in the list gives it.
- **L8-2.** Each refusal ends with its code and changes nothing but the one audit entry every call leaves: `not_set_up`, for an association with no ledger named together with the accounts of another association of the same company; `not_fiscal_year_start` for `2025-02` in an association whose year starts in January, and for `2025-01` in one whose year starts in July; `wrong_association`; `not_budgetable` for an asset, a liability and an equity account, each tried; `already_adopted` for a second budget with the same `first_month`. A budget for the next fiscal year of the same association ends `executed`. An unknown association or account ends `not_found`.
- **L8-3.** Payload rules: no line, 101 lines, a list of 11 and of 13 amounts, a negative amount, a float, an amount of 10^12 + 1, and an account named twice each end `validation_error`.
- **L8-4.** Roles: `admin` and `accountant` get `executed`; `manager` and `read_only` get `denied_permission`. An agent's call ends `proposed` at the default level and nothing is stored; `set_autonomy_level` with `auto` for `adopt_budget` ends `validation_error`; with a stored row of `auto` written by raw SQL the agent's call still ends `proposed`. When a staff member approves the proposal the budget is stored with that staff member as `adopted_by`.
- **L8-5.** Two `adopt_budget` calls for one association and year at the same time, in two real connections: one ends `executed` and the other `already_adopted`, never `duplicate`.
- **L8-6.** A replayed call returns the stored result and inserts nothing.
- **L8-7.** Both tables refuse `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role, and are fenced. For the owner role, `TRUNCATE ledger_budget, ledger_budget_line` and the same with `CASCADE` fail with the text `ledger_budget is append-only`, so that the trigger on `ledger_budget` itself is proved, and not the line table's or the reference. Each of these, inserted by raw SQL, is refused by the database: a second budget for one association and `first_month`; a budget whose `first_month` is not the first of a month; a line whose month is before its budget's `first_month`, one exactly twelve months after it, and one that is not the first of a month; a second line for one account and month; a line naming an account of another association; a negative amount.
- **L8-8.** `budget_problems` returns nothing after the fixture and at the end of every test of L8-1 to L8-6, and reports each of these, made by rows the database accepts: an account with eleven lines; a line on an asset account; a budget with `first_month` 2025-02 in an association whose year starts in January.

The statements, on books built by commands in the tests.

- **L8-9.** Income statement. Revenue and expenses of a month are shown natural, by fund and account. A reversing entry dated in the month lowers the month's figure, and a revenue account with more debits than credits shows a negative figure. Lines dated before the fiscal year are not in the year to date. The three budget figures come from the adopted budget, with unequal months, and are zero with `"budget": null` when there is none. Each fund's `revenue`, `expenses` and `net` are the sums and the difference, for all five figures. For an association whose year starts in July, the statement for `2025-08` has `first_month` `2025-07`, a year to date of July and August only, and the budget whose `first_month` is `2025-07`.
- **L8-10.** Balance sheet. Each fund shows its assets, its liabilities and its fund balance as defined, and its total assets equal its total liabilities and fund balance, as of every month end from the first entry to the last. One helper in the tests asserts that, and that both aging statements agree with the books, for every month end, and every test of L8-9 to L8-12 calls it last. In an association whose year starts in July and whose books start in June, the statement for July shows June's revenue less expenses as `prior_years_net_cents` and not in `net_income_ytd_cents`. Each fund's `net_income_ytd_cents` equals `net.ytd_actual_cents` of the income statement for the same month.
- **L8-11.** Owners' balances by age. A unit with charges due 2025-01-01, 02-01, 03-01 and 04-01 and no payment shows, for `2025-04`, one charge in each of the four columns. Ages of 30, 31, 60, 61, 90 and 91 days fall in the first, second, second, third, third and fourth column. A part payment leaves the remainder of the oldest charge open. A payment received after the month's last day lowers nothing. Money paid before a charge is due shows as `prepaid_cents` and not as owed, and in the month the charge falls due it shows as neither. The totals equal the two control accounts as of every month end.
- **L8-12.** Vendors' bills by age. Bills of both funds appear under their own fund. A bill paid after the month's last day is owed in that month and gone in the next. The same six ages fall in the same columns, counted from the invoice date. Each fund's total equals its payable account as of every month end.
- **L8-13.** Property: for any generated sequence of `record_vendor_invoice`, `approve_vendor_bill`, `pay_vendor_bill`, `bill_assessment`, `record_owner_payment`, `post_journal_entry` and `reverse_journal_entry` calls on three units and two vendors, with dates in any order inside the open periods, as of every month end every fund's balance sheet is in balance, both aging statements agree with the books, and each fund's `net_income_ytd_cents` equals the income statement's, whichever calls were refused.
- **L8-14.** Each of the four functions of `server/ledger/statements.py` runs exactly one SQL statement, counted in a test.
- **L8-15.** Each of the four endpoints answers 401 without a session, 404 for another company's association, for an association with no ledger and for a month with no period, 422 for `2025-13`, and 200 to each of the four roles. A figure above `MAX_SAFE_CENTS` in absolute value answers 500 `figure too large`: tried by stubbing the statement function, as `server/ledger/tests/test_bank_api.py:519` does, with a positive and a negative figure on the balance sheet and on the income statement, and a positive one on each aging statement. `web/openapi.json` and `web/src/api/schema.d.ts` hold the four operations.
- **L8-16.** The page. Each of the four views renders its tables from a stubbed answer. The month and the view are kept in the URL and survive a reload. A difference is the actual less the budget; a negative figure shows a minus sign; a zero is an empty cell. The balance sheet says "In balance" or "Out of balance", and each aging view says whether it agrees with the books. With no budget the page says so and leaves the budget and difference cells empty. A 404 shows "No books for that month." Each row of the associations page reads `Trial balance · Bills · Bank · Statements` in its "Ledger" cell.

The world, the oracle and the browser.

- **L8-17.** At small scale, for each of the three associations: `replay_events` through 2025-01-31, `reconcile_month`, `close_month`, `adopt_world_budget --year 2025` and `verify_statements --period 2025-01` all exit 0. After February is replayed, reconciled and closed, `verify_statements` exits 0 for both months. A second `adopt_world_budget` reports a replay and changes nothing. In a test of its own, on a folder loaded and replayed through 2025-01-31 afresh, the first run with `--expect-replay` exits 1 and adopts the budget, and the second exits 0. For the association billed quarterly, January's assessment revenue is three times its monthly budget.
- **L8-18.** `verify_statements` exits 1 in each of these: an owner payment's amount changed in a copy of `events.jsonl` after the replay; a vendor invoice's trade changed in such a copy; `operating_spend_percent` changed in a copy of `world.json`; and when no budget was adopted.
- **L8-19.** A test of the second oracle on the full world for seed 1, with no database, asserts every figure of the three tables above, the budget figures above them, and the three trades' January figures named under the income table, summing the oracle's leaves where a table shows a total. `scripts/check_month_close.sh` exits 0 with its new lines. For `assoc-001` every figure of the four statements of January and February 2025 equals the oracle's, each month's four statements are computed in under 10 seconds, and the adoption in the last pass is a replay. After the run, `replay-report.json` still shows 842 commands issued through January and 1,507 through February; the two numbers are read from it and written in the progress file.
- **L8-20.** Playwright, against that database, as `admin@example.com`. Follow "Statements" on the row of `assoc-001`. The month shown is 2025-02. The balance sheet shows two tables, "Operating fund" and "Reserve fund", each "In balance". The income statement shows no "No budget" text, and in the operating table the annual budget of "Assessments" is twelve times the units of `assoc-001` times its 2025 assessment less its reserve share, which the test works out from `world.json`. Owners' balances by age shows "Agrees with the books" and, in the table's body, as many rows as there are units whose assessments less payments through 2025-02-28 are not zero, which the test works out from `events.jsonl`; for seed 1 that is 198. Vendors' bills by age shows "Agrees with the books" for the operating fund and "Nothing is owed." for the reserve fund.
- **L8-21.** `server/world/oracle_statements.py` imports nothing from `ledger`, `actions`, `django`, `world.replay` or `world.budget`, checked by a test that reads its imports. `server/world/generator.py`, `server/world/params.py` and `server/world/oracle.py` are unchanged, and every pinned hash of the world's files is unchanged.
- **L8-22.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **L8-23.** No degradation of existing functionality: `make check` exits 0 from a clean state. That it also exits 0 on `main` after the merge is checked by the founder's session.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Integration, command | L8-1 to L8-4 and L8-6, in process and over HTTP | +14 |
| Real commit | L8-5 | +1 |
| Integration, database | L8-7 | +9 |
| Integration, check | L8-8 | +3 |
| Integration, statements | L8-9 to L8-12 and L8-14 | +22 |
| Property | L8-13 with Hypothesis, 100 examples | +1 |
| Integration, API | L8-15 | +8 |
| Unit, world | `world_budget` on a hand-written association; the oracle on a hand-written world with two units, two vendors and three months; L8-21 | +8 |
| Integration, replay | L8-17, L8-18 | +7 |
| Vitest | L8-16 | +14 |
| Script | `scripts/check_month_close.sh` (L8-19) | +0, new lines |
| E2E | `web/e2e/statements.spec.ts` (L8-20) | +1 |
| Type check | `adopt_budget` added to `web/src/api/commands.typecheck.ts` | +2 calls |

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_adopt_budget_stores_twelve_months` | a budget is stored month by month as it was given | an amount lands in another month or account, or a line is missing | two accounts |
| `test_adopt_budget_refusals` | a budget cannot be adopted twice, for the wrong year, or on an account that is not income or spending | a refused call stores anything, or a wrong budget is accepted | one association per case |
| `test_agent_cannot_adopt_budget` | an agent can propose a budget and never adopt one | an agent's call is carried out at any level | one agent; the stored `auto` row is written by raw SQL |
| `test_concurrent_adoptions` | two adoptions at once leave one budget | both are stored, or one ends `duplicate` | two connections on one machine |
| `test_budget_tables_refuse_changes` | an adopted budget cannot be changed or damaged through the database | an update, a delete, a truncate or a row outside the rules is accepted | the owner role can still drop a trigger |
| `test_income_statement_figures` | a month and a year so far are shown by fund against the budget | a figure is on the wrong side, in the wrong month, the wrong year or the wrong fund | books of a few entries; two fiscal year starts |
| `test_balance_sheet_balances` | each fund's assets equal its liabilities and fund balance, with earlier years apart from this year | a fund is out of balance, or a month before the year is counted in the year | hand-built books |
| `test_receivables_age` | what each unit owes is shown by how long it has been due, and money paid ahead as credit | an amount is in the wrong column at a boundary, a later payment counts, or the total leaves the control account | one association |
| `test_payables_age` | what each vendor is owed is shown by fund and by age | a bill is in the wrong fund or column, or a later payment counts | two vendors |
| `test_statements_hold_for_any_sequence` | the statements stay in balance and agree with the books after any sequence of commands | any of the three ties fails as of any month end | three units, two vendors, generated data |
| `test_statement_is_one_query` | a statement is one moment of the database | a function runs two statements | query count only; no concurrent writer |
| `test_statements_page_views` | a person reads each statement and is told when something does not agree | a view shows a wrong difference, hides a minus sign, or stays silent when out of balance | requests are stubbed |
| `test_small_world_statements_agree` | the statements of a replayed month agree with an independent calculation, figure by figure | any figure differs from the second oracle, or a changed input goes unnoticed | seed 1, small scale, two months |
| `web/e2e/statements.spec.ts` | a person can open the four statements of a closed month in a real browser | any step of L8-20 fails | Chromium only; one admin user |

## Shared files this child may change

On top of the parent's tables, and reported under rule 3:

| File | Change |
|---|---|
| `server/ledger/migrations/0006_budget.py` | Created. |
| `server/homeagent/api.py` | The statements router added after the ledger's. |
| `server/ledger/tests/test_registry.py` | `LEDGER_ROLE_TABLE`, `LEDGER_MOVES_MONEY`, `LEDGER_AGENT_MAY_NOT_EXECUTE` and the cross-company builders gain `adopt_budget`, and the count of calls the cross-company test asserts (`calls == 33`) rises by the builders added. The two docstrings that say sixteen commands (lines 94 and 118) say seventeen, and the comment above `LEDGER_ROLE_TABLE` names this spec too. The comment above `LEDGER_AGENT_MAY_NOT_EXECUTE` may gain the second reason a command sets the flag: only a person may decide it. |
| `server/actions/registry.py` | The comment on `agent_may_execute` may gain the same reason. No code there changes. |
| `server/conftest.py`, `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py` | The fixture and the counts under "Fixture", the two raised counts among them, and the new tables' references in `SAME_COMPANY_REFERENCES`. |
| `server/world/replay.py` | `adopt_world_budget` added. Nothing that exists there changes, apart from its imports and the paragraph of the module's docstring that names the management commands. |
| `scripts/check_month_close.sh` | The lines and the comment above. |
| `web/src/pages/Associations.tsx`, `Associations.test.tsx` | The fourth link, and the expected text of each row. |
| `web/src/pages/Bank.test.tsx` | The exact list of a row's links that the test at line 501 asserts (line 520) gains a fourth pair, "Statements" and its address. |
| `web/src/App.tsx` | The route. |
| `web/src/api/commands.typecheck.ts` | Two calls for `adopt_budget`. |
| `web/src/styles.css` | The new page's styles, appended at the end. Nothing that is there changes. |

An existing test that fails only because it lists, one by one, the ledger's commands, the fenced tables, the references between them, or the links of an associations row, may gain the new names, pairs and counts, also where this table does not name it. Each such edit is listed under "Edits beyond the tables". Any other change to an existing test or to a shared path is a reason to stop and report, as the parent says.

Two other branches are open at the same time and also touch `server/conftest.py`, `test_fence.py`, `loading.py`, `server/homeagent/api.py`, `App.tsx`, `Associations.tsx` and its test, `commands.typecheck.ts` and `styles.css`. Do not read or use those branches. In each of those files change only what this table and "Fixture" name, and otherwise add lines and leave what is there in its place: no reordering, no reformatting. The founder's session resolves the overlap when it merges.

This child does not change `Makefile`, `docker-compose.yml`, `.env.example`, `server/homeagent/settings.py`, `server/world/generator.py`, `server/world/params.py`, `server/world/oracle.py` or any pinned hash.

## Rules for the implementing agent

The parent's rules 1 to 12 apply. In addition:

13. Progress goes in a new file, `docs/progress/m1-child-8.md`, not in `docs/progress/m1.md`, so that branches built at the same time do not edit one file. It has one line per finished step, a "Deviations" list, an "Edits beyond the tables" list, and the text proposed for `CLAUDE.md`.
14. Choices this spec left open go in `docs/decision-logs/0027-m1-child-8-choices.md`.
15. Break your own code on purpose in at least twenty places, not ten.
16. No new dependency, in Python or in Node.
17. There is no deadline. If the work takes longer than the estimate, no criterion and no deliberate break is cut to finish sooner: what is not done is reported as not done.

## Rollback Plan

Revert the merge commit. The migration has reverse SQL. `make reset` discards the database, and `make check` rebuilds it. Nothing is deployed and there is no real data.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| Two models, migration, fence, triggers | 1 day | 1 hour |
| `adopt_budget`, `budget_problems` | 1.5 days | 1.5 hours |
| Four statements and their endpoints | 3 days | 3 hours |
| The page | 2.5 days | 2.5 hours |
| World budget, second oracle, `verify_statements`, script | 2 days | 2.5 hours |
| Fixture, tests, deliberate breaks, gate | 2.5 days | 3 hours |

About 12.5 days for a human team and 13.5 hours with a coding agent. These are estimates, not measurements.

## Files Reference

| File | Change |
|---|---|
| `server/ledger/models.py`, `server/ledger/migrations/0006_budget.py` | Two models |
| `server/ledger/commands/adopt_budget.py`, `__init__.py` | The command |
| `server/ledger/checks.py` | `budget_problems` |
| `server/ledger/statements.py`, `server/ledger/statements_api.py` | The four statements and their endpoints |
| `server/ledger/api.py` | Two helpers lose their leading underscore |
| `server/homeagent/api.py` | The router |
| `server/world/budget.py`, `server/world/replay.py`, `server/world/oracle_statements.py` | The world's budget, its adoption, the second oracle |
| `server/world/management/commands/adopt_world_budget.py`, `verify_statements.py` | Two management commands |
| `scripts/check_month_close.sh` | New lines |
| `web/src/pages/Statements.tsx`, `Statements.test.tsx` | The page |
| `web/src/pages/Associations.tsx`, `web/src/App.tsx` | Link and route |
| `web/e2e/statements.spec.ts` | Browser test |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Regenerated |
| `docs/decision-logs/0027-m1-child-8-choices.md` | Choices the spec left open |
| `docs/progress/m1-child-8.md` | Progress lines and deviations |

## Out of Scope

- Changing or replacing an adopted budget, and a screen or a file import to enter one. A budget is adopted through the command.
- Closing revenue and expenses into the fund balance, and opening a second year of months (the year end child).
- Downloads, PDF, printing, and the board packet.
- A cash flow statement, a statement of changes in fund balances, comparison with the prior year, and notes.
- Late fees, interest on overdue balances and collection steps, which the age of a balance will later drive.
- Due dates and payment terms on vendor bills.
- Budgets for 2026 in the replay, which needs the months the year end child opens.
- Limiting a manager to assigned associations.

## Related

- `docs/specs/m1-ledger.md`: parent.
- `docs/specs/m1-4-replay-close.md`, `m1-6-vendor-payments.md`, `m1-7-bank-reconciliation.md`: the books these statements read and the script this extends.
- `docs/decision-logs/0026`: the founder's choices for this slice and the design.
- `docs/specs/m3-1-owner-portal.md`: the other piece of this slice.
