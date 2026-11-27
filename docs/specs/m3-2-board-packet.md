# M3 piece 2: the board packet, version 1

Parent: `docs/specs/m1-ledger.md`, for the conventions all pieces share, including its "Fourth slice". Branch: `m3-2-board-packet`, cut from the commit of `main` that holds this spec, the parent's "Fourth slice" and `docs/decision-logs/0029`. Depends on M1 child 8 merged, which it is. It does not depend on `m1-9-year-end` or on `m2-1-governing-documents`, which are built at the same time, and uses nothing from either.

The founder's session makes the worktree and its `.env`, with a Compose project name and three ports of its own. Do not change them, and never run a Compose command against another project: `make check` wipes the database of the project it runs in.

## Context

Once a month a manager puts together what the board reads before its meeting: where the money stands, how the month went against the budget, whether the bank agrees, who is behind, what is owed and what was paid. Today each of those is on a page of its own, live, with nothing that says "this is what the board was given for February".

This piece makes that a thing of its own. A staff member makes a board packet for a closed month, with a note of their own on top. The packet is saved as it was made, so it reads the same next year, and it prints. The plan's demo month has the line "the board packet is generated"; this is that line, without a model. The plan's agent 4 will later make the same packet through the same command and draft the note.

It adds one table, one command, two read endpoints, two pages and a print style. It posts nothing and changes nothing in the books.

## Current State

Verified 2026-11-26 on the code of `main` at `f31ed3b`, to be re-read before starting:

- `server/ledger/statements.py` has four functions, `balance_sheet`, `income_statement`, `receivables_aging` and `payables_aging`. Each takes an association and the first day of a month, runs one SQL statement, and returns the statement's body as a plain dictionary, or `None` when there is no period for that month. The endpoints of `server/ledger/statements_api.py` return those bodies after one check: a figure above `MAX_SAFE_CENTS` in absolute value answers 500 `figure too large`.
- `GET /api/bank-accounts/{bank_account_id}/reconciliation?period=` (`server/ledger/api.py:735`) answers, for one bank account and month, the statement's opening and closing balance, the books' balance, the deposits in transit and the outstanding payments, each with its items and a total, the difference, and who reconciled it and when. `figures` (`server/ledger/bank.py:344`) works the books' side out.
- A month closes only when every bank account opened by its last day has a reconciled statement for it (ledger rule 9, `server/ledger/commands/close_period.py:170`), and a statement is reconciled only with a difference of zero. `open_bank_account` refuses once the ledger's first month is closed. A closed month never reopens and nothing posts into it. So for a closed month every bank account of the association has a statement, a reconciliation and a difference of zero.
- The reconciliation endpoint's view gathers a `ReconciliationView` and hands it to `build_reconciliation` (`server/ledger/api.py:662`), which builds the body and raises `FigureTooLarge` when a whole number anywhere in it is above `MAX_SAFE_CENTS`, as `largest_magnitude` (`:718`) finds. `server/ledger/tests/test_bank_api.py` calls `build_reconciliation` directly, requires it to raise, and patches `figures` as a name of `ledger.api`. A statement may be reconciled again, also for a closed month: `reconcile_bank_account` does not look at the month's state, and the endpoint shows the latest reconciliation. A vendor's name can be changed with `update_vendor`.
- The cash account of each fund is named by `CASH_ROLES` (`server/ledger/cash.py:17`): `operating_cash` and `reserve_cash`. An association can have cash and no bank account, and its months then close without a reconciliation.
- Every payload string is stripped of surrounding white space (`str_strip_whitespace`, `server/actions/registry.py:194`), and `server/actions/tests/test_payloads.py:41` requires it of every registered payload.
- A page gets its idempotency key from `keyFor` (`web/src/idempotency.ts:70`), which gives the same key again while the user, the command, the row and the payload are the same, or from `randomKey` in the same file, which gives a new one. The query client keeps what it has read and shows it again while it reads afresh (`web/src/api/client.ts:8`).
- A vendor payment has a `paid_date`, an amount, a method (`check` or `ach`), a check number or a reference, the cash account it left and the bill it paid (`server/ledger/models.py`, `VendorPayment`).
- A budget can be adopted at any time, also after a month it covers is closed (`docs/specs/m1-8-budgets-statements.md`, "The command").
- The statements page (`web/src/pages/Statements.tsx`) holds the four tables. The associations page shows `Trial balance · Bills · Bank · Statements` in the "Ledger" cell of each row (the column's heading is at `web/src/pages/Associations.tsx:64` and the links at lines 75 to 103). Four places assert that cell or its links: `web/src/pages/Associations.test.tsx`, `web/src/pages/Bank.test.tsx:520`, `web/src/pages/Statements.test.tsx:1073` and `web/e2e/statements.spec.ts:125`. Every signed-in page sits under `header.app-header` (`web/src/App.tsx:55`), and a page's own links are in `p.page-links`, which on the statements page holds one link, "Associations". A time is shown as its UTC day (`web/src/pages/Bank.tsx:55`). `GET /api/me` gives the staff member's company name.
- No style of the product is written for print: `web/src/styles.css` has no `@media print`.
- `make check` leaves January and February 2025 of `assoc-001` closed with the 2025 budget adopted, and the browser tests run one file at a time in name order.

## Decisions made by the founder on 2026-11-26

| Decision | Choice |
|---|---|
| When a packet is made | For a closed month, and it is saved. The board always sees the same figures. A newer version can be made, and old ones stay. |
| A note | A staff member can add a written note, shown at the top. |
| How it is built | In its own worktree, at the same time as year end and the governing documents. |

Design decisions that follow. The reasons are in `docs/decision-logs/0029`:

| Area | Decision |
|---|---|
| What is saved | The figures themselves, as one JSON value, and not a pointer to the month. A budget adopted later, or a later change to how a statement is worked out, does not change a packet that was already given to a board. |
| Versions | Making a packet again for the same month adds version 2. Nothing is ever replaced or deleted. |
| What is in it | The four statements of the month as the statements page shows them, but that the page shows the owners in credit as one line, while the saved figures hold each of them; each bank account's reconciliation, the payments made to vendors in the month, a short summary on top, and the note. Nothing about violations, work orders or requests: those modules do not exist yet. |
| Who makes one | An admin, an accountant or a manager. An agent may make one at the level `auto`: it moves no money and changes nothing in the books, and it is the job of the plan's agent 4. |
| Who reads one | Every staff role. Board members get a login later. |
| The note | Plain text. It is shown as text, never as HTML. |
| How it is read | On screen and printed from the browser. No PDF file and no email. |
| The cover | The association's name on the cover is the one saved in the content, where every statement carries it. The management company's name and the maker's email are read when the packet is opened, not saved with it. Nothing can rename either today. |
| What a later version may show differently | Amounts never, but for the budget. Beside the budget, two things that are not amounts: who reconciled a bank account and when, since a statement may be reconciled again, and a vendor's name and with it the order of the vendors' rows, since a name can be changed. |
| Proof at full scale | `assoc-001`, February 2025, made in the browser test from the page, with figures copied from this spec, which were worked out from the world's files. |

## Proposed Change

One table, one command, two read endpoints, two pages and a print style.

### Table

A new app, `server/packets/`, with `server/packets/migrations/0001_initial.py`. Same base columns, fence with `FORCE`, `UNIQUE (company_id, id)` and two-column same-company constraints as the ledger's tables. Append-only like `ledger_budget`: the app role has `SELECT, INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role. The triggers call `ledger_append_only()`, as those of `server/ledger/migrations/0006_budget.py` do, so the refusal contains "board_packet is append-only": an existing test truncates `ledger_period` with `CASCADE`, which now reaches this table, and expects a refusal that contains "is append-only" (`server/ledger/tests/test_database_rules.py:352`). Every reference is `PROTECT`.

**`board_packet`**: a packet made for one association and month.

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | same-company reference to `association` |
| `period_id` | uuid | `(company_id, association_id, period_id)` references `ledger_period` |
| `version` | integer | from 1 |
| `note` | text, null | 1 to 5,000 characters when given |
| `content_version` | integer | 1, and the database refuses another value. It says which shape `content` has, so that a later shape can be told from this one |
| `content` | jsonb | the value described under "The content"; a JSON object |
| `made_by_type`, `made_by_id` | text, uuid | as `adopted_by` on `ledger_budget` |

Unique: `(company_id, association_id, period_id, version)`. The row's `created_at` is when the packet was made. One more trigger refuses the insert of a packet whose period is not closed, with a text that contains "board_packet needs a closed period", as the journal's own trigger refuses an entry in a closed one: the rule is the database's and not the command's alone.

### The command

**`make_board_packet`**, in `server/packets/commands/make_board_packet.py`. Roles `admin`, `accountant`, `manager`. It does not set `moves_money` and leaves `agent_may_execute` as it is by default.

Payload: `{association_id, period: Month, note: string | null}`. A note is stripped of surrounding white space, as every payload string is, and must then hold 1 to 5,000 characters, or the call ends `validation_error`. Line breaks and spaces inside it are kept.

`references` names the association. `association_of` returns it.

1. Lock the association row with `select_for_update(no_key=True)`, so that two calls for one month take turns and get versions 1 and 2.
2. `not_set_up` if the association has no ledger.
3. `no_period` if it has no period for that month.
4. `period_open` if the period is not closed.
5. Build the content, below.
6. Insert the row with `version` one more than the highest the association has for that period, or 1, and the caller as `made_by`.

Result: `{board_packet_id, version}`. The content is not in the result: a command's result is stored a second time, and the packet is read through its own endpoint. The function that builds the content raises when `largest_magnitude` of the content is above `MAX_SAFE_CENTS`, so that a packet nobody could open is never saved, and the endpoint that reads a packet makes the same check again.

New error code, answering 409 over HTTP: `period_open`. `not_set_up` and `no_period` exist.

### The content

A JSON object with these eight keys. Every amount is a whole number of cents, signed as the statement it comes from signs it. A date and a time are written as the endpoints write them.

| Key | Value |
|---|---|
| `balance_sheet`, `income_statement`, `receivables_aging`, `payables_aging` | What the function of that name in `server/ledger/statements.py` returns for the month, unchanged. |
| `cash_accounts` | The cash account of each fund, by the roles of `CASH_ROLES`, in fund code order: `{fund: {code, name}, account: {code, name}}`. |
| `bank_accounts` | One item for each bank account of the association opened on or before the month's last day, in the order of `GET /api/associations/{id}/bank-accounts`: the `account` and the `fund` that endpoint gives for it, read by a query of the packet's own in `server/packets/content.py` and not by a helper taken out of that endpoint, and what the reconciliation endpoint answers for that account and month, without the `lines` of the statement and without `association` and `period`. So an item is `{bank_account, account, fund, statement, ledger_balance_cents, deposits_in_transit, outstanding_payments, difference_cents, reconciliation}`, and `statement` is `{opening_balance_cents, closing_balance_cents}`. For a closed month `statement`, `difference_cents` and `reconciliation` are never null, the difference is zero and the reconciliation is current. The packet's own type for an item requires all three, and the function that builds the content raises a plain exception if one is null, if the difference is not zero or if `reconciliation.current` is false, so that "In balance" is never printed on trust. Through `execute` such a call ends `failed` with `internal_error` and stores no packet. |
| `payments` | The vendor payments whose `paid_date` is in the month, by `paid_date`, then the vendor's name and then the bill's invoice number, both by code point as the statements order names (`COLLATE "C"`), then the payment's id: `{paid_date, vendor: {id, name}, invoice_number, fund: {code, name}, method, check_number, reference, amount_cents}`. `fund` is the fund of the cash account the payment left. |
| `summary` | Worked out from the values above, and from nothing else, so that it cannot disagree with them. See below. |

`summary`:

- `funds`: one item for each fund of the balance sheet, in its order: `{code, name, cash_cents, net_income_month_cents, net_income_ytd_cents, budget_net_ytd_cents, fund_balance_cents}`. `cash_cents` is the amount, among the fund's assets on the balance sheet, of the account `cash_accounts` names for that fund, whether or not a bank account stands behind it. The function that builds the content raises in the same way for a fund that `CASH_ROLES` has no role for; there is none today. The two results are the fund's `net` of the income statement for the month and for the year to date, and `budget_net_ytd_cents` its budgeted `net` for the year to date, or null when the income statement has no budget. `fund_balance_cents` is the fund's `end_cents`.
- `owners`: `{units_owing, owed_cents, over_90_cents, units_in_credit, prepaid_cents}`: the receivables statement's `units_owing`, its `totals.owed_cents`, its `totals.days_over_90_cents`, its `units_in_credit` and its `totals.prepaid_cents`.
- `vendors`: `{vendors_owed, owed_cents, over_90_cents}`: over all funds of the payables statement, the number of different vendor ids among the items, and the sums of the funds' `totals.owed_cents` and `totals.days_over_90_cents`. A vendor owed in two funds counts once.
- `payments`: `{count, total_cents}` of the list above.
- `bank`: `{accounts}`: how many bank accounts the packet lists. Each is reconciled with a difference of zero, as "Current State" shows, so the summary says no more, and the page has no branch for an account without a statement or with a difference.

To get the reconciliation part, `server/ledger/api.py` is split in place. `reconciliation_view(account, period)` gathers the `ReconciliationView` that the endpoint's view gathers today. `reconciliation_body(view)` builds the body with no check of its size. `build_reconciliation` keeps its name and what it takes, calls `reconciliation_body`, and raises as today. The endpoint's view calls `reconciliation_view` and `build_reconciliation`; the packet calls `reconciliation_view` and `reconciliation_body`. `figures` stays a name of `ledger.api`. The endpoint's answers and its tests do not change.

The month is closed, so no entry, charge, payment or bill dated in it or before its end can be added, and no line of its bank statements can be added, matched again or unmatched. No amount of any part can therefore change, and the parts are read by separate statements inside the command's transaction and still give the amounts of one state of the books. Three things can differ in a later version, and the earlier one stays as it was: the budget of the year, when none was adopted before; who reconciled a bank account and when, when its statement was reconciled again; and a vendor's name, when it was changed. The implementing agent confirms in the decision log, from the code, that no amount a part reads can change for a closed month other than the budget's, and stops and reports if one can. Any other difference found that is not an amount is written in the decision log and is no reason to stop. A vendor renamed while a packet is being made can appear under its old name in one list and its new one in the other; nothing is done about that.

The endpoint's types and the page's tables for `content_version` 1 are today's statement types and components, because the two are equal today, and this piece makes no copy. Whoever later changes the shape a statement function returns, or one of those components, keeps the shape of today for packets of version 1, by a copy chosen by `content_version`. That duty is written in the text proposed for `CLAUDE.md`, and one tracked file holds it to account: `web/src/pages/board-packet-v1.sample.json`, a whole answer of the packet endpoint for a hand-written packet of version 1, with two funds, a budget, a note, two bank accounts and three payments. A server test reads the file from the repository, stores its `content` and reads it back through the endpoint, equal as JSON. A page test imports the file with `?raw`, which needs no change to `tsconfig.json`, draws it, and compares the whole text of the cover and of each of the eight sections, the lines outside the tables as well as every row, with text written out in the test. A change that breaks version 1 fails one or the other. The cover keeps the promise in part: the association's name is saved in the content, and the company's name and the maker's email are read when the packet is opened. The same text for `CLAUDE.md` says that whoever adds a way to rename a company or to change a staff member's email saves the old one with the packet.

### Reading

In `server/packets/api.py`, a router added to `server/homeagent/api.py`. Each endpoint needs a staff session and answers every role. Each answers 404 for an association or a packet of another company or that does not exist.

- `GET /api/associations/{association_id}/board-packets`: `{"association": {id, name}, "items": [...]}` with every packet of the association, the latest month first and within a month the highest version first: `{id, period: {label, first_day, last_day}, version, has_note, made_at, made_by}`. `made_at` is written as `reconciled_at` is, in UTC with six digits of microseconds. `made_by` is `{type, id, email}`, as `by` of the reconciliation endpoint is: the email is a staff member's, and null for an agent and for the system actor. An association of the company that has no ledger answers 200 with its name and an empty list, unlike the ledger's own endpoints, which answer 404 there. No paging.
- `GET /api/board-packets/{board_packet_id}`: `{id, association: {id, name}, period: {label, first_day, last_day, closed_at}, version, latest_version, latest_id, content_version, note, made_at, made_by, content}`. `latest_version` is the highest version the association has for that month, and `latest_id` the id of the packet that has it. A whole number anywhere in `content` above `MAX_SAFE_CENTS` in absolute value answers 500 `figure too large`: the check is `largest_magnitude` over `content`, as the statements' endpoints make it over their bodies.

`web/openapi.json` and `web/src/api/schema.d.ts` gain the two operations and the command. `content` is typed in the schema with the four statements' existing response types and types for the other four keys, not as a free object.

### The pages

Both pages are laid out as the statements page is, write a month in words from the two numbers of its label and a list of the twelve English names, with no `Date`, so that no time zone can move it, which a test holds to by reading that `web/src/pages/packetText.ts` names no `Date`, format money with `formatCents`, so that a zero is an empty cell and a negative amount has a leading minus sign, show a time as its UTC day, and write a maker as a staff member's email, "An agent" for an agent and "The system" for the system actor. The "Ledger" cell of each row of the associations page gains a fifth link, "Packets".

**The list**, `web/src/pages/BoardPackets.tsx`, at `/associations/:associationId/board-packets`.

- An `<h1>` that reads "Board packets", `p.page-links` with one link, "Associations", and, once the list is read, an `<h2>` with the association's name, with or without a ledger.
- Until both first reads, of the list and of the months, have come back, the page shows the `<h1>`, the link and "Loading packets…", and no table and no form. When either read fails, which wins over one still on its way: "Could not load the packets." with a button "Read again" that repeats both reads and cannot be pressed while they are on their way. The list's answer is looked at first: when it is 404 the page shows, under the `<h1>` and the link, "No such association." and nothing else. For an association with no ledger, where the periods endpoint answers 404: "This association has no ledger yet.", and nothing else under the association's name.
- A table with the `aria-label` "Board packets" and the columns "Month", "Version", "Made", "By" and "Note": the month in words, such as "February 2025", as a link to the packet; the version; the UTC day; the maker; and "With a note" or an empty cell. With no packet the table is replaced by "No packet yet."
- For an admin, an accountant or a manager, a form under an `<h2>` "Make a packet": a `<select>` labelled "Month" with the association's closed months, the latest first, in words; a `<textarea>` labelled "Manager's note (optional)" that takes no more than 5,000 characters, with a line under it that reads "N characters left", or "1 character left", where N is 5,000 less the number typed; and the button "Make packet". The months come from `GET /api/associations/{id}/periods`. With no closed month the form is replaced by "No month is closed yet." A user of the role `read_only` sees neither the form nor that line.
- Pressing the button. The page takes every NUL character out of the note and the white space off both ends, and sends null when nothing is left. Each press makes a new idempotency key with `randomKey` of `web/src/idempotency.ts`. The button cannot be pressed while a call is on its way. On `executed` the page removes every cached answer about the association's packets, the list and each packet, so that both are read afresh, and goes to the packet the answer names. A refusal shows a message: "That month is not closed." for `period_open`, "Your role cannot do this." for an answer of 403, for any other answer that carries a code, `internal_error` among them, "The packet could not be made:" followed by a space and the code, as in "The packet could not be made: internal_error", and for an answer of 400 to 499 with no code "The packet could not be made."
- When no answer comes, or one of 500 or more with no code, such as a gateway's, the packet may or may not exist, and the page does not guess. It shows "The result is not known." and, in place of "Make packet", a button "Try again". The month and the note cannot be changed while that button is there. "Try again" sends the same call with the same key, so the server either finds the packet it already made or makes it now, and never makes two; its answer is handled as any answer is, and a refusal brings the form back. While answers keep failing to come, the only other way on is to leave or reload the page, which is the one unguarded case, named under "Out of Scope". The page takes NUL characters out of a note because a payload that holds one gets a 500 with no code every time: the action layer cannot record it (`docs/decision-logs/0025-m4-agent-1-choices.md`, item 12), which this piece leaves as it is.

**The packet**, `web/src/pages/BoardPacket.tsx`, at `/associations/:associationId/board-packets/:packetId`. Its outermost element has the class `board-packet`.

- While the packet is being read: "Loading packet…". When the read fails, also with the endpoint's 500: "Could not load the packet." with a "Try again" button. A 404, and a packet that belongs to another association than the address names, show "No such packet." In those three states the page shows an `<h1>` that reads "Board packet" and the two links below, and nothing else.
- `p.page-links` with two links, "Associations" and "Packets", the second to the association's list, and after it, outside that paragraph, a button "Print" that calls the browser's print.
- Then the cover and up to eight sections, in the order below. The cover's heading, the page's `<h1>`, is the association's name as the content saved it, `content.balance_sheet.association.name`. Each section is a `<section>` labelled by its own `<h2>`, which holds the words in bold below. Only the note can be missing.

1. The cover. Under the name, each on a line of its own: "Board packet"; the month in words; "Prepared on 2025-03-05 by manager1@example.com", with the packet's UTC day and its maker; the management company's name from `GET /api/me`; "Version 2 of 2". When a newer version exists, one more line: "A newer version of this packet exists." followed by a link, "Open the latest version", to the packet `latest_id` names.
2. **Manager's note**, when there is one, in an element with the class `packet-note`, which the style sheet gives `white-space: pre-wrap`, so that its line breaks show.
3. **Summary.** A table with the `aria-label` "Summary by fund": a first column with no heading that holds the five row headings, "Cash", "Result of the month", "Result of the year so far", "Budgeted result of the year so far" and "Fund balance", and then a column for each fund, headed by the fund's name. Then a table with the `aria-label` "Summary of owners, vendors, payments and bank", of a label and a value in each row, in this order: "Units that owe", "Owed by owners", "Owed by owners over 90 days", "Units in credit", "Paid ahead by owners", "Vendors owed", "Owed to vendors", "Owed to vendors over 90 days", "Payments made", "Total of payments", "Bank accounts reconciled". A count is written as a number, 0 included. In both tables of the summary an amount of zero reads "0.00", and a budget that is missing is an empty cell.
4. **Balance sheet**, 5. **Income statement against the budget**, 6. **Owners who owe**, 7. **Unpaid bills**: what the statements page shows for each, drawn by the same four components, `BalanceSheet`, `IncomeStatement`, `Receivables` and `Payables`, with their lines "As of", "Fiscal year", "No budget has been adopted", "In balance" and "Agrees with the books". The four move out of `Statements.tsx`, with what they use, into `web/src/pages/statementTables.tsx`, which both pages import. What the statements page shows does not change. In the packet, `Receivables` takes one setting that the statements page does not use: it leaves out the units that owe nothing and the "Credit" column. Its "Total" row shows the statement's totals for the columns that are left, and the table's `aria-label`, "Owners' balances by age", the line "Units that owe: 5. Units in credit: 193." and the "Agrees with the books" line stay. When no unit owes, the table is replaced by "No unit owes." After the table or that line, and before "Agrees with the books", whenever a unit is in credit, one line reads "Paid ahead by units in credit:" and the amount, as in "Paid ahead by units in credit: 66,971.00". The saved content holds every unit all the same; the setting is about what is shown.
8. **Bank reconciliations.** For each bank account, an `<h3>` with `bank_account.name` and a line "Fund:" and the fund's name, as in "Fund: Operating fund". A table with `bank_account.name` as its `aria-label` and four rows of a label and an amount: "Statement closing balance", "Deposits in transit", "Outstanding payments" and "Books' balance", each amount written as the bank page writes its summary, so that a zero reads "0.00". The three small things the bank and bills pages have of their own, that way of writing an amount, the UTC day of a time and the words "Check" and "Bank transfer", are written again in `web/src/pages/packetText.ts`, which both new pages import; `Bank.tsx` and `Bills.tsx` do not change. Under it "In balance", and one line such as "Reconciled on 2025-03-05 by The system", with the UTC day and who did it, written as a maker is. The single deposits and payments are in the saved content and are not listed. With no bank account the section holds one line: "This association has no bank account."
9. **Payments made.** A table with the `aria-label` "Payments made" and the columns "Date", "Vendor", "Invoice", "Fund", "Method", "Number or reference" and "Amount". "Fund" is the fund's name, a method reads "Check" or "Bank transfer", and a check's number is written as its digits, with no separator. Under it one line for each fund that made a payment, in fund code order, such as "Operating fund: 37 payments, 57,725.41" and "Reserve fund: 1 payment, 5,092.41", and a last line "All funds: 38 payments, 62,817.82", which shows whenever there is a payment, also when one fund made them all. With no payment the table and the lines are replaced by "No payment was made in the month."

**Print.** In `web/src/styles.css`, under `@media print`. On every page that has one, the owner portal's among them, `header.app-header` is not printed. Inside `.board-packet`: `p.page-links`, the "Print" button and the newer-version line are not printed (`display: none`), so that nothing that prints is a link; the `<h2>` of each of the sections 3 to 9 has `break-before: page`, and the note's does not, so the note follows the cover on the first page; a table row has `break-inside: avoid`. A table's heading row repeats on each printed page by the browser's own default, which the style sheet leaves alone. Nothing else in the style sheet changes.

### Fixture

`build_company` in `server/conftest.py` gains one command as the admin, as its last: `make_board_packet` for the second association's January 2025, which the fixture has closed, with the note "For the board." `CompanyData` gains `board_packet_id`. Counts in `server/tenancy/tests/test_fence.py`: `command_result` 37 becomes 38, `audit_entry` 39 becomes 40, and `board_packet` is added with 1. `SAME_COMPANY_REFERENCES` gains the new table's two references. The comments above those counts say what was added. `expected_counts()` in `server/world/tests/loading.py`, which lists every table, gains `board_packet` with 0.

### What the founder should see

Worked out on 2026-11-26 by a script of the founder's session that reads only `world.json` and `events.jsonl`. For seed 1 at full scale, `assoc-001`, February 2025, with the 2025 budget adopted:

| Summary | Operating fund | Reserve fund |
|---|---|---|
| Cash | 264,032.93 | 831,682.94 |
| Result of the month | 9,177.64 | 26,209.70 |
| Result of the year so far | 18,355.28 | 29,418.94 |
| Budgeted result of the year so far | 18,354.88 | 28,623.56 |
| Fund balance | 159,931.28 | 831,682.94 |

Also in the summary. Owners: 5 units owe 1,735.00, with 0.00 of it over 90 days; 193 units are in credit with 66,971.00 paid ahead. Vendors: 25 are owed 38,865.65, with 0.00 of it over 90 days. Payments made: 38, for 62,817.82. Bank accounts reconciled: 2.

In "Payments made": 37 payments for 57,725.41 from the operating fund and 1 for 5,092.41 from the reserve fund. In "Bank reconciliations": statement closing balances of 263,276.34 for the operating account and 836,775.35 for the reserve account, each "In balance".

## Acceptance Criteria

The command, on books built by commands in the tests.

- **P2-1.** `make_board_packet` for a closed month of an association with revenue, expenses, a budget, an owner who owes, an owner in credit, an unpaid bill in each fund, two payments in the month, one before it and one after it, and two reconciled bank accounts ends `executed` and stores version 1 with the note as given, the caller and the period. `content_version` is 1 and `content` has exactly the eight keys. Each of the four statement keys equals what its function returns for that month, compared as JSON. `cash_accounts` names each fund's cash account. `bank_accounts` equals, item by item, what the reconciliation endpoint answers for each account and that month once the three left-out keys are removed, with the `account` and `fund` the bank accounts endpoint gives. `payments` holds the two payments of the month and neither of the others, in the stated order, each with the fund of the account it left.
- **P2-2.** The summary. Each figure of `summary` equals the figure worked out in the test from the other seven keys by the rules above: for both funds, with and without a budget (`budget_net_ytd_cents` null without one), for a fund with a loss (a negative result), for a vendor owed in both funds (counted once), for an association with one bank account, where the fund without one still shows its cash, for an association with opening cash and no bank account, whose packet has an empty `bank_accounts`, `bank` of `{accounts: 0}` and the cash of both funds, and for an association in which no unit owes or is in credit. With a stub in place of the reconciliation's body, the call ends `failed` with `internal_error` and stores no packet for a statement that is null, a difference of one cent, and a reconciliation that is not current; the same with `CASH_ROLES` stubbed to lack one fund, and the same with a statement function stubbed to give a figure above `MAX_SAFE_CENTS`.
- **P2-3.** Versions. A second call for the same month ends `executed` with version 2 and leaves version 1's row as it was, byte for byte. When a budget is adopted between the two, version 1 still shows no budget and version 2 shows it. When a bank account's statement is reconciled again by another staff member and a vendor is renamed between the two, version 1 keeps the first reconciler and the old name, version 2 has the new ones, and every amount of the two is equal, compared vendor by vendor by id and not by place. A call for another month of the same association starts again at version 1.
- **P2-4.** Each refusal ends with its code and changes nothing but the one audit entry every call leaves: `not_set_up`; `no_period` for a month the ledger does not have; `period_open` for an open month. A note of no character, of spaces and line breaks only, and of 5,001 letters ends `validation_error`; one of 5,000 characters with line breaks, a quotation mark and `<script>` inside it is stored as given; one with a space before it and a line break after it is stored without them. A missing note and a null note are the same. An unknown association, and one of another company, ends `not_found`.
- **P2-5.** Roles: `admin`, `accountant` and `manager` get `executed`; `read_only` gets `denied_permission`. An agent's call ends `proposed` at the default level and stores no packet; when a staff member approves the proposal the packet is stored with that staff member as `made_by`. At the level `auto` an agent's call ends `executed` with the agent as `made_by`.
- **P2-6.** Two `make_board_packet` calls for one association and month at the same time, in two real connections: both end `executed`, with versions 1 and 2. A replayed call returns the stored result and inserts nothing.
- **P2-7.** The table refuses `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role, and is fenced: with two companies that each hold a packet, each reads only its own through both endpoints and by raw SQL. Each of these, inserted by raw SQL, is refused by the database: a second row with one association, period and version; a version of 0; a `period_id` of another association; a packet for a period that is open; a note of no character and one of 5,001; a `made_by_type` that is not a kind of actor, and one of `system` with an id; a `content_version` of 2; a `content` that is a JSON array or a JSON string.
- **P2-8.** The command runs no statement that changes a row of any table but `board_packet`, `command_result` and `audit_entry`: after it, every other table of the fixture's company has the rows it had, compared by a count and a checksum of each table taken before and after.

Reading.

- **P2-9.** The `content` the packet endpoint answers equals the stored `content`, compared as JSON, for the packet of P2-1 and for the `content` of the sample file, stored by the test and read back; nothing is dropped and nothing added. The list endpoint returns the association and its packets, the latest month first and the highest version first, with `has_note` true only for one with a note, and an empty list, with the association's name, for an association with none and for one with no ledger. `made_by` is a staff member with an email, an agent with a null email for the packet of P2-5, and the system actor with a null id and email for one made through `execute` as the system actor. The packet endpoint returns the packet with `latest_version`. Each answers 401 without a session, 404 for another company's association or packet and for an unknown one, and 200 to each of the four roles. The packet endpoint returns `latest_id`. A whole number above `MAX_SAFE_CENTS`, positive or negative, in `summary.payments.total_cents` and three levels down in a statement, answers 500 `figure too large`: tried with packets made while a stub stands in for the whole function that builds the content, its own check of size with it. The reconciliation endpoint's own tests pass unchanged after the function is taken out of its view. An owner's session opens neither endpoint: the existing test that takes the list of staff endpoints from the exported schema covers them, and passes.
- **P2-10.** `web/openapi.json` and `web/src/api/schema.d.ts` hold the two operations and the command, and `content` is typed with named schemas, with no property typed as a free object.

The pages.

- **P2-11.** The list page, from stubbed answers: the heading, the link and the association's name; the table's five columns, with the month as a link to the packet and "With a note" only where there is one; "An agent" and "The system" for those makers; the form's two labels, its closed months only, the latest first, in words; the count of characters left, which reads "5,000 characters left" at first, "4,990 characters left" after ten are typed and "1 character left" at 4,999; the loading and the failed-read texts, the second with a button that reads both again; "No such association." when the list answers 404, whatever the months answer; "No packet yet.", "No month is closed yet.", and for an association with no ledger its name, its one line and neither of those two. Submitting calls the command with the month and the note and goes to the packet; an empty note and a note of spaces only send null, and a note with a NUL character in it is sent without it; `period_open`, a 403, another refusal, a 500 with `internal_error` and a 400 with no code each show their message; a `read_only` user sees no form. The button is disabled while a call is on its way, and until both first reads have come back the page shows the loading text and no form. The note box takes 5,000 characters and not a 5,001st. Two presses that each got `executed` sent two different keys. After `executed`, a packet of that association that was opened before is read afresh when it is opened again, and shows "Version 1 of 2" at once, with no moment of "of 1". When a call gets no answer, and when it gets a 502 with no code, the page shows "The result is not known." and "Try again", the month and the note are disabled, and "Try again" sends the same payload under the same key; when that answers `executed` the page goes to the packet, and when it is refused the form is back with the refusal's message. Each row of the associations page reads `Trial balance · Bills · Bank · Statements · Packets` in its "Ledger" cell.
- **P2-12.** The packet page. From the sample file's answer: the whole text of the cover and of each of the eight sections equals text written out in the test, the four statements drawn by the shared components among them, with their lines outside the tables. From that answer and from other stubbed answers: the `<h1>` is the association's name, the eight `<h2>` follow in order, and "Manager's note" is there only with a note; the note `<b>bold</b>` with a line break in it is shown as that text, line break included, in an element with the class `packet-note`, and creates no `b` element; the cover shows the month in words, the UTC day, the maker, the company's name and "Version 1 of 2", and the newer-version line has the link "Open the latest version" to the packet `latest_id` names and is absent on the latest; each section is a region named by its heading; the first summary table has a column for each fund and the five rows, with a negative result written with a minus sign and an empty budget cell without a budget; the second has the eleven labels in order, with a count of 0 written as 0 and an amount of zero as 0.00; "Owners who owe" lists only units that owe, has no "Credit" column, shows the paid-ahead line only when a unit is in credit, before "Agrees with the books", and with no unit owing shows "No unit owes." and still that line when a unit is in credit; "Bank reconciliations" shows for each account its name, its fund, the four rows with a zero written 0.00, "In balance", and who reconciled it and on which day, and with no account its one line; "Payments made" shows the seven columns, the fund's name, "Check" and "Bank transfer", a line for each fund in order, "1 payment" for a fund with one, and the line for all, and with no payment its one line; a packet of another association than the address names shows "No such packet."; the loading text, the failed-read text for a failed read and for a 500, and "No such packet." for a 404, each under the heading "Board packet" with the two links; "Print" calls `window.print`, which the test stubs.
- **P2-13.** The statements page is unchanged: `web/src/pages/Statements.test.tsx` passes with one edit, the expected text of the "Ledger" cell at line 1074, which gains ` · Packets`. `web/e2e/statements.spec.ts` passes with the same one edit at line 126.
- **P2-14.** Print, in Playwright, inside the one test of P2-16, on version 1, before its last step. On screen the header, the page's links, the "Print" button and the newer-version line are visible. With the page's media set to print none of the four is, and no `a` element inside `.board-packet` is; the `<h2>` of each of the seven sections from "Summary" on has a computed `break-before` of `page`, and that of "Manager's note" does not; a row of the payments table has a computed `break-inside` of `avoid`. With the media set back to screen the four are visible again. As the test's very last step, after version 3 is opened, the statements page is opened under print media: its header is not visible and its links are. The owner portal's header has the same class and is covered by the same one rule; no test prints the portal.

The world and the browser.

- **P2-15.** In `server/packets/tests/test_world_packet.py`, which writes a small world of its own as `server/portal/tests/test_world_balances.py` does and uses the helpers of `server/world/tests/replaying.py` and `loading.py` as they are. At small scale, for `assoc-001` with January 2025 replayed, the budget adopted, the month reconciled and closed: `make_board_packet` as `staff-admin` ends `executed`; each leaf the second oracle gives for that month equals the same figure in the packet's four statements; `payments` equals, in count, order and amounts, the `vendor_payment_issued` events of the association dated in January, read from `events.jsonl` and sorted by date, then the vendor's name in `world.json`, then invoice number; and the summary's cash for each fund equals the first oracle's balance of that fund's cash role.
- **P2-16.** Playwright, in one test that holds the steps of P2-14, against the database `make check` builds, as `manager1@example.com`. Like the other browser tests it passes once on that database: a packet cannot be removed, so a second run needs the scripts of `make check` before it again. Follow "Packets" on the row of `assoc-001`. "No packet yet." Choose February 2025, type a note of two lines, press "Make packet". The packet shows "February 2025", "Version 1 of 1", the note in an element whose computed `white-space` is `pre-wrap`, and every figure under "What the founder should see" in the section that heading names for it. The test holds those figures as constants copied from this spec, as `web/e2e/statements.spec.ts` holds its totals; they were worked out from the world's files apart from the product, and P2-15 ties a packet to both oracles. "Balance sheet" shows two tables, each "In balance". "Bank reconciliations" shows two accounts, each "In balance" and "by The system", which is who reconciles in `scripts/check_month_close.sh`. Follow "Packets", type the same note and make a second packet for February: "Version 2 of 2". Follow "Packets" and make a third with no note: "Version 3 of 3" and no "Manager's note". Open version 1: "A newer version of this packet exists." Run the steps of P2-14 there, and then follow "Open the latest version", which opens version 3.
- **P2-17.** The registry holds `make_board_packet` under the roles above, open to agents, not moving money, from the package `packets.commands.`, which the test of the allowed packages names.
- **P2-18.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **P2-19.** No degradation of existing functionality: `make check` exits 0 from a clean state. That it also exits 0 on `main` after the merge is checked by the founder's session.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Integration, command | P2-1 to P2-5 and P2-8, in process and over HTTP | +14 |
| Real commit | P2-6 | +1 |
| Integration, database | P2-7 | +6 |
| Integration, API | P2-9, P2-10 | +7 |
| Integration, world | P2-15 | +1 |
| Vitest | P2-11 to P2-13 | +17 |
| E2E | `web/e2e/board-packet.spec.ts` (P2-16 and then P2-14, one test) | +1 |
| Type check | `make_board_packet` added to `web/src/api/commands.typecheck.ts` | +2 calls |

Cards. The three page tests are Vitest tests with these names as their titles, and their cards are in a comment above each:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_packet_holds_the_months_figures` | a packet holds the month's statements, reconciliations and payments exactly as the books give them | a part differs from its source, or a payment of another month is in it | hand-built books of one association |
| `test_summary_follows_the_parts` | the summary can never disagree with what is under it | a summary figure differs from the sum of its part | five shapes of books |
| `test_versions_keep_the_old_packet` | a packet given to a board stays as it was when a newer one is made | version 1 changes, or version 2 replaces it | one association, two months |
| `test_make_packet_refusals` | a packet is made only for a closed month, and a note is real text | a packet is stored for an open month, or an empty note is kept | one association per case |
| `test_packet_roles_and_agent` | staff who run the association make packets, and an agent only at the level set | `read_only` makes one, or an agent's call runs at the default level | one agent |
| `test_concurrent_packets` | two packets made at once are versions 1 and 2 | both get one version, or one fails | two connections on one machine |
| `test_packet_table_refuses_changes` | a saved packet cannot be changed or damaged through the database | an update, a delete, a truncate or a row outside the rules is accepted | the owner role can still drop a trigger |
| `test_packets_are_fenced` | a company reads only its own packets | another company's packet is returned by either endpoint or by SQL | two companies from the fixture |
| `test_making_a_packet_changes_no_books` | making a packet leaves every other table as it was | any row of another table is added, changed or removed | the fixture's tables |
| `test_packet_figure_too_large` | a figure a browser cannot read exactly is never sent | a packet with such a figure answers 200 | the figure comes from a stub |
| `test_packets_list_page` | a person makes a packet for a closed month from the page | an open month is offered, the note is lost, or a refusal is silent | requests are stubbed |
| `test_packet_page_sections` | a person reads the whole packet in order, with the note as plain text | a section is missing or out of order, a figure is wrong, or the note is rendered as HTML | requests are stubbed |
| `test_saved_packet_reads_back_equal` | a packet of version 1 is answered exactly as it was saved, today and after any later change | the endpoint drops, adds or changes a key or a value of the saved content | one hand-written sample and one made by the command |
| `test_packet_form_keys` | a press whose answer was lost can only be tried again as the same call, so it never becomes two packets while the page stays open, and a deliberate second press makes the next version | "Try again" sends a new key or another payload, the month or the note can be changed before an answer, or two answered presses share a key | requests are stubbed; the pinned key lives as long as the page, so not across a reload |
| `test_small_world_packet_agrees` | a packet of a replayed month agrees with the independent calculations | a leaf, a payment or a cash figure differs | seed 1, small scale, one month |
| `web/e2e/board-packet.spec.ts` | a manager makes, reads and prints a packet of a closed month in a real browser | any step of P2-14 or P2-16 fails | Chromium only; print is checked by styles, not on paper |

## Shared files this piece may change

On top of the parent's tables, and reported under rule 3:

| File | Change |
|---|---|
| `server/packets/` | Created: the app, its migration, command, endpoints and tests. |
| `server/homeagent/settings.py` | `"packets"` added to `INSTALLED_APPS`, before `"world"`. Nothing else. |
| `server/homeagent/api.py` | The packets router added after the portal's. |
| `server/ledger/api.py`, `server/ledger/statements_api.py` | In `api.py`, the split of the reconciliation's builder that "The content" describes. A helper that the packet needs and that is private in either file may lose its leading underscore, as child 8 did with two. No behaviour changes. |
| `server/ledger/tests/test_registry.py` | The tuple of allowed command packages gains `"packets.commands."`, and the comment's count rises by one. |
| `server/conftest.py`, `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py` | What "Fixture" names. |
| `web/src/pages/Statements.tsx` | The four table components move to `web/src/pages/statementTables.tsx`, which it imports. Nothing it shows changes. |
| `web/src/pages/Associations.tsx`, `Associations.test.tsx` | The fifth link, and the expected text of each row. |
| `web/src/pages/Bank.test.tsx` | The exact list of a row's links (line 520) gains "Packets" and its address, after "Statements" and before "Owners". |
| `web/src/pages/Statements.test.tsx`, `web/e2e/statements.spec.ts` | The expected text of the "Ledger" cell, at lines 1074 and 126, gains ` · Packets`. Nothing else. |
| `web/src/App.tsx` | The two routes. |
| `web/src/api/commands.typecheck.ts` | Two calls for `make_board_packet`, added after the last call that is there, before the file's `return`, with their results added to what it returns. |
| `web/src/styles.css` | The new pages' styles and the `@media print` block, appended at the end. Nothing that is there changes. |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Regenerated with `make types`. |

An existing test that fails only because it lists, one by one, the registered commands or their packages, the fenced tables, the references between them, the staff endpoints, or the links of an associations row, may gain the new names, pairs and counts, also where this table does not name it. Each such edit is listed under "Edits beyond the tables". Any other change to an existing test or to a shared path is a reason to stop and report, as the parent says.

The year-end branch gives the fixture's second association a fiscal year from February and closes its year `2024-02`. After both are merged the fixture's packet is for a month of that year; no count of either piece changes for it, and the founder's session checks the merged fixture.

Two other branches are open at the same time and also touch `server/conftest.py`, `test_fence.py`, `loading.py`, `test_registry.py`, `settings.py`, `server/homeagent/api.py`, `App.tsx`, `Associations.tsx` and its test, `Bank.test.tsx`, `commands.typecheck.ts`, `styles.css` and the two generated files. One of them also changes `server/ledger/statements.py`; this piece does not, and calls its four functions as they are. Do not read or use those branches. In each shared file change only what this table and "Fixture" name, and otherwise add lines and leave what is there in its place: no reordering, no reformatting. The founder's session resolves the overlap when it merges.

This piece does not change `Makefile`, `docker-compose.yml`, `.env.example`, `scripts/`, `server/ledger/statements.py`, `server/ledger/models.py`, any migration that exists, anything under `server/world/` but `server/world/tests/loading.py`, or any pinned hash.

## Rules for the implementing agent

The parent's rules 1 to 12 apply. In addition:

13. Progress goes in a new file, `docs/progress/m3-piece-2.md`. It has one line per finished step, a "Deviations" list, an "Edits beyond the tables" list, and the text proposed for `CLAUDE.md`, which includes what the browser tests now do and leave, three packets for February 2025 of `assoc-001`, and the two duties "The content" names: a change to a statement's shape or to its table keeps today's for packets of version 1, and a way to rename a company or change a staff member's email saves the old one with the packet.
14. Choices this spec left open go in `docs/decision-logs/0032-m3-piece-2-choices.md`, with the confirmation the section "The content" asks for.
15. Break your own code on purpose in at least twenty places, not ten.
16. No new dependency, in Python or in Node.
17. There is no deadline. If the work takes longer than the estimate, no criterion and no deliberate break is cut to finish sooner: what is not done is reported as not done.
18. Never open `../homeagent-spike/`.

## Rollback Plan

Revert the merge commit. The migration has reverse SQL. `make reset` discards the database, and `make check` rebuilds it. Nothing is deployed and there is no real data.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| Model, migration, fence, triggers | 1 day | 1 hour |
| `make_board_packet`, the content and the summary | 2.5 days | 2.5 hours |
| Two endpoints and the schema's types | 1.5 days | 1.5 hours |
| The list page and its form | 1.5 days | 1.5 hours |
| The packet page, the shared tables and print | 3 days | 3 hours |
| Fixture, tests, browser tests, deliberate breaks, gate | 3 days | 3.5 hours |

About 12.5 days for a human team and 13 hours with a coding agent. These are estimates, not measurements.

## Files Reference

| File | Change |
|---|---|
| `server/packets/models.py`, `migrations/0001_initial.py`, `apps.py` | One model |
| `server/packets/commands/make_board_packet.py`, `__init__.py` | The command |
| `server/packets/content.py` | The content and the summary |
| `server/packets/api.py` | Two endpoints |
| `server/homeagent/settings.py`, `server/homeagent/api.py` | The app and its router |
| `web/src/pages/BoardPackets.tsx`, `BoardPacket.tsx` and their tests | The two pages |
| `web/src/pages/packetText.ts` | The month in words, the UTC day, an amount with its zero written out, a maker, a method |
| `web/src/pages/board-packet-v1.sample.json` | A whole version-1 answer, read by one server test and one page test |
| `web/src/pages/Statements.tsx`, `web/src/pages/statementTables.tsx` | Shared tables |
| `web/src/pages/Associations.tsx`, `web/src/App.tsx` | Link and routes |
| `web/src/styles.css` | Styles and print |
| `web/e2e/board-packet.spec.ts` | Browser test |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Regenerated |
| `docs/decision-logs/0032-m3-piece-2-choices.md` | Choices the spec left open |
| `docs/progress/m3-piece-2.md` | Progress lines and deviations |

## Out of Scope

- A PDF file, a download, and sending a packet by email.
- A board member's login and the board's side of the portal.
- A draft packet for a month that is still open.
- Listing the deposits in transit and the outstanding payments one by one. The packet shows their totals, and the saved content holds each.
- Deleting or withdrawing a packet, and editing a note. So a packet made twice by accident stays: after a lost answer the page lets the same call be tried again and nothing else, and a reload at that point is not guarded.
- Any agent and any model call. Agent 4 will call this command.
- Anything that is not money: violations, work orders, requests, meeting agendas and minutes.
- A general ledger listing, a cash flow statement and comparison with the prior year.
- Choosing which sections a packet has.

## Related

- `docs/specs/m1-ledger.md`: the conventions and the "Fourth slice".
- `docs/specs/m1-8-budgets-statements.md`, `docs/specs/m1-7-bank-reconciliation.md`: the statements and the reconciliation a packet holds.
- `docs/decision-logs/0029`: the founder's choices for this slice and the design.
- `docs/specs/m1-9-year-end.md`, `docs/specs/m2-1-governing-documents.md`: the other two pieces of this slice.
