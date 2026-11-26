#!/bin/sh
# The month-close check (L4-15, L4-16, L6-19, L7-20). Runs on the host, like
# the Makefile, after scripts/check_full_world.sh has loaded the full world,
# and stops at the first failing command. January 2025 of `assoc-001` is
# replayed, its two bank accounts are reconciled, the month is closed and
# verified; then February, on top of January; then both again, which must
# change nothing in the books. The two flags of verify_ledger do the
# checking of replay-report.json inside the container, so this script reads
# no JSON.
#
# protects=one full-scale association closes two months with both bank
# accounts reconciled and agrees with the oracle to the cent;
# fails_when=any account or reconciliation figure differs, a check fails, a
# first replay takes 30 seconds or more, or the last pass executes a
# command;
# no_claim=`assoc-001`, seed 1; timing is for the founder's laptop only.
set -eu
cd "$(dirname "$0")/.."

make replay ASSOC=assoc-001 THROUGH=2025-01-31 SEED=1 SCALE=full
docker compose run --rm server uv run manage.py reconcile_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01
docker compose run --rm server uv run manage.py close_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01
docker compose run --rm server uv run manage.py verify_ledger --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01 --max-seconds 30
make replay ASSOC=assoc-001 THROUGH=2025-02-28 SEED=1 SCALE=full
docker compose run --rm server uv run manage.py reconcile_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-02
docker compose run --rm server uv run manage.py close_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-02
docker compose run --rm server uv run manage.py verify_ledger --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-02 --max-seconds 30
make replay ASSOC=assoc-001 THROUGH=2025-02-28 SEED=1 SCALE=full
docker compose run --rm server uv run manage.py reconcile_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01
docker compose run --rm server uv run manage.py reconcile_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-02
docker compose run --rm server uv run manage.py close_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01
docker compose run --rm server uv run manage.py close_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-02
docker compose run --rm server uv run manage.py verify_ledger --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01 --expect-replay
docker compose run --rm server uv run manage.py verify_ledger --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-02 --expect-replay
