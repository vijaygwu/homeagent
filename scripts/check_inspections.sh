#!/bin/sh
# The inspections check (docs/specs/m4-7-1-inspections.md). Runs on the
# host, like the Makefile, after scripts/check_staff_names.sh and before
# the browser tests, on the full world that scripts/check_full_world.sh
# loaded and whose documents scripts/check_documents.sh recorded, and
# stops at the first failing command. It calls no model and needs no API
# key. It needs no books and gives none, so the browser files still meet a
# world in which assoc-001 alone has books. The first command writes the
# world's inspections beside the world: a rule line of each kind for
# every association, two rounds of drawn photographs of the first hundred
# homes of assoc-001, and the findings, notices and closings of the
# made-up company; it exits 1 unless the file has the hash pinned in the
# code. The second records every line through the action layer, as the
# system actor, and draws each photograph's picture as its command is
# carried out. The third checks that the database holds exactly the rows
# of the file, each letter with the digest the file gives it, and no row
# more. Then the load is run again, which must execute no command and so
# draws nothing, and the check with it.
#
# It stands before the browser tests so that they meet the rounds, the
# photographs and the violations: one browser file records a finding,
# makes a notice and closes a violation on top of them.
#
# protects=the world's inspections are the pinned ones and are in the
# database exactly as written, once, each picture held to its SHA-256;
# fails_when=the file's hash differs, a line is refused, a row is missing,
# altered or one too many, a stored letter is not the one the file gives,
# or the second load executes a command;
# no_claim=seed 1; the pictures are drawings and the texts are made up,
# written for this project.
set -eu
cd "$(dirname "$0")/.."

make inspections SEED=1 SCALE=full
make load-inspections SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_inspections --dir /repo/var/world/seed-1-full
make load-inspections SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_inspections --dir /repo/var/world/seed-1-full --expect-replay
