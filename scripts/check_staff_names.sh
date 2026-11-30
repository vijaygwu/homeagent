#!/bin/sh
# The staff names check (N1-18). Runs on the host, like the Makefile,
# after scripts/check_vendor_records.sh and before the browser tests, on
# the full world that scripts/check_full_world.sh loaded, and stops at the
# first failing command. It calls no model and needs no API key. It needs
# no books and gives none, so the browser files still meet a world in
# which assoc-001 alone has books. The first command writes the names of
# the world's staff beside the world, a made-up name for each staff member
# but the read-only one, and exits 1 unless the file has the hash pinned
# in the code. The second sets every name through the action layer, as the
# system actor. The third checks that each staff member has exactly the
# name the file gives, and none where it gives none. Then the load is run
# again, which must execute no command, and the check with it.
#
# It stands before the browser tests so that they meet the names: every
# browser file then reads a staff member by name where a page shows one,
# and the read-only member by the email address, as the hosted demo shows
# them. With none loaded every page would show an email address.
#
# protects=the names of the world's staff are the pinned ones and are in
# the database exactly as written, once, with one staff member left with
# none;
# fails_when=the file's hash differs, a name is refused, missing or
# altered, the read-only member has a name, or the second load executes a
# command;
# no_claim=seed 1; the names are made up, written for this project.
set -eu
cd "$(dirname "$0")/.."

make staff-names SEED=1 SCALE=full
make load-staff-names SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_staff_names --dir /repo/var/world/seed-1-full
make load-staff-names SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_staff_names --dir /repo/var/world/seed-1-full --expect-replay
