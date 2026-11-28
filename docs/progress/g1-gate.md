# Gate piece 1: the server's tests side by side, progress

Spec: `docs/specs/g1-server-tests-side-by-side.md`. Branch: `g1-server-tests-side-by-side`, cut from `main` at `e2a9519`, which is "the base" below. Built in one run by one agent, in its own worktree, `homeagent-g1`, with the Compose project `homeagent-g1`, and with a second worktree, `homeagent-g1-b`, for the paired gates of G1-14 alone. No other checkout was read, neither `.env` was changed or printed, and no model was called: `ANTHROPIC_API_KEY` was exported empty in the shell of every command. Choices the spec left open are in `docs/decision-logs/0051-g1-choices.md`.

## Steps

- 2026-11-28: Read the brief, `CLAUDE.md`, the spec, decision logs `0050` and `0034`, rules 1 to 6 and the conventions of `docs/specs/m0-foundations.md`, the rules of `docs/specs/m1-ledger.md`, and the code the spec names: the `Makefile`, `scripts/test_db.sh`, `docker-compose.yml`, `server/pyproject.toml`, `server/uv.lock`, `server/conftest.py`, `server/homeagent/settings.py`, `db/init/00-roles.sh`, `db/privileges.sql`, both Dockerfiles, `scripts/check_prod.sh`, and the thirteen test files with `server/ledger/tests/closing.py`.
- 2026-11-28: On the base, before any change: `make -n test` and `uv run pytest --collect-only -q` were kept, for G1-3. The base collects 2,030 tests.
- 2026-11-28: The table of "The tests marked in advance" was confirmed by search before anything was marked: see "The tests marked `serial`". No difference.
- 2026-11-28: The dependency (`ff54388`), `scripts/test_db.sh` (`9edd9fa`), the hook and the guard (`9c11044`), the twenty markers (`eed9d0f`), and the `Makefile`, `scripts/test_server.sh`, the count and the four tests (`313d784`).
- 2026-11-28: Claim 6 was shown by hand on `tenancy` and `accounts`. It holds as worded, and it showed that today's order is not file by file: see "Where the code differs from the spec's Current State".
- 2026-11-28: The deliberate breaks that need no run of the suite: 35, each restored, each caught. See "The deliberate breaks".
- 2026-11-28: The first run of the whole suite side by side, `make test JOBS=4`, started 14:44:21 with the code of `313d784`: exit 0 in 890 seconds, `2006 passed in 807.93s` in 4 workers, `28 passed, 2006 deselected in 44.90s` one after another, `server tests: 2034 collected, 2006 passed side by side, 28 passed one after another`, the copies in 1 second and `scripts/test_server.sh` in 861. The memory of the project's containers, sampled 88 times, read 2,284 MiB at its highest, of the 7,934 MiB Docker is given: under half, so the build went on. Two other projects ran their own server tests on the laptop for the whole of it.

The sections below are filled as the runs are made.
