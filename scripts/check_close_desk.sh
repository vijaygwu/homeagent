#!/bin/sh
# The close desk check, before the browser (CD-14 of
# docs/specs/m4-5-1-close-desk.md). Runs on the host, like the Makefile,
# after every other script of `make check` and after its browser files, on
# the full world that scripts/check_full_world.sh loaded, and stops at the
# first failing command. It calls no model and needs no API key.
#
# The browser files under web/e2e/ meet a world in which `assoc-001` alone
# has books. So the desk's month, January 2025 of `assoc-003`, is given its
# books here, after they have run: its events are replayed through
# 2025-01-31, its budget for 2025 is adopted, its two bank statements are
# taken in and nothing after them, and the close agent's runner prepares
# the month: each step that closes it is proposed and waits. The seed is
# then run again, which must execute nothing: the company's audit entries
# are counted before and after it. The last command reads in the database
# that the company holds one preparation, `prepared`, number 1, whose seven
# proposals are pending, in the order of the spec's "The steps", and that
# nothing of the close was carried out: the association has no match, no
# reconciliation and no bank's item in its journal, and its January is
# open. The same four commands are the 56th to the 59th steps of the demo a
# hosted copy shows (`DEMO_STEPS` of server/world/demo.py): the two of the
# vendors' records follow them there.
#
# protects=a month's close is prepared through the action layer, with no
# model call and no key, once, and nothing of it is carried out before a
# person approves;
# fails_when=a command is refused, the second seed executes a command, the
# company does not hold exactly that one preparation with its seven
# proposals pending in order, or a match, a reconciliation, a bank's item
# or a closed month came of it;
# no_claim=`assoc-003`, seed 1, one month; what the page shows of the
# preparation, and that approving it closes the month, is the browser
# file's, which runs next; that the closed month is right to the cent is
# scripts/check_close_desk_closed.sh's.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
ASSOC=assoc-003
PERIOD=2025-01
COUNT="from pathlib import Path; from world.demo import audit_entry_count; print('audit entries:', audit_entry_count(Path('$WORLD')))"

seed() {
  docker compose run --rm server uv run manage.py seed_close_desk --dir "$WORLD" --association "$ASSOC" --period "$PERIOD"
}
audit_entries() {
  docker compose run --rm -T server uv run manage.py shell -c "$COUNT" | grep '^audit entries:'
}

make replay ASSOC="$ASSOC" THROUGH=2025-01-31 SEED=1 SCALE=full
docker compose run --rm server uv run manage.py adopt_world_budget --dir "$WORLD" --association "$ASSOC" --year 2025
docker compose run --rm server uv run manage.py import_statements --dir "$WORLD" --association "$ASSOC" --period "$PERIOD"
seed
before=$(audit_entries)
seed
after=$(audit_entries)
if [ "$before" != "$after" ]; then
  echo "the second seed_close_desk executed a command: $before before it, $after after it" >&2
  exit 1
fi
docker compose run --rm -T server uv run manage.py shell -c "
from pathlib import Path
from django.db import transaction
from actions.models import Proposal
from agents.models import ClosePreparation
from agents.report import company_of_world
from ledger.models import BankMatch, BankReconciliation, JournalEntry, Period
from tenancy.context import set_company
company_id, associations = company_of_world(Path('$WORLD'))
association = associations['$ASSOC']
with transaction.atomic():
    set_company(company_id)
    preparations = [
        (str(one.association_id), one.period.first_day.isoformat(), one.number, one.outcome, one.reason, one.steps)
        for one in ClosePreparation.objects.select_related('period')
    ]
    proposals = {str(proposal.id): proposal for proposal in Proposal.objects.filter(association_id=association)}
    steps = [
        (step['command'], proposals[step['proposal_id']].command_name, proposals[step['proposal_id']].status)
        for _, _, _, _, _, found in preparations
        for step in found
    ]
    carried_out = {
        'matches': BankMatch.objects.filter(association_id=association).count(),
        'reconciliations': BankReconciliation.objects.filter(association_id=association).count(),
        'bank items': JournalEntry.objects.filter(association_id=association, kind='bank_item').count(),
        'january': list(Period.objects.filter(association_id=association, first_day='$PERIOD-01').values_list('status', flat=True)),
    }
seven = ['match_bank_statement', 'record_bank_item', 'reconcile_bank_account', 'match_bank_statement', 'record_bank_item', 'reconcile_bank_account', 'close_period']
assert [one[:5] for one in preparations] == [(association, '$PERIOD-01', 1, 'prepared', None)], preparations
assert steps == [(command, command, 'pending') for command in seven], steps
assert len(proposals) == 7, len(proposals)
assert carried_out == {'matches': 0, 'reconciliations': 0, 'bank items': 0, 'january': ['open']}, carried_out
print('one preparation: January 2025 of $ASSOC, prepared, number 1, with its seven proposals pending in order; nothing of the close is carried out')
"
