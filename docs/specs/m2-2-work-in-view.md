# M2 piece 2: the work in view

Three screens that show work: a board of every association, a staff member's own work, and an agent's runs. They read what the product already holds. They write nothing.

Shared conventions: `docs/specs/m1-ledger.md` and `docs/specs/m0-foundations.md`. Branch: `m2-2-work-in-view`, cut from the commit of `main` that holds this spec, after design piece 1 (`docs/specs/d1-look-of-the-screens.md`) is merged: the three pages are drawn in its shell and with its stylesheet. It needs nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own. Do not change them, and never run a Compose command against another project.

## Context

The product has agents, an action layer and an audit log, and no page that shows any of it as work: what waits for a person, where, and what an agent did. On 2026-11-27 the founder added seventeen items to the plan (`docs/decision-logs/0040`) and asked for the first three to be specified next:

1. a board of every association, one square each;
2. a staff member's own work, by kind, with the items under each;
3. a page that shows an agent's run.

The plan puts 1 and 2 in M2 and 3 in M4. They are one piece because they read the same things.

The three are honest about what the product is today. Agents here do not work in the background: an agent's work happens inside the command that asks for it, and ends with a proposal or with a reason a person is needed. So no square says "in progress", and a run is shown when it is over.

## Current State

Read on `main` at `e837b8b`, by the founder's session through a map of the code and then by a cold review against the files. Where the code differs, the code wins and the builder reports the difference.

- **No status is stored**, but a proposal's. A bill's, an email's and a reconciliation's are worked out when they are read:
  - a bill, by `_BILL_STATUS_SQL` and again inline in `_bill_out` (`server/ledger/api.py:357-363`, `:435-440`): `open` with no approval and no payment, `approved` with an approval only, `paid` with a payment;
  - whether a reconciliation is current, inline in `reconciliation_body` (`server/ledger/api.py:690-696`), and a second time in `server/ledger/checks.py:937-950`;
  - an email, by `_status`, `_codings_of_status` and an inline filter for `new` (`server/agents/api.py:105-135`): `new`, `proposed`, `needs_person`, `approved` or `rejected`.
- **Months.** `Period` (`server/ledger/models.py`), `status` `open` or `closed`. An association has books when it has a `Period`. `GET /api/associations/{id}/periods` lists them and answers 404 when there are none.
- **Closing.** `close_period` (`server/ledger/commands/close_period.py`) refuses with `earlier_period_open`, `prior_year_open`, `not_tied` and `not_reconciled`, among others, and closes a month of an association that has no bank account.
- **Bank.** `BankAccount`, `BankStatement` (one per account and month), `BankReconciliation`; the latest reconciliation of a statement counts. An account is opened on the ledger's first day. `GET /api/bank-accounts/{id}/reconciliation?period=YYYY-MM`.
- **Bills.** `VendorBill`, `VendorBillApproval`, `VendorPayment`. `GET /api/associations/{id}/bills?status=`.
- **Proposals.** `Proposal` (`server/actions/models.py`): `association` (may be null), `command_name`, `payload`, `proposed_by_agent`, `status` `pending`, `approved` or `rejected`, `decided_by_staff`, `decided_at`. Only an agent proposes.
- **Invoice emails.** `InboundEmail` has no association. `InvoiceCoding`, one per coded email, has `outcome` `proposed` or `needs_person`, `disposition`, `proposal`, `reason`, `model`, `prompt_version` and `created_at`. `_proposal_out` (`server/agents/api.py`) gives the fields of a coding's proposal that the inbox shows. The agent's request, its reply and its steps are not stored.
- **Keys.** The coding is logged by `log_invoice_coding` under the idempotency key `invoice-agent:log:<email id>` (`server/agents/invoice.py:484`). The agent's own call of `record_vendor_invoice`, which becomes the proposal, has the key `invoice-agent:<email id>` (`:531`). The audit entry of the logging carries no proposal id.
- **No run is stored.** There is an `agent` table and no table of runs.
- **Audit.** `AuditEntry` (`server/audit/models.py`): `occurred_at`, `association_id`, `actor_type`, `actor_id`, `command_name`, `outcome`, `proposal_id`, `idempotency_key`. `GET /api/audit` gives `actor_label`, whose working-out is inline in `server/audit/api.py:173-175`.
- **Packets.** `BoardPacket` (`server/packets/models.py`), for an association and a closed month.
- **Staff.** `StaffUser.role` is `admin`, `manager`, `accountant` or `read_only`. `StaffAssignment` (`server/tenancy/models.py`) links a staff member to an association, limits nothing, and is read by no endpoint. The made-up world gives each association to one of six managers and none to the admin; `assoc-001` is `manager1@example.com`'s. The tests' fixture assigns its admin both of its associations.
- **A read endpoint.** One router per app in `server/<app>/api.py`, mounted in `server/homeagent/api.py`. `StaffSessionAuth` sets the company, and row-level security keeps every query to it, so a query never filters by company. An id of another company in a path answers 404. `server/ledger/tests/test_bills_api.py` is the pattern for tests.
- **The screens.** After design piece 1: a shell with `header.app-header`, `nav` named **Main** with three links, each with an icon drawn in the code, tests of its own that list those links, and `web/e2e/zz-look.spec.ts`, which photographs fourteen screens. The pages word an amount with `formatCents` (`web/src/money.ts`), a bill's and an email's state with `STATUS_TEXT`, and a reconciliation's with the words of `web/src/pages/Bank.tsx:44-50`. No page reconciles a bank account or closes a month: those are done by commands, not from a screen.
- **The world after `make check`, before a file named `zz-…` runs.** `assoc-001` alone has books, closed through 2025-02, with three packets for February. It has one open bill, the one recorded from the inbox, and 24 approved bills that are not paid. It has no pending proposal and no statement of an open month. The inbox holds three emails, each coded once: one whose proposal `manager1@example.com` approved in the browser test, and two that need a person.
- **The demo after `load_demo`.** `assoc-001` has 27 items: one bill to approve, which is one the replay recorded, 24 bills to pay, the inbox's proposal, which still waits, and a packet to make for February.

## Proposed Change

### What waits for a person

A **work item** is one thing that waits for a person. There are seven kinds, each worked out from rows that exist.

| Kind | An item is | Its association | Its date |
|---|---|---|---|
| `proposal` | a proposal whose status is `pending` | the proposal's, or none | the day it was proposed |
| `invoice_email` | an invoice email whose status is `new` or `needs_person` | none | the day it was received |
| `bill_to_approve` | a vendor bill whose status is `open` | the bill's | its invoice date |
| `bill_to_pay` | a vendor bill whose status is `approved` | the bill's | its invoice date |
| `bank_to_reconcile` | a bank statement of an open month with no reconciliation, or whose latest one is not current | the account's | the month's first day |
| `month_to_close` | an association's earliest open month, when the association has at least one bank account and each of them has a statement for that month whose latest reconciliation is current | the month's | the month's first day |
| `packet_to_make` | an association's latest closed month, when no packet exists for it | the month's | the month's first day |

- An email whose coding has a pending proposal is the item of that proposal and not an item of its own. An email whose proposal was approved or rejected is no item.
- A month with no statement gives no item. An association with no bank account has no `month_to_close`.
- `month_to_close` says a month looks ready. `close_period` still decides, and may refuse for a reason this table does not look at.
- An item is not stored and has no state of its own. It is there while its rows say so.

**One rule, one place.** The three statuses that are worked out today are each lifted into a function of the app that owns them, which the existing endpoint then calls, with its tests unchanged: a bill's status and whether a reconciliation is current in `server/ledger/`, an email's status in `server/agents/`. Where the board needs a count over many rows, the same rule may be written beside that function as a query, and a test holds the two to the same answer for rows in every state.

Each item carries names and values, and no sentence. The page words them, with the functions and words the pages already have:

| Kind | `title` | Other fields | Target |
|---|---|---|---|
| `proposal` | the command's name | `agent`, the agent's name | `invoices` when the proposal is an invoice coding's, otherwise `audit` |
| `invoice_email` | the email's subject, or null | `reason`, the coding's reason, or null for an email not coded yet | `invoices` |
| `bill_to_approve`, `bill_to_pay` | the vendor's name | `invoice_number`, `amount_cents` | `bills`, with `status` `open` or `approved` |
| `bank_to_reconcile` | the bank account's name | `period`; `reconciliation`, `none` or `stale` | `bank`, with `period` and `bank_account_id` |
| `month_to_close` | null | `period` | `trial-balance`, with `period` |
| `packet_to_make` | null | `period` | `board-packets` |

A target is `{"page", "association_id", "period", "bank_account_id", "status"}`, with null for what it has not. A `period` is written `YYYY-MM`, in an item and in a target. The screens turn a target into one of six addresses, which the pages read today:

| `page` | Address |
|---|---|
| `invoices` | `/invoices` |
| `audit` | `/audit` |
| `bills` | `/associations/<association_id>/bills?status=<status>` |
| `bank` | `/associations/<association_id>/bank?account=<bank_account_id>&period=<period>` |
| `trial-balance` | `/associations/<association_id>/trial-balance?period=<period>` |
| `board-packets` | `/associations/<association_id>/board-packets` |

### Whose work

An association is **mine** for a staff member when a `StaffAssignment` links the two. A scope is `mine` or `all`:

- `mine` holds the items of my associations and the items of no association.
- `all` holds every item of the company.
- When no scope is asked for, it is `mine` for a staff member with at least one association and `all` for one with none. The answer says which was used.

Every role may read the three screens, `read_only` too.

### Two endpoints for work, in `server/work/api.py`

A new app, `work`, with no model and no migration, mounted at `/api/work`.

**`GET /api/work/board?scope=`** answers every association of the scope, in order of name and then id, not paged:

```
{"scope": "all",
 "items": [{"association_id": "...", "name": "...", "mine": true,
            "state": "waiting", "waiting": 3,
            "kinds": {"bill_to_approve": 2, "packet_to_make": 1},
            "closed_through": "2025-02"}],
 "unplaced": 2}
```

- `state` is `waiting` for an association with at least one item; otherwise `no_books` for one with no month; otherwise `clear`.
- `waiting` is the number of its items, and `kinds` holds each kind that has any.
- `closed_through` is its latest closed month, or null.
- `unplaced` is the number of items of no association.

**`GET /api/work/queue?scope=&association_id=`** answers the seven kinds in the order of the table, each with its count and its first 20 items, oldest date first and then by id:

```
{"scope": "mine", "association": null,
 "kinds": [{"kind": "bill_to_pay", "count": 24, "items": [
     {"association": {"id": "...", "name": "..."}, "date": "2025-02-03",
      "title": "...", "agent": null, "reason": null,
      "invoice_number": "...", "amount_cents": 148200,
      "period": null, "reconciliation": null,
      "target": {"page": "bills", "association_id": "...", "period": null,
                 "bank_account_id": null, "status": "approved"}}]}]}
```

- A kind with nothing has `count` 0 and no items.
- With `association_id`, the scope is not looked at: the answer holds that association's items alone, leaves out items of no association, gives `association` as its id and name, and gives `scope` as `all`. An id that is not an association of the company answers 404.
- An unknown `scope` answers 422.
- There is no endpoint for the items after the twentieth of a kind. The page says how many more there are; the target's page, or the board's squares, show the rest.

**Cost.** The number of times the board and the queue ask the database does not grow with the number of associations that have no books. It may grow with the number of statements of open months, since whether a reconciliation is current is worked out for each of those and for no other statement.

### Two endpoints for runs, in `server/agents/api.py`

A **run** is one piece of work one agent did on one thing. Nothing new is stored: a run is read from what the agent's own tables hold. This piece knows one kind of run, `invoice_coding`: one `InvoiceCoding`. Its id is `invoice-coding:<the coding's id>`. A list `RUN_KINDS` in the code names the kinds, so that the next agent's runs are one entry more.

**`GET /api/agent-runs?cursor=&limit=`** lists runs newest first, paged like the invoice emails:

```
{"items": [{"id": "invoice-coding:...", "kind": "invoice_coding",
            "agent": {"id": "...", "name": "..."},
            "subject": "...", "outcome": "proposed",
            "started_at": "..."}], "next_cursor": null}
```

`outcome` is the email's status as its function works it out, which for a coded email is `proposed`, `needs_person`, `approved` or `rejected`. `subject` is the email's subject, or null. `started_at` is the coding's `created_at`.

**`GET /api/agent-runs/{id}`** answers one run, or 404 for an id of another shape, of another company or of nothing:

```
{"id": "...", "kind": "invoice_coding", "agent": {...}, "outcome": "approved",
 "trigger": {"kind": "invoice_email", "from_address": "...", "subject": "...", "received_date": "2025-03-10"},
 "model": "...", "prompt_version": "...", "started_at": "...",
 "steps": [{"task": "find_association", "result": "...", "state": "done"}],
 "trail": [{"occurred_at": "...", "actor_label": "...", "command_name": "...", "outcome": "..."}]}
```

The steps of an `invoice_coding`, in this order. A `state` is `done`, `waiting` or `flagged`. A `task` is a name the page words.

| When | `task` | `result` | `state` |
|---|---|---|---|
| always | `read_email` | the email's subject, or null | `done` |
| the coding has a proposal | `find_association` | the association's name | `done` |
| the coding has a proposal | `find_vendor` | the vendor's name | `done` |
| the coding has a proposal | `choose_account` | the account's code, its name and its fund's name, as three values | `done` |
| the coding has a proposal | `read_invoice` | the invoice's number, its date and its amount in cents, as three values | `done` |
| the proposal is pending | `propose_bill` | null | `waiting` |
| the proposal is approved | `propose_bill` | the email of the staff member who decided, and the day, as two values | `done` |
| the proposal is rejected | `propose_bill` | the email of the staff member who decided, and the day, as two values | `flagged` |
| the coding needs a person | `code_invoice` | the coding's reason | `flagged` |

A step's `result` is null, a string, or a list of strings and whole numbers whose order is fixed for its task, and the page words it by the task. The four results that come with a proposal are taken from `_proposal_out`. The steps say what the record shows was established. They are not a log of what the model did, which is not stored, and the page says so.

The trail is every audit entry whose `idempotency_key` is `invoice-agent:log:<email id>` or `invoice-agent:<email id>`, or whose `proposal_id` is the coding's proposal, oldest first by `occurred_at` and then by id, each once, with the label the audit page gives its actor. That label's working-out is lifted into a function of `server/audit/` that both call. The trail of every run the runner made holds at least the entry that logged the coding. The tests' fixture logs its one coding under a random key, so that run's trail holds no such entry; tests of the trail make their runs with the runner and the stand-in.

### Three pages

All are drawn in the shell of design piece 1, with its stylesheet's named values and no colour written outside its first block.

**`/today`, heading "Today"** (`web/src/pages/Today.tsx`).
- Two links, **Mine** to `/today?scope=mine` and **All** to `/today?scope=all`, with `aria-current="page"` on the one the answer names. With no scope in the address the page asks for none.
- When `unplaced` is not zero, a line "1 item belongs to no association" or "N items belong to no association", linking to `/work`.
- A line of three counts: "N waiting", "N with nothing waiting", "N with no books yet".
- The board: one square for each association, each a link to `/work?association_id=<id>`. A square shows the association's name; then "No books yet", "Nothing waiting", or "N waiting"; then "Closed through YYYY-MM" when there is one. A square that waits is on `--amber-tint`, one with nothing waiting on `--green-tint`, one with no books on `--line-soft`. Under **All**, a square of an association that is mine has a rule of `--primary` around it and the words "Yours" for a screen reader.

**`/work`, heading "Work"** (`web/src/pages/Work.tsx`).
- With no `association_id` in the address: the two links **Mine** and **All**, to `/work?scope=mine` and `/work?scope=all`, marked as on the board.
- With `association_id`: no scope links; the association's name from the answer as a second heading, and a link "All work" to `/work`.
- One card for each kind that has items, in the table's order, headed by the kind's name and its count: "Proposals to decide", "Invoice emails for a person", "Bills to approve", "Bills to pay", "Bank accounts to reconcile", "Months ready to close", "Packets to make".
- Each item is a row of four: what it is, its detail, its date, and a link to its target.
  - What it is: the `title`; for an email with none, "(no subject)"; for a month or a packet, the `period`.
  - Its detail: for a proposal, "Proposed by" and the agent; for an email, the reason, or "Not coded yet"; for a bill, the invoice number and the amount as `formatCents` gives it; for a bank account, the month and "Not reconciled" or "Needs reconciling again", the words of the Bank page, used from one place; for a month, "Every bank account is reconciled"; for a packet, "Closed, with no packet".
  - The link is named by the association, or "Invoice inbox" or "Audit log" for an item of none.
- When a kind has more than 20, a last row "and N more".
- With no item at all: "Nothing waits."

**`/agents`, heading "Agents"**, and **`/agents/:runId`** (`web/src/pages/AgentRuns.tsx`).
- The list: a table with the headings Agent, Subject, Outcome and When, newest first, each row a link to the run, the subject "(no subject)" when there is none, the outcome in the words and the pill the invoice inbox gives that status, and **Load more**. With no run: "No agent has run yet."
- A run: a heading with the agent's name; a tinted box "An invoice came by email", with "From", the address, the day it was received and the subject; the outcome as a pill; a table with the headings Task and Result; the line "Worked out from what the agent recorded."; and under the heading "Trail" a table with the headings When, Who, Command and Outcome.
- The tasks' words: "Read the email", "Find the association", "Find the vendor", "Choose the account", "Read the invoice", "Propose the bill", "Code the invoice". The results' words: a subject, or "(no subject)"; a name; the account as the inbox shows one; the invoice's number, date and amount as the inbox shows them; "Waiting for a person"; "Approved by" or "Rejected by", the email and the day; the reason.
- A row has a tick when `done`, a clock when `waiting` and a warning sign when `flagged`, drawn by the stylesheet or as SVG in the code, with "Done", "Waiting" or "Needs a person" in words for a screen reader. Its result is on `--green-tint`, `--primary-tint` or `--amber-tint`.

**The shell.** `nav` named **Main** gains three links and holds six, in this order: **Today** (`/today`), **Work** (`/work`), **Associations**, **Invoice inbox**, **Agents** (`/agents`), **Audit log**. Each new link has an icon drawn in SVG in the code, as the three have. **Today**, **Work** and **Agents** have `aria-current="page"` on their own address and, for **Agents**, under it. Below 900px the six links scroll sideways in the bar's own row and the page does not. Where a person lands after sign-in does not change.

Nothing the server sends is set as HTML.

### What the founder should see

After `make check`, at `/today` with **All**: 50 squares, 49 of them "No books yet", and Taylor Homeowners Association with "25 waiting" and "Closed through 2025-02"; above them "2 items belong to no association". At its work: "Bills to approve" with 1 and "Bills to pay" with 24, the first twenty and "and 4 more". At `/agents`: three runs, one Approved and two that need a person; in the Approved one, "Propose the bill" with "Approved by manager1@example.com", and a trail of four entries, oldest first: the proposal, the logging, the bill's recording and the approval.

## Acceptance Criteria

- **W-1.** Each of the seven kinds holds exactly the items its row defines, with the association and the date its row gives: a test for each kind, with a row that is an item and rows that are not (a paid bill, a closed month's statement, a month with one bank account not reconciled, an association with no bank account, a closed month with a packet, an approved and a rejected proposal, a proposed email, an email whose proposal was approved).
- **W-2.** An email with a pending proposal is counted once, as `proposal`.
- **W-3.** `GET /api/work/board` gives every association of the scope once, in order, with `state`, `waiting`, `kinds`, `closed_through` and `mine` as defined, and `unplaced`. An association with no month and a pending proposal is `waiting`.
- **W-4.** `GET /api/work/queue` gives the seven kinds in order, each with its exact count and at most 20 items, oldest first, with the fields and the target of the table; with `association_id`, that association's alone, its name, and no item of no association, whatever the scope; 404 for an id that is not an association of the company; 422 for an unknown scope.
- **W-5.** The scope: `mine` holds my associations' items and those of none; the default is `mine` with an assignment and `all` without; the answer names it.
- **W-6.** Both endpoints for runs answer as specified: the list newest first and paged; a run's steps for a pending, an approved and a rejected proposal and for a coding that needs a person; the trail in order, with the logging's entry in every run the runner made; 404 for another company's run and for an id of another shape.
- **W-7.** Every one of the four endpoints answers 401 with no session, answers every role, shows nothing of another company, and changes nothing: no row and no audit entry is written.
- **W-8.** The board and the queue ask the database the same number of times with 3 associations without books as with 30.
- **W-9.** One rule, one place: the existing endpoints call the three lifted functions and their tests pass unchanged. For bills, emails and reconciliations, a test builds rows in every state and finds the work items' answer equal to the existing endpoint's status for the same rows.
- **W-10.** The three pages show what the endpoints give, in the words this spec gives: the scope's links and their addresses, the squares, the three counts, the line of unplaced items in the singular and the plural, the kinds' cards and each kind's row, "and N more", "Nothing waits.", the runs' table, a run's steps with their states in words, and the trail.
- **W-11.** `nav` named **Main** holds the six links in order, each with an icon, with the right one marked on each route. The tests of design piece 1 that list the links of **Main**, or check them in a small window, are changed to the six, and nothing else in them.
- **W-12.** The pages write no colour outside the stylesheet's first block, name no other origin, and add no dependency, font, image or icon file. At 390 by 844 the three pages have a document no wider than the window.
- **W-13.** `web/e2e/zz-work.spec.ts`, which issues no command, opens the pages in the world as `make check` leaves it before that file: what "What the founder should see" says. `web/e2e/zz-look.spec.ts` photographs four screens more: the board, the work of `assoc-001`, the agents' list and the Approved run.
- **W-14.** `make check` exits 0 from a clean state, and `make check-prod` exits 0 from the same commit.

## Testing Plan

- Server, in `server/work/tests/` and `server/agents/tests/`: each kind against the fixture's company and rows added through commands; the board and the queue; scope; another company (`TwoCompanies`); roles; 401; the count of queries; that nothing changes; the runs; the agreement of W-9.
- Screens: Vitest for the three pages with stubbed answers, and for the shell's six links; Playwright as W-13.
- Deliberate breaks, at least fifteen, one at a time, each caught and put back: among them an approved bill counted as to approve, a closed month's statement counted, a month called ready with one account unreconciled, a month called ready with no bank account, an email counted twice, `mine` showing another manager's association, `association_id` narrowed by the scope, the board skipping associations without books, a run of another company answered, a rejected proposal shown as done, the logging's entry missing from the trail, and the trail out of order.

## Shared files this piece may change

| Path | What may change |
|---|---|
| `server/work/` | new: `api.py`, the functions that work the items out, tests. No model, no migration |
| `server/agents/api.py` | two endpoints and their schemas, added; an email's status lifted into one function |
| `server/ledger/api.py`, and a module of `server/ledger/` beside it | a bill's status and whether a reconciliation is current, each lifted into one function that the endpoint calls |
| `server/audit/api.py` | the actor's label lifted into one function |
| `server/homeagent/api.py`, `server/homeagent/settings.py` | the new router mounted; the new app listed |
| `web/src/App.tsx` and the file that holds the shell's links, wherever design piece 1 put it | three imports and four `<Route>`s, added after the others; three links and their icons |
| `web/src/pages/Today.tsx`, `Work.tsx`, `AgentRuns.tsx` and their tests | new |
| `web/src/pages/Bank.tsx` | the two words for a reconciliation's state moved to where both pages take them from, unchanged |
| `web/src/pages/InvoiceInbox.tsx` | `STATUS_TEXT`, the status's pill class and the line that shows an account exported, unchanged |
| `web/src/styles.css` | rules for the three pages, added, and the shell's rule for its links below 900px |
| `web/openapi.json`, `web/src/api/schema.d.ts` | regenerated by `make types` |
| design piece 1's tests of the shell's links, and `web/e2e/zz-look.spec.ts` | the six links; four photographs more |
| `web/e2e/zz-work.spec.ts` | new |
| `docs/progress/m2-2-work.md`, `docs/decision-logs/0041-m2-2-choices.md` | new |

Nothing else. No migration, nothing under `server/actions/`, `server/tenancy/` or `db/`, no command, no Compose file, no hosted-demo file. `CLAUDE.md` is not the agent's to change: the text proposed for it goes in the progress file.

## Rules for this piece, on top of the parent's

1. The piece reads. It adds no table, no column, no command, no audit entry and no write of any kind.
2. One rule, one place, as the section of that name says. `server/ledger/checks.py` is an independent check and is left as it is.
3. Every query runs inside the company's fence and filters by nothing of its own to keep companies apart.
4. An existing test is changed only where W-11 and W-13 say: design piece 1's tests of the links of **Main**, and `zz-look.spec.ts`. Any other change to an existing test is a reason to stop and report.
5. Nothing the server sends is set as HTML.
6. A run's steps say only what the record shows. Nothing is made up about what a model did.

## Known limits accepted for this piece

- No square is "in progress": nothing in the product works in the background.
- A run is shown when it is over, and its steps are worked out from the record, not logged as they happened.
- Only the invoice agent's runs are known. The lender agent's are one entry in `RUN_KINDS`, added when its piece and this one are both on `main`.
- An invoice email belongs to no association until its coding is a proposal, so emails that need a person are in nobody's association and in everybody's work.
- Two kinds cannot be worked from a screen: no page reconciles a bank account or closes a month. Their links lead to the page that shows the month.
- `month_to_close` looks only at the bank accounts. `close_period` may still refuse.
- `packet_to_make` looks only at the latest closed month.
- A kind shows its first twenty items. The rest are on the target's page or behind the board's squares.
- In the demo few associations have books, so the board is mostly grey.
- The board is not paged. A firm has hundreds of associations at most.
- Work is not assigned to a person. "Mine" means the associations a person is assigned.

## Rollback Plan

Reverting the merge removes three pages, four endpoints and one app with no table. No data is involved.

## Out of Scope

Assigning work to a person, due dates, counts in the side navigation, notices, a watch that runs by itself, a page for one proposal, reconciling or closing from a screen, runs of agents that do not exist yet, changing where a person lands after sign-in, and what the demo loads.

## Related

`docs/decision-logs/0040`, `docs/research/2026-11-27-competitor-pictures.md`, `docs/specs/d1-look-of-the-screens.md`, `docs/specs/m4-1-invoice-agent.md`, `docs/specs/m1-7-bank-reconciliation.md`, `docs/specs/m3-2-board-packet.md`.
