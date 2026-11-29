# 0051: Choices made while building the gate piece

Date: 2026-11-28
Decided by: the implementing agent, inside the room `docs/specs/g1-server-tests-side-by-side.md` leaves. Nothing here was put to the founder item by item, but for what "After the report" says. Items 5, 10 and 21 are the ones to look at first: which failed drop gets the line about a session, what the count does not hold, and how the fifth test tells a test that commits.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### The dependency

1. **The lock was written in a one-off container of the `tools` service**: `docker compose run --rm --no-deps tools sh -c 'env -u UV_FROZEN -u UV_NO_SYNC uv lock'`. The spec asks for a one-off container with the uv version `server/Dockerfile` pins and points at the `docker run` of M0. The `tools` image is built from that Dockerfile, so it holds that uv, 0.9.30, and the command runs in a Compose service, as every Python command of the project does. The image sets `UV_FROZEN=1`, under which `uv lock` only looks whether a lock exists, so the two variables are taken out for that one command.
2. **No upper bound.** The lock took pytest-xdist 3.8.0 and execnet 2.1.2, whose files were uploaded on 2025-07-01 and 2025-11-12, before 2026-11-14.

### `scripts/test_db.sh`

3. **More than one argument is refused**, like an argument that is not one of the eight strings, with exit 2 and before anything is changed.
4. **The six figures are read from the catalogs of each database as the owner role.** The tables are those of `public` that `pg_tables` lists, which is what the loop of decision log `0034` walks. The policies and the triggers are those of these tables, and the grants are the entries of their access lists that name `homeagent_app`, one for each privilege. On the base they are 57 tables, 46 with forced row-level security, 47 policies, 61 triggers and 166 grants.
5. **The line about a session follows a refused drop of a copy and a refused copy, and not a refused drop of `homeagent_test`.** The spec keeps lines 9 to 31 of the script unchanged, and the drop of `homeagent_test` is line 9. So a session an interrupted run left in `homeagent_test` itself stops the next run with Postgres's message alone, as it does today; that was tried by command, and is among the findings of the progress file. The line is printed when Postgres's message holds "is being accessed by other users", which is what it says for a drop and for a copy alike; the words are the server's, in the language of the cluster, which the image sets up in English. A drop or a copy refused for another reason ends the script with Postgres's message and without the line.
6. **The seconds are whole seconds**, from `date +%s`, and are printed for one worker too, where no copy is made and the check reads `homeagent_test` alone.

### `scripts/test_server.sh`

7. **It refuses an argument that is not one of `2` to `8`.** The `Makefile` never calls it with another, since `scripts/test_db.sh` has refused it first.
8. **The seconds are printed by a trap on exit**, so that the count is the script's last command and the seconds are still its last line, after a failure as well. "The script works out no number itself" is read as no number of tests: the script holds no tool that counts, and its one sum is that of the seconds. The test of G1-7 holds both.
9. **The collection's output is shown only when the collection failed.** It is some two thousand lines, and it is kept in `/repo/var/test-server/collected.txt` either way. The three paths are written out in every line that names them, with no variable, so that the test of G1-7 reads them as they are.

### The count

10. **The count holds numbers and names, and not ids.** It holds the lines of the collection to pytest's own line, the test cases of the two records to that number, and each test case to being there once, by its class name and its name, as the spec has it. It does not compare the names of the test cases with the ids of the collection: pytest writes the two in different forms, and a wrong comparison would fail a good run. A line names a test when it is a path that ends in `.py`, `::` and something more, and pytest's own line must be there exactly once.
11. **A refusal is one line on standard error**, `server tests: REFUSED: ` and the reason, with exit 1. An exit of the second phase other than 0 or 5 is refused too, though the script never hands one on.

### The tests of `test_gate.py`

12. **The marker's comment is one line**, the sentence the spec gives, which is 119 characters; ruff does not hold a comment to a length here. The test of G1-8 also takes a comment of several lines directly above the marker, whose first line begins `# serial:` with a reason: a later reason may need more room.
13. **"Every test function of a file" is read as the file.** A file under a `tests/` folder that names the constant or one of the six helpers has every test function marked, but for the four the test names. The four are held to being tests of those files, and not to being unmarked: rule 4 may yet mark one. The functions and their decorators are read from the file's text with `ast`, and nothing is imported. The test reads `test_gate.py` too for the way a marker is written, and leaves that one file out where it looks for the constant and the helpers, since it must name them.
14. **No check was added for the order in which a worker runs its tests, at first.** The build found that what keeps a rolled-back test from meeting committed rows is a property of the suite as it is today, which no test held: see "Where the code differs from the spec's Current State" in `docs/progress/g1-gate.md`. A fifth test would hold it, and the spec named four, so it was put to the founder's session, which then added it: items 20 to 22.
15. **The test of G1-7 holds the server's line of the `Makefile` whole**, so that the line `JOBS=1` runs stays today's, and compares the options of the three lines of the script word for word and in their order. It also refuses a `pytest.ini`, `.pytest.ini`, `tox.ini` and `setup.cfg` in `server/` and in the top folder, any of which could hold `addopts`. It does not look at `PYTEST_ADDOPTS` in the environment, and says so.

### `server/conftest.py` and the `Makefile`

16. **One function says which database a process must use**, and the hook and the guard both ask it. A `PYTEST_XDIST_WORKER` that is set and is not `gw` and digits, the empty string among them, is refused.
17. **The default is a variable of the target**, `test: JOBS ?= 4`, as the three other targets have theirs. `make check JOBS=6` reaches `make test` because make hands a variable of its command line to a make it starts, so the target `check` is not changed. A `JOBS` of the environment counts too, as it does for the other three. The choice between `uv run pytest` and the script is made by `$(if $(filter 1,$(JOBS)),…)` inside the server's line, so that the `Makefile` names `uv run pytest` once.

### The runs

18. **The temporary changes of G1-9 are hooks added to `server/conftest.py`**, and no test file is touched for them: a hook fails the first test of each worker, fails one marked test, ends a worker at one test, or ends a worker when its collection is done. None was committed.
19. **Memory is the sum over the running containers of the project**, found by the label Compose gives them, read with `docker stats --no-stream` every 10 seconds: the database, the `tools` container of the run, and any other of the project that is up.

### After the report

The founder's session read the build's report and decided: the default stays 4; G1-13 is the founder's session's to run when the laptop is quiet; a fifth test is added, with the criterion G1-18; `--strict-markers` goes on the collection line; and the line about a session is left as item 5 has it. These are the builder's choices inside those decisions.

20. **The fifth test reads the collection from a second hook in `server/conftest.py`.** `pytest_collection_modifyitems`, tried first, keeps every test the process collected, before `-m` or `-k` takes any out. So the test sees the tests marked `serial` in the side-by-side phase too, where they are deselected, and gives one answer side by side and with `JOBS=1`. With the session's own list of tests it would have let a file through side by side that it refused one after another.
21. **A test that commits is one that asks for `django_db_blocker` and that pytest-django orders after the rolled-back tests**, or one whose transaction is real. "Asks for" is the test function's arguments and its `usefixtures` marks, followed through the fixtures they name. `fixturenames` cannot tell it: it holds the blocker for every test, since a fixture of pytest-django's own that every test is given, `_django_setup_unittest`, takes it. The fixtures are followed with pytest's fixture manager, `session._fixturemanager`, a private name in pytest 9.2.0; a later pytest that renames it fails the test loudly, and does not pass it.
22. **A test that asks for the blocker is taken to commit, whatever it does with it.** One test asks for it only to shut the database. That errs toward refusing a file, never toward letting one through.
23. **pytest-django's rule for a rolled-back test is written out again in the test**, from the mark and the fixtures, and not asked of pytest-django: the function that reads the mark is not among what its typed module exports, and no suppression is added to import it.
24. **The collection's output is still shown whole when the collection fails**: some two thousand lines, with the error at their end, as item 9 has it.
