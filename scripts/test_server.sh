#!/bin/sh
# Runs in the tools container, in place of `uv run pytest`, when `make test`
# has JOBS above 1 (docs/specs/g1-server-tests-side-by-side.md). Its one
# argument is the number of workers, 2 to 8. It runs the server's tests in
# two phases and counts them:
#
# 1. removes what an earlier run left in /repo/var/test-server/;
# 2. collects the tests, and keeps pytest's output there; a marker that is
#    not registered ends the script here;
# 3. runs every test that is not marked `serial` in that many workers of
#    pytest-xdist, each on its own copy of the test database, which
#    scripts/test_db.sh has made: a file's tests stay in one worker, the
#    files are handed out in the order collected, and a worker that dies is
#    not replaced;
# 4. runs the tests marked `serial` one after another, on homeagent_test;
# 5. holds the two records to the collection, with
#    server/homeagent/tests/gate_count.py: every test that was collected
#    passed in one of the two phases, once, and none failed or was skipped.
#
# No test is run twice, no failure is run again, and no other option
# selects, orders or stops: server/homeagent/tests/test_gate.py reads the
# three lines below that run pytest. This script works no number of tests
# out itself. The count is its last command, and the last line it prints is
# the seconds it took.
set -eu

JOBS="${1-}"
case "$JOBS" in
  2|3|4|5|6|7|8) ;;
  *)
    echo "test_server: the number of workers must be one of 2 to 8, not '$JOBS'" >&2
    exit 2
    ;;
esac

started="$(date +%s)"
trap 'echo "test_server: $(($(date +%s) - started)) seconds"' EXIT
cd /repo/server

# 1. What an earlier run left.
mkdir -p /repo/var/test-server
rm -f /repo/var/test-server/collected.txt /repo/var/test-server/side-by-side.xml /repo/var/test-server/serial.xml

# 2. The collection. Its output is kept, and shown only where it failed.
uv run pytest --collect-only -q --strict-markers >/repo/var/test-server/collected.txt || {
  status=$?
  cat /repo/var/test-server/collected.txt
  exit "$status"
}

# 3. Side by side. A failure ends the script here.
uv run pytest -n "$JOBS" --dist loadfile --no-loadscope-reorder --max-worker-restart 0 --strict-markers -m "not serial" --junitxml=/repo/var/test-server/side-by-side.xml

# 4. One after another. pytest exits 5 when it has no test to run.
serial=0
uv run pytest --strict-markers -m serial --junitxml=/repo/var/test-server/serial.xml || serial=$?
case "$serial" in
  0) ;;
  5) echo "no test is marked serial" ;;
  *) exit "$serial" ;;
esac

# 5. The count.
uv run python -m homeagent.tests.gate_count /repo/var/test-server/collected.txt /repo/var/test-server/side-by-side.xml /repo/var/test-server/serial.xml "$serial"
