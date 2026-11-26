# M1 child 6: vendor payments, version 1

Parent: `docs/specs/m1-ledger.md`. Branch: `m1-6-vendor-payments`. Depends on child 5 merged.

## Context

A vendor's invoice can be recorded, and then nothing more can happen to it. This child lets a person approve a bill and a second person pay it. Paying is the first command in the product that moves money, so it is the first to use the spend cap and the "suggest" level that M0 built for agents. It also adds the first page on which a person changes something.

Paying here means recording a check or a bank transfer and posting it to the books. No real money moves: there is no payment processor yet, and the made-up bank of child 5 is what later shows the payment clearing.

## Current State

Verified 2026-11-25 on `main` at `f310090`, to be re-read on the merged code before starting:

- `vendor_bill` (`server/ledger/models.py:339`) has no approval, payment or status. It is append-only: the app role has `SELECT, INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role (`server/ledger/migrations/0002_owner_vendor.py:96`). So a bill's state cannot be a column on the bill.
- `record_vendor_invoice` posts a `vendor_invoice` entry: debit the expense account, credit `operating_payable` or `reserve_payable` for the vendor.
- `vendor_ledger_problems` (`server/ledger/checks.py:156`) requires each vendor's payable lines to equal minus its bills. `document_link_problems` reports any line on a sub-ledger account whose entry is not of a document kind (`checks.py:506`), and the database's `journal_entry_kind_check` allows seven kinds (`server/ledger/models.py:25`).
- `Command.moves_money` and `Command.amount_cents` exist (`server/actions/registry.py:70`). They are used for agents only: an agent's call above the spend cap ends `held_over_cap`, and with no cap row the cap is zero (`server/actions/execute.py:149`). The only command that sets `moves_money` is `test_spend`, registered under testing only. `test_spend_cap_refuses_commands_that_move_no_money` asserts `money_movers == ["test_spend"]` (`server/actions/tests/test_payloads.py:294`), and `test_registry_holds_exactly_the_ledger_commands` asserts `moves_money is False` for every ledger command (`server/ledger/tests/test_registry.py:57`).
- A handler knows who is calling from `ctx.actor.type` and `ctx.actor.id` (`server/actions/actor.py:17`). When a staff member approves an agent's proposal, the stored command's handler runs with that staff member as the actor (`server/actions/commands/approve_proposal.py:116`).
- `reverse_journal_entry` locks the association row with `select_for_update(no_key=True)` (`server/ledger/commands/reverse_journal_entry.py:71`). Rows of an append-only table cannot be locked by the app role, which has no `UPDATE` privilege on them.
- No screen calls a command. There is no `useMutation` in `web/src`, no helper that makes an idempotency key, and the signed-in user's role is held only inside `App.tsx` (`web/src/App.tsx:28`).
- `replay_events` runs every command as the system actor (`server/world/replay.py:283`). The oracle computes `operating_cash` as opening cash plus owner payments (`server/world/oracle.py:122`).
- After child 5, `events.jsonl` has `vendor_bill_approved` and `vendor_payment_issued` events, which the replay passes over. For `assoc-001` in January 2025 there are 37 approvals and 21 payments.

## Decisions made by the founder on 2026-11-25

| Decision | Choice |
|---|---|
| Who approves | One approval, by an admin, a manager or an accountant. |
| Who pays | An admin or an accountant, who is not the person who approved that bill. |
| What paying does for now | Records the payment and posts it. The made-up bank clears it. No processor. |
| How much one payment covers | One bill, in full. |
| Screens | A bills page with Approve and Pay. |

## Proposed Change

Two tables, two commands, one new kind of entry, one read endpoint, one page, and the replay and oracle extended to approvals and payments.

### Tables

In `server/ledger/migrations/0004_vendor_payments.py`. Same base columns, fence, `UNIQUE (company_id, id)` and two-column same-company constraints as the other ledger tables. Both are append-only like `vendor_bill`. The migration also adds `UNIQUE (company_id, association_id, id)` to `vendor_bill`, and `vendor_payment` to the kinds `journal_entry_kind_check` allows.

**`vendor_bill_approval`**: someone approved a bill for payment.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `bill_id` | uuid | `(company_id, association_id, bill_id)` references `vendor_bill` |
| `approved_on` | date | the day the approval counts from; not before the bill's `invoice_date` |
| `approved_by_type` | text | `staff`, `agent` or `system` |
| `approved_by_id` | uuid | null exactly when the type is `system` |

Unique: `(company_id, bill_id)`. `approved_on` is the approval's date in the books, the way `paid_date` is a payment's. `created_at` only says when the row was written, which for a replayed world is long after the day it describes.

**`vendor_payment`**: a bill was paid.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `bill_id` | uuid | as above |
| `vendor_id` | uuid | same-company reference to `vendor` |
| `paid_date` | date | |
| `amount_cents` | bigint | above zero |
| `method` | text | `check` or `ach` |
| `check_number` | bigint | 1 to 999,999,999 when the method is `check`, otherwise null |
| `reference` | text | 1 to 100 characters when the method is `ach`, otherwise null |
| `cash_account_id` | uuid | `(company_id, association_id, cash_account_id)` references `ledger_account` |
| `entry_id` | uuid | the payment entry; `(company_id, association_id, entry_id)` references `journal_entry` |
| `paid_by_type`, `paid_by_id` | text, uuid | as for the approval |

Unique: `(company_id, bill_id)`, `(company_id, cash_account_id, check_number)` and `(company_id, cash_account_id, reference)`. A null does not collide with a null.

A bill is `open` with no approval, `approved` with an approval and no payment, and `paid` with a payment. Nothing stores that word.

### Commands

In `server/ledger/commands/`. `association_of` returns the bill's association.

**`approve_vendor_bill`**: roles `admin`, `manager`, `accountant`. Does not set `moves_money`.

Payload: `{bill_id, approved_on: IsoDate | None = None}`. The field may be left out. Left out or null, it means the database's current date. It first locks the bill's association row with `select_for_update(no_key=True)`, so that two approvals of one bill take turns and the second finds the first. `already_approved` if the bill has an approval. `approved_before_invoice` if `approved_on` is before the bill's `invoice_date`. Otherwise insert the approval with the caller as `approved_by`. A bill may be approved whatever the state of its month: an approval posts nothing. Result: `{approval_id, approved_on}`.

**`pay_vendor_bill`**: roles `admin`, `accountant`. Sets `moves_money = True`, and `amount_cents(payload)` returns the payload's `amount_cents`.

Payload: `{bill_id, paid_date: IsoDate, amount_cents: PositiveCents, method: "check" | "ach", check_number: int | None, reference: Text | None}`. A `check` needs a `check_number` from 1 to 999,999,999 and no `reference`. An `ach` needs a `reference` of 1 to 100 characters and no `check_number`. Anything else ends `validation_error`.

1. Lock the bill's association row with `select_for_update(no_key=True)`. Every command that takes cash out of an association's account takes this lock first, so two of them never spend the same cash.
2. `not_approved` if the bill has no approval. `already_paid` if it has a payment.
3. `same_person` if the caller is the approver: the same actor type and the same actor id. For two calls by the system actor the ids are both null and count as the same.
4. `amount_mismatch` if `amount_cents` is not the bill's amount.
5. `paid_before_approval` if `paid_date` is before the approval's `approved_on`. Since an approval is never before its invoice, a payment is then never before its invoice either.
6. The cash account is `operating_cash` or `reserve_cash`, whichever is in the fund of the bill's expense account. `insufficient_cash` unless the account can spare `amount_cents` from `paid_date` on, by the rule under "Cash that can be spared" below.
7. Post one `vendor_payment` entry dated `paid_date`, memo "Payment of invoice <invoice_number>": debit the payable account of that fund for the bill's vendor, credit the cash account, both for `amount_cents`.
8. Insert the payment with the entry's id. A check number or a reference already used on that cash account ends `duplicate`, and nothing is kept.

Result: `{payment_id, entry_id}`.

**Cash that can be spared.** Entries can be dated in any open month, so a balance on one date says nothing about later dates. With 100 in the account, a payment of 80 dated the 20th and then one of 80 dated the 10th would each find 100 on its own date and leave the account at minus 60 on the 20th. So the rule looks forward. An account can spare `A` from date `D` on when its balance over the lines dated on or before `D` is at least `A`, and so is its balance as of every later date on which it has a line. `server/ledger/cash.py` holds this as one function, `can_spare(account, from_date, amount_cents)`, which child 7 uses as well. It is called only while the association lock of step 1 is held.

For an agent the action layer already decides before the handler runs: at the default level the call ends `proposed`; at Auto, a payment above the agent's cap for this command ends `held_over_cap`. When a staff member approves such a proposal, the handler runs as that staff member, so rule 3 compares that person with the bill's approver.

### General entries by agents

`post_journal_entry` refuses a line on a sub-ledger account (`subledger_account`), so it cannot touch a payable and cannot write a vendor payment; that stays as it is. It can still take cash out in two ways, with no cash check and no spend cap: an entry that credits cash against an expense, and the four lines of a transfer between the funds, none of which is on a sub-ledger account. `reverse_journal_entry` can take cash out by reversing a general entry that brought it in. A person with the right role may do these. An agent may not carry them out: it could go around the limits this child and the next put on money.

- `Command` gains a class attribute, `agent_may_execute`, true by default. The two commands set it to false.
- `set_autonomy_level` refuses the level `auto` for a command whose `agent_may_execute` is false. The refusal is a payload validation error, `level_not_allowed`, made by a validator on the payload beside `agent_command_name` (`server/actions/commands/set_autonomy_level.py:27`). `off` and `suggest` are accepted.
- In `execute`, for an agent and such a command, a stored level of `auto` is read as `suggest` (`server/actions/execute.py:143`). So a row written before this child, or by raw SQL, cannot carry one out either.
- An agent can therefore still propose a general entry or a reversal, and a staff member who approves the proposal makes it under their own name.

New error codes, each answering 409 over HTTP: `already_approved`, `approved_before_invoice`, `not_approved`, `already_paid`, `same_person`, `amount_mismatch`, `paid_before_approval`, `insufficient_cash`.

### Checks

`server/ledger/checks.py` changes in two places. A payment is in scope if its `paid_date <= T`, and an approval if its `approved_on <= T`.

- `vendor_ledger_problems`: for every vendor and each payable account, the lines dated by `as_of` sum to the payments of that vendor from that fund's cash account dated by then, less the bills of that vendor in that fund dated by then.
- `document_link_problems` gains the kind `vendor_payment`, which joins `DOCUMENT_KINDS`:
  - **`vendor_payment` entry.** Exactly one payment points at it, and `entry_date` equals the payment's `paid_date`. Its lines are exactly a debit of the payment's `amount_cents` on the payable account of the fund of the bill's expense account, for the bill's vendor, and a credit of the same amount on the payment's `cash_account_id`.
  - **Every payment** points at a `vendor_payment` entry dated its `paid_date`, of its association. Its `vendor_id` is its bill's vendor and its `amount_cents` its bill's amount. Its cash account is the cash account of the fund of its bill's expense account. Its bill has an approval whose `approved_on` is not after the payment's `paid_date`, and the approver is not the payer.
  - **Every approval** has an `approved_on` that is not before its bill's `invoice_date`.

### Reading

`GET /api/associations/{association_id}/bills` in `server/ledger/api.py`. A staff session is needed; every role may read. Query: `status` (`open`, `approved`, `paid`; absent means all), `cursor`, `limit` (default 50, from 1 to 200), as `GET /api/associations` does it (`server/tenancy/api.py:28`). Order: `invoice_date` descending, then `id` descending. An association that is not visible or has no ledger answers 404 `{"detail": "not found"}`.

```
{"items": [{"id", "vendor": {"id", "name"}, "invoice_number", "invoice_date", "description",
            "amount_cents", "fund": "operating" | "reserve", "status": "open" | "approved" | "paid",
            "approval": null | {"approved_on", "by": {"type", "id", "email"}},
            "payment": null | {"paid_date", "method", "check_number", "reference", "by": {"type", "id", "email"}}}],
 "next_cursor": null | "<opaque>"}
```

`email` is the staff member's email, and null for an agent or the system actor.

### The page

Route `/associations/:associationId/bills`, component `web/src/pages/Bills.tsx`. On the associations page the "Ledger" cell of each row holds two links, "Trial balance" and "Bills", with the text " · " between them.

- A table: Invoice date, Vendor, Invoice number, Description, Fund, Amount, Status, and a last column with the action. A `<select>` labelled "Status" with All, Open, Approved and Paid sets `?status=`. "Load more" appends the next page.
- An open bill shows a button "Approve" to an admin, a manager or an accountant. It opens a form in that row with one field, "Approved on", a date that may be left empty, and a button "Record approval", which calls `approve_vendor_bill` with that date, or with no `approved_on` when the field is empty, so that the approval is dated today by the database. The date matters: a bill cannot be paid on a day before its approval, so a bill approved today cannot be paid with a date in a month of the past.
- An approved bill shows a button "Pay" to an admin or an accountant. It opens a form in that row: "Paid on" (a date, required, no default), "Method" (Check or Bank transfer), and "Check number" or "Reference" according to the method. "Record payment" calls `pay_vendor_bill` with the bill's amount. "Cancel" closes the form.
- A read-only user sees no button.
- After a command ends `executed`, the list is fetched again.
- A refusal is shown in that row with `role="alert"`:

| Answer | Message |
|---|---|
| 409 `same_person` | The person who approved a bill cannot pay it. |
| 409 `insufficient_cash` | The account does not hold enough cash on that date. |
| 409 `period_closed` | That month is closed. |
| 409 `no_period` | The books have no month for that date. |
| 409 `paid_before_approval` | A bill cannot be paid before the day it was approved. |
| 409 `approved_before_invoice` | A bill cannot be approved before its invoice date. |
| 409 `duplicate` | That check number or reference has already been used. |
| 409 `already_approved`, `already_paid`, `not_approved` | This bill has changed. The list has been refreshed. (and the list is fetched again) |
| 403 | Your role cannot do this. |
| anything else | Could not save. Try again. |

- An idempotency key belongs to one submitted payload of one action. `web/src/idempotency.ts` exports `keyFor(scope, payload)`, where the scope is the signed-in user's id, the command's name and the row's id. For each scope it keeps the last payload submitted and the key made for it with `crypto.randomUUID()`; given the same payload again for that scope it returns the same key, and given any other payload it makes a new key. What it keeps lives as long as the page is open and is not lost when the list is fetched again. A submission for another row, another command or another user never changes it. So a retry of an identical submission reuses its key, and the server answers with the stored result if the first attempt had in fact succeeded. An edited form is a different payload and gets a new key.
- When a request ends with no answer, because the connection failed or timed out, the result is not known. The row shows "The result is not known. The list has been refreshed." with `role="alert"`, and the list is fetched again before anything else can be submitted for that row. If the bill now shows the action done, the form closes. If not, the person may submit again, edited or not.
- The signed-in user comes from a hook `useSession()` in `web/src/session.ts`, which reads the `["session"]` query that `App.tsx` already fills. `App.tsx` uses the same hook.
- Money is formatted with `formatCents` from `web/src/money.ts`.

### Replay, oracle and `verify_ledger`

- `replay_events` gains two rows. Both run as the staff member the event names, found through `id-map.json` and built with `Actor.for_staff`, not as the system actor:

| Event | Command | Payload |
|---|---|---|
| `vendor_bill_approved` | `approve_vendor_bill` | `bill_id`: the bill of that vendor and invoice number; `approved_on` = `date`; run as `approved_by` |
| `vendor_payment_issued` | `pay_vendor_bill` | `bill_id`; `paid_date` = `date`; `amount_cents`; `method`; `check_number`; `reference`; run as `paid_by` |

  A bill that cannot be found, or a staff key that is not in the id map, prints the event type and `seq` and exits 1 with the batch rolled back. Idempotency keys keep the form `world:<seed>:<scale>:<command>:<event type>:<seq>`.
- `server/world/oracle.py`: `Expected` gains `approvals`, a sorted list of `(vendor key, invoice_number, date, approved_by)`, and `vendor_payments`, a sorted list of `(vendor key, invoice_number, date, amount_cents, method, check_number, reference, account, paid_by)`. In `balances`, each cash role is lowered and each payable role raised by the payments from that account. `vendor_payables` becomes each vendor's invoices less its payments. The oracle still imports nothing from `ledger`, `actions` or `django.db`.
- `verify_ledger` compares the two new lists with the `vendor_bill_approval` rows whose `approved_on`, and the `vendor_payment` rows whose `paid_date`, is on or before the period's last day, with each key turned into its id. So a month that was verified still verifies after later months are replayed. The count its two flags require becomes one more than the oracle's charges, owner payments, bills, approvals and vendor payments together.

The reserve transfer, the bank lines and the statements are still passed over. Until child 7 the ledger's reserve cash therefore lacks the transfers the world made. In the months this child replays that changes no outcome: every association opens with at least twelve months of reserve income in cash.

### Fixture

`build_company` approves the first association's existing bill as the system actor with `approved_on` 2025-02-01 and pays it as the admin on 2025-02-05 by check 1001, so that both new tables hold a row for both test companies. The payment is dated in February so that no January balance changes. `FENCED_TABLES` gains the two tables and the counts that rise. `expected_counts()` in `server/world/tests/loading.py` gains the two tables with 0.

A test of children 2 to 4 that fails only because it reads the first association's balances or counts its entries on or after 2025-02-05 may be changed only so that it reads as of 2025-02-04, or builds its own books. Every assertion stays, and each edit is reported under rule 3.

### What the founder should see

If the build follows this spec, the trial balance of `assoc-001` for January 2025 is the table below. It was computed on 2026-11-25 by the prototype named in child 5. The oracle is the authority; a difference from this table is reported, not hidden.

| Fund | Account | Debit | Credit |
|---|---|---|---|
| operating | 1000 Operating cash | 276,698.34 | |
| operating | 1200 Assessments receivable | 1,388.00 | |
| operating | 2000 Accounts payable | | 35,005.70 |
| operating | 2100 Prepaid assessments | | 68,706.00 |
| operating | 2900 Due to (from) reserve fund | | 23,596.00 |
| operating | 3000 Operating fund balance | | 141,576.00 |
| operating | 4000 Assessments | | 70,788.00 |
| operating | 6100 to 6240, nine expense accounts | 61,585.36 | |
| operating | **Total** | **339,671.70** | **339,671.70** |
| reserve | 1500 Reserve cash | 784,424.94 | |
| reserve | 1900 Due from (to) operating fund | 23,596.00 | |
| reserve | 2500 Accounts payable, reserve | | 5,092.41 |
| reserve | 3500 Replacement fund balance | | 802,264.00 |
| reserve | 4500 Reserve assessments | | 23,596.00 |
| reserve | 7300 Paving | 22,931.47 | |
| reserve | **Total** | **830,952.41** | **830,952.41** |

Of the month's 42 bills, 37 are approved and 21 paid: 19 from the operating account for 26,579.66 and 2 from the reserve account for 17,839.06, by 11 checks (1001 to 1010 and 5001) and 10 bank transfers. 19 vendors are still owed, 40,098.11 in all. The replay issues 839 commands.

## Acceptance Criteria

Approving and paying.

- **L6-1.** `approve_vendor_bill` on an open bill ends `executed` and stores who approved it and on what date: the given `approved_on`, or the database's current date when the field is left out and when it is null. A second call ends `rejected_invalid / already_approved`, and an `approved_on` of the day before the invoice date ends `approved_before_invoice`. Each changes nothing.
- **L6-2.** `pay_vendor_bill` on an approved operating bill of 12,500 cents posts one entry of two lines, a debit of 12,500 on `operating_payable` for the vendor and a credit of 12,500 on `operating_cash`, and the payment row links to it. On a reserve bill the two accounts are `reserve_payable` and `reserve_cash`. Each entry balances inside one fund.
- **L6-3.** Each refusal ends with its code and changes nothing: `not_approved`; `already_paid`; `same_person` when the approver pays; `amount_mismatch` for one cent more or less; `paid_before_approval` for the day before `approved_on`; `insufficient_cash` when the account holds one cent less than the bill on `paid_date`, and `executed` when it holds exactly the amount; `period_closed` and `no_period` from the entry's month; `duplicate` for a check number, and for a reference, already used on that cash account. The same check number on the other fund's cash account is accepted.
- **L6-3a.** Backdating. An operating account holds 100 from the 1st of an open month. A payment of 80 dated the 20th ends `executed`. A payment of 80 for another bill dated the 10th ends `insufficient_cash`, although the balance on the 10th is 100: the 20th would go to minus 60. A payment of 20 dated the 10th ends `executed`, which leaves 80 on the 10th and nothing on the 20th. After an owner payment of 60 is received on the 15th, a vendor payment of 61 dated the 10th ends `insufficient_cash` and one of 60 ends `executed`.
- **L6-4.** Payload rules: a check with a reference, a check with no number, an ACH payment with a check number, an ACH payment with no reference, a check number of 0 or of 1,000,000,000, an amount of 0, and a float amount each end `validation_error`.
- **L6-5.** Roles. `approve_vendor_bill`: `admin`, `manager` and `accountant` get `executed`; `read_only` gets `denied_permission`. `pay_vendor_bill`: `admin` and `accountant` get `executed`; `manager` and `read_only` get `denied_permission`.
- **L6-6.** Agents. At the default level an agent's `pay_vendor_bill` ends `proposed` and nothing is posted. Set to Auto with a cap of 10,000 cents, a payment of 10,000 ends `executed` and one of 10,001 ends `held_over_cap` with nothing posted. Set to Auto with no cap, any payment ends `held_over_cap`. When a staff member approves a held or proposed payment, it is posted with that staff member as `paid_by`; when that staff member is the bill's approver, the approval of the proposal ends `same_person` and nothing is posted.
- **L6-7.** `set_spend_cap` accepts `pay_vendor_bill` and still refuses a command that moves no money.
- **L6-7a.** `set_autonomy_level` with `auto` for `post_journal_entry` and for `reverse_journal_entry` ends `validation_error` and stores nothing; with `suggest` and with `off` it ends `executed`. With an `autonomy_setting` row of `auto` for `post_journal_entry` inserted by raw SQL, an agent's entry of the four lines of a transfer ends `proposed` and nothing is posted. A staff member with the role still posts the same entry.
- **L6-8.** Two `approve_vendor_bill` calls for one bill at the same time, in two real connections: one ends `executed` and the other `already_approved`, never `duplicate`. Two `pay_vendor_bill` calls for one bill at the same time: one ends `executed` and the other `already_paid`. Two calls for two bills of one association that together exceed the cash, at the same time: one ends `executed` and the other `insufficient_cash`.
- **L6-9.** A replayed call returns the stored result and posts nothing more.

Ties and the database.

- **L6-10.** After the fixture's commands and after every scenario above, the four check functions return no problem for every date from the earliest entry to the latest. A bill paid in a later month than it was invoiced shows the vendor owed at the end of the first month and not owed at the end of the second.
- **L6-11.** Each new rule is able to fail, by rows the database accepts: a payment row inserted with no lines behind it, pointing at an existing entry (`vendor_ledger_problems`); two payments of equal amount to two vendors, each pointing at the other's entry (`document_link_problems`); a payment whose cash account is the other fund's (`document_link_problems`); a payment of a bill that has no approval (`document_link_problems`); a payment dated before its approval (`document_link_problems`); an approval dated before its invoice (`document_link_problems`); a payment whose payer is its bill's approver (`document_link_problems`).
- **L6-12.** Property: for any generated sequence of `record_vendor_invoice`, `approve_vendor_bill`, `pay_vendor_bill`, `bill_assessment` and `record_owner_payment` calls on three units and two vendors, with dates in any order inside the open periods, every fund's total is zero and the four checks return no problem as of every month end, whichever calls were refused.
- **L6-13.** Both tables refuse `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role, and are fenced. A second approval or a second payment of one bill inserted by raw SQL is refused by the database. A payment naming a bill of another association is refused.
- **L6-14.** `close_period` ends `not_tied` for a month that holds any one of the seven kinds of damage of L6-11, each tried.

Reading and the page.

- **L6-15.** The bills endpoint lists an association's bills newest first with the status, approval and payment of each, filters by `status`, pages with `cursor`, answers 401 without a session, 404 for another company's association and for one with no ledger, and 422 for an unknown status. All four roles can read it.
- **L6-16.** The approval form sends the date entered, and no `approved_on` when it is left empty. The page shows Approve only on open bills and only to the three roles that may approve, Pay only on approved bills and only to the two roles that may pay, and no button to a read-only user. Approving calls the command once and refreshes the list. The pay form sends the bill's amount, the date and the method's field. Each refusal in the table above shows its message. A retry with the same form values sends the same idempotency key; an edited form sends a new one; a submission for another row in between does not change the first row's key; approving and rejecting, or the same action by another signed-in user, never share a key. When the answer to a payment is lost and the payment had in fact been recorded, the row shows that the result is not known, the list is fetched again, the bill shows Paid, the form is gone, and nothing is submitted a second time. When the payment had not been recorded, the bill still shows Approved and the same form values, submitted again, go out under the same key.

Replay, oracle and the browser.

- **L6-17.** At small scale, for each of the three associations: `replay_events` through 2025-01-31, `close_month` for 2025-01, then `verify_ledger`, all exit 0, with every approval and payment of the month recorded by the staff member the event names and on the event's date. A second replay executes nothing. After February is replayed as well, `verify_ledger` for January still exits 0.
- **L6-18.** `verify_ledger` exits 1 when a payment's `account` is changed in a copy of `events.jsonl` after the replay, and when two vendors' ids are exchanged in a copy of `id-map.json` before the replay and the true file is used to verify.
- **L6-19.** `scripts/check_month_close.sh`, unchanged, exits 0: `assoc-001` closes January 2025, the oracle agrees with every account to the cent and with the table above, the first replay issues 839 commands in under 30 seconds, and the second replays all 839.
- **L6-20.** Playwright, against that database. The test reads `replay-report.json` for the latest `through` of `assoc-001`, call it `T`, and `events.jsonl`, and names one bill of `assoc-001` by invoice number: the invoice with the lowest `seq` dated on or before `T` that has no `vendor_bill_approved` dated on or before `T`. It finds the row by its invoice number, pressing "Load more" until the row is shown. As `manager1@example.com`: the bill is Open; approve it with "Approved on" set to the first day of the month after `T`; it is Approved; no Pay button is shown on any row. As `accountant1@example.com`: the same bill is Approved; pay it by bank transfer, dated the third day of the month after `T`, with a reference the test makes unique; it is Paid. So one bill goes from open to paid on the page, through two people, with both dates in an open month.
- **L6-21.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **L6-22.** No degradation of existing functionality: `make check` exits 0 from a clean state. After this child merges, `make check` exits 0 on `main`.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Integration, commands | L6-1 to L6-7 and L6-9, in process and over HTTP | +24 |
| Integration, checks | L6-10, L6-11, L6-14 | +9 |
| Integration, database | L6-13 | +4 |
| Property | L6-12 with Hypothesis, 100 examples | +1 |
| Real commit | L6-8, three cases | +3 |
| Integration, API | L6-15 | +6 |
| Integration, replay | L6-17, L6-18, and the oracle on a hand-written world with one approval and one payment | +6 |
| Vitest | L6-16 | +12 |
| Script | `scripts/check_month_close.sh` (L6-19) | +0, changed figures |
| E2E | `web/e2e/bills.spec.ts` (L6-20) | +1 |
| Type check | Two commands added to `web/src/api/commands.typecheck.ts` | +2 calls each |

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_pay_vendor_bill_entry` | paying a bill takes the amount out of the right fund's cash and off what the vendor is owed | a line's account, side or amount differs, or the entry crosses funds | one bill in each fund |
| `test_approver_cannot_pay` | no one person can both approve and pay a bill | the approver's payment is posted, as staff, through an agent's proposal, or as the system actor twice | two staff members of one company |
| `test_payment_never_exceeds_cash` | a payment is refused when the account cannot spare the money on its date or on any later date | a payment one cent above the balance is posted, one equal to it is refused, or a backdated payment takes money a later-dated payment already used | the balance is the books', not a bank's |
| `test_agent_payment_is_held_to_level_and_cap` | an agent pays only at Auto and only up to its cap | an agent's payment posts at the default level, above the cap, or with no cap set | one agent, one association |
| `test_agent_cannot_post_general_entries` | an agent cannot go around the cash check and the cap by taking cash out through a general entry, a transfer's four lines among them, or through a reversal | `auto` is accepted for either command, or an agent's general entry or reversal is posted at any level | one agent; the stored `auto` row is written by raw SQL |
| `test_concurrent_payments` | two payments at once cannot pay one bill twice or spend the same cash | both calls post | two connections on one machine |
| `test_vendor_ledger_ties_with_payments` | what each vendor is owed agrees with the journal after any sequence of invoices, approvals and payments | a check reports a problem or a fund is out of balance | three units, two vendors, generated data |
| `test_checks_catch_broken_payments` | each new rule is able to fail, including when every total still agrees | a deliberately broken payment or approval passes | seven kinds of damage only |
| `test_bills_page_actions` | a person sees only the actions their role may take, and a refusal is explained | a button shows to the wrong role or on the wrong status, or a refusal shows no message | requests are stubbed |
| `test_small_world_payments_agree` | approvals and payments replayed for a month agree with an independent calculation, bill by bill and vendor by vendor, with the right person recorded | any document, balance or staff member differs from the oracle | seed 1, small scale, January 2025 only |
| `web/e2e/bills.spec.ts` | a manager can approve and an accountant can pay a bill in a real browser | any step of L6-20 fails | Chromium only; one bill each |

## Shared files this child may change

On top of the parent's table, and reported under rule 3:

| File | Change |
|---|---|
| `server/ledger/migrations/0004_vendor_payments.py` | Created. |
| `server/actions/tests/test_payloads.py:294` | `money_movers` also holds `pay_vendor_bill`. |
| `server/actions/registry.py`, `server/actions/execute.py`, `server/actions/commands/set_autonomy_level.py`, `server/ledger/commands/post_journal_entry.py`, `reverse_journal_entry.py` | `agent_may_execute` and its two uses, as under "General entries by agents", and nothing else. No existing test sets `auto` for either command. |
| `server/ledger/tests/test_registry.py` | `LEDGER_ROLE_TABLE` and `CROSS_COMPANY` gain the two commands; the assertion that no ledger command moves money becomes a table of which do. |
| `server/ledger/tests/test_checks.py` | `DAMAGE` and its count gain the seven kinds of L6-11. |
| `server/conftest.py`, `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py` | The fixture and counts above. |
| `server/world/tests/test_replay.py`, `test_oracle.py`, `replaying.py` | Expected counts and lists extended to approvals and payments. `MONEY_TYPES` in `server/world/tests/replaying.py:21`, from which the replay tests work out how many commands a replay issues and under which keys, gains the two event types. `server/world/tests/test_replay.py:218` requires every journal entry of a replay to be the system actor's. That stays true of every entry of the five kinds that exist today, and is asserted for them by kind; for each `vendor_payment` entry the test requires the staff member its event names as `paid_by`. The assertion is made narrower and more exact, not looser. |
| `web/src/pages/Associations.test.tsx` | The fifth text of each expected row becomes `Trial balance · Bills`. |
| `web/src/App.tsx` | The route, and `useSession()`. |
| `web/src/api/commands.typecheck.ts` | Two calls per new command. |
| `docs/specs/m1-4-replay-close.md` | One line under its title: "Amended by `docs/specs/m1-6-vendor-payments.md`: the replay, the oracle and the January figures now include approvals and vendor payments." |

## Rollback Plan

Revert the merge commit. The migration has reverse SQL. `make reset` discards the database, and `make check` rebuilds it.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| Two models, migration, fence, triggers | 1 day | 1 hour |
| Two commands, checks | 2 days | 2 hours |
| Endpoint and page | 2 days | 2 hours |
| Replay, oracle, `verify_ledger` | 1 day | 1 hour |
| Fixture, tests, deliberate breaks, gate | 2 days | 2.5 hours |

## Files Reference

| File | Change |
|---|---|
| `server/ledger/models.py`, `server/ledger/migrations/0004_vendor_payments.py` | Two models, the wider key on `vendor_bill`, the new entry kind |
| `server/ledger/commands/approve_vendor_bill.py`, `pay_vendor_bill.py`, `__init__.py` | Two commands |
| `server/ledger/cash.py` | `can_spare` |
| `server/ledger/checks.py` | Payments in the vendor tie and the link check |
| `server/ledger/api.py` | The bills endpoint |
| `server/world/replay.py`, `oracle.py`, `management/commands/verify_ledger.py` | Approvals and payments |
| `web/src/pages/Bills.tsx`, `Bills.test.tsx`, `web/src/session.ts`, `web/src/idempotency.ts` | The page |
| `web/src/pages/Associations.tsx`, `web/src/App.tsx` | Link and route |
| `web/e2e/bills.spec.ts` | Browser test |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Regenerated |
| `docs/decision-logs/0023-m1-child-6-choices.md` | Choices the spec left open |
| `docs/progress/m1.md` | Progress lines and deviations |

## Out of Scope

- A real payment processor, printing checks, positive pay, and sending remittance advice.
- Part payments, one payment for several bills, credit memos, discounts, and voiding or stopping a payment.
- Approval by a board member, approval limits by amount, and more than one approval.
- Limiting a manager to assigned associations.
- Bank accounts, statements and the reserve transfer (child 7).
- Year-end tax forms for vendors.

## Related

- `docs/specs/m1-ledger.md`: parent.
- `docs/specs/m1-5-world-bank.md`: the events this replays.
- `docs/specs/m1-3-owner-vendor-ledgers.md`: the bill this pays, and the checks this extends.
- `docs/decision-logs/0021`: the founder's choices and the design.
