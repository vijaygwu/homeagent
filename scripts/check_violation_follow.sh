#!/bin/sh
# The check of a violation that is followed
# (docs/specs/s3-a-violation-followed.md, "The gate", criterion 18). Runs
# on the host, like the Makefile, on the line of `make check` after the
# Owner reply agent's browser run and before the violations' own browser
# file, on what the lines before it left, and stops at the first failing
# command. It calls no model and needs no API key.
#
# It starts the two services of the profile `work` with a worker that
# follows the violations of the loaded world: the stand-in and the
# invoice agent alone, as scripts/check_work.sh has it, so that no
# agent's command has anything to do, and a look every five seconds. In
# order: the project has no container of either service; one call of
# `manage.py shell` reads from the database how many violations are to
# follow, which of them a look gives `seen_again` on that call's own day
# of UTC, which is the violation of the home 0032 of assoc-001 of the kind
# vehicles, and which proposals of a notice wait; at least one violation
# is `seen_again`, and that one is among them; `make work` starts both;
# within two minutes the worker's log holds the line that it follows that
# many, a line of a proposed notice for each of those violations and a
# later line `notice_waits` for each; Temporal's own CLI, in the server's
# container, says that as many workflows of the type `ViolationCourse`
# run on the company's queue as there are violations to follow; the
# database holds the proposals of a notice that waited before and one
# more for each of those violations, and no other; the worker is stopped
# with the first line of `make work-stop`, its container ended with 0,
# and its log's last line is the worker's own; the CLI says that the
# courses still run; each is ended with the CLI, with the reason
# `check_violation_follow: the gate's end`, and none runs; the server is
# stopped and both containers are removed with the other two lines; and
# no container of either service is left.
#
# Where the check ends otherwise than well once it has started the two
# services, at any line, it shows the worker's log, ends the courses it
# knows of where the server still answers, and stops both with the three
# lines of `make work-stop`, each tried whatever became of the one
# before: a gate that failed leaves no worker and no server running.
#
# What it leaves: a proposed notice for each violation the look gave
# `seen_again`, each waiting for a person, and nothing that runs. The
# browser file after it approves the one of the home 0032.
#
# protects=the worker in its container follows the violations of the
# loaded world as the Compose file and the Makefile start it: a course
# for each, a notice proposed where the condition was seen again after
# its day, nothing proposed twice, a stop that ends well and leaves the
# courses, and a gate that ends with no worker, no server and no course;
# fails_when=a container of either service is there before or after, the
# containers cannot be listed, no violation is `seen_again` or the one of
# the home 0032 is not among them, the worker does not print its lines,
# the courses that run are not as many as the violations to follow, the
# proposals that wait are not those of before and one for each of those
# violations, the stopped container's exit is not 0 or its last line is
# another, a course ended with the worker, or a workflow still runs after
# the courses were ended;
# no_claim=a look every five seconds and a notice proposed at any hour,
# as `--look-every` has it: the timer of days, the hours and what a
# course does after a person decides are the server tests'; nothing here
# calls a model.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
WORK="docker compose --profile work"
REASON="check_violation_follow: the gate's end"

# What the database holds, by one call of `manage.py shell`: the company,
# the violations to follow, those a look gives `seen_again` on the day of
# UTC of that call's own clock, the open violation of the home 0032 of
# assoc-001 of the kind vehicles, and the violation of each proposal of a
# notice that waits. One line each.
READING="
import datetime, json
from pathlib import Path
from django.db import transaction
from actions.models import Proposal
from agents.follow import look, to_follow
from agents.lender_eval import company_of
from inspections.models import Violation, ViolationClosing
from tenancy.context import set_company
folder = Path('$WORLD')
company = company_of(folder).id
today = datetime.datetime.now(datetime.UTC).date()
print('company:', company)
for one in to_follow(company):
    print('follows:', one)
    if look(company, str(one), today).code == 'seen_again':
        print('seen again:', one)
home = json.loads((folder / 'id-map.json').read_text())['units']['unit-001-0032']
with transaction.atomic():
    set_company(company)
    closed = ViolationClosing.objects.values('violation_id')
    for one in Violation.objects.filter(unit_id=home, kind='vehicles').exclude(pk__in=closed).values_list('id', flat=True):
        print('home 0032 vehicles:', one)
    waiting = Proposal.objects.filter(command_name='make_violation_notice', status='pending')
    for payload in waiting.order_by('id').values_list('payload', flat=True):
        print('notice waits:', payload.get('violation_id'))
"

read_database() {
  docker compose run --rm -T server uv run manage.py shell -c "$READING"
}
# The values of the lines of a reading that begin with a name, one a line.
of() {
  printf '%s\n' "$1" | sed -n "s/^$2: //p"
}
# How many lines a text holds; none for an empty text.
count() {
  if [ -z "$1" ]; then
    echo 0
  else
    printf '%s\n' "$1" | wc -l | tr -d ' '
  fi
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
      echo "check_violation_follow: not within $limit seconds: $what" >&2
      exit 1
    fi
    sleep 2
    waited=$((waited + 2))
  done
}
# End the course of each violation that is followed, with the one reason.
# A course that has ended by then is no error.
end_courses() {
  for violation in $followed; do
    temporal workflow terminate --workflow-id "violation-$violation" --reason "$REASON" >/dev/null 2>&1 || true
  done
}

# However the check ends once it has started the two services: where it
# ends otherwise than well, the worker's log, the courses ended where the
# server still answers, and then the three lines of `make work-stop`,
# each tried whatever became of the one before.
started=0
followed=""
stop_what_was_started() {
  status=$?
  trap - EXIT
  if [ "$status" -ne 0 ] && [ "$started" -eq 1 ]; then
    echo "check_violation_follow: failed with exit $status: the worker's log follows, the courses are ended and both services are stopped" >&2
    worker_log >&2 || true
    $WORK stop worker || true
    end_courses || true
    $WORK stop temporal || true
    $WORK rm -f worker temporal || true
  fi
  exit "$status"
}
trap stop_what_was_started EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# 1. No container of either service.
there=$(containers) || {
  echo "check_violation_follow: the containers of worker and of temporal could not be listed" >&2
  exit 1
}
if [ -n "$there" ]; then
  echo "check_violation_follow: a container of worker or of temporal is there before the check" >&2
  exit 1
fi

# 2. What the database holds before the worker runs.
before=$(read_database)
company=$(of "$before" company)
if [ -z "$company" ]; then
  echo "check_violation_follow: $WORLD names no company; run the gate's lines before this one first" >&2
  exit 1
fi
followed=$(of "$before" follows)
seen_again=$(of "$before" "seen again")
home_0032=$(of "$before" "home 0032 vehicles")
waited_before=$(of "$before" "notice waits")
following=$(count "$followed")
if [ -z "$seen_again" ]; then
  echo "check_violation_follow: of the $following violations to follow a look gives none seen_again" >&2
  exit 1
fi
if [ "$(count "$home_0032")" != 1 ] || ! printf '%s\n' "$seen_again" | grep -qxF "$home_0032"; then
  echo "check_violation_follow: the violation of the home 0032 of assoc-001 of the kind vehicles is not among those a look gives seen_again" >&2
  exit 1
fi
proposing=$(count "$seen_again")

# 3. Both services, with a worker that follows. From here on a failing
# exit stops what was started.
started=1
make work WORK_ARGS="--model stand-in --agents invoice --look-every 5"
worker_container=$($WORK ps -aq worker)
if [ -z "$worker_container" ]; then
  echo "check_violation_follow: make work left no container of worker" >&2
  exit 1
fi

# 4. The worker says how many it follows, and for each violation that
# was seen again a line of a proposed notice and a later line that the
# notice waits.
A_PROPOSAL='notice [0-9][0-9]* proposed for [0-9-]*, to put right by [0-9-]*, proposal [0-9a-f-]*'
said_all() {
  # A worker that has ended already will say nothing more.
  if [ "$(docker inspect -f '{{.State.Status}}' "$worker_container")" != "running" ]; then
    echo "check_violation_follow: the worker's container is not running" >&2
    exit 1
  fi
  log=$(worker_log) || return 1
  printf '%s\n' "$log" | grep -qxF "work: violations: following $following" || return 1
  for violation in $seen_again; do
    proposed_at=$(printf '%s\n' "$log" | grep -nx "work: violation $violation: $A_PROPOSAL" | head -n 1 | cut -d: -f1)
    [ -n "$proposed_at" ] || return 1
    waits_at=$(printf '%s\n' "$log" | grep -nxF "work: violation $violation: notice_waits" | tail -n 1 | cut -d: -f1)
    [ -n "$waits_at" ] || return 1
    [ "$waits_at" -gt "$proposed_at" ] || return 1
  done
}
wait_for 120 "the worker's log holds that it follows $following violations, and for each of the $proposing seen again a proposed notice and then notice_waits" said_all
# A notice is proposed once for each.
log=$(worker_log)
for violation in $seen_again; do
  lines=$(printf '%s\n' "$log" | grep -cx "work: violation $violation: $A_PROPOSAL") || true
  if [ "$lines" != 1 ]; then
    echo "check_violation_follow: the worker's log holds $lines lines of a proposed notice for the violation $violation, not one" >&2
    exit 1
  fi
done

# 5. As many courses run on the company's queue as there are violations
# to follow, once the server's list has caught up.
COURSES="WorkflowType = 'ViolationCourse' AND TaskQueue = 'work-$company-violations' AND ExecutionStatus = 'Running'"
all_courses_run() {
  running=$(temporal workflow count --query "$COURSES" 2>/dev/null) || return 1
  [ "$running" = "Total: $following" ]
}
wait_for 30 "Temporal holds $following running workflows of the type ViolationCourse on the company's queue" all_courses_run

# 6. The proposals of a notice that wait: those of before, and one more
# for each violation that was seen again, and no other.
after=$(read_database)
waits_after=$(of "$after" "notice waits" | sort)
expected=$(printf '%s\n%s\n' "$waited_before" "$seen_again" | sed '/^$/d' | sort)
if [ "$waits_after" != "$expected" ]; then
  echo "check_violation_follow: the proposals of a notice that wait are not those of before and one for each violation that was seen again:" >&2
  echo "$waits_after" >&2
  exit 1
fi
if [ -n "$(of "$after" "seen again")" ]; then
  echo "check_violation_follow: a look still gives seen_again for a violation whose notice was proposed" >&2
  exit 1
fi

# 7. The stop, with the first line of `make work-stop`: the container
# ended with 0, and its last line is the worker's own.
$WORK stop worker
ended=$(docker inspect -f '{{.State.Status}} {{.State.ExitCode}}' "$worker_container")
if [ "$ended" != "exited 0" ]; then
  echo "check_violation_follow: the worker's container is '$ended' after the stop, not 'exited 0'" >&2
  exit 1
fi
last=$(worker_log | tail -n 1)
passes=$(printf '%s\n' "$last" | sed -n 's/^work: stopped after \([0-9][0-9]*\) passes$/\1/p')
if [ -z "$passes" ]; then
  echo "check_violation_follow: the worker's last line is '$last', not 'work: stopped after <n> passes'" >&2
  exit 1
fi

# 8. The courses still run: a stop ends none.
if ! all_courses_run; then
  echo "check_violation_follow: after the worker's stop Temporal does not hold $following running courses on the company's queue" >&2
  exit 1
fi

# 9. The gate ends each course, with its one reason, and none runs once
# the server's list has caught up.
for violation in $followed; do
  temporal workflow terminate --workflow-id "violation-$violation" --reason "$REASON" >/dev/null
done
nothing_runs() {
  running=$(temporal workflow count --query "ExecutionStatus = 'Running'" 2>/dev/null) || return 1
  [ "$running" = "Total: 0" ]
}
wait_for 30 "Temporal holds no running workflow" nothing_runs
if temporal schedule describe --schedule-id "work-$company" >/dev/null 2>&1; then
  echo "check_violation_follow: the company's schedule is still there after the worker's stop" >&2
  exit 1
fi

# 10. The server is stopped and both containers removed, with the other
# two lines of `make work-stop`, and none is left.
$WORK stop temporal
$WORK rm -f worker temporal
left=$(containers) || {
  echo "check_violation_follow: the containers of worker and of temporal could not be listed" >&2
  exit 1
}
if [ -n "$left" ]; then
  echo "check_violation_follow: a container of worker or of temporal is left after the check" >&2
  exit 1
fi
echo "check_violation_follow: the worker followed $following violations, proposed a notice for $proposing of them, the one of the home 0032 among them, stopped with exit 0 after $passes passes and left its courses running; the gate ended them, and no workflow and no container is left"
