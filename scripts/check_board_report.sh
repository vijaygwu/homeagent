#!/bin/sh
# The board report check (BR-14). Runs on the host, like the Makefile,
# after scripts/check_lender_questionnaire.sh, on the full world that
# scripts/check_full_world.sh loaded, whose `assoc-001` has January and
# February 2025 closed by scripts/check_month_close.sh, with the budget of
# 2025, and stops at the first failing command. It calls no model and needs
# no API key. The first command drafts the manager's report of January
# 2025 of `assoc-001` with the stand-in model, which calls nothing, and
# proposes that month's board packet with the report as its note: the
# draft waits for a person. The second runs the same command again, which
# must execute nothing: the company's audit entries are counted before and
# after it. The third reads in the database that the company holds one
# draft, of that month, `drafted`, with a pending proposal of
# `make_board_packet`. The same command is the 54th and 55th steps of the
# demo a hosted copy shows (`DEMO_STEPS` of server/world/demo.py), so it
# ends well whatever a person has done with the draft since.
#
# protects=a closed month is drafted and its packet proposed through the
# action layer, with no model call and no key, once;
# fails_when=the seed is refused, the second run executes a command, or the
# company does not hold exactly that one draft with its proposal pending;
# no_claim=the stand-in writes a fixed sentence for each kind of statement;
# it says nothing about the real model; what the page shows of the draft
# is the browser test's, which reads what this leaves.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
COUNT="from pathlib import Path; from world.demo import audit_entry_count; print('audit entries:', audit_entry_count(Path('$WORLD')))"

seed() {
  docker compose run --rm server uv run manage.py seed_board_report --dir "$WORLD" --association assoc-001 --period 2025-01
}
audit_entries() {
  docker compose run --rm -T server uv run manage.py shell -c "$COUNT" | grep '^audit entries:'
}

seed
before=$(audit_entries)
seed
after=$(audit_entries)
if [ "$before" != "$after" ]; then
  echo "the second seed_board_report executed a command: $before before it, $after after it" >&2
  exit 1
fi
docker compose run --rm -T server uv run manage.py shell -c "
from pathlib import Path
from django.db import transaction
from agents.models import BoardReportDraft
from agents.report import company_of_world
from tenancy.context import set_company
company_id, associations = company_of_world(Path('$WORLD'))
with transaction.atomic():
    set_company(company_id)
    drafts = [
        (
            str(draft.association_id),
            draft.period.first_day.isoformat(),
            draft.outcome,
            None if draft.proposal is None else draft.proposal.command_name,
            None if draft.proposal is None else draft.proposal.status,
        )
        for draft in BoardReportDraft.objects.select_related('period', 'proposal')
    ]
expected = [(associations['assoc-001'], '2025-01-01', 'drafted', 'make_board_packet', 'pending')]
assert drafts == expected, drafts
print('one draft: January 2025 of assoc-001, drafted, with its proposal of make_board_packet pending')
"
