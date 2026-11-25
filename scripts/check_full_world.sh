#!/bin/sh
# The full-scale check (C3-10). Runs on the host, like the Makefile, and
# stops at the first failing command. It wipes the development database,
# which holds synthetic data only.
#
# protects=the full world loads completely, in time, and reloads without change;
# fails_when=counts differ, the first load takes 300 seconds or more, or the
# second load executes a command;
# no_claim=timing is for the founder's laptop only.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full

make reset
make up
make world SEED=1 SCALE=full
make load-world SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_world --dir "$WORLD" --max-seconds 300
make load-world SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_world --dir "$WORLD" --expect-replay
