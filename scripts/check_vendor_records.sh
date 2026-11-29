#!/bin/sh
# The vendor records check (V2-22). Runs on the host, like the Makefile,
# after scripts/check_board_report.sh and before the browser tests, on the
# full world that scripts/check_full_world.sh loaded, and stops at the
# first failing command. It calls no model and needs no API key. It needs
# no books and gives none, so the browser files still meet a world in
# which assoc-001 alone has books. The first command writes what is on
# file for every vendor beside the world, a tax form, insurance
# certificates and licenses, and exits 1 unless the file has the hash
# pinned in the code. The second records every line through the action
# layer, as the system actor. The third checks that the database holds
# exactly those rows. Then the load is run again, which must execute no
# command, and the check with it.
#
# It stands before the browser tests so that they meet the records: with
# none loaded every vendor would read "No tax form on file", on every row
# of the list and on every bill's row. With them loaded every vendor an
# earlier browser file reads is in good standing.
#
# protects=the world's vendor records are the pinned ones and are in the
# database exactly as written, once;
# fails_when=the file's hash differs, a line is refused, missing, doubled
# or altered, or the second load executes a command;
# no_claim=seed 1; the records are made up, and no taxpayer number is
# among them.
set -eu
cd "$(dirname "$0")/.."

make vendor-records SEED=1 SCALE=full
make load-vendor-records SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_vendor_records --dir /repo/var/world/seed-1-full
make load-vendor-records SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_vendor_records --dir /repo/var/world/seed-1-full --expect-replay
