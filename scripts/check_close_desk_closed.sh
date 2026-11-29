#!/bin/sh
# The close desk check, after the browser (CD-14 of
# docs/specs/m4-5-1-close-desk.md). Runs on the host, like the Makefile, as
# the last line of `make check`, after the desk's own browser file has
# approved the seven prepared steps of January 2025 of `assoc-003` as an
# accountant, and stops at the first failing command. It calls no model and
# needs no API key.
#
# The first two commands hold the month the browser closed against the two
# independent calculations: the books and the bank's side with
# `verify_ledger`, and the month's four statements with
# `verify_statements`, as scripts/check_month_close.sh holds the months the
# management commands close. The third reads in the database who did it:
# the month was closed by a staff member whose role is accountant, the
# seven proposals are approved by that member, and so are both
# reconciliations and both bank's items. The last runs the seed once more,
# which must execute nothing: the month is closed, and is no longer the
# association's earliest open month.
#
# protects=a month a person closes from the close desk is right to the
# cent against both oracles, and every step of it records the accountant
# who approved it;
# fails_when=a check of `verify_ledger` or of `verify_statements` fails,
# the month is open or was closed by anyone but one accountant, a proposal
# is not approved by that member, a reconciliation or a bank's item names
# another actor, or the seed executes a command;
# no_claim=`assoc-003`, seed 1, one month; the oracles read who reconciled
# and who closed nowhere, which is why the third command does.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
ASSOC=assoc-003
PERIOD=2025-01
COUNT="from pathlib import Path; from world.demo import audit_entry_count; print('audit entries:', audit_entry_count(Path('$WORLD')))"

audit_entries() {
  docker compose run --rm -T server uv run manage.py shell -c "$COUNT" | grep '^audit entries:'
}

docker compose run --rm server uv run manage.py verify_ledger --dir "$WORLD" --association "$ASSOC" --period "$PERIOD"
docker compose run --rm server uv run manage.py verify_statements --dir "$WORLD" --association "$ASSOC" --period "$PERIOD"
docker compose run --rm -T server uv run manage.py shell -c "
from pathlib import Path
from django.db import transaction
from accounts.models import StaffUser
from actions.models import Proposal
from agents.models import ClosePreparation
from agents.report import company_of_world
from ledger.models import BankReconciliation, JournalEntry, Period
from tenancy.context import set_company
company_id, associations = company_of_world(Path('$WORLD'))
association = associations['$ASSOC']
with transaction.atomic():
    set_company(company_id)
    january = Period.objects.get(association_id=association, first_day='$PERIOD-01')
    closer = StaffUser.objects.filter(pk=january.closed_by_id).values_list('role', flat=True).first()
    (preparation,) = ClosePreparation.objects.all()
    proposals = {str(proposal.id): proposal for proposal in Proposal.objects.filter(association_id=association)}
    decided = [
        (step['command'], proposals[step['proposal_id']].status, proposals[step['proposal_id']].decided_by_staff_id)
        for step in preparation.steps
    ]
    reconciled = list(BankReconciliation.objects.filter(association_id=association).values_list('reconciled_by_type', 'reconciled_by_id'))
    items = list(JournalEntry.objects.filter(association_id=association, kind='bank_item').values_list('actor_type', 'actor_id', 'command_name'))
seven = ['match_bank_statement', 'record_bank_item', 'reconcile_bank_account', 'match_bank_statement', 'record_bank_item', 'reconcile_bank_account', 'close_period']
assert (january.status, january.closed_by_type, closer) == ('closed', 'staff', 'accountant'), (january.status, january.closed_by_type, closer)
assert decided == [(command, 'approved', january.closed_by_id) for command in seven], decided
assert reconciled == [('staff', january.closed_by_id)] * 2, reconciled
assert items == [('staff', january.closed_by_id, 'record_bank_item')] * 2, items
print('January 2025 of $ASSOC was closed by an accountant, who approved each of the seven steps')
"
before=$(audit_entries)
docker compose run --rm server uv run manage.py seed_close_desk --dir "$WORLD" --association "$ASSOC" --period "$PERIOD"
after=$(audit_entries)
if [ "$before" != "$after" ]; then
  echo "seed_close_desk executed a command on a closed month: $before before it, $after after it" >&2
  exit 1
fi
