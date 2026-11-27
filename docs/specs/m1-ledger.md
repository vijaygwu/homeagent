# M1 Ledger: parent spec

## Context

homeagent has staff sign-in, a company fence, one audited path for every change, and a synthetic management company of 50 associations (M0, merged 2026-11-24). It has no ledger. Every later milestone needs one: agents that code invoices, apply payments or assemble board packets all write to or read from the books. The plan's assignment is that one synthetic association closes one month, with the trial balance tying to the cent, by Sunday 2026-12-06.

This spec covers that assignment in detail and names the rest of milestone M1 without specifying it.

## How this spec is organized

Four child specs deliver the 2026-12-06 goal. Each is self-contained: what exists, what to build, its own acceptance criteria and tests. This parent holds what all four share.

| Child | File | Branch | Depends on | One sentence |
|---|---|---|---|---|
| 1 | `docs/specs/m1-1-world-money.md` | `m1-1-world-money` | nothing | The generator gives every association a reserve share, opening cash and vendor invoices in proportion to its income. |
| 2 | `docs/specs/m1-2-ledger-core.md` | `m1-2-ledger-core` | nothing | Funds, accounts, months and the journal exist, with the ledger rules enforced in the database. |
| 3 | `docs/specs/m1-3-owner-vendor-ledgers.md` | `m1-3-owner-vendor-ledgers` | child 2 merged | An assessment can be billed, an owner payment taken and a vendor invoice recorded, and the owner and vendor ledgers tie to the journal. |
| 4 | `docs/specs/m1-4-replay-close.md` | `m1-4-replay-close` | children 1 and 3 merged | One association's January 2025 events run through those commands, the month closes, and an independent calculation agrees to the cent. |

Children 1 and 2 touch different folders and may be built at the same time, child 1 in its own git worktree outside `/tmp` with its own Compose project name and ports. Each child merges into `main` with `git merge --no-ff` only on the founder's say, after its `make check` exits 0 and the founder's session has re-run the gate.

Acceptance criteria are numbered `L1-n` to `L4-n`. A child is done when every one of its criteria passes. No criterion of one child depends on code from a later child.

Children 1 to 4 are built and merged (2026-11-25). A second slice of three children, specified on 2026-11-25, adds vendor payments and the bank. What it shares is under "Second slice" below.

| Child | File | Branch | Depends on | One sentence |
|---|---|---|---|---|
| 5 | `docs/specs/m1-5-world-bank.md` | `m1-5-world-bank` | nothing | The generator adds bill approvals, vendor payments, the monthly reserve transfer, bank lines, fees, interest and monthly statements. |
| 6 | `docs/specs/m1-6-vendor-payments.md` | `m1-6-vendor-payments` | child 5 merged | A bill can be approved by one person and paid by another, on a page, and the replay and oracle follow. |
| 7 | `docs/specs/m1-7-bank-reconciliation.md` | `m1-7-bank-reconciliation` | child 6 merged | Each cash account has a bank account, statements are matched and reconciled, the reserve share is moved, and a month closes only when its bank accounts are reconciled. |

A fourth piece of the same slice belongs to milestone M4 and follows the same conventions: `docs/specs/m4-1-invoice-agent.md`, branch `m4-1-invoice-agent`, after child 7. It is the plan's agent 1: an invoice arrives as an email, the agent proposes how to record it, and a person approves on an inbox page. Its criteria are numbered `A1-n` and its own choices go in decision log `0025`.

A third slice, specified on 2026-11-26, is two pieces built at the same time in two worktrees. What they share is under "Third slice" below.

| Piece | File | Branch | Depends on | One sentence |
|---|---|---|---|---|
| Child 8 | `docs/specs/m1-8-budgets-statements.md` | `m1-8-budgets-statements` | child 7 merged | A budget per fiscal year, and a balance sheet, an income statement against the budget and two aging statements, read on one page. |
| M3 piece 1 | `docs/specs/m3-1-owner-portal.md` | `m3-1-owner-portal` | child 7 merged | An owner gets a login from an invite link and reads the balance and history of each home they own. |

A fourth slice, specified on 2026-11-26, is three pieces built at the same time in three worktrees. What they share is under "Fourth slice" below.

| Piece | File | Branch | Depends on | One sentence |
|---|---|---|---|---|
| Child 9 | `docs/specs/m1-9-year-end.md` | `m1-9-year-end` | child 8 merged | A ledger gets its next twelve months, a fiscal year is closed into the fund balances, and the whole made-up company closes all 24 months in a check of its own. |
| M2 piece 1 | `docs/specs/m2-1-governing-documents.md` | `m2-1-governing-documents` | child 8 and M3 piece 1 merged | Every association of the world gets its written rules with an answer key, kept as numbered sections that staff can read and search. |
| M3 piece 2 | `docs/specs/m3-2-board-packet.md` | `m3-2-board-packet` | child 8 merged | A staff member makes a board packet for a closed month, with a note, and it is saved as made and prints. |

One more piece was specified on 2026-11-26, belongs to milestone M4 and follows the same conventions: `docs/specs/m4-6-lender-questionnaire.md`, branch `m4-6-lender-questionnaire`, built after all three pieces of the fourth slice are merged. It is the plan's agent 6: a staff member pastes a lender's questions about one home, and the agent drafts each answer from the governing documents, the books and the unit records, cited and labelled, for a person to finalize. Its criteria are numbered `A6-n`, the founder's choices for it are in decision log `0033`, its own choices go in `0034`, and its progress file is `docs/progress/m4-agent-6.md`. It raises the limit on model spend from 30 to 60 dollars.

A piece outside the milestones was specified on 2026-11-26 and follows the same conventions: `docs/specs/h1-demo-hosting.md`, branch `h1-demo-hosting`, which needs nothing beyond `main`. It makes the product deployable, with a production image, settings read from the environment, a job that migrates and loads the made-up company, a check of all of it on the laptop, and a written procedure for Railway. Its criteria are numbered `H1-n`, the founder's choices for it are in decision log `0035`, its own choices go in `0036`, and its progress file is `docs/progress/h1-hosting.md`.

Later children of M1, each with its own spec when its turn comes. Nothing below is built now:

| Later child | What it adds |
|---|---|
| Late fees | A fee charged by rule on an overdue assessment. |
| Corrections | Voiding a charge, reversing a payment, undoing a bank match, reopening a month. |
| Reserve policies | The two other ways of recording reserve assessments seen in real statements, as a setting per association. |
| Month-end adjustments | Accruals with reversal, prepaid expenses, allowance for doubtful accounts, write-offs approved by the board. |

## Current State

Verified 2026-11-24 on `main` at `827a8f2`:

- `make check` exits 0: 401 pytest tests, 28 Vitest tests, 1 Playwright test. It loads the full world for seed 1 (22,294 commands in about 51 seconds) and leaves it loaded.
- 14 commands are registered, all in `server/actions/commands/`. None moves money. `server/actions/registry.py:104` registers a command class by name, and `server/actions/api.py:102` adds one HTTP operation per registered command.
- There is no money table. `events.jsonl` is generated and never loaded.
- The world's events for seed 1 at full scale: 89,198 `assessment_due`, 87,217 `payment_received`, 24,480 `vendor_invoice_received`, and 8,350 others.
- `assoc-001` (272 units, monthly, $347.00 a month in 2025) has 272 assessments, 466 payments and 42 vendor invoices dated in January 2025. 260 of those payments were made for January and 206 for February, paid up to 10 days early. At the end of the month 198 units are in credit and 4 owe one month.
- The world's money does not add up: in 46 of 50 associations the 2025 vendor invoices exceed the 2025 assessments billed, by up to 18 times in the 20-unit associations. `assoc-001` bills $1,132,608 and is invoiced $1,682,790. Every association starts with no cash. Child 1 fixes this.

## Decisions already made (do not reopen)

Made by the founder on 2026-11-24:

| Decision | Choice |
|---|---|
| Shape | This parent, with detail only for the 2026-12-06 goal. |
| What closing a month means for now | Bill assessments, apply owner payments including prepayments, record vendor invoices, produce the trial balance, lock the month. No vendor payments, bank reconciliation or late fees. |
| The world's money | Fixed in the generator first (child 1). The pinned world hashes are re-recorded on purpose. |
| Reserve assessments | The reserve share is billed straight into the reserve fund and counted as revenue when billed. |
| Something to look at | One read-only page: the trial balance by fund for a month. |

Design decisions that follow from them. Reasons are in `docs/decision-logs/0011`:

| Area | Decision |
|---|---|
| Where it lives | A new Django app, `server/ledger/`. Its commands are in `server/ledger/commands/` and register when the app is ready. `server/actions/` is not changed, apart from the test edits children 2 and 4 name. |
| Amounts | One signed `bigint` column of cents per journal line: positive is a debit, negative a credit, zero is refused. Payloads and JSON responses never show the sign: they carry a `side` and a positive amount, or separate debit and credit totals. |
| Funds | An account belongs to exactly one fund. A line carries its account's fund. An entry balances inside every fund it touches. |
| Sub-ledgers | A line on a receivable or prepaid account carries a unit. A line on a payable account carries a vendor. No other line carries either. Owner and vendor balances are sums of those lines, so they cannot drift from the control accounts. Charges, payments, applications and bills are kept as documents beside the journal, and a second check ties the documents to the lines. |
| Owner account | Kept per unit, not per person. Who owns the unit is already recorded by `set_ownership`. |
| Prepayments | Money received beyond what the unit owes on that date is a liability, "Prepaid assessments". It is applied when a charge falls due. |
| Applying payments | Oldest due date first, then ascending `id`. No published source states a rule; this is the founder-approved default. |
| Reserve share | The receivable is held in the operating fund. The reserve share is revenue of the reserve fund, and the operating fund owes it to the reserve fund until cash is moved (a later child). |
| Months | A period is one calendar month of one association. Several may be open. Months close in order. A closed month does not reopen in this slice. |
| Who posts | Entries are written only by commands. Staff roles `admin` and `accountant` may call every ledger command; `manager` may also record a vendor invoice; `read_only` none. All four may read. |
| Money movement | None of this slice's commands sets `moves_money`: they record what happened and pay nobody. |

## Ledger rules, as checked against published statements

`CLAUDE.md` requires the nine rules to be checked against a real association's published statements during this spec. That was done on 2026-11-24 against three audited annual statements and two monthly packages. The record, with links, is `docs/decision-logs/0010`. All nine hold. Three are reworded:

- **Rule 2** becomes: each fund balances on its own. An amount one fund owes another and has not yet settled in cash sits in due-to and due-from accounts, and those accounts net to zero across the association. The number of funds is not fixed at two.
- **Rule 3** becomes: for every unit, the amount owed sums to the receivables control account and any credit sums to the prepaid-assessments account. Vendor balances sum to the payables control accounts.
- **Rule 9** becomes: each reconciled bank account's balance equals that account's ledger cash balance after outstanding items.

The other six are unchanged. Rule 9 is not exercised by children 1 to 4. Child 7 exercises it.

## Facts verified by a prototype

A throwaway prototype ran these on 2026-11-24 against PostgreSQL 18.7 with two roles and the project's fence policy. It is in the sibling folder `../homeagent-spike/m1/`, outside the repository. It is optional reference only: the child specs are complete without it, and nothing is copied from it without reading it against the child spec.

1. A `CONSTRAINT TRIGGER ... DEFERRABLE INITIALLY DEFERRED` on the lines table, summing `amount_cents` by entry and fund, refuses at `COMMIT` an entry that is off by one cent and an entry that balances overall but not inside each fund.
2. That trigger runs as the app role through the fence. The transaction-local `app.company_id` is still set when deferred triggers fire at `COMMIT`.
3. `SET CONSTRAINTS <names> IMMEDIATE` inside a savepoint raises the error there. After the savepoint is rolled back, the outer transaction continues and commits. This is what lets a command end as `failed` with its audit entry kept.
4. After a successful early check, the constraints must be set back with `SET CONSTRAINTS <names> DEFERRED`, or the next entry in the same transaction fails on its first insert.
5. A second deferred constraint trigger refuses an entry with fewer than two lines.
6. The app role cannot `UPDATE` or `DELETE` entries or lines once those privileges are revoked, and a row trigger refuses the owner role.
7. A `BEFORE INSERT` trigger on entries that reads the period row `FOR SHARE` refuses a closed period, a date outside the period, and a period of another company.
8. A close racing a post behaves in both orders. A close that starts while a post is uncommitted waits and then sees the posted entry. A post that starts while a close is uncommitted waits and then fails with "period is closed".
9. A trigger on the period table lets status go only from `open` to `closed`, with no other column changed, and refuses `DELETE`.
10. Composite foreign keys refuse a line whose account belongs to another association, whose fund is not the account's fund, or whose sub-ledger kind is not the account's. `CHECK` constraints refuse a receivable line without a unit, a cash line with a unit, and a zero amount.
11. 20,000 five-line entries, each checked early, took 7.8 seconds in one transaction, which is 0.39 ms each of database time. A trial balance by fund and account over 100,013 lines took 86 ms.
12. With a `line_count` column on the entry and both constraint triggers requiring the entry's number of lines to equal it, a balanced pair of lines added to an entry that was already committed is refused at `COMMIT`, before and after its month is closed, and an entry given fewer lines than it declares is refused.
13. That comparison must be `IS DISTINCT FROM`. With `<>`, lines added under one company and followed by a change of `app.company_id` before `COMMIT` were committed, because the trigger could see neither the entry nor the lines and compared a count with null. With `IS DISTINCT FROM` the same attempts are refused, and so is an entry off by one cent followed by the same change.

Fact 15 of the M0 parent still matters here: a pytest-django test runs inside a transaction that is rolled back, so a deferred trigger does not fire while the test's body runs unless the test runs `SET CONSTRAINTS ALL IMMEDIATE` or really commits. It does fire once at the end: Django's test teardown runs the deferred constraints before its rollback (`TestCase._fixture_teardown` calls `check_constraints()`), so a test that ends with an invalid entry still pending, outside a rolled-back savepoint, errors in teardown. An earlier version of this paragraph said the trigger never fires; child 2's build found otherwise (decision log 0013, item 2).

## Conventions shared by all four children

Everything under "Conventions shared by all three children" in `docs/specs/m0-foundations.md` still applies. In addition:

- A period is written `YYYY-MM` in payloads, URLs and JSON. In a payload its type is `Month`, defined once in `server/ledger/types.py` by child 2: the form `YYYY-MM` with a year from 2000 to 2099 and a month from 01 to 12.
- Stored line amounts are signed cents. In a payload a line is `{"account_id", "side": "debit" | "credit", "amount_cents": <positive integer>}`.
- An amount in a payload that must be above zero has the type `PositiveCents`, a strict integer from 1 to 10^12, defined once in `server/ledger/types.py` by child 2. An amount that may be zero uses the existing `Cents`.
- An account has a four-digit `code`, unique within its association, and a `role`, a fixed name the commands use to find it. Roles are unique within an association.
- Table names: `ledger_fund`, `ledger_account`, `ledger_period`, `journal_entry`, `journal_line`, `owner_charge`, `owner_payment`, `owner_application`, `vendor_bill`, `period_balance`.
- A row lock taken by a command to make callers wait their turn is `select_for_update(no_key=True)`, which is `FOR NO KEY UPDATE`. A plain `FOR UPDATE` on an association or a unit would also block every insert that references that row, and can deadlock with the close.
- Every table has `company_id`, the `tenant_isolation` policy with `FORCE ROW LEVEL SECURITY`, and composite foreign keys that include `company_id`. Every reference between two fenced tables has the two-column constraint `(company_id, <column>)` to `(company_id, id)` built by `same_company_fk` in `server/tenancy/rls.py`, which `test_same_company_fk_everywhere` (`server/tenancy/tests/test_fence.py:210`) requires for every Django foreign key. Where a child's table names a wider key, such as one that includes `association_id`, that constraint is added as well, not instead.
- A handler ends a call as `rejected_invalid` by raising `CommandError(<code>)`. Codes this milestone adds: `already_set_up`, `not_set_up`, `no_period`, `period_closed`, `unbalanced`, `subledger_account`, `not_reversible`, `already_reversed`, `wrong_association`, `not_expense_account`, `vendor_inactive`, `earlier_period_open`, `not_tied`. Over HTTP each of them answers 409, which `server/actions/api.py:28` gives every handler code other than `validation_error` (422) and `not_found` (404).
- Idempotency keys for world replay: `world:<seed>:<scale>:<command>:<event type>:<seq>`.

### The standard chart of accounts

`set_up_ledger` creates these 2 funds and 24 accounts for an association. Derived from the balance sheets of the statements in decision log 0010.

| Fund | Code | Role | Name | Type | Sub-ledger |
|---|---|---|---|---|---|
| operating | 1000 | `operating_cash` | Operating cash | asset | none |
| operating | 1200 | `assessments_receivable` | Assessments receivable | asset | owner |
| operating | 2000 | `operating_payable` | Accounts payable | liability | vendor |
| operating | 2100 | `prepaid_assessments` | Prepaid assessments | liability | owner |
| operating | 2900 | `due_to_reserve` | Due to (from) reserve fund | liability | none |
| operating | 3000 | `operating_fund_balance` | Operating fund balance | equity | none |
| operating | 4000 | `operating_assessment_revenue` | Assessments | revenue | none |
| operating | 6100 | `expense_landscaping` | Landscaping | expense | none |
| operating | 6110 | `expense_pool` | Pool | expense | none |
| operating | 6120 | `expense_janitorial` | Janitorial | expense | none |
| operating | 6130 | `expense_pest_control` | Pest control | expense | none |
| operating | 6200 | `expense_plumbing` | Plumbing | expense | none |
| operating | 6210 | `expense_electrical` | Electrical | expense | none |
| operating | 6220 | `expense_hvac` | Heating and cooling | expense | none |
| operating | 6230 | `expense_general_handyman` | General repairs | expense | none |
| operating | 6240 | `expense_tree_service` | Tree service | expense | none |
| reserve | 1500 | `reserve_cash` | Reserve cash | asset | none |
| reserve | 1900 | `due_from_operating` | Due from (to) operating fund | asset | none |
| reserve | 2500 | `reserve_payable` | Accounts payable, reserve | liability | vendor |
| reserve | 3500 | `reserve_fund_balance` | Replacement fund balance | equity | none |
| reserve | 4500 | `reserve_assessment_revenue` | Reserve assessments | revenue | none |
| reserve | 7100 | `expense_roofing` | Roofing | expense | none |
| reserve | 7200 | `expense_painting` | Painting | expense | none |
| reserve | 7300 | `expense_paving` | Paving | expense | none |

The twelve `expense_<trade>` roles are the twelve vendor trades. Roofing, painting and paving are paid from the reserve fund; the other nine from the operating fund.

## Shared files a child may change

`CLAUDE.md` says `server/actions/`, `server/tenancy/`, `db/init/` and every `migrations/` folder are owned by the founder. This spec is the founder's sign-off for exactly these changes and no others:

| File | Child | Change |
|---|---|---|
| `server/ledger/migrations/__init__.py`, `server/ledger/migrations/0001_initial.py` | 2 | Created. |
| `server/ledger/migrations/0002_owner_vendor.py` | 3 | Created. |
| `server/ledger/migrations/0003_period_balance.py` | 4 | Created. |
| `server/tenancy/migrations/0002_unit_association_key.py` | 2 | Created: `UNIQUE (company_id, association_id, id)` on `unit`, so a line's unit can be required to belong to the line's association. |
| The `vendor` table | 2 | `UNIQUE (company_id, id)` added to it from inside `server/ledger/migrations/0001_initial.py`. This table missed the key in M0 and a journal line's vendor needs it. The spec did not foresee it; the implementing agent added it and the founder accepted it where it is on 2026-11-24 (decision log 0013, item 1). |
| `server/homeagent/settings.py` | 2 | `"ledger"` added to `INSTALLED_APPS` after `"audit"`. |
| `server/homeagent/api.py` | 4 | The ledger's read router added. |
| `server/conftest.py` | 2, 3, 4 | `build_company` extended so that both test companies hold at least one row in every new table. |
| `server/tenancy/tests/test_fence.py` | 2, 3, 4 | New tables added to `FENCED_TABLES` with their row counts, and existing counts raised where `build_company` now runs more commands. New same-company references added where the test lists them. |
| `server/world/tests/loading.py:115` | 2, 3, 4 | `expected_counts()` lists every fenced table by name and `test_loader.py:109` compares it for exact equality with the tables that exist. Each new table is added to it with a count of 0, since the loader writes nothing to the ledger. The comparison stays exact. |
| `server/actions/tests/` | 2 | The three edits listed in child 2, which keep those tests about the 14 commands of `server/actions/commands/`. |
| `server/actions/tests/test_permissions.py` | 4 | `world/replay.py` added to the files allowed to build the system actor. |
| `web/src/api/commands.typecheck.ts` | 2, 3, 4 | One valid and one invalid call added per new command. |

A change to one of these tests may add rows, names and counts. It may not remove an assertion or make one weaker. One more kind of edit is allowed without being listed: an existing test that fails only because it names the fenced tables one by one may gain the new tables' names, with the counts the existing fixtures give them, and the edit is reported under rule 3. If a child cannot be built without any other change outside this table, the agent stops and reports it.

`CLAUDE.md` itself is changed only by the founder's session: the agent proposes text in the progress file.

## Known limits accepted for this slice

- A month cannot be reopened and a posted charge, payment or bill cannot be voided. A wrong document stays wrong until the corrections child.
- The sub-ledger tie between documents and journal lines is checked by commands, by the close and by tests. The database enforces only the structural half: a receivable or prepaid line always names a unit, and a payable line always names a vendor.
- That the two interfund accounts move together is checked by `post_entry` and by the close, not by the database.
- A payment already applied to a charge is never moved to another charge. If an older charge is billed afterwards, it waits for the next payment.
- The owner role can drop the ledger triggers, as it can drop the audit triggers. Only migrations and tests use it.
- Cash received sits in one operating cash account. There are no bank accounts yet.
- The operating fund's debt to the reserve fund grows every month, because nothing moves cash between them yet.
- Revenue and expense accounts are not closed into fund balances, because there is no year end yet.
- Only associations billed monthly close a month by replay at full scale. Quarterly and annual billing is covered by tests at small scale.

## Second slice: vendor payments and the bank (children 5 to 7)

Everything above still applies to children 5 to 7, with these additions and changes. The reasons are in `docs/decision-logs/0021`.

### Decisions made by the founder on 2026-11-25 (do not reopen)

| Decision | Choice |
|---|---|
| Who approves and who pays | One approval, by an admin, a manager or an accountant. An admin or an accountant pays, and may not be the person who approved that bill. |
| What paying does for now | Records a check or a bank transfer and posts it. A made-up bank in the synthetic world shows it clearing. No payment processor. |
| How much one payment covers | One bill, in full. |
| The made-up bank | Charges a monthly fee on the operating account and pays interest on the reserve account. The chart gains two accounts for them. |
| The reserve share | One transfer a month moves all that the operating fund owes the reserve fund, if the operating account has the cash. When it has only part of it, that part is moved and the rest stays owed; this reading is the session's. |
| Closing a month | A month does not close until every bank account of the association is reconciled for it. |
| Screens | A bills page with Approve and Pay, and a read-only reconciliation page. |
| Proof at full scale | `assoc-001`, January and February 2025. |
| The first agent | Agent 1, invoice coding, is built in this slice: Claude Opus 5.5 as a setting, plain-text emails, suggest only, an inbox page, up to 30 dollars of model calls during the build, and a bar of 95% right and at most 1% wrong on 500 approved test invoices. Its spec holds the detail. |

### Design decisions that follow

| Area | Decision |
|---|---|
| The world first | The generator grows before the ledger does (child 5), from a third random stream, so that nothing that exists today changes. The pinned hashes are re-recorded on purpose. |
| A bill's state | Not stored. A bill is open, approved or paid according to whether an approval row and a payment row exist. Every new table is append-only, like the journal. |
| Dates | An approval, like a payment, carries its own date in the books. A row's `created_at` is never used to decide what belongs to a month, because a replayed world is written long after the days it describes. |
| Money movement | `pay_vendor_bill` and `transfer_between_funds` set `moves_money`. For an agent they start at Suggest and are held to the spend cap, as M0 built it. No other command of this slice moves money. |
| Spending cash | `pay_vendor_bill` and `transfer_between_funds`, and only they, first lock the association row with `select_for_update(no_key=True)` and refuse an amount the account cannot spare: more than its balance on the entry's date or on any later date on which it has a line. Recording a fee the bank has already taken takes the same lock and is not refused. Two existing commands can still lower cash with no such check: `post_journal_entry`, which takes no lock, and `reverse_journal_entry`, which takes the lock and can reverse a general entry that brought cash in after that cash was spent. Both are entries a person makes by hand, and a person may still make them. An agent may not carry either out: from child 6 on, an agent can propose them and nothing more, whatever level is set, so that the cash check and the spend cap cannot be gone around by taking cash out through a general entry, such as the four lines of a transfer. A general entry still cannot touch a sub-ledger account, so it cannot pay a vendor. |
| The bank | One bank account stands behind each cash account. A statement is taken in whole, month by month, in order. A bank line is matched to the journal lines it accounts for; a match is never changed. |
| Rule 9 | For each bank account and month: the statement's closing balance equals the books' balance, less deposits in transit, plus outstanding payments. Child 7 states it in figures. It is exercised from child 7 on. |
| Who acts in the replay | Approvals, payments and transfers are run as the staff member the event names, so that "approver is not payer" is exercised by the world. Everything else stays with the system actor. |
| The oracle | Still computes every expected figure from `world.json` and `events.jsonl` alone, and now also the bank's side: statements, deposits in transit and outstanding payments. |

### Conventions added

- Table names: `vendor_bill_approval`, `vendor_payment` (child 6); `bank_account`, `bank_statement`, `bank_line`, `bank_match`, `bank_reconciliation` (child 7).
- Entry kinds: `vendor_payment` (child 6); `interfund_transfer`, `bank_item` (child 7). Each child's migration widens `journal_entry_kind_check`.
- The standard chart has 26 accounts from child 7 on: the 24 above, `expense_bank_fees` (operating, 6300) and `reserve_interest_income` (reserve, 4600).
- Error codes this slice adds, each answering 409: those listed in children 6 and 7.
- Idempotency keys for world replay keep the form `world:<seed>:<scale>:<command>:<event type>:<seq>`. Commands that are not one event (opening a bank account, the steps of `reconcile_month`) have the keys their child states.
- Acceptance criteria are numbered `L5-n`, `L6-n` and `L7-n`.
- Decision logs for the children's own choices: `0022`, `0023` and `0024`.

### Shared files

Each of the three children has its own table "Shared files this child may change" or "Files that follow". Those tables are the founder's sign-off for exactly those changes, in the same way as the table above, and the same rule holds: a change to an existing test may add rows, names and counts, and may not remove an assertion or make one weaker.

### Known limits that this slice ends, and those it adds

- Ends: cash sitting in one account with no bank behind it; the operating fund's debt to the reserve fund growing every month.
- Adds: a bank match cannot be undone; a bank account opens only on the ledger's first day, one per cash account; a fee on the reserve account and interest on the operating account are refused; an association with no bank account closes without a reconciliation; lags in the made-up bank are calendar days.

### Effort

| Child | Human team | Coding agents |
|---|---|---|
| 5 | 3.5 days | about 4 hours |
| 6 | 8 days | about 8.5 hours |
| 7 | 11.5 days | about 12 hours |
| Agent 1 | 10.5 days | about 11.5 hours, and up to 30 dollars of model calls |

These are estimates, not measurements.

## Third slice: budgets and statements, and the owner portal

Everything above still applies to child 8 and to the first piece of M3, with these additions. The reasons are in `docs/decision-logs/0026`.

### Decisions made by the founder on 2026-11-26 (do not reopen)

| Decision | Choice |
|---|---|
| What is built in parallel | Both pieces, each in its own worktree, while agent 1 is still being built. Neither uses anything from agent 1's branch or from the other's. |
| Statements | A balance sheet and an income statement by fund against the budget, owners' balances by age and vendors' bills by age, on screen only. |
| The made-up world's budget | A yearly budget for each association, in twelve equal months. |
| How an owner gets a login | A staff member makes an invite link and the owner sets their own password. |
| What an owner sees | The balance of each home they own, and the charges and payments behind it. |

### Conventions added

- Table names: `ledger_budget`, `ledger_budget_line` (child 8); `portal_user`, `portal_invite` (M3 piece 1).
- A figure of a statement, and an owner's balance, is a signed whole number of cents on its natural side. Journal lines in payloads and responses still carry a side and a positive amount.
- A fiscal year is named by its first month, written `YYYY-MM`.
- Error codes this slice adds, each answering 409: those listed in the two specs.
- Acceptance criteria are numbered `L8-n` and `P1-n`.
- Decision logs for the pieces' own choices: `0027` and `0028`. Agent 1's is `0025`.
- Progress files: `docs/progress/m1-child-8.md` and `docs/progress/m3.md`, one per branch, so that branches built at the same time do not edit one file.

### Shared files

Each of the two specs has its own table "Shared files this child may change" or "Shared files this piece may change". Those tables are the founder's sign-off for exactly those changes, and the same rule holds: a change to an existing test may add rows, names and counts, and may not remove an assertion or make one weaker. Where two branches add to the same file, each adds lines and leaves what is there in its place, and the founder's session resolves the overlap at merge.

### Known limits that this slice ends, and those it adds

- Ends: the trial balance being the only statement; nobody but staff being able to sign in.
- Adds: a budget cannot be changed once adopted and is entered only through the command; the fund balance is shown in three parts until a year can be closed; a vendor bill ages from its invoice date; an owner's link is handed over by a person, not sent; an owner cannot pay or change anything.

### Effort

| Piece | Human team | Coding agents |
|---|---|---|
| Child 8 | 12.5 days | about 13.5 hours |
| M3 piece 1 | 14.5 days | about 15 hours |

These are estimates, not measurements.

## Fourth slice: year end, governing documents and the board packet

Everything above still applies to child 9, to the first piece of M2 and to the second piece of M3, with these additions. The reasons are in `docs/decision-logs/0029`.

### Decisions made by the founder on 2026-11-26 (do not reopen)

| Decision | Choice |
|---|---|
| What is built in parallel | All three pieces, each in its own worktree. None uses anything from another's branch. |
| The proof that all 24 months close | For all 50 associations, in a check of its own, `make check-years`, run by the founder's session before it merges anything that touches the books. Not part of `make check`. |
| Governing documents | Written for every association of the world, saved in the database, with a staff page to read and search them. Not yet in the owner portal. |
| The board packet | Made for a closed month and saved as made; a newer version can be made and old ones stay. With a written note from a staff member. |

### Conventions added

- Table names: `ledger_fiscal_year_close` (child 9); `document`, `document_section` (M2 piece 1); `board_packet` (M3 piece 2).
- A journal entry has an eleventh kind, `year_end`. A line of such an entry counts, in a statement, as before the fiscal year it is dated in.
- Two more command packages: `documents.commands.` and `packets.commands.`.
- Error codes this slice adds, each answering 409: those listed in the three specs.
- Acceptance criteria are numbered `L9-n`, `D1-n` and `P2-n`.
- Decision logs for the pieces' own choices: `0030`, `0031` and `0032`.
- Progress files: `docs/progress/m1-child-9.md`, `docs/progress/m2.md` and `docs/progress/m3-piece-2.md`, one per branch.

### Shared files

Each of the three specs has its own table of shared files it may change. Those tables are the founder's sign-off for exactly those changes, and the same rule holds: a change to an existing test may add rows, names and counts, and may not remove an assertion or make one weaker. All three add a command to the fixture and so raise the same two counts in `server/tenancy/tests/test_fence.py`; each states its own count from the 37 and 39 of `main`, and the founder's session adds them up when it merges. Where two branches add to the same file, each adds lines and leaves what is there in its place.

### Known limits that this slice ends, and those it adds

- Ends: a ledger having twelve months and no more; revenue and expenses never being carried into the fund balances; the world having no written rules; nothing saying what a board was given for a month.
- Adds: a closed year cannot be reopened; a year is opened and closed through commands, with no page; a document cannot be changed once recorded and is recorded only through the command; the world's documents are made up and follow no state's law; a packet holds money only and is printed from the browser.

### Effort

| Piece | Human team | Coding agents |
|---|---|---|
| Child 9 | 13.5 days | about 14.5 hours |
| M2 piece 1 | 16 days | about 16.5 hours |
| M3 piece 2 | 12.5 days | about 13 hours |

These are estimates, not measurements.

## Rules for the implementing agent

Rules 1 to 6 of `docs/specs/m0-foundations.md` apply unchanged. In addition:

7. A ledger test that fails blocks the merge. Never weaken, skip or delete a test of a ledger rule to get a change through.
8. `mypy --strict` and ruff with the repository's rules must pass with no rule disabled and no suppression pragma added. A migration that Django generates has lists for `dependencies` and `operations`; change them to tuples by hand.
9. Act only on your own Compose project's containers, images and volumes. Never run `docker system prune`, `docker builder prune`, `docker volume prune` or `docker image prune`. For a from-scratch build use `docker compose --profile tools build --no-cache`.
10. Do not merge, push, open a pull request or change git configuration. Commit to your own branch in small logical commits, each message ending with `Co-Authored-By: Claude <noreply@anthropic.com>`.
11. Keep `docs/progress/m1.md` up to date: one line per finished step, and a "Deviations" list per child.
12. After the tests pass, break your own code on purpose in at least ten places, confirm a test fails each time, restore, and report how many you tried and any that no test caught.

## Rollback Plan

Nothing is deployed and there is no real data. Each child is one `--no-ff` merge into `main`; to undo a child, revert its merge commit. Reverting child 1 restores the generator, its parameters, its tests and the amended document; worlds already generated under `var/` are ignored files and are not restored, so they must be regenerated with `make world`. Children 2 to 4 add tables through new migrations; `make reset` discards the database volume.

## Effort Estimate

| Child | Human team | Coding agents |
|---|---|---|
| 1 | 2 days | about 3 hours |
| 2 | 6 days | about 6 hours |
| 3 | 6 days | about 6 hours |
| 4 | 5 days | about 6 hours |

Total: about 19 working days for a human team, about 21 hours with coding agents, plus the founder's review of each child. These are estimates, not measurements.

## Out of Scope for this slice

- Everything in the "Later children" table.
- Special assessments, fines, interest income, owner refunds, security deposits, income taxes.
- Any command that pays money out or moves it between bank accounts.
- A job queue, hosting, and model calls of any kind.
- Screens that change the ledger. The one page is read-only.
- Replaying events for more than the associations and months each child names.
- Limiting a manager to assigned associations.

## Related

- `docs/plans/2026-11-23-agent-first-hoa-platform.md`: the approved plan. This spec starts its milestone M1.
- `docs/decision-logs/0010`: the ledger rules checked against published statements.
- `docs/decision-logs/0011`: the design decisions above and their reasons.
- `docs/decision-logs/0021`: the second slice's decisions and their reasons.
- `docs/specs/m0-foundations.md` and its three children: what this builds on.
- `CLAUDE.md`: design rules, ledger rules and how work is split.
