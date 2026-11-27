# 0030: Choices made while building M1 child 9, year end and all 24 months

Date: 2026-11-26
Decided by: the implementing agent, inside the room `docs/specs/m1-9-year-end.md` leaves. The items were not put to the founder one by one.

## Decision

Each item is a place where the spec is silent, or where the spec and the code as merged did not fit, and the intent was clear enough to choose. No item changes a figure of the spec's tables under "What the founder should see": the two oracles gave every one of them on their first run.

### The oracles

1. **The first oracle keeps what it computed and moves the closed years on top.** `expected` adds every balance up from the first event as before, and then, for each revenue and expense role, takes what the events dated before the first of January of the year of `through` gave it out of that role and puts it, with its sign, into the fund balance role of its fund. For a `through` in the world's first year nothing is dated before the year and nothing moves, which is why every figure of 2025 stays.
2. **Which fund a role belongs to is written out in the oracle,** as `RESULT_FUNDS`: roofing, painting and paving are the reserve fund's and the other nine trades the operating fund's, from the parent's chart. It is not taken from an event's `fund` field, so `expected_year_end` and the year-end rule of `expected` read one table. The second oracle keeps its own copy, `INCOME_ROLES`, and imports exactly what it imported before.
3. **One function says what an event earns or spends,** `_results`, and both `expected` and `expected_year_end` call it. It is written from the spec's table of balances, with the standard library alone.
4. **`expected_year_end` reads only the events dated in that calendar year.** The years before it were closed by entries of their own, so they are not its business. It returns the lines as signed cents with a debit positive, as `Expected.balances` is signed: a revenue role gets a debit, an expense role a credit, and a fund balance role a credit for a result above zero and a debit for a loss.
5. **An association the world does not hold raises `StopIteration` from `expected_year_end`,** as it does from `expected`, which finds the association the same way. The `world` argument has no other use there.
6. **`_day_before` left the second oracle,** since nothing calls it once `prior_years_net` is zero.

## Why

The spec fixes what is built and what must hold. These are the choices it left to the builder, written down so that the next reader does not have to work them out from the code.

## Revisit

- When an association of the world gets a fiscal year that does not start in January: both oracles take the calendar year.
