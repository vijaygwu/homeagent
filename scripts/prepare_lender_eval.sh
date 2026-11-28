#!/bin/sh
# The preparation of the books for the lender questionnaire agent's eval
# ("Preparing the books for the eval" in
# docs/specs/m4-6-lender-questionnaire.md). Run by `make
# prepare-lender-eval`, which sets JOBS, on the host, like the Makefile, and
# stops at the first failing command. It is not part of `make check`. It
# calls no model and needs no API key.
#
# The golden set is as of the end of June 2025. So the first line wipes the
# development database of this Compose project and loads the world for seed
# 1 at full scale afresh, which is needed: a database left by `make check`
# holds a bill the browser test paid, and its books no longer follow the
# world's events. The second and the third write and record every
# association's governing documents. The fourth takes every association
# through June 2025 with `manage.py prepare_lender_eval`, JOBS shards side
# by side, each in a process of its own: its events are replayed through
# 2025-06-30, the world's budget for 2025 is adopted, and each month from
# January to June is reconciled and closed. The last writes the golden set
# beside the world, and exits 1 unless the file is the pinned one.
#
# It leaves the stack running with January to June 2025 of every
# association of that world closed, and its documents recorded.
#
# protects=the eval of the lender questionnaire agent runs on books that
# are what a replay of the world's events gives, closed through June 2025
# for all 50 associations, with their documents recorded and the pinned
# golden file beside them;
# fails_when=the world does not load, a document is refused, a command of
# any association's preparation does not end executed, or the golden file
# is not the pinned one;
# no_claim=it checks only that each command ended executed, and proves no
# month: `make check-years` does that; seed 1, full scale; timing is for
# the founder's laptop only.
set -eu
cd "$(dirname "$0")/.."

scripts/check_full_world.sh
make documents SEED=1 SCALE=full
make load-documents SEED=1 SCALE=full
seq 1 "$JOBS" | xargs -P "$JOBS" -I{} docker compose run --rm -T server uv run manage.py prepare_lender_eval --dir /repo/var/world/seed-1-full --shard {}/"$JOBS"
docker compose run --rm server uv run manage.py build_lender_golden_set --dir /repo/var/world/seed-1-full
