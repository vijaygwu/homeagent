# Hosting piece 2: the demo gains a closed year and a packet

Shared conventions: `docs/specs/m1-ledger.md`, `docs/specs/m0-foundations.md` and `docs/specs/h1-demo-hosting.md`. Branch: `h2-demo-year-and-packet`, cut from the commit of `main` that holds this spec and decision log `0042`. It needs nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own, `HA_PROD_PORT` among them. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

## Context

The hosted demo went live on 2026-11-27. It holds what `DEMO_STEPS` loads: the made-up company, two closed months of one association, three invoice emails and every association's documents. Two finished parts of the product are not in it. A board packet is built, and the demo has none. A fiscal year can be closed, and the demo closes two months.

The founder chose to add both (`docs/decision-logs/0042`):

1. the board packet of February 2025 of `assoc-001`, Taylor Homeowners Association;
2. the whole fiscal year 2025 of a second association, `assoc-002`, Boone Townhomes: twelve months reconciled and closed, and the year closed.

The year is not Taylor's. The invoice that waits in the demo's inbox is Taylor's and is dated 2025-03-10. Nothing posts into a closed month, so with Taylor's March closed a visitor who approves that invoice would be refused, and approving it is one of the things the demo shows.

## Current State

Read on `main` at `e837b8b`.

- `server/world/demo.py` holds `DEMO_STEPS`, twelve `DemoStep`s, each a management command with its arguments: `generate_world`, `load_world`, `replay_events` through 2025-01-31, `adopt_world_budget` for 2025, `reconcile_month` and `close_month` for 2025-01, `replay_events` through 2025-02-28, `reconcile_month` and `close_month` for 2025-02, `seed_invoice_inbox`, `build_documents`, `load_documents`. The constant `ASSOCIATION` is `assoc-001`, and the helpers `_month` and `_replay` are bound to it.
- `manage.py load_demo` runs the steps in order, prints `load_demo: step N (name) of 12: …` for each and ends `load_demo: all 12 steps ran; the company gained N audit entries`. It takes `--expect-replay` and `--expect-entries N`.
- The commands a year needs exist: `replay_events`, `adopt_world_budget`, `reconcile_month`, `close_month`, `open_year --dir --association --first-period`, `close_year --dir --association --year`, and the checks `verify_ledger`, `verify_statements` and `verify_year_end`. `close_month` runs `close_period` as the system actor. `replay_events` sets up an association's ledger and its two bank accounts itself.
- The order month by month, each month replayed, reconciled and closed before the next, is the order of `scripts/check_month_close.sh`, proven there for two months of `assoc-001`. `make check-years` proves all 24 months of every association, `assoc-002` among them, but through `prove_years`, which calls the same functions in another order: the whole year replayed first, and 2026 opened, budgeted and replayed before 2025 is closed. A cold reading of the world's files found nothing in `assoc-002`'s year that the month-by-month order cannot take: its events are in date order, and each of its 350 bank lines of 2025 has its ledger event dated on or before it. `open_next_year` and `close_fiscal_year` need no event and no budget of 2026.
- No management command makes a packet. `make_board_packet` (`server/packets/commands/make_board_packet.py`) is allowed to the roles admin, manager and accountant, refuses a month that is not closed, and stores who made the packet from the command's actor. Packet rule 3 of `CLAUDE.md`: the maker's email is read when the packet is opened.
- The world assigns each association to one of six managers (`staff_assignments` in `world.json`). `replay_events` runs an approval, a payment and a transfer as the staff member its event names, and everything else as the system actor.
- `seed_invoice_inbox` takes in three emails dated 2025-03-10. One becomes a pending proposal to record a bill of `assoc-001` with that invoice date.
- `scripts/check_prod.sh` runs the release job, which loads the demo, and then in a new container loads twice more with `--expect-replay --expect-entries 4` and `--expect-entries 0`: a second load executes the two matchings of each reconciled month again, four in all, and a third executes nothing. On 2026-11-27 the first load gained 24,106 audit entries, on the laptop and on Railway. It then runs `verify_ledger`, `verify_statements` and `verify_documents` for `assoc-001`. Its own comment says that a load on data an earlier commit wrote is not tried.
- A stored command is a replay only when its name, its payload and its actor are the same as before; with another payload or actor under the same key it is refused as `key_reuse_mismatch` (`server/actions/execute.py`). The replay's keys are made by `idempotency_key` in `server/world/replay.py`.
- `server/world/tests/test_load_demo.py` runs the twelve commands as stubs, on a tiny world of one association. Its helpers `REPORTING = (2, 3, 7, 12)` and `write_reports` name the steps that write a report. Its test `test_the_demos_steps_are_the_commands_the_check_scripts_run` holds every step to the four scripts of `make check`, with `assoc-001`. `test_release.py` stubs `load_demo` whole. `server/packets/tests/test_world_packet.py` generates the world of seed 1 at the small scale, which has an `assoc-002` with events, bank accounts and a manager.
- `docs/hosting/railway.md` quotes the line `load_demo: all 12 steps ran` twice: once as what was found on 2026-11-27 in Railway's own log, which is a record and stays, and once in point 6 as what a release's log ends with. Its point 1 says the demo holds "two closed months of one of them", and its point 7 calls `assoc-001` "the one association with closed months". It lists six things to see after a deploy.
- Hosting rule 4 of `CLAUDE.md`: "The demo is what `DEMO_STEPS` of `server/world/demo.py` loads: the commands that leave data in the four scripts of `make check`." Hosting rule 5: the loader continues a load only from `id-map.json`.
- On Railway a push to `main` runs the release job again, on the database that holds the demo. A step that was run before is issued again and is a replay, but for the matchings; a step that is new executes. `load_demo` finds the company again from the first stored command, so steps added after the others continue a load.

## Proposed Change

### The steps

`DEMO_STEPS` keeps its twelve steps as they are and in their order, and gains forty after them, in this order:

1. For `assoc-002`, the year 2025, by the commands and in the order the first association's two months have: `replay_events` through 2025-01-31; `adopt_world_budget` for 2025; `reconcile_month` and `close_month` for 2025-01; and for each month from 2025-02 to 2025-12, `replay_events` through the month's last day, `reconcile_month` and `close_month`. That is 37 steps.
2. `open_year` for `assoc-002` with `--first-period 2026-01`, and `close_year` with `--year 2025`. Two steps.
3. `make_packet` for `assoc-001` and 2025-02. One step.

So there are 52. Nothing in `server/world/demo.py`, `load_demo` or their output states the number twelve any more: the count is the length of the list. The helpers take the association.

The year's steps come after the first twelve, and not among them, so that a database loaded by the twelve gains the rest at its next load. `assoc-002`'s steps take `--expect-replay` where the first association's same steps do.

`load_demo` gains one option, `--steps N`, which runs the first N steps and no more. It is how a test and a person load the first twelve alone. Without it every step runs, and `release` gives it nothing.

If one of the forty fails on the full world, that is a reason to stop and report, not to change a command.

### One new command

`manage.py make_packet --dir <folder> --association <key> --period YYYY-MM`, in `server/packets/management/commands/make_packet.py`:

- finds the association of the loaded world by its key, as `close_month` does;
- issues `make_board_packet` for that month with no note, through the action layer, as the staff member the world's `staff_assignments` gives that association, the way `replay_events` runs a command as a staff member;
- issues it under the key `idempotency_key(world, "make_board_packet", "<association key>:<period>")` of `server/world/replay.py`, always with the same payload and the same actor, so that a second run is a replay and makes no second version. The key is fixed for good once a host has run it;
- prints one line that says whether it executed or was a replay, and exits 0; exits 1 with one line when the command is refused, the association is not in the world or it has no assigned staff member.

### The checks

`scripts/check_prod.sh`:

- gives the second and the third load the numbers of audit entries a run measures. The second is expected to be 28: the two matchings of each of the fourteen reconciled months. The third is 0. The first is expected to be about 25,100: 24,106, about a thousand commands of `assoc-002`'s year, and the packet. A measured number far from these is a reason to stop and report. The script's comment says what the entries are. After `--steps 12` the numbers are others, since each month's two matchings execute at its first and its second load and never after: the first whole load gains the four matchings of `assoc-001`, the forty steps' commands and the packet, about 1,010; the second gains the 24 matchings of `assoc-002`; the third gains 0.
- after the loads, also runs `verify_ledger` and `verify_statements` for `assoc-002` and 2025-12, and `verify_year_end` for `assoc-002` and 2025;
- runs `make_packet` for `assoc-001` and 2025-02 once more and requires the line that says it was a replay;
- in the same container as those loads, with one `manage.py shell -c` command whose Python may span lines, which reads the folder's `world.json` and `id-map.json` and reads the database inside `transaction.atomic()` after `set_company`, requires that `assoc-001` has exactly one packet, of 2025-02, version 1, with no note, made by the staff member the world assigns it; that its March 2025 is open; and that exactly one proposal is pending.

### The runbook and the rule

- `docs/hosting/railway.md`: in point 6 the last line of a release's log follows the new count; what was found on 2026-11-27 stays as it was found. Point 1 and point 7 say what the demo now holds. "How to see that it worked" gains two lines, that Taylor's packets list at least one packet of February 2025 and that Boone Townhomes' trial balance of December 2025 opens. Point 8 says that the first release after this piece executes the forty new steps on the database that holds the demo, and that every later one issues them again as replays. Point 6 names `docs/progress/h2-demo.md` beside `docs/progress/h1-hosting.md` as where the figures are.
- The text proposed for hosting rule 4 of `CLAUDE.md`: "The demo is what `DEMO_STEPS` of `server/world/demo.py` loads: the commands that leave data in the four scripts of `make check`, then the fiscal year 2025 of a second association, and one board packet. A piece that adds data to what `make check` leaves adds its commands there and its checks to `scripts/check_prod.sh`, at its merge. A step is added after those that exist, so that a copy that holds the demo gains it at its next release." The progress file also proposes the words of the `make check-prod` row that this piece makes false: the number of entries a second load adds, and which associations are checked.

### What the founder should see

After `KEEP=1 make check-prod`, at the kept address, signed in as the admin: Taylor Homeowners Association's packets list one packet of February 2025, made by the manager the world gives it; Boone Townhomes has a trial balance for December 2025, every month of 2025 closed; and in the invoice inbox the proposed invoice can still be approved.

## Acceptance Criteria

- **H2-1.** After `load_demo` on an empty database, `assoc-002` has twelve closed months of 2025, the fiscal year 2025 closed and the months of 2026 open, and `verify_ledger` and `verify_statements` for 2025-12 and `verify_year_end` for 2025 exit 0 for it.
- **H2-2.** After the same load, `assoc-001` has what it has today (January and February closed, March open, the budget adopted, the three emails and one pending proposal) and exactly one packet: February 2025, version 1, with no note, made by the staff member the world assigns it.
- **H2-3.** A second `load_demo` in a new process executes nothing but the matchings, and a third executes nothing. Neither makes a second packet.
- **H2-4.** On a database that holds the first twelve steps' load and nothing more, `load_demo` executes the forty new steps and leaves what H2-1 and H2-2 say. One new test does it with real commands on the world of seed 1 at the small scale. It monkeypatches `DEMO_STEPS` in `world.management.commands.load_demo` to the same list with `--scale small` in its first step, so that step 1 generates the world; no option and no variable names a scale, and `HA_STAFF_PASSWORD` is set as `server/packets/tests/test_world_packet.py` sets it. It runs `load_demo --steps 12`, then `load_demo` three times, then reads the database, then finds the proposal from the `InvoiceCoding` of the email `demo:1` and approves it with `approve_proposal` through `conftest.run_command`, as a staff member of the world. If a step fails at the small scale, that is a reason to stop and report. The same is done once by hand on the full world in the worktree's `-prod` project, and its time and its entries are recorded. Each call has the prefix `scripts/check_prod.sh` builds as `$C`, with `-p <name>-prod`, and never runs without it: `down -v` and `up -d --wait prod-db`; then `run --rm -e HA_DEMO_DATA=0 prod-release sh -c "python manage.py release && python manage.py load_demo --steps 12"`; then `run --rm prod-release`, timed, whose last line gives the entries; then `down -v`.
- **H2-5.** `make_packet`: makes one packet; a second run is a replay; exits 1 for a month that is not closed, for an association not in the world and for one with no assigned staff member, each with one line that names the reason and no traceback.
- **H2-6.** After a whole load, approving the inbox's pending proposal records the bill, in `assoc-001`'s March 2025: the test of H2-4 does it. `scripts/check_prod.sh` does not, since it would use up the proposal a visitor is to find.
- **H2-7.** `load_demo`'s lines give the step's number and the count from the list, and its last line the count. `--steps N` runs the first N, says so in its last line, and refuses a number below 1 or above the list's length.
- **H2-8.** `make check` exits 0 from a clean state, and `make check-prod` exits 0 from the same commit with a clean working tree, with its new checks.
- **H2-9.** The release job's first load is timed on the laptop, and the database volume and the job's peak memory are measured as `docs/progress/h1-hosting.md` measured them. The three figures, and the time and entries of the upgrade of H2-4 on the full world, are in the progress file.

## Testing Plan

- `server/world/tests/test_load_demo.py`, with its stubs: the list and its order (the first twelve unchanged, the forty written out after them), the count in the lines, `--steps`. Its helpers `REPORTING` and `write_reports` gain the twelve new steps that write a report. Its test that holds the steps to the scripts of `make check` holds the first twelve to them, and a new test writes out the forty.
- One new test with real commands on the small world, as H2-4 says: H2-1 to H2-4 and H2-6.
- `server/packets/tests/`: the new command (H2-5), with the existing fixtures.
- `scripts/check_prod.sh` for the image and the full world (H2-1, H2-2, H2-3).
- Deliberate breaks, at least ten, one at a time, each caught and put back: among them the year's steps put before the documents, a month of `assoc-002` left open, the year not closed, the packet made for `assoc-002`, the packet made as the system actor, a second run that makes version 2, March of `assoc-001` closed, and a step's count written as a number.

## Shared files this piece may change

| Path | What may change |
|---|---|
| `server/world/demo.py`, `server/world/management/commands/load_demo.py` | the steps, the helpers, the count, `--steps` |
| `server/world/tests/test_load_demo.py`, `test_release.py` and the tests of the demo beside them | what they say of the steps, their number and the entries gained; new tests |
| `server/packets/management/` and `server/packets/tests/` | the new command and its tests |
| `scripts/check_prod.sh` | as "The checks" says |
| `docs/hosting/railway.md` | as "The runbook and the rule" says |
| `docs/progress/h2-demo.md`, `docs/decision-logs/0043-h2-choices.md` | new |

Nothing else. No migration, no model, no endpoint, no screen, no Compose file, no `Dockerfile`, nothing under `web/`. `CLAUDE.md` is not the agent's to change: the text proposed for it goes in the progress file.

## Rules for this piece, on top of the parent's

1. The first twelve steps are not changed, moved or renumbered, and what they leave is not changed.
2. Every new step is a management command run as `manage.py` would run it, and every write goes through the action layer.
3. An existing test is changed only where it states the list of steps, their number, the lines `load_demo` prints or the entries a load gains; and `test_the_demos_steps_are_the_commands_the_check_scripts_run` is changed to hold the first twelve steps, and the helpers `REPORTING` and `write_reports` to know the new steps. Each change is listed with its file, its line and its reason. Any other change to an existing test is a reason to stop and report.
4. The packet is made by a staff member and never by the system actor, and no file is added to the list of those that may use the system actor.
5. The numbers in `scripts/check_prod.sh` and the progress file are measured by a run and never worked out by hand.
6. Nothing is pointed at a hosted database. The piece is built and checked on the laptop alone.

## Known limits accepted for this piece

- The first release after this piece is merged executes forty new steps on the database that holds the demo, which a cold reading put at about two minutes on the host. The app keeps serving meanwhile. Every later release issues them again as replays, which is quicker.
- On a hosted copy where a visitor has already made a packet of February 2025, the demo's packet is the next version and not the first.
- The upgrade of a database that holds the twelve is proven with real commands on the small world and tried once by hand on the full one. `make check-prod` does not run it.
- A fresh start of the hosted copy takes longer than before by the same amount, each time.
- The packet is made by a made-up manager, whose email the packet shows.
- `assoc-002` has no packet, no invoice email and no open bill after its year is closed: it shows a closed year and nothing that waits.
- Only two of the fifty associations have books.

## Rollback Plan

Reverting the merge takes the forty steps out of the list. A hosted copy that already ran them keeps the year and the packet: nothing recorded is deleted. Removing them from a host means starting it afresh (`docs/hosting/railway.md`, point 9).

## Out of Scope

Books for more associations, a packet for any other month, the lender questionnaires' demo data, which its own piece adds at its merge, and any change to what `make check` does.

## Related

`docs/decision-logs/0042`, `docs/specs/h1-demo-hosting.md`, `docs/specs/m1-9-year-end.md`, `docs/specs/m3-2-board-packet.md`, `docs/hosting/railway.md`, hosting rules 4 and 5 of `CLAUDE.md`.
