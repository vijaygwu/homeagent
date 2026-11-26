# M1 child 5: the world's bank, version 1

Parent: `docs/specs/m1-ledger.md`. Branch: `m1-5-world-bank`. Depends on nothing beyond `main`.

## Context

The synthetic world bills owners, receives their payments and receives vendor invoices. It never pays a vendor, has no bank and never moves the reserve share into the reserve account. Children 6 and 7 build vendor payments and bank reconciliation, and both are tested by replaying the world. So the world grows first, as it did in child 1: this child adds the events, and changes no ledger code.

## Current State

Verified 2026-11-25 on `main` at `f310090`, seed 1:

- `events.jsonl` at full scale has 209,245 lines, SHA-256 `a79cdcfda33cea47a98c494991bb6b2ad83fd12784021640a902f4e93a2f8fbc`. `world.json` has SHA-256 `c4a9cab4617f2fcda0b73c982a8ff59045c9dbc97078e52d9a161bffd59fb0dd`. At small scale the two hashes are `e5fdb951faabe5a7d068e6f8140b8dcef1b6fbb82eba2b6468cb580b005bccd1` (9,413 lines) and `253e3c4018587b87b71e6edb6d0dcfb581b9143335d4f328abddcae8b4fe315b`, the values of `SMALL_SEED_1_HASHES` in `server/world/tests/test_generator.py:42`.
- Six event types exist: `assessment_due` 89,198; `payment_received` 87,217; `vendor_invoice_received` 24,480; `service_request` 7,200; `violation_observed` 650; `arc_request_submitted` 500. None pays a vendor or describes a bank.
- `generate()` (`server/world/generator.py:872`) creates two random streams, `rng` and `money`, calls `build_world`, then `build_events(rng, world)` (`:825`), which sorts the events by `(date, type, association, seq)` (`:131`, `:865`). `seq` counts from 1 for each type, in the order the events are created, before the sort.
- A line of the file is `json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"` (`server/world/generator.py:125`).
- A payment's `method` is `ach`, `check` or `card`. 2% of assessments are never paid and 10% are paid late (`server/world/params.py:152`).
- Staff at full scale: one admin, six managers, two accountants, one read-only user. At small scale: one admin and one manager. Every association has one assigned manager in `staff_assignments`.
- `test_generator_draws_only_with_the_allowed_calls` (`server/world/tests/test_generator.py:233`) requires exactly two `random.Random` calls. `test_events_unchanged_by_money` and `test_entities_unchanged_by_money` (`server/world/tests/test_money.py:326`, `:340`) compare a normalized form of the files with the files from before child 1. `FULL_EVENT_COUNTS` (`test_money.py:70`) is compared for exact equality, so a new event type fails it. `test_money.py:305` allows the fields `fund`, `weight` and `reserve_cents` only on the event types that carry them today.
- `replay_events` passes over every event type it has no command for and counts it in `events_skipped` (`server/world/replay.py:295`). The oracle reads three types only (`server/world/oracle.py:99`).

## Proposed Change

Five new event types and two new fields on each association, all drawn from a third random stream. Every event and field that exists today stays byte for byte as it is.

### A third random stream

`bank = random.Random(seed + params.BANK_SEED_OFFSET)` with `BANK_SEED_OFFSET = 2_000_003`. `generate()` creates it and passes it to `build_world` and to a new function `build_bank_events(bank, world, events)`. The rules of `docs/specs/m0-3-synthetic-world.md` apply to it: integer arithmetic only, and only `randrange`. The first two streams' draws do not move.

### New association fields

In `build_world`, after the existing money draws, for each association in key order, two draws from `bank` in this order:

```
operating_bank_fee_cents = 100 * bank.randrange(10, 36)     # 10 to 35 dollars a month
reserve_interest_bps     = bank.randrange(50, 451)          # 0.50% to 4.50% a year
```

Both are written on the association in `world.json`. The loader does not send them anywhere.

### A plan for each invoice

`build_events` calls `build_bank_events` after it has created every event of the six existing types and before it sorts. For each `vendor_invoice_received` event in ascending `seq`, five draws from `bank`, always all five, in this order:

| Draw | Call | Use |
|---|---|---|
| `a` | `randrange(1, 6)` | approved `a` days after the invoice date |
| `p` | `randrange(3, 26)` | payment issued `p` days after the approval |
| `m` | `randrange(100)` | `ach` when `m < 60`, otherwise `check` |
| `ca` | `randrange(1, 3)` | an ACH payment reaches the bank `ca` days after it is issued |
| `cc` | `randrange(3, 21)` | a check reaches the bank `cc` days after it is issued |

Parameters in `server/world/params.py`: `APPROVAL_LAG_DAYS_RANGE = (1, 6)`, `PAYMENT_LAG_DAYS_RANGE = (3, 26)`, `ACH_PERCENT = 60`, `ACH_CLEAR_DAYS_RANGE = (1, 3)`, `CHECK_CLEAR_DAYS_RANGE = (3, 21)`, `BANK_FEE_DOLLARS_RANGE = (10, 36)`, `INTEREST_BPS_RANGE = (50, 451)`, `DEPOSIT_LAG_DAYS = {"ach": 1, "card": 2, "check": 2}`, `TRANSFER_DAY = 25`, `FIRST_CHECK_NUMBER = {"operating": 1001, "reserve": 5001}`.

Who acts: the approver of an association's bills is the staff key assigned to it in `staff_assignments`. The payer is `payers[i % len(payers)]`, where `i` is the association's index in key order, counted from 0, and `payers` is the sorted keys of the staff whose role is `accountant`, or, in a world with no accountant, of the staff whose role is `admin`. The approver and the payer of one association are therefore always different people.

### The walk

For each association in key order, with `fee` and `bps` its two new fields, keep this state:

- `available[account]` and `at_bank[account]` for the accounts `operating` and `reserve`, both starting at the association's opening cash for that fund. `at_bank` is the balance the bank shows. `available` is what may still be spent: what the bank holds, less payments issued that have not reached the bank, and never counting interest.
- `owed`, the reserve share billed and not yet transferred, starting at 0.
- the next check number of each account, starting at `FIRST_CHECK_NUMBER`, and the next ACH number of the association, starting at 1.

Then, for each day from 2025-01-01 through 2026-12-31, in this order:

1. **Receipts.** Each `payment_received` of the association dated that day joins the deposit batch `(that day, method)`, which reaches the bank `DEPOSIT_LAG_DAYS[method]` days later. `owed` rises by the `reserve_cents` of every `assessment_due` of the association dated that day.
2. **Transfer.** If the day of the month is `TRANSFER_DAY`: `t = min(owed, available["operating"])`. If `t > 0`, create a `reserve_transfer` of `t`; `available["operating"]` falls by `t`, `available["reserve"]` rises by `t`, and `owed` falls by `t`.
3. **Approvals.** For each plan approved that day, in ascending invoice `seq`, create a `vendor_bill_approved`.
4. **Payments.** For each plan issued that day, in ascending invoice `seq`, with `account` the invoice's `fund`: if `available[account]` is below the invoice's amount, the invoice is never paid. Otherwise create a `vendor_payment_issued` for the invoice's full amount and lower `available[account]` by it. A check takes the account's next check number, which then rises by one, and has a null `reference`. An ACH payment takes the reference `ACH-` followed by the association's next ACH number in six digits, which then rises by one, and has a null `check_number`.
5. **The bank's lines of the day**, created in this order, each a `bank_transaction`:
   - one `deposit` for each batch that reaches the bank that day, ordered by method in the order `ach`, `card`, `check` and then by received date: account `operating`, direction `in`, the sum of the batch, reference `DEP-<method>-<received date>`, description `Deposit of <method> payments received <received date>`. It raises `at_bank` and `available`.
   - one line for each payment that reaches the bank that day, in the order the payments were issued, on the payment's account, direction `out`: kind `check` with the check number in decimal as reference and `Check <number>` as description, or kind `ach` with the payment's reference and `ACH payment <reference>`. It lowers `at_bank`.
   - if step 2 made a transfer: a `transfer` on `operating`, direction `out`, reference `TRF-<YYYY-MM>`, description `Transfer to reserve account`; then a `transfer` on `reserve`, direction `in`, the same reference, description `Transfer from operating account`. They change `at_bank`.
6. **Month end.** On the last day of a month, after step 5:
   - if `available["operating"] >= fee`: a `fee` on `operating`, direction `out`, reference `FEE-<YYYY-MM>`, description `Monthly service fee`, which lowers `at_bank` and `available`;
   - `interest = at_bank["reserve"] * bps // 120_000`; if it is above zero: an `interest` on `reserve`, direction `in`, reference `INT-<YYYY-MM>`, description `Interest`, which raises `at_bank` only;
   - two `bank_statement` events, `operating` then `reserve`, each with the month as `period`, the balance at the start of the month, the balance now, and the number of bank lines of that account in the month.

Nothing is created with a date after 2026-12-31: an approval, a payment, a deposit or a clearing that would fall later does not exist. `seq` counts from 1 for each new type in the order the walk creates the events. The new events are then sorted together with the old ones by the existing key.

`available` can never go below zero, because every step that lowers it checks it first. `at_bank` equals `available` plus the payments issued and not yet at the bank plus the interest credited, so the bank balance of either account never goes below zero, for any seed.

### The new events

Keys in the file's alphabetical order. No new event carries `fund`, `weight` or `reserve_cents`.

| Type | Fields besides `association`, `date`, `seq`, `type` |
|---|---|
| `vendor_bill_approved` | `approved_by` (staff key), `invoice_number`, `vendor` |
| `vendor_payment_issued` | `account` (`operating` or `reserve`), `amount_cents`, `check_number` (integer or null), `invoice_number`, `method` (`ach` or `check`), `paid_by` (staff key), `reference` (string or null), `vendor` |
| `reserve_transfer` | `amount_cents`, `made_by` (staff key, the association's payer) |
| `bank_transaction` | `account`, `amount_cents` (above zero), `description`, `direction` (`in` or `out`), `kind` (`deposit`, `check`, `ach`, `transfer`, `fee` or `interest`), `reference` |
| `bank_statement` | `account`, `closing_balance_cents`, `line_count`, `opening_balance_cents`, `period` (`YYYY-MM`); its `date` is the last day of the month |

### What stays the same, and how it is proved

- `world.json` with `operating_bank_fee_cents` and `reserve_interest_bps` removed from every association is byte-identical to today's file.
- `events.jsonl` with every line of the five new types removed is byte-identical to today's file.
- The two existing tests that compare with the files from before child 1 keep doing so: their normalization first removes the two new association keys and the lines of the five new types.

### What the founder should see

A prototype that shares no code with the repository (`../homeagent-spike/m1b/bank_world.py`, outside the repository, optional reference only) applied these rules to today's files on 2026-11-25. If the build follows this spec it gives the same figures. A difference means the spec was read differently from how it was meant and is reported, not hidden.

For seed 1 at full scale: 313,111 events. The new ones: 24,387 `vendor_bill_approved`, 23,939 `vendor_payment_issued` (14,425 ACH and 9,514 checks), 930 `reserve_transfer`, 52,210 `bank_transaction` (24,214 deposits, 14,399 ACH, 9,337 checks, 1,860 transfers, 1,200 fees, 1,200 interest) and 2,400 `bank_statement`. No invoice goes unpaid for lack of cash, no transfer is smaller than what is owed, and no fee is skipped. 93 invoices are never approved and 541 never paid, all because the date would fall after 2026-12-31.

For `assoc-001` (fee 25.00 a month, interest 3.76% a year):

| | January 2025 | February 2025 |
|---|---|---|
| Bills approved in the month | 37 | 46 |
| Payments issued | 21 (19 operating for 26,579.66; 2 reserve for 17,839.06) | 38 |
| Reserve transfer on the 25th | 23,596.00 | 23,596.00 |
| Operating statement: opening, closing, lines | 141,576.00; 253,236.37; 56 | 253,236.37; 263,276.34; 78 |
| Reserve statement: opening, closing, lines | 802,264.00; 814,688.42; 3 | 814,688.42; 836,775.35; 3 |
| Interest credited to reserve | 2,544.71 | 2,613.70 |

## Acceptance Criteria

- **L5-1.** For seed 1, `world.json` with the two new keys removed from every association has SHA-256 `c4a9cab4617f2fcda0b73c982a8ff59045c9dbc97078e52d9a161bffd59fb0dd` at full scale and `253e3c4018587b87b71e6edb6d0dcfb581b9143335d4f328abddcae8b4fe315b` at small scale.
- **L5-2.** For seed 1, `events.jsonl` with the lines of the five new types removed has SHA-256 `a79cdcfda33cea47a98c494991bb6b2ad83fd12784021640a902f4e93a2f8fbc` at full scale and `e5fdb951faabe5a7d068e6f8140b8dcef1b6fbb82eba2b6468cb580b005bccd1` at small scale.
- **L5-3.** At both scales for seed 1, a test builds its own `random.Random(seed + 2_000_003)`, makes the two draws for each association in key order and then the five draws for each invoice in ascending `seq`, and finds: both new fields of every association equal; every `vendor_bill_approved` dated the invoice date plus `a` days, with the association's assigned manager as `approved_by`; every `vendor_payment_issued` dated `p` days after its approval, with the drawn method, the invoice's fund as `account`, the invoice's amount, and the association's payer as `paid_by`; and, for each payment whose clearing date is on or before 2026-12-31, its bank line dated `ca` or `cc` days after it. The test's arithmetic is written out in the test and does not call the generator.
- **L5-4.** Every invoice has at most one approval and at most one payment. A payment exists only for an approved invoice. An invoice has no approval exactly when the approval date falls after 2026-12-31.
- **L5-5.** For each association and account, the check numbers of its payments, in date order and then `seq` order, are consecutive from `FIRST_CHECK_NUMBER`. The ACH references of an association are `ACH-000001` onward without a gap, in the same order. A check has a null `reference` and an ACH payment a null `check_number`.
- **L5-6.** A test recomputes `owed`, `available` and `at_bank` for every association from the events in the file, by the rules of the walk written out in the test, and finds: on the 25th of every month, for every association, there is exactly one `reserve_transfer` when `min(owed, available["operating"])` at that moment is above zero, equal to it, and none when it is zero; no `reserve_transfer` exists on any other day; an invoice whose issue date is on or before 2026-12-31 has no payment exactly when `available` was below its amount; `available` and `at_bank` never go below zero.
- **L5-7.** Every `deposit` line equals the sum of the `payment_received` events of its association with the received date and method in its reference, and is dated the method's lag after that date. Every batch whose bank date is on or before 2026-12-31 has exactly one deposit line. Every payment whose bank date is on or before 2026-12-31 has exactly one `check` or `ach` line with its amount, account and reference. Every `reserve_transfer` has exactly two `transfer` lines on its date, `out` on `operating` and `in` on `reserve`, of its amount.
- **L5-8.** For every association and month, by the walk recomputed in the test: there is exactly one `fee` line, on the month's last day, on `operating`, for the association's `operating_bank_fee_cents`, when `available["operating"]` covered it at that moment, and none otherwise; and there is exactly one `interest` line, on the month's last day, on `reserve`, equal to the reserve balance at the bank before it times `reserve_interest_bps` divided by 120,000, rounded down, when that amount is above zero, and none otherwise. No fee or interest line exists on any other day or account.
- **L5-9.** Every association has 24 statements for each account. Each statement's opening balance is the closing balance of the month before, or the opening cash for January 2025. Its closing balance is its opening balance plus the `in` lines less the `out` lines of that account dated in the month, and `line_count` is their number.
- **L5-10.** For seed 1 at full scale the counts by type and by bank line kind equal those under "What the founder should see", and the files have SHA-256 `c9fa4b5dee1f41a96e95b036df9be540e551aa550ac059f8a330113ed0b95e33` (`world.json`) and `b4dc919288dc94e9e760320b11eb843a1a008865c6bf9204f4a609fe7a06336c` (`events.jsonl`). At small scale they have `b2d6231e98760927467777d5bd12929765287d62270cb636b8371acdf4bbb515` and `c258cdfa430039730674cdc4b58c4a9f021fd3983cb53106ef935c3c4aba16d5`, which become the new `SMALL_SEED_1_HASHES`. If a hash differs while L5-1 to L5-9 pass, the agent stops and reports the hashes it got and its counts by type, by bank line kind and by association for `assoc-001` beside those in this spec. It does not change the expected value.
- **L5-11.** For `assoc-001` at full scale, the figures of the table under "What the founder should see" are found in the file by a test whose expected values are written out.
- **L5-12.** Two runs for seed 1 at full scale give equal hashes, also with different `PYTHONHASHSEED` values; seed 2 differs.
- **L5-13.** `test_generator_draws_only_with_the_allowed_calls` requires exactly three `random.Random` calls and `methods_on("bank") == {"randrange"}`. `world/generator.py` still imports nothing from `django.db`, `time`, `socket`, `urllib` or `http`.
- **L5-14.** `make check` exits 0 with no change to `server/world/replay.py`, `server/world/oracle.py`, the loader or any file under `server/ledger/`: the replay of `assoc-001` for January still issues 781 commands, and `verify_ledger` still passes.
- **L5-15.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **L5-16.** No degradation of existing functionality: `make check` exits 0 from a clean state. After this child merges, `make check` exits 0 on `main`.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Unit | The walk on a hand-written association of 2 units for two months, every expected event written out: a deposit batch of two payments, a check that clears in the next month, a transfer smaller than what is owed because cash is short, an invoice never paid for lack of cash, a fee skipped, interest rounded down | +6 |
| Integration | L5-1 to L5-13 on the generated worlds for seed 1 at full and small scale | +14 |
| Property | For 20 random seeds at small scale: L5-4 to L5-9 hold | +1 |
| E2E | none new; the existing full-world check, month close and browser tests still pass | 0 |

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_events_unchanged_by_bank` | every event that existed before this child is as it was | the file without the five new types is not byte-identical to the file generated before this child, at either scale | seed 1 only |
| `test_entities_unchanged_by_bank` | every entity of the world is as it was | `world.json` without the two new keys hashes differently from the recorded value, at either scale | seed 1 only |
| `test_bank_plans_follow_the_draws` | each bill is approved, paid and cleared on the days the third stream gives, by the right people | any date, method, account, amount or staff key differs from the value the test derives from its own copy of the stream | seed 1, both scales; the test repeats the draw order, so a change of order in both places would agree |
| `test_cash_never_runs_out` | no payment, transfer or fee is made that the account cannot cover, and the bank never shows a negative balance | `available` or `at_bank` goes below zero, a transfer differs from `min(owed, available)`, or an invoice goes unpaid for any reason but lack of cash or the end of the world | the availability rule itself is written out a second time in the test |
| `test_bank_lines_match_what_happened` | the bank shows each deposit, payment and transfer once, for the right amount, on the right day | a batch, a payment or a transfer has no line, two lines, or a line of another amount or date | says nothing about how a real bank groups deposits |
| `test_statements_add_up` | each month's statement continues from the last and adds up | an opening balance differs from the previous closing balance, or a closing balance or line count differs from the lines | 24 months, two accounts per association |
| `test_world_bank_figures_for_seed_1` | the world the ledger children are tested against is the one their specs quote | a count, a hash or a figure of `assoc-001` differs from the value written in this spec | seed 1 only; the values come from a prototype of this spec |

## Files that follow

These existing tests or fixtures change, each reported as rule 3 requires. Every assertion they make that this child does not contradict stays as it is:

- `SMALL_SEED_1_HASHES` (`server/world/tests/test_generator.py:42`): re-recorded to the values of L5-10.
- `test_generator_draws_only_with_the_allowed_calls` (`test_generator.py:233`): three `random.Random` calls, and the third stream uses only `randrange`.
- The `recorded()` fixture (`test_generator.py:321`): builds and passes the third stream as `generate()` does.
- `test_events_unchanged_by_money` and `test_entities_unchanged_by_money` (`server/world/tests/test_money.py:326`, `:340`): the normalization removes the two new keys and the lines of the five new types before it does what it does today. `FULL_EVENT_COUNTS` gains the five new counts. The event test counts types inside its normalization loop today; it now counts every line of the file first, the five new types included, and then leaves those lines out of the stream it hashes.
- The exact set of event types and the exact fields of each type in `server/world/tests/test_events.py:16`, `:95`, `:177`, and the counts at `:117`: extended with the five new types.
- `ARRAY_KEYS["associations"]` in `server/world/tests/test_world.py:32`: gains the two new keys.
- `test_events_name_units_of_their_own_association` (`server/world/tests/test_events.py:183`): it requires an event with no `unit` field to be a vendor invoice. An event of one of the five new types may also have none. Its check that every event's association exists stays, and so does everything it says about events that have a unit.
- Any other existing world test that names the event types one by one gains the five new types, and the edit is reported.
- `docs/specs/m0-3-synthetic-world.md` gains one line under its title: "Amended by `docs/specs/m1-5-world-bank.md`: two association fields and five event types for vendor payments and the bank." `docs/progress/m1.md` records the new hashes.

Any other existing test that fails is a finding to report, not a test to change.

## Rollback Plan

Revert the merge commit. Generated worlds under `var/` are ignored files; `make world` rebuilds them.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| Parameters, third stream, association fields, plans | 0.5 day | 45 minutes |
| The walk and the five event types | 1.5 days | 1.5 hours |
| Tests, re-recorded hashes, gate | 1.5 days | 2 hours |

## Files Reference

| File | Change |
|---|---|
| `server/world/params.py` | The eleven parameters named above |
| `server/world/generator.py:463` | Two association fields from the third stream |
| `server/world/generator.py:825` | `build_events` calls `build_bank_events` before the sort |
| `server/world/generator.py` | New `build_bank_events`: plans and the walk |
| `server/world/generator.py:872` | Third generator created and passed down |
| `server/world/tests/test_bank.py` | New: the tests above |
| `server/world/tests/test_generator.py`, `test_money.py`, `test_events.py`, `test_world.py` | The edits listed under "Files that follow" |
| `docs/specs/m0-3-synthetic-world.md` | One amendment line |
| `docs/decision-logs/0022-m1-child-5-choices.md` | Choices the spec left open |
| `docs/progress/m1.md` | Progress lines, deviations, the new hashes |

## Out of Scope

- Any change to people, units, vendors, invoices, owner payments or the four non-money event types.
- Any ledger code, the replay, the oracle and `verify_ledger`. Children 6 and 7 read the new events.
- Weekends and bank holidays: lags are counted in calendar days.
- Card processing fees, returned payments, stopped checks, part payments, one payment for several invoices.
- Late fees and budgets.

## Related

- `docs/specs/m1-ledger.md`: parent.
- `docs/specs/m1-1-world-money.md`: the first change to the world's money, whose method this follows.
- `docs/specs/m1-6-vendor-payments.md`, `docs/specs/m1-7-bank-reconciliation.md`: read the new events.
- `docs/decision-logs/0021`: the founder's choices and the design.
