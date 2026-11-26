# 0022: Choices made while building M1 child 5, the world's bank

Date: 2026-11-25
Decided by: the implementing agent, inside the room `docs/specs/m1-5-world-bank.md` leaves. The founder accepted them as they stand on 2026-11-25, on the session's summary and without going through each item.

Scope: the generator's bank rules and their tests. The spec fixes every number that reaches `world.json` and `events.jsonl`, and the four SHA-256 values of L5-10 came out as the spec gives them on the first run, so none of the items below changes a byte of either file. They are about how the code and the tests are arranged.

## Decision

### The generator

1. **Where the third stream goes.** `build_world(rng, money, bank, fake, seed, scale)` and `build_events(rng, bank, world)`: `bank` follows the streams that came before it. `_associations` takes it in the same place.
2. **The two association draws are one function, `draw_bank_terms(bank)`,** which returns the fee in cents and the rate in basis points. `_associations` calls it in a third loop, after the money loop, in key order.
3. **The five invoice draws are one function, `draw_bill_plan(bank)`,** which returns a `BillPlan`, the way `draw_money_plan` returns a `MoneyPlan`. The method is read from `m` when it is drawn, so the plan holds `ach` or `check` and not the number.
4. **`build_bank_events(bank, world, events, months=params.MONTHS)` has a fourth, optional argument:** how many months are walked. `build_events` calls it with three, as the spec writes it. The fourth exists so that the hand-written association can be walked for two months and every event of that walk written out. This is the one place where a signature differs from the spec's text.
5. **The walk of one association is `_bank_walk`.** It returns the association's events in the order made, without `seq`. `build_bank_events` draws the plans, hands each association its assessments, receipts and bills, and numbers each type as the events come back, so `seq` runs on from one association to the next.
6. **The invoices are sorted by `seq` inside `build_bank_events`.** In `build_events` they already arrive in that order. The spec says "in ascending `seq`", so the function does not rely on the order it is handed. The hand-written test hands them over in descending order.
7. **Three constants in `generator.py` are not parameters:** `CENTS_PER_DOLLAR` (100), `INTEREST_DIVISOR` (120,000) and `BANK_ACCOUNTS` (operating, then reserve, the order of the statements). The spec counts eleven parameters, and those are the eleven in `params.py`. The kinds, directions, references and descriptions of bank lines are written where the walk makes each line, like an event's `type`.
8. **The order of the day's deposits is the order `DEPOSIT_LAG_DAYS` is written in:** `ach`, `card`, `check`. Each method has one lag, so at most one deposit of a method arrives on a day and "then by received date" never decides anything. The walk therefore looks back `lag` days from the bank day for each method in turn, and keeps no list of deposits on their way. A test asserts the order of the parameter's keys.
9. **Deposit batches are added up before the walk starts.** Step 1 of the walk only raises `owed`. The deposit appears when it reaches the bank.
10. **`monthly_interest(balance_cents, yearly_bps)` and `bill_payers(staff)` are small functions of their own,** so each has a unit test. `bill_payers` raises `ValueError` for a world with neither an accountant nor an admin. The spec does not say what happens then, and both scales have an admin.
11. **"Key order" is the order of `world["associations"]`,** as everywhere else in the generator. The keys are numbered in that order.
12. **A check's line at the bank has the check number in decimal, with no padding, as its reference:** `1001`.
13. **Two helpers were added and `periods()` was left alone:** `day_offset`, which reads a date back into a day count, and `month_label`. `periods()` builds the same label for a monthly period with its own expression; changing it was not needed.
14. **A walk of fewer than 24 months must not be handed later events.** An assessment or a receipt dated after the last month walked raises `IndexError`. Only tests pass fewer months.
15. **A negative seed.** As item 9 of `0012` noted for the second stream, the third is seeded with `seed + 2_000_003`, so seed -1 and seed 1 share the first stream and differ in the other two. Nothing rejects a negative seed, as before.

### Tests

16. **All new tests are in `server/world/tests/test_bank.py`.** It imports `Scripted` from `test_generator_units.py` and `SMALL_SEED_1_HASHES` from `test_generator.py`, and changes neither.
17. **The seed 1 tests run once per scale** through a fixture with two values, as child 1's do: `test_cash_never_runs_out[full]`. The seven card tests keep the names in the Cards table. `test_world_bank_figures_for_seed_1` is not split: it reads the full world for the counts and figures and both worlds for the hashes.
18. **Every check takes the invoices' plans as an argument.** For a generated world the test draws them from its own `random.Random(seed + 2_000_003)`. For the hand-written association they are the script. So the same eight checks run on seed 1, on 20 random seeds, on a world made poor on purpose and on the hand-written association.
19. **The test's walk follows the file and notes where the file departs from the rules.** It keeps `owed`, `available` and `at_bank` by the spec's six steps, written out a second time. Whatever the file says was transferred, paid or put through the bank is applied. At each point where a rule decides something, what the file did is compared with what the rule gives at that moment. L5-6 and L5-8 share this walk and each asserts its own list of differences. Dates are `date` and `timedelta` in the test and day counts in the generator.
20. **Seed 1 never runs short of cash, at either scale.** The spec says so for full scale, and the test's walk counts 0 invoices unpaid for lack of cash, 0 short transfers and 0 skipped fees at both. On seed 1 alone, the three rules for too little cash would never be met: a generator that ignored cash would give the same files. Three things were added for that:
    - **The hand-written association** (the Testing Plan's unit layer): two units, nine invoices, two months, 35 events written out. It has an invoice that cash cannot cover, a transfer of 50.00 against 120.00 owed, and a skipped fee.
    - **A world made poor on purpose:** seed 1 at small scale with no opening cash and two owners' payments in three taken out, walked again by `build_bank_events` from a stream of its own. The test's walk counts 987 invoices unpaid for lack of cash, 44 short 25ths and 25 skipped fees there, and all eight checks pass.
    - **Nine small walks for the order of a day's steps and for the edges of what is available:** the transfer before the day's bills; bills, and the transfer, before the day's deposits; the fee after them; a bill or a fee for exactly what is available; what a transfer brings the reserve account; what a fee takes away; interest under a cent; and interest that is never spent (item 28).
21. **`test_each_check_sees_the_damage_it_is_for` damages the hand-written association's file in 47 ways,** one at a time, and requires the check that is for that kind of damage to fail. A check that passes a generated world has therefore really looked. This is what `test_float_check_sees_each_form` does for child 1's static check.
22. **The hand-written invoices are listed in descending `seq`,** and two of them are due to be paid on the same day with cash for one, so the test fails if the walk takes them in list order or date order.
23. **L5-12 and L5-13 are met by tests that already existed** and are not repeated in `test_bank.py`: `test_generator_deterministic` (two runs, two hash seeds, seed 2 differs), `test_generator_is_pure`, and `test_generator_draws_only_with_the_allowed_calls` with the edit the spec lists.
24. **`test_world_bank_figures_for_seed_1` checks more than the counts and hashes.** It asserts the 93 and the 541 twice, once from the counts and once from its own copy of the stream ("all because the date would fall after 2026-12-31"), and it asserts through the test's walk that no invoice goes unpaid for lack of cash, no transfer is short and no fee is skipped. It also asserts that `SMALL_SEED_1_HASHES` holds the two small-scale values of L5-10.
25. **Some criteria are tested more tightly than they are worded.**
    - L5-3: the approver and the payer of every association differ.
    - L5-7: a transfer's two lines come in the order out, then in, with the reference and descriptions the walk gives; a deposit has its description; no check, ACH or transfer line exists without the payment or transfer it belongs to.
    - A check the spec does not list, `test_bank_events_hold_only_the_specified_values`: at both scales, and for any seed, every new event has exactly its type's fields, whole amounts above zero, values from the spec's lists, a date inside the calendar, and a `seq` that follows the walk (association, then date). `test_every_event_has_its_type_s_fields` in `test_events.py` covers the fields at full scale only.
26. **The any-seed test also checks L5-3,** beyond L5-4 to L5-9. It costs nothing more.
27. **`test_events_unchanged_by_bank` hashes each kept line's own bytes.** Nothing is parsed and written again, so the comparison is with the earlier file byte for byte. It also asserts how many lines were kept: 209,245 and 9,413.
28. **A test that interest is never spent.** Breaking the generator on purpose showed that adding the month's interest to `available` changed nothing any test could see. For seed 1 the bytes are the same, because no reserve account is ever short, and in the poor world no bill happened to fall between the two balances. `test_walk_never_spends_interest` is a walk in which January's interest is the only cash that could cover a reserve bill: the bill is never paid, and the test's own cash check fails a file in which it is. The break then failed that test. Two other breaks had failed only the poor world's test: a transfer that the reserve account could not spend, and a fee that stayed available. Each now also fails a small walk of its own.

## Alternatives considered

- For item 4, no fourth argument, and a hand-written test that compares only the first two months of a 24-month walk. Rejected: the other 22 months would hold interest lines and statements that the test either ignores or computes, and then not every expected event is written out.
- For item 8, a twelfth parameter giving the order of the methods. Rejected: two things that must agree, and the spec names eleven.
- For item 19, a second complete walk in the test that builds its own list of events to compare with the file. Rejected: it would be a copy of the generator in another file, and the first difference would not say which rule broke.
- For item 20, a generator parameter that lowers opening cash. Rejected: it would change the world, or be a parameter only tests use.
- For item 17, one test per card that loops over both scales. Rejected for the reason child 1 gave: a failure would not say which scale failed.

## Tradeoffs accepted

- The test counts differ from the Testing Plan's estimates (items 17, 20 and 21).
- `test_bank.py` is long, some 2,300 lines. A little over a quarter of it is the hand-written association and its 35 events, and about an eighth is the 47 kinds of damage.
- The pinned small-world hashes in `test_small_world_bytes_are_pinned` were re-recorded, as the spec orders. They now also cover the bank's rules, and must be re-recorded again if a bank parameter changes.
- `test_bank.py` repeats the eleven parameters' numbers. One test compares them with `params.py`.
- The test's walk and the generator's walk are two readings of the same six steps by the same author. The hand-written association and the prototype's hashes are the two checks that do not share that reading.

## Revisit

When the founder reviews this child, and when children 6 and 7 replay the new events, since they are the first readers of the five types and of `operating_bank_fee_cents` and `reserve_interest_bps`.
