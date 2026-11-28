# 0043: Choices made while building hosting piece 2

Date: 2026-11-27
Decided by: the implementing agent, inside the room `docs/specs/h2-demo-year-and-packet.md` leaves. Nothing here was put to the founder item by item. Items 6, 9, 10, 14 and 20 are the ones to look at first: what a run that stops before the loader's step counts, what `make_packet` sends under its key, which is fixed for good once a host has run it, who makes the packet when a world assigns an association twice, what the long test asks of the three loads, and what the check script reads in the database.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### The steps and `load_demo`

1. **The first twelve steps stay written out one by one, and the year is built by a function.** `DEMO_STEPS` lists the twelve as before, each by a helper that now takes the association, then `*_year("assoc-002", 2025)`, which gives the 37 steps of the months and the two of the year end, then the packet's step. The test writes all 52 out by hand, so a slip in the function fails it. `ASSOCIATION` keeps its name and its value, `assoc-001`; `YEAR_ASSOCIATION` and `YEAR` are new. The adoption of a budget has a helper of its own, `_budget`, since two steps now have it.
2. **The last day of each month comes from the calendar**, not from a list of twelve days, as `month_span` of `server/world/replay.py` works it out.
3. **A step's line gives the count of the whole list, also under `--steps`.** `load_demo: step 3 (replay_events) of 52: …` is printed whether three steps are run or all.
4. **The last line under `--steps N` is `load_demo: the first N of 52 steps ran; the company gained G audit entries`**, also when N is the length of the list. Without the option it is `all 52 steps ran`, as before with the new count.
5. **A number the list does not have is refused before anything runs**, with exit code 1 and the one line `load_demo: --steps 0: the demo has 52 steps, and the number must be from 1 to 52; nothing was run`. A value that is not a whole number is refused by the argument parser, as for `--expect-entries`.
6. **A run that stops before the loader's step counts no company.** `load_demo --steps 1` runs the generator alone. The company is found, and its entries first counted, just before the loader's step, so such a run looks for no company and says that it gained 0 entries, also when a file of an earlier run names a company. Every other run counts as before.
7. **The two flags hold for the steps that ran.** Under `--steps N`, `--expect-replay` reads the reports of those steps and gives the flag to an adoption of a budget among them, and `--expect-entries` counts after the last of them.
8. **`--expect-replay` goes to the second association's adoption of its budget and to no other new step**, which is what "where the first association's same steps do" says. `open_year`, `close_year` and `make_packet` have no such option; that they executed nothing at a later load is what `--expect-entries` shows.

### `make_packet`

9. **The payload is `{"association_id", "period", "note": null}`, with the note written out as null.** The action layer compares the validated payload, in which a note left out is null as well, so either form is the same call. It is written out so that the code shows it.
10. **The staff member is the first of the world's `staff_assignments` that names the association**, in file order. The generator writes exactly one for each association. A world that assigned two would get its packet from the first, every time, so the call stays the same call.
11. **The function is in the command's own module**, `server/packets/management/commands/make_packet.py`, and not in `server/world/replay.py` beside `close_month`: the spec's table names the first path and not the second. It takes `read_target`, `idempotency_key` and `ReplayError` from the replay, and builds the staff member's actor as `event_actor` there does. It builds no system actor, and no file was added to those that may.
12. **The one line has the three forms `open_year` has**: `assoc-001 2025-02: make_board_packet ended executed`, the same with ` (replayed)`, and for a refusal the outcome and its code, as in `assoc-001 2025-03: make_board_packet ended rejected_invalid (period_open)`. Unlike `open_year`, a refusal's line is printed once, as the error, and not also before it: the spec says one line.
13. **Every way the packet is not made is exit code 1 with one line**: the three the spec names, and also a month the ledger does not have, an association with no ledger, a staff key that is not in `id-map.json` or whose id is no staff member's, an assigned member whose role may not make a packet or who is not active, a month that is not written `YYYY-MM`, and a folder with no `world.json` or no `id-map.json`.

### The tests

14. **The long test gives the last two loads `--expect-replay`, and the last also `--expect-entries 0`.** The spec says `load_demo --steps 12` and then `load_demo` three times. The first of the three is given nothing, since it executes the year. The other two are what a later release runs, and are held to what `scripts/check_prod.sh` holds its second and third load to. The test also reads each load's last line: the first of the three must have gained the four matchings of `assoc-001`, the packet, and as many commands as the test counts for `assoc-002`'s year from `events.jsonl`; the second 24; the third 0.
15. **The long test also runs the product's own checks**: `verify_ledger --expect-replay`, `verify_statements` and `verify_year_end` for `assoc-002`, which H2-1 names, and `verify_ledger --expect-replay` and `verify_statements` for the two months of `assoc-001` and `verify_documents --expect-replay`, to hold rule 1: what the twelve leave is not changed. It also compares the number of `assoc-001`'s journal entries after the twelve and at the end.
16. **The proposal is approved as the manager the world assigns `assoc-001`**, who is also the packet's maker. The spec says "as a staff member of the world".
17. **`expected_steps` in `test_load_demo.py` now writes out all 52**, and two constants, `STEPS = 52` and `FIRST_STEPS = 12`, stand where the tests had the number 12. The test that holds the steps to the scripts of `make check` slices the first twelve.
18. **The tests of `make_packet` write their folder by hand**, a `world.json` and an `id-map.json` for the fixture's company, as the invoice inbox's tests do, and use the books of the packet tests.

### `scripts/check_prod.sh`

19. **`verify_ledger` for `assoc-002` is given `--expect-replay`**, as the two lines for `assoc-001` are: the latest replay of that association in the container's report went through 2025-12-31 and executed nothing.
20. **The database check asks for exactly one packet in the whole company**, that of `assoc-001`. That holds what the spec asks, that `assoc-001` has exactly one, and also the known limit that `assoc-002` has none. A later piece that gives another association a packet changes this line.
21. **The replay's line is compared whole.** The output of `make_packet` is taken into a variable, printed, and compared with the one line; a command that exited with another code than 0 stops the chain before that.
22. **The long line is written over several lines**, each check on a line of its own, joined as before with `&&`. The first eight are the ones that were there, with 4 become 28.
23. **The first load's number is not asserted by the script.** `release` gives `load_demo` nothing, as the spec says, so the number is read in the log and recorded in the progress file.

### The runbook

24. **Lines 7 and 8 of "How to see that it worked" are marked to be checked after the first release that carries them**, and the sentence on what was found on 2026-11-27 now says that the list then ended with its sixth line. The runbook states nothing about the host that was not read or tried.
25. **How long the first release after this piece takes on the host is not stated.** The runbook gives what the laptop measured and marks the host's time to be checked at that release.

## Why

The spec fixes what is built and what must hold. These are the places where two readings were possible, or where the code or the sibling piece showed how it is done here. Where a choice is fixed for good once a host has run it, items 9 and 10, the choice is the one that needs no decision later.

## Revisit

- Items 9 and 10, never: the key's payload and actor are fixed once a host has run the step.
- Item 20, when a piece gives another association a packet in the demo.
