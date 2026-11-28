#!/bin/sh
# The lender questionnaire check (A6-25). Runs on the host, like the
# Makefile, after scripts/check_documents.sh, on the full world that
# scripts/check_full_world.sh loaded, whose `assoc-001` has January and
# February 2025 closed by scripts/check_month_close.sh, and stops at the
# first failing command. It calls no model and needs no API key. The first
# command writes the lender questionnaire agent's golden set beside the
# world, and exits 1 unless the file has the hash pinned in the code. The
# second gives the browser test known data: as the system actor it takes in
# two questionnaires of five questions each, dated 2025-03-10, for the
# first home of `assoc-001` and of `assoc-002`, and drafts the first with
# the stand-in model, which calls nothing. It becomes a draft as of
# February 2025 that waits for a person; the second is left new. Run again,
# it executes nothing. The same command is the last step of the demo a
# hosted copy shows (`DEMO_STEPS` of server/world/demo.py), so it ends well
# whatever a person has done with the two since.
#
# protects=the golden set is the pinned file, and a questionnaire is taken
# in and drafted through the action layer with no model call and no key;
# fails_when=the file's hash differs, a questionnaire is refused, or the
# first does not come to a draft that waits for a person;
# no_claim=the stand-in answers twelve exactly worded figure questions and
# nothing else; it says nothing about the real model; that the draft is of
# February 2025 and that the second is new is held by the browser test,
# which reads what this leaves, and for the demo by scripts/check_prod.sh.
set -eu
cd "$(dirname "$0")/.."

docker compose run --rm server uv run manage.py build_lender_golden_set --dir /repo/var/world/seed-1-full
docker compose run --rm server uv run manage.py seed_lender_questionnaires --dir /repo/var/world/seed-1-full
