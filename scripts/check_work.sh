#!/bin/sh
# The check of the work that starts by itself
# (docs/specs/s2-work-on-temporal.md, criteria 8 and 21). Runs on the
# host, like the Makefile, on the line of `make check` after
# scripts/check_full_world.sh, when the world is loaded and the company
# holds no invoice email, and stops at the first failing command. It calls
# no model and needs no API key. It stands there and not at the gate's
# end, so that the gate's later lines, which six tests of the screens
# hold, are as they were.
#
# It starts the two services of the profile `work`, Temporal's server for
# development and the worker, with a worker that has nothing to do: the
# stand-in and the invoice agent alone, on a company with no email. A
# worker with work to do would change what the gate's later scripts and
# browser files expect to find. In order: the project has no container of
# either service, and the company's audit entries are counted; `make work`
# starts both; within two minutes the worker's log holds the line it
# starts with and the invoice agent's line for nothing to do; within a
# minute Temporal's own CLI, in the server's container, says that the
# company's schedule is there and that a pass has completed; the worker is
# stopped with the first line of `make work-stop`, its container ended
# with 0, and its log's last line says after how many passes it stopped;
# within thirty seconds the CLI says that no schedule is there and that no
# workflow runs, since the server's list can lag behind a pass that has
# just ended; the server is stopped and both containers are removed with
# the other two lines; and the audit entries are as many as before, and no
# container of either service is left. What `make check` leaves is what
# it left.
#
# Where the check ends otherwise than well once it has started the two
# services, at any line, it shows the worker's log and stops both with
# the three lines of `make work-stop`, each tried whatever became of the
# one before: a gate that failed leaves no worker and no server running.
#
# protects=the worker runs in its container as the Compose file and the
# Makefile start it, carries out a pass the schedule started, is stopped
# by a stop of its container, ends well and leaves nothing that runs, and
# a worker with nothing to do changes nothing in the database;
# fails_when=a container of either service is there before or after, the
# containers cannot be listed, the worker does not print its two lines,
# the schedule is not made or no pass completes, the stopped container's
# exit is not 0 or its last line is another, a schedule or a running
# workflow is left on the server, or the company's audit entries are not
# as many as before;
# no_claim=one agent with nothing to do and the stand-in: that the agents'
# commands are called with what waits, and what a stop leaves where a
# command runs, is the server tests'; nothing here calls a model.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
COUNT="from pathlib import Path; from world.demo import audit_entry_count; print('audit entries:', audit_entry_count(Path('$WORLD')))"
COMPANY="from pathlib import Path; from agents.lender_eval import company_of; print('company:', company_of(Path('$WORLD')).id)"
WORK="docker compose --profile work"

audit_entries() {
  docker compose run --rm -T server uv run manage.py shell -c "$COUNT" | grep '^audit entries:'
}
# The containers of the two services, running or not. Its output is taken
# with its exit: a listing that failed is no listing of none.
containers() {
  $WORK ps -aq worker temporal
}
# Temporal's own CLI, in the server's container.
temporal() {
  $WORK exec -T temporal temporal "$@" --address 127.0.0.1:7233
}
worker_log() {
  $WORK logs --no-log-prefix worker 2>&1
}
# Wait until a condition holds, asking every two seconds, at most so many
# seconds; where it does not, say what was waited for.
wait_for() {
  limit="$1"
  what="$2"
  shift 2
  waited=0
  until "$@"; do
    if [ "$waited" -ge "$limit" ]; then
      echo "check_work: not within $limit seconds: $what" >&2
      exit 1
    fi
    sleep 2
    waited=$((waited + 2))
  done
}

# However the check ends once it has started the two services: where it
# ends otherwise than well, the worker's log, and then the three lines of
# `make work-stop`, each tried whatever became of the one before.
started=0
stop_what_was_started() {
  status=$?
  trap - EXIT
  if [ "$status" -ne 0 ] && [ "$started" -eq 1 ]; then
    echo "check_work: failed with exit $status: the worker's log follows, and both services are stopped" >&2
    worker_log >&2 || true
    $WORK stop worker || true
    $WORK stop temporal || true
    $WORK rm -f worker temporal || true
  fi
  exit "$status"
}
trap stop_what_was_started EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# 1. No container of either service, and the audit entries as they are.
there=$(containers) || {
  echo "check_work: the containers of worker and of temporal could not be listed" >&2
  exit 1
}
if [ -n "$there" ]; then
  echo "check_work: a container of worker or of temporal is there before the check" >&2
  exit 1
fi
before=$(audit_entries)
company=$(docker compose run --rm -T server uv run manage.py shell -c "$COMPANY" | sed -n 's/^company: //p')
if [ -z "$company" ]; then
  echo "check_work: $WORLD names no company; run scripts/check_full_world.sh first" >&2
  exit 1
fi

# 2. Both services, with a worker that has nothing to do. From here on a
# failing exit stops what was started.
started=1
make work WORK_ARGS="--model stand-in --agents invoice"

# 3. The line the worker starts with, and the invoice agent's line for
# nothing to do.
first="work: company $company; agents invoice; model stand-in; every 15 seconds"
worker_container=$($WORK ps -aq worker)
if [ -z "$worker_container" ]; then
  echo "check_work: make work left no container of worker" >&2
  exit 1
fi
said_both() {
  # A worker that has ended already will say nothing more.
  if [ "$(docker inspect -f '{{.State.Status}}' "$worker_container")" != "running" ]; then
    echo "check_work: the worker's container is not running" >&2
    exit 1
  fi
  log=$(worker_log) || return 1
  printf '%s\n' "$log" | grep -qxF "$first" &&
    printf '%s\n' "$log" | grep -qxF "work: invoice: no email to code"
}
wait_for 120 "the worker's log holds the line it starts with and the invoice agent's line" said_both

# 4. The schedule is there, and a pass has completed.
a_pass_completed() {
  temporal schedule describe --schedule-id "work-$company" >/dev/null 2>&1 || return 1
  completed=$(temporal workflow count --query "WorkflowType = 'AgentsPass' AND ExecutionStatus = 'Completed'" 2>/dev/null) || return 1
  [ "$completed" != "Total: 0" ] && [ "${completed#Total: }" != "$completed" ]
}
wait_for 60 "Temporal holds the schedule work-$company and a completed pass" a_pass_completed

# 5. The stop, with the first line of `make work-stop`: the container
# ended with 0, and its last line says after how many passes.
$WORK stop worker
ended=$(docker inspect -f '{{.State.Status}} {{.State.ExitCode}}' "$worker_container")
if [ "$ended" != "exited 0" ]; then
  echo "check_work: the worker's container is '$ended' after the stop, not 'exited 0'" >&2
  exit 1
fi
last=$(worker_log | tail -n 1)
passes=$(printf '%s\n' "$last" | sed -n 's/^work: stopped after \([1-9][0-9]*\) passes$/\1/p')
if [ -z "$passes" ]; then
  echo "check_work: the worker's last line is '$last', not 'work: stopped after <n> passes' with a pass or more" >&2
  exit 1
fi

# 6. No schedule is there and no workflow runs, once the server's list has
# caught up.
nothing_runs() {
  if temporal schedule describe --schedule-id "work-$company" >/dev/null 2>&1; then
    return 1
  fi
  schedules=$(temporal schedule list 2>/dev/null) || return 1
  if printf '%s\n' "$schedules" | grep -q "work-"; then
    return 1
  fi
  running=$(temporal workflow count --query "ExecutionStatus = 'Running'" 2>/dev/null) || return 1
  [ "$running" = "Total: 0" ]
}
wait_for 30 "Temporal holds no schedule and no running workflow" nothing_runs

# 7. The server is stopped and both containers removed, with the other two
# lines of `make work-stop`.
$WORK stop temporal
$WORK rm -f worker temporal

# 8. Nothing was written, and nothing is left.
after=$(audit_entries)
if [ "$before" != "$after" ]; then
  echo "check_work: the worker wrote to the audit log: $before before it, $after after it" >&2
  exit 1
fi
left=$(containers) || {
  echo "check_work: the containers of worker and of temporal could not be listed" >&2
  exit 1
}
if [ -n "$left" ]; then
  echo "check_work: a container of worker or of temporal is left after the check" >&2
  exit 1
fi
echo "check_work: the worker carried out $passes passes with nothing to do, stopped with exit 0 and left no schedule, no workflow, no container and no audit entry"
