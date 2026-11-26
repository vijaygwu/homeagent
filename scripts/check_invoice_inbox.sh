#!/bin/sh
# The invoice inbox check (A1-20). Runs on the host, like the Makefile, after
# scripts/check_month_close.sh has closed January and February 2025 of
# `assoc-001`, and stops at the first failing command. It calls no model and
# needs no API key. The first command writes the invoice agent's golden set
# beside the world and exits 1 unless the file has the hash pinned in the
# code. The second gives the browser test known data: three hand-written
# emails dated 2025-03-10, coded by the stand-in model, of which one becomes
# a proposal to record an invoice of `assoc-001` and two need a person.
#
# protects=the golden file is the approved one, and the inbox holds one
# proposal and two emails that need a person, at no cost;
# fails_when=the file's hash differs, an email is not taken in, or the
# stand-in's coding of the three is not one proposal and two handed over;
# no_claim=seed 1; the stand-in model stands in for the real one, which
# only `make eval-invoice-agent` calls.
set -eu
cd "$(dirname "$0")/.."

docker compose run --rm server uv run manage.py build_invoice_golden_set --dir /repo/var/world/seed-1-full
docker compose run --rm server uv run manage.py seed_invoice_inbox --dir /repo/var/world/seed-1-full
