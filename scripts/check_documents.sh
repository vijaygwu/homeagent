#!/bin/sh
# The documents check (D1-20). Runs on the host, like the Makefile, after
# scripts/check_invoice_inbox.sh, on the full world that
# scripts/check_full_world.sh loaded, and stops at the first failing
# command. It calls no model and needs no API key. The first command writes
# the governing documents of every association and their answer key beside
# the world, and exits 1 unless both files have the hashes pinned in the
# code. The second records every document through the action layer, as the
# system actor. The third checks that the database holds exactly those
# documents, section by section. Then the load is run again, which must
# execute no command, and the check with it.
#
# protects=the world's documents are the pinned ones and are in the
# database exactly as written, once;
# fails_when=a file's hash differs, a document is refused, missing, doubled
# or altered, or the second load executes a command;
# no_claim=seed 1; the documents are made up and are not legal texts.
set -eu
cd "$(dirname "$0")/.."

make documents SEED=1 SCALE=full
make load-documents SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_documents --dir /repo/var/world/seed-1-full
make load-documents SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_documents --dir /repo/var/world/seed-1-full --expect-replay
