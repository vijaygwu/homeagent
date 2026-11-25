# M1 child 3: owner and vendor ledgers, version 1

Parent: `docs/specs/m1-ledger.md`. Branch: `m1-3-owner-vendor-ledgers`. Depends on child 2 merged.

## Context

Child 2 gives a journal that only accepts balanced entries. This child adds the three things that happen most in an association's books: an assessment is billed to a unit, an owner pays, and a vendor's invoice arrives. Each is a command that keeps a document and posts one or more entries, so that what a unit owes and what a vendor is owed always agree with the general ledger.

## Current State

After child 2 merges (verified against `docs/specs/m1-2-ledger-core.md`, to be re-read on the merged code before starting):

- `server/ledger/posting.py` has `Line` and `post_entry`, the only writer of the journal.
- `set_up_ledger` creates the 24 accounts of the parent's chart. The roles this child uses: `operating_cash`, `assessments_receivable`, `prepaid_assessments`, `due_to_reserve`, `due_from_operating`, `operating_assessment_revenue`, `reserve_assessment_revenue`, `operating_payable`, `reserve_payable`, and the twelve `expense_<trade>` accounts.
- `journal_line` requires a unit on receivable and prepaid lines and a vendor on payable lines, and refuses either anywhere else.
- `execute()` turns a unique-key violation inside a handler into `rejected_invalid / duplicate` (`server/actions/execute.py:168`).
- There are no charge, payment or bill tables.

## Proposed Change

Four tables and three commands in the `ledger` app, a module of checks, and nothing on screen.

### Tables

In `server/ledger/migrations/0002_owner_vendor.py`. Same base columns, fence, `UNIQUE (company_id, id)` and two-column same-company constraints as child 2's tables; the wider references named below are added on top. All four are append-only: `UPDATE`, `DELETE` and `TRUNCATE` are revoked from the app role and refused for every role by triggers that reuse child 2's trigger function. The app role is left with `SELECT, INSERT`.

**`owner_charge`**: what a unit was billed.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `unit_id` | uuid | `(company_id, association_id, unit_id)` references `unit` |
| `kind` | text | `assessment` |
| `period_label` | text | `2025-01`, `2025-Q1` or `2025`: four digits, optionally followed by a hyphen and either a month `01` to `12` or a quarter `Q1` to `Q4`; a `CHECK` enforces it |
| `due_date` | date | |
| `amount_cents` | bigint | above zero |
| `reserve_cents` | bigint | from 0 to `amount_cents` |
| `entry_id` | uuid | the billing entry; `(company_id, association_id, entry_id)` references `journal_entry` |

Unique: `(company_id, unit_id, kind, period_label)`. Extra key: `UNIQUE (company_id, association_id, unit_id, id)`.

**`owner_payment`**: money received from a unit's owner.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `unit_id` | uuid | as above |
| `received_date` | date | |
| `amount_cents` | bigint | above zero |
| `method` | text | `ach`, `check` or `card` |
| `reference` | text | null, or 1 to 200 characters |
| `entry_id` | uuid | the receipt entry |

Extra key: `UNIQUE (company_id, association_id, unit_id, id)`.

**`owner_application`**: part of one payment used against one charge.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `unit_id` | uuid | as above |
| `charge_id`, `payment_id` | uuid | `(company_id, association_id, unit_id, charge_id)` references `owner_charge`, and `(company_id, association_id, unit_id, payment_id)` references `owner_payment`, so a charge and a payment of different units cannot be joined |
| `amount_cents` | bigint | above zero |
| `effective_date` | date | the later of the charge's `due_date` and the payment's `received_date` |
| `entry_id` | uuid | the entry whose lines record it |

**`vendor_bill`**: an invoice from a vendor.

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | |
| `vendor_id` | uuid | same-company reference to `vendor` |
| `invoice_number` | text | 1 to 100 characters |
| `invoice_date` | date | |
| `amount_cents` | bigint | above zero |
| `expense_account_id` | uuid | `(company_id, association_id, expense_account_id)` references `ledger_account` |
| `description` | text | 1 to 200 characters |
| `entry_id` | uuid | the entry |

Unique: `(company_id, vendor_id, invoice_number)`.

### How a payment meets a charge

A charge is open by its amount less its applications. A payment is unapplied by its amount less its applications. An application takes effect on the later of the two dates, because a charge is not owed before it is due and a payment cannot settle anything before it arrives.

- Until its effective date, the applied amount sits in "Prepaid assessments" for that unit.
- An application is recorded in the entry of the command that creates it when that entry's date is the effective date. Otherwise the command posts a separate `prepaid_application` entry dated the effective date: debit prepaid, credit receivable, both for that unit, memo "Prepaid applied". One such entry per effective date per command.
- Order: charges by `due_date` then ascending `id`; payments by `received_date` then ascending `id`. The `id` is the canonical tie-breaker everywhere; no separate creation sequence is kept. "Oldest first" is decided when a command runs, among the charges that are open and the payments that are unapplied at that moment.
- An application is never changed or moved. If a payment has been applied to a later charge and an earlier charge is billed afterwards, the earlier charge stays open until another payment arrives. So a unit can show a receivable and a prepaid balance on the same date. This is accepted, and tested.
- Both commands first lock the unit row with `select_for_update(no_key=True)`, so two commands on one unit never apply the same money twice.

For one unit as of a date `T`, write:

```
R = charges with due_date <= T              - applications with effective_date <= T
P = payments with received_date <= T        - applications with effective_date <= T
```

Then the unit's receivable lines dated on or before `T` sum to `R`, its prepaid lines sum to `-P` (a credit balance), and `R >= 0` and `P >= 0` always.

If any entry a command must post is dated in a month that has no period or is closed, `post_entry` ends the whole command as `no_period` or `period_closed`, and nothing of it is kept.

Each command does its work in this order, inside the handler's transaction: lock the unit as above; read the open charges or unapplied payments and plan the applications with `plan_applications`; build the complete lines of every entry; post each entry with `post_entry`; then insert the document row and the application rows, each with the id of the entry that records it. A unique-key violation on the document insert rolls the handler back, entries included, and ends the call as `duplicate`.

### Commands

In `server/ledger/commands/`. None sets `moves_money`. `association_of` returns the unit's association, or the payload's.

**`bill_assessment`**: roles `admin`, `accountant`.

Payload: `{unit_id, period_label, due_date: IsoDate, amount_cents, reserve_cents}`. `period_label` is a string of the form given in the table above, which as a regular expression is `^[0-9]{4}(-(0[1-9]|1[0-2]|Q[1-4]))?$`; anything else ends `validation_error`. `amount_cents` is `PositiveCents` (child 2: a strict integer from 1 to 10^12). `reserve_cents` is `Cents` (a strict integer from 0 to 10^12) and must not exceed `amount_cents`.

1. `not_set_up` if the unit's association has no ledger.
2. Plan the applications of the unit's unapplied payments, oldest first, up to the charge's amount.
3. Post one `assessment` entry dated `due_date`, memo "Assessment <period_label>", made of the lines below followed by the lines of step 4:

| Fund | Account role | Side | Amount |
|---|---|---|---|
| operating | `assessments_receivable`, this unit | debit | `amount_cents` |
| operating | `operating_assessment_revenue` | credit | `amount_cents - reserve_cents`, omitted when zero |
| operating | `due_to_reserve` | credit | `reserve_cents`, omitted when zero |
| reserve | `due_from_operating` | debit | `reserve_cents`, omitted when zero |
| reserve | `reserve_assessment_revenue` | credit | `reserve_cents`, omitted when zero |

4. For the payments received on or before `due_date`, the same entry also carries: debit `prepaid_assessments`, credit `assessments_receivable`, both for this unit, one pair for their total. For those received after `due_date`, post `prepaid_application` entries as above.
5. Insert the charge with the entry's id, then the application rows. A second charge for the same unit, kind and period label ends `duplicate` and nothing is kept.

Result: `{charge_id, entry_id, applied_cents}`.

**`record_owner_payment`**: roles `admin`, `accountant`.

Payload: `{unit_id, received_date: IsoDate, amount_cents: PositiveCents, method: "ach" | "check" | "card", reference: Text | None}`.

1. `not_set_up` if the unit's association has no ledger.
2. Plan the applications: walk the unit's open charges in order until the payment is used up.
3. Post one `owner_payment` entry dated `received_date`, memo "Payment received":

| Fund | Account role | Side | Amount |
|---|---|---|---|
| operating | `operating_cash` | debit | `amount_cents` |
| operating | `assessments_receivable`, this unit | credit | applied to charges due on or before `received_date`, omitted when zero |
| operating | `prepaid_assessments`, this unit | credit | the rest, omitted when zero |

4. For amounts applied to charges due after `received_date`, post `prepaid_application` entries dated each such `due_date`.
5. Insert the payment with the receipt entry's id, then the application rows.

Result: `{payment_id, entry_id, applied_cents, prepaid_cents}`, where `applied_cents` is everything applied to any charge and `prepaid_cents` is what remains unapplied.

**`record_vendor_invoice`**: roles `admin`, `manager`, `accountant`.

Payload: `{association_id, vendor_id, invoice_number, invoice_date: IsoDate, amount_cents, expense_account_id, description: Text}` with `invoice_number` of 1 to 100 characters and `amount_cents` of type `PositiveCents`. The memo "Invoice <invoice_number>" is then at most 108 characters, inside the journal's limit of 200.

Errors: `wrong_association` if the account is not the association's, which also covers an association with no ledger, since it has no accounts; `not_expense_account` if its type is not `expense`; `vendor_inactive` if the vendor's `is_active` is false; `duplicate` for a repeated invoice number of that vendor. Posts a `vendor_invoice` entry dated `invoice_date`, memo "Invoice <invoice_number>": debit the expense account; credit `operating_payable` or `reserve_payable`, whichever is in the expense account's fund, for this vendor. Result: `{bill_id, entry_id}`.

### Checks

`server/ledger/checks.py`. Each returns a list of problems as plain strings, empty when all is well, for one association as of a date. Child 4's close calls all four.

What a check reads is fixed by date, the same way for all four. With `T = as_of`:

- an entry is in scope if its `entry_date <= T`, and a line is in scope if its entry is;
- a charge is in scope if its `due_date <= T`, a payment if its `received_date <= T`, a bill if its `invoice_date <= T`;
- an application is in scope if its `effective_date <= T`.

A check reads only what is in scope, and "every" below means every one in scope. A charge's or payment's applications are counted against its full amount using the applications in scope. Nothing dated after `T` is added into a balance or a total, so damage dated in a later month does not stop an earlier month from closing; it stops the month it is dated in. For checking links, and only for that, a check does follow a reference out of the scope: a document in scope is compared with the entry it points at whatever that entry's date, and an application in scope is compared with its charge, its payment and its entry whatever their dates. A link that reaches a later date than the rules allow is the problem being looked for. The rows reached this way are not added into any balance.

- `owner_ledger_problems(association_id, as_of)`: for every unit, with `R` and `P` as defined above for `T = as_of`: the receivable lines sum to `R`; the prepaid lines sum to `-P`; `R >= 0`; `P >= 0`; no charge has applications totalling more than its amount, and no payment has applications totalling more than its amount.
- `vendor_ledger_problems(association_id, as_of)`: for every vendor and each of the two payable accounts, the lines dated by `as_of` sum to the negative of that vendor's bills in that fund dated by then.
- `interfund_problems(association_id, as_of)`: the `due_to_reserve` and `due_from_operating` balances sum to zero.
- `document_link_problems(association_id, as_of)`: totals can agree while lines or links are wrong, so every entry of a document kind dated by `as_of` is rebuilt from its documents and compared. Lines are compared as a multiset of `(account, unit, vendor, signed amount)`:
  - **`assessment` entry.** Exactly one charge points at it, and `entry_date` equals the charge's `due_date`. Every application that points at it is for that charge and has that `effective_date`. Its lines are exactly the lines of the `bill_assessment` table for the charge's `amount_cents` and `reserve_cents` and, if those applications total `a > 0`, one debit of `a` on `prepaid_assessments` and one credit of `a` on `assessments_receivable`, both for the charge's unit.
  - **`owner_payment` entry.** Exactly one payment points at it, and `entry_date` equals the payment's `received_date`. Every application that points at it is from that payment and has that `effective_date`. With those applications totalling `a`, its lines are exactly: a debit of `amount_cents` on `operating_cash`; a credit of `a` on `assessments_receivable` for the payment's unit if `a > 0`; a credit of `amount_cents - a` on `prepaid_assessments` for the payment's unit if that is above zero.
  - **`prepaid_application` entry.** No charge, payment or bill points at it. At least one application does; they all have the same unit and an `effective_date` equal to `entry_date`. With those applications totalling `a`, its lines are exactly one debit of `a` on `prepaid_assessments` and one credit of `a` on `assessments_receivable`, both for that unit.
  - **`vendor_invoice` entry.** Exactly one bill points at it, and `entry_date` equals the bill's `invoice_date`. Its lines are exactly a debit of `amount_cents` on the bill's expense account and a credit of `amount_cents`, for the bill's vendor, on the payable account of that expense account's fund.
  - **Every document points at an entry of its own kind and date.** Every charge points at an `assessment` entry dated its `due_date`, every payment at an `owner_payment` entry dated its `received_date` and every bill at a `vendor_invoice` entry dated its `invoice_date`, each of the document's association. A document that points at an entry of any other kind or date is a problem, whatever its amounts add up to. This is checked for every document in scope, wherever its entry is dated.
  - **Every application** has an `effective_date` equal to the later of its charge's `due_date` and its payment's `received_date`, and points at one of: its charge's entry, its payment's entry, or a `prepaid_application` entry.
  - **Every line on a sub-ledger account** is in an entry of one of those four kinds.

### Fixture

`build_company` runs, for each test company's first association: one `bill_assessment`, one `record_owner_payment` larger than the charge so that an application and a prepaid balance exist, and one `record_vendor_invoice`. `FENCED_TABLES` gains the four tables, and the counts that rise are updated. `expected_counts()` in `server/world/tests/loading.py:115` gains the four tables with a count of 0.

## Acceptance Criteria

Billing.

- **L3-1.** `bill_assessment` for 34,700 cents with 8,675 reserve posts one entry of five lines with exactly the accounts, sides and amounts of the table above, and the charge row links to it. With `reserve_cents` of 0 the entry has two lines, both in the operating fund.
- **L3-2.** A second bill for the same unit and period label ends `rejected_invalid / duplicate` and changes nothing. `reserve_cents` above `amount_cents`, an amount of 0, a float or a string amount end `rejected_invalid / validation_error`.
- **L3-3.** A unit of an association without a ledger ends `not_set_up`. A unit of another company ends `not_found`.

Payments.

- **L3-4.** A payment equal to one open charge credits the receivable for the full amount, leaves the charge with nothing open and the payment with nothing unapplied.
- **L3-5.** A payment smaller than the open charges is applied to the oldest due date first. With two charges of 100 due on different days and a payment of 150, the older has 0 open and the newer 50.
- **L3-6.** A payment with no open charge credits prepaid for the full amount. A later `bill_assessment` for that unit, due after the payment, debits prepaid and credits the receivable in its own entry, and reports `applied_cents`.
- **L3-7.** A payment received before the due date of an already billed charge credits prepaid in the receipt entry and posts a `prepaid_application` entry dated the due date. As of the day before the due date the unit shows a prepaid balance and no receivable; as of the due date it shows neither.
- **L3-8.** A charge billed with a due date before a payment that is already sitting in prepaid posts a `prepaid_application` entry dated the payment's `received_date`.
- **L3-9.** An overpayment leaves the excess in prepaid, and `prepaid_cents` in the result equals it.
- **L3-9a.** Out of order: bill February for 100 with its due date in February; receive 100 in January, which is applied to February; then bill January for 100. January's charge stays open, the payment's application is unchanged, and as of January 31 the unit shows a receivable of 100 and a prepaid balance of 100. As of February 1 it shows a receivable of 100 and no prepaid balance. A second payment of 100 then settles January. The check functions report no problem at any of those dates.

Vendor invoices.

- **L3-10.** An invoice coded to `expense_landscaping` debits that account and credits `operating_payable` for the vendor. One coded to `expense_roofing` debits it and credits `reserve_payable`. Each entry balances inside one fund.
- **L3-11.** The four error cases of `record_vendor_invoice` end with their codes and change nothing. The same invoice number from a different vendor is accepted.

Ties and invariants.

- **L3-12.** After the fixture's commands and after every scenario in L3-1 to L3-11, the four check functions return no problem for every date from the earliest entry to the latest.
- **L3-13.** Property: for any generated sequence of `bill_assessment`, `record_owner_payment` and `record_vendor_invoice` calls on three units and two vendors, with dates in any order inside the open periods: every fund's total is zero; the four check functions return no problem as of every month end; and for every unit, as of every date on which one of its entries is dated, `R >= 0` and `P >= 0`, that is, its receivable lines sum to zero or more and its prepaid lines sum to zero or less.
- **L3-14.** Each check function reports a problem when the thing it guards is broken on purpose, by rows the database accepts: an application row inserted with no lines behind it, pointing at an existing entry (`owner_ledger_problems`); a balanced entry inserted by raw SQL that debits a unit's receivable and credits revenue, with no charge (`owner_ledger_problems`); a bill row inserted pointing at an unrelated existing entry (`vendor_ledger_problems`); a balanced entry inserted by raw SQL that debits `due_from_operating` and credits `reserve_fund_balance` (`interfund_problems`); two bills of equal amount for two vendors, inserted by raw SQL with each pointing at the other's entry, so that every total still agrees (`document_link_problems`); an application inserted by raw SQL with an `effective_date` one day earlier than the rule gives (`document_link_problems`); a charge of 100 with `reserve_cents` of 25 inserted by raw SQL pointing at a balanced entry that debits the receivable 100 and credits operating revenue 100, with no reserve lines (`document_link_problems`); two units with equal payments on one date and no charges, inserted by raw SQL so that each payment's receipt entry credits the other unit's prepaid account, which leaves every unit's balance right (`document_link_problems`); a charge of 100, a payment of 100 and an application of 100 between them, all on one date and all inserted by raw SQL pointing at an existing `general` entry, which nets to zero in every balance (`document_link_problems`). An application that names one unit's charge and another unit's payment is refused by the database.
- **L3-14a.** Scope by date. With January and February both open and both sound, an application is inserted by raw SQL with an `effective_date` in February that is one day earlier than the rule gives. As of January 31 the four checks return no problem; as of February 28 `document_link_problems` reports it. Across the boundary: an application inserted by raw SQL with an `effective_date` of January 31 between a payment received in January and a charge due February 1 is reported by `document_link_problems` as of January 31, because its effective date is earlier than its charge's due date.
- **L3-15.** The four document tables refuse `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role, and are fenced: with company A set, no row of company B is visible or writable.
- **L3-16.** Two `record_owner_payment` calls for one unit, run at the same time in two real connections against one open charge, apply at most the charge's amount in total; the rest is prepaid.

Roles, replays, regressions.

- **L3-17.** Roles: `admin` and `accountant` get `executed` for all three; `manager` gets `executed` for `record_vendor_invoice` and `denied_permission` for the other two; `read_only` gets `denied_permission` for all three. An agent at the default level gets `proposed` and nothing is posted.
- **L3-18.** A replayed call returns the stored result and posts nothing more.
- **L3-19.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **L3-20.** No degradation of existing functionality: `make check` exits 0 from a clean state. After this child merges, `make check` exits 0 on `main`.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Unit | The application walk on hand-written charges and payments (pure function over amounts and dates): exact, partial, over, none, future-dated, late-billed | +8 |
| Integration, commands | L3-1 to L3-11 with L3-9a, L3-17, L3-18, in process and over HTTP; the boundary cases of `period_label` (each of the three forms accepted; `2025-13`, `2025-Q5`, `25-01` and an empty string refused) and of `invoice_number` (100 characters accepted, 101 refused) | +26 |
| Integration, checks | L3-12, L3-14, L3-14a | +9 |
| Integration, database | L3-15 | +4 |
| Property | L3-13 with Hypothesis, 100 examples | +1 |
| Real commit | L3-16 with two connections | +1 |
| Type check | Three commands added to `web/src/api/commands.typecheck.ts` | +3 calls |

The application walk is a pure function in `server/ledger/applications.py`. The commands call it; the unit tests exercise it without a database.

```python
@dataclass(frozen=True)
class OpenCharge:
    id: UUID | None          # None for the charge being billed, which has no row yet
    due_date: date
    open_cents: int

@dataclass(frozen=True)
class UnappliedPayment:
    id: UUID | None          # None for the payment being recorded
    received_date: date
    unapplied_cents: int

@dataclass(frozen=True)
class Planned:
    charge_id: UUID | None
    payment_id: UUID | None
    amount_cents: int
    effective_date: date     # the later of the two dates

def plan_applications(
    charges: Sequence[OpenCharge], payments: Sequence[UnappliedPayment]
) -> list[Planned]: ...
```

It sorts charges by `(due_date, id)` and payments by `(received_date, id)`, with a `None` id last, then walks both lists, applying the smaller of what is open and what is unapplied until one list is used up. `bill_assessment` passes the one new charge and all of the unit's unapplied payments; `record_owner_payment` passes all of the unit's open charges and the one new payment. The handler replaces the `None` id with the new row's id when it inserts the application rows.

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_bill_assessment_entry` | a billed assessment splits between the funds exactly as specified | any line's account, side or amount differs, or a fund does not balance | one unit, one amount |
| `test_payment_oldest_first` | a payment settles the oldest charge first | the newer charge is reduced before the older is settled | due dates differ; equal due dates are settled in ascending `id` order, tested separately with ids written by the test |
| `test_prepayment_becomes_prepaid_until_due` | money received early is a liability until the charge is due | the receivable goes below zero on any date, or prepaid is not cleared on the due date | one unit |
| `test_owner_and_vendor_ledgers_tie` | owner and vendor documents agree with the journal after any sequence of commands | a check function reports a problem, a fund is out of balance, or a balance goes negative | three units, two vendors, generated data |
| `test_checks_catch_a_broken_ledger` | each of the four checks is able to fail, including when every total still agrees | a deliberately broken ledger passes the check that guards it | nine kinds of damage only |
| `test_out_of_order_billing_keeps_applications` | a payment already applied is never moved, and the books still tie | an application changes after a later command, a balance goes below zero, or a check reports a problem | one unit, one sequence |
| `test_concurrent_payments_one_charge` | two payments at once cannot both settle the same charge | applications to the charge exceed its amount | two connections on one machine |

## Rollback Plan

Revert the merge commit. The migration has reverse SQL. `make reset` discards the database.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| Four models, migration, fence, triggers | 1 day | 1 hour |
| `plan_applications` and the two owner commands | 2 days | 2 hours |
| `record_vendor_invoice`, checks | 1 day | 1 hour |
| Fixture, tests, deliberate breaks, gate | 2 days | 2 hours |

## Files Reference

| File | Change |
|---|---|
| `server/ledger/models.py` | Four models |
| `server/ledger/migrations/0002_owner_vendor.py` | Tables, keys, triggers, grants, fence |
| `server/ledger/applications.py` | `plan_applications` |
| `server/ledger/checks.py` | Four check functions |
| `server/ledger/commands/bill_assessment.py`, `record_owner_payment.py`, `record_vendor_invoice.py` | Three commands |
| `server/ledger/commands/__init__.py` | Registers them |
| `server/ledger/tests/` | The tests above |
| `server/conftest.py:131` | `build_company` extended |
| `server/tenancy/tests/test_fence.py:23` | `FENCED_TABLES` extended |
| `server/world/tests/loading.py:115` | Four tables added to `expected_counts()` with 0 |
| `web/src/api/commands.typecheck.ts`, `web/openapi.json`, `web/src/api/schema.d.ts` | New operations |
| `docs/decision-logs/0014-m1-child-3-choices.md` | Choices the spec left open |
| `docs/progress/m1.md` | Progress lines and deviations |

## Out of Scope

- Late fees, fines, special assessments, any charge kind but `assessment`.
- Voiding a charge, reversing or refunding a payment, a returned payment.
- Paying a vendor bill, approving a bill, credit memos.
- A change of owner, and a previous owner's credit.
- Read endpoints and screens for owner or vendor ledgers.
- Closing a period (child 4).

## Related

- `docs/specs/m1-ledger.md`: parent.
- `docs/specs/m1-2-ledger-core.md`: the journal this posts to.
- `docs/decision-logs/0010`: how published statements show prepaid assessments and funds that owe each other.
