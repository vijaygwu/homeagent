# M1 child 1: world money, version 1

Parent: `docs/specs/m1-ledger.md`. Branch: `m1-1-world-money`. Depends on nothing; may be built while child 2 is built.

## Context

The synthetic world is what the ledger is tested against. Its people, units and events are sound, but its money is not: associations are invoiced far more than they bill, start with no cash, and have no reserve share. A ledger built on it would be correct and would still show every association deep in deficit, and its expected numbers would change the day the world is fixed. So the world is fixed first.

## Current State

Verified 2026-11-24 on `main` at `827a8f2`, seed 1, full scale:

- `server/world/generator.py:305` draws each association's 2025 monthly assessment (`100 * randrange(150, 651)` cents) and its 2026 raise. Nothing else about money is drawn per association.
- `server/world/generator.py:235` draws each vendor invoice's amount from a fixed range per trade (`params.INVOICE_CENTS`), whatever the association's size. `invoice_count` at line 147 gives 10 to 60 invoices a month.
- In 46 of 50 associations the 2025 invoices exceed the 2025 assessments. The ratio runs from 0.82 (`assoc-005`, 205 units) to 17.99 (`assoc-032`, 20 units).
- `world.json` is 2,123,163 bytes, SHA-256 `14ee5c4b39cc33c44d2df5702ef1c78fdd29536fe1be54ce1a3c40caca27c42b`. `events.jsonl` has 209,245 lines, SHA-256 `0c6317aed113b6713272a9d004dbbb0728c60dc0634999ae8be7a8cfdb34ea97`.
- Event counts by type: `assessment_due` 89,198; `payment_received` 87,217; `vendor_invoice_received` 24,480; `service_request` 7,200; `violation_observed` 650; `arc_request_submitted` 500.
- `test_small_world_bytes_are_pinned` in `server/world/tests/test_generator.py:109` pins the small world's two hashes in `SMALL_SEED_1_HASHES`.
- The loader sends only the fields each command's `Payload` declares (`server/world/loader.py:191`), so new fields on an association do not reach `create_association`.

## Proposed Change

Change the generator so that, for every association, operating invoices stay below operating income, reserve invoices stay below what the reserve fund holds, and the books open with cash. Keep every person, unit, vendor, date and payment exactly as it is today.

### A second random stream

All new draws come from a second generator, `money = random.Random(seed + params.MONEY_SEED_OFFSET)` with `MONEY_SEED_OFFSET = 1_000_003`. The first generator's draws do not move, so nothing that exists today changes except invoice amounts. The rules of `docs/specs/m0-3-synthetic-world.md` for the first generator apply to the second: integer arithmetic only, and only `randrange`.

`generate()` creates both and passes `money` to `build_world`. `build_events` needs no generator for the new rules.

### New association fields

After the existing association loop, for each association in key order, four draws from `money`, in this order:

| Draw | Parameter | Value |
|---|---|---|
| reserve percent | `RESERVE_PERCENT_RANGE = (10, 31)` | `r` |
| operating spend percent | `OPERATING_SPEND_PERCENT_RANGE = (82, 98)` | `s` |
| opening operating months | `OPENING_OPERATING_MONTHS_RANGE = (2, 4)` | `mo` |
| opening reserve months | `OPENING_RESERVE_MONTHS_RANGE = (12, 61)` | `mr` |

With `units` the association's unit count, and `a25`, `a26` its monthly assessment in each year:

```
reserve_cents_2025 = (a25 * r + 50) // 100
reserve_cents_2026 = (a26 * r + 50) // 100
opening_operating_cash_cents = units * (a25 - reserve_cents_2025) * mo
opening_reserve_cash_cents   = units * reserve_cents_2025 * mr
```

Each association object in `world.json` gains `reserve_cents_2025`, `reserve_cents_2026`, `operating_spend_percent`, `opening_operating_cash_cents` and `opening_reserve_cash_cents`. `reserve_cents_<year>` is the monthly reserve share per unit and is part of `assessment_cents_<year>`, not added to it.

### Event changes

- `assessment_due` gains `reserve_cents`: `reserve_cents_<year> * months`, where `months` is 1, 3 or 12 for the period. `amount_cents` is unchanged.
- `vendor_invoice_received` gains `fund`: `"reserve"` when the trade is roofing, painting or paving, otherwise `"operating"`.
- `vendor_invoice_received` gains `weight`: the number `draw_invoice` draws today as the amount, from the trade's range in `params.INVOICE_CENTS`. Keeping it in the file lets a test recompute every amount and lets the file be compared with today's.
- `vendor_invoice_received.amount_cents` is recomputed. `draw_invoice` is unchanged and its amount draw is the invoice's `weight`. After all of one association's invoices for one month are drawn, with `year` the month's year:

```
operating_income = units * (assessment_cents_<year> - reserve_cents_<year>)
reserve_income   = units * reserve_cents_<year>
target           = operating_income * operating_spend_percent // 100
total_weight     = sum of the weights of that month's operating invoices

reserve_weight   = sum of the weights of that month's reserve invoices

operating invoice: amount_cents = weight * target // total_weight
reserve invoice:   amount_cents = weight * reserve_income // max(reserve_weight, params.RESERVE_INVOICE_DIVISOR)
```

`RESERVE_INVOICE_DIVISOR = 9_000_000`, the highest reserve weight. A single reserve invoice is therefore at most one month of the association's reserve income, and all the reserve invoices of one month together are at most one month of it. Its net assets (opening cash, plus reserve assessments billed, less reserve invoices) therefore stay above zero for any seed, by this count through the end of any month `m`: the reserve invoices dated so far are at most the sum of `reserve_income` over the months so far; the reserve assessments billed so far are at least that same sum, exactly it for monthly billing and more for quarterly and annual billing, which bill a whole period on its first day; so assessments billed less invoices is zero or more, and the opening cash, which is at least twelve months of income, keeps the total above zero. This is a statement about what the fund is worth, not about cash in its bank account: moving cash between the funds is a later child. A month with no operating invoice, or no reserve invoice, scales nothing of that kind.

Every amount is above zero for any seed: the smallest possible operating amount is 71 cents (weight 15,000, the smallest target of 172,200 cents, the largest total weight of 36,000,000) and the smallest possible reserve amount is 11 cents.

No other event changes. The sort order and `seq` rules are unchanged.

### What stays the same, and how it is proved

- `world.json` with the five new keys removed from every association is byte-identical to today's file. A test rebuilds that form and compares its SHA-256 with today's hash: `14ee5c4b39cc33c44d2df5702ef1c78fdd29536fe1be54ce1a3c40caca27c42b` at full scale and `f7d4289624791edda39d4ce9ee3832c1f7f8e3296a52dfcc802f125cd845f80c` at small scale.
- Every event is unchanged apart from the three new fields and invoice amounts. A test normalizes `events.jsonl` line by line, in file order: parse the line; remove `reserve_cents` and `fund` if present; when `type` is `vendor_invoice_received`, set `amount_cents` to the line's `weight` and remove `weight`; write the object back in the file's own form (`sort_keys=True`, compact separators, ASCII, one trailing newline). The result must be byte-identical to today's `events.jsonl`, so its SHA-256 is today's: `0c6317aed113b6713272a9d004dbbb0728c60dc0634999ae8be7a8cfdb34ea97` at full scale and `07e0f454aa1fc07e2d5aca9c3ebd541b2b91cdd66f67af5bfad6b6b96f70cca3` at small scale (the second value of `SMALL_SEED_1_HASHES` on `main`). This covers every date, vendor, description, invoice number, weight, payment and non-money event, and the order of the lines.

### Files that follow

Five existing tests or fixtures change, each reported as rule 3 requires. Every assertion they make that this child does not contradict stays as it is:

- `test_small_world_bytes_are_pinned` (`server/world/tests/test_generator.py:109`): `SMALL_SEED_1_HASHES` is re-recorded.
- `test_generator_draws_only_with_the_allowed_calls` (`server/world/tests/test_generator.py:233`): it requires exactly one `random.Random` call. It becomes exactly two, and it gains `methods_on("money") == {"randrange"}`. The assertions about `rng` and `fake` are unchanged.
- `test_invoices_follow_the_vendor_and_trade_rules` (`server/world/tests/test_events.py:316`): it requires each amount to lie inside its trade's range in `INVOICE_CENTS`. That range now bounds `weight`, so the assertion is made on `weight` instead of `amount_cents`, and `amount_cents > 0` is added. Its other assertions are unchanged.
- `ARRAY_KEYS["associations"]` in `server/world/tests/test_world.py:32` gains the five new keys, and the event field tests gain the three new fields. `TOP_LEVEL_KEYS` is unchanged: the new fields are on each association, not at the top level.
- The `recorded()` fixture (`server/world/tests/test_generator.py:321`) calls `build_world` with its four arguments. It is updated to build and pass the second stream, seeded as `generate()` seeds it. What it asserts is unchanged.

Any other existing test that fails is a finding to report, not a test to change.

Two more things follow:

- `docs/specs/m0-3-synthetic-world.md` gains one line under its title: "Amended by `docs/specs/m1-1-world-money.md`: association money fields, invoice amounts and three event fields." Nothing else in that file changes.
- The loader, `verify_world` and `scripts/check_full_world.sh` are not changed. Their tests must still pass.

## Acceptance Criteria

- **L1-1.** For seed 1 at full scale, `world.json` with the five new association keys removed has SHA-256 `14ee5c4b39cc33c44d2df5702ef1c78fdd29536fe1be54ce1a3c40caca27c42b`. At small scale it has SHA-256 `f7d4289624791edda39d4ce9ee3832c1f7f8e3296a52dfcc802f125cd845f80c`, the first value of `SMALL_SEED_1_HASHES` on `main`.
- **L1-2.** For seed 1, the normalized `events.jsonl` described above has SHA-256 `0c6317aed113b6713272a9d004dbbb0728c60dc0634999ae8be7a8cfdb34ea97` at full scale and `07e0f454aa1fc07e2d5aca9c3ebd541b2b91cdd66f67af5bfad6b6b96f70cca3` at small scale, and at full scale the six event counts equal those in Current State.
- **L1-3.** At full and small scale for seed 1, a test builds its own `random.Random(seed + 1_000_003)`, makes the four draws for each association in key order (`randrange(10, 31)`, `randrange(82, 98)`, `randrange(2, 4)`, `randrange(12, 61)`), applies the four formulas above with the unit count taken from `world.json`, and finds all five new fields of every association exactly equal: `reserve_cents_2025`, `reserve_cents_2026`, `operating_spend_percent`, `opening_operating_cash_cents` and `opening_reserve_cash_cents`. The test's arithmetic is written out in the test and does not call the generator.
- **L1-3a.** Every invoice's `amount_cents` equals the value the formulas above give, recomputed in the test from the `weight` fields in the file and the association's fields in `world.json`, for operating and reserve invoices alike, at full and small scale. The test's arithmetic is written out in the test and does not call the generator.
- **L1-4.** For every association and every one of the 24 months with at least one operating invoice: the operating invoices of that month sum to at most `target` and to more than `target` minus the number of operating invoices that month. A month with none has an operating total of zero.
- **L1-5.** For every association: the operating invoices of each calendar year sum to less than the operating share of that year's assessments, counting every unit and every month.
- **L1-6.** For every association and every month: the reserve invoices of that month sum to at most that month's `reserve_income`. For every association and every month end: `opening_reserve_cash_cents` plus the reserve share of every assessment due through that day, minus every reserve invoice dated through that day, is above zero.
- **L1-7.** Every invoice amount is above zero.
- **L1-8.** Every `assessment_due` has `0 < reserve_cents < amount_cents`. Every `vendor_invoice_received` has `fund` of `reserve` exactly when its trade is roofing, painting or paving, and a `weight` inside its trade's range in `INVOICE_CENTS`, both ends included.
- **L1-9.** Two runs for seed 1 at full scale give equal hashes, also with different `PYTHONHASHSEED` values; seed 2 differs. `test_small_world_bytes_are_pinned` passes with the re-recorded hashes.
- **L1-10.** `world/generator.py` still imports nothing from `django.db`, `time`, `socket`, `urllib` or `http`, and still contains no call to `datetime.now`, `date.today` or `random.random`.
- **L1-11.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **L1-12.** No degradation of existing functionality: `make check` exits 0 from a clean state, including the full-world load and the browser test. After this child merges, `make check` exits 0 on `main`.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Unit | The four formulas for the association fields; operating scaling for one hand-written month (weights 1, 2, 3 against a target of 100 gives 16, 33, 50); reserve scaling for one invoice at the lowest and highest weight, and for two invoices of weight 9,000,000 against a reserve income of 1,000 (500 each); a month with no operating invoice | +7 |
| Integration | L1-1 to L1-9, with L1-3a, on the generated worlds for seed 1 at full and small scale | +11 |
| Property | For 20 random seeds at small scale: L1-3a, L1-4, L1-6, L1-7 and L1-8 hold | +1 |
| E2E | none new; the existing full-world check and browser test still pass | 0 |

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_entities_unchanged_by_money` | every entity of the world is as it was before this child | `world.json` without the five new keys hashes differently from the recorded value, at either scale | seed 1 only |
| `test_events_unchanged_by_money` | every event is as it was, apart from the three new fields and invoice amounts | the normalized event file is not byte-identical to the file generated before this child, at either scale, or an event count changes | seed 1 only |
| `test_invoice_amounts_follow_the_formulas` | each invoice is its weight's share of the month's target, in both funds | any invoice's amount differs from the amount recomputed from the weights in the file | the weights themselves are checked against today's file by the test above, for seed 1 only |
| `test_association_money_fields_follow_the_draws` | each association's reserve share, spend percent and opening cash are what the second stream and the formulas give | any of the five fields differs from the value the test derives from its own copy of the stream | seed 1, both scales; the test repeats the draw order, so a change of order in both places would agree |
| `test_operating_invoices_fit_income` | no association is invoiced more for operations than it bills | a month's operating invoices exceed the target, or a year's exceed the year's operating assessments | says nothing about cash received, only amounts billed |
| `test_reserve_net_assets_stay_positive` | the reserve fund is never invoiced for more than it is worth | a month's reserve invoices exceed that month's reserve income, or at some month end the opening reserve plus contributions billed is not above reserve invoices | counts contributions when billed, not when paid, so it says nothing about cash in the reserve bank account |

## Rollback Plan

Revert the merge commit. Generated worlds under `var/` are ignored files; `make world` rebuilds them.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| Parameters, second stream, association fields | 0.5 day | 45 minutes |
| Invoice scaling and event fields | 0.5 day | 45 minutes |
| Tests, re-recorded hashes, gate | 1 day | 1.5 hours |

## Files Reference

| File | Change |
|---|---|
| `server/world/params.py` | Six new parameters: `MONEY_SEED_OFFSET`, the four ranges, `RESERVE_INVOICE_DIVISOR` |
| `server/world/generator.py:305` | Association money fields from the second stream |
| `server/world/generator.py:517` | `reserve_cents` on assessments |
| `server/world/generator.py:575` | `fund` and `weight` on invoices; amounts scaled per association and month |
| `server/world/generator.py:722` | Second generator created and passed down |
| `server/world/tests/test_generator.py:109` | `SMALL_SEED_1_HASHES` re-recorded |
| `server/world/tests/test_generator.py:233` | Two `random.Random` calls; the second stream uses only `randrange` |
| `server/world/tests/test_events.py:316` | The amount-range assertion replaced |
| `server/world/tests/test_world.py:32` | `ARRAY_KEYS["associations"]` and the event field sets extended |
| `server/world/tests/test_generator.py:321` | `recorded()` passes the second stream |
| `server/world/tests/test_money.py` | New: the tests above |
| `docs/specs/m0-3-synthetic-world.md` | One amendment line |
| `docs/decision-logs/0012-m1-child-1-choices.md` | Choices the spec left open |
| `docs/progress/m1.md` | Progress lines and deviations |

## Out of Scope

- Any change to people, units, vendors, dates, payment draws or the four non-money event types.
- Vendor payment events, bank statements, late fees, budgets.
- Any change to the loader, `verify_world` or the action layer.
- Loading events into the database. That is child 4.

## Related

- `docs/specs/m1-ledger.md`: parent.
- `docs/specs/m0-3-synthetic-world.md`: the generator this amends.
- `docs/specs/m1-4-replay-close.md`: reads the new fields.
