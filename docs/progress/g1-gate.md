# Gate piece 1: the server's tests side by side, progress

Spec: `docs/specs/g1-server-tests-side-by-side.md`. Branch: `g1-server-tests-side-by-side`, cut from `main` at `e2a9519`, which is "the base" below. Built in one run by one agent, in its own worktree, `homeagent-g1`, with the Compose project `homeagent-g1`, and with a second worktree, `homeagent-g1-b`, for the paired gates of G1-14 alone. No other checkout was read, neither `.env` was changed or printed, and no model was called: `ANTHROPIC_API_KEY` was exported empty in the shell of every command. Choices the spec left open are in `docs/decision-logs/0051-g1-choices.md`.

The code of the piece as it was reported is in five commits, `ff54388` to `313d784`, and every run of "Every run of the suite" ran that code. After the report came one more commit of code, `88f4de8`, with the fifth test and the collection line, and the merge of `main`, `eef341d`; the runs made on them are under "After the report". Every other commit changes this file and the decision log alone.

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
- 2026-11-28: The pair of gates of G1-14, both exit 0, and `make check-prod`, exit 0 in 212 seconds.
- 2026-11-28: With only G1-13 left, `docker ps` was read every ten minutes for two hours, from 18:05 to 20:06. Every look named gates of other projects. G1-13 was not run, as the brief has it for that case, and the build reported.
- 2026-11-28: After the report, by the founder's session's decisions: the fifth test with its hook in `server/conftest.py` and `--strict-markers` on the collection line (`88f4de8`); the merge of `main` at `42b9c42` (`eef341d`), with no conflict; the search for the one-second check again, which found nothing of the two pieces to mark; forty deliberate breaks on the joined tree, all caught; the misspelt marker again, which now fails in 23 seconds; the gate from a clean state on the joined branch; and `make check-prod` on the same commit. See "After the report". Both projects were taken down.

## What is left open

Seventeen of the eighteen criteria are shown, G1-18 among them, which the founder's session added after the build's report. **G1-13 was not run**, and by the founder's decision it is not this build's to wait for: the founder's session runs `var/g1-build/g13.sh` or its equal when the laptop is quiet, and records the time then. So the bar of 606 seconds is neither shown nor missed. Under one and the same load, 4 workers took 825 to 903 seconds where one after another took 2,621.

What the report put to the founder, and what was decided: see "After the report". Two things stay with the founder:

- **Memory, when several gates run at once.** One gate at 4 workers read up to 2,527 MiB before the join, 32 percent of what Docker is given, where one after another read 1,434. The gate on the joined branch, with the project's stack up beside it, read 2,885 MiB, 36 percent. Two gates at 4 workers read 3,576 MiB together, and Docker ran up to 5,317 MiB of its 7,934 then. When every project's gate runs 4 workers, three at once come to about what Docker is given, by readings that are not peaks. A worker the kernel kills fails its gate and does not pass it. The default stays 4; `JOBS=2` is there for a gate that runs beside others.
- **The rows for `CLAUDE.md`** are proposed below, whole, against the file as it is on `main`, and are a condition of the merge.

## After the report: two additions, and the join with `main`

The founder's session read the build's report and decided five things; its message is the amendment of the spec until the spec's file is amended on `main` at the merge.

1. The default stays 4.
2. G1-13 stays open and is the founder's session's to run when the laptop is quiet, with `var/g1-build/g13.sh` or its equal. The piece is not held for it.
3. A fifth test is added, with a criterion of its own, **G1-18**: no test file holds both a test that pytest-django orders among the rolled-back tests and a test that commits.
4. `--strict-markers` goes on the collection line of `scripts/test_server.sh`, and nothing else new.
5. The line about a session, for the drop of `homeagent_test` itself, is left as it is.

Everything in this section was done after that, and the sections after it are the record of the piece before it, where N was 2,034. On the joined tree N is 2,085.

### G1-18, the fifth test: shown

`test_no_test_file_holds_both_a_rolled_back_test_and_one_that_commits`, in `server/homeagent/tests/test_gate.py`, with its card. It reads the collection: a second hook in `server/conftest.py`, `pytest_collection_modifyitems`, keeps every test this process collected before `-m` or `-k` takes any out, so the test sees the tests marked `serial` in the side-by-side phase too, which runs none of them, and gives one answer however the tests are run.

**How the two kinds are told apart.** As pytest-django orders the tests, from what the collection knows of each:

- **Rolled back:** a test that carries the mark `django_db` or has `db` among its fixtures, and whose transaction is not real. pytest-django runs these first. This is its own rule, read from the mark and from `fixturenames`, and written out again in the test.
- **Commits:** a test whose transaction is real (`transaction=True` or `reset_sequences=True` on the mark, or the fixtures `transactional_db` or `live_server`), of which the suite has none; or a test pytest-django orders after the rolled-back ones that asks for `django_db_blocker`, as an argument, with `usefixtures`, or through a fixture it asks for. Such a test can open the database outside any transaction that is rolled back for it.
- **Neither:** every other test. pytest-django shuts the database to it.

One thing had to be worked around. `fixturenames` holds `django_db_blocker` for every test, since a fixture of pytest-django's own that every test is given unasked, `_django_setup_unittest`, takes it (`pytest_django/plugin.py`, read in the image). So the fixtures a test asks for itself are read from the test function's arguments and its `usefixtures` marks, and followed through pytest's fixture manager, which pytest 9.2.0 keeps under a private name (`session._fixturemanager`). The card says so. A first version, which looked in `fixturenames`, failed on its first run for that reason, with the gate's own file named as holding both kinds.

A test that asks for the blocker is taken to commit, whatever it does with it. One test of the suite asks for it only to shut the database, `world/tests/test_reports.py::test_build_report_golden_set_checks_the_pinned_file`; its file holds no rolled-back test, so it is counted with the files that commit and nothing follows from it.

**What the test finds**, printed by a script run in the `tools` service from one collection:

| | Before the join | On the joined tree |
|---|---|---|
| Tests collected | 2,035 | 2,085 |
| Rolled back | 1,235 | 1,276 |
| Commit | 35 | 35 |
| Neither | 765 | 774 |
| Test files | 157 | 161 |
| Files with a rolled-back test | 114 | 116 |
| Files with a test that commits | 16 | 16 |
| Files with both | none | none |

The 16 files are the 15 the report named and `world/tests/test_reports.py`.

**The deliberate breaks**, each restored, each tried with `uv run pytest -q -k test_no_test_file_holds_both`, which collects the whole suite and runs the one test:

| # | Break | What the fifth test said |
|---|---|---|
| 37 | A rolled-back test put into a file that commits: `def test_break_is_rolled_back(db)` at the end of `tenancy/tests/test_real_commit.py` | `1 failed`: `Left contains one more item: 'tenancy/tests/test_real_commit.py'` |
| 38 | A test that commits put into a file of rolled-back tests: one that takes `django_db_blocker` and unblocks, at the end of `tenancy/tests/test_associations.py` | `1 failed`: `Left contains one more item: 'tenancy/tests/test_associations.py'` |
| 39 | The same, with the blocker asked for through a fixture of the file's own | `1 failed`, the same line |
| 40 | The hook that keeps the collection taken out of `server/conftest.py` | `KeyError`: the test cannot pass without the collection |

### The collection line: shown

`scripts/test_server.sh` now collects with `uv run pytest --collect-only -q --strict-markers`. The third test of `test_gate.py` holds the three lines as they now stand, and break 36, the option taken off that line again, fails it.

**The misspelt marker again**, `@pytest.mark.serail` in `packets/tests/test_real_commit.py`, on the joined tree: `make test` exit 2 in 23 seconds, of which `scripts/test_server.sh` took 5. The collection printed `ERROR collecting packets/tests/test_real_commit.py`, `'serail' not found in `markers` configuration option`, `Interrupted: 1 error during collection` and `2084 tests collected, 1 error in 3.79s`, and the script ended there with pytest's exit. Before the change the same break took 841 seconds, 825 of them in the script.

### All forty breaks, on the joined tree

The thirty-five breaks of "The deliberate breaks" below were made again on the joined tree, with break 36 and the four of G1-18: forty, each restored, **all caught**. As before, the script's first pass wrote "not caught" for three that were caught, breaks 37 to 39: the check had exited 1 with the file named, and the words the script looked for were a list that pytest prints shortened. They were given the line pytest does print and run again. The first pass is kept in `var/g1-build/breaks-joined-first-pass.tsv`.

### The join

`git merge --no-ff main` in the first worktree, with `main` at `42b9c42`: merge commit `eef341d`, **with no conflict**. `main` had gained 38 commits since the base, 57 files, among them the lender agent's second piece and the round of repairs. Neither touched a file this piece changes.

**The search again, on the joined tree.** `grep -rlw` for `STILL_BLOCKED_AFTER` and the six helper names names the same thirteen test files, `ledger/tests/closing.py`, and `homeagent/tests/test_gate.py`, which names them to look for them. Of the thirteen test files the two pieces added or changed, none starts a thread, joins one, waits, sleeps or asks for `django_db_blocker`; the three that a search for `.join(` named join strings. **So nothing of the two pieces was marked**, and `uv run pytest --collect-only -q -m serial` lists the same 28 tests, `28/2085 tests collected (2057 deselected)`. The fourth test passes on the joined tree, and so does the fifth: no file of the two pieces mixes the two kinds.

ruff printed `All checks passed!` and `438 files already formatted`, and mypy `Success: no issues found in 438 source files`.

### The gate on the joined branch

From a clean state, on `eef341d`, the merge commit, with a clean working tree before the first step and after the gate, in this order:

| Step | Result |
|---|---|
| `make down` | exit 0, in 1 second |
| `git clean -Xdf -- server web` | exit 0 |
| `docker compose --profile tools build --no-cache` | exit 0, in 77 seconds |
| `make up` | exit 0, in 25 seconds |
| `make check` | **exit 0, in 1,369 seconds**, which is 22 minutes 49 seconds, started 20:27:07 |

What it ran and counted:

- `make types` wrote the two generated files, and neither differed from its committed copy.
- ruff: `All checks passed!`, `438 files already formatted`. mypy: `Success: no issues found in 438 source files`.
- The copies: five lines of `57 tables, 0 with autovacuum on, 46 with forced row-level security, 47 policies, 61 triggers, 166 table grants to homeagent_app`, and `the copies and the check took 0 seconds`.
- The server's tests: `4 workers [2057 items]`, `2057 passed in 876.41s (0:14:36)`; then `28 passed, 2057 deselected in 45.85s`; then **`server tests: 2085 collected, 2057 passed side by side, 28 passed one after another`**; and `test_server: 936 seconds`. So the server's time was 936 seconds. 2,085 is `main`'s 2,080 and this piece's five.
- **No test of the two pieces failed side by side, and none of this piece's.** So there is no finding from them, nothing was made safe and nothing was marked.
- Biome: `Checked 96 files in 118ms. No fixes applied.` Vitest: 393 passed in 28 files.
- The six scripts: all 12 checks hold after each load; all 55 and all 37 for January and February 2025 and, in the last pass, all 55 and all 36; the pinned files; 268 documents and 3,083 sections as written, both times; one questionnaire drafted and one left for a person; one drafted report with its proposal pending.
- Playwright: `33 passed (38.6s)`, and 27 photographs in `var/look/`.

These are `main`'s counts, as the founder's session gave them: 2,080 server tests, 393 screen tests in 28 files, 33 browser tests and 27 photographs.

**Memory**, sampled as in G1-2: 137 samples, and a highest sum of 2,885 MiB, 36 percent of what Docker is given. The `tools` container read 2,437 of it and the database 238; the rest is the `server` and `web` containers, which `make up` had started and which the runs of `make test` before the join did not have. Everything Docker ran read 4,658 MiB at that moment, its highest in the run.

**What else ran on the laptop.** `docker ps` before named a `tools` container of each of `homeagent-t1`, `homeagent-u1` and `homeagent-u2`, each running its own tests, and after it one of `homeagent-u2` and a `server` run of `homeagent-u1`. So this is again no time on a quiet laptop, and it is not G1-13.

**This run is the sixth of G1-12**: a side-by-side run of the whole suite with no temporary change in it, exit 0, with the count's line. Its N, P1 and P2 are 2,085, 2,057 and 28 where the five before the join had 2,034, 2,006 and 28: the 51 more are `main`'s 50 new tests and the fifth test, all in the first phase.

**The gate started with none of the three folders of claim 7 for the tests.** Before `make check`, `server/` held 31 `__pycache__` folders, all of product code that `make up` had run, none in a `tests` folder and none for `conftest.py`, and neither `.pytest_cache` nor `.hypothesis`. After it there were 48, and both.

### `make check-prod` on the joined branch

On `eef341d`, the same commit, with a clean tree, under `homeagent-g1-prod`: **exit 0, in 240 seconds**, started 20:50:12. The image check passed, which holds that the image has no pytest, no `tests` folder and no `conftest.py`. The three loads ended `load_demo: all 55 steps ran; the company gained 25120 audit entries`, then `28`, then `0`. `verify_ledger` held all 55 checks and `verify_statements` all 36 for January and February 2025 of `assoc-001` and December 2025 of `assoc-002`; `assoc-002 2025: all 6 checks hold`; `268 documents and 3083 sections are in the database as written`; the database held what the script asks, `'pending proposals': 4` among it; the probe's lines each said `probe: ok`; and the browser test ended `1 passed`. Afterwards no container and no volume of `homeagent-g1-prod` was left, and the development project's containers were the same as before.

## The default: what Docker is given, the memory, and the two runs (G1-2)

`docker info --format '{{.NCPU}} {{.MemTotal}}'` printed `12 8319172608`: 12 processors and 8,319,172,608 bytes, which is 7,934 MiB, or 7.75 GiB. Half of it is 3,967 MiB. No setting of Docker was changed.

Memory was read with `docker stats --no-stream` every 10 seconds for the whole of a run and summed over the running containers of the Compose project `homeagent-g1`, found by the label Compose gives them: the database, the run's `tools` container, and in the last minute of `make test` the `web` container. The highest sum is a reading and not a peak: a higher moment between two samples is not seen.

| Run | The server's time | The count's line | Memory |
|---|---|---|---|
| `make test JOBS=4`, started 14:44:21, exit 0 in 890 seconds | 862 seconds: the copies 1, `scripts/test_server.sh` 861. pytest: `2006 passed in 807.93s (0:13:27)`, then `28 passed, 2006 deselected in 44.90s` | `server tests: 2034 collected, 2006 passed side by side, 28 passed one after another` | 89 samples. Highest sum 2,284 MiB, while the server's tests ran: the `tools` container 2,042 and the database 242. That is 29 percent of what Docker is given |
| `make test JOBS=2`, started 14:59:38, exit 0 in 1,440 seconds | 1,414 seconds: the copies 1, `scripts/test_server.sh` 1,413. pytest: `2006 passed in 1360.51s (0:22:40)`, then `28 passed, 2006 deselected in 45.19s` | the same line | 144 samples. Highest sum 1,666 MiB, while the `web` container ran the screens' tests. While the server's tests ran, 140 samples, the highest was 1,443 MiB: `tools` 1,229 and the database 214 |

Both runs were made while two other projects, `homeagent-c1` and `homeagent-m4-6-2`, each ran its own server tests on the laptop, in a `tools` container that `docker ps` named before and after. So neither time is a time on a quiet laptop: see "The time".

**The stop was not reached.** The run at 4 read 2,284 MiB, under half of what Docker is given, and no process was killed for memory. Over the six runs of this project alone at 4 workers that ran the first phase to its end, the highest reading was 2,527 MiB, 32 percent, in the run with the misspelt marker. Two gates at once read 3,576 MiB together, 45 percent: G1-14. So the default stays 4, as the spec has it.

## Every run of the suite

Every run of the whole suite the build made before its report, in the order made, with none left out. All ran the code of `313d784`. The two runs made after the report, on the joined tree, are under "After the report": `make test` with a misspelt marker, exit 2 in 23 seconds, and the gate from a clean state, exit 0 in 1,369 seconds. "Server" is the server's time: the seconds `scripts/test_db.sh` printed for the copies and the check, and the seconds `scripts/test_server.sh` printed. "Memory" is the highest sum of the samples, in MiB, with their number. The count's line, where one was printed, was `server tests: 2034 collected, 2006 passed side by side, 28 passed one after another` unless the row says otherwise.

Runs with no temporary change in them:

| # | Command | Started | Exit | Wall | Workers | pytest's own lines | Count | Server | Memory |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `make test JOBS=4` | 14:44:21 | 0 | 890 s | 4 | `2006 passed in 807.93s`; `28 passed, 2006 deselected in 44.90s` | the line | 1 + 861 | 2,284 (89) |
| 2 | `make test JOBS=2` | 14:59:38 | 0 | 1,440 s | 2 | `2006 passed in 1360.51s`; `28 passed, 2006 deselected in 45.19s` | the line | 1 + 1,413 | 1,666 (144); 1,443 while the server's tests ran |
| 9 | `make test`, interrupted on purpose (G1-11) | 16:25:56 | 130 | 44 s | 4 | `4 workers [2006 items]`, then the signal | none | not printed | not sampled |
| 10 | `make test`, the next one | 16:27:07 | 0 | 925 s | 4 | `2006 passed in 849.18s`; `28 passed, 2006 deselected in 44.30s` | the line | 1 + 902 | 2,392 (93) |
| 11 | `make test JOBS=1` | 16:42:46 | 0 | 2,650 s | none | `2034 passed in 2621.43s (0:43:41)` | none, by design | 0 for the check; pytest 2,621 | 1,434 (265) |
| 12 | `make check`, in `homeagent-g1`, one of the pair (G1-14) | 17:27:58 | 0 | 1,544 s | 4 | `2006 passed in 1092.19s`; `28 passed, 2006 deselected in 49.04s` | the line | 0 + 1,151 | 3,576 (157), both projects together |
| 13 | `make check`, in `homeagent-g1-b`, the other of the pair | 17:27:58 | 0 | 1,576 s | 4 | `2006 passed in 1088.87s`; `28 passed, 2006 deselected in 49.16s` | the line | 1 + 1,158 | in row 12's sum |

Runs with a temporary change, each restored after it:

| # | Command and change | Started | Exit | Wall | pytest's own lines | Count | Server | Memory |
|---|---|---|---|---|---|---|---|---|
| 3 | `make test`, G1-9 (c): a test ends its worker | 15:25:43 | 2 | 34 s | `1 failed, 24 passed in 12.54s` | not reached | 0 + 18 | 984 (4) |
| 4 | `make test`, G1-9 (d): a worker ends when its collection is done | 15:26:28 | 2 | 69 s | `no tests ran in 4.13s`; `28 passed, 2006 deselected in 44.50s` | `server tests: REFUSED: 2034 tests were collected, and 0 passed side by side and 28 one after another` | 0 + 55 | 901 (7) |
| 5 | `make test`, G1-10: a marker misspelt | 15:27:51 | 2 | 841 s | `1 failed, 2005 passed, 4 errors in 819.97s` | not reached | 0 + 825 | 2,527 (84) |
| 6 | `make check`, G1-9 (a): the first test of each worker fails | 15:42:08 | 2 | 875 s | `4 failed, 2002 passed in 845.24s` | not reached | 0 + 852 | 2,494 (88) |
| 7 | `make test`, G1-9 (b): one marked test fails | 15:56:53 | 2 | 852 s | `2006 passed in 782.58s`; `1 failed, 27 passed, 2006 deselected in 42.63s` | not reached | 0 + 833 | 2,093 (86) |
| 8 | `make test`, G1-10: every marker out | 16:11:14 | 0 | 871 s | `2034 passed in 832.67s`; `2034 deselected in 2.00s`, exit 5 | `server tests: 2034 collected, 2034 passed side by side, 0 passed one after another` | 0 + 842 | 2,291 (88) |

In every run that reached them, ruff printed `All checks passed!` and `433 files already formatted`, mypy `Success: no issues found in 433 source files`, and in the screens' part of `make test` 371 Vitest tests passed in 28 files.

**What else was running on the laptop.** `docker ps` was read before and after every run. For runs 1 to 11 it named, each time, a `tools` container of `homeagent-c1` and one of `homeagent-m4-6-2`, each running its own project's server tests one after another; during runs 6 and 7 also the browser tests of `homeagent-c1`; and during a part of run 11 a `tools` container of `homeagent-m4-5-1`. The stack of `homeagent` itself was up throughout, at rest. So no time above is a time on a quiet laptop. During the pair, runs 12 and 13, the same two ran their server tests, and `homeagent-m4-5-1` started its own before the end.


## The time

The bar is the server's time in the gate of G1-13: 606 seconds or less, at a moment with no other gate running. **That gate was not run, so the bar is neither shown nor missed.** The founder's session runs it when the laptop is quiet.

Every run that was made shared the laptop with two to four other projects running their own tests. Under that load:

| How the server's tests ran | The server's time |
|---|---|
| One after another, `JOBS=1` | 2,621 seconds in pytest. The record on a quieter laptop is 1,817 to 1,969 |
| 2 workers | 1,414 seconds |
| 4 workers, six runs | 825 to 903 seconds |
| 4 workers, two gates at once | 1,151 and 1,159 seconds |
| 4 workers, on the joined tree, with 51 more tests | 936 seconds |

So under one and the same load, 4 workers took a third of the time one after another took, and 2 workers a little over half. A third of the lowest time of the record is the bar itself. Whether 4 workers reach it on a quiet laptop is what G1-13 measures; the runs above do not show it, and the build does not guess it.

What the records of run 10 say about the floor, under that load. The tests of the first phase took 3,100 seconds between them, in 146 files, and the phase 849 seconds in 4 workers; the 28 marked tests took 42 seconds between them, and their phase 44. The ten files that took longest:

| File | Tests | Seconds, summed |
|---|---|---|
| `world/tests/test_replay.py` | 31 | 280 |
| `world/tests/test_replay_statements.py` | 21 | 193 |
| `agents/tests/test_report_demo.py` | 3 | 186 |
| `world/tests/test_replay_bank.py` | 13 | 137 |
| `ledger/tests/test_documents.py` | 51 | 123 |
| `agents/tests/test_lender_demo.py` | 2 | 113 |
| `ledger/tests/test_checks.py` | 35 | 93 |
| `world/tests/test_prove_years.py` | 22 | 80 |
| `ledger/tests/test_vendor_payments.py` | 17 | 67 |
| `packets/tests/test_commands.py` | 33 | 67 |

A file is the unit, so `world/tests/test_replay.py` alone holds one worker for 280 of those seconds. The slowest single tests of run 1 were `agents/tests/test_report_demo.py::test_the_demo_gains_the_two_drafts_and_leaves_them_to_its_visitors` at 92 seconds and `agents/tests/test_lender_demo.py::test_the_demo_gains_the_questionnaires_and_leaves_them_to_its_visitors` at 91. The 25 slowest are read from the two records with `var/g1-build/slowest.sh`; the spec asks for that list where the bar is missed, and it was not measured.

## The criteria, G1-1 to G1-18

Each with the command and what it printed. "The base" is `e2a9519`. N is 2,034: the base's 2,030 tests and the four of `test_gate.py`.

**G1-1, the dependency: shown.**

- `git diff e2a9519 -- server/pyproject.toml` adds `"pytest-xdist",` to the `dev` group, with no bound, and the three lines of `markers`, and nothing else.
- `git diff --numstat e2a9519 -- server/uv.lock` prints `24 0`: the two packages `execnet` 2.1.2 and `pytest-xdist` 3.8.0, and `{ name = "pytest-xdist" }` in the two lists of the project's own entry. No line is removed and no other package changes.
- The `upload-time` of the two files of `pytest-xdist` is `2025-07-01T13:30:59.346Z` and `2025-07-01T13:30:56.632Z`, and of `execnet` `2025-11-12T09:56:37.75Z` and `2025-11-12T09:56:36.333Z`: all before 2026-11-14.
- In the rebuilt `tools` image, `uv run python -c "import xdist; print(xdist.__version__)"` printed `3.8.0`, `uv run pytest --help` lists `--no-loadscope-reorder` beside `--loadscope-reorder`, and `uv run pytest --version` printed `pytest 9.2.0`.

**G1-2, the default: shown.** See "The default" above: what Docker is given, and the two runs. The run at 4 read under half of it and no process was killed, so the stop was not reached and the default is 4, as the spec has it.

**G1-3, `JOBS=1` is today's run: shown.**

- `make -n test` on the base and `make -n test JOBS=1` on the branch, compared with `diff`, differ in one line, the argument: `docker compose run --rm tools /repo/scripts/test_db.sh` against `… /repo/scripts/test_db.sh "1"`. The server's line is the same, character for character.
- `make test JOBS=1`: started 16:42:46 on `85063d2`, whose code is that of `313d784`: exit 0 in 2,650 seconds. The line make ran for the server ended `&& uv run mypy . && uv run pytest`, and pytest's last line was `2034 passed in 2621.43s (0:43:41)`: N, with none failed and none skipped. After it `pg_database` held `homeagent_test`, owned by `homeagent_owner`, and no database named `homeagent_test_gw…`. No record was written and no count made; `var/test-server/` still held the three files of the run before it.
- The collection of the branch, compared with the base's by `diff`: the base's 2,030 ids in the base's order, and between them only the four ids of `homeagent/tests/test_gate.py`, one at line 417 and three at lines 1,461 to 1,463. No test file was changed under rule 2, so there is no other difference to list.

**G1-4, the copies: shown.**

- After `make test` with the default (the run after the interrupt), `pg_database` held `homeagent_test`, `homeagent_test_gw0`, `gw1`, `gw2` and `gw3`, each owned by `homeagent_owner`, and the script had printed for all five `57 tables, 0 with autovacuum on, 46 with forced row-level security, 47 policies, 61 triggers, 166 table grants to homeagent_app`.
- `docker compose run --rm tools /repo/scripts/test_db.sh 6`: exit 0, seven lines of figures, and the cluster held the template and `gw0` to `gw5`. Then `… test_db.sh 2`: exit 0, seven `DROP DATABASE`, and the cluster held the template, `gw0` and `gw1` only.
- `… test_db.sh` with `0`, `9`, `x`, `01` and an empty argument: exit 2 each time, with `test_db: the number of workers must be one of 1 to 8, not '…'; nothing was changed`, and the three databases kept their oids. `make test JOBS=` and `make test JOBS=01`: exit 2, the same line, the same oids.

**G1-5, a worker reads its own database: shown.**

- `test_a_process_reads_the_database_it_must` passes outside a worker, on `homeagent_test`, and in a worker, where `-v` names it: `[gw0] [ 25%] PASSED homeagent/tests/test_gate.py::test_a_process_reads_the_database_it_must`. It passed in every whole run.
- Three samples of `pg_stat_activity`, a minute apart, in the side-by-side phase of the first whole run, at 14:44:46, 14:45:46 and 14:46:46: one session of `homeagent_app` in each of `homeagent_test_gw0`, `gw1`, `gw2` and `gw3` every time, one of `homeagent_owner` in `gw3` the third time, and none in `homeagent_test`.

**G1-6, the count: shown.** `test_the_count_holds_what_passed_to_what_was_collected` passes the two runs the criterion names and refuses each of its nine cases, and more: see the test. By command, every whole side-by-side run printed the count's line with N of 2,034: see "Every run of the suite". `make test JOBS=1` passed 2,034 too.

**G1-7, the gate's lines: shown.** Since the report the collection line also holds `--strict-markers`, and the test holds it so: see "After the report". `test_the_lines_that_run_pytest_hold_their_options_and_no_other` reads the three files. By command: `grep -c -E '^name = "(pytest-rerunfailures|pytest-retry|flaky|pytest-randomly|pytest-random-order|pytest-order)"' server/uv.lock` printed `0`. `git diff e2a9519 -- server` adds no line that holds `pytest.skip`, `mark.skip`, `skipif`, `xfail` or `importorskip`. It does add six lines that hold the word "skip": they are in the count and its test, and name the element the count refuses.

**G1-8, the marker: shown.** `test_a_marker_has_its_reason_and_the_one_second_check_has_the_marker` reads every Python file under `server/`. By command, `uv run pytest --collect-only -q -m serial` printed the 28 tests of the table and no other, and `28/2034 tests collected (2006 deselected)`.

**G1-9, a failure fails the gate: shown, all four.** Each with a hook added to `server/conftest.py` for the one run and taken out after it; the tree was clean before and after each.

- (a) The first test each worker runs fails in its call. `make check`: exit 2, `4 failed, 2002 passed in 845.24s`. The four messages read `G1-9 (a): the first test of gw0 fails on purpose`, and the same for `gw1`, `gw2` and `gw3`, each once. The log ends `make[1]: *** [test] Error 1`, `make: *** [check] Error 2`, and holds no line of `scripts/check_full_world.sh`.
- (b) One marked test, `packets/tests/test_real_commit.py::test_concurrent_packets`, fails. `make test`: exit 2. The first phase: `2006 passed in 782.58s`. The second: `1 failed, 27 passed, 2006 deselected in 42.63s`. The count was not reached.
- (c) A test, `accounts/tests/test_signin.py::test_login_me_logout`, ends its worker's process with `os._exit(1)`. `make test`: exit 2, in 34 seconds. `worker 'gw1' crashed while running 'accounts/tests/test_signin.py::test_login_me_logout'`, `xdist: worker gw1 crashed and worker restarting disabled`, `1 failed, 24 passed in 12.54s`. No worker was started in its place: the log holds no "replacing crashed worker".
- (d) The worker `gw1` is ended when its collection is done, before it reports it, so before any test is handed out. `make test`: exit 2, in 69 seconds. **The count stopped it, and not pytest's own exit.** The first phase printed `worker gw1 crashed and worker restarting disabled` and `no tests ran in 4.13s`, and pytest exited 0, so the script went on; the second phase ran, `28 passed, 2006 deselected in 44.50s`; and the count printed `server tests: REFUSED: 2034 tests were collected, and 0 passed side by side and 28 one after another`. Whether pytest exits 0 here depends on whether another worker had reported its collection by then; one had.

**G1-10, the second phase: shown, with two differences in what is printed.**

- In every whole run the second phase ran 28: `28 passed, 2006 deselected`. The first phase does not print "28 deselected": under xdist the workers deselect, and the process that prints knows only what they collected. Its line is `4 workers [2006 items]`, which is N less 28, and then `2006 passed`.
- With every marker taken out and the part of the fourth test that asks for them switched off, both for the one run: `make test` exit 0. `4 workers [2034 items]`, `2034 passed in 832.67s`; the second phase `2034 deselected in 2.00s`, exit 5; the script printed `no test is marked serial`; and the count `server tests: 2034 collected, 2034 passed side by side, 0 passed one after another`. The 28 thread tests passed beside the others in that run.
- A marker misspelt `@pytest.mark.serail` in `packets/tests/test_real_commit.py`: (this is the run made before the collection line gained `--strict-markers`; with it the same break ends in 23 seconds, at the collection: see "After the report") `make test` exit 2. The first phase ended with an error for each worker, `ERROR collecting packets/tests/test_real_commit.py`, `'serail' not found in `markers` configuration option`, and with the fourth test of `test_gate.py` failed: `1 failed, 2005 passed, 4 errors in 819.97s`. The second phase and the count were not reached. It did not stop at once, as the criterion's words suggest: under xdist an error in a worker's collection does not interrupt the run, so the other tests ran first. The collection of step 2 passed, since it has no `--strict-markers`.

**G1-11, an interrupted run: shown.**

- `make test` was started in a process group of its own and, 20 seconds after pytest printed `4 workers [2006 items]`, sent `SIGINT` with `kill -INT -- -<group>`, as a terminal sends Ctrl-C, but with no terminal. `make` exited 130 at once, with `make: *** [test] Error 130`.
- `docker compose ps -a` then showed the run's container still up, `homeagent-g1-tools-run-3808625fb0a3  running`, with one session of `homeagent_app` in each of the four copies: the signal reached make and the Compose client, and not the tests in the container.
- With it up, `scripts/test_db.sh 4` exited 1 with Postgres's message and the script's line, for `homeagent_test_gw0`. The container was stopped with `docker stop homeagent-g1-tools-run-3808625fb0a3`, exit 0 in 3 seconds, and was gone from `docker compose ps -a`.
- The next `make test`: exit 0 in 925 seconds, with the count's line, and the cluster then held the template and `gw0` to `gw3`.
- Without a run of the suite: with `SELECT pg_sleep(45)` held open by hand as `homeagent_owner` in `homeagent_test_gw1`, `scripts/test_db.sh 4` exited 1 and printed `ERROR:  database "homeagent_test_gw1" is being accessed by other users`, `DETAIL:  There is 1 other session using the database.` and `test_db: a session is still in that database. Stop the tools container an earlier run left (`docker compose ps -a` names it, `docker stop <its name>` ends it), and run again. This script ends no session itself.` With the session closed it exited 0 and made the four copies.

**G1-12, every run agrees: shown, with six runs.** Runs 1, 2, 10, 12 and 13 of "Every run of the suite" are the side-by-side runs of the whole suite with no temporary change in them, before the join: the two of G1-2, the run after the interrupt, and the two of G1-14. Each ended with exit 0 and `server tests: 2034 collected, 2006 passed side by side, 28 passed one after another`. The sixth is the gate on the joined branch, under "After the report": exit 0, and `server tests: 2085 collected, 2057 passed side by side, 28 passed one after another`, the numbers of the joined tree. No such run failed, so none is left out. The gate of G1-13, which the spec names as one of the six, was not run.


**G1-13, the time: not run, and by the founder's decision not this build's to wait for.** It needs a moment with no other gate running on the laptop, and none came. Everything else was done first. Then `docker ps` was read every ten minutes for two hours, thirteen times from 18:05:21 to 20:06:02, each time twice, fifteen seconds apart. A project counted as running a gate when `docker ps` named a container of it that `docker compose run` had made (`tools`, `server` or `web`), a browser-test container, or one of a `-prod` project. Every look named between two and four such projects, of seven in all: `homeagent-c1`, `homeagent-m4-6-2`, `homeagent-m4-5-1`, `homeagent` itself with its `-prod` project, `homeagent-t1`, `homeagent-u1` and `homeagent-u2`. The looks are kept in `var/g1-build/quiet.log`, which is not tracked. So the bar of 606 seconds is neither shown nor missed: see "The time" for what the runs under load do show. The founder's session runs this gate when the laptop is quiet and records the time then. The script that runs it from a clean state, in the order of `docs/progress/m4-agent-4.md`, is `var/g1-build/g13.sh`, not tracked; its steps are `make down`, `git clean -Xdf -- server web`, `docker compose --profile tools build --no-cache`, `make up` and `make check`. The gate on the joined branch was run by those steps, under load: 936 seconds for the server's tests.


**G1-14, a pair of gates: shown.** `make check` with the default in both worktrees, both at `b0b1b42`, both started at 17:27:58 by one script. Both exit 0.

| Worktree and project | Wall | pytest's own lines | The count's line | The server's time |
|---|---|---|---|---|
| `homeagent-g1` | 1,544 s | `2006 passed in 1092.19s (0:18:12)`; `28 passed, 2006 deselected in 49.04s` | `server tests: 2034 collected, 2006 passed side by side, 28 passed one after another` | 1,151 s: the copies 0, `scripts/test_server.sh` 1,151 |
| `homeagent-g1-b` | 1,576 s | `2006 passed in 1088.87s (0:18:08)`; `28 passed, 2006 deselected in 49.16s` | the same line | 1,159 s: the copies 1, `scripts/test_server.sh` 1,158 |

The memory of both projects together, sampled as in G1-2: 157 samples, and a highest sum of 3,576 MiB, the two `tools` containers 3,104 and the two databases 473. That is 45 percent of what Docker is given. All the containers Docker ran read 5,028 MiB at that moment and 5,317 MiB at their highest in the run, which is 67 percent: two other projects ran their own server tests for the whole of it, and a third started before its end. Each of the two gates then counted 371 Vitest tests in 28 files, the checks of the six scripts, and `29 passed` in Playwright. In the second worktree the build ran `git checkout --detach b0b1b42`, `make check` and `make down`, exit 0, and nothing else; its first gate there also installed the screens' packages, which is in its wall time and not in its server's time.

**G1-15, the production image: shown.** `make check-prod` on `b0b1b42`, whose code is that of `313d784`, with a clean tree: exit 0 in 212 seconds, started 18:01:07, under `homeagent-g1-prod`. The image check passed, which holds that the image has no pytest, no `tests` folder and no `conftest.py`. The three loads ended `load_demo: all 55 steps ran; the company gained 25120 audit entries`, then `28`, then `0`. `verify_ledger` held all 55 checks and `verify_statements` all 36 for January and February 2025 of `assoc-001` and December 2025 of `assoc-002`; `assoc-002 2025: all 6 checks hold`; `268 documents and 3083 sections are in the database as written`; the database held what the script asks; the probe's five lines each said `probe: ok`; and the browser test ended `1 passed`. These are the lines `docs/progress/m4-agent-4.md` records for `main`. Afterwards no container and no volume of `homeagent-g1-prod` was left, and the development project's containers were the same as before. A first run of it, at 17:54, ran to its last line too, and its exit was lost to a slip in the builder's shell, so it is not counted and the run was made again.

**G1-16, the rows: shown.** See "The rows proposed for `CLAUDE.md`", which gives both rows whole, against `main` as it is at `42b9c42`.

**G1-17, the scope: shown.** `git diff --stat e2a9519` names 23 paths, all of the spec's table: the `Makefile`; `scripts/test_db.sh` and `scripts/test_server.sh`; `server/conftest.py`, `server/pyproject.toml` and `server/uv.lock`; `server/homeagent/tests/gate_count.py` and `test_gate.py`; the thirteen test files; and this file and decision log `0051`. In the thirteen files the diff adds 45 lines and removes none: the marker and its comment for each of the twenty functions, and `import pytest` in the five files that lacked it. In the `Makefile` only the target `test` and the comment above it changed, and in `server/conftest.py` the docstring, two imports, the name of the test database, the function that says which database a process must use, the hook and the guard; nothing of `build_company` or `two_companies`. Since the report: on the joined branch `git diff --stat main` names the same 23 paths; `server/conftest.py` gained a second hook, which keeps the collection for the fifth test, and `scripts/test_server.sh` and `test_gate.py` changed as "After the report" says.

**G1-18, one kind of test in a file: shown.** Added by the founder's session after the report. See "After the report".

## The seven claims the spec had the build verify

None proved false. The sixth holds as it is worded, and the way it was shown turned up the difference recorded under "Where the code differs from the spec's Current State". The seventh is shown by one gate and not by the gate the spec names for it, which was not run.

| # | Claim | How it came out |
|---|---|---|
| 1 | `PYTEST_XDIST_WORKER` is set before the hook runs in a worker; changing `NAME` there moves every later connection, of every alias and every thread; pytest-django adds no suffix of its own | **Holds.** The first test of `test_gate.py`, run in a worker (`uv run pytest -n 2 … -v homeagent/tests/test_gate.py`, which printed `[gw0] … PASSED … test_a_process_reads_the_database_it_must`), read `homeagent_test_gw0` from `current_database()` on `default`, on `owner` and on both of a second thread's connections. The three samples of `pg_stat_activity` in the first whole run found sessions in `homeagent_test_gw0` to `gw3` and none in `homeagent_test` (G1-5). In the image, `xdist/remote.py` sets the variable at line 417 and makes pytest's configuration at line 420. Breaks 1 to 5 show that the test and the guard see each part of the pointing. |
| 2 | pytest exits 5 when `-m` leaves no test | **Holds.** By hand on two folders that hold no marked test, `uv run pytest --strict-markers -m serial --junitxml=… tenancy accounts` printed `70 deselected in 0.15s` and exited 5. In the run of G1-10 with every marker out, the second phase printed `2034 deselected in 2.00s`, the script `no test is marked serial`, and the count took the first record alone. |
| 3 | A worker that dies ends the run as the source reads: with a failed test when it had one in hand, and with no failure of pytest's own when it had none | **Holds, both ways.** G1-9 (c): `worker 'gw1' crashed while running 'accounts/tests/test_signin.py::test_login_me_logout'`, `1 failed, 24 passed`, `xdist: worker gw1 crashed and worker restarting disabled`, and pytest exited 1. G1-9 (d): `worker gw1 crashed and worker restarting disabled`, `no tests ran in 4.13s`, and pytest exited 0, so the script went on to the second phase, and the count refused the run. `dsession.py` in the image reads as the spec says. |
| 4 | `--junitxml` holds one test case for every test of every worker, with its time | **Holds** in every whole run: the count found 2,006 test cases in the first record and 28 in the second, or 2,034 and none, each once. A test case reads `<testcase classname="actions.tests.test_concurrency" name="test_concurrent_same_key" time="2.134" />`. |
| 5 | The locked pytest-xdist works with pytest 9.2.0 and pytest-django 4.14.0, and its `--help` lists `--no-loadscope-reorder` | **Holds.** pytest's header reads `plugins: xdist-3.8.0, anyio-4.16.0, hypothesis-6.170.17, django-4.14.0, Faker-40.63.0` under `pytest-9.2.0`, and `uv run pytest --help` lists the option (G1-1). |
| 6 | Under `--dist loadfile --no-loadscope-reorder` each worker runs its files in the order collected, and a file's tests in the order collected | **Holds as worded.** By hand: `uv run pytest -n 4 --dist loadfile --no-loadscope-reorder --max-worker-restart 0 --strict-markers -m "not serial" -v tenancy accounts`, 70 tests of 9 files, `70 passed`. A script held the `-v` lines to the collection of the same two folders: on each worker the files came in the order in which the collection first names them, each file whole and in one worker, and a file's tests in the order collected. `gw0` ran `tenancy/tests/test_associations.py`; `gw1` `test_context.py` and then `accounts/tests/test_signin.py`; `gw2` `test_fence.py`, `test_cursor.py`, `test_real_commit.py`, `test_rls_helpers.py` and `accounts/tests/test_settings.py`; `gw3` `accounts/tests/test_bootstrap.py`. "The order collected" is not file by file, though, and that is the difference recorded above. |
| 7 | Several workers may write `__pycache__`, `server/.pytest_cache` and `server/.hypothesis` at once without harm | **Shown by run 13, as far as the script lets it arise; the gate of G1-13 was not run.** The second worktree had run nothing before its gate, which started at 17:27:58, so that gate started with none of the three. The times of birth there, read with `stat`: the oldest `__pycache__` under `server/` 17:28:04, made by `make types`; `server/__pycache__` 17:28:55, `server/homeagent/tests/__pycache__` 17:29:02 and `server/.hypothesis` 17:29:07, all three made by the collection of step 2, whose output was begun at 17:28:53 and finished at 17:29:09; `.hypothesis/unicode_data` 17:45:07, in the first phase; and `server/.pytest_cache` 17:47:19, as the first phase ended. So the collection, which is one process, has made `__pycache__` for every test module and `.hypothesis` itself before a worker starts. The workers then write into `.hypothesis`, where `constants` was last changed at 17:45:29, and `.pytest_cache` is written once, by the process that hands the tests out. That gate passed, with the count's line. Every other run started with all three there, and none was harmed.
 The gate on the joined branch, which the founder's session asked for after the report, also started with no `__pycache__` for a test module or for `conftest.py` and with neither `.pytest_cache` nor `.hypothesis`, by a count taken before `make check`, and passed. |

## Where the code differs from the spec's "Current State"

One difference was found, and it bears on the design's own reasoning. Everything else the spec says of the code was found as written: the `Makefile`'s lines, the script's lines 9 to 31, the two roles, the two aliases, the lock, the 156 files and the 2,030 tests.

**Today's order is not file by file.** The spec's table says of the tests that commit: "a worker runs its files in today's order, so a test meets committed rows only from files that run before it today", and "The mechanism" says that with `--no-loadscope-reorder` "each worker runs its files in today's relative order". pytest-django sorts the collection before anything runs (`pytest_collection_modifyitems` in `pytest_django/plugin.py`, read in the image): every test that takes the database and is rolled back first, and every other test after them. So the base's collection, the order of today's run, has two parts:

- lines 1 to 1,234: the 1,234 tests that take `db` or carry `django_db`, of 113 files, file by file;
- lines 1,235 to 2,030: the other 796 tests, of 80 files, file by file. The 34 tests that commit are all here, since a test that commits takes `django_db_blocker` and no `db`.

37 files are in both parts. So today every rolled-back test runs before every test that commits, and no rolled-back test ever meets a committed row.

Side by side, xdist makes a file one unit of work, whole, and queues the files by where each first stands in the collection (`scheduler/loadscope.py`, read in the image, and shown by hand for claim 6). A worker runs a file's rolled-back tests and then that file's other tests, and then the next file. In the run for claim 6, `gw1` ran all of `tenancy/tests/test_context.py` and then `accounts/tests/test_signin.py`: 18 tests of the second ran after tests of the first that today run after them.

**What still holds, and why.** No rolled-back test meets a committed row side by side either, but for another reason than the spec gives. All 15 files that commit hold only tests that take no `db`, so each of them first stands in the second part of the collection, and xdist queues all 43 such files after the 113 that hold a rolled-back test. A worker is handed its files from the front of that queue, so on every worker every file with a rolled-back test has run before the first file that commits. The tests of the 37 files that are in both parts run earlier than today, and none of those commits: without the mark, pytest-django lets a test reach the database only through `django_db_blocker`, which only the 15 files and `world/tests/test_reports.py` take, and that one blocks with it.

**What holds it now.** That is a property of the suite as it is, and when the build reported, nothing checked it. A file that held both a rolled-back test and a test that commits would be queued among the first 113, and every file a worker ran after it would find the committed rows, where today none does. Such a file would not fail for it on the day it was added; a test of another file might, on some later run, depending on which worker was handed what. The founder's session then added G1-18, and the fifth test of `test_gate.py` holds it: see "After the report".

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

1. **Today's order is not file by file**, and what keeps a rolled-back test from meeting committed rows side by side is a property of the suite, which nothing checked when the build reported. See "Where the code differs from the spec's Current State". The fifth test now holds it (G1-18).
2. **pytest can exit 0 having run nothing, and did.** In G1-9 (d) a worker died when its collection was done; pytest printed `no tests ran in 4.13s` and exited 0. Only the count stopped the gate. The count is not a belt beside braces here.
3. **The first phase prints no "deselected".** Under xdist the line reads `4 workers [2006 items]` and then `2006 passed`. That 28 were left for the second phase is read from the two numbers and from the count's line, not from a word of pytest's.
4. **A misspelt marker failed the gate only after the first phase had run.** Under xdist an error in a worker's collection is reported at the end and does not interrupt, so the gate took its 14 minutes to say so. The collection of step 2 did not catch it, since the spec gave that line no `--strict-markers`. It has the option now, by the founder's decision, and the same break fails in 23 seconds: see "After the report".
5. **An interrupted run leaves its container running, with its tests.** `SIGINT` to the process group of `make`, with no terminal, ended make and the Compose client; the `tools` container went on, with a session in each copy, and `scripts/test_db.sh` then refused the next run with its line. `docker stop <its name>` cleared it in 3 seconds. With a real terminal, Ctrl-C may reach the container; that was not tried.
6. **A session left in `homeagent_test` itself gets Postgres's message and not the script's line.** The drop of `homeagent_test` is line 9 of the script, which the spec keeps unchanged. A run interrupted in its second phase, or a `JOBS=1` run interrupted anywhere, leaves its session there. Tried by command, with `SELECT pg_sleep(25)` held open in `homeagent_test`: `scripts/test_db.sh 4` dropped the four copies and then exited 1 with `ERROR:  database "homeagent_test" is being accessed by other users` and `DETAIL:  There is 1 other session using the database.`, and no line of its own; with the session closed it exited 0. See decision log `0051`, item 5.
7. **In the run at 2 workers the project's highest reading was not the server's tests.** It was 1,666 MiB while the `web` container ran Biome, `tsc` and Vitest; the highest while the server's tests ran was 1,443 MiB. At 4 workers the highest reading was taken while the server's tests ran, in every run.
8. **The 28 thread tests passed beside the others, once.** In the run of G1-10 with every marker out they ran in the workers, on a laptop where two other projects were running their own server tests, and all passed. One run shows nothing about a starved thread, which would pass too: that is why they are marked. They stay marked.
9. **The server's time depends on what else the laptop runs, and the laptop was never quiet.** With two to four other projects running their own tests, a run at 4 workers took 825 to 903 seconds, and two at once 1,151 and 1,159. The bar was not measured. See "The time".
10. **Memory is the thing to decide.** One gate at 4 workers read up to 2,527 MiB, where one after another read 1,434. Two at once read 3,576 MiB together, and everything Docker ran then read up to 5,317 MiB of its 7,934. Today up to four other projects ran a gate at the same time as this one. Once each of them runs 4 workers too, three gates at once would read about what Docker is given, by these readings, which are not peaks. A worker the kernel kills fails its gate, and does not pass it.

## The deliberate breaks

Thirty-five breaks that need no run of the suite, made one at a time by a script (`var/g1-build/breaks.sh`, not tracked), each tried with one test or with `scripts/test_db.sh` alone, in the `tools` service, and each restored before the next. The script stops when a break does not apply to its file, when a file is not as committed after a restore, and when the tree is not clean. All four tests passed, alone, before the first break. **All 35 were caught: each check exited non-zero and said the words looked for.** The spec's Testing Plan lists seventeen of them; the others were added. After the report five more were added, and all forty were made again on the joined tree: see "After the report".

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

`CLAUDE.md` is the founder's and was not changed. These two rows are proposed for the table of Makefile targets, whole, written against the file as it stands on `main` at `42b9c42`, to be put in by the commit that records the merge. The row of `make test` is new text throughout. The row of `make check` is `main`'s row with two changes and no other: after "then `make test`" it gains ", with the server's tests side by side in 4 workers unless `JOBS` says otherwise (`make check JOBS=6`)", and before "It calls no model and needs no API key." it gains the sentence on `make check JOBS=1`. The second row below was made from `main`'s by a script, so that no other word of it differs.

**The row of `make test`:**

```
| `make test` | Rebuilds the `homeagent_test` database, with autovacuum off for its tables (`docs/decision-logs/0034`), and makes one copy of it for each worker, `homeagent_test_gw0` onward, which `scripts/test_db.sh` holds to the template's tables, policies, triggers and grants. Then runs ruff, mypy and the server's tests in `tools`, and Biome, `tsc --noEmit` and Vitest in `web`. The server's tests run side by side in `JOBS` workers of pytest-xdist, 4 unless given (`make test JOBS=6`; one of 1 to 8), each worker on its own copy, and in two phases (`scripts/test_server.sh`): after a collection that refuses a marker that is not registered, every test that is not marked `serial` side by side, with a file's tests in one worker and no worker replaced when it dies, and then the marked tests one after another on `homeagent_test`. A count then holds the run to its collection: every test that was collected passed in one of the two phases, once, and none failed or was skipped. It prints `server tests: N collected, P1 passed side by side, P2 passed one after another`. A test that fails in the side-by-side run is a finding, and is never run again to get a pass: it is made safe or marked, in its own file, and the founder's session is told. A test may be marked `serial` only with its reason beside it: `@pytest.mark.serial` directly under a comment that begins `# serial:`. A test that asserts that a thread is still blocked after one second is marked so. A test file holds tests that are rolled back or tests that commit, and never both: a worker runs a file whole, so a file of both would leave committed rows before the rolled-back tests of the files that worker runs after it. `server/homeagent/tests/test_gate.py` fails on either. `JOBS=1` runs the tests one after another, exactly as before: `uv run pytest` with no option, on `homeagent_test`, with no copy, no record and no count. A skipped test fails the side-by-side gate, by its count, and would pass with `JOBS=1`: on that point the side-by-side gate is the stricter of the two. Side by side, pytest shows no output of a test as it runs, and `-s` and `--pdb` do not work: a test is debugged with `JOBS=1`. The copies stay in the database volume until the next `make test` or `make reset`; a `tools` container an interrupted run left holds sessions in them, and is stopped before the next run. On the founder's laptop a gate at 4 workers read up to 2.5 GiB of the 7.75 GiB Docker is given, where one after another read 1.4. |
```

**The row of `make check`:**

```
| `make check` | The merge gate: `make types`, fails if either generated file is untracked or differs from its committed copy, then `make test`, with the server's tests side by side in 4 workers unless `JOBS` says otherwise (`make check JOBS=6`), then `scripts/check_full_world.sh`, then `scripts/check_month_close.sh`, then `scripts/check_invoice_inbox.sh`, then `scripts/check_documents.sh`, then `scripts/check_lender_questionnaire.sh`, then `scripts/check_board_report.sh`, then the Playwright tests in the `e2e` service. `make check JOBS=1` is the same gate with the server's tests one after another, exactly as before; where a test fails side by side it is used for a merge only when the founder says so, and the finding stays open. It calls no model and needs no API key. The first script wipes the development database, generates and loads the full world for seed 1, and verifies it after a first and a second load. The second replays the events of `assoc-001` through January 2025 through the ledger's commands, adopts the world's budget for 2025, reconciles its two bank accounts for that month, closes the month, checks the books and the bank's side against an independent calculation, and checks the month's four statements against a second one; does the same for February 2025 on top of January; and then runs all of it again, which must execute no command of the replay, find the adoption of the budget a replay, and change nothing in the books. The third writes the invoice agent's golden set beside the world, which fails unless the file is the pinned one, and takes in three hand-written invoice emails and codes them with a stand-in for the model. The fourth writes the governing documents of every association and their answer key beside the world, which fails unless both files are the pinned ones, records every document through the action layer, and verifies them in the database after a first and a second load, which must execute no command. The fifth writes the lender questionnaire agent's golden set beside the world, which fails unless the file is the pinned one, takes in two questionnaires dated 2025-03-10, for the first home of `assoc-001` and of `assoc-002`, and drafts the first with a stand-in for the model: it becomes a draft as of February 2025 that waits for a person, and the second stays new. The sixth drafts the manager's report of January 2025 of `assoc-001` with a stand-in for the model and proposes that month's board packet with the report as its note, runs the same command again, which must execute nothing, and reads that the company holds that one draft with its proposal waiting. The browser tests, one file at a time, then open the trial balance, the bank reconciliation and the four statements of February, approve and pay one more bill of that association, dated in March, and approve the agent's coding of one email in the invoice inbox. As a manager they make three board packets for February 2025 of that association, read the first against figures worked out from the world's files apart from the product, and check that it prints without its header, its links and its Print button, with each section but the note on a page of its own. They also invite two owners of that association as a manager, and as each owner set a password, read the home's balance, sign out and sign in again. And they open and search the documents of two associations as a manager. As a manager they also read that draft, change one answer, finalize it, check that the sheet prints without the list, the form, the links and the button, and take in a third questionnaire. As that manager they also open the drafted reports of that association, read January's draft against the two cash balances of the trial balance, change the report, and make January's packet with the changed report. Last, six files named `zz-…`, which issue no command: as the admin they follow the eight links of the side navigation and the tabs of that association, read a packet under print media, open three screens at 390 by 844, hold the row of links there to the marked link on four places and after a link and the browser's Back, photograph twenty-seven screens into `var/look/`, which git ignores, find a vendor in the list of the vendors, hold its page to figures worked out from the world's files, and open the list and that page at 390 by 844 and under print media, and read the board of every association, the work of that association and the five runs of the three agents, the invoice agent's approved one, the lender questionnaire agent's and the board report agent's each with its steps and its trail, on a wide window and at 390 by 844. The stack is left running with that world loaded, the budget for 2025 adopted, those two months closed, that bill paid, one more bill of `assoc-001` open, the one recorded from the inbox, every association's documents recorded, those two owners holding a login, and three board packets for February 2025 of `assoc-001`, versions 1 to 3, the first two with a note, and three lender questionnaires, one finalized and two new, and one drafted report, of January 2025 of `assoc-001`, not used, beside one board packet of that month, made with a changed report. |
```

The four sentences the spec asks for are in the row of `make test`: a failure side by side is a finding and is never run again; `JOBS=1` runs the tests one after another, exactly as before; a test may be marked `serial` only with its reason beside it; and a skipped test fails the side-by-side gate and would pass with `JOBS=1`.

## Deviations

From the spec, and from the brief of this run. None changes what a criterion asks; each is said where it bears on one.

1. **The lock was written in a container of the `tools` service**, and not with the `docker run` of M0 the spec points at: decision log `0051`, item 1. It is a one-off container with the uv the Dockerfile pins, 0.9.30.
2. **The line about a session is not printed for a refused drop of `homeagent_test` itself**, since the spec keeps that line of the script unchanged: decision log `0051`, item 5.
3. **G1-10 expects two things that xdist does not print or do.** The first phase prints no "28 deselected", and a misspelt marker does not stop the first phase at once: it fails it at its end. Both are under the criterion, with what was printed.
4. **"On the last commit".** G1-3 and G1-15 ask for a run on the last commit. Each run is recorded in this file, so a commit follows it. Every commit after `313d784` changes this file and decision log `0051` alone, which no run reads: `git diff --stat 313d784 HEAD` names those two files. Each run's commit is in its row.
5. **G1-11's interrupt had no terminal.** `SIGINT` was sent to the process group of `make` with `kill`, from a shell with job control. What Ctrl-C does in a terminal, where Compose gives the container a terminal of its own, was not tried.
6. **G1-9 (d) ended the worker before it reported its collection**, which is the one way to be sure that no test had been handed out. Whether pytest then exits 0 or 5 depends on whether another worker had reported; in the run made, one had, and pytest exited 0.
7. **Two commands on the host that were not to be there.** Early in the run, while reading the code, the builder's shell twice started the laptop's own `python3`: once with an empty program on its standard input, and once with `--version`. Neither ran any code of the project, read a file or wrote one. Every Python command of the build itself ran in the `tools` service. The scripts the build wrote for its own use, on the host, are shell, `awk` and `perl`.
8. **A read in the second worktree.** To see what claim 7 asks, the build read the times of birth of the cache folders there with `stat` and `find`, and `git status` and `git log`. The brief allows a checkout, the gate and `make down` there, and nothing else; nothing was written, run or changed by these reads.
9. **`make check-prod` was run twice.** The first run reached its last line, and its exit was lost to a slip in the builder's shell, which will not assign to the name `status`. It is not counted, and the run was made again: exit 0.
10. **The break script's first pass** wrote "not caught" for three breaks that were caught or that had failed for another reason: see "The deliberate breaks". They were made again.
11. **The fifth test reads a name pytest keeps private**, `session._fixturemanager`, to follow the fixtures a test asks for: `fixturenames` holds `django_db_blocker` for every test and cannot tell them apart. If a later pytest renames it, the test fails loudly. Decision log `0051`, item 21.
12. **`server/conftest.py` holds a second hook**, where the spec's table names the hook, the guard and the docstring: it keeps the collection for the fifth test, which the founder's session asked to hold its rule from the collection. Decision log `0051`, item 20.
13. **The break script's first pass, again.** On the joined tree it wrote "not caught" for breaks 37 to 39, which were caught: the same slip as before, in the words it looked for. They were run again.
14. **The time before was not measured**, as the spec says: no gate was run on the base. On this laptop, on this day, with two to three other projects running their own tests, `make test JOBS=1` took 2,621 seconds in pytest, against the 1,817 to 1,969 of the record.

## Merged

Merged into `main` on 2026-11-28 as `49c60bb`, from `baba121`, by the founder's session on the user's advance decision of that evening. The merge changes no file of the branch: `git diff baba121 49c60bb` is empty.

**The founder's session's own checks, on `baba121`:**

- Four breaks through `homeagent/tests/test_gate.py`, one at a time, each restored. An option that stops at the first failure, put on the side-by-side line: caught by `test_the_lines_that_run_pytest_hold_their_options_and_no_other`. A worker left on the template database: an error in `test_a_process_reads_the_database_it_must`. The count's comparison weakened so that a test that did not run is not missed: caught by `test_the_count_holds_what_passed_to_what_was_collected`. A `serial` marker taken off a test that watches a blocked thread: caught by `test_a_marker_has_its_reason_and_the_one_second_check_has_the_marker`.
- One break through the whole run: a `pytest.skip` put into `tenancy/tests/test_associations.py::test_associations_scoped_to_company`. `make test` exited 2 after 808 seconds, with pytest's `2056 passed, 1 skipped` and the count's ``server tests: REFUSED: tenancy.tests.test_associations::test_associations_scoped_to_company, run side by side, holds a `skipped` ``.
- The gate from a clean state, with `ANTHROPIC_API_KEY` exported empty: `make down`, `git clean -Xdf -- server web`, a build with no cache (49 s), `make up` (20 s), `make check` exit 0 in 1,143 seconds. `server tests: 2085 collected, 2057 passed side by side, 28 passed one after another`; 393 Vitest in 28 files; 33 Playwright; the tree unchanged after it.
- `make check-prod`: exit 0 in 185 seconds.
- Every edit to an existing test file is an added marker with its reason, 20 functions in 13 files, and an import where the file had none. No line of an existing test was taken out or changed.

**What stays open:**

- **G1-13 is not shown.** No run was made as the criterion asks, with the names `docker ps` gave before and after and no other project's stack up. In the founder's session's gate, with one other project's stack up and idle and a second in use for its first two minutes, `scripts/test_server.sh` printed 793 seconds (737 side by side, 41 one after another, and the collection), which is above the bar of 606 seconds for the copies and the tests together. The gate as a whole took 19 minutes where it took 36 to 59. The run of `var/g1-build/g13.sh` on a quiet laptop is still to be made, and if it is above the bar too, the 25 slowest tests are the next thing to read.
- The default stays 4 workers. All containers together read 2,885 MiB at their highest in the build's gate, of the 7.7 GiB Docker is given, so two gates at once fit and three come near the limit.

`CLAUDE.md` takes the two rows of "The rows proposed for `CLAUDE.md`" with this merge, and the spec takes the amended collection line, the note on G1-13 and G1-18.

## G1-13, run: the bar is not met

The founder's session ran the build's own script, `var/g1-build/g13.sh`, on 2026-11-29 at 00:45, in the piece's worktree at `baba121`, from a clean state, with no other gate running. `docker ps` gave the same names before and after: this project's three containers and the three idle ones of the main checkout. Spec drafts were being read on the laptop at the time, which uses no container.

- `make check`: exit 0 in 1,115 seconds; `server tests: 2085 collected, 2057 passed side by side, 28 passed one after another`; the tree clean after it.
- The copies and their check: 1 second. `scripts/test_server.sh`: 762 seconds, of which 710 side by side and 42 one after another.
- **The server's time is 763 seconds, against the bar of 606.** The criterion is not met.
- Memory: all containers together read 2,818 MiB at their highest.

What is so: the gate takes 19 to 21 minutes where it took 36 to 59, and the server's tests take about 12 to 14 minutes where they took 30 to 33 one after another. That is a gain of somewhat more than two, not the three the bar was set for. On `main` the suite has since grown to 2,223 tests, and a gate with nothing else running read 819 seconds for them.

What is left to try, by a piece of its own: the 25 slowest tests, as the spec asks; and 6 workers on this laptop of 8 fast cores, which fits Docker's memory for one gate and not for two at once.
