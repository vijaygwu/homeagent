# Hosting piece 2: the demo gains a closed year and a packet, progress

Spec: `docs/specs/h2-demo-year-and-packet.md`. Branch: `h2-demo-year-and-packet`, cut from `main` at `c29aa28`. Built in one run by one agent, in its own worktree, `homeagent-h2`, with its own two Compose projects, `homeagent-h2` and `homeagent-h2-prod`. No other checkout was read, and nothing was pointed at a hosted database or done at a host. Choices the spec left open are in `docs/decision-logs/0043-h2-choices.md`.

## Steps

- 2026-11-27: Read the brief, `CLAUDE.md`, the spec, decision log `0042`, the sibling spec `docs/specs/h1-demo-hosting.md` with its progress file and the runbook, `docs/specs/m1-9-year-end.md`, `docs/specs/m3-2-board-packet.md`, rules 1 to 12 of the two parents, and the code the spec cites: `server/world/demo.py`, `load_demo`, `release`, the six commands of a month and a year, `server/world/replay.py`, `server/packets/`, `server/actions/execute.py`, the two check scripts and the tests beside them. The spec's "Current State" holds on `c29aa28`.
- 2026-11-27: No baseline of `make test` was run before the first change. The whole suite was run on this branch once the code was written, and again in the gate.
- 2026-11-27: `manage.py make_packet`, in `server/packets/management/commands/make_packet.py`, with 3 tests in `server/packets/tests/test_make_packet.py` (H2-5).
- 2026-11-27: `DEMO_STEPS` gains its forty steps after the twelve, the helpers take the association, and `load_demo` gains `--steps N` and takes its count from the list (H2-7). `server/world/tests/test_load_demo.py` has 85 tests where it had 48: 24 more cases of two existing tests, which run once for each step that writes a report, and 13 new ones, counting each case of one that runs for seven steps.
- 2026-11-27: The test with real commands on the small world, `server/world/tests/test_demo_year_and_packet.py` (H2-1 to H2-4, H2-6). It passed the first time it was run, in 70 seconds: no step of the forty failed at the small scale.
- 2026-11-27: `scripts/check_prod.sh`: the numbers of the second and the third load, the checks of `assoc-002`, the packet made once more, and the read of the database. Its first run was the first load of the forty steps on the full world, and none failed. The first load gained 25,110 audit entries, the second 28 and the third 0, as the spec expects: 24,106 as before, 1,003 commands of `assoc-002`'s year and the packet. `verify_ledger` and `verify_statements` hold for 2025-12 of `assoc-002`, with 55 and 36 checks, and `verify_year_end` for 2025, with 6. `make_packet` answered `assoc-001 2025-02: make_board_packet ended executed (replayed)`, and the database held the one packet, an open March and one pending proposal. Every line of the script passed but the comparison of the development project's containers before and after, near its end, which failed through the builder's own doing: `make test` had been started in the development project while the script ran, so a `tools` container was there at the end that was not there at the start. The script was right to fail. Nothing is run in the development project beside it since.
- 2026-11-27: `docs/hosting/railway.md`: points 1, 6, 7 and 8.
- 2026-11-27: `make test` on the branch, before the breaks: ruff with no finding, mypy `Success: no issues found in 359 source files`, `1704 passed in 2094.36s (0:34:54)`, Biome with 65 files checked and no fix applied, `tsc --noEmit` with no finding, and 201 Vitest tests in 17 files. The production check and this suite ran side by side for a part of that time, on a machine other builds were using. One more pytest test was added after it.
- 2026-11-27: The deliberate breaks, one at a time, each put back: see "Deliberate breaks". One was caught by no test that existed when it was made; a test was added for it.
- 2026-11-27: The merge gate from a clean state, on `08c35bc`: `make check` exit 0 in 2,144 seconds, with 1,705 pytest tests, 201 Vitest tests and 9 Playwright tests. See "The two gates".
- 2026-11-27: `make check-prod` from the same commit, with a clean working tree: exit 0 in 200 seconds, the three loads gaining 25,110, 28 and 0 audit entries.
- 2026-11-27: The trial by hand of H2-4 on the full world: a database that held the first twelve steps' load gained 1,008 audit entries at the next release, which took 32 seconds. Then the figures of H2-9 were taken, and both stacks were stopped.

## The two gates

Both ran on `08c35bc`, with a clean working tree before and after. The commits after it change this file alone.

**`make check`, from a clean state**, in this worktree's own Compose project, `homeagent-h2`, in this order and without `make reset`:

1. `make down`: exit 0, in 3 seconds.
2. `git clean -Xdf -- server web`: exit 0.
3. `docker compose --profile tools build --no-cache`: exit 0, in 77 seconds.
4. `make up`: exit 0, in 16 seconds.
5. `make check`: exit 0, in 2,144 seconds, which is 35 minutes 44 seconds.

What `make check` ran and counted:

- `make types` wrote `web/openapi.json` and `web/src/api/schema.d.ts`, and neither differed from its committed copy.
- ruff: `All checks passed!` and `359 files already formatted`. mypy: `Success: no issues found in 359 source files`.
- pytest: `1705 passed in 1885.05s (0:31:25)`. Before this piece there were 1,664; it adds 41.
- Biome: 65 files checked, no fix applied. `tsc --noEmit`: no finding. Vitest: 201 passed in 17 files, as before this piece.
- `scripts/check_full_world.sh`: 22,294 commands executed in 56.001 seconds, then 22,294 replayed in 10.81; all 12 checks hold after each.
- `scripts/check_month_close.sh`: 842 commands through 2025-01-31 and 1,507 through 2025-02-28; `adopt_budget ended executed` and, in the last pass, `(replayed)`; all 55 and all 37 checks hold for each month, and in the last pass all 55 and all 36.
- `scripts/check_invoice_inbox.sh` and `scripts/check_documents.sh`: both files are the pinned ones; one email proposed and two that need a person; 268 documents executed and then 268 replayed; 268 documents and 3,083 sections found as written, both times.
- Playwright: `9 passed (12.1s)`.

**`make check-prod`**, from the same commit and the clean working tree, under `homeagent-h2-prod`: exit 0, in 200 seconds. The script starts by removing its own project's containers and volumes and builds both images, so the run started from an empty volume. What its lines showed:

- The three `manage.py check` lines under `HA_HTTPS=1`: `System check identified no issues`, three times.
- Ten seconds after the app was started with nothing migrated: `probe: ok: nothing listens on port 8080`, and the waiting line in the app's log.
- The first release: `load_demo: all 52 steps ran; the company gained 25110 audit entries`. The app became healthy in the container it was started in.
- In a new container: the second load gained 28 audit entries and the third 0, each with `--expect-replay`.
- `verify_ledger --expect-replay`: all 55 checks hold for 2025-01 and for 2025-02 of `assoc-001`, and for 2025-12 of `assoc-002`. `verify_statements`: all 36 hold for each of the three. `verify_year_end` for 2025 of `assoc-002`: all 6 checks hold. `verify_documents --expect-replay`: 268 documents and 3,083 sections are in the database as written.
- `make_packet`: `assoc-001 2025-02: make_board_packet ended executed (replayed)`.
- The read of the database: one packet in the company, that of `assoc-001` for 2025-02, version 1, with no note, made by the staff member the world assigns it; March 2025 of `assoc-001` open; one pending proposal.
- The probe's five lines, each `probe: ok`.
- `web/e2e/smoke.spec.ts` against `http://prod-app:8080`: `1 passed (941ms)`.
- The development project had the same containers and volume afterwards, and the production stack was removed: no container and no volume of `homeagent-h2-prod` was left, and its three images were.

`make check-prod` exited 0 twice on that commit and never needed a second try there: this run, and one kept with `KEEP=1`, in 214 seconds, with the same three numbers. Before that commit it was run five times: the first run, which the steps tell of, and the four with a break.

## The trial by hand of H2-4

On `08c35bc`, with the images the gate's `make check-prod` had built, on the full world, under `homeagent-h2-prod`. Each call was the prefix `scripts/check_prod.sh` builds as `$C`, `docker compose -p homeagent-h2-prod -f docker-compose.prod.yml`, and then:

1. `down -v`: exit 0.
2. `up -d --wait prod-db`: exit 0.
3. `run --rm -e HA_DEMO_DATA=0 prod-release sh -c "python manage.py release && python manage.py load_demo --steps 12"`: exit 0, in 76 seconds. Its last line: `load_demo: the first 12 of 52 steps ran; the company gained 24106 audit entries`, which is the number a hosted copy gained on 2026-11-27.
4. `run --rm prod-release`, timed: exit 0, in 32 seconds, the whole job from the container's start to its end, on a new disk. It found the company again, `load_demo: this world's company is in the database`, and its last lines were `load_demo: all 52 steps ran; the company gained 1008 audit entries` and `release: done`. 1,008 is the four matchings of `assoc-001`, 1,003 commands of `assoc-002`'s year and the packet.
5. `down -v`: exit 0.

No container and no volume of `homeagent-h2-prod` was left.

## The figures of H2-9

Taken on `08c35bc`, on the founder's laptop, in Docker's own Linux machine, which has 7.7 GiB, while other builds were using the machine.

| What | Figure | In `docs/progress/h1-hosting.md` |
|---|---|---|
| The release job's first load on an empty volume, the whole job | 100 seconds | 71 seconds |
| The most memory that job used | 316,948,480 bytes, about 302 MiB | 316,153,856 bytes, about 302 MiB |
| The database's volume at the end of a run kept with `KEEP=1` | 172 megabytes | 152 megabytes |
| The upgrade of a database that holds the twelve, the whole job | 32 seconds, 1,008 audit entries | |
| The first load's audit entries | 25,110 | 24,106 |
| The second and the third load's | 28 and 0 | 4 and 0 |
| `make check-prod` | 200 seconds, and 214 kept | 153 seconds |
| The most the running app used, read at the end of the kept run | 343,474,176 bytes, about 328 MiB | 342,704,128 bytes, about 327 MiB |

- The job's time and memory were taken as rule 17 of the sibling spec says: with the production stack down and its volume removed, `prod-db` was started and `prod-release` was run with `python manage.py release; s=$?; cat /sys/fs/cgroup/memory.peak; exit $s`. After that one load the volume held 171 megabytes.
- The volume's figure was read with `exec -T prod-db du -sm /var/lib/postgresql` at the end of a run kept with `KEEP=1`, after the browser test. The stack was then removed with `--profile release --profile e2e down -v`.
- The job's peak memory is what it was before this piece, to within a megabyte: the forty steps do not raise it. A host that gives `release` and `app` 512 MiB each and the volume a gigabyte has room to spare, as before.
- The times are for a busy laptop and say little about a host. Of the 100 seconds of the first load here, the loader's step took 54; on Railway it took 250 on 2026-11-27. Of the 32 seconds of the upgrade, finding the loader's 22,294 commands there took 11.

## Edits to existing tests

Every change to a test that existed on `c29aa28`. All are in `server/world/tests/test_load_demo.py`, and each is one that rule 3 of the spec allows: the test states the list of steps, their number, a line `load_demo` prints, or is one of the helpers `REPORTING` and `write_reports`, or is the test that holds the steps to the scripts of `make check`. No assertion was removed or loosened, and no other existing test was changed. The line is the line of the file as it was on `c29aa28`.

1. Lines 1 to 8, the module's docstring. It said "the demo's twelve commands" and "The twelve commands are stubs here". It now names no number, and names H2-7 and the test that runs the real commands. Reason: it stated the number of steps.
2. Line 19, the import. `get_commands` is imported beside `call_command`, for a new test. Reason: a new test needs it.
3. Lines 48 and 49, `REPORTING`. `(2, 3, 7, 12)` became the sixteen steps that write a report, `(2, 3, 7, 12, 13, 17, 20, 23, 26, 29, 32, 35, 38, 41, 44, 47)`, under a comment that says which they are. Three constants were added beside it: `STEPS = 52`, `FIRST_STEPS = 12` and `REPLAYS`, the fourteen of the sixteen that are replays. Reason: the helper is to know the new steps (rule 3). The two existing tests that run once for each step of `REPORTING` now run 16 times each and not 4, unchanged.
4. Lines 53 and 54, the docstring of `expected_steps`. "The twelve commands as the spec lists them" became "The commands as the two specs list them". Reason: it stated the number.
5. After line 56, one line added in `expected_steps`: `year = ["--dir", d, "--association", "assoc-002"]`. After line 69, forty entries added to the list it returns, the forty new steps written out one by one, under three comments. The first twelve entries are unchanged. Reason: the helper states the list of steps.
6. Line 74, the docstring of `Stubs`. "each of the twelve commands" became "each of the demo's commands". Reason: it stated the number.
7. Lines 127 to 130, the docstring of `write_reports`, and lines 157 and 158, its body. The two lines that made steps 3 and 7 add a run to `replay-report.json` became a loop over `REPLAYS` that does the same for all fourteen replays. Reason: the helper is to know the new steps (rule 3).
8. Line 184, `gained_line`. `all 12 steps ran` became `all {STEPS} steps ran`, which is `all 52 steps ran`. Reason: it states a line `load_demo` prints.
9. Lines 196 to 198, a comment in `test_load_demo_runs_its_steps_in_order`. "The twelve commands, in order" became "Every command, in order". Reason: it stated the number.
10. Lines 217 to 219, a comment in the same test, and line 225. The comment said that step 4 alone is run with `--expect-replay` and that four reports say nothing was executed. Step 14, the adoption of the second association's budget, is now run with the flag as well, so the one line that gave step 4 the flag in the expected list became a loop over steps 4 and 14, which first asserts that each is `adopt_world_budget`. Reason: it states the list of steps as `load_demo` runs them under the flag, and the spec has the second association's steps take the flag where the first's do.
11. Lines 311 to 313, the docstring of `test_expect_replay_fails_when_any_report_says_a_command_was_executed`. "all twelve steps run" and "any one of the four reports" became "every step runs" and "any one of the reports". Reason: it stated the number of steps and of reports.
12. Lines 317, 389, 406, 440, 501, 535 and 558: `assert len(stubs.made) == 12` became `assert len(stubs.made) == STEPS`, seven times, in six tests. Reason: each states the number of steps a whole load runs.
13. Lines 372 and 373, the docstring of `test_expect_entries_holds_the_load_to_a_number_of_audit_entries`. "all twelve steps ran" became "every step ran". Reason: it stated the number.
14. Lines 599 to 601, 606, 608 and 609, in `test_the_demos_steps_are_the_commands_the_check_scripts_run`. The docstring says that `DEMO_STEPS` begins with the twelve commands of the first spec. The test now takes the first twelve steps of `DEMO_STEPS`, compares them with the first twelve of `expected_steps`, asserts that they are twelve, and compares the reports of those twelve with the list that was there. The part that looks each command up in the four scripts and the Makefile is unchanged and now runs over those twelve. Reason: rule 3 names this change: the test holds the first twelve steps to the scripts.

`server/world/tests/test_release.py` is unchanged: it stubs `load_demo` whole, and already asserts that `release` gives it no option.

## Deviations

- **No baseline before the first change**, as the steps say.
- **The trailer of the commits** is the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`, as the brief and rule 10 of `docs/specs/m1-ledger.md` say. The harness the agent ran in suggested a trailer that names a model; the project's rule was followed.
- **Commands run on the host.** The brief allows git, docker, make and a shell. `grep`, `sed`, `cat`, `tail`, `cut`, `date`, `wc`, `ls` and `chmod` were used on the host to read files and command output and to wait. Source files were changed with the file-writing tool or by short Python scripts of exact replacements run in the `tools` container. Every Python and Node command of the project ran in a Compose service. One slip: an empty `python3 -` was typed on the host once, to see whether the host had one. It was given no code, ran nothing of the project and changed nothing.
- **Scratch files** (logs, the scripts that make the edits and the breaks) are in `var/scratch/` of this worktree, which git ignores.
- **The first run of `make check-prod` failed at its comparison of the development project**, through the builder's own doing, as the steps say. Its stack was left up, as the script leaves it on a failure, and the next run of the script removed it.
- **Calls with `docker-compose.prod.yml` beside `make check-prod` and the trial of H2-4.** The brief names those two. H2-9 asks for two figures "as `docs/progress/h1-hosting.md` measured them", and rule 17 of the sibling spec writes the calls out, so these were also made, each with `-p homeagent-h2-prod`, through a wrapper that refuses a name that does not end in `-prod`. For the job's time and memory, after the trial had left the stack down and its volume removed: `up -d --wait prod-db`, `run --rm prod-release sh -c 'python manage.py release; s=$?; cat /sys/fs/cgroup/memory.peak; exit $s'`, `exec -T prod-db du -sm /var/lib/postgresql` and `down -v`. On a stack kept with `KEEP=1 make check-prod`: `exec -T prod-db du -sm /var/lib/postgresql`, `exec -T prod-app cat /sys/fs/cgroup/memory.peak` and then `--profile release --profile e2e down -v`, the removal the script's own comment gives. On the stack the failed first run left up, three reads: `ps`, the same `du` and the same `cat`. The four breaks of the script ran the script itself, as `sh -x scripts/check_prod.sh`. The wrapper reads the project's name as the script does, from `docker compose config`, of which it prints the one line that holds the name.
- **Test counts.** The Testing Plan names no number. 41 pytest cases were added: 1,664 existed on `c29aa28` and 1,705 exist now. No Vitest test and no Playwright test was added or changed: 201 and 9.

## Paths changed

Every path that differs from `c29aa28`, each one the spec's table "Shared files this piece may change" names:

| Path | Change |
|---|---|
| `server/world/demo.py` | the forty steps after the twelve, the helpers that take the association, the docstring |
| `server/world/management/commands/load_demo.py` | the count from the list, `--steps`, the help text |
| `server/world/tests/test_load_demo.py` | the edits listed above, and 13 new tests |
| `server/world/tests/test_demo_year_and_packet.py` | new: the test with real commands on the small world |
| `server/packets/management/__init__.py`, `server/packets/management/commands/__init__.py`, `server/packets/management/commands/make_packet.py` | new: the command |
| `server/packets/tests/test_make_packet.py` | new: its tests |
| `scripts/check_prod.sh` | the two numbers, the checks of `assoc-002`, the packet made once more, the read of the database, and its comment |
| `docs/hosting/railway.md` | points 1, 6, 7 and 8 |
| `docs/progress/h2-demo.md`, `docs/decision-logs/0043-h2-choices.md` | new |

No other path was changed: no migration, no model, no endpoint, no screen, no Compose file, no `Dockerfile`, nothing under `web/`, not `server/world/replay.py`, not `server/world/tests/test_release.py`, not `CLAUDE.md`, and no dependency file.

## Deliberate breaks

After the tests passed, the piece's own code was broken on purpose in 29 places, one at a time, and each was put back. The working tree was clean before the first and after the last.

**25 in the code the tests run**, each one exact replacement in one committed file, made by a script that stops unless its text matches exactly once, removes the file's compiled copy, runs the named test files one by one, stopped at the first failure, and writes the file's own bytes back whatever happens. `stubs` is `server/world/tests/test_load_demo.py`, `small world` is `server/world/tests/test_demo_year_and_packet.py`, and `command` is `server/packets/tests/test_make_packet.py`. Each test file named for a break was run by itself and failed.

| | Break | Caught by |
|---|---|---|
| 1 | The year's steps put before the documents | stubs |
| 2 | A month of `assoc-002` left open: December is not closed | stubs; small world |
| 3 | The year not closed: no `close_year` step | stubs; small world |
| 4 | The packet made for `assoc-002` | stubs; small world |
| 5 | The packet made as the system actor | command; small world; `test_system_actor_is_built_only_by_the_loader_and_tests` |
| 6 | A second run that makes version 2: the key changes at each run | command; small world |
| 7 | March of `assoc-001` closed: three steps more at the end | stubs; small world |
| 8 | A step's count written as a number, 52 | stubs, in the test that puts a list of three in place |
| 9 | `--steps N` runs one step more | stubs; small world |
| 10 | `--steps` takes 0 | stubs |
| 11 | `--steps` takes a number above the list's length | stubs |
| 12 | The last line under `--steps` says that all the steps ran | stubs; small world |
| 13 | A run that stops before the loader's step counts the company of an old file | stubs |
| 14 | The second association's budget is not held to a replay | stubs |
| 15 | The year closed before the months of 2026 are opened | stubs; small world |
| 16 | Every month replayed through its 28th day | stubs; small world |
| 17 | The second association's replays write no report | stubs |
| 18 | The packet given a note | command; small world |
| 19 | The packet made by the last staff member assigned, not the first | command |
| 20 | `make_packet` exits 0 when the call is refused | command |
| 21 | The key written with the month first | command |
| 22 | A month of any shape handed on to the command | command |
| 23 | An association with no assigned staff member gets a packet from the first staff member of the loader's file | command |
| 24 | The company not found and not counted when `--steps` is given | stubs; small world |
| 25 | Under `--steps` the company is not looked for on a new disk | stubs, by the test added for it |

**Break 25 was caught by no test that existed when it was made.** Every test of `--steps` either had the loader's file in place or started from an empty database. `test_steps_finds_the_company_again_as_a_whole_load_does` was added. The break was then made twice: with the new test left out, the two files pass, 85 tests; with it, it fails.

**Four with `scripts/check_prod.sh`**, each with the script run under a trace, `sh -x scripts/check_prod.sh`, on the full world, on the image a host runs. The script's own lines were left as they are.

| Break | Where the script failed | After |
|---|---|---|
| A second run that makes version 2: the key changes at each run | The long line, at the second load: `load_demo: --expect-entries 28: the company gained 29 audit entries` | 170 seconds |
| The packet made for `assoc-002` | The line that requires the replay's line: `make_packet` for `assoc-001` answered `assoc-001 2025-02: make_board_packet ended executed`, with no `(replayed)` | 190 seconds |
| The year not closed: no `close_year` step | `verify_year_end`: `assoc-002 2025: 3 of 6 checks failed`, the first of them `year closed: expected closed by system:None, found no closed year` | 188 seconds |
| The packet given a note | The read of the database: it held a packet with the note `The demo's.` where none is wanted; the loads, the checks of both associations and the replay's line had passed | 201 seconds |

After each of the four the stack was left up, as the script leaves it on a failure, and the next run removed it.

## Proposed text for `CLAUDE.md`

`CLAUDE.md` is the founder's and was not changed. Proposed:

- **Hosting rule 4** becomes, in the spec's words:

  ```
  4. The demo is what `DEMO_STEPS` of `server/world/demo.py` loads: the commands that leave data in the four scripts of `make check`, then the fiscal year 2025 of a second association, and one board packet. A piece that adds data to what `make check` leaves adds its commands there and its checks to `scripts/check_prod.sh`, at its merge. A step is added after those that exist, so that a copy that holds the demo gains it at its next release.
  ```

- **In the row for `make check-prod`**, two parts are no longer true: the number of entries a second load adds, and which associations are checked. The words

  ```
  in a new container migrates again and loads twice more, which must add four audit entries, those of the matchings, and then none; checks the books, the statements and the documents of `assoc-001` with `verify_ledger`, `verify_statements` and `verify_documents`;
  ```

  become

  ```
  in a new container migrates again and loads twice more, which must add 28 audit entries, those of the matchings of the fourteen reconciled months, and then none; checks the books and the statements of the two closed months of `assoc-001` and of December 2025 of `assoc-002` with `verify_ledger` and `verify_statements`, the year end of `assoc-002` with `verify_year_end`, and the documents with `verify_documents`; makes the demo's board packet once more with `manage.py make_packet`, which must be a replay; reads in the database that the company holds exactly one packet, that of February 2025 of `assoc-001`, version 1, with no note, made by the manager the world assigns it, that March 2025 of `assoc-001` is open, and that exactly one proposal waits;
  ```

  and in the row's last sentence, after "or the commands `wait_for_migrations`, `release` and `load_demo`", the words "or `server/world/demo.py` or a command it names" are added.

- **In the paragraph that begins "The current specs are"**, after the sentence on the hosted demo: "Its second piece, the demo's closed year and its board packet, is `docs/specs/h2-demo-year-and-packet.md`."

- **In the paragraph under the table**, at its end: "`manage.py load_demo --steps 12` loads what the demo held before it gained its closed year and its packet, and no more; without `--steps` every step runs. `manage.py make_packet --dir D --association A --period YYYY-MM` makes the board packet of a closed month of a loaded world, with no note, as the staff member the world assigns the association; run again it makes no second version. It is a step of the demo and is not run on the development database by `make check`, whose browser test expects to find no packet."

## Not verified

- **Nothing on a host.** No account, no tool of a host and no request to a host was used. The first release after this piece on the hosted database is met there for the first time: how long the forty steps take, and that the earlier `app` serves meanwhile.
- **The hosted database as it is today.** The upgrade was run on a database that the first twelve steps had just loaded: on the small world in the test, and once by hand on the full one. What a visitor has done on the hosted copy since 2026-11-27 was not seen and cannot be from here. A step of the forty is refused, and the release then fails at the load while the app keeps serving what it has, if someone there has set up a ledger for Boone Townhomes or posted into its books, or has made the manager the world gives Taylor Homeowners Association inactive or changed that member's role.
- **What the founder should see at the kept address** was not looked at through the screens. No session was opened as the admin: the staff password is in `.env`, which the build does not read. The script reads the same facts in the database, the one packet, the open March and the one proposal that waits, and the product's own checks hold for Boone Townhomes' December and year end.
- **The proposal approved on the full world.** H2-6 is shown by the test, on the small world. On the full world the proposal is left as a visitor is to find it.
- **Each load in a process of its own, at the small scale.** The test runs its four loads in one process. The script runs the full world's three loads in two containers, the second and third in one.
- **The three emails on the full world** are not counted by the script. The test counts them on the small world, and the script requires the one pending proposal.
- **A quiet machine.** Other builds were using the machine during every run and every measurement here.
- **HTTPS, another processor, and a migration on data an earlier commit wrote**: as in `docs/progress/h1-hosting.md`. This piece adds no migration.

## For the founder to decide

1. **The text for `CLAUDE.md`** above: hosting rule 4, the row for `make check-prod`, and two sentences.
2. **When to merge and push.** A push to `main` deploys, and that release executes the forty steps on the hosted database, once. It rests on that database being what the first twelve steps left. "Not verified" says what a visitor may have changed there and what then happens: the release fails at the load, the app keeps serving, and a fresh start clears it (`docs/hosting/railway.md`, point 9).
3. **The packet's key is fixed for good once the host has run it.** Its payload has no note, and its actor is the manager the world assigns Taylor Homeowners Association, `manager1@example.com`. Another payload or another actor under that key is refused, so a change to either later means a fresh start. The packet's cover shows that made-up address.
4. **The volume.** The database now holds 172 megabytes after a load, against 152. The hosted volume was 5 GB on 2026-11-27.
5. **The choices of decision log `0043`**, items 6, 9, 10, 14 and 20 first.
6. **Outside this piece.** Biome prints three warnings of `noDescendingSpecificity` for `web/src/styles.css` in every run of `make test`. They do not fail the gate and are not this piece's to change.

## Merged

- 2026-11-28: merged to `main` as `d8bd90a`, after design piece 1 (`e28e7fc`), with the text proposed above in `CLAUDE.md` as `1424933`. Before the merge the founder's session ran its own gate on `eac98f5` from a clean state (exit 0 in 2,168 s; 1,705 pytest, 201 Vitest, 9 Playwright), `make check-prod` (exit 0 in 196 s; loads of 25,110, 28 and 0 entries), three breaks of its own, each caught, and a rehearsal of what the host does: a database loaded twice by the image of the commit the host ran (24,106 and 4 entries), then this piece's release on it (exit 0 in 34 s, all 52 steps, 1,004 entries), then a load of 24 entries and one of none, with every check of the books holding for both associations. On `1424933`, with both pieces: the gate exit 0 in 2,482 s and `make check-prod` exit 0 in 222 s, with loads of 25,110, 28 and 0 entries. What the hosted database held when the push went out was not seen.
