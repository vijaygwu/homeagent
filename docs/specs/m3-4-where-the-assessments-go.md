# M3-4: where the assessments go, for an owner

A page of the owner's portal. For an association in which the signed-in owner owns a home today it shows the adopted budget of a fiscal year line by line, the budget of the year before and the change beside it where one was adopted, what the books hold through the year's latest closed month, and what was billed to the owner's own home for that year with the part that went to the reserve fund. It states figures and gives no advice. It adds one reading and one page, no table, no command of the action layer and no model, and gives the demo one step so that one association has two years to set side by side.

## For the builder, before anything else

1. This spec was written on 2026-12-01 against `main` at `fb84655`, and was held that day to `main` at `5bd1cda`, which holds two pieces more, the agent that reads photographs (`m4-7-2`) and owners' emails by hand (`m4-2-1`). Neither changes the portal, the budgets or the statements. Each added steps to the demo and counts to `scripts/check_prod.sh`: hold every count of the demo you move to the code as it stands, and write it in the progress file. What the holding found:
   - The demo has 71 steps. This piece's is the 72nd, and `load_demo --steps 71` loads what the demo held before it gained its second budget.
   - `main` holds 108 photographs. The page's is `109`, written by `web/e2e/zz-look.spec.ts`, which then writes a hundred; the owners' emails' own browser file still writes `106` to `108`, after it.
   - `m4-2-1` reads the portal and changes none of it: `server/correspondence/` asks `server/portal/ownership.py` who owns a home today and what the database's date is, and `server/portal/balances.py` for a home's figures, and tests of `server/correspondence/tests/` hold both. This piece changes neither file.
   - `test_the_two_steps_are_the_demos_last` of `server/world/tests/test_owner_emails_demo.py` holds that nothing stands after the demo's 71st step, and this piece's step does. The founder's session decides it here, as it did for the same thing in the piece before (`docs/specs/m4-2-1-owner-emails.md`, "Settled at the merge", point 2): the test is renamed `test_the_two_steps_are_the_demos_70th_and_71st`; its two slices that run from the 70th place to the end hold the two places alone, `[BEFORE : BEFORE + 2]`, with the two rows and every other assertion as they are; its docstring's "stand anywhere but last" says where they stand; the six docstrings that cite the old name, in `server/world/tests/test_vendor_records_demo.py`, `test_inspections_demo.py` and `test_staff_names_demo.py`, in `server/agents/tests/test_return_by_demo.py` and `test_photograph_readings_demo.py`, and in `server/signoffs/tests/test_demo.py`, are brought to the new one; and the comment of `scripts/check_owner_emails.sh` that calls them "the last two steps of the demo" says "the 70th and 71st steps of the demo". Nothing else of those files changes, and each edit is listed in the progress file's table of edits to existing tests, by file and line.
   - `scripts/check_prod.sh` reads, since `m4-2-1`, that the company holds 17 emails of owners, 4 replied, 1 set aside and 12 not finished. This piece's reading of the budgets is added to what it reads, and what a second and a third load are held to, 28 audit entries and none, stands.
2. Every figure of this page is one the product already works out: a budget's lines as stored, and the income statement's own year-to-date actuals. This piece adds sums of stored lines and differences of two stored figures, on the server, and nothing else. No figure is divided, and none is rounded.
3. What must hold whatever else: an owner reads the page only for an association in which they own a home today; a staff session opens no part of it and an owner's session still opens no staff endpoint (portal rule 2); what was billed to a home is shown from the owner's own first day (portal rule 5); and every answer of the portal is still marked not to be stored.
4. The existing portal is the pattern: `server/portal/api.py` for an owner's endpoint, `server/portal/tests/test_signin.py` for the lists a new endpoint joins, `web/src/portal/PortalHome.tsx` for a page, `web/e2e/portal.spec.ts` and `web/e2e/zz-portal-mock.ts` for the browser.

## Context

The founder added this on 2026-12-01 after reading the competitor's industry report (`docs/research/2026-12-01-competitor-industry-report.md`, `docs/decision-logs/0072`): one owner in six in its survey said they are told enough about their association's money, and most said they would accept an increase that is explained. The product already holds what such a page states, an adopted budget for each fiscal year and books that close month by month, and shows an owner none of it.

## Current State

Read in code on 2026-12-01, at `fb84655`.

- **The portal.** Four endpoints need an owner's session (`OWNER_ENDPOINTS` of `server/portal/tests/test_signin.py`): `POST /api/portal/logout`, `GET /api/portal/me`, `GET /api/portal/units` and `GET /api/portal/units/{unit_id}/activity`. Each is declared with `auth=PortalSessionAuth()` and `never_cache`. `units_owned_today(person_id)` of `server/portal/ownership.py` gives each home the owner owns today with their first day. The one page is `web/src/portal/PortalHome.tsx`, a section for each home; `web/src/look.test.tsx` holds its words exactly. Nothing shows an owner anything of the association as a whole but its name.
- **Budgets.** `ledger_budget` holds one row for an association and a fiscal year, named by `first_month`, with `adopted_on`; `ledger_budget_line` holds an amount for an account and a month, twelve months for each account, for revenue and expense accounts alone. Both are append-only. A fiscal year has one budget or none, and a budget is never changed (`adopt_budget`).
- **The income statement.** `income_statement(association_id, first_day)` of `server/ledger/statements.py` gives, for a month that has a period, each fund with its revenue accounts and its expense accounts, and for each account `month_actual_cents`, `month_budget_cents`, `ytd_actual_cents`, `ytd_budget_cents` and `annual_budget_cents`. Every revenue and expense account is listed, with zeros where it has no line. Without a budget for the month's fiscal year its `budget` is null and each budget figure zero. It returns `None` for a month with no period.
- **Accounts.** The chart is the same for every association of the world: two funds; in the operating fund the revenue account 4000 Assessments and ten expense accounts, 6100 to 6300; in the reserve fund 4500 Reserve assessments, 4600 Interest income and three expense accounts, 7100 to 7300. No account has a category beyond its fund and its type.
- **A home's charges.** `owner_charge` holds a unit's assessments: `period_label`, `due_date`, `amount_cents` and `reserve_cents`, the part that is revenue of the reserve fund.
- **What a copy holds.** After `make check` the development database has the budget of 2025 for `assoc-001`, with January and February 2025 closed, and for `assoc-003`. A hosted copy has the budget of 2025 for `assoc-001`, for `assoc-002`, whose twelve months of 2025 are closed and whose 2026 is open with no budget and no entries but the closing entry of 2025, which no figure of an income statement counts, and for `assoc-003`. After `make check` and on a hosted copy no association has two budgets; after `make check-years` every one has. A hosted copy has no owner with a login; a staff member there can invite one.
- **The world's budget for 2026** exists in `world.json` for every association: the same sixteen accounts by the same rule, with the assessment raised by a whole percent from 0 to 8, 3 for `assoc-002`. `manage.py adopt_world_budget` adopts one and exits 1 for any outcome but `executed`. After its own adoption a second run is a replay and exits 0; where a person adopted a budget of that year first it is refused `already_adopted` and exits 1.
- **Money on the screens.** `formatCents` of `web/src/money.ts` writes cents as `1,234.56`, a negative with a hyphen before it, and a zero as the empty string. The owner's home writes `$` before it in a sentence.

## Decisions proposed by the founder's session on 2026-12-01

| Question | Choice | Why |
|---|---|---|
| What "where the dues go" is made of | The adopted budget's own lines, by fund, and the books' year-to-date through a closed month | They are what the board adopted and what the books hold. A grouping of the session's own would be an opinion. |
| What "why they changed" is | The year before's budget and the difference, line by line | It is the one statement about a change that follows from stored rows. A sentence of reasons would be somebody's judgement, and no row holds one. |
| Which months of spending are shown | Through the latest closed month of the year in view, and none while no month of it is closed | A closed month does not move. |
| Whether a share or a percent is shown | No | It needs a division and a rounding, and what it is a share of is a choice. The amounts stand beside each other. |
| What of the owner's own home | What was billed to it for the year, and the part of each charge that is the reserve fund's | It ties the budget to what the owner pays, and is the one place the product splits a charge. |
| Who may read an association's budget | A person who owns a home of it today | The portal's own rule for everything else. |
| What the demo gains | The budget of 2026 for `assoc-002` | With it one association has two years, and the page has a change to show. |

## Proposed Change

### The reading

`GET /api/portal/associations/{association_id}/assessments?first_month=YYYY-MM`, in `server/portal/api.py`, with `auth=PortalSessionAuth()` and `never_cache`. It reads, writes no row and no audit entry, and is answered 404 with the one body the activity of a home not owned is answered with, unless the signed-in owner owns a home of that association today.

The work is in a new module, `server/portal/dues.py`, which reads the ledger's tables and calls `income_statement`; nothing of `server/ledger/` is changed.

The answer:

| Name | Holds |
|---|---|
| `association` | `id`, `name`. |
| `years` | Every fiscal year of the association that has a budget, oldest first, each `{first_month, last_month}`. Empty where there is none, or no ledger. |
| `year` | Null where `years` is empty. Otherwise the year in view: `first_month`, `last_month`, `adopted_on`, `previous`, `through` and `funds`. |
| `homes` | Empty where `year` is null. Otherwise, for each home of this association the owner owns today, in the order the home's own reading lists them: `unit` (`id`, `label`), `owned_since` and `charges`. |

- Whether the owner owns a home of the association today is asked first, before anything of a budget is read: an association not owned is the one 404 whatever `first_month` says.
- The year in view is the one `first_month` names. Where the parameter is absent it is the latest year of `years` whose first month has begun by the database's date, and the earliest of `years` where none has. A `first_month` that is no year of `years` is answered 404 with `{"detail": "No budget of that year"}`. One that is not a month is 422, also for an association not owned, since a parameter is read before the handler runs.
- A month of the answer is written `YYYY-MM`, as the statements' readings write one. `last_month` is the eleventh month after `first_month`.
- `previous` is null, or `{first_month}` of the budget whose `first_month` is twelve months before the year in view's.
- A figure a browser would read inexactly, one above `MAX_SAFE_CENTS`, is not sent: the answer is then 500 with "figure too large", as the home's own reading answers.
- `through` is null, or `{label, first_day, last_day}` of the latest closed period of the association whose first day is in the year in view. It is one year's own question and is asked in `dues.py`: `book_months` of `server/work/items.py` gives the latest closed month of all years, for the staff's scope.
- `funds` holds each fund in the income statement's order, with `code`, `name`, `comes_in` (its revenue accounts), `pays_for` (its expense accounts), and `comes_in_total` and `pays_for_total`, each with a line's four figures.
- A line holds `code`, `name`, `budget_cents`, `previous_budget_cents`, `change_cents` and `so_far_cents`.

Where each figure comes from:

| Figure | Is |
|---|---|
| `budget_cents` | The sum of the year's budget's lines for the account, over its twelve months, and zero for an account with no line. |
| `previous_budget_cents` | The same of the year before's budget; null where `previous` is null. |
| `change_cents` | `budget_cents` less `previous_budget_cents`; null where `previous` is null. |
| `so_far_cents` | The account's `ytd_actual_cents` of `income_statement(association_id, through.first_day)`; null where `through` is null. |
| A total | The sum of its lines' figure, and null where the lines' figure is null. |

The lines of a fund are every revenue and every expense account of the association, in code order, so that the list is the income statement's. `budget_cents` is read from `ledger_budget_line` and not from a statement, since a budget can stand for a year that has no period yet; a test holds it to `annual_budget_cents` of the income statement for a year that has both.

`owned_since` of a home is the owner's first day of it, as `units_owned_today` gives it. `charges` of a home: its `owner_charge` rows of kind `assessment` whose `due_date` is from the year's first day to its last, on or after `owned_since`, and on or before the database's date, as the home's own reading counts no charge before its day; as groups of equal `amount_cents` and `reserve_cents`, each `{amount_cents, reserve_cents, count}`, in the order of each group's earliest due date, then of its amount, then of its reserve part. Empty where there is none.

The reading sends a number of statements that does not grow with the accounts or the charges, and a test counts them.

### The page

`web/src/portal/PortalDues.tsx`, at `/portal/associations/:associationId/assessments`, with the year in view in the address as `?first_month=`. `PortalApp.tsx` gains the route; a visitor with no session is led to sign in as from any address of the portal, and from there to the owner's home, not back to this page. Each home's section of `PortalHome.tsx` gains one link under the association's name, **Where the assessments go**, to its association's page.

A year is named in words by one function of that file: "2025" where it runs from January to December, and otherwise its first and last month, "July 2025 to June 2026". A day is written by `dayInWords` and a month by `monthInWords` of `web/src/dates.ts`.

An amount in a table's cell is written by `amountText` of `web/src/pages/packetText.ts`, the digits alone, `0.00` for a zero and a hyphen before an amount below zero; in a sentence it is the same with `$` before the digits, by one function of this page's file. A change has `+` before it where it is above zero, a hyphen where it is below, and is `0.00` where the two years hold the same. No cell of a column that is drawn is empty.

The page stands under the header the owner's home has, the company's name, the owner's name and **Sign out**, which moves to a component of its own in `web/src/portal/` that both pages draw, with nothing of what it draws changed. While the reading is on its way the page shows the home's own text for a wait, and where it failed the home's own text for a failure: the two constants move from `PortalHome.tsx` to a file of `web/src/portal/` that the two pages and `PortalApp.tsx` take them from. A 401 leaves the page as it leaves the home. The two 404s are told apart by their `detail`. The 404 of an association shows "This page is not available." and the link **Back to your homes**, and nothing else: no heading and no name. The 404 of a year shows "No budget is on record for that year.", the link **The latest budget**, which leads to the page with no year named, and **Back to your homes**, and nothing else. An address with a `first_month` that is no month, or an id that is no id, is answered 422 and shows the text for a failure; that is accepted, since no link of the product leads there.

From the top:

1. The heading "Where the assessments go" and the association's name.
2. The link **Back to your homes**.
3. Where `years` is empty: "No budget is on record for this association." and nothing below it.
4. Where `years` holds more than one: a `nav` named **Year**, a link for each, the one in view marked with `aria-current`.
5. "Budget for {year}, adopted on {day}. Amounts in US dollars."
6. Where `through` is not null: "The column So far is what the books hold through {month}, the latest closed month of {year}." Otherwise: "No month of {year} is closed yet, so no column So far is shown."
7. For each home, by its `owned_since`:
   - on or before the year's first day: "Billed to home {label} for {year}: {count} assessments of {amount} each, {reserve} of each for the reserve fund." once for each group, or "Nothing has been billed to home {label} for {year}.";
   - inside the year: the same two with "since {day}" after the label, "Billed to home {label} since {day}, for {year}: ..." and "Nothing has been billed to home {label} since {day}, for {year}.";
   - after the year's last day: "Your ownership of home {label} began on {day}, after {year}." and no charge. `owned_since` is the first day of the ownership that reaches today and not of the first the person ever had, so the page says when this ownership began and not that the home was never theirs.

   A count of one reads "1 assessment", and the clause on the reserve fund is left out of a group whose reserve part is zero.
8. For each fund, a heading with the fund's name and two tables, each in a card that scrolls sideways, with **What comes in** and **What it pays for** as their captions. The columns are the line's name, under the header **Account**, **Budget {year}**, then **Budget {year before}** and **Change** only where `previous` is not null, then **So far** only where `through` is not null. The last row is **Total**. The account's code is not shown.
9. A last line: "These are the association's adopted budgets and its books as the management company keeps them. This page states figures and gives no advice."

Every rule of the style sheet for the page begins with `.portal-dues`. Nothing the server sends is set as HTML. The page asks its one reading and nothing else; the session is the app's, as it is for the owner's home.

### What the demo gains

`manage.py seed_second_budget --dir D`, in `server/world/management/commands/`, for the demo's `YEAR_ASSOCIATION` and the year after its `YEAR`, `assoc-002` and 2026, which it reads from `server/world/demo.py` and takes as no argument. Where the association has a budget whose `first_month` is January of that year, whoever adopted it, it writes nothing and exits 0. Otherwise it adopts the world's budget for that year with `adopt_world_budget` of `server/world/replay.py`, and exits 0 where that ended `executed`, replayed or not, or was refused `already_adopted`, which is a person's adoption between its look and its call. For any other ending, a file that is missing or another refusal, it exits 1 with the line `adopt_world_budget` would print. Run again it executes nothing. It prints one line that says which it did.

`DEMO_STEPS` gains one step after those that exist, `DemoStep("seed_second_budget")`, with the folder as its one argument and no `--expect-replay`, as the tests that hold the later steps to those arguments ask. `scripts/check_prod.sh` reads that `assoc-002` holds exactly two budgets, of 2025 and of 2026, and that `assoc-001` and `assoc-003` each hold one. What it holds a second and a third load to, 28 audit entries and none, stands: on a copy that holds the budget the step writes nothing. `docs/hosting/railway.md` gains the sentence that names the step. `manage.py load_demo --steps N`, with N the number of steps before this one, loads what the demo held before it gained its second budget; the docstring and the help of `load_demo.py` say so, and `CLAUDE.md` at the merge, which the founder's session writes from the text the builder proposes.

Nothing of `make check` runs the step: the development database keeps one budget for each association that has one, and the tests of the browser meet the page with one year.

### The browser

- `web/e2e/portal.spec.ts`: each of its two owners follows the link from their home, reads the budget of 2025 line by line against figures worked out from `world.json` by the world's own rule, twelve times the monthly figure of each account, reads the column **So far** through February 2025 against the staff's income statement of that month, which the gate's own script has held to the oracle, reads what was billed to their home for 2025 against the world's `events.jsonl` through the day the books hold, finds no column **Change**, and is refused the page of an association they own no home in.
- `web/e2e/zz-portal-mock.ts` answers the reading with two years, and `web/e2e/zz-look.spec.ts` photographs the page with a year before and a change, as the next number after the last photograph `main` holds. `web/e2e/zz-small-window.spec.ts`, which opens the owner's home at 390 by 844, opens this page there too, where nothing moves the page sideways.

### What the founder should see

On the hosted copy, after the release: as a manager, on the **Owners** tab of Boone Townhomes, which is `assoc-002`, take a sign-up link for an owner and open it in a private window; set a password; on the owner's home follow **Where the assessments go**; read 2026 beside 2025 with a change on each line, `0.00` on the two that are the same in both years, Interest income and Bank fees, and a rise on the other fourteen; and under the year 2025 the column **So far** through December 2025 and the twelve assessments billed to the home with the part for the reserve fund.

## Acceptance Criteria

Each is shown by a test the progress file names.

1. An owner reads the page's reading for an association in which they own a home today, and is answered the one 404 for an association in which they own none, for one in which their ownership ended yesterday, and for an association of another company, each also with a `first_month` that names no budget of that association: nothing tells an owner which years another association has a budget for.
2. A staff session is refused the reading, an owner's session is still refused every staff endpoint, and every answer of the reading is marked not to be stored, its 200, its 401, its two 404s, its 422 and its 500, each asked for in a test: `OWNER_ENDPOINTS` holds five, and the tests that read every path of `web/openapi.json` pass with the new one. A figure above `MAX_SAFE_CENTS` is answered 500 with "figure too large".
3. For an association with budgets of two years, three closed months of the later year and an entry dated in its open fourth month: every line's `budget_cents`, `previous_budget_cents` and `change_cents` are the figures written out in the test from the lines the test adopted, with a line that rose, one that fell and one that stayed; `through` names the third month; every `so_far_cents` is the figure written out in the test from the entries it posted in the three months, and holds nothing of the fourth; and each total is the sum of its lines.
4. `budget_cents` of every line equals `annual_budget_cents` of the income statement of a month of that year, for the fixture and, in a test of the world's balances, for `assoc-001` in 2025.
5. With one budget: `previous` is null and every `previous_budget_cents` and `change_cents` is null. With no closed month of the year: `through` is null and every `so_far_cents` is null. With no budget, and with no ledger: `years` is empty, `year` is null and `homes` is empty. With two budgets of which the later year has not begun by the database's date, the earlier is in view where no `first_month` is given.
6. An account that has a line in one of two years and none in the other is listed with zero for the year it has none, and its change is the whole amount.
7. A `first_month` that names no budget is 404; with none given the latest year that has begun is in view, and the earliest where two budgets are both of years that have not begun; and a fiscal year that does not start in January is named by its first and last month, on a fixture whose year starts in July.
8. `charges` holds what was billed to the owner's home with a due date in the year, on or after their first day and not after the database's date, grouped by amount and reserve part, and holds none of an earlier owner's charges: on a home that changed hands on the first of June, with charges due on the first of each month, the new owner reads those due from that day alone, and `owned_since` is that day. An owner of two homes of one association reads each from its own first day, and an owner of homes in two associations reads in each the homes of that association alone. `years` stand oldest first, the homes as the home's reading lists them, and the groups by due date, amount and reserve part, each on rows written so that another order would show.
9. The reading sends the same number of statements for a budget of one account and of sixteen, and for a home of two charges and of twelve.
10. The page draws each of its states in its words: a wait; a failed reading; each of the two 404s; no budget; one year with nothing closed; one year with a closed month; two years, with a change above zero, one below and one of zero; a home with two amounts in one year; a home with nothing billed; a charge with no reserve part; a home whose owner came inside the year, one whose owner came after it, and one whose owner sold it and bought it back after the year, who reads when this ownership began. It draws the columns **Budget {year before}** and **Change** only with a year before and **So far** only with a closed month, no cell of a drawn column is empty, and the words of the owner's home are the list of `web/src/look.test.tsx` with the one link added.
11. `seed_second_budget` adopts the world's budget where none stands, executes nothing on a second run, and writes nothing and exits 0 where a person adopted a budget of that year first; it exits 0 where a person's adoption comes between its look and its call, shown with the look answered as if no budget stood; `load_demo` holds the step last, and a load of a copy that holds it gains no audit entry.
12. The three browser files pass with their additions, the photograph is written, every rule of the style sheet for the page begins with `.portal-dues`, which a test of the style sheet holds, and `make check` and `make check-prod` exit 0 from a clean state.

## Testing Plan

Server tests in `server/portal/tests/`, the reading's in a file of its own, and the seed's in `server/world/tests/`. Page tests beside `PortalDues.tsx`. A deliberate break for each criterion that states a refusal, a sum, a count or an order, made in a copy under `var/` and recorded with the test that caught it.

## Files this piece changes

| Path | Change |
|---|---|
| `server/portal/dues.py` | New: the years, the lines and the charges. |
| `server/portal/api.py` | The endpoint, its schemas, and the docstring's count of what an owner's session opens. |
| `server/portal/tests/` | New tests, and `OWNER_ENDPOINTS` with its ids in `test_signin.py`. |
| `server/world/management/commands/seed_second_budget.py`, `server/world/management/commands/load_demo.py`, `server/world/demo.py`, `server/world/tests/` | The seed, the step, the docstring and the help of `load_demo`, and the seed's tests. |
| `scripts/check_prod.sh`, `docs/hosting/railway.md` | The production check's reading and the step's sentence. |
| `scripts/check_owner_emails.sh` | One comment: the owners' emails' two steps are the demo's 70th and 71st, and no longer its last. |
| `web/src/portal/PortalDues.tsx` and its test, the header's own component, the file of the two texts, `PortalApp.tsx`, `PortalHome.tsx`, `web/src/styles.css`, `web/src/styles.test.ts`, `web/src/look.test.tsx` | The page, the header both pages draw, the two texts in one place, the route, the link, the page's rules and the test that holds their prefix, and the words the link adds. |
| `web/openapi.json`, `web/src/api/schema.d.ts` | By `make types` alone. |
| `web/e2e/portal.spec.ts`, `web/e2e/zz-portal-mock.ts`, `web/e2e/zz-look.spec.ts`, `web/e2e/zz-small-window.spec.ts` | As above. |
| Existing tests | A count or an exact list that moves only because of what this piece adds: an endpoint of the portal, a route, a step of the demo, a photograph's name. The number of the demo's steps is held in `server/world/tests/`, `server/agents/tests/` and `server/signoffs/tests/`. Each is listed in the progress file with its file, its line and its reason. |
| `docs/progress/m3-4-where-the-assessments-go.md`, the builder's own decision log | As every piece. |

Nothing of `server/ledger/`, `server/actions/`, `server/tenancy/`, `db/` or any `migrations/` folder is changed, but for a test's count as the row above has it, and no command of the action layer is added.

## Rules for this piece, proposed for `CLAUDE.md` as portal rules 6 and 7

6. An owner reads an association's adopted budgets, and what its books hold through a closed month, only for an association in which they own a home today. Every figure of the association on that page is a stored budget line, the income statement's own year-to-date figure, or a sum or a difference of those worked out by the server. The page divides nothing, rounds nothing, shows no share and no percent, and gives no advice and no reason for a change.
7. What was billed to a home is shown to its owner from their own first day, as rule 5 has it for everything else of a home.

## Known limits accepted for this piece

- The page says that a budget changed and by how much, and not why. No row of the product holds a reason.
- A budget's lines are the chart's accounts. The world's chart has thirteen expense accounts and no transfer to reserves as an expense: what goes to the reserve fund shows as that fund's own revenue, **Reserve assessments**, and as the part of each charge.
- The column **So far** is shown through a closed month. An association whose months are not closed in the product shows none, however much was posted. What it holds for an expense is what the books recorded, paid or not.
- On a hosted copy the year 2026 of `assoc-002` has a budget and no month closed, so that year shows nothing billed and no column **So far**. The year 2025 shows both.
- A hosted copy has no owner with a login. The page is reached there by inviting one.
- The owner's home still writes its days as stored; this page writes them in words. The home's page is not changed beyond its one link.

## Rollback Plan

Revert the merge. The budget of 2026 the demo's step adopted stays on a hosted copy: a budget is never deleted. The staff's income statement of a month of 2026 of that association then shows a budget where it showed none, which is true of the copy.

## Effort Estimate

The session's estimate: about a day of a build. No model call and no spending.

## Out of Scope

- A reason for a change in words, by a person or a model.
- A budget for a year the product has none for, and any way to adopt one from a page.
- Shares, charts and comparisons with other associations.
- The staff seeing the owner's page.
- The reserve study's figures beside the reserve fund.

## Related

`docs/specs/m3-1-owner-portal.md`, `docs/specs/m1-8-budgets-statements.md`, `docs/specs/h2-demo-year-and-packet.md`, `docs/decision-logs/0072`.

## Settled at the merge

Settled by the founder's session on 2026-12-01, when the piece was merged. The text above stands as it was written; where it differs, this stands.

1. **Built on a `main` that did not move.** The branch was cut from `main` at `8b5f84a`, and `main` gained nothing while it was built. With this piece `main` holds five endpoints of the owner's portal, 72 steps of the demo, and 109 photographs, a hundred of them the look's file's, `109` this piece's; 3,587 server tests, 3,551 side by side and 36 one after another, 1,381 tests of the screens in 87 files, and five browser runs of 109, 1, 9, 7 and 1 tests. It adds no table, no migration, no command, no kind of work and no record of an agent.
2. **One stop of the build, decided by the founder's session while the build ran.** Two tests, in `web/src/inspectionFiles.test.ts` and `web/src/ownerEmailFiles.test.ts`, each refused by a pattern any photograph numbered above their own piece's in a file of `web/e2e/`, so `109` could not stand where "For the builder" put it. `109` stays in `web/e2e/zz-look.spec.ts`. Each of the two tests writes out, in `LOOK_GAINED_SINCE`, the names the look's file gained after its piece, one name, holds each to stand in that file exactly once, and holds its pattern, as it was to the character, against every file, the look's own with exactly those names taken out. The decision is in the progress file as it was sent, and look rule 10 says what a later photograph of the look's file needs. The rename of the first item of "For the builder" was made as written, ten edits.
3. **Where the code was not what the spec said.** The help of `load_demo` said that `--expect-replay` holds "the adoptions of the budgets": the 72nd step is not held by it, so on a copy that holds the 71 a load under the flag adopts the budget and exits 0, a test pins that, and the help says "for 2025". `tsc --noEmit` reads no browser file, so the gate's type check says nothing of `web/e2e/`; nothing was changed for it. And PostgreSQL hands the groups of a home's charges back by the group's own columns, so a test of their order passed with the reserve part left out of the order: the order has a function of its own, `groups_in_order`, and a test hands it five rows in each of their 120 orders.
4. **Tests more than the spec names.** `test_the_groups_are_put_in_order_whatever_order_their_rows_come_in`, by the point above; `test_the_day_handed_in_is_counted_itself` and `test_a_charge_due_on_the_first_or_the_last_day_of_a_year_is_of_that_year`, each after a break that every test had passed; and an assertion on the words of the statement that orders the homes, since this database orders text by code point with or without `COLLATE "C"`.
5. **Words left as they are.** About forty-five comments and docstrings of the demo's thirteen test files still say that the owners' emails' two steps are the list's last, or break a load's total down without the adoption, and line 14 of `scripts/check_board_report.sh` calls its command "the last two steps of the demo", which it was not before this piece either. No assertion rests on one. The progress file lists each under "Left as they are, and what they now say". The next piece that changes the demo's tests brings them, by the first item of its spec.
6. **Known limits added to the list above**, from a fresh reading of the code, a fresh reading of every edit to an existing test and the photographs, none with anything built for it:
   - A release fails where the world's key of this adoption already holds another call. A person with a staff login who sends a command to the API by hand under that key, before a copy's first load of the step, has the step's call refused `key_reuse_mismatch`: the seed exits 1, and so does every later release until a budget of 2026 stands for `assoc-002`, which the look then finds. No screen sends such a key. The spec asks for exit 1 on any refusal but `already_adopted` and a test pins it, where the owners' emails' loader forgives the same refusal (owner email rule 13). It stands: the cure is to adopt a budget of 2026 for that association by hand.
   - An answer the view does not make is not marked: by a reading of the code, which no test shows, an error raised inside the reading leaves as a 500 with no `no-store`. It holds nothing of an owner, and the portal's four earlier endpoints are marked the same way.
   - What was billed is counted to the database's own day, a day of UTC, and the sentence does not say so: "Billed to home 12 for 2026: 6 assessments" reads in June as twelve will in December. The column **So far** stops at a closed month and says so.
   - A charge is of the year its due day is in, whatever month its description names.
   - A count of one reads "1 assessment of $120.00 each.", as the page's sentence has it.
   - At 390 wide the tables scroll in their cards, and the first three end flush after the second column of figures, so that nothing shows that **Change** and **So far** stand to the right.
   - The owner's home writes a day as stored, `2025-02-28`, and this page in words, "Nov 18, 2024": two pages of one portal write a day two ways.
   - That nothing is divided and nothing is rounded is held by no test. The builder read it in the code, and so did the fresh reading.
   - The ledger has no reversal of an assessment. A wrong charge put right by a general entry against revenue lowers **So far**, and the home still reads the charge as billed.
   - **So far** is the income statement's year, which is the budget's year while an association's fiscal year keeps its first month. No command changes that month today, and the database does not hold a budget's first month to it.
   - No owner holds a login on a hosted copy, so nobody has seen the page with two years there: a manager invites an owner of a home of `assoc-002` first.
   - In `web/src/inspectionFiles.test.ts` the count that must be above 90 is taken before `109` is set apart, so it counts a hundred names where it counted ninety-nine, and the test's name still says "numbered after the look's last".
   - `web/e2e/zz-portal-mock.ts` answers the new reading, so the two older tests that draw the mock no longer show a stray request to that one address.
7. **What the founder's session checked before the merge.** Its own gate from a clean state on the head, `b7ee65f`, each step exit 0, `make check` in 2,189 seconds and `make check-prod` in 225, whose three loads each said "all 72 steps ran" and gained 27,009, 28 and 0 audit entries. Eight deliberate breaks of its own, each caught by a test for the reason meant: the person's homes not held to the association asked for; every home read from the earliest first day among the person's homes; the earliest closed month of a year in the place of the latest; a budget of zero sent for a year before that has none; **So far** taken from the budget's year to date; the seed's look asking for a budget of any association; on the page, a home bought in the year's last month told that its ownership began after the year; and a total not held to its columns. A fresh reading of every edit to an existing test, 23 files, which found no assertion removed or made looser but for the count of the point above, and no test deleted or skipped. A fresh reading of the code for twelve things that must hold, which found none broken on a path an owner can reach, and the limits above. The 45 changed files held to the table of files, with the two tests of point 2. And the photographs `109` and `14`, with every total of `109` added up by hand.
8. **The commits.** Seven on `8b5f84a`. The builder's gate ran from a clean state on `3c76cb3`, each step exit 0 at the first try, and one commit of documents followed it; the founder's session's own ran on the head.
9. **What a release adds.** The demo's 72nd step executes one command at a copy's first load after this merge, the adoption of the world's budget for 2026 for `assoc-002`, and none after. An owner of a home of that association then reads two years: 2025 with the column **So far** through December 2025, and 2026 with a change on fourteen of its sixteen lines, by the builder's working from the full world's file, which the founder's session did not repeat.
10. **Text for `CLAUDE.md`.** The fourth piece of M3 in the paragraph of the specs; in the row of `make check` what each owner reads of the page, the hundredth photograph and the page at 390 by 844; in the row of `make check-prod` the four budgets; `--steps 71` and the sentence of `seed_second_budget` under the table; portal rules 6 and 7 as this spec proposes them and an 8th, what the build found that a later builder needs; hosting rule 4; and in look rule 10 the two tests' lists.
11. **Decided at the merge by the founder's session's own recommendation.** The founder gave the word for this merge beforehand, to merge the piece when it was done, and said to go by the founder's session's recommendation on any question meanwhile. Three were decided so, and each can be decided otherwise: the words of point 5 stay as they are until the next piece; the limit of the world's key stands, with no change to the seed; and the page's words stay as built, the count of one among them.
