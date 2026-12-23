#!/bin/sh
# The check of the Invoice agent's bills
# (docs/specs/a1-agent-track-record.md, "The demo, and the gate"). Runs on
# the host, like the Makefile, after scripts/check_return_by.sh, on the full
# world that scripts/check_full_world.sh loaded, and stops at the first
# failing command. It calls no model and needs no API key: the stand-in reads
# the emails. It stands after every other browser file but the onboarding's,
# the inbox's among them, since that one counts the emails of the inbox. The first command
# takes in three made-up emails for `assoc-001` from `vendor-002`, dated
# 2025-03-10, codes them and marks each as picked for a blind check. The
# second runs the same command again, which must execute nothing: the
# company's audit entries are counted before and after it. The third reads in
# the database that the three wait as proposals of one bill each, all three
# picked, the third for the amount the email first names and then corrects,
# and that nobody has checked, ruled on or reported anything. The same
# command is a step of the demo a hosted copy shows (`DEMO_STEPS` of
# server/world/demo.py).
#
# protects=the three bills the demo gives to be checked are taken in through
# the action layer, once, each picked and none decided;
# fails_when=one of the three comes to anything but a proposal, the third to
# another amount than 1,250.00, one is not picked, another email is, the
# second run executes a command, or a check, a ruling or a mistake is seeded;
# no_claim=the three are picked by hand here: that one bill in five is picked
# by chance is the server's tests'; nothing is said of how a real model reads
# the corrected invoice; what the pages show of the three is
# web/e2e-invoice-checks/invoice-checks.spec.ts's.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
COUNT="from pathlib import Path; from world.demo import audit_entry_count; print('audit entries:', audit_entry_count(Path('$WORLD')))"

seed() {
  docker compose run --rm server uv run manage.py seed_invoice_checks --dir "$WORLD"
}
audit_entries() {
  docker compose run --rm -T server uv run manage.py shell -c "$COUNT" | grep '^audit entries:'
}

seed
before=$(audit_entries)
seed
after=$(audit_entries)
if [ "$before" != "$after" ]; then
  echo "the second seed_invoice_checks executed a command: $before before it, $after after it" >&2
  exit 1
fi
docker compose run --rm -T server uv run manage.py shell -c "
from pathlib import Path
from django.db import transaction
from agents.evalrun import company_of
from agents.models import InvoiceCheck, InvoiceCheckRuling, InvoiceCoding, InvoiceMistake
from tenancy.context import set_company
company = company_of(Path('$WORLD'))
with transaction.atomic():
    set_company(company.id)
    found = [
        (
            coding.email.source_key,
            coding.outcome,
            coding.model,
            coding.proposal.status,
            coding.proposal.payload['invoice_number'],
            coding.proposal.payload['amount_cents'],
        )
        for coding in InvoiceCoding.objects.filter(drawn=True)
        .select_related('email', 'proposal')
        .order_by('email__source_key')
    ]
    people = (InvoiceCheck.objects.count(), InvoiceCheckRuling.objects.count(), InvoiceMistake.objects.count())
expected = [
    ('check:1', 'proposed', 'stand-in', 'pending', 'CHECK-0001', 125000),
    ('check:2', 'proposed', 'stand-in', 'pending', 'CHECK-0002', 125000),
    ('check:3', 'proposed', 'stand-in', 'pending', 'CHECK-0003', 125000),
]
assert found == expected, found
assert people == (0, 0, 0), people
print('three bills picked for a check: CHECK-0001 to CHECK-0003, proposed by the stand-in, none checked')
"
