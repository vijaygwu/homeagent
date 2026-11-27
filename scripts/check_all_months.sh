#!/bin/sh
# The check of all 24 months (L9-20a and L9-21 of
# docs/specs/m1-9-year-end.md). Run by `make check-years`, which sets SCALE
# (`full` or `small`) and JOBS, on the host, like the Makefile, and stops at
# the first failing command. It is not part of `make check`.
#
# It starts from nothing: the development database of this Compose project
# is discarded, and the world for seed 1 at that scale is generated and
# loaded. Then every association is taken through both years of its
# events by `manage.py prove_years`, JOBS shards side by side, each in a
# process of its own: 2025 is replayed and its budget adopted, and each of
# its months is reconciled, closed and verified against the two oracles;
# 2026 is opened, its budget adopted and its events replayed; 2025 is
# closed and its year end verified; each month of 2026 is reconciled,
# closed and verified; and 2027 is opened and 2026 closed and verified.
# The summary then adds up what the shards wrote and holds it against
# world.json, events.jsonl and the database, read anew. The last line runs
# one association a second time, which must change nothing in the books:
# it executes the two matchings of each month again, which match nothing,
# and no other command.
#
# It leaves the stack running with every month of every association of
# that world closed. It calls no model and needs no API key.
#
# protects=every association of the made-up company closes all 24 months
# and both fiscal years, with the books, the bank's side, the four
# statements and both year ends agreeing with two independent calculations
# to the cent, and a second run changes nothing in the books;
# fails_when=a step of any association ends in anything but `executed`, a
# check of any month or year end does not hold, an association, a month, a
# year, a statement or a check is missing from the files or from the
# database, the replays executed another number of commands than the world
# has money events, or the second run executes a command other than a
# matching that matches nothing;
# no_claim=the commands and the oracles read the same two files,
# world.json and events.jsonl, so the proof says nothing about whether the
# files themselves are right; seed 1; timing is for the founder's laptop
# only.
set -eu
cd "$(dirname "$0")/.."
D=var/world/seed-1-"$SCALE"
make reset
make up
make world SEED=1 SCALE="$SCALE"
make load-world SEED=1 SCALE="$SCALE"
rm -rf "$D"/years
seq 1 "$JOBS" | xargs -P "$JOBS" -I{} docker compose run --rm -T server uv run manage.py prove_years --dir /repo/"$D" --shard {}/"$JOBS"
docker compose run --rm server uv run manage.py prove_years --dir /repo/"$D" --summary "$JOBS"
docker compose run --rm server uv run manage.py prove_years --dir /repo/"$D" --association assoc-002 --expect-replay
