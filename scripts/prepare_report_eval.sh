#!/bin/sh
# The preparation of the books for the board report agent's eval ("The
# golden file and the eval" in docs/specs/m4-4-board-report-agent.md). Run
# by `make prepare-report-eval`, which sets JOBS, on the host, like the
# Makefile, and stops at the first failing command. It is not part of `make
# check`. It calls no model and needs no API key.
#
# The golden file's pairs are the months from January to June 2025 of
# every association, each closed, with the budget of 2025. That is what
# scripts/prepare_lender_eval.sh leaves, so the first line runs it: it
# wipes the development database of this Compose project, loads the world
# for seed 1 at full scale afresh, records every association's documents,
# takes every association through June 2025, JOBS shards side by side, and
# writes the lender questionnaire agent's golden set. The second line
# writes this agent's golden file beside the world, from the world's files
# alone, and exits 1 unless the file is the pinned one.
#
# It leaves the stack running with January to June 2025 of every
# association of that world closed, and no board packet.
#
# protects=the eval of the board report agent runs on books that are what
# a replay of the world's events gives, closed through June 2025 for all 50
# associations with their budgets, and on the pinned golden file;
# fails_when=the lender agent's preparation fails, or the golden file is
# not the pinned one;
# no_claim=it proves no month: `make check-years` does that; that every
# pair's plan is the file's is the eval's own check, before its first
# call; seed 1, full scale.
set -eu
cd "$(dirname "$0")/.."

scripts/prepare_lender_eval.sh
docker compose run --rm server uv run manage.py build_report_golden_set --dir /repo/var/world/seed-1-full
