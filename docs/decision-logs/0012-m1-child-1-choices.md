# 0012: Choices made while building M1 child 1, world money

Date: 2026-11-24
Decided by: the implementing agent, inside the room `docs/specs/m1-1-world-money.md` leaves. The founder accepted them as they stand on 2026-11-25, on the session's summary and without going through each item.

Scope: the generator's money rules and their tests. The spec fixes every number that reaches `world.json` and `events.jsonl`, so none of the items below changes a byte of either file. They are about how the code and the tests are arranged.

## Decision

### The generator

1. **`build_world(rng, money, fake, seed, scale)`.** The spec says `generate()` passes the second stream to `build_world` and does not say where. It is the second argument, next to the first stream, and `_associations` takes it in the same place.
2. **The four draws are one function, `draw_money_plan(money)`,** which returns a `MoneyPlan`, the way `draw_unit_plan` returns a `UnitPlan`. `_associations` calls it in a second loop after the existing one, in key order, and adds the five fields to the association it already built.
3. **The formulas are small functions of their own:** `reserve_share`, `opening_operating_cash`, `opening_reserve_cash`, `month_budget` (the month's operating target and reserve income) and `invoice_amounts` (one association's month of `(fund, weight)` pairs turned into cents). `_invoices` draws a month's invoices exactly as before, then calls the last two and fills in `amount_cents`.
4. **The reserve trades are `params.MAJOR_TRADES`.** The spec names roofing, painting and paving, which are the three trades the 1-in-40 draw already picks from. No second list was added, so the six parameters the spec counts are the only new ones. A test asserts the two lists are the same three trades.
5. **The fund names `operating` and `reserve` are two constants in `generator.py`,** not parameters. They are values of a field, like an event's `type`.
6. **`INVOICE_CENTS` keeps its name,** though it now bounds an invoice's `weight` and not its amount. The spec and the existing tests call it by that name; its comment says what it bounds now.
7. **`seq` and invoice numbers are given when an invoice is drawn,** as before. Only `amount_cents` waits for the end of the month.
8. **A period's `reserve_cents` uses the reserve share of the year the period starts in,** the same rule item 15 of `0008` set for its amount. Every period lies inside one calendar year, so no other reading is possible today.
9. **A negative seed.** Item 20 of `0008` noted that seed -1 gives the same draws as seed 1, because Python seeds with the absolute value. That holds for the first stream only: the second is seeded with `seed + 1_000_003`, which is 1,000,002 for seed -1 and 1,000,004 for seed 1. Nothing rejects a negative seed, as before.

### Tests

10. **All new tests are in `server/world/tests/test_money.py`,** as the spec's Files Reference says. They import `Scripted` from `test_generator_units.py` instead of repeating it; that file is not changed.
11. **The seed 1 tests run once per scale** through a fixture with two values, so a failure names the scale: `test_entities_unchanged_by_money[full]`. The six card tests keep the names in the Cards table.
12. **The checks recompute with the spec's numbers written out in the test file** (the offset, the four ranges, the divisor, the weight ranges, the three reserve trades), and one test asserts `params.py` holds the same numbers. This is how `test_events.py` already treats `INVOICE_CENTS`.
13. **L1-3a takes an invoice's fund from its trade, not from its `fund` field.** A generator that mislabels a trade and scales by its own label then fails this check as well as L1-8. L1-4 and L1-6 group by the `fund` field, which is what the ledger will read.
14. **L1-5's "operating share of that year's assessments" is summed from the `assessment_due` events by the year of `due_date`,** and the same test asserts that this equals units times 12 times the monthly operating share from `world.json`.
15. **L1-6 is checked month by month.** Every event is dated inside one of the 24 months, so the running figure at each month's end is exact.
16. **L1-8 is checked more tightly than it is worded.** The spec's Event changes section gives `reserve_cents = reserve_cents_<year> * months`; the criterion asks only for `0 < reserve_cents < amount_cents`. The test asserts both, since the second passes when a quarterly period carries one month's share. It also asserts that no other event type carries any of the three new fields: the L1-2 normalization removes `reserve_cents` and `fund` wherever they occur, so by itself it would not notice one on a payment.
17. **Whole cents.** The money checks require each new number to be an `int`, not a float or a boolean, since `5 == 5.0` in Python and in JSON both would otherwise pass.
18. **The any-seed test checks L1-3 and L1-5 as well** as the five criteria the Testing Plan lists for it. They cost nothing more.
19. **Tests beyond the Testing Plan:** the draw order and bounds of the four draws with scripted numbers (an off-by-one bound changes few draws, so the stream comparison alone could miss it at small scale); `month_budget`; the fund of each trade; the six parameters; and a check that seed 1 at full scale has months on both sides of the reserve divisor and reserve invoices under each billing frequency, so that the seed 1 tests really meet both branches.

20. **A static test keeps the arithmetic in whole numbers.** Breaking the generator on purpose showed that `int(weight * target / total)` gives the same bytes as `weight * target // total` for every amount the world can reach (the products stay below 2^53), so no test of the output can tell them apart. The spec's rule is "integer arithmetic only", so `test_generator_arithmetic_is_whole_numbers` parses `generator.py` and `params.py` and refuses a `/` that is not one of the three path joins, a `/=`, a float literal, a call to `float` or `round`, and an import of `math`. Two more tests show the check sees each form and passes what the generator needs, as the purity check's tests do.

## Alternatives considered

- For item 4, a new `RESERVE_TRADES` parameter. Rejected: it would be a seventh parameter holding the same three names, and two lists that must agree.
- For item 11, one test per card that loops over both scales, as `test_world_has_exactly_the_listed_keys` does. Rejected because a failure would not say which scale failed without reading the assertion.
- For item 13, using `fund` everywhere. Rejected: a generator that mislabels a trade and scales by its own label would then agree with the test.
- For item 16, testing exactly the criterion's inequality. Rejected because a quarterly period billed one month of reserve would pass it.

## Tradeoffs accepted

- The test counts differ from the Testing Plan's estimates (item 11 doubles the seed 1 tests; item 19 adds unit tests).
- The pinned small-world hashes in `test_small_world_bytes_are_pinned` were re-recorded, as the spec orders. They now also cover the money rules, and must be re-recorded again if a money parameter changes.
- `test_money.py` repeats the weight ranges that `test_events.py` and `params.py` also hold. Three copies, compared by tests.

## Revisit

When the founder reviews this child, and when child 4 replays the events, since it is the first reader of `reserve_cents`, `fund` and the two opening balances.
