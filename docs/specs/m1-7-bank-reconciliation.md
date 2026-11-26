# M1 child 7: bank accounts and reconciliation, version 1

Parent: `docs/specs/m1-ledger.md`. Branch: `m1-7-bank-reconciliation`. Depends on child 6 merged.

## Context

The books say how much cash an association has. Nothing yet compares that with a bank. This child gives each cash account a bank account, takes in a month's bank statement, matches its lines to the books, and records the reconciliation. It moves the reserve share into the reserve account, which clears the debt between the funds that has grown every month since child 3. And it makes the month close refuse a month whose bank accounts are not reconciled, which is the plan's success line for M1 and ledger rule 9.

## Current State

Verified 2026-11-25 on `main` at `f310090`, to be re-read on the merged code before starting:

- Cash is two ledger accounts, `operating_cash` and `reserve_cash`, with no sub-ledger (`server/ledger/chart.py:34`, `:115`). The word "bank" appears nowhere in `server/ledger/`.
- The standard chart has 24 accounts, 16 in the operating fund and 8 in the reserve fund. 39 lines in 12 test files and one line of `verify_ledger.py` (`:188`) hold one of the numbers 24, 16, 8 or 48 as a count of accounts or of stored balances.
- `post_entry` requires each fund to balance and the two interfund accounts to move together (`server/ledger/posting.py:51`). An entry that debits `due_to_reserve` and credits `operating_cash` in the operating fund, and debits `reserve_cash` and credits `due_from_operating` in the reserve fund, passes both rules.
- `close_period` runs four checks (`server/ledger/commands/close_period.py:30`) and ends `not_tied` with the first problem.
- `journal_line` has no key that includes `association_id`.
- After child 5 the world has, for every association and month, a `reserve_transfer` on the 25th when something is owed, `bank_transaction` lines, and two `bank_statement` events. After child 6 the replay records approvals and vendor payments and passes over those three types.
- `scripts/check_month_close.sh` replays, closes and verifies January 2025 of `assoc-001`. `web/e2e/trial-balance.spec.ts` expects January to be the latest closed month, 16 operating rows and 8 reserve rows.

## Decisions made by the founder on 2026-11-25

| Decision | Choice |
|---|---|
| Close rule | A month does not close until every bank account of the association is reconciled for it. |
| Bank extras | The made-up bank charges a monthly fee and pays interest. The chart gains two accounts for them. |
| Reserve share | One transfer a month moves all that the operating fund owes the reserve fund, if the operating account has the cash. |
| Proof at full scale | `assoc-001`, January and February 2025. |
| Screens | A read-only reconciliation page. |

## Proposed Change

Two accounts added to the chart, five tables, seven commands, two new kinds of entry, a fifth check, two read endpoints, one page, and the replay, oracle and month-close script extended to two months.

### The chart

`set_up_ledger` creates 26 accounts: the 24 of the parent's table and

| Fund | Code | Role | Name | Type | Sub-ledger |
|---|---|---|---|---|---|
| operating | 6300 | `expense_bank_fees` | Bank fees | expense | none |
| reserve | 4600 | `reserve_interest_income` | Interest income | revenue | none |

The operating fund then has 17 accounts and the reserve fund 9. A fee on the reserve account and interest on the operating account have no account in this slice and are refused.

Nothing adds the two accounts to a ledger that was set up before this child. There is no deployed database: `make test` rebuilds the test database and `make check` rebuilds the development one, and a development database kept from before this child must be rebuilt the same way. On a ledger that lacks the account it needs, `record_bank_item` ends `no_account_for_item`.

### Tables

In `server/ledger/migrations/0005_bank.py`. Same base columns, fence, `UNIQUE (company_id, id)` and two-column same-company constraints as the other ledger tables. All five are append-only: the app role has `SELECT, INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role. The migration also adds `UNIQUE (company_id, association_id, id)` to `journal_line`, and the kinds `interfund_transfer` and `bank_item` to `journal_entry_kind_check`.

**`bank_account`**: one bank account, standing behind one cash account of the ledger.

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | |
| `cash_account_id` | uuid | `(company_id, association_id, cash_account_id)` references `ledger_account`; unique per company |
| `name` | text | 1 to 100 characters |
| `opened_on` | date | |
| `opening_balance_cents` | bigint | zero or more |

Extra key: `UNIQUE (company_id, association_id, id)`.

**`bank_statement`**: one month of one bank account, as the bank reports it.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `bank_account_id` | uuid | `(company_id, association_id, bank_account_id)` references `bank_account` |
| `period_id` | uuid | `(company_id, association_id, period_id)` references `ledger_period` |
| `opening_balance_cents`, `closing_balance_cents` | bigint | zero or more |
| `line_count` | integer | zero or more |

Unique: `(company_id, bank_account_id, period_id)`. Extra key: `UNIQUE (company_id, association_id, id)`.

**`bank_line`**: one line of a statement.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `statement_id` | uuid | `(company_id, association_id, statement_id)` references `bank_statement` |
| `line_no` | integer | from 1, unique within the statement |
| `posted_date` | date | |
| `kind` | text | `deposit`, `check`, `ach`, `transfer`, `fee` or `interest` |
| `direction` | text | `in` or `out` |
| `amount_cents` | bigint | above zero |
| `reference` | text | 1 to 100 characters |
| `description` | text | 1 to 200 characters |

Extra key: `UNIQUE (company_id, association_id, id)`.

**`bank_match`**: one journal line that a bank line accounts for.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `bank_line_id` | uuid | `(company_id, association_id, bank_line_id)` references `bank_line` |
| `journal_line_id` | uuid | `(company_id, association_id, journal_line_id)` references `journal_line`; unique per company, so a journal line is matched once |

**`bank_reconciliation`**: someone found that a statement agrees with the books.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `statement_id` | uuid | references `bank_statement` as above |
| `statement_closing_cents`, `ledger_balance_cents`, `deposits_in_transit_cents`, `outstanding_payments_cents` | bigint | the four figures of the rule below |
| `reconciled_by_type`, `reconciled_by_id` | text, uuid | the actor |

A statement may be reconciled more than once. The latest row, by `id`, is the one that counts.

### Rule 9, in figures

For one bank account and one month whose last day is `E`, with `C` its cash account:

```
ledger balance       = the lines of C dated on or before E
deposits in transit  = the debit lines of C dated on or before E that no bank line posted on or before E accounts for
outstanding payments = the credit lines of C dated on or before E that no bank line posted on or before E accounts for,
                       as a positive amount
statement closing    = ledger balance - deposits in transit + outstanding payments
```

The cash line of the `opening` entry is accounted for by the bank account's opening balance and is never in transit. A line matched to a bank line of a later month is still in transit or outstanding for this month.

### Commands

In `server/ledger/commands/`. Roles `admin` and `accountant` for all seven. `association_of` returns the association of the payload or of the row it names.

**`open_bank_account`**. Payload: `{association_id, account_role: "operating_cash" | "reserve_cash", name, opened_on: IsoDate, opening_balance_cents: Cents}`.

It locks the association row and then the row of the ledger's first period, both with `select_for_update(no_key=True)`, so that it and a close of that month wait for each other. `not_set_up` if the association has no ledger. `period_closed` if the first period is closed: a bank account cannot appear behind a month that closed without it. `already_open` if that cash account has a bank account. `opening_mismatch` unless `opened_on` is the first day of the ledger's first period and `opening_balance_cents` equals that cash account's line in the `opening` entry, or zero if it has none. Result: `{bank_account_id}`. A bank account opened on any other day is a later child.

**`import_bank_statement`**. Payload: `{bank_account_id, period: Month, opening_balance_cents: Cents, closing_balance_cents: Cents, lines: [{posted_date: IsoDate, kind, direction, amount_cents: PositiveCents, reference, description}]}`, with 0 to 500 lines. The world's largest statement has 131.

The server refuses a request body above `DATA_UPLOAD_MAX_MEMORY_SIZE`, which is 65,536 bytes today (`server/homeagent/settings.py:83`). A statement of 500 lines does not fit. This child raises the setting to 2,097,152 bytes. The size of a body depends on how it is written: a four-byte character sent as itself is 4 bytes, and sent as a JSON escape, which is what the project's own test client and many others do, it is 12. The largest statement the payload allows, 500 lines whose reference and description are at full length in such characters, is about 660,000 bytes written the first way and about 1,900,000 the second. Both fit, and so does the largest invoice email of the agent's spec, about 250,000 escaped. A body above the limit is refused whatever it holds.

1. Lock the association row. `no_period` if the association has no period for that month. `already_imported` if the account has a statement for it.
2. `statement_out_of_order` unless the month is the month of `opened_on` or the account has a statement for the month before.
3. `opening_mismatch` unless the opening balance is the closing balance of the statement before, or the account's opening balance for the first.
4. `line_outside_period` if a line's `posted_date` is not in the month. `direction_mismatch` if a `deposit` or `interest` line is not `in`, or a `check`, `ach` or `fee` line is not `out`. A `transfer` may be either.
5. `does_not_add_up` unless the opening balance plus the `in` lines less the `out` lines equals the closing balance.
6. Insert the statement and its lines, numbered from 1 in payload order.

Result: `{statement_id, line_count}`, the second being the number of lines stored. It posts nothing.

**`match_bank_statement`**. Payload: `{statement_id}`. It locks the association row first; so do `match_bank_line`, `record_bank_item` and `reconcile_bank_account`, and each reads what is matched only after it holds the lock. Two of them can therefore never both find the same bank line or journal line unmatched. For each line of the statement that has no match yet, in `line_no` order, find the journal lines it accounts for by the rule of its kind. They must all be on the account's cash account, unmatched, dated on or before the line's `posted_date`, each of them a debit for an `in` line or each a credit for an `out` line, and sum exactly to the line's amount. Lines of the other side are never netted in: a debit of 150 and a credit of 50 do not account for a deposit of 100. If so, insert one `bank_match` per journal line. If not, leave the line unmatched; that is not an error.

| Kind | The journal lines |
|---|---|
| `deposit`, reference `DEP-<method>-<YYYY-MM-DD>` | the cash lines of the `owner_payment` entries of every owner payment of the association with that `received_date` and `method` |
| `check` | the cash line of the entry of the vendor payment on this cash account with that `check_number` |
| `ach` | the cash line of the entry of the vendor payment on this cash account with that `reference` |
| `transfer` | the candidates are the unmatched lines of this cash account in `interfund_transfer` entries dated the line's `posted_date`, of the line's amount, on the line's side. With exactly one candidate it is matched; with none or several, none is |
| `fee`, `interest` | none: the books do not know of it yet |

Result: `{matched, unmatched}`, two counts of bank lines. The reference forms are those of the made-up bank of child 5. Real bank formats come with bank feeds, in M5.

**`match_bank_line`**. Payload: `{bank_line_id, journal_line_ids}`, 1 to 500 ids, no id twice, which the existing `unique_ids` validator of `server/actions/registry.py:219` enforces. For a line the rules could not match. `already_matched` if the bank line or one of the journal lines has a match. `wrong_account` if a journal line is not on the account's cash account. `wrong_side` if one is a credit and the bank line is `in`, or a debit and it is `out`. `dated_after_bank` if one is dated after the line's `posted_date`. `does_not_add_up` unless they sum to the line's amount. Result: `{matched}`, the number of journal lines.

**`record_bank_item`**. Payload: `{bank_line_id}`. Records something the bank did that the books do not hold. `already_matched` if the line has a match. `not_a_bank_item` unless its kind is `fee` or `interest`. `no_account_for_item` for a fee on an account whose cash account is not `operating_cash`, or interest on one that is not `reserve_cash`. Posts one `bank_item` entry dated the line's `posted_date`, memo the line's description: for a fee, debit `expense_bank_fees` and credit `operating_cash`; for interest, debit `reserve_cash` and credit `reserve_interest_income`. Then matches the bank line to the entry's cash line. Result: `{entry_id}`. A fee takes the association lock like every command that lowers cash, but it is not refused for lack of cash: the bank has already taken the money, and books that could not say so could never be reconciled. If a fee takes the books' cash below zero, later payments are refused until cash arrives. Because it lowers cash with no cash check and no cap, the command sets `agent_may_execute` to false, the attribute child 6 adds: an agent can propose recording a bank item and never carry it out, so an agent cannot take cash out by importing a statement with a fee on it and recording that fee.

**`transfer_between_funds`**. Sets `moves_money = True`, and `amount_cents(payload)` returns the payload's `amount_cents`. Payload: `{association_id, transfer_date: IsoDate, amount_cents: PositiveCents}`. It moves cash from the operating account to the reserve account, which is the only direction this slice needs.

1. Lock the association row with `select_for_update(no_key=True)`, as `pay_vendor_bill` does.
2. `not_set_up` if the association has no ledger.
3. `exceeds_owed` unless the operating fund owes the reserve fund at least `amount_cents` from `transfer_date` on: the credit balance of `due_to_reserve` over the lines dated on or before `transfer_date`, and as of every later date on which that account has a line. A transfer backdated behind a later one therefore cannot settle the same debt twice.
4. `insufficient_cash` unless `operating_cash` can spare `amount_cents` from `transfer_date` on, by `can_spare` of child 6.
5. Post one `interfund_transfer` entry dated `transfer_date`, memo "Transfer to reserve", of four lines of `amount_cents`: debit `due_to_reserve` and credit `operating_cash` in the operating fund; debit `reserve_cash` and credit `due_from_operating` in the reserve fund.

Result: `{entry_id}`.

**`reconcile_bank_account`**. Payload: `{statement_id}`.

1. `earlier_statement_unreconciled` if the account has a statement for an earlier month with no reconciliation.
2. `unmatched_lines` if a line of the statement has no match, with the number of such lines as detail.
2a. `bad_match` if the matches of this statement are not sound, with the first unsound bank line's number as detail: every matched journal line must be on the account's cash account, on the bank line's side and dated on or before its `posted_date`, and the journal lines matched to each bank line must sum to its amount. These are the rules `bank_problems` applies to matches, applied here to this one statement, and they are checked line by line because totals hide them: two deposits of 100 matched to debits of 90 and 110 leave every line matched and the equation of step 3 satisfied. The statement's earlier reconciliation, if it has one, plays no part: replacing a stale one is what this command is for.
3. Compute the four figures of rule 9. `out_of_balance` unless they satisfy it, with the difference as detail.
4. Insert the reconciliation with the four figures and the caller.

Result: `{reconciliation_id, statement_closing_cents, ledger_balance_cents, deposits_in_transit_cents, outstanding_payments_cents}`.

New error codes, each answering 409 over HTTP: `already_open`, `opening_mismatch`, `already_imported`, `statement_out_of_order`, `line_outside_period`, `does_not_add_up`, `already_matched`, `wrong_account`, `wrong_side`, `dated_after_bank`, `not_a_bank_item`, `no_account_for_item`, `direction_mismatch`, `exceeds_owed`, `earlier_statement_unreconciled`, `unmatched_lines`, `bad_match`, `out_of_balance`, `not_reconciled`. `insufficient_cash`, `not_set_up` and `period_closed` exist already.

### Checks and the close

`server/ledger/checks.py` gains two rules in `document_link_problems` and a fifth function.

- **`interfund_transfer` entry.** No document points at it. It has exactly four lines of one amount: a debit on `due_to_reserve`, a credit on `operating_cash`, a debit on `reserve_cash` and a credit on `due_from_operating`.
- **`bank_item` entry.** It has exactly two lines of one amount, which are either a debit on `expense_bank_fees` and a credit on `operating_cash`, or a debit on `reserve_cash` and a credit on `reserve_interest_income`. Exactly one bank line is matched to its cash line, of kind `fee` for the first and `interest` for the second, posted on `entry_date`, of that amount.
- **`bank_problems(association_id, as_of)`**. For every bank account of the association: its `opening_balance_cents` equals its cash account's line in the `opening` entry, or zero if there is none. And for every statement of the association whose month ends on or before `as_of`:
  - its opening balance is the closing balance of the statement before, or the account's opening balance; its lines are dated in its month; its closing balance is its opening balance plus the `in` lines less the `out` lines; and `line_count` is their number;
  - every matched journal line is on the account's cash account, on the bank line's side (a debit for `in`, a credit for `out`) and dated on or before the bank line's `posted_date`; and for every bank line that has at least one match, the journal lines matched to it sum to its amount. A bank line with no match at all is not a problem here: it is `unmatched_lines` to a reconciliation and, through the missing reconciliation, `not_reconciled` to the close;
  - if it has a reconciliation: every line of the statement has a match; the four figures of the latest reconciliation equal the figures of rule 9 computed now; and those figures satisfy rule 9, that is, the statement's closing balance equals the ledger balance less deposits in transit plus outstanding payments. The last is checked on its own: figures can be stored truthfully and still not agree.

  It says nothing about a month that has no statement, or a statement that has no reconciliation: that is the close's rule, below. An association with no bank account has nothing to report. The problem strings name the bank account and the month.

`close_period` changes in two ways:

- It runs `bank_problems` after the four checks it runs today. A reconciliation that no longer agrees with the books therefore ends `not_tied`. A cash entry posted into a reconciled month before that month closes makes the reconciliation stale; reconciling again fixes it.
- Then, for each bank account of the association opened on or before the month's last day: `not_reconciled`, with the account's name as detail, unless the account has a statement for the month and the statement has a reconciliation.

### Reading

In `server/ledger/api.py`. A staff session is needed; every role may read.

`GET /api/associations/{association_id}/bank-accounts` returns `{"items": [{"id", "name", "opened_on", "account": {"code", "name"}, "fund": {"code", "name"}}]}` in account code order. An association that is not visible or has no ledger answers 404; one with a ledger and no bank account answers an empty list.

`GET /api/bank-accounts/{bank_account_id}/reconciliation?period=YYYY-MM` returns:

```
{"bank_account": {"id", "name"}, "association": {"id", "name"},
 "period": {"label", "first_day", "last_day", "status", "closed_at"},
 "statement": null | {"opening_balance_cents", "closing_balance_cents",
                      "lines": [{"line_no", "posted_date", "kind", "direction", "amount_cents",
                                 "reference", "description", "matched": true | false}]},
 "ledger_balance_cents",
 "deposits_in_transit": {"total_cents", "items": [{"entry_date", "memo", "amount_cents"}]},
 "outstanding_payments": {"total_cents", "items": [{"entry_date", "memo", "amount_cents"}]},
 "difference_cents",
 "reconciliation": null | {"reconciled_at", "by": {"type", "id", "email"}, "current": true | false}}
```

`difference_cents` is the statement's closing balance less what rule 9 gives, signed, and null when there is no statement. `current` is true when the four figures stored with the latest reconciliation equal the four figures now. A late entry can leave the difference at zero and still make it false, because it raises the books' balance and what is in transit by the same amount. An unknown bank account or a month with no period answers 404; a `period` that is not a `Month` answers 422. Every amount is a JSON integer of cents, and totals here can grow past any single entry's limit. As the trial balance does (`server/ledger/api.py:247`), the endpoint refuses to answer with a figure a browser cannot read exactly: if the absolute value of any amount in the response is above 9,007,199,254,740,991, it answers 500 `{"detail": "figure too large"}`. The absolute value is taken because `difference_cents` is signed.

### The page

Route `/associations/:associationId/bank`, component `web/src/pages/Bank.tsx`, read-only. The "Ledger" cell of each row of the associations page gains a third link, "Bank", after " · ".

- A `<select>` labelled "Account" lists the bank accounts, and one labelled "Month" lists the periods. Without `?period=` it shows the latest closed period, or the first if none is closed.
- A summary: Statement closing balance, Balance in the books, Deposits in transit, Outstanding payments, and one of three states: "Reconciled" with the date, when there is a reconciliation and it is current; "Needs reconciling again", when there is one and it is not; "Not reconciled", when there is none. Below it "In balance", or "Out of balance by <amount>" with `role="alert"`.
- Two tables: the statement's lines, with a "Matched" column that reads "Yes" or "No"; and the items in transit and outstanding, under those two headings.
- "No statement for this month." when there is none, and "This association has no bank account yet." when the list is empty.

### Replay, `reconcile_month`, oracle and `verify_ledger`

- `replay_events`: straight after `set_up_ledger`, in the same transaction and as the system actor, two `open_bank_account` calls, for `operating_cash` then `reserve_cash`, each opened on 2025-01-01 with the association's opening cash for that fund, named "Operating account" and "Reserve account". Keys: `world:<seed>:<scale>:open_bank_account:<association key>:<role>`. They count in `commands_issued`, so the set-up is three commands.
- `replay_events` gains one row: `reserve_transfer` runs `transfer_between_funds` with `transfer_date` = `date` and the event's `amount_cents`, as the staff member in `made_by`.
- New `manage.py reconcile_month --dir <dir> --association <key> --period YYYY-MM`. For `operating` and then `reserve`, as the system actor, each command in a transaction of its own:
  1. `import_bank_statement`, built from the `bank_statement` event of that account and period and the `bank_transaction` events of that account dated in the month, in file order;
  2. `match_bank_statement`;
  3. `record_bank_item` for each line of kind `fee` or `interest` that has no match, in line order. A fee or interest line that already has a match was recorded by someone through the command, under another key; that is finished work, not an error, and the line is passed over. Whether it was recorded rightly is for step 2a of `reconcile_bank_account`, and for `bank_problems` and `document_link_problems`, which the close runs;
  4. `reconcile_bank_account`.

  Keys: `world:<seed>:<scale>:<command>:<association key>:<account>:<period>`, with `:<line_no>` added for `record_bank_item`. The key of `match_bank_statement` ends with two more numbers, read just before the call: the number of journal lines on the cash account dated on or before the month's last day, and the number of that cash account's journal lines that have a match, to any statement. The second counts every statement because a line matched elsewhere can make a line here matchable: two transfers that fit one bank line leave it unmatched until one of them is matched to another month. The key of `reconcile_bank_account` ends instead with what a reconciliation states, read just before the call: the number of the statement's lines that have no match, and the four figures of rule 9. Work on a later month changes none of those for an earlier one, so reconciling January again after February is a replay. A stored result is then replayed only while the books are as they were. After a late entry or a new match the key is new and the command runs again, so a matching that found nothing because an entry was missing, and a reconciliation that went stale, are both redone by running `reconcile_month` again. It prints each outcome and the four figures, and exits 1 unless every outcome is `executed`. The first run itself adds matches and, through fees and interest, cash lines, so on the run straight after it `match_bank_statement` has a new key, runs once more and matches nothing; every other command of that run is a replay. From the third run on, with nothing changed, every command is a replay. No rerun with nothing changed adds or changes a row of the ledger's or the bank's tables. The second run does add what every executed command adds: one audit entry and one stored result for each of its two `match_bank_statement` calls.
- `server/world/oracle.py`: `balances` has 26 roles. Balances are signed, a debit positive, as they are there today, so a liability or a revenue is a negative number. For a transfer of `t`: `operating_cash -= t`, `due_to_reserve += t`, `reserve_cash += t`, `due_from_operating -= t`. For a fee of `f`: `operating_cash -= f`, `expense_bank_fees += f`. For interest of `i`: `reserve_cash += i`, `reserve_interest_income -= i`. `Expected` gains `transfers`, a sorted list of `(date, amount_cents, made_by)`, and `bank`, which for each of the two accounts holds the statement's opening and closing balance and line count, the ledger balance, the deposits in transit as a total, and the outstanding payments as a list of `(kind, identifier, amount_cents)` sorted by kind and then identifier, both strings. What has reached the bank is decided by an identifier the oracle builds, not by a field of the event: for an owner payment, `DEP-<method>-<date>`, looked for among the `deposit` lines of the association's `operating` account; for a check, its check number in decimal, among the `check` lines of the payment's account; for an ACH payment, its `reference`, among the `ach` lines of the payment's account. A payment is in transit or outstanding when no such line is dated on or before the period's last day. The oracle still imports nothing from `ledger`, `actions` or `django.db`.
- `verify_ledger`: 26 accounts; the transfers; `bank_problems` reports nothing; and each of the two bank accounts has a statement for the period and a reconciliation of it, and the statement, the four figures of the latest reconciliation and the list of outstanding payments equal the oracle's. Its two flags change, because a month is now replayed on top of the months before it. `--max-seconds N`: the first run of this association whose `through` is on or after the period's last day took less than `N` seconds, issued three more commands than the oracle counts through that run's `through`, and replayed exactly as many as the run before it issued, or none if it is the first. `--expect-replay`: the latest run of this association has a `through` on or after the period's last day, executed nothing and replayed everything it issued.

### The month-close check

`scripts/check_month_close.sh` becomes, one command per line, with `M` standing for `docker compose run --rm server uv run manage.py` and `A` for `--dir /repo/var/world/seed-1-full --association assoc-001`:

```
make replay ASSOC=assoc-001 THROUGH=2025-01-31 SEED=1 SCALE=full
M reconcile_month A --period 2025-01
M close_month A --period 2025-01
M verify_ledger A --period 2025-01 --max-seconds 30
make replay ASSOC=assoc-001 THROUGH=2025-02-28 SEED=1 SCALE=full
M reconcile_month A --period 2025-02
M close_month A --period 2025-02
M verify_ledger A --period 2025-02 --max-seconds 30
make replay ASSOC=assoc-001 THROUGH=2025-02-28 SEED=1 SCALE=full
M reconcile_month A --period 2025-01
M reconcile_month A --period 2025-02
M close_month A --period 2025-01
M close_month A --period 2025-02
M verify_ledger A --period 2025-01 --expect-replay
M verify_ledger A --period 2025-02 --expect-replay
```

The script writes the commands out in full. `web/e2e/trial-balance.spec.ts` then finds February 2025 as the latest closed month, 17 operating rows and 9 reserve rows, and March open.

### Fixture

`build_company`, on each test company's second association, between its `set_up_ledger` and its `close_period`: `open_bank_account` for `reserve_cash` with an opening balance of 0; `import_bank_statement` for 2025-01 with an opening balance of 0, a closing balance of 300 and one `interest` line of 300 posted 2025-01-31; `record_bank_item`; `reconcile_bank_account`. So all five tables hold a row for both test companies, and that association's closed January holds 26 stored balances, two of them 300. The first association gets no bank account, so the tests that close its months are not affected.

A test of children 2 to 6 that fails only because it assumed the second association's ledger holds no entry, or 24 accounts or balances, may be changed only in the count it expects, or so that it builds its own books. Every assertion stays, and each edit is reported under rule 3.

### What the founder should see

Computed on 2026-11-25 by the prototype named in child 5. The oracle is the authority; a difference from these tables is reported, not hidden.

Closing balances of `assoc-001`:

| Fund | Account | January 2025 | February 2025 |
|---|---|---|---|
| operating | 1000 Operating cash | 253,077.34 Dr | 264,032.93 Dr |
| operating | 1200 Assessments receivable | 1,388.00 Dr | 1,735.00 Dr |
| operating | 2000 Accounts payable | 35,005.70 Cr | 38,865.65 Cr |
| operating | 2100 Prepaid assessments | 68,706.00 Cr | 66,971.00 Cr |
| operating | 2900 Due to (from) reserve fund | 0 | 0 |
| operating | 3000 Operating fund balance | 141,576.00 Cr | 141,576.00 Cr |
| operating | 4000 Assessments | 70,788.00 Cr | 141,576.00 Cr |
| operating | 6100 to 6240, nine expense accounts | 61,585.36 Dr | 123,170.72 Dr |
| operating | 6300 Bank fees | 25.00 Dr | 50.00 Dr |
| operating | **Total, each side** | **316,075.70** | **388,988.65** |
| reserve | 1500 Reserve cash | 810,565.65 Dr | 831,682.94 Dr |
| reserve | 1900 Due from (to) operating fund | 0 | 0 |
| reserve | 2500 Accounts payable, reserve | 5,092.41 Cr | 0 |
| reserve | 3500 Replacement fund balance | 802,264.00 Cr | 802,264.00 Cr |
| reserve | 4500 Reserve assessments | 23,596.00 Cr | 47,192.00 Cr |
| reserve | 4600 Interest income | 2,544.71 Cr | 5,158.41 Cr |
| reserve | 7300 Paving | 22,931.47 Dr | 22,931.47 Dr |
| reserve | **Total, each side** | **833,497.12** | **854,614.41** |

The reconciliations:

| Account, month | Statement closing | Books | Deposits in transit | Outstanding payments |
|---|---|---|---|---|
| Operating, January | 253,236.37 | 253,077.34 | 7,634.00 | 7,793.03 (4 checks) |
| Reserve, January | 814,688.42 | 810,565.65 | 0 | 4,122.77 (1 check) |
| Operating, February | 263,276.34 | 264,032.93 | 12,492.00 | 11,735.41 (6 checks, 1 bank transfer) |
| Reserve, February | 836,775.35 | 831,682.94 | 0 | 5,092.41 (1 check) |

In each row the statement's closing balance is the books' balance, less the deposits in transit, plus the outstanding payments. The replay through January issues 842 commands and through February 1,507. At the end of February 5 units owe and 193 are in credit.

## Acceptance Criteria

The chart and the transfer.

- **L7-1.** `set_up_ledger` creates 26 accounts, 17 operating and 9 reserve, with the two new rows exactly as in the table above.
- **L7-2.** `transfer_between_funds` for 23,596 cents, with that much owed and in cash, posts one entry of four lines with exactly the accounts and sides above. Afterwards both interfund accounts are zero and each fund still balances. `exceeds_owed` for one cent more than is owed, `insufficient_cash` for one cent more than `operating_cash` holds on that date, `not_set_up`, `period_closed` and `no_period` each change nothing. Backdating: with 100 owed from the 1st, a transfer of 100 dated the 25th ends `executed`, and a second transfer of 100 dated the 10th ends `exceeds_owed`, although 100 is owed on the 10th.
- **L7-3.** `transfer_between_funds` moves money: an agent at the default level gets `proposed`; at Auto it is held to its cap as in L6-6; `set_spend_cap` accepts it.

Bank accounts and statements.

- **L7-4.** `open_bank_account` ends `executed` for each cash account with the opening entry's amount, and for a ledger set up with no opening cash and an opening balance of 0. It ends `opening_mismatch` for one cent off and for any `opened_on` but the ledger's first day, `already_open` for a second account on the same cash account, `not_set_up` with no ledger, and `period_closed` once the ledger's first month is closed.
- **L7-5.** `import_bank_statement` stores the statement and its lines in payload order. Each refusal changes nothing: `already_imported`; `statement_out_of_order` for a month with no statement before it; `opening_mismatch` for one cent off the previous closing balance; `line_outside_period` for a line dated the day before the month or the day after; `direction_mismatch` for a fee that is `in`, interest that is `out`, a deposit that is `out` and a check that is `in`; `does_not_add_up` for a closing balance one cent off; `no_period`. A statement with no line and equal balances is accepted. 501 lines end `validation_error`. Over HTTP, a statement of 500 lines with every reference and description at full length in four-byte characters ends `executed`, sent once with the characters as themselves and once with every one of them escaped; and a body above 2,097,152 bytes is refused as an oversized body is today.

Matching and reconciling.

- **L7-6.** `match_bank_statement` matches, each to exactly the journal lines the table names: a deposit of three owner payments of one date and method; a check; an ACH payment; the two sides of a transfer, each on its own account; and each of two transfers of different amounts on one day to its own bank line. It leaves unmatched, and reports in `unmatched`: a transfer line for which two transfers of that amount were made that day; a deposit whose payments sum to one cent less than the line; a check whose number no payment has; a check whose payment is dated the day after the line; a fee; interest. A second call matches nothing more and changes nothing.
- **L7-7.** `match_bank_line` matches a line to journal lines that sum to it, and ends `already_matched`, `wrong_account`, `wrong_side`, `dated_after_bank` and `does_not_add_up` in the five cases named above, changing nothing; in particular a debit of 150 and a credit of 50 offered for a deposit of 100 end `wrong_side`. The same journal line id given twice ends `validation_error` with no match inserted, also when the line counted twice would have summed to the bank line.
- **L7-8.** `record_bank_item` posts exactly the two lines above for a fee and for interest, dated the line's `posted_date`, and matches the line. `set_autonomy_level` refuses `auto` for it, and with an `auto` row for it inserted by raw SQL an agent's call ends `proposed` and nothing is posted. It ends `not_a_bank_item` for a deposit, `no_account_for_item` for a fee on the reserve account and for interest on the operating account, `already_matched` on a second call, and `period_closed` when the month is closed.
- **L7-9.** With figures written out in the test. An operating account opens with 100,000. In January the books hold owner payments of 30,000 on the 10th and 20,000 on the 31st, a check of 12,500 issued on the 20th and a check of 7,000 issued on the 30th. The statement shows a deposit of 30,000 on the 11th, the first check on the 24th and a fee of 1,500 on the 31st, and closes at 116,000. After matching and recording the fee, `reconcile_bank_account` ends `executed` with a statement closing balance of 116,000, a ledger balance of 129,000, deposits in transit of 20,000 and outstanding payments of 7,000. February's statement, showing the second deposit on the 2nd and the second check on the 5th and closing at 129,000, reconciles with nothing in transit and nothing outstanding.
- **L7-10.** `reconcile_bank_account` ends `unmatched_lines` while a line has no match, and `earlier_statement_unreconciled` for February while January has no reconciliation. It ends `bad_match`, naming the line, when a `bank_match` row inserted by raw SQL joins a bank line to a journal line of another amount, of the other side, of another cash account, or dated after it; and when two deposits of 100 are joined by raw SQL to debits of 90 and 110, which leaves every line matched and the four figures in agreement. It ends `out_of_balance` when the bank account's opening balance, inserted by raw SQL, is not the opening entry's. Each changes nothing.
- **L7-11.** A cash entry posted into a reconciled month that is still open makes `bank_problems` report that the reconciliation no longer agrees with the books. A second `reconcile_bank_account` ends `executed`, and `bank_problems` reports nothing.
- **L7-11a.** At the same time, in two real connections: two `record_bank_item` calls for one fee line end as one `executed` and one `already_matched`, with one fee entry posted; two `match_bank_line` calls that name the same journal line for two bank lines end as one `executed` and one `already_matched`; an `open_bank_account` and a `close_period` of the ledger's first month end either as account opened and close `not_reconciled`, or as close `executed` and open `period_closed`, and never as a closed month with a bank account behind it.
- **L7-11b.** A fee recorded when the books' cash is below it ends `executed` and leaves the cash account below zero; a vendor payment dated after it then ends `insufficient_cash`.

The close.

- **L7-12.** `close_period` ends `not_reconciled`, with a detail that names the bank account, when a bank account has no statement for the month and when its statement is not reconciled, including a statement that was imported and has no line matched yet, for which `bank_problems` reports nothing. It ends `not_tied`, with a detail that names the bank account and the month, when the reconciliation is stale. Each changes nothing. It ends `executed` once the account is reconciled. An association with no bank account closes as it did before this child.
- **L7-13.** `bank_problems` is able to fail, by rows the database accepts: a statement inserted with a closing balance that its lines do not give; a `bank_match` to a journal line of another cash account; a `bank_match` to a journal line dated after the bank line; two `bank_match` rows that join a deposit of 100 to a debit of 150 and a credit of 50; a reconciliation inserted with a ledger balance one cent off; a bank account inserted with an opening balance of 90 against 100 in the opening entry, with an empty statement closing at 90 and a reconciliation whose four figures, 90, 100, 0 and 0, are the true ones and do not satisfy rule 9. With that last one in place `close_period` ends `not_tied`. `document_link_problems` reports an `interfund_transfer` entry with three lines and a `bank_item` entry with no bank line matched to it.
- **L7-14.** The five tables refuse `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role, and are fenced. The database refuses a second bank account on one cash account, a second statement for one account and month, and a second match of one journal line.

Reading and the page.

- **L7-15.** The bank accounts endpoint and the reconciliation endpoint return the shapes above, with the figures of L7-9 for its two months and `current` false for the stale reconciliation of L7-11 and true after it is reconciled again; answer 401 without a session, 404 for another company's rows and for a month with no period, and 422 for a `period` that is not a `Month`. The response builder accepts a figure of exactly 9,007,199,254,740,991 and of exactly minus that in `difference_cents`, and answers 500 `{"detail": "figure too large"}` for one more in either direction. All four roles can read both.
- **L7-16.** The page shows the five summary figures of L7-9, "In balance", "Reconciled" and both tables for a reconciled month; "Needs reconciling again", and not "Reconciled", for the stale reconciliation of L7-11, whose difference is still zero; "Not reconciled" and "Out of balance by" with `role="alert"` for a month whose figures do not agree; "No statement for this month."; and "This association has no bank account yet."

Replay, oracle and the browser.

- **L7-17.** At small scale, for each of the three associations: replay through 2025-01-31, `reconcile_month`, `close_month` and `verify_ledger` for 2025-01, then the same through 2025-02-28 for 2025-02, all exit 0. A second pass and a third change no row of the ledger's or the bank's tables. In the second, every command is a replay except the two `match_bank_statement` calls of each month, which run, match nothing, and add one audit entry and one stored result each and nothing else. In the third, every command is a replay and no table gains a row. In particular, running `reconcile_month` for January again after February has been reconciled inserts no reconciliation.
- **L7-18.** `verify_ledger` exits 1 when one `bank_transaction` is removed from a copy of `events.jsonl` after the replay and the statement's closing balance is lowered to match; when a `reserve_transfer` amount is changed in a copy; and when `reconcile_month` was not run.
- **L7-19.** `close_month` for January exits 1 with `not_reconciled` when `reconcile_month` has not been run.
- **L7-19b.** Matching recovers across months. Two transfers of the same amount on the same day leave that day's `transfer` line unmatched. After one of them is matched by hand to a line of another statement, `reconcile_month` for the first month matches the line to the other and exits 0, although nothing in the first month's own statement had changed.
- **L7-19c.** A fee already recorded does not block. After the statement is imported and its fee recorded by an accountant through `record_bank_item`, `reconcile_month` for that month exits 0, records the interest, posts no second fee entry, and the month verifies.
- **L7-19a.** `reconcile_month` recovers. Run before one owner payment of the month is recorded, it exits 1 with `unmatched_lines` for that deposit; after the payment is recorded, the same command exits 0, because its matching runs again. Run again after a late cash entry made a reconciliation stale, it records a new reconciliation and `close_month` then exits 0.
- **L7-20.** `scripts/check_month_close.sh` exits 0: `assoc-001` closes January and February 2025; the oracle agrees with all 26 accounts to the cent in both months and with the tables above; all four reconciliations hold the figures above; each first replay takes under 30 seconds; and the last pass replays all 1,507 commands.
- **L7-21.** Playwright, against that database, as `admin@example.com`: follow "Bank" on the row of `assoc-001`; the page shows February 2025, "Reconciled" and "In balance" for the operating account; choosing the reserve account shows "In balance"; choosing March shows "No statement for this month.". `web/e2e/trial-balance.spec.ts` passes with February, 17 rows and 9 rows.
- **L7-22.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **L7-23.** No degradation of existing functionality: `make check` exits 0 from a clean state. After this child merges, `make check` exits 0 on `main`.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Integration, commands | L7-1 to L7-11, in process and over HTTP, and the roles of the seven commands | +40 |
| Integration, checks and close | L7-12, L7-13 | +10 |
| Integration, database | L7-14 | +6 |
| Property | For any generated month of owner payments, vendor payments and one transfer, and a statement that shows any subset of them: after matching, the four figures satisfy rule 9, and `bank_problems` reports nothing once reconciled. Hypothesis, 100 examples | +1 |
| Real commit | A transfer and a vendor payment that together exceed the operating cash, at the same time in two connections: one ends `executed`, the other `insufficient_cash`. The three cases of L7-11a | +4 |
| Integration, API | L7-15 | +8 |
| Integration, replay | L7-17 to L7-19, and the oracle on a hand-written world of two months with every figure written out | +8 |
| Vitest | L7-16 | +8 |
| Script | `scripts/check_month_close.sh` (L7-20) | +0, extended |
| E2E | `web/e2e/bank.spec.ts`, and the changed `trial-balance.spec.ts` (L7-21) | +1 |
| Type check | Seven commands added to `web/src/api/commands.typecheck.ts` | +2 calls each |

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_transfer_settles_the_funds` | moving the reserve share clears what one fund owes the other and leaves each fund in balance | a line's account, side or amount differs, more than is owed or held can be moved, or an interfund account is not zero afterwards | one association |
| `test_statement_must_add_up_and_follow_on` | a statement that does not continue from the last or does not add up is not taken in | a statement one cent off, out of order or with a line outside its month is stored | figures written by hand |
| `test_matching_rules` | each kind of bank line is matched to exactly the entries it accounts for, and to nothing when the amounts differ | a line is matched to the wrong lines, matched when the sum is off, or matched twice | the reference forms of the made-up bank only |
| `test_concurrent_bank_commands` | two bank commands at once cannot match one line twice, record one fee twice, or put a bank account behind a closed month | any of the three pairs of L7-11a ends with both calls executed | two connections on one machine |
| `test_reconciliation_figures` | a reconciliation states the statement balance, the books' balance, what is in transit and what is outstanding, and they agree | any of the written-out figures of L7-9 differs, or a month that does not agree is recorded as reconciled | one account, two months, figures chosen by hand |
| `test_stale_reconciliation_is_caught` | a reconciliation that the books have moved away from does not count | a month closes on a stale reconciliation | one late entry |
| `test_close_needs_reconciled_bank_accounts` | a month cannot close while a bank account is unreconciled or disagrees with the books | a month with a missing statement, an unreconciled statement or a stale reconciliation closes | one association with two accounts |
| `test_bank_checks_catch_a_broken_reconciliation` | the bank check is able to fail, including when the stored figures are true and still do not agree | a deliberately broken statement, match, opening balance or reconciliation passes | eight kinds of damage only |
| `test_small_world_two_months_reconcile_and_agree` | two months replayed, reconciled and closed agree with an independent calculation in every account and every reconciliation figure, for monthly, quarterly and annual billing | any balance, transfer, statement figure or outstanding payment differs from the oracle, or a month fails to close | seed 1, small scale, January and February 2025 only |
| `scripts/check_month_close.sh` | one full-scale association closes two months with both bank accounts reconciled and agrees with the oracle to the cent | any account or reconciliation figure differs, a check fails, a first replay takes 30 seconds or more, or the last pass executes a command | `assoc-001`, seed 1; timing is for the founder's laptop only |
| `web/e2e/bank.spec.ts` | a person can open a reconciled month in a real browser and see that it agrees | any step of L7-21 fails | Chromium only; one admin user |

## Shared files this child may change

On top of the parent's table and child 6's, and reported under rule 3:

| File | Change |
|---|---|
| `server/ledger/migrations/0005_bank.py` | Created. |
| The 39 lines in 12 test files, and `verify_ledger.py:188`, that hold a count of accounts or of stored balances | 24 becomes 26, 16 becomes 17, 8 becomes 9, 48 becomes 52. Nothing else on those lines changes. |
| `server/actions/tests/test_payloads.py:294` | `money_movers` also holds `transfer_between_funds`. |
| `server/ledger/tests/test_registry.py` | The seven commands, and which of them move money. |
| `server/ledger/tests/test_checks.py` | The kinds of damage of L7-13, and `bank_problems` beside the four checks wherever a test runs "every check". |
| `server/ledger/commands/close_period.py` | `bank_problems` added to the checks it runs, and the `not_reconciled` rule. |
| `server/ledger/tests/test_registry.py` | Where child 6 listed which ledger commands an agent may carry out, `record_bank_item` joins the two that it may not. |
| `server/homeagent/settings.py:83` | `DATA_UPLOAD_MAX_MEMORY_SIZE` raised from 65,536 to 2,097,152. An existing test that sends a body just over the old limit sends one just over the new. |
| `server/conftest.py`, `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py` | The fixture and counts above. |
| `server/world/tests/test_replay.py`, `test_oracle.py`, `replaying.py` | Two months, 26 roles, the bank figures. `MONEY_TYPES` in `server/world/tests/replaying.py` gains `reserve_transfer`, and the set-up counts as three commands. The actor assertion of `test_replay.py` that child 6 made exact by kind gains two kinds: an `interfund_transfer` entry is by the staff member its event names as `made_by`, and a `bank_item` entry is by the system actor. One expectation is reversed on purpose. `server/world/tests/test_replay.py:373` replays through the 10th and then through the 31st and requires `--max-seconds` to fail with `first replay commands_replayed`. Under this child a month replayed on top of an earlier complete run is a clean replay, so that check now passes; the test requires that, and then lowers the earlier run's `commands_issued` by one in a copy of the report and requires the same check to fail under the same name. The assertion at `:513`, that a replay which needed a rerun after a crash fails the check, stays exactly as it is: such a run is the first in the report and replayed something. |
| `web/e2e/trial-balance.spec.ts` | February, 17 rows and 9 rows, March open. |
| `web/src/pages/Associations.test.tsx` | The fifth text of each expected row becomes `Trial balance · Bills · Bank`. |
| `scripts/check_month_close.sh` | As above. |
| `docs/specs/m1-4-replay-close.md` | Its amendment line also names this spec: two months, 26 accounts, the bank. |

## Known limits accepted for this slice

- A match cannot be undone. A wrong manual match stays until the corrections child.
- A bank account opens only on the ledger's first day, and there is one per cash account.
- A fee on the reserve account and interest on the operating account are refused.
- An association with a ledger and no bank account closes without a reconciliation. The replay always opens both accounts.
- `post_journal_entry` can still credit cash without the cash check or the association lock, and `reverse_journal_entry` can reverse a general entry that brought cash in after that cash was spent. Either can take the books' cash below zero. Since child 6 only a person can carry either out.
- A bank fee is recorded even when it takes the books' cash below zero.
- Money moves only from the operating account to the reserve account.

## Rollback Plan

Revert the merge commit. The migration has reverse SQL. `make reset` discards the database, and `make check` rebuilds it.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| Chart, five models, migration, fence, triggers | 1.5 days | 1.5 hours |
| Seven commands | 3 days | 3 hours |
| `bank_problems`, the close | 1 day | 1 hour |
| Endpoints and page | 1.5 days | 1.5 hours |
| Replay, `reconcile_month`, oracle, `verify_ledger`, script | 2 days | 2 hours |
| Fixture, the 39 count edits, tests, deliberate breaks, gate | 2.5 days | 3 hours |

## Files Reference

| File | Change |
|---|---|
| `server/ledger/chart.py` | Two accounts |
| `server/ledger/models.py`, `server/ledger/migrations/0005_bank.py` | Five models, the wider key on `journal_line`, two entry kinds |
| `server/ledger/commands/open_bank_account.py`, `import_bank_statement.py`, `match_bank_statement.py`, `match_bank_line.py`, `record_bank_item.py`, `transfer_between_funds.py`, `reconcile_bank_account.py`, `__init__.py` | Seven commands |
| `server/ledger/bank.py` | The matching rules and the four figures of rule 9, shared by the commands, the check and the endpoint |
| `server/ledger/checks.py`, `server/ledger/commands/close_period.py` | `bank_problems`, two link rules, the close |
| `server/ledger/api.py` | Two endpoints |
| `server/world/replay.py`, `oracle.py`, `management/commands/reconcile_month.py`, `verify_ledger.py` | Bank accounts, transfers, reconciliation, 26 roles |
| `scripts/check_month_close.sh` | Two months |
| `web/src/pages/Bank.tsx`, `Bank.test.tsx`, `web/src/pages/Associations.tsx`, `web/src/App.tsx` | The page, link and route |
| `web/e2e/bank.spec.ts`, `web/e2e/trial-balance.spec.ts` | Browser tests |
| `web/openapi.json`, `web/src/api/schema.d.ts`, `web/src/api/commands.typecheck.ts` | Regenerated; new operations |
| `docs/decision-logs/0024-m1-child-7-choices.md` | Choices the spec left open |
| `docs/progress/m1.md` | Progress lines, deviations, and proposed `CLAUDE.md` text for the longer `make check` |

## Out of Scope

- Real bank feeds and real statement file formats (M5).
- Undoing a match, voiding a transfer, returned owner payments, stopped checks.
- Several bank accounts for one fund, certificates of deposit, sweep accounts.
- Transfers from the reserve account back to the operating account, and loans between funds.
- A screen that imports a statement or matches a line. The page is read-only.
- An agent that proposes matches. That is the month-end close assistant, in M4.
- Closing all 24 months or more than one association at full scale.

## Related

- `docs/specs/m1-ledger.md`: parent, and ledger rule 9.
- `docs/specs/m1-5-world-bank.md`: the bank's side of the world.
- `docs/specs/m1-6-vendor-payments.md`: the payments this matches, and the cash lock this shares.
- `docs/specs/m1-4-replay-close.md`: the close, the replay and the oracle this extends.
- `docs/decision-logs/0021`: the founder's choices and the design.
