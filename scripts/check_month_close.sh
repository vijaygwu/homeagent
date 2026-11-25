#!/bin/sh
# The month-close check (L4-15, L4-16). Runs on the host, like the Makefile,
# after scripts/check_full_world.sh has loaded the full world, and stops at
# the first failing command. The two flags of verify_ledger do the checking
# of replay-report.json inside the container, so this script reads no JSON.
#
# protects=one full-scale association closes one month and agrees with the
# oracle to the cent, unit by unit and vendor by vendor;
# fails_when=any account, unit, vendor or document differs, a check fails,
# the first replay takes 30 seconds or more, or the second replay executes a
# command;
# no_claim=`assoc-001`, January 2025, seed 1; timing is for the founder's
# laptop only.
set -eu
cd "$(dirname "$0")/.."

make replay ASSOC=assoc-001 THROUGH=2025-01-31 SEED=1 SCALE=full
docker compose run --rm server uv run manage.py close_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01
docker compose run --rm server uv run manage.py verify_ledger --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01 --max-seconds 30
make replay ASSOC=assoc-001 THROUGH=2025-01-31 SEED=1 SCALE=full
docker compose run --rm server uv run manage.py close_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01
docker compose run --rm server uv run manage.py verify_ledger --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01 --expect-replay
