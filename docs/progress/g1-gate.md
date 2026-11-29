# Gate piece 1: the server's tests side by side, progress

Spec: `docs/specs/g1-server-tests-side-by-side.md`. Branch: `g1-server-tests-side-by-side`, cut from `main` at `e2a9519`, which is "the base" below. Built in one run by one agent, in its own worktree, `homeagent-g1`, with the Compose project `homeagent-g1`, and with a second worktree, `homeagent-g1-b`, for the paired gates of G1-14 alone. No other checkout was read, neither `.env` was changed or printed, and no model was called: `ANTHROPIC_API_KEY` was exported empty in the shell of every command. Choices the spec left open are in `docs/decision-logs/0051-g1-choices.md`.

The code is in five commits, `ff54388` to `313d784`. Every commit after `313d784` changes this file and the decision log alone, so "the last commit that changes code" is `313d784`, and every run below ran its code.

## Steps

- 2026-11-28: Read the brief, `CLAUDE.md`, the spec, decision logs `0050` and `0034`, rules 1 to 6 and the conventions of `docs/specs/m0-foundations.md`, the rules of `docs/specs/m1-ledger.md`, and the code the spec names: the `Makefile`, `scripts/test_db.sh`, `docker-compose.yml`, `server/pyproject.toml`, `server/uv.lock`, `server/conftest.py`, `server/homeagent/settings.py`, `db/init/00-roles.sh`, `db/privileges.sql`, both Dockerfiles, `scripts/check_prod.sh`, and the thirteen test files with `server/ledger/tests/closing.py`.
- 2026-11-28: On the base, before any change: `make -n test` and `uv run pytest --collect-only -q` were kept, for G1-3. The base collects 2,030 tests.
- 2026-11-28: The table of "The tests marked in advance" was confirmed by search before anything was marked: see "The tests marked `serial`". No difference.
- 2026-11-28: The dependency (`ff54388`), `scripts/test_db.sh` (`9edd9fa`), the hook and the guard (`9c11044`), the twenty markers (`eed9d0f`), and the `Makefile`, `scripts/test_server.sh`, the count and the four tests (`313d784`).
- 2026-11-28: Claim 6 was shown by hand on `tenancy` and `accounts`. It holds as worded, and it showed that today's order is not file by file: see "Where the code differs from the spec's Current State".
- 2026-11-28: The deliberate breaks that need no run of the suite: 35, each restored, each caught. See "The deliberate breaks".
- 2026-11-28: The first run of the whole suite side by side, `make test JOBS=4`: exit 0, with the memory of the project's containers under half of what Docker is given, so the build went on. Then `make test JOBS=2`: exit 0. See "The default" and "Every run of the suite".
- 2026-11-28: By command: the copies after six and then two workers, the five refused arguments, `make test JOBS=`, and `scripts/test_db.sh 4` with a session held open in one copy and again with it closed (G1-4, G1-11).
- 2026-11-28: The runs with a temporary change, each restored: a test that ends its worker, a worker ended when its collection is done, a misspelt marker, the first test of each worker failing under `make check`, and one marked test failing (G1-9, G1-10).
- 2026-11-28: G1-11: `make test` interrupted by `SIGINT` to the process group of make; the run's container was left up and was stopped by hand; the next `make test` exit 0. Then `make test JOBS=1`: exit 0, `2034 passed in 2621.43s`, and the cluster held `homeagent_test` and no copy.

The criteria, the seven claims, the paired gates, the gate of G1-13 and the production check are added below when their runs are made.

## The default: what Docker is given, the memory, and the two runs (G1-2)

`docker info --format '{{.NCPU}} {{.MemTotal}}'` printed `12 8319172608`: 12 processors and 8,319,172,608 bytes, which is 7,934 MiB, or 7.75 GiB. Half of it is 3,967 MiB. No setting of Docker was changed.

Memory was read with `docker stats --no-stream` every 10 seconds for the whole of a run and summed over the running containers of the Compose project `homeagent-g1`, found by the label Compose gives them: the database, the run's `tools` container, and in the last minute of `make test` the `web` container. The highest sum is a reading and not a peak: a higher moment between two samples is not seen.

| Run | The server's time | The count's line | Memory |
|---|---|---|---|
| `make test JOBS=4`, started 14:44:21, exit 0 in 890 seconds | 862 seconds: the copies 1, `scripts/test_server.sh` 861. pytest: `2006 passed in 807.93s (0:13:27)`, then `28 passed, 2006 deselected in 44.90s` | `server tests: 2034 collected, 2006 passed side by side, 28 passed one after another` | 89 samples. Highest sum 2,284 MiB, while the server's tests ran: the `tools` container 2,042 and the database 242. That is 29 percent of what Docker is given |
| `make test JOBS=2`, started 14:59:38, exit 0 in 1,440 seconds | 1,414 seconds: the copies 1, `scripts/test_server.sh` 1,413. pytest: `2006 passed in 1360.51s (0:22:40)`, then `28 passed, 2006 deselected in 45.19s` | the same line | 144 samples. Highest sum 1,666 MiB, while the `web` container ran the screens' tests. While the server's tests ran, 140 samples, the highest was 1,443 MiB: `tools` 1,229 and the database 214 |

Both runs were made while two other projects, `homeagent-c1` and `homeagent-m4-6-2`, each ran its own server tests on the laptop, in a `tools` container that `docker ps` named before and after. So neither time is a time on a quiet laptop: see "The time".

**The stop was not reached.** The run at 4 read 2,284 MiB, under half of what Docker is given, and no process was killed for memory. Over all eight runs at 4 workers that ran the first phase to its end, the highest reading was 2,527 MiB, 32 percent, in the run with the misspelt marker. Two gates at once are in G1-14. So the default stays 4, as the spec has it.

## Every run of the suite

Every run of the whole suite the build made, in the order made, with none left out. All ran the code of `313d784`. "Server" is the server's time: the seconds `scripts/test_db.sh` printed for the copies and the check, and the seconds `scripts/test_server.sh` printed. "Memory" is the highest sum of the samples, in MiB, with their number. The count's line, where one was printed, was `server tests: 2034 collected, 2006 passed side by side, 28 passed one after another` unless the row says otherwise.

Runs with no temporary change in them:

| # | Command | Started | Exit | Wall | Workers | pytest's own lines | Count | Server | Memory |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `make test JOBS=4` | 14:44:21 | 0 | 890 s | 4 | `2006 passed in 807.93s`; `28 passed, 2006 deselected in 44.90s` | the line | 1 + 861 | 2,284 (89) |
| 2 | `make test JOBS=2` | 14:59:38 | 0 | 1,440 s | 2 | `2006 passed in 1360.51s`; `28 passed, 2006 deselected in 45.19s` | the line | 1 + 1,413 | 1,666 (144); 1,443 while the server's tests ran |
| 9 | `make test`, interrupted on purpose (G1-11) | 16:25:56 | 130 | 44 s | 4 | `4 workers [2006 items]`, then the signal | none | not printed | not sampled |
| 10 | `make test`, the next one | 16:27:07 | 0 | 925 s | 4 | `2006 passed in 849.18s`; `28 passed, 2006 deselected in 44.30s` | the line | 1 + 902 | 2,392 (93) |
| 11 | `make test JOBS=1` | 16:42:46 | 0 | 2,650 s | none | `2034 passed in 2621.43s (0:43:41)` | none, by design | 0 for the check; pytest 2,621 | 1,434 (265) |

Runs with a temporary change, each restored after it:

| # | Command and change | Started | Exit | Wall | pytest's own lines | Count | Server | Memory |
|---|---|---|---|---|---|---|---|---|
| 3 | `make test`, G1-9 (c): a test ends its worker | 15:25:43 | 2 | 34 s | `1 failed, 24 passed in 12.54s` | not reached | 0 + 18 | 984 (4) |
| 4 | `make test`, G1-9 (d): a worker ends when its collection is done | 15:26:28 | 2 | 69 s | `no tests ran in 4.13s`; `28 passed, 2006 deselected in 44.50s` | `server tests: REFUSED: 2034 tests were collected, and 0 passed side by side and 28 one after another` | 0 + 55 | 901 (7) |
| 5 | `make test`, G1-10: a marker misspelt | 15:27:51 | 2 | 841 s | `1 failed, 2005 passed, 4 errors in 819.97s` | not reached | 0 + 825 | 2,527 (84) |
| 6 | `make check`, G1-9 (a): the first test of each worker fails | 15:42:08 | 2 | 875 s | `4 failed, 2002 passed in 845.24s` | not reached | 0 + 852 | 2,494 (88) |
| 7 | `make test`, G1-9 (b): one marked test fails | 15:56:53 | 2 | 852 s | `2006 passed in 782.58s`; `1 failed, 27 passed, 2006 deselected in 42.63s` | not reached | 0 + 833 | 2,093 (86) |
| 8 | `make test`, G1-10: every marker out | 16:11:14 | 0 | 871 s | `2034 passed in 832.67s`; `2034 deselected in 2.00s`, exit 5 | `server tests: 2034 collected, 2034 passed side by side, 0 passed one after another` | 0 + 842 | 2,291 (88) |

In every run that reached them, ruff printed `All checks passed!` and `433 files already formatted`, mypy `Success: no issues found in 433 source files`, and the screens' part of `make test` 371 Vitest tests passed in 28 files.

**What else was running on the laptop.** `docker ps` was read before and after every run. For runs 1 to 11 it named, each time, a `tools` container of `homeagent-c1` and one of `homeagent-m4-6-2`, each running its own project's server tests one after another; during runs 6 and 7 also the browser tests of `homeagent-c1`; and during a part of run 11 a `tools` container of `homeagent-m4-5-1`. The stack of `homeagent` itself was up throughout, at rest. So no time above is a time on a quiet laptop.

## Where the code differs from the spec's "Current State"

One difference was found, and it bears on the design's own reasoning. Everything else the spec says of the code was found as written: the `Makefile`'s lines, the script's lines 9 to 31, the two roles, the two aliases, the lock, the 156 files and the 2,030 tests.

**Today's order is not file by file.** The spec's table says of the tests that commit: "a worker runs its files in today's order, so a test meets committed rows only from files that run before it today", and "The mechanism" says that with `--no-loadscope-reorder` "each worker runs its files in today's relative order". pytest-django sorts the collection before anything runs (`pytest_collection_modifyitems` in `pytest_django/plugin.py`, read in the image): every test that takes the database and is rolled back first, and every other test after them. So the base's collection, the order of today's run, has two parts:

- lines 1 to 1,234: the 1,234 tests that take `db` or carry `django_db`, of 113 files, file by file;
- lines 1,235 to 2,030: the other 796 tests, of 80 files, file by file. The 34 tests that commit are all here, since a test that commits takes `django_db_blocker` and no `db`.

37 files are in both parts. So today every rolled-back test runs before every test that commits, and no rolled-back test ever meets a committed row.

Side by side, xdist makes a file one unit of work, whole, and queues the files by where each first stands in the collection (`scheduler/loadscope.py`, read in the image, and shown by hand for claim 6). A worker runs a file's rolled-back tests and then that file's other tests, and then the next file. In the run for claim 6, `gw1` ran all of `tenancy/tests/test_context.py` and then `accounts/tests/test_signin.py`: 18 tests of the second ran after tests of the first that today run after them.

**What still holds, and why.** No rolled-back test meets a committed row side by side either, but for another reason than the spec gives. All 15 files that commit hold only tests that take no `db`, so each of them first stands in the second part of the collection, and xdist queues all 43 such files after the 113 that hold a rolled-back test. A worker is handed its files from the front of that queue, so on every worker every file with a rolled-back test has run before the first file that commits. The tests of the 37 files that are in both parts run earlier than today, and none of those commits: without the mark, pytest-django lets a test reach the database only through `django_db_blocker`, which only the 15 files and `world/tests/test_reports.py` take, and that one blocks with it.

**What does not hold it.** That is a property of the suite as it is, and nothing checks it. A file that held both a rolled-back test and a test that commits would be queued among the first 113, and every file a worker ran after it would find the committed rows, where today none does. Such a file would not fail for it on the day it was added; a test of another file might, on some later run, depending on which worker was handed what. A check would be short: no file holds both a test that takes `django_db_blocker` and a test that takes `db` or carries `django_db`. The spec names four tests, so the check was not added; it is put to the founder in the report.

The marked tests are not touched by this: they run after all the others, on `homeagent_test`, which the first phase leaves as the migrations made it.

## The tests marked `serial`

Twenty test functions, 28 tests, in thirteen files: the table of "The tests marked in advance", and no other. Each carries `@pytest.mark.serial` directly under the comment `# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well`. Five of the files gained `import pytest` for it: `agents/tests/test_lender_real_commit.py`, `documents/tests/test_real_commit.py`, `ledger/tests/test_budget_real_commit.py`, `ledger/tests/test_year_end_real_commit.py` and `packets/tests/test_real_commit.py`. Nothing else in a test file was changed: `git diff e2a9519 --stat -- server` gives 45 lines added to the thirteen, two for each of the twenty functions and one for each of the five imports, and none removed.

| File under `server/` | Tests marked | Where the one-second check is made |
|---|---|---|
| `actions/tests/test_concurrency.py` | `test_concurrent_same_key` | `_race`, in the file |
| `agents/tests/test_lender_real_commit.py` | `test_two_finalizes_at_once_leave_one_answer_sheet` | `_race_for_the_association` of `ledger/tests/test_vendor_payment_real_commit.py` |
| `agents/tests/test_report_real_commit.py` | `test_two_runs_at_once_leave_one_draft_and_one_proposal` | in the test itself |
| `documents/tests/test_real_commit.py` | `test_concurrent_recordings` | the same helper |
| `ledger/tests/test_bank_real_commit.py` | `test_concurrent_bank_commands` (4 cases), `test_concurrent_transfer_and_payment` (2) | the same helper, for the first through the four functions of `CASES` |
| `ledger/tests/test_budget_real_commit.py` | `test_concurrent_adoptions` | the same helper |
| `ledger/tests/test_close_real_commit.py` | `test_close_command_and_post_race` (2), `test_reversal_and_close_do_not_deadlock` (2) | `_one_after_the_other`, in the file; in the second test itself |
| `ledger/tests/test_document_real_commit.py` | `test_concurrent_payments_one_charge`, `test_concurrent_bills_one_payment` | `_race_for_the_unit`, in the file |
| `ledger/tests/test_real_commit.py` | `test_concurrent_set_up_ledger_calls`, `test_concurrent_reversals_of_one_entry`, `test_post_and_close_race` (2) | `_race_for_the_association` and `_race_post_and_close`, in the file |
| `ledger/tests/test_vendor_payment_real_commit.py` | `test_concurrent_approvals_of_one_bill`, `test_concurrent_payments` (2) | `_race_for_the_association`, in the file |
| `ledger/tests/test_year_end_real_commit.py` | `test_concurrent_openings`, `test_concurrent_year_closes` | the helper of `test_vendor_payment_real_commit.py` |
| `packets/tests/test_real_commit.py` | `test_concurrent_packets` | the same helper |
| `portal/tests/test_real_commit.py` | `test_concurrent_activation` | `_held_then_second`, in the file |

**The search, before anything was marked.** `grep -rnw` for `STILL_BLOCKED_AFTER` and the six helper names in every Python file under `server/` found them in the thirteen files and in `ledger/tests/closing.py`, which holds no test. The constant is used in a `join` at nine places: in the seven helpers, and directly at `test_close_real_commit.py:266` and `test_report_real_commit.py:96` (lines of the base). Every caller of a helper is one of the twenty functions, or one of the four functions of `CASES` in `test_bank_real_commit.py`, which only `test_concurrent_bank_commands` runs. Six files import `_race_for_the_association` from `test_vendor_payment_real_commit.py`, as the spec says. No other file under a `tests/` folder starts a thread, but for `homeagent/tests/test_probe.py`, whose thread serves a stand-in and is held to five seconds. So the table was found as the spec has it, with no difference.

**Not marked in those files**, as the spec has it, and named in the test of G1-8: `test_unbalanced_entry_cannot_commit`, `test_lines_cannot_be_added_to_a_posted_entry` and `test_database_refusal_inside_a_command_keeps_the_audit_entry` of `ledger/tests/test_real_commit.py`, which start no thread, and `test_trial_balance_is_one_moment_of_the_database` of `ledger/tests/test_close_real_commit.py`, whose thread is held only to the limit of 30 seconds.

**No other test was marked, and no test was made safe under rule 2:** no test failed in a side-by-side run that had no temporary change in it. See "Findings".

## Findings

**No test failed in a side-by-side run that had no temporary change in it.** So rule 4 was never called on: no test was made safe, none was marked beyond the table, and no test file was changed but the thirteen. The failures the build saw were the ones it made, in the runs of G1-9 and G1-10, and each is recorded under its criterion.

What the build found that the spec does not say, or says otherwise:

1. **Today's order is not file by file**, and what keeps a rolled-back test from meeting committed rows side by side is a property of the suite that nothing checks. See "Where the code differs from the spec's Current State". This is the finding to read first.
2. **pytest can exit 0 having run nothing, and did.** In G1-9 (d) a worker died when its collection was done; pytest printed `no tests ran in 4.13s` and exited 0. Only the count stopped the gate. The count is not a belt beside braces here.
3. **The first phase prints no "deselected".** Under xdist the line reads `4 workers [2006 items]` and then `2006 passed`. That 28 were left for the second phase is read from the two numbers and from the count's line, not from a word of pytest's.
4. **A misspelt marker fails the gate, but only after the first phase has run.** Under xdist an error in a worker's collection is reported at the end and does not interrupt, so the gate takes its 14 minutes to say so. The collection of step 2 does not catch it, since the spec gives that line no `--strict-markers`.
5. **An interrupted run leaves its container running, with its tests.** `SIGINT` to the process group of `make`, with no terminal, ended make and the Compose client; the `tools` container went on, with a session in each copy, and `scripts/test_db.sh` then refused the next run with its line. `docker stop <its name>` cleared it in 3 seconds. With a real terminal, Ctrl-C may reach the container; that was not tried.
6. **A session left in `homeagent_test` itself gets Postgres's message and not the script's line.** The drop of `homeagent_test` is line 9 of the script, which the spec keeps unchanged. A run interrupted in its second phase, or a `JOBS=1` run interrupted anywhere, leaves its session there. This was read in the script and not tried. See decision log `0051`, item 5.
7. **In the run at 2 workers the project's highest reading was not the server's tests.** It was 1,666 MiB while the `web` container ran Biome, `tsc` and Vitest; the highest while the server's tests ran was 1,443 MiB. At 4 workers the highest reading was taken while the server's tests ran, in every run.
8. **The 28 thread tests passed beside the others, once.** In the run of G1-10 with every marker out they ran in the workers, on a laptop where two other projects were running their own server tests, and all passed. One run shows nothing about a starved thread, which would pass too: that is why they are marked. They stay marked.
9. **The server's time depends on what else the laptop runs.** With two or three other projects running their own server tests, a run at 4 workers took 825 to 902 seconds in `scripts/test_server.sh`, the sum of the tests' own times was 2,925 seconds in the first run, and the slowest file took 284 seconds. See "The time".

## The deliberate breaks

Thirty-five breaks that need no run of the suite, made one at a time by a script (`var/g1-build/breaks.sh`, not tracked), each tried with one test or with `scripts/test_db.sh` alone, in the `tools` service, and each restored before the next. The script stops when a break does not apply to its file, when a file is not as committed after a restore, and when the tree is not clean. All four tests passed, alone, before the first break. **All 35 were caught: each check exited non-zero and said the words looked for.** The spec's Testing Plan lists seventeen of them; the others were added.

The "first test, in a worker" is `uv run pytest -n 2 --dist loadfile --no-loadscope-reorder --max-worker-restart 0 --strict-markers homeagent/tests/test_gate.py::test_a_process_reads_the_database_it_must`, which `gw0` runs.

| # | Break | What caught it, and what it said |
|---|---|---|
| 1 | The hook taken out of `server/conftest.py` | The guard, before the first test ran in a worker: `tests must run against homeagent_test_gw0, not 'homeagent_test' (the alias 'default')` |
| 2 | The hook taken out, and the guard as it was on the base | The first test, in a worker, at its first comparison: `At index 0 diff: 'homeagent_test' != 'homeagent_test_gw0'` |
| 3 | Only `default` pointed, `owner` left | The guard: `tests must run against homeagent_test_gw0, not 'homeagent_test' (the alias 'owner')` |
| 4 | Only `default` pointed, and the guard looking at `default` alone | The first test, in a worker, at the owner's connection |
| 5 | The environment's name not set | The first test, in a worker: `assert 'homeagent_test' == 'homeagent_test_gw0'` |
| 6 | The loop that switches autovacuum off taken out of `scripts/test_db.sh` | Step 4 of the script, exit 1: `homeagent_test must have at least one table and none with autovacuum on` |
| 7 | One copy made to differ from the template (autovacuum put back on one table of `gw1`) | Step 4 of the script, exit 1: `homeagent_test_gw1 does not have the figures of homeagent_test` |
| 8 | One copy fewer than workers | The worker without a database, in a run of two files in two workers: `database "homeagent_test_gw1" does not exist` |
| 9 | The comparison with N taken out of the count | The second test: `DID NOT RAISE` |
| 10 | The rule against a test case that is there twice taken out | The second test: `DID NOT RAISE` |
| 11 | A failure, an error and a skip let through by the count | The second test: `DID NOT RAISE` |
| 12 | The lines not held to pytest's own line | The second test: `DID NOT RAISE` |
| 13 | The second record read after an exit of 5 | The second test: the count refused a run it must take |
| 14 | Words counted and not lines | The second test: the count found 7 tests in the five lines, two of which hold a space |
| 15 | The second phase taken out of `scripts/test_server.sh` | The third test |
| 16 | `--no-loadscope-reorder` taken out | The third test |
| 17 | The first `--junitxml` taken out | The third test |
| 18 | The second `--junitxml` taken out | The third test |
| 19 | The count's call taken out | The third test |
| 20 | `-x` added to the side-by-side line | The third test |
| 21 | `-x` added to the serial line | The third test |
| 22 | `--max-worker-restart 4` for `0` | The third test |
| 23 | A line added to the script that counts the collection with `grep -c` | The third test |
| 24 | A record kept under `server/` | The third test |
| 25 | `addopts = "-x"` added to the pytest configuration | The third test |
| 26 | `uv run pytest -x` in the `Makefile` | The third test |
| 27 | `JOBS` handed to `scripts/test_db.sh` outside quotes in the `Makefile` | The third test |
| 28 | A `server/pytest.ini` that holds the configuration and `addopts` | The third test: `AssertionError: pytest.ini` |
| 29 | A marker with no comment | The fourth test, naming the file and the line |
| 30 | A marker written `@mark.serial` | The fourth test, naming the file and the line |
| 31 | A comment `# serial:` with no reason | The fourth test, naming the file and the line |
| 32 | The marker taken off one test of the table, `test_concurrent_packets` | The fourth test: `packets/tests/test_real_commit.py::test_concurrent_packets` |
| 33 | The marker taken off a parametrized test, `test_post_and_close_race` | The fourth test: `ledger/tests/test_real_commit.py::test_post_and_close_race` |
| 34 | The marker set for a whole file, `pytestmark = pytest.mark.serial` | The fourth test, naming the file and the line |
| 35 | A new file that imports `_held_then_second` and holds an unmarked test | The fourth test: `portal/tests/test_break_new_race.py::test_new_race` |

Three things about the script's own first pass, which is kept in `var/g1-build/breaks-first-pass.tsv`. For breaks 2 and 4 the check exited 1, and the script still wrote "not caught", because the words it looked for were a whole comparison that pytest prints shortened; it was given the test's line instead and both were run again. Break 28 was first a `pytest.ini` that held nothing: with it nothing runs at all, exit 4, since pytest then no longer reads `pyproject.toml`, so the third test never ran; it was made again with a file that holds the configuration, which the third test refuses. Break 24's name held a slash and its output was not kept; it was run again under another name.

**What no test holds, by design of the spec.** `scripts/test_db.sh` is read by no test: its argument check, its drop of old copies and its line about a session are shown by command (G1-4, G1-11), and its check of the copies runs in every `make test`. The default of 4 in the `Makefile` is held by no test. And the breaks of G1-9, which need a run of the suite, are under that criterion.

## The rows proposed for `CLAUDE.md` (G1-16)

`CLAUDE.md` is the founder's and was not changed. These two rows are proposed for the table of Makefile targets, to be put in by the commit that records the merge. The row of `make test` is given whole. Of the row of `make check` only its first sentence changes; the rest of that row stays as it is.

**The row of `make test`:**

> | `make test` | Rebuilds the `homeagent_test` database, with autovacuum off for its tables (`docs/decision-logs/0034`), and makes one copy of it for each worker, `homeagent_test_gw0` onward, which `scripts/test_db.sh` holds to the template's tables, policies, triggers and grants. Then runs ruff, mypy and the server's tests in `tools`, and Biome, `tsc --noEmit` and Vitest in `web`. The server's tests run side by side in `JOBS` workers of pytest-xdist, 4 unless given (`make test JOBS=6`; one of 1 to 8), each worker on its own copy, and in two phases (`scripts/test_server.sh`): every test that is not marked `serial` side by side, with a file's tests in one worker and no worker replaced when it dies, and then the marked tests one after another on `homeagent_test`. A count then holds the run to its collection: every test that was collected passed in one of the two phases, once, and none failed or was skipped. It prints `server tests: N collected, P1 passed side by side, P2 passed one after another`. A test that fails in the side-by-side run is a finding, and is never run again to get a pass: it is made safe or marked, in its own file, and the founder's session is told. A test may be marked `serial` only with its reason beside it: `@pytest.mark.serial` directly under a comment that begins `# serial:`. A test that asserts that a thread is still blocked after one second is marked so, and `server/homeagent/tests/test_gate.py` fails until it is. `JOBS=1` runs the tests one after another, exactly as before: `uv run pytest` with no option, on `homeagent_test`, with no copy, no record and no count. A skipped test fails the side-by-side gate, by its count, and would pass with `JOBS=1`: on that point the side-by-side gate is the stricter of the two. Side by side, pytest shows no output of a test as it runs, and `-s` and `--pdb` do not work: a test is debugged with `JOBS=1`. The copies stay in the database volume until the next `make test` or `make reset`; a `tools` container an interrupted run left holds sessions in them, and is stopped before the next run. |

**The first sentence of the row of `make check`:**

> | `make check` | The merge gate: `make types`, fails if either generated file is untracked or differs from its committed copy, then `make test`, with the server's tests side by side in 4 workers unless `JOBS` says otherwise (`make check JOBS=6`), then `scripts/check_full_world.sh`, then `scripts/check_month_close.sh`, then `scripts/check_invoice_inbox.sh`, then `scripts/check_documents.sh`, then `scripts/check_lender_questionnaire.sh`, then `scripts/check_board_report.sh`, then the Playwright tests in the `e2e` service. `make check JOBS=1` is the same gate with the server's tests one after another, exactly as before; where a test fails side by side it is used for a merge only when the founder says so, and the finding stays open. It calls no model and needs no API key. … |

The four sentences the spec asks for are in the row of `make test`: a failure side by side is a finding and is never run again; `JOBS=1` runs the tests one after another, exactly as before; a test may be marked `serial` only with its reason beside it; and a skipped test fails the side-by-side gate and would pass with `JOBS=1`.
