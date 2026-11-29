# M4 agent 5, first piece: the close desk

An agent that works out, for an association's earliest open month, the steps that close it, and proposes each step through the action layer; and one page, the close desk, where a person sees what stops the month from closing and approves the steps with one press. The runner is code and calls no model. The agent closes nothing itself.

Shared conventions: `docs/specs/m1-ledger.md` and `docs/specs/m0-foundations.md`, and for what an agent shares with those before it, `docs/specs/m4-4-board-report-agent.md`. Branch: `m4-5-1-close-desk`, cut from the commit of `main` that holds this spec and decision log `0050`. It needs nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own and no API key. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

Three sibling pieces are built at the same time on their own branches: `docs/specs/m4-6-2-lender-second-reply.md`, `docs/specs/c1-agents-in-view-and-small-repairs.md` and `docs/specs/g1-server-tests-side-by-side.md`. "Shared files this piece may change" says where this piece meets them.

## Context

The plan's agent 5 is the month-end close assistant. On 2026-11-28 the founder chose its first version, a close desk and the bank lines the rules cannot place, and it is built in two pieces (`docs/decision-logs/0050`). This is the first: one page that shows what stops a month from closing, where the agent proposes each step, match, reconcile and close, and a person approves. The second piece, specified later, adds a model that reads a bank line no rule matches; only the places it attaches to are here.

What a person meets today. A month cannot be closed on a screen: reconciling and closing are management commands that run as the system actor, the Bank and Trial balance pages only read, and the two work items lead to those pages.

How the work is divided. The made-up books are clean: every bank line matches by a rule or is a fee or an interest line to record. So nothing in this piece needs judgment. **Code works the steps out, the agent proposes them, a person approves, and each command of the ledger still decides for itself.**

Few decisions. A clean month is seven commands. The runner proposes the existing commands one by one, and the page approves them in order when a person says so, stopping at the first that is not carried out. This was chosen over one new command that carries a whole close out in one transaction: the action layer allows it as it is ("Current State"), it adds no command to the money core, and the audit log then says of every step who approved it and which command ran. Its costs are in "Known limits".

Who approves. The founder's words were that a manager approves. That is not what this piece builds. The ledger lets an admin and an accountant run these commands and no manager, and on 2026-11-28 the founder kept the ledger's roles: an accountant or an admin approves a close, and a manager sees the desk and may only reject.

## Current State

Read on `main` at `d080b0d`, whose code is that of `1258d87`. Where the code differs, the code wins and the builder reports the difference.

- **No screen closes a month.** For each of an association's two bank accounts the steps are `import_bank_statement`, `match_bank_statement`, `record_bank_item` for each fee and interest line, and `reconcile_bank_account`; then `close_period`. All five allow `admin` and `accountant` and no other role (`ADMIN_ACCOUNTANT`, `server/ledger/commands/__init__.py:6`). Only `reconcile_month` and `close_month` issue them, as the system actor (`server/world/replay.py:609-841`). `web/src/pages/Bank.tsx` and `TrialBalance.tsx` send no command. The two work items lead to `bank` and `trial-balance` (`server/work/items.py:434-477`), and a proposal that no agent's record names leads to the audit log (`:205`).
- **What stops a close**, in the handler's order (`server/ledger/commands/close_period.py:156-204`): `earlier_period_open`; `prior_year_open`, for the first month of a fiscal year whose year before is not closed; `not_tied`, with the first problem `first_problem` (`:68`) finds, the bank check last; and `not_reconciled`, with the account's name, for a bank account opened by the month's last day whose statement of the month has no reconciliation. The four are written in the handler, in no function. A closed month does not reopen.
- **A statement is whole.** It is taken in once for an account and a month (`already_imported`, `import_bank_statement.py:131`) and never changed, so no line arrives later. What can change under a prepared close is the books, a match, an item someone recorded, a reconciliation, or the month's status.
- **Nothing takes in a statement alone.** `reconcile_month` takes it in from `events.jsonl` and goes on to match, record and reconcile (`replay.py:710-818`), each under a key of its own.
- **A proposal is stored before its command could run.** For an agent at `suggest`, `execute` validates the payload, checks that the rows it names exist, checks permission, claims the key and stores the `Proposal` (`server/actions/execute.py:101-152`, `:335`). The handler does not run. The four commands' payloads name a statement, a bank line, or an association and a month, which exist before any step is carried out. So a step can be proposed while an earlier one is not yet carried out.
- **An approval runs the command as the person.** `approve_proposal` (`server/actions/commands/approve_proposal.py:95-116`) refuses a person whose role the stored command does not allow, validates the stored payload again and runs the handler. A refusal carries the stored command's own code and leaves the proposal pending. An approval writes two audit entries, both by the person. `reject_proposal` allows admin, manager and accountant. Each request is one transaction. Neither an agent nor the system actor can decide a proposal (`deciding_staff_id`, `:46`).
- **Levels.** `record_bank_item` sets `agent_may_execute` to false (`record_bank_item.py:46`): `auto` cannot be set for it, and a stored `auto` is read as `suggest`. The other three do not, so at `auto` an agent's call would carry them out. The board report agent's runner stops when its command is at `auto` anywhere, and leaves an association at `off` waiting (`server/agents/report.py:255`, `:279`).
- **The bank's rules are functions that read** (`server/ledger/bank.py`): `journal_lines_for` (`:138`) and `accounts_for` (`:196`), which `match_bank_statement` asks of each line in line order, and `figures` (`:344`), which gives the books' balance and each line the bank has not seen. `ITEM_ACCOUNTS` (`record_bank_item.py:22`) says which account a fee and an interest line belong on.
- **The books are clean.** In the world for seed 1 a month's operating statement holds one fee and its reserve statement one interest line, and every other line matches by rule. `manage.py prove_years` requires every command of `reconcile_month` to end `executed` for all 1,200 months. Read from `events.jsonl` at full scale: January 2025 of `assoc-003`, Gallagher Townhomes, has 57 lines on the operating account, one of them a fee of 23.00, and a closing balance of 202,200.44; and 3 lines on the reserve account, one of them interest of 829.10, and a closing balance of 596,595.88. The small world's `assoc-003` has the same shape.
- **The oracles.** `verify_ledger` holds a closed month to `events.jsonl`: every balance, each statement, the four figures of each statement's latest reconciliation and the ledger's five checks. It does not read who reconciled or who closed. `verify_statements` needs the year's budget adopted.
- **What `make check` runs, and what rests on it.** Six scripts, then every browser file under `web/e2e/`, in the order of their names: `web/playwright.config.ts` sets `testDir` to `e2e`, and the `e2e` service runs `npx playwright test` (`docker-compose.yml:109`). `assoc-001` alone has books: January and February 2025 closed, and March open, into which `bills.spec.ts` and `invoice-inbox.spec.ts` post. Three browser files rest on that: `zz-work.spec.ts:75-76` counts 49 squares with no books, `zz-vendors.spec.ts` expects one association on its vendor's page, and `zz-vendor-choice.ts` picks `vendor-005`, which has bills in January 2025 of `assoc-003`. So the desk's month cannot be given books before those files run.
- **What reads a file under `web/`.** `tsc` reads `src` and `vite.config.ts` (`web/tsconfig.json`), Vitest `src/**/*.test.{ts,tsx}` (`web/vite.config.ts`), and Biome everything. The production image builds with `tsc --noEmit && vite build`, and `scripts/check_prod.sh` runs one browser file by its path, `e2e/smoke.spec.ts` (`docker-compose.prod.yml:101`).
- **The photographs.** `zz-look.spec.ts` writes 23 to `var/look/`. Its last test holds its own list: the names it took in this run, and that each of those files is not empty (`:326-331`). It does not list the folder, and nothing else in the repository reads it. The repairs piece adds `24` to `27`.
- **The demo.** `DEMO_STEPS` holds 55 steps (`server/world/demo.py:176-206`). `scripts/check_prod.sh:225` holds the proposals that wait to four, and the second load to 28 audit entries.
- **The screens.** The shell has seven tabs (`web/src/shell/Shell.tsx:48`), listed again in `Shell.test.tsx:31` and held exactly by two browser files, `zz-navigation.spec.ts:17` and `zz-small-window.spec.ts:99`. The Bank page has the words "Statement closing balance", "Balance in the books", "Deposits in transit", "Outstanding payments" and "In balance". A page's command takes its key from `keyFor`, so a second press replays.
- **Tests that list things one by one** hold the fenced tables, each with a row in the fixture of `server/conftest.py`, the control commands, the registered commands, the files that may build the system actor, the staff endpoints, the routes and the tabs.

## Proposed Change

### One rule of the close, in one place

The desk shows what `close_period` checks, so it asks the close itself. The handler's four checks move, unchanged, into one function of `server/ledger/commands/close_period.py`.

`close_conditions(period)` gives one condition for each check, in the handler's order: `earlier_period_open`, `prior_year_open`, `not_tied`, and one `not_reconciled` for each bank account opened by the month's last day. A condition has its `code`, whether it `holds`, a `detail` (the first problem for `not_tied`, cut as today; the account's name for `not_reconciled`) and, for `not_reconciled`, the bank account. A condition is worked out only when it is asked for. The handler, once it has locked the month and found it open, refuses with the first condition that does not hold, so it stops where it stops today and reads no more. The desk asks for all of them, with no lock.

The sheet calls it through the module, as `close_period.close_conditions`, and `close_conditions` reaches `first_problem` and `CHECKS` by the module's own names. So the existing tests' patches of those two names (`server/ledger/tests/test_close.py:517`, `test_close_real_commit.py:250`) and the new test's patch of `close_conditions` each reach the handler and the desk.

Three things hold this change (CD-1). What `close_period` refuses, in which order, and with which code and detail, is as it was. Every existing test of `close_period` passes unchanged. And a test holds the handler and the desk to the one function.

### The month's sheet

`close_sheet(association_id, today)`, in a new module `server/agents/close_sheet.py`, reads what the desk shows and what the runner goes by. It writes nothing and takes no lock. `today` is handed to it: the endpoint and the runner read the database's date, and a test hands over the day it means.

**The month** is the association's earliest open month, with its `close_conditions`.

**Each bank account** opened on or before the month's last day, in the order of its cash account's code, with its statement of the month, or none. Each line of a statement has one place, the first of these that fits:

| Place | The line |
|---|---|
| `matched` | has a match |
| `to_record` | is a fee or an interest line on the account `ITEM_ACCOUNTS` gives its kind, in a ledger that has the other account |
| `by_rule` | is no fee and no interest line, and the rules find its journal lines: `journal_lines_for` gives lines that `accounts_for` accepts, none of them taken by an earlier line of this reading. Lines are read in line order, as `match_bank_statement` reads them |
| `unplaced` | anything else |

**The figures after the steps**, for an account whose statement is in, from `figures` for its cash account as of the month's last day:

| Figure | Value |
|---|---|
| `ledger_balance_cents` | the books' balance, plus each `to_record` interest line, less each `to_record` fee |
| `deposits_in_transit_cents`, `outstanding_payments_cents` | the two totals of `figures`, each less the journal lines a `by_rule` line takes |
| `difference_cents` | the statement's closing balance, less the books' balance, plus the deposits in transit, less the outstanding payments |

With the statement's closing balance these are the four figures `reconcile_bank_account` will store.

**`entries`**: how many journal entries of the association are dated on or before the month's last day, not counting those of kind `bank_item`. No posted entry is deleted and earlier months are closed, so it changes exactly when an entry other than a bank's item is posted into the month.

**`readiness`**, the first of these that applies:

| `readiness` | When | The month |
|---|---|---|
| `no_open_month` | the association has no open month | waits |
| `not_ended` | the month's last day is not before `today` | waits |
| `no_statement` | an account has no statement of the month | waits |
| `prior_year_open` | that condition of the close does not hold | needs a person |
| `not_tied` | that condition of the close does not hold. A statement whose reconciliation no longer stands is such a case | needs a person |
| `unplaced_line` | a line is `unplaced` | needs a person |
| `out_of_balance` | an account's `difference_cents` is not zero | needs a person |
| `ready` | otherwise | can be prepared |

**`figures_sha256`**, when every account has its statement: the SHA-256, in the world's canonical form of JSON, of the month, `entries`, and for each account its id, its statement's id, closing balance and number of lines, each fee and interest line of the statement (line number, kind, amount) whatever its place, and the first three figures after the steps. It holds no count of places. Carrying a step out moves lines from one place to another and leaves every hashed value as it was, so the hash changes only when the books or the bank's side change by something other than the steps.

### The steps

For a month that is `ready`, in this order. For each bank account, in the sheet's order: `match_bank_statement {statement_id}` when a line is `by_rule`; `record_bank_item {bank_line_id}` for each `to_record` line, in line order; `reconcile_bank_account {statement_id}` when the statement has no reconciliation. Then `close_period {association_id, period}`. A step that is not needed is not there. January 2025 of `assoc-003` has seven: match, record and reconcile for each account, and the close.

### The runner, the record and the command

`manage.py prepare_closes --company C [--limit N]`, in a new module `server/agents/close.py`. It exits 1 when the run stops, and 0 otherwise. `--limit` counts the months prepared, as the board report runner's counts the months to draft (`server/agents/report.py:529`): an association that waits, or whose month needs a person, never keeps a later one from being prepared.

For each association of the company with a ledger, by name and then id, in one transaction: lock the association, as every command that matches does. Then the first of these:

1. One of the four commands is at `off` there: the association waits, one line says so, and nothing is written, also where its month needs a person.
2. The month waits, by the sheet: one line says why, and nothing is written.
3. The month has an **open** preparation, one with a step whose proposal is pending: it is left as it is, in one line, also when it is out of date. The agent cannot reject.
4. A person is needed: the month is logged with that reason, unless its latest preparation is `needs_person` with the same reason.
5. `ready`: each step's command is called as the agent "Close agent", made with `create_agent` under `close-agent:create_agent`, under the key `close-agent:<association id>:<YYYY-MM>:<number>:<step>`, where `<step>` is the step's number, from 1. Then the preparation is logged as the system actor under `close-agent:log:<association id>:<YYYY-MM>:<number>`. `number` is one more than the month's preparations so far, so a month that is prepared again is proposed anew.

**Levels.** The agent proposes and no more, by the board report agent's rule (report rule 2 of `CLAUDE.md`).

| Level, for the association | `match_bank_statement`, `reconcile_bank_account`, `close_period` | `record_bank_item` |
|---|---|---|
| `suggest`, the level with no row | proposed | proposed |
| `off` | the association waits and the run says so; nothing is written, not even that its month needs a person | the same |
| `auto` | if the level is `auto` for the company or for any association, the run stops before anything is written and says so | cannot be set. A stored `auto` is read as `suggest` by `execute`, and the step is proposed |

If a call ends anything but `proposed`, because a level was changed meanwhile, the transaction is rolled back with whatever that call carried out, nothing of the month is stored, and the run stops with one line.

**`log_close_preparation`**, a command only the system actor may run, added to `CONTROL_COMMANDS`. Payload: `association_id`, `period`, `number`, `outcome` (`prepared` or `needs_person`), `reason`, `steps` (each a command's name and a proposal's id, in order), `sheet` (what is hashed, as named values) and `figures_sha256`. It refuses `no_period`; `period_closed`; `already_prepared` when the month has an open preparation; and `proposal_mismatch` unless each step names a pending proposal of that command for that association, the last of them the `close_period` of that month, and `figures_sha256` is the hash of `sheet`.

**`ClosePreparation`**, a new table of `server/agents/` (`close_preparation`), fenced, never changed or deleted: `association`, `period`, `number`, `outcome`, `reason`, `steps`, `sheet`, `figures_sha256`. `period` is a foreign key to the month, held to the association by the three-column constraint `board_report_draft` has (`server/agents/migrations/0003_board_report.py:17-19`). The database holds one row to an association, a month and a number; `outcome` to its two values; a `prepared` row to steps, a sheet and a hash, and no reason; and a `needs_person` row to one of the four reasons and none of the other three.

**`manage.py seed_close_desk --dir D --association A --period YYYY-MM`** prepares one named month of a loaded world, by the same code. It writes nothing and exits 0, with one line, wherever one of the three commands is at `auto`, for the company or for any association, so that a release never fails for it; where one of the four is at `off` for its association; and when the month has an open preparation, is not the association's earliest open month, waits, or is logged already as needing a person. It exits 1 only for an association or a month the world's ledger does not have. So it prepares a month again after a visitor rejected its steps, and what is left after a visitor approved some and rejected the rest.

### The world's statements

`manage.py import_statements --dir D --association A --period YYYY-MM`, with its function in `server/world/replay.py`: for `operating` and then `reserve`, the `import_bank_statement` of `reconcile_month`, with the same payload and under the same key, as the system actor, and nothing after it. Run again it executes nothing. `reconcile_month` run after it finds both statements as replays and goes on. It exits 1 where `reconcile_month` raises.

### Fixture

The fixture of `server/conftest.py` gains, for each company, as its last command, one `log_close_preparation` as the system actor: the second association's open February 2025, `needs_person`, `not_tied`, number 1. The counts the fixture's tests hold rise by that one command and its audit entry.

### One endpoint

**`GET /api/associations/{association_id}/close-desk`**, in a new module `server/agents/close_api.py` with a router of its own: a staff session, no role. 404 for an association that is not the company's or has no ledger. It sends no word on whether a statement is reconciled but the close's own condition: the page words nothing else.

- `association: {id, name}`.
- `month`: null with no open month. Otherwise `period: {label, first_day, last_day}`, `readiness`, `entries`, `conditions` (each `code`, `holds`, `detail`, and `bank_account: {id, name}` or null) and `accounts`. An account has `bank_account`, `statement` (its two balances and its number of lines, or null), `lines` (the number in each of the four places), `to_record` and `unplaced` (each line with the fields the Bank page's endpoint gives a line) and `after` (the four figures after the steps, or null with no statement).
- `preparations`: every preparation of the association, the newest first. Each has `id`, `number`, `period`, `outcome`, `reason`, `prepared_at`, `state` and `steps`. A step has its `number`, `command`, `proposal_id`, the proposal's `status`, its `bank_account` or null, and for `record_bank_item` the line's number, kind and amount.

`state` has one rule, in this module, the first that applies:

| `state` | When |
|---|---|
| `needs_person` | the outcome is `needs_person` |
| `closed` | every step is approved |
| `not_used` | a step is rejected |
| `changed` | a step is pending, and the month is no longer the association's earliest open month, or the sheet built now is not `ready`, or its `figures_sha256` is not the stored one, or the steps it gives now are not the pending steps, by command and payload, in order |
| `waiting` | otherwise: what is left of it is what the runner would prepare now |

### One page

**`/associations/:associationId/close`** (`web/src/pages/CloseDesk.tsx`), with a tab **Close** after **Bank**. Heading "Close desk". Page links: "Associations · Trial balance · Bank". The association's name. Since `u1` the page has no line of links and names no association: the tabs and the side navigation have the three links, and the header of an association, above the tabs, has the name and reads again once the steps of a card were sent. While loading, "Loading the close desk…"; on a failure, "Could not load the close desk." with a button "Try again"; for a 404, "This association has no ledger yet."; with no open month, "No month is open." Nothing the server sends is set as HTML.

**The month that waits**, under its name in words:

- One sentence for `readiness`, unless the month has a preparation that is `waiting` or `changed`: "This month has not ended."; "A bank statement of this month is not in."; "The year before is not closed."; "The books do not tie."; "A line of a bank statement matches no rule."; "The bank and the books would not agree."; and for `ready`, "Nothing is prepared yet. The agent prepares this month at its next run."
- A table, "What the close checks", in the close's order: "No earlier month is open", "The year before is closed", "The books tie", and "<account> is reconciled" for each account. Each has a pill, "Holds" or "Stops the close". The detail of `not_tied` stands under its words, as text.
- For each account, its name. Under a heading "After the prepared steps", since these figures are not yet in the books, the Bank page's four words with the figures after the steps, and "In balance" or "Out of balance by" an amount, as the Bank page draws them. Then "Lines of the statement", "Matched", "Match by rule", "To record" and "Match no rule", each with its number. A table "To record" (day, kind, description, amount) when it has a line, and a table "Lines that match no rule" (day, kind, reference, description, money in, money out) when it has one. With no statement, "No statement for this month."

**The preparations**, each a card with its month, its number and a pill: "Waiting", "Out of date", "Closed", "Not used" or "Needs a person". With none, "Nothing was prepared yet." A card that needs a person has its reason's sentence. A prepared card has a table of its steps: the step's number; "Match the statement by rule", "Record the fee", "Record the interest", "Reconcile the account" or "Close the month"; the account; the amount of a fee or interest; and a pill, "Proposed", "Approved" or "Rejected". The pills' colours are in "Amendments to the look spec".

**Two buttons.** The page sends the commands itself, as the drafted reports' page does, and no new endpoint writes. The server decides; the page only chooses who is offered a button.

- **"Approve and close"**, on a `waiting` card, for an admin and an accountant. On the press the page reads the desk once more, and goes on only if the card is still `waiting` with the same pending steps; otherwise it shows the card as it now is and sends nothing. Then it sends `approve_proposal` for each pending step, in order, one at a time, and stops at the first that is not carried out. While it runs the buttons are off and the page says "Step 3 of 7". Each key comes from `keyFor` with the step's proposal id, so a second press replays.
- **"Reject"**, on a card with a pending step, for an admin, an accountant and a manager: a field "Reason" and a button "Record rejection", as the drafted reports have them. It sends `reject_proposal` for each pending step, the last step first, so that the close goes first, with the reason given.

A `changed` card says "The books changed since this close was prepared. Reject it, and the next run prepares the month again." and offers no approval. A manager and a read-only member see everything and read "An accountant or an admin approves a close." A read-only member is offered no button. After the last step the desk is read again.

### When a step is refused part of the way

Each approval is a request and a transaction of its own, so the steps carried out before a refusal stay. Each stands by itself, with its own audit entries, and is right whether or not the month closes. The refused step and those after it stay pending. The page says "Step 4 was not carried out:" with the refusal's code, "Your role cannot do this." for a 403, or "The result is not known." when no answer came, and reads the desk again.

The card is then `waiting`, with its button, if what is left is still what the runner would prepare. Otherwise it is `changed`: a person rejects what is left, and the next run prepares the steps still needed, under the next number.

| What happened meanwhile | What an approval meets | The card |
|---|---|---|
| An entry was posted into the month | each command checks the books as they are; `close_period` refuses `not_tied` if they no longer tie | `changed`, by the hash |
| Someone recorded a fee or interest line | `record_bank_item` refuses `already_matched` | `changed`, by the steps |
| Someone reconciled and closed the month by the management commands | `record_bank_item` refuses `already_matched`, `close_period` refuses `period_closed` | `changed`: the month no longer waits |
| A second person pressed the button | `approve_proposal` refuses `proposal_not_pending` | read again, it shows what the other did |
| The browser was closed after step 3 | nothing | `waiting`, with four steps left |

A call to `approve_proposal` that does not come from the page is not held back by `state`. The ledger's own rules hold it: out of order, `reconcile_bank_account` refuses `unmatched_lines` and `close_period` refuses `not_reconciled`.

### `make check` and the demo

The month is January 2025 of `assoc-003`, in both. It is that association's first month, and no other script, browser file or step of the demo posts into its books: March 2025 of `assoc-001` stays open for the invoice that waits, and the closed year of `assoc-002` is as it was.

**`make check`** runs everything it runs today, the browser files included, and then three lines more. No line it has today is changed.

1. `scripts/check_close_desk.sh`: `make replay` of `assoc-003` through 2025-01-31, `adopt_world_budget` for 2025, `import_statements` and `seed_close_desk` for 2025-01; then `seed_close_desk` again, which must execute nothing; then `manage.py shell` reads that the company holds one preparation, `prepared`, number 1, with seven pending proposals in the order of "The steps", and that the association has no match, no reconciliation and no `bank_item` entry.
2. `$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.close.config.ts`: the desk's own browser file, alone.
3. `scripts/check_close_desk_closed.sh`: `verify_ledger` and `verify_statements` for `assoc-003` and 2025-01; `manage.py shell` reads that the month was closed by a staff member whose role is accountant and that the seven proposals are approved by that member; and `seed_close_desk` once more, which must execute nothing.

**How the desk's file stays out of the first run.** It is `web/e2e-close/close-desk.spec.ts`, and the first run reads `web/e2e/` and no other folder, by the `testDir` of `web/playwright.config.ts`. A new file, `web/playwright.close.config.ts`, imports that config's settings and changes `testDir` alone, to `e2e-close`; line 2 names it, in a command that takes the place of the service's own. So no config, no Compose file and no existing line of the `Makefile` changes, and the existing browser files meet the world they meet today, in which `assoc-001` alone has books. Were the desk's file under `web/e2e/`, the first run would meet it before a month is prepared, and fail. Neither new file is read by `tsc`, by Vitest, by the production image's build or by `scripts/check_prod.sh`; Biome checks both.

**The desk's browser file**, at 1440 by 960. As `accountant1@example.com` it opens **Close** of Gallagher Townhomes and finds January 2025 waiting; the two closing balances, the two numbers of lines and the amounts of the fee and of the interest as it reads them from `events.jsonl`; both accounts "In balance"; seven steps "Proposed"; and two conditions that stop the close. It photographs the whole page as `28-close-desk-waiting`. It presses "Approve and close", which sends seven `approve_proposal` and nothing else, and finds the card "Closed", the Bank page "Reconciled" and "In balance" for both accounts of 2025-01, and the trial balance of 2025-01 "Closed". It photographs the desk again as `29-close-desk-closed`, and fails unless both files were written to `var/look/` in this run and are not empty.

**The photographs** are numbered after the four the repairs piece adds. `zz-look.spec.ts` is not changed: a month waits at the desk only after that file has run, and its last test does not mind a file it does not know. This departs from the wording of look rule 10, which names that file alone. The build proposes for `CLAUDE.md`: "The look is judged by eye, from the photographs `web/e2e/zz-look.spec.ts` and the close desk's own browser file write to `var/look/`. No test compares pictures."

**The eighth tab** is the one thing of this piece an existing browser file meets. `zz-navigation.spec.ts` and `zz-small-window.spec.ts` hold the seven tabs exactly, so each gains the eighth and nothing else.

**The demo.** `DEMO_STEPS` gains four steps after those it has: `replay_events` for `assoc-003` through 2025-01-31, `adopt_world_budget` for 2025, `import_statements` and `seed_close_desk` for 2025-01. `scripts/check_prod.sh` holds that January 2025 of `assoc-003` is open, the one preparation as line 1 reads it, and eleven proposals that wait. The second load still adds 28 audit entries, and the third none.

### What the second piece attaches to

- **The sheet's `unplaced` lines** are what its model reads. A line it can place becomes a `match_bank_line` step before the account's reconciliation: that command exists, and tests alone call it. `unplaced_line` then stops only a month with a line it could not place.
- **The record.** `steps` and `sheet` are lists and named values, so a new kind of step needs no migration. A model's columns come with that piece's own.
- **The page's table "Lines that match no rule"** gains the proposed match and its reason.
- **The world** is not changed for it: its months with planted lines are a golden file beside the world (`docs/decision-logs/0050`).
- **Three places do not fit it without change.** The runner holds the association's lock in one transaction from the sheet to the log, and a model call cannot sit inside that. The rule for `changed` compares the steps code derives now with the pending steps, which cannot cover a step a model chose. And the database holds a row that needs a person to four reasons, so a fifth is a migration.

### Amendments to the look spec

The founder's session makes these in `docs/specs/d1-look-of-the-screens.md`, in the commit that holds this spec. The build does not change that file. Each gives the words that stand there and the words that take their place.

1. "The shell of the staff's screens", item 2. For "holds seven links in this order" read "holds eight links in this order", and for "**Bank** (`bank`), **Statements** (`statements`)" read "**Bank** (`bank`), **Close** (`close`), **Statements** (`statements`)".
2. "What the founder should see". For "with the seven tabs" read "with the eight tabs", and for "The fourteen photographs are" read "The photographs are".
3. D1-3. For "On each of the nine routes under `/associations/:associationId/`, `nav` named **Association** holds the seven links in order" read "On each of the eleven routes under `/associations/:associationId/`, `nav` named **Association** holds the eight links in order". D1-2 has the same count: for "on each of the nine routes of an association" read "on each of the eleven routes of an association". `web/src/App.tsx` has ten such routes since the drafted reports, and the close desk is the eleventh.
4. "Photographs of the look". For "Every other new Playwright file is named `zz-…` too and issues no command." read "Every other new Playwright file of this piece is named `zz-…` too and issues no command. One later file is the exception: the close desk's own browser file, `web/e2e-close/close-desk.spec.ts`, is not named `zz-…`, runs alone after all the others, issues commands, and writes two photographs, `28-close-desk-waiting` and `29-close-desk-closed`." And after that paragraph, a new one: "More photographs came with later pieces. On `main`, `zz-look.spec.ts` writes twenty-three, `01` to `23`; the repairs piece adds `24` to `27`; and the close desk's own file writes `28` and `29`."
5. D1-13. For "leaves fourteen photographs in `var/look/`." read "leaves its photographs in `var/look/`: fourteen when this piece was built, twenty-three on `main` today, and twenty-seven with the repairs piece. The close desk's own browser file leaves `28` and `29`."
6. The table of pills. In the row of "In balance", for "Trial balance, bank, statements, a packet" read "Trial balance, bank, statements, a packet, the close desk". And these rows are added, before its last:

| Where | The state's text | Pill |
|---|---|---|
| Close desk | a condition: Holds | green |
| Close desk | a condition: Stops the close | amber |
| Close desk | Waiting, Out of date, Needs a person | amber |
| Close desk | Closed | green |
| Close desk | Not used | grey |
| Close desk | a step: Proposed | blue |
| Close desk | a step: Approved | green |
| Close desk | a step: Rejected | grey |

### What the founder should see

After `make check`, signed in as the admin: under **Close** of Gallagher Townhomes, February 2025 waits for its statements, and under it the card of January 2025 is "Closed", with seven steps "Approved". Under **Close** of Taylor Homeowners Association, March 2025 waits for its statements. In `var/look/`, `28` shows the desk as January waited, with its seven steps and its two buttons, and `29` the desk after the close.

On the hosted demo, after the first release that carries this piece, and with `KEEP=1 make check-prod` before it: under **Close** of Gallagher Townhomes, January 2025 waits as photograph `28` shows it, and an accountant or the admin closes it with one press.

## Acceptance Criteria

Each is a test that runs in `make check`, but for CD-15 and CD-16, which are the other two gates. No test calls a model.

- **CD-1.** The close's conditions. `close_conditions` gives the conditions in the handler's order and works out none after the one it was last asked for. For a month with an earlier month open, a first month whose year before is open, books that do not tie, an account with no reconciliation and an association with no bank account, the first condition that does not hold has the code and detail `close_period` refuses with; a month with two is refused with the earlier. Every existing test of `close_period` passes unchanged. With `close_conditions` replaced in the test by one made-up condition that does not hold, `close_period` refuses with it and the endpoint lists it alone.
- **CD-2.** The places and the figures, on books built by commands in the test. Each line has the place the table gives it: a matched line; a fee on the operating account and interest on the reserve account; and a fee on the reserve account, a check whose number no payment has, and the second of two deposits of one reference, which are `unplaced`. After `match_bank_statement` is carried out its `matched` is the number that were `by_rule`, and after `reconcile_bank_account` its four figures are the sheet's.
- **CD-3.** The readiness, the steps and the hash. Each row of the readiness table, a month with two reasons given the first: a month whose last day is the day handed over is `not_ended` and one whose last day is the day before is not, a statement whose reconciliation went stale makes `not_tied`, and `out_of_balance` is given for figures handed to the function in the test. The steps are those of "The steps", in order, with none that is not needed. `figures_sha256` is the same before and after each step is carried out and after a person records an item by hand; it changes when a bill is recorded in the month and when a payment is, and not for an entry dated after the month.
- **CD-4.** The runner. It prepares the earliest open month of each association that is `ready`, in the stated order. Every call ends `proposed` and nothing is carried out: no match, no entry, no reconciliation, and the month is open. The agent can neither approve its proposals nor run the log. A second run executes nothing, and two runs at once leave one preparation. A month that waits is not logged; one that needs a person is logged once for a reason. An association at `off` for any of the four commands waits and nothing is written there, also where its month needs a person. `--limit` counts the months prepared. `auto` for any of the three, anywhere, stops the run before a call, and a stored `auto` for `record_bank_item` does not. A level changed between two calls rolls the month back, stores nothing and stops the run. A month whose steps were all rejected is prepared again as number 2, with new keys and new proposals.
- **CD-5.** The table refuses a change, a deletion, a second row of a month and a number, an outcome outside the two, a month of another association, a `prepared` row with no steps or no hash, a `needs_person` row with steps or with a reason outside the four, and a row of another company. The fence test knows the table and the fixture holds a row of it.
- **CD-6.** `log_close_preparation` is run by the system actor alone: a staff member of any role and an agent are denied, and it is in `CONTROL_COMMANDS`. It refuses each of its four cases: `proposal_mismatch` for a proposal of another command, of another association or already decided, for a last step that is not the month's close, and for a hash that is not the sheet's.
- **CD-7.** The endpoint. Every field, for a month in each readiness and with no open month. `state` for each row of its table: `changed` for each of its four causes, `waiting` after the first three steps are approved, `not_used` with steps still pending, `closed`. 401 with no session, 404 for another company's association and for one with no ledger. Each of the four roles reads it. It writes no row and no audit entry.
- **CD-8.** The proof. On the small world for seed 1, `assoc-003` is replayed through 2025-01-31, its budget adopted, its statements taken in with `import_statements`, and its January prepared by the runner. An accountant approves the seven proposals in order through `approve_proposal`. Then every check of `verify_ledger` and of `verify_statements` holds for 2025-01, as after `reconcile_month` and `close_month`. The audit log holds two entries for each step, by the accountant, and the two `bank_item` entries name the accountant and `record_bank_item`. February, reconciled and closed on top with `reconcile_month` and `close_month`, passes `verify_ledger`.
- **CD-9.** Who may, and in what order. A manager's and a read-only member's approval of any step is denied and changes nothing; a manager's rejection is carried out. With every step pending, approving the close first is refused `not_reconciled`, and approving a reconciliation first `unmatched_lines`; each stays pending.
- **CD-10.** Refused part of the way, on the small world, after three steps were approved. (a) A bill is recorded in the month. (b) A person records the reserve account's interest: approving that step is refused `already_matched`. (c) The month is reconciled and closed with `reconcile_month` and `close_month`: approving the item is refused `already_matched` and the close `period_closed`. In each the card is `changed`, the three steps stay carried out and a refused step stays pending. In (a) and (b), once the pending steps are rejected, the next run prepares exactly the steps still needed, as number 2, and approving them closes the month; in (b) the checks of CD-8 then hold. In (c) the next run prepares nothing for that month.
- **CD-11.** `import_statements` takes in both statements under the keys of `reconcile_month`: run again it executes nothing, `reconcile_month` after it ends `executed` with both imports replayed, and it exits 1 for a month the file has no statement of. `seed_close_desk` prepares a named month; writes nothing and exits 0 in each case "The runner" names, `auto` for another association among them, and after every step was approved; prepares again after every step was rejected; and exits 1 for an unknown association.
- **CD-12.** The page, with stubbed answers. The loading, failure, 404 and no-month words; the sentence of each readiness; the conditions in order with their pills, and the detail as text; each account's figures under their heading, its numbers and two tables; every pill of a card and of a step. "Approve and close" sends `approve_proposal` for the pending steps in order and nothing else, stops at a refusal and says the step and the code, says the role's sentence for a 403, and sends the same key for a step on a second press; pressed on a card that the desk's next read gives as `changed`, or as `waiting` with other pending steps, it sends nothing and shows the card as read; it is offered on a `waiting` card only, to an admin and an accountant only. "Reject" sends `reject_proposal` for the pending steps, the last first, with the reason; a manager is offered it and a read-only member is not. A `changed` card has its sentence. A description that holds `<b>` is shown as those characters.
- **CD-13.** The shell. The tab **Close** stands after **Bank**, there are eight tabs, the route draws the page in the shell with that tab marked, and `ROUTES` holds it.
- **CD-14.** `make check` exits 0 from a clean state with its three new lines, and leaves photographs `28` and `29`. Its first run of the browser files runs the files it runs today and no other, and of the existing browser files only the two that hold the tabs are changed. `web/openapi.json` and `web/src/api/schema.d.ts` are the generated ones.
- **CD-15.** The demo. `make check-prod` exits 0 with the four new steps and its new checks, and the entries each of the three loads gains are recorded. On the small world, by the demo's own steps: a database that holds the first 55 gains the month at its next load, shown by a load with `--steps 55` and then a whole one; and a whole load exits 0 where a visitor approved every step, where one approved three and rejected the rest, and where one rejected all, after which the month waits again with new proposals.
- **CD-16.** `make check-years SCALE=small` passes on the branch, in the build's own runs. The founder's session runs the full one before the merge, since `server/world/replay.py` and `close_period.py` change.

## Testing Plan

Each new test carries `protects=`, `fails_when=` and `no_claim=`.

- Server: CD-1 in `server/ledger/tests/`; CD-2 to CD-7, CD-9 and CD-10 in `server/agents/tests/`; CD-8 and CD-11 in `server/world/tests/`; the small-world part of CD-15 in `server/agents/tests/test_close_demo.py`, as `test_report_demo.py` loads the demo.
- The small world has an admin and a manager and no accountant: a test that needs one adds it with `add_staff` of `server/conftest.py`.
- The test of two runs at once holds a thread still blocked after a second, as the board report agent's does (`server/agents/tests/test_report_real_commit.py:96`). The side-by-side piece marks such a test `serial`: whoever merges second marks this one.
- Screens: CD-12 in `CloseDesk.test.tsx`, CD-13 in `Shell.test.tsx`.
- Browser: the desk's own file with its two photographs, and the eighth tab in the two files that hold the tabs.
- At least sixteen deliberate breaks, one at a time, each restored, with the test that caught it; a break no test catches gets a test. Among them: two conditions of the close in the other order; the taken lines left out of the reading of places; a count of places put in the hash; the check of `auto` left out; a call that ended `executed` kept; a month with an open preparation prepared again; `import_statements` under a key of its own; the desk's browser file put under `web/e2e/`; the page going on after a refusal; the page approving a `changed` card; a manager offered the approval.

Estimate: 60 server tests, 18 Vitest tests, 1 browser test and the edits to two.

## Shared files this piece may change

A file a sibling also changes is joined by whoever merges second.

| Path | What for |
|---|---|
| `server/ledger/commands/close_period.py` | `close_conditions`, and the handler reading its four checks from it. Nothing else under `server/ledger/` but the new test file |
| `server/actions/registry.py` | `CONTROL_COMMANDS` gains `log_close_preparation`, and the comment above it, which says "the last three", says four. Nothing else. The founder's folder, allowed here |
| `server/agents/models.py`, `server/agents/migrations/0005_close_desk.py` | the one new table and its migration, which the founder allows. It is numbered after the lender piece's `0004` and depends on `0003_board_report` on the branch. Whoever merges second makes its own migration depend on the other's, and its number is settled then. A migration that is on `main` is never changed: every push to `main` deploys (`docs/hosting/railway.md:203`), and a migration the hosted copy has applied that is later made to depend on one it has not stops `migrate`, by Django's check of a consistent history |
| `server/agents/commands/__init__.py`, `server/homeagent/api.py` | the new command's name; one line for the new router |
| `server/world/replay.py` | the function of `import_statements`. `reconcile_month` issues what it issues today |
| `server/conftest.py` | the one row in `build_company` for the new table ("Fixture"), which the founder allows. The side-by-side tests' piece owns the file while it is built and does not touch `build_company`; it is told, and whoever merges second joins it |
| `server/actions/tests/`, `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py`, `server/agents/tests/test_commands.py` | the new table, command, references and module, where these list them one by one. The first two are in the founder's folders, allowed here for that and nothing else |
| `Makefile` | three lines at the end of `check`, as "`make check` and the demo" gives them. No line it has is changed, and not the target `test`, which is `g1`'s |
| `server/world/demo.py`, `server/world/management/commands/load_demo.py` (its docstring and its `help`, which name what the demo loads), `scripts/check_prod.sh`, `server/world/tests/test_load_demo.py`, `test_demo_year_and_packet.py`, `server/agents/tests/test_lender_demo.py`, `test_report_demo.py` | the four steps, the count of steps, the entries a load gains, and seven more proposals that wait |
| `docs/hosting/railway.md`, and a test of `c1` that loads the demo or reads that file | only if `main` holds `c1` when this piece is merged: the number of steps the file quotes, and a line for the desk |
| `web/src/App.tsx`, `web/src/shell/Shell.tsx`, `web/src/shell/Shell.test.tsx` | one route; one tab; a row in `TAB_LINKS` and in `ROUTES`, and the counts they name |
| `web/e2e/zz-navigation.spec.ts`, `zz-small-window.spec.ts` | the eighth tab: a row in the first's list, 8 for 7 in the second, and the words that say seven. No other existing browser file is changed |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated |
| `web/src/styles.css`, `web/src/styles.test.ts`, `web/src/pills.test.tsx` | rules for the page, with no colour, outside the block for windows under 900px |

New: `server/agents/close.py`, `close_sheet.py`, `close_api.py`, `commands/log_close_preparation.py`, `management/commands/prepare_closes.py` and `seed_close_desk.py`; `server/world/management/commands/import_statements.py`; the two scripts; `web/src/pages/CloseDesk.tsx` and its test; `web/playwright.close.config.ts` and `web/e2e-close/close-desk.spec.ts`; the new test files; `docs/progress/m4-agent-5.md` and `docs/decision-logs/0053-m4-5-1-choices.md`.

An existing test that fails only because it lists, one by one, the registered commands or their packages, the control commands, the fenced tables and their references, the files that may use the system actor, the staff endpoints, the routes or the tabs, may gain the new names and counts, each listed in the progress file. Any other change to an existing test or to a shared path is a reason to stop and report.

Not changed: `server/work/`, `server/agents/api.py`, `web/src/pages/AgentRuns.tsx` and `Work.tsx`; the other agents' modules; `server/ledger/bank.py` and every other command of the ledger; the two oracles, the verify commands and `prove_years`; anything else under `server/actions/` or `server/tenancy/`; `db/`; `scripts/test_db.sh`; `web/playwright.config.ts`; every existing browser file but the two above, `zz-look.spec.ts`, `zz-work.spec.ts`, `zz-vendor-choice.ts` and `zz-vendors.spec.ts` among them; a Compose file; a `Dockerfile`; every spec; `CLAUDE.md`.

## Rules for this piece

1. The agent proposes and no more. No code of this piece lets one of the four commands run as an agent to an end other than `proposed`, and none runs one of them as the system actor.
2. The ledger rules of `CLAUDE.md` bind. A step is carried out by the person who approved it, through the ledger's own command, so every entry records who posted it and how. No test of a ledger rule is weakened, skipped or changed.
3. No model is called, and this piece has no golden file, no eval and no need of an API key. Every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell.
4. One rule, one place. The desk and the runner read the close's conditions from `close_conditions`, a line's rule from `ledger/bank.py`, and a preparation's state from one function of `close_api.py`. What the sheet works out ahead of the commands, the places and the figures after the steps, is held to the commands' own results by CD-2.
5. The endpoint reads. It writes no row and no audit entry and takes no lock.
6. Every query runs inside the company's fence and filters by nothing of its own to keep companies apart.
7. The look rules bind the page: a tab in the shell, pills by the look spec's table, no new colour, and nothing set as HTML.
8. The existing browser files meet the world they meet today. The desk's month gets its books only after they have run.
9. Made-up data only, addresses at `example.com` only, and nothing copied from another product.
10. Choices this spec leaves open go in `docs/decision-logs/0053-m4-5-1-choices.md`. Progress goes in `docs/progress/m4-agent-5.md`: the edits to existing tests, the entries each load gains, the deliberate breaks, what was looked at in the two photographs, the time of one read of the desk's endpoint for `assoc-003` at full scale, what was not verified, and the text proposed for `CLAUDE.md`: close rules, the rows of `make check` and of `make check-prod` (the proposals that wait), hosting rule 4's list of steps, and the changed sentence of look rule 10. The build does not change `CLAUDE.md`.

## Known limits accepted for this piece

- A close can stop part of the way, since each approval is a transaction of its own. The steps before the refusal stay carried out, and are right by themselves. The desk then shows the steps that are left: on a `waiting` card with its button where they are still what the runner would prepare, and on a `changed` card to reject where they are not.
- The seven proposals of one close are seven items of "Proposals to decide" on the Work page, each leading to the audit log, until a later piece groups them and points them at the desk. The work items for reconciling and closing lead where they lead today.
- The agent's runs are not on the Agents page: the name work rule 3 asks for in `RUN_KINDS` waits for `c1`.
- "Out of date" is held by the page alone: it reads `state` when the desk is opened and once more on the press. After that read, and for an approval sent another way, only the commands' own checks hold.
- A manager cannot approve a close: the ledger's commands do not allow the role, and changing that is the founder's to decide.
- Nothing on a screen runs the runner, and nothing runs it on a schedule.
- A month with a line that matches no rule waits for a person, and no screen places such a line until the second piece.
- A statement that was reconciled and has since gone stale is `not_tied`. `manage.py reconcile_month` reconciles it again, and the next run prepares the rest. Nobody runs that command on the hosted copy, so there such a month has no way out.
- The level of `close_period`, `match_bank_statement` and `reconcile_bank_account` may be set to `auto`, and this agent refuses to run then. Making `close_period` a command an agent may only propose would be the stronger guard; it is a change to the ledger and is not made here.
- Each read of the desk runs the close's conditions, the five checks of `ledger/checks.py` over the whole ledger among them, and reads each statement line by line, as the matching does: about three reads a line. The build measures one read and records it; nothing holds it to a time.
- An entry that leaves the bank's figures as they were still makes a prepared close out of date, through `entries`, and the page does not say which entry.
- No browser test opens the desk at 390 by 844 or under print media: its own file runs after the files that do that.

## Rollback Plan

Reverting the merge commit removes the agent, its page and its commands, and `close_period` checks in its handler again. The table and its rows stay until a migration removes them. A step that was approved stays carried out, and a month that was closed stays closed.

## Effort Estimate

Two to three days: the sheet, the runner and their tests about a third, the page and its tests a third, and the demo, the scripts and the gates the rest.

## Out of Scope

A bank line the rules cannot place, and everything else of the second piece; a model, a golden file and an eval; the level `auto` for this agent; a button or a schedule that runs the runner; closing a fiscal year, opening the next year's months and adopting a budget from the desk; taking in a real bank's file; a desk for the whole company; the work items and the Agents page; reopening a month.

## Related

`docs/decision-logs/0050`; `docs/specs/m1-4-replay-close.md`, `m1-5-world-bank.md` and `m1-7-bank-reconciliation.md`, whose "Out of Scope" names this agent; `docs/specs/m4-4-board-report-agent.md`; `docs/specs/h2-demo-year-and-packet.md`; `docs/specs/d1-look-of-the-screens.md`; `docs/specs/m2-2-work-in-view.md` and `docs/specs/c1-agents-in-view-and-small-repairs.md`.
