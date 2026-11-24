# 0008: Choices made while building the M0 child 3 generator

Date: 2026-11-24
Decided by: the implementing agent, inside the room the child 3 spec leaves. The founder has not reviewed these yet.

Scope: the generator half of `docs/specs/m0-3-synthetic-world.md` (`Generator` and `Events`), built before child 2 merged. The loader half is not covered here.

Every item below changes the bytes of `world.json` or `events.jsonl` unless it says otherwise. The spec fixes the output "for a given seed", so each reading of an unclear rule is a choice that a different reader could make differently. They are listed so the founder can overrule any of them before a world is relied on.

## Decision

### Where the spec's draw order left a gap

1. **Phone draws come after a unit's five listed draws.** The spec lists the per-unit draws (owner count, reuse, the reused owner, owner-occupied, tenant count) and then says new persons are created "in the order they are needed". A person's phone is also a draw, and the list does not place it. The generator makes the listed draws back to back, then creates the unit's new persons, owners first and then tenants, each calling `name()` and drawing its phone.
2. **The reuse draw is always made**, also on an association's first unit, where no earlier owner exists and the result cannot matter.
3. **A reused owner is chosen from the association's owners with repeats removed, in first-seen order.** That is the same list the board is sampled from. The spec says "one of them by `choice`" without naming the list.
4. **A reused owner is the first owner; a second owner, if the unit has two, is a new person.**
5. **A rented unit's tenant count is `rng.randrange(1, 4)`.** The spec says "1 to 3 new persons".
6. **Association columns.** "City and postal code" is read as, per association, `city()` then `postcode_in_state(state)`. "Amounts" is read as, per association, the 2025 draw and then the 2026 raise draw. Sizes are one draw per association in key order.
7. **Lists are laid out in the order the spec names their values before they are shuffled:** 20 FL, 15 TX, 15 CA; then hoa, condo, townhome; then monthly, quarterly, annual. Small scale shuffles the same three lists with one of each.
8. **Board.** The size `k` is drawn first, then one `sample` of `k` owners. The sample's order gives president, treasurer, secretary, vice president, directors.
9. **Vendors.** At full scale the total is drawn first. "The first 60 are 5 per trade in trade-list order" is read as five landscaping vendors, then five pool vendors, and so on, not as five passes over the list. Each vendor then draws, in order: its trade by `choice` over all 12 trades if it is past the first 60, its `company()` name, its phone.
10. **A repeated name is counted on the whole name.** "Ruiz Homeowners Association" and "Ruiz Condominiums" are different names and neither gets a number.
11. **Invoice trades.** The three major trades are chosen from the list in the order the spec gives them (roofing, painting, paving). "The other nine" are the trade list with those three removed, in trade-list order.
12. **A payment that falls after 2026-12-31 still draws its method** and is then dropped. The spec stops the draws only after a "no payment" result.
13. **`seq` counts the events of a type in the order they are made**, before the file is sorted. A dropped payment uses no `seq`, so each type's numbers run from 1 with no gap.
14. **Invoice numbers count per vendor in the order invoices are made** (association, then month), which is not date order within a month.
15. **Periods.** Quarters start in January, April, July and October. An annual period is due on January 1. A period's amount uses the monthly amount of the year it starts in.
16. **An early payment is dated `max(2025-01-01, due date - days)`.**

### Things the spec does not mention

17. **`generate_world` deletes `id-map.json` and `load-report.json` before it writes**, and creates the output folder if it is missing. The two files are written directly, not through a temporary file; the spec asks for that only of the loader's files.
18. **Dates are `datetime.date` arithmetic on integer offsets.** `generator.py` imports `date` and `timedelta` and calls neither `today` nor `now`.
19. **Template files are read by name**, built from the parameter lists, never by listing the folder. They are read as ASCII, so a non-ASCII character fails loudly. The service-request text is chosen by category only, whatever the channel.
20. **Any integer is accepted as a seed.** Python seeds `random.Random` with the absolute value of an integer, so seed -1 gives the same draws as seed 1. Only the `seed` field and the company name differ. Nothing rejects a negative seed.
21. **`make world` has no default `SEED` or `SCALE`.** The spec's table gives neither. Without them the command stops with argparse's "expected one argument". The target and its `.PHONY` line are appended to the Makefile as one block, so the lines child 2 may touch are left alone. No bytes change.
22. **Draw functions take the `Random` as an argument.** `generate()` builds the one `Random` and the one `Faker`; `build_world`, `build_events` and the `draw_*` functions receive them. This lets a test pass a `Random` that logs or scripts the draws. No bytes change.

### Tests beyond the spec's list

23. **The purity check parses `generator.py` instead of searching its text.** It reports an import of `django.db`, `time`, `socket`, `urllib` or `http` in any form, and any call whose last name is `now`, `today`, `utcnow` or `random`. A second test confirms each banned form is reported. Two more static tests keep the spec's other rules: only `randrange`, `choice`, `shuffle` and `sample` on `rng`, only the six providers on `fake`, one `random.Random`, one `Faker`, and no set built in `generator.py` or `params.py`.
24. **The bytes for seed 1 at small scale are pinned by SHA-256** in `test_small_world_bytes_are_pinned`. Statistics cannot tell a moved draw from a correct one, so without a pin a reordered draw passes every other test. The pin must be updated on purpose whenever a rule, a parameter, a template or the locked Faker version changes.
25. **Draw order is also tested directly.** `Scripted` feeds chosen numbers to each `draw_*` function and asserts the calls and their bounds. `Recorder` logs a whole small-scale run and asserts the order of the phases.

## Alternatives considered

- For item 1, drawing each phone at the moment its person is created, between the listed draws. Rejected because the spec's list would then not be the unit's draw order.
- For item 3, choosing from the owners with repeats, which would favor people who already own several units. Rejected because the spec describes only one owner list, the one with repeats removed.
- For item 12, skipping the method draw of a dropped payment. Rejected because the spec names one case that stops the draws, and this is not it.
- For item 20, refusing negative seeds. Rejected as a rule the spec does not have.
- For item 24, pinning the full-scale hashes too. Rejected: one pin already catches a moved draw, and the full-scale hashes are recorded in the progress file.

## Tradeoffs accepted

- Changing any of items 1 to 16 later changes every generated world, and every id map and eval built on one.
- The pin in item 24 fails on any intended change to the generator, the templates or the Faker version, and has to be re-recorded then.
- The static tests in item 23 look at names. A `Random` held in a variable not called `rng` is not checked by them; the pin and the hash-seed test are what catch it.

## Revisit

When the founder reviews the generator, and again before M1 replays `events.jsonl` through ledger commands, since M1 is the first reader of the event fields.
