# Gate piece 1: the server's tests side by side

`make check` spends 33 of its 38 minutes on the server's tests, which run one after another. This piece runs them in several workers at once, each on its own copy of the test database, so that the gate is much shorter. No test is weakened, skipped or removed, and a pass means what it means today. The piece changes test infrastructure only: no product code, no migration and no screen.

Shared conventions: `docs/specs/m1-ledger.md` and `docs/specs/m0-foundations.md`. Branch: `g1-server-tests-side-by-side`, cut from the commit of `main` that holds this spec and decision log `0050`. It needs nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own. It also makes a second worktree, with a project and ports of its own, for the paired gates of G1-14: the build may check a commit out there and run the gate there, and does nothing else in it. Do not change either `.env`. The build runs Compose commands in those two projects and in the first one's `-prod` project, which `scripts/check_prod.sh` makes and removes, and in no other.

Three sibling pieces are built or specified at the same time, on their own branches: `docs/specs/m4-6-2-lender-second-reply.md`, `docs/specs/c1-agents-in-view-and-small-repairs.md` and `docs/specs/m4-5-1-close-desk.md`. The first two change neither `server/conftest.py`, the `Makefile` nor `scripts/`. The close desk asks for `build_company` in `server/conftest.py`, adds three lines at the end of the target `check`, and adds scripts of its own; this piece touches none of those lines, and the close desk does not touch the target `test`. "At a merge" says what happens when pieces meet, and holds for every piece that is cut from `main` before this one is merged.

## Context

`make check` is the merge gate. Every piece waits on it at least three times: the build's own gate, the founder's gate on the branch, and the founder's gate on `main` after the merge. On 2026-11-28 the founder chose this piece (`docs/decision-logs/0050`): the server's tests run side by side, and the gate keeps its meaning.

The record. The last recorded gate, on `c38326f`, whose server code is `main`'s, took 2,265 seconds, of which pytest took 1,969 for 2,030 tests (`docs/progress/m4-agent-4.md`, "The two gates"). By the founder's session, recent gates on this laptop, one after another, took 2,106 to 2,265 seconds, with pytest at 1,817 to 1,969. The bar of this piece is a third of the lowest: the server's tests in 606 seconds or less. No gate is run to measure the time before.

The floor. In the recorded gate everything but pytest took 296 seconds, 13 percent: `make types`, ruff, mypy, the build of the test database, Biome, `tsc`, Vitest, the six scripts that load the world and the Playwright tests. This piece does not touch them. With the server's tests at the bar, the gate would take about 15 minutes.

The laptop. `sysctl -n hw.ncpu` gives 12, of which 8 are performance cores, and `sysctl -n hw.memsize` gives 34359738368, which is 32 GiB. By the founder's session, Docker is given 12 processors and 7.7 GiB, and a whole gate run one after another, sampled every 20 seconds while two projects were running, peaked at about 1.6 GiB for all their containers together. Other Compose projects often run their own gates on the laptop at the same time.

## Current State

Read on `main` at `d080b0d`. The two commits since `1258d87` change text only, so the code is as it was read there. Where the code differs, the code wins and the builder reports the difference.

- **How the tests run.** `make test` (`Makefile:27-31`) builds the images, starts `db`, runs `scripts/test_db.sh` in `tools` (`:29`), and then one line in `tools`, with `HA_DB_NAME=homeagent_test` and `HA_TESTING=1` given by `-e` (`:30`): ruff, the format check, mypy and `uv run pytest`, joined by `&&`. Biome, `tsc` and Vitest follow in `web` (`:31`). `make check` (`:33-44`) runs `make types`, the two checks of the generated files, `$(MAKE) test`, six scripts (`:38-43`) and the Playwright tests (`:44`). Three other targets each have a default `JOBS ?= 4` of their own (`:54`, `:94`, `:115`).
- **The test database.** `scripts/test_db.sh` works as the owner role. It drops and creates `homeagent_test` (`:9-10`), applies `db/privileges.sql` (`:11`), migrates with `--database owner` (`:14`) and switches autovacuum off for every table of `public` (`:23-31`, `docs/decision-logs/0034`). The owner role is `NOSUPERUSER NOBYPASSRLS CREATEDB`, and the app role has no `CREATEDB` (`db/init/00-roles.sh:9-10`). `db/privileges.sql:4-7` gives the app role its rights on the tables and sequences the owner creates. Nothing in the repository sets a parameter or a grant on a database as a whole.
- **How a process finds its database.** `server/homeagent/settings.py:166` reads the name from `HA_DB_NAME`, for both aliases: `default`, the app role, and `owner`, which exists only where the owner's password is set (`:177-185`), as it is in `tools` (`docker-compose.yml:66-67`). `HA_TESTING` is read at `:24`. Product code reaches the database only through Django, and opens no connection of its own.
- **pytest.** The `dev` group holds `pytest`, `pytest-django` and `hypothesis`, with no version (`server/pyproject.toml:17-25`). `server/uv.lock` pins pytest 9.2.0, pytest-django 4.14.0 and Hypothesis 6.170.17, and holds neither `pytest-xdist` nor `execnet`. The pytest configuration is two lines (`server/pyproject.toml:30-32`): no `addopts` and no marker. There is no `pytest.ini`, and no `conftest.py` has a pytest hook. The image installs the lock with `uv sync --frozen` and then runs with `UV_FROZEN=1` and `UV_NO_SYNC=1` (`server/Dockerfile:18-22`). The production image installs the same lock with `--no-dev` (`Dockerfile:31-34`).
- **The project's own fixture.** pytest-django's `django_db_setup` is replaced by one that creates nothing and refuses any database but `homeagent_test`, looking at `default` alone (`server/conftest.py:35-42`). So pytest-django never makes a database. A test marked `django_db` runs in a transaction that is rolled back. `two_companies` (`:680`) is made anew for each test. The file's docstring says three tests commit (`:5-6`); 26 test functions do.
- **The suite.** 156 files named `test_*.py` under twelve `tests/` folders hold 1,239 test functions, which make the 2,030 tests. The suite holds no `skip`, `skipif` or `xfail`, no marker of its own and no test class. No record of each test's time exists; decision log `0034` and `docs/progress/m1-child-9.md` name one slow test.

What could make tests unsafe side by side, as found by search in every `tests/` folder and `server/conftest.py`:

| Class | Count | Two places | What this piece does |
|---|---|---|---|
| Fixtures of session or module scope | 16 | `server/world/tests/conftest.py:40` (`full_world`, used by 13 files), `server/portal/tests/test_world_balances.py:31` | None writes to the database: each builds a world in memory or under `tmp_path_factory`. Each worker makes its own. A file's tests stay in one worker, so a module's fixture is made once |
| Tests that commit | 26 test functions in 15 files, through `django_db_blocker.unblock()` | `server/tenancy/tests/test_real_commit.py:25`, `server/ledger/tests/test_real_commit.py:65` | They leave their rows behind, each in a company of its own, as today. A worker's database is its own, and a worker runs its files in today's order, so a test meets committed rows only from files that run before it today. No test uses `transaction=True` |
| Threads held to a time | 20 of those functions, 28 tests, in 13 of those files assert that a thread is still blocked after one second; the limits are 1, 10 and 30 seconds | `server/ledger/tests/test_vendor_payment_real_commit.py:86`, `server/ledger/tests/closing.py:28-31` | A thread that other workers starved would pass the one-second check as well, so a failure could never show it. These 28 are marked `serial` in advance: see "The tests marked in advance" |
| `TRUNCATE`, `flush`, sequences reset | 131 lines in 14 files hold a `TRUNCATE`; no `flush`, no sequence reset | `server/ledger/tests/test_database_rules.py:264`, `server/audit/tests/test_immutable.py:137` | Each is sent to show that the database refuses it. Its lock is in the worker's own database |
| The owner role in a test | 32 marks in 17 files, `databases=["default", "owner"]` | `server/audit/tests/test_immutable.py:77`, `server/tenancy/tests/test_fence.py:304` | Both aliases of a worker are pointed at its database. No test creates or drops a database, a role or a schema, or changes a role's settings |
| Files | 9 files read tracked files; none was found to write outside `tmp_path`, `tmp_path_factory` or a `tempfile` folder | `server/ledger/tests/test_statements_api.py:289`, `server/world/tests/test_load_demo.py:703` (reads the `Makefile` and four scripts) | Reading is safe. The agents' files are replaced for each test (`server/agents/tests/conftest.py:33`). pytest and Hypothesis write `server/.pytest_cache` and `server/.hypothesis`, which all workers share: see "Known limits" |
| Ports and servers | 1 file | `server/homeagent/tests/test_probe.py:123`, `:140` | The system gives out the port, and the file's tests run in one worker |
| Child processes | 6 calls in 5 files | `server/actions/tests/test_registry.py:67`, `server/world/tests/test_generator.py:56` | None opens the database today. A worker's environment names its database too, so a child that did would reach the right one |
| Wall-clock dates | 24 lines in 13 files | `server/ledger/tests/test_vendor_payments.py:243`, `server/portal/tests/support.py:56` | Not changed. A shorter run crosses midnight less often |
| Hypothesis's deadline | 2 files keep the default of 200 ms for an example, on code that reads no database; 11 set none | `server/ledger/tests/test_applications.py:9`, `server/tenancy/tests/test_cursor.py:8` | Not changed. A limit that load breaks fails loudly, and is then handled by rule 4 |
| Slow tests: a world or the demo is loaded | 13 test files | `server/world/tests/test_prove_years.py:156` (85 to 102 seconds alone), `server/world/tests/test_load_demo.py` | A file is the unit that is handed to a worker, so the longest file is a floor. The slowest tests are read from the record every run writes |
| Counts of a whole table or of the audit entries | 157 `.objects.count()` in 42 files, 53 of them of `AuditEntry`; 295 calls of `table_counts` or `table_rows` in 53 files | `server/packets/tests/test_commands.py:107`, `server/actions/tests/world.py:65` | Each counts what its own transaction and company see, in its worker's own database |
| State of the process | 83 `setenv` or `delenv` in 19 files; 15 assignments through the `settings` fixture in 3 files; a module's list and two `functools.cache` | `server/homeagent/tests/test_screens.py:66`, `server/agents/tests/support.py:188` | Each lives in one process and is undone as today. `monkeypatch.delitem(settings.DATABASES, "owner")` (`server/world/tests/test_release.py:158`) puts back the same object, which holds the worker's name |
| A lock of the database | 1 | `server/world/management/commands/release.py:61`, `server/world/tests/test_release.py:138` | An advisory lock is local to a database |
| Test ids that could differ between workers | none found | `server/actions/tests/test_commands.py:569` (sorted), `server/portal/tests/test_signin.py:312` (a random value inside a dict, which gets a numbered id) | xdist refuses a run whose workers collect different tests, so one would fail loudly |

## Proposed Change

### The mechanism

`pytest-xdist` runs the server's tests in `JOBS` worker processes inside the one `tools` container. xdist names its workers `gw0`, `gw1` and so on, and sets `PYTEST_XDIST_WORKER` to that name in each. Worker `gwN` uses the database `homeagent_test_gwN`, a copy of `homeagent_test` made with `CREATE DATABASE homeagent_test_gwN TEMPLATE homeagent_test`.

Two other ways were not taken. pytest-django's own support would have each worker's database made by migrations run from pytest; here the owner role builds the database apart, in `scripts/test_db.sh`, and that stays the one place. One database shared by all workers would let the committing tests and every lock meet.

Three options shape the run:

- `--dist loadfile`: a file's tests all run in one worker. So a module's fixture is made once, and what a file's tests share inside a process they still share.
- `--no-loadscope-reorder`: by default xdist hands out the files with the most tests first. With this option the files are handed out in the order collected, so each worker runs its files in today's relative order, and no test meets rows that a file after it committed.
- `--max-worker-restart 0`: a worker that dies is not replaced, and the gate fails (G1-9).

### `scripts/test_db.sh`

It takes one argument, the number of workers. With no argument at all it is 1, for a call by hand. An argument must be one of the eight strings `1` to `8`: an empty one, `01`, `0`, `9` and `x` are refused before anything is changed. In this order:

1. It drops every database whose name is `homeagent_test_gw` and digits, read from `pg_database`, as the owner role, connected to `postgres`.
2. Lines 9 to 31 of today, unchanged: `homeagent_test` is built from the migrations, with autovacuum off.
3. With more than one worker, it creates `homeagent_test_gw0` to `homeagent_test_gw<JOBS-1>` from the template, one after another, as the owner role, connected to `postgres`. The owner role owns the template, so it may copy it, and it owns each copy.
4. It checks `homeagent_test` and each copy and prints one line for each, with six figures: the tables of `public`; those without `autovacuum_enabled=false`; those with forced row-level security; the policies; the triggers that are not the system's own; and the table grants to `homeagent_app`. It exits non-zero unless every database has the template's figures, with at least one table and none with autovacuum on. It prints the seconds steps 3 and 4 took.

A copy holds what the template's own catalogs hold: the tables with their owner and their storage parameters, the grants, the policies and the triggers. Step 4 shows it on every run. What Postgres does not copy, a parameter or a grant set on the database as a whole, the repository does not use.

The copies are made when no session is in the template: the script's own sessions have ended, and nothing else connects to `homeagent_test`. The script ends no session of another process. If Postgres refuses a drop or a copy because a session is in a test database, the script fails with Postgres's message and one line more: a session is still in that database, the `tools` container an earlier run left is to be stopped, and the run made again.

At the end of a run the databases are left in place, as `homeagent_test` is today. An interrupted run leaves them too. The next `make test` drops them all in step 1, whatever `JOBS` it has, and `make reset` discards them with the volume.

### `server/conftest.py`

- A `pytest_configure` hook. In a process with no `PYTEST_XDIST_WORKER` it does nothing. In a worker it requires the name `gw` and digits and a database name of `homeagent_test` on every alias, and then sets `NAME` of every alias in `settings.DATABASES`, and `HA_DB_NAME` in the process's environment, to `homeagent_test_<worker>`. It runs before any test and any connection. Tests that commit do not ask for `django_db_setup`, which is why the pointing is a hook and not that fixture.
- `django_db_setup` still creates nothing. It refuses unless every alias has the name this process must have: `homeagent_test` outside a worker, `homeagent_test_<worker>` inside one.
- The docstring says how a worker finds its database and no longer counts the tests that commit.

`server/homeagent/settings.py` is not changed.

### The two phases and the count

With `JOBS` above 1, a new script, `scripts/test_server.sh`, runs in `tools` in place of `uv run pytest`. It holds these steps and nothing else:

1. It removes what an earlier run left in `/repo/var/test-server/`: the collection's output and the two records, `side-by-side.xml` and `serial.xml`. The path is absolute, so that nothing lands under `server/`, where a production image built on the laptop would pick it up. `var/` is not tracked.
2. The collection: `uv run pytest --collect-only -q --strict-markers`, with its output kept in that folder. An exit other than 0 ends the script with it, so a marker that is not registered ends it here, in seconds. The script works no number out of the output. (Amended 2026-11-28, during the build: without `--strict-markers` on this line a misspelt marker failed the gate only after the whole first phase, 841 seconds; with it, in 23.)
3. Side by side: `uv run pytest -n <JOBS> --dist loadfile --no-loadscope-reorder --max-worker-restart 0 --strict-markers -m "not serial" --junitxml=<the first record>`. A non-zero exit ends the script with it.
4. One after another, on `homeagent_test`: `uv run pytest --strict-markers -m serial --junitxml=<the second record>`. Exit 0 goes on. Exit 5, which pytest gives when it has no test to run, goes on with the line `no test is marked serial`. Any other exit ends the script with it.
5. The count, which is the script's last command. It is given the collection's output, the two records and the exit of step 4, and exits non-zero unless all of these hold. N is the number of lines of the output that name a test, a path and `::`; lines are counted and never words, since some parametrized ids hold spaces; and N is the number in pytest's own line `N tests collected`. P1 and P2, the test cases of the first and of the second record, are together N. No test case holds a `failure`, an `error` or a `skipped` element. No test case is there twice in the two records together, by its class name and its name. And where step 4 exited 5, P1 alone is N, which means the first phase ran every test. A record that is missing or cannot be read fails, but for the second after an exit of 5, which is not read. The count prints `server tests: N collected, P1 passed side by side, P2 passed one after another`, and the script the seconds it took from its start.

The count is why a run in which pytest ran nothing cannot pass. A worker that dies before any test is handed out makes xdist shut the run down with nothing run, and pytest can still exit 0 ("What the design rests on"). The count then finds no test case where it expects N.

The count is a few lines of Python in `server/homeagent/tests/gate_count.py`, a support module and not a test module. So ruff and mypy read it and a test holds it (G1-6).

No test is run twice, no failure is run again, and no other option selects, orders or stops.

### The marker `serial`

`serial` is registered in `[tool.pytest.ini_options]` as `serial: cannot run beside other tests; run after them, one after another`. It is for a test that cannot run beside others and cannot be made safe without changing what it asserts. Each use is the decorator `@pytest.mark.serial` on one test, directly under a comment that begins `# serial:` and gives the reason. A marked test is run in every `make test`, on the database the tests use today.

### The tests marked in advance

Twenty test functions, 28 tests, start two or three calls in threads and assert, after one second (`STILL_BLOCKED_AFTER`, `server/ledger/tests/closing.py:28`), that one of them is still blocked. Beside other workers a thread that was only starved would pass the same check. No failure would ever show that, so "marked only after a failure" cannot catch it. They are marked now, each with the comment `# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well`.

The check is made in seven helpers and two tests: `_race_for_the_association` and `_race_post_and_close` (`server/ledger/tests/test_real_commit.py:290`, `:478`), `_race_for_the_unit` (`test_document_real_commit.py:55`), `_race_for_the_association` (`test_vendor_payment_real_commit.py:45`, which six other files import), `_one_after_the_other` (`test_close_real_commit.py:81`), `_held_then_second` (`server/portal/tests/test_real_commit.py:125`), `_race` (`server/actions/tests/test_concurrency.py:47`), and directly at `test_close_real_commit.py:266` and `server/agents/tests/test_report_real_commit.py:96`.

| File | Tests marked |
|---|---|
| `server/actions/tests/test_concurrency.py` | `test_concurrent_same_key` |
| `server/agents/tests/test_lender_real_commit.py` | `test_two_finalizes_at_once_leave_one_answer_sheet` |
| `server/agents/tests/test_report_real_commit.py` | `test_two_runs_at_once_leave_one_draft_and_one_proposal` |
| `server/documents/tests/test_real_commit.py` | `test_concurrent_recordings` |
| `server/ledger/tests/test_bank_real_commit.py` | `test_concurrent_bank_commands` (4 cases), `test_concurrent_transfer_and_payment` (2) |
| `server/ledger/tests/test_budget_real_commit.py` | `test_concurrent_adoptions` |
| `server/ledger/tests/test_close_real_commit.py` | `test_close_command_and_post_race` (2), `test_reversal_and_close_do_not_deadlock` (2) |
| `server/ledger/tests/test_document_real_commit.py` | `test_concurrent_payments_one_charge`, `test_concurrent_bills_one_payment` |
| `server/ledger/tests/test_real_commit.py` | `test_concurrent_set_up_ledger_calls`, `test_concurrent_reversals_of_one_entry`, `test_post_and_close_race` (2) |
| `server/ledger/tests/test_vendor_payment_real_commit.py` | `test_concurrent_approvals_of_one_bill`, `test_concurrent_payments` (2) |
| `server/ledger/tests/test_year_end_real_commit.py` | `test_concurrent_openings`, `test_concurrent_year_closes` |
| `server/packets/tests/test_real_commit.py` | `test_concurrent_packets` |
| `server/portal/tests/test_real_commit.py` | `test_concurrent_activation` |

Not marked in those files: the three tests of `test_real_commit.py` that start no thread (`:65`, `:116`, `:199`), and `test_trial_balance_is_one_moment_of_the_database` (`test_close_real_commit.py:306`), whose thread is held only to the limit of 30 seconds, which fails loudly when it is broken. The build confirms the table by search, for every use of `STILL_BLOCKED_AFTER` and every caller of the seven helpers, and reports a difference before it marks. Every other test of the suite is marked only by rule 4.

Five of the thirteen files do not import pytest today: `server/agents/tests/test_lender_real_commit.py`, `server/documents/tests/test_real_commit.py`, `server/ledger/tests/test_budget_real_commit.py`, `server/ledger/tests/test_year_end_real_commit.py` and `server/packets/tests/test_real_commit.py`. Each gains `import pytest` with its marker.

### `JOBS`

`make test JOBS=6` and `make check JOBS=6` set the number of workers. `make check` hands it to `make test`. The `Makefile` hands `JOBS` to `scripts/test_db.sh` in quotes, so `make test JOBS=` and `make test JOBS=01` are refused there, before any database is changed, and neither falls back to another number.

- **The default is 4.** Three other targets already default to 4, the laptop has 8 performance cores, and two gates side by side then run 8 workers. The build reads what Docker is given with `docker info --format '{{.NCPU}} {{.MemTotal}}'`. It measures one side-by-side run at 4 and one at 2, `make test JOBS=4` and `make test JOBS=2`, and reports both: the server's time and the memory. Memory is sampled with `docker stats --no-stream` every 10 seconds for the whole run, summed over this project's containers, and the highest sum taken. That is a reading and not a peak: a higher moment between two samples is not seen. If the run at 4 reads more than half of what Docker is given, or fails because a process was killed for memory, the build stops there and reports, before it settles a default. The founder's session then decides between more memory for Docker and a default of 2. A default of 2 that misses the bar of 606 seconds is not merged without the founder's word. The build changes no setting of Docker.
- **`JOBS=1` is today's run.** The recipe's line for the server is line 30 of today, character for character, with `uv run pytest` and no option, on `homeagent_test`, with every test in today's order. These things differ from today, and no others: `scripts/test_db.sh` first drops copies an earlier run left, makes none, and ends with its check of `homeagent_test`; pytest collects the four new tests of `server/homeagent/tests/test_gate.py`, and ruff and mypy read two more files; the marker is registered and 20 test functions carry it, which changes nothing in when they run; the hook of `server/conftest.py` does nothing, and its guard looks at every alias; and xdist is installed and not used. There are no records and no count: without workers pytest's own exit says what ran. So a skipped test passes here as it does today, where the count refuses it: on that one point the side-by-side gate is the stricter of the two.

### The dependency

`pytest-xdist` joins the `dev` group in `server/pyproject.toml` with no version, as its neighbours have none, and `server/uv.lock` pins it. The lock is written with `uv lock`, never `--upgrade`, in a one-off container and not with a tool of the host, as `docs/specs/m0-1-skeleton-signin-tenancy.md` has it, with the uv version `server/Dockerfile` pins. On 2026-11-28 PyPI named 3.8.0 the newest, uploaded 2025-07-01, which needs `pytest>=7.0.0` and `execnet>=2.1`. It is also the first version with `--no-loadscope-reorder`, so no older one is taken. The build reads the `upload-time` of each file of the two new packages in the lock. If one is later than 2026-11-14, it adds an upper bound to `pyproject.toml` that takes the newest older version, and says so in the decision log. The images are rebuilt.

### What the design rests on

Read in the documentation on 2026-11-28:

- pytest-xdist, `distribution.html`: `-n 8` sets the number of processes; `--dist loadfile` "guarantees that all tests in a file run in the same worker". `how-to.html`: the worker's name is `gw0`, `gw1` and so on, in the `worker_id` fixture and in `PYTEST_XDIST_WORKER`; each worker makes its own collection, and a session's fixture runs once in each. `crash.html`: `--max-worker-restart 0` disables restarting. `known-limitations.html`: tests that differ in order or number between workers are an error; `-s` and `--pdb` do not work with workers.
- PostgreSQL 18, `manage-ag-templatedbs.html` and `sql-createdatabase.html`: any database can be copied by naming it as the template; "no other sessions can be connected to the source database while it is being copied", and `CREATE DATABASE` fails if one is when it starts; a database that is not flagged as a template can be copied only by a superuser or its owner; the one who runs the command owns the copy; parameters and permissions set on the database as a whole are not copied. `view-pg-locks.html`: "Advisory locks are local to each database".
- pytest, `reference/exit-codes.html`: exit 5 is "No tests were collected". `how-to/mark.html`: a marker is registered under `markers`, and `--strict-markers` makes an unknown one an error.
- pytest-django, `database.html`: a `django_db_setup` that does nothing leaves an existing database in use, and a suffix for a worker is added by a fixture that is asked for.
- Hypothesis, `reference/api.html`: the default deadline of an example is 200 milliseconds.

Read in the source on 2026-11-28, pytest-xdist at its tag `v3.8.0`:

- `src/xdist/dsession.py`. `worker_errordown` reports a failed test only when the dead worker had a test in hand, and with restarts off it then shuts every worker down. `worker_collectionfinish` sets the session's number of collected tests. pytest (`src/_pytest/main.py`, read on the branch `9.0.x`) exits 1 when a test failed, 5 when none was collected, and otherwise 0. So a worker that dies with no test in hand, after a collection was reported, ends a run in which nothing ran with exit 0.
- `src/xdist/plugin.py`. `--loadscope-reorder` is on by default, and `--no-loadscope-reorder` turns it off. `src/xdist/scheduler/loadscope.py`: with it on, the groups are queued largest first; with it off, in the order collected; a worker is always handed the first group of the queue, and a group holds its tests in the order collected. `scheduler/loadfile.py` changes only how a group is named, so `loadfile` takes the same path. The changelog names the option under 3.8.0 and speaks of `loadscope` alone.

Not read anywhere, or read only in source. The build checks each and records what it found. If one proves false, the build stops and reports:

1. `PYTEST_XDIST_WORKER` is set before `pytest_configure` of `server/conftest.py` runs in a worker; changing `NAME` in `settings.DATABASES` there moves every later connection, of every alias and every thread; and pytest-django adds no suffix of its own once its `django_db_setup` is replaced. G1-5 shows all three.
2. pytest exits 5 when `-m` leaves no test. G1-10 shows it.
3. A worker that dies ends the run as the source reads: with a failed test when it had one in hand, and with no failure of pytest's own when it had none. G1-9 shows both.
4. `--junitxml` holds one test case for every test of every worker, with its time. The count of every run shows it.
5. The locked pytest-xdist works with pytest 9.2.0 and pytest-django 4.14.0, and its `--help` lists `--no-loadscope-reorder` (G1-1).
6. Under `--dist loadfile --no-loadscope-reorder` each worker runs its files in the order collected, and a file's tests in the order collected. The build shows it by hand on two folders, `tenancy` and `accounts`, with the side-by-side line's options and `-v`, which names the worker of each test.
7. Several workers may write `__pycache__`, `server/.pytest_cache` and `server/.hypothesis` at once without harm. The gate of G1-13 starts with none of the three.

### At a merge

Four pieces are built or specified at once: the lender agent's second piece, the round of repairs, the close desk and this one. Each of the others adds tests this piece has not seen.

- Whichever merges later takes `main` into its branch first and runs its gate there from a clean state. Where this piece is in the tree, that gate is `make check` with the default, so the others' tests run side by side there for the first time, and the count holds them.
- A test that fails side by side and passes with `JOBS=1` is a finding, whoever wrote it. It is made safe or marked `serial` by the rules of this spec, in its own test file, and the founder's session is told the test, the failure and the reason. It is never settled by running again.
- A new test that makes the one-second check is marked with the reason above by whoever joins it. The test of G1-8 fails until it is.
- `make check JOBS=1` is the same gate, run one after another. Where a test fails side by side, it is used for a merge only when the founder says so, and the finding stays open.
- While this piece is built it owns `server/conftest.py`. The close desk asks for `build_company`, which this piece does not touch, and the founder's session says when. Any other piece that needs a change there stops and asks.

### The rest of `make check`, and `CLAUDE.md`

`make types`, the checks of the generated files, ruff, mypy, Biome, `tsc`, Vitest, the six scripts and the Playwright tests are not changed, and run in today's order.

`CLAUDE.md` is the founder's, and its changed rows are a condition of the merge. The build proposes, in its progress file, the text of the rows of `make test` and `make check`. The founder's session puts them in `CLAUDE.md` in the commit that records the merge, and does not merge the piece without that commit. The rows say what the targets now do: the copies, the workers, the default, `JOBS`, the two phases and the count. And they say these four things, in the row of `make test` or of `make check`:

1. A test that fails in the side-by-side run is a finding, and is never run again to get a pass.
2. `JOBS=1` runs the tests one after another, exactly as before.
3. A test may be marked `serial` only with its reason beside it.
4. A skipped test fails the side-by-side gate, by its count, and would pass with `JOBS=1`: on that point the side-by-side gate is the stricter of the two.

### What the founder should see

`make check` ends as it does today, sooner. The server's part prints one line for each test database, then pytest's line with the number of workers and of tests, then the tests marked `serial`, then `server tests: N collected, P1 passed side by side, P2 passed one after another`. `make check JOBS=1` prints what today's gate prints.

## Acceptance Criteria

Each is shown by a command's output, recorded in the progress file, or by a test that runs in `make test`. "Base" is the commit the branch was cut from. A temporary change is never committed and is restored.

- **G1-1.** The dependency. `git diff <base> -- server/pyproject.toml` adds `pytest-xdist` to the `dev` group, with a bound only if "The dependency" asks for one, and the marker, and nothing else. `git diff <base> -- server/uv.lock` adds the packages `pytest-xdist` and `execnet`, adds `pytest-xdist` to the project's own entry, and changes no other package. The locked version is 3.8.0 or later, and the `upload-time` of every file of the two is on or before 2026-11-14. In the rebuilt `tools` image `uv run python -c "import xdist; print(xdist.__version__)"` prints the locked version and `uv run pytest --help` lists `--no-loadscope-reorder`. If it does not, the build stops and reports.
- **G1-2.** The default. The progress file holds what `docker info --format '{{.NCPU}} {{.MemTotal}}'` printed, and for one `make test JOBS=4` and one `make test JOBS=2`: the samples' highest sum with the number of samples, the server's time and the count's line. Where the run at 4 read more than half of what Docker is given, or a process was killed for memory, it holds the report the build made when it stopped, and what the founder's session then decided.
- **G1-3.** `JOBS=1` is today's run. `make -n test JOBS=1` on the branch and `make -n test` on the base print the same lines, but for the argument of `scripts/test_db.sh`. One `make test JOBS=1` on the last commit, at any time, exits 0; pytest's last line gives as many passed as the N of G1-6, with none failed and none skipped; and after it the cluster holds `homeagent_test` and no database named `homeagent_test_gw…`. `uv run pytest --collect-only -q` on the branch prints the base's ids in the base's order, and between them only the ids of `server/homeagent/tests/test_gate.py`; a difference that a change under rule 2 made is listed with that change.
- **G1-4.** The copies. After `make test` with the default, the cluster holds `homeagent_test` and one copy for each worker, `homeagent_test_gw0` onward, each owned by `homeagent_owner`, and the script printed the same six figures for all of them, with no table that has autovacuum on. After `scripts/test_db.sh 6` and then `scripts/test_db.sh 2`, each run in `tools`, it holds the template, `gw0` and `gw1` only. `scripts/test_db.sh` with `0`, `9`, `x`, `01` and an empty argument exits non-zero each time and changes no database, and so does `make test JOBS=`.
- **G1-5.** A worker reads its own database. A test in `test_gate.py`: the name this process must have is `homeagent_test`, or `homeagent_test_<worker>` in a worker; `SELECT current_database()` gives it on `default`, on `owner` and on a connection of a second thread; `current_user` is `homeagent_app` and `homeagent_owner`; and `HA_DB_NAME` in the environment is that name. And by command: three samples of `pg_stat_activity`, a minute apart during the side-by-side phase, show sessions in each worker's database and none in `homeagent_test`.
- **G1-6.** The count. A test in `test_gate.py` gives the count a collection's output and records, all written by hand. It passes a collection of five lines, one of whose ids holds a space, with pytest's own line saying 5, three test cases in the first record and two in the second; and the same collection with five in the first and an exit of 5 for the second. It refuses each of: a collection whose lines number other than its own line says; one test case fewer; a `failure`; an `error`; a `skipped`; one test in both records with another missing, so that the two together are still N; a first record that is missing; a second that is missing after an exit of 0; and an exit of 5 with a first record short of N. And by command: every run of G1-12 prints the count's line with the same N, which is the number `make test JOBS=1` passed in G1-3.
- **G1-7.** The gate's lines. A test in `test_gate.py` reads the `Makefile`, `scripts/test_server.sh` and `server/pyproject.toml` as text. The `Makefile` names `uv run pytest` once, with no option after it. The script holds exactly three lines that run pytest: the collection, with `--collect-only -q` and no other option; the side-by-side line, with `-n`, `--dist loadfile`, `--no-loadscope-reorder`, `--max-worker-restart 0`, `--strict-markers`, `-m "not serial"` and `--junitxml`, and no other option; and the serial line, with `--strict-markers`, `-m serial` and `--junitxml`, and no other. The collection's output and both records are under `/repo/var/test-server/`. The script's last command is the count, and the script works out no number itself. The pytest configuration holds no `addopts`. By command: `server/uv.lock` holds no package named `pytest-rerunfailures`, `pytest-retry`, `flaky`, `pytest-randomly`, `pytest-random-order` or `pytest-order`, and `git diff <base> -- server` adds no `skip` and no `xfail`.
- **G1-8.** The marker. A test in `test_gate.py` reads every Python file under `server/` as text. Each `serial` marker is written `@pytest.mark.serial`, stands directly under a comment that begins `# serial:` with a reason after it, and no file names the marker another way. And every test function of a file under a `tests/` folder whose text holds, as a whole name, `STILL_BLOCKED_AFTER` or a helper that makes the one-second check (`_race_for_the_association`, `_race_post_and_close`, `_race_for_the_unit`, `_one_after_the_other`, `_held_then_second` or `_race`) carries the marker, but for the four that "The tests marked in advance" leaves out, which the test names. Today those names are in the thirteen files and in `server/ledger/tests/closing.py`, which holds no test. By command: `uv run pytest --collect-only -q -m serial` lists the 28 tests of the table and no other.
- **G1-9.** A failure fails the gate. Each with a temporary change. (a) The first test each worker runs fails in its call, with its worker's name in the message: `make check` exits non-zero, pytest reports as many failed as there are workers, the messages name each worker once, and no line of `scripts/check_full_world.sh` is printed. (b) One marked test fails: the first phase passes, the second fails, and `make test` exits non-zero. (c) A test ends its worker's process with `os._exit(1)`: `make test` exits non-zero, with that test reported as failed and no worker started in its place. (d) One worker's process is ended when its collection is done, before any test is handed out: `make test` exits non-zero. The progress file says what stopped it, pytest's own exit or the count, with the line the count printed. With `JOBS=1` the line is today's (G1-3), so no run is made for it.
- **G1-10.** The second phase. In every run of G1-12 the first phase reports 28 deselected and the second runs 28. One run more, with every marker taken out and the part of G1-8's test that asks for them switched off, both temporarily: the second phase exits 5, the script prints `no test is marked serial`, the count finds N in the first record, and `make test` exits 0. A marker that is misspelt, temporarily, stops the first phase with an error.
- **G1-11.** An interrupted run. `make test` is interrupted during the first phase, once pytest has printed its line of workers, by `SIGINT` to the process group of `make`, as Ctrl-C in a terminal sends it. `docker compose ps -a` then shows whether a `tools` container of that run is left; the build stops one that is, and records the command. The next `make test` exits 0, and the cluster then holds the template and one copy for each worker. And without a run of the suite: with a session held open by hand in one copy, `scripts/test_db.sh 4` exits non-zero with Postgres's message and the script's line; with the session closed it exits 0.
- **G1-12.** Every run agrees. Every side-by-side run of the whole suite that the build makes with no temporary change in it ends with exit 0 and the count's line with the same N, P1 and P2. There are at least six: the two of G1-2, the gate of G1-13, the two of G1-14 and the run after the interrupt. A run that fails is recorded as failed and handled by rule 4; it is not left out.
- **G1-13.** The time. One `make check` with the default from a clean state, as the gates of `docs/progress/m4-agent-4.md` were run, at a moment with no other gate running: the build asks the founder's session for that moment, and records the names `docker ps` gave before and after. It exits 0 with the counts `main` has for Vitest, the scripts and Playwright. The progress file holds the wall time of `make check`, the seconds `scripts/test_db.sh` printed for the copies, and the seconds `scripts/test_server.sh` printed. **Those two together, the server's time, are 606 seconds or less.** If they are not, the build reports what it reached and why, with the 25 slowest tests, read from the two records, and changes nothing else. (Not run by the build: in two hours of looks no moment without another project's gate came, with five builds on the laptop. Under that load four workers took 825 to 936 seconds for the server's tests where one after another took 2,621 to 2,941. The founder's session runs this criterion when the laptop is quiet and records the time in the progress file; the piece was merged without it, by the founder's session's decision of 2026-11-28.)
- **G1-14.** A pair of gates. `make check` with the default in both worktrees at the same commit, started within a minute of each other. Both exit 0. The progress file holds both wall times, both server's times and the memory of both projects together, sampled as in G1-2.
- **G1-15.** The production image. `make check-prod` exits 0 on the last commit, with the lines it has on `main`: the lock is an input of that image, which must still hold no pytest.
- **G1-16.** The rows. The progress file holds the text proposed for the rows of `make test` and `make check`, with the four sentences of "The rest of `make check`, and `CLAUDE.md`".
- **G1-17.** The scope. `git diff --stat <base>` names only the paths of "Shared files this piece may change", and in the thirteen files of the table it adds the marker, its comment, and `import pytest` where a file lacks it, and nothing else.
- **G1-18.** One kind in a file. No test file holds both a test that pytest-django orders among the rolled-back tests and a test it orders after them, one that commits. A test in `test_gate.py` holds it from the collection, which a second hook of `server/conftest.py` keeps before `-m` or `-k` takes any test out. Side by side a worker runs each file whole and in the order collected, so what the order one after another gives, that no rolled-back test follows a test that commits in the same database, holds only while no file mixes the two kinds. (Added 2026-11-28, during the build, which found that today's order is not file by file.)

## Testing Plan

Four tests, in a new file `server/homeagent/tests/test_gate.py`, for G1-5, G1-6, G1-7 and G1-8. Each carries `protects=`, `fails_when=` and `no_claim=`. The first runs in one worker in a run, the one that is handed the file, and says so in `no_claim`.

Deliberate breaks, one at a time, each restored, with what caught it; a break nothing catches gets a check. Each of these is tried with the one test or the script alone, not with a run of the suite:

- the hook taken out of `server/conftest.py`; only `default` pointed and `owner` left; the environment's name not set (the first test, run in a worker, and for the first break the guard);
- the loop that switches autovacuum off taken out of the script (step 4 of the script);
- one copy fewer than workers (the worker without a database);
- the comparison with N, or the rule against a test case that is there twice, taken out of the count (the second test);
- the second phase, `--no-loadscope-reorder`, a `--junitxml` or the count's call taken out of the script; `-x` added to a line; `addopts` added to the configuration (the third test);
- a marker with no comment; a marker written `mark.serial`; the marker taken off one test of the table; a new file that imports `_held_then_second` and holds an unmarked test (the fourth test).

The runs of the suite are these, about twelve: one with `JOBS=1`; six side by side for G1-2, G1-13, G1-14 and G1-11, one of them at 2; the four of G1-9, of which (d) ends at once; and one for G1-10. Then `make check-prod`.

## Shared files this piece may change

| Path | What changes |
|---|---|
| `Makefile` | the target `test`: its default `JOBS`, the argument of `scripts/test_db.sh`, and the server's line, which with `JOBS=1` is today's. The comment above it. No other target |
| `scripts/test_db.sh` | the argument, the drop of old copies, the copies, the check, the line for a session that is in the way |
| `scripts/test_server.sh` | new: the five steps, and nothing else |
| `server/conftest.py` | the hook, the guard, the docstring. Nothing of `build_company` or `two_companies` |
| `server/pyproject.toml`, `server/uv.lock` | `pytest-xdist` in the `dev` group, the marker, the two packages in the lock |
| `server/homeagent/tests/test_gate.py`, `server/homeagent/tests/gate_count.py` | new: the four tests, and the count |
| the thirteen files of "The tests marked in advance" | the marker and its comment on the twenty test functions, `import pytest` in the five files that lack it, and nothing else |
| any other test file under a `tests/` folder of `server/` | only to make a test safe side by side or to mark it, by rules 2 to 4 |
| `docs/progress/g1-gate.md`, `docs/decision-logs/0051-g1-choices.md` | new, the build's own |

Not changed: anything under a product module outside its `tests/` folder, `server/homeagent/settings.py` among it; every migration; `server/actions/`, `server/tenancy/`, `db/`; both Dockerfiles and every Compose file; `web/`; the other scripts; every spec; `CLAUDE.md`. No `pytest.ini` is added. If one of these seems to need a change, the build stops and asks.

## Rules for this piece

1. No test is weakened, skipped, removed or run again after it failed. No assertion, expected value, count or time limit of a test is changed. No plugin or option that reruns, reorders, selects or stops is added, with one exception: `--no-loadscope-reorder`, which keeps xdist from reordering.
2. Safe before marked. A test file is changed only where a test writes or what it names, the order of its parametrized values, or how a fixture sets up, and never in what it asserts. Each change is listed in the progress file with its file, line and reason.
3. The tests of "The tests marked in advance" are marked `serial`. Any other test is marked only when rule 2 cannot make it safe, with its reason in the comment above it. Every marked test is listed in the progress file.
4. A test that fails once, in any run of this piece, is a finding. The build records the test, the run, the worker and the failure, finds the cause, and makes the test safe or marks it. It does not run again to see whether the failure goes away. A cause that is not found is reported and the build stops.
5. No product code changes. If the tests can run side by side only with one, the build stops and reports.
6. A claim of "What the design rests on" that proves false stops the build, which reports it.
7. No model is called. Every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell.
8. Compose commands run in the piece's two projects and the first one's `-prod` project only. In the second worktree the build checks a commit out and runs the gate, and nothing else. The moment of G1-13 is asked of the founder's session.
9. `CLAUDE.md` and every spec are the founder's.
10. Choices this spec leaves open go in `docs/decision-logs/0051-g1-choices.md`. Progress goes in `docs/progress/g1-gate.md`: what Docker is given, the memory and the default; each criterion's commands and what they printed; the times; every test changed or marked; the breaks; what was found for the seven claims; and the text proposed for `CLAUDE.md`.

## Known limits accepted for this piece

- The count holds the tests that passed to the tests collected on every side-by-side run. It takes N from pytest's own collection, and it is not made on a `JOBS=1` run, which has no worker to lose.
- A marked test runs after all the others, on `homeagent_test`, and no longer in its file's place. Between the two phases nothing is rebuilt, which is today's state: a test that commits leaves its rows.
- A new test that starts a race of its own, with a helper and a constant of its own, is not found by the test of G1-8. Only a reader holds it to the marker.
- A time limit that load breaks, of 10 or 30 seconds in the tests with threads or of 200 ms in two Hypothesis files, fails loudly, and may do so once in many runs. It is handled by rule 4, by whoever sees it.
- A file is the unit, so the longest file is a floor, and no file is split. With the files in today's order the largest is not handed out first, which may cost time.
- Each worker that needs the full world makes and holds its own, where one process held one. Memory is sampled, not bounded: the build stops and reports when a run at 4 reads more than half of what Docker is given, which was 7.7 GiB on 2026-11-28. A worker the kernel kills fails the gate.
- The time before is taken from the record, and its lower pair is the founder's session's and in no progress file.
- Side by side, pytest shows no output of a test as it runs, and `-s` and `--pdb` do not work. A test is debugged with `JOBS=1`.
- The workers share `server/.pytest_cache` and `server/.hypothesis`.
- The copies stay in the volume until the next `make test` or `make reset`. A session an earlier run left in one stops the next run, which says so and ends no session itself.
- A test that reads the day's date is as it was: this piece does nothing for a run that crosses midnight.
- Two side-by-side gates at once run 8 workers and two Postgres servers on 12 processors. That is measured once, in G1-14.

## Rollback Plan

Revert the merge: the gate runs one after another again, and the markers go with it. Short of that, `make check JOBS=1` is that gate with no revert. After a revert the copies stay in the volume until `make reset`, and harm nothing.

## Effort Estimate

Six to seven hours. The scripts, the hook, the count, the four tests, the twenty markers and the small breaks take three to four. The runs take about three hours of the laptop: 35 minutes for the one run with `JOBS=1`, about 20 for the one at 2, and about ten at 4, most of them of 10 to 15 minutes. Only the gate of G1-13, about 20 minutes, needs a moment with no other gate running. No paid call.

## Out of Scope

- The six scripts, Vitest and the Playwright tests side by side, and anything else that would lower the floor.
- Making a single test faster, `two_companies` among them, and splitting a test file.
- Another machine for the gate, and any setting of Docker.
- A random order of tests, coverage, and a time limit for the whole run.
- Any change to decision log `0034`: autovacuum stays off in the test database and in its copies.
- `make check-years` and the two targets that prepare an eval, which keep their own `JOBS`.

## Related

- `docs/decision-logs/0050`, `docs/decision-logs/0034`
- `docs/progress/m4-agent-4.md`, "The two gates"
- `docs/specs/m0-1-skeleton-signin-tenancy.md`, for the lock files
- `docs/specs/m4-6-2-lender-second-reply.md`, `docs/specs/c1-agents-in-view-and-small-repairs.md`, `docs/specs/m4-5-1-close-desk.md`
