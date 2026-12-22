#!/bin/sh
# The onboarding check
# (docs/specs/m5-1-association-onboarding.md, "The demo and the gate"). Runs
# on the host, like the Makefile, after scripts/check_return_by.sh and
# directly before onboarding's own browser file, the last of `make check`, on
# the full world that scripts/check_full_world.sh loaded, and stops at the
# first failing command. It calls no model and needs no API key.
#
# It stands after every other browser file, since each of them meets the 50
# associations of the world.
#
# The first command adds one association that is not the world's, Quillmere
# Commons, with 82 homes, five documents and an amendment, each by a command
# as the system: 1, 82 and 6 audit entries. The second runs the same command
# again, which must execute nothing. The last reads what the company then
# holds. Its documents are not read here: the browser file presses for that.
#
# protects=the demo's new association goes through the action layer, once, on
# a copy a person has used, and nothing of it is read or recorded before a
# person asks; fails_when=the seed stops, its first run makes another number
# of audit entries than 89, its second makes one, or the company does not hold
# exactly one association of that name with 82 homes, six documents, no
# request to read them, no reading and no rule; no_claim=seed 1; what the
# documents say is server/world/tests/test_quillmere.py's, and what the pages
# show is the browser file's, which runs next.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full

seed() {
  docker compose run --rm -T server uv run manage.py seed_onboarding --dir "$WORLD"
}
must_gain() {
  said=$(seed)
  echo "$said"
  if [ "$said" != "onboarding: the company gained $1 audit entries" ]; then
    echo "seed_onboarding must gain $1 audit entries" >&2
    exit 1
  fi
}

# One association, 82 homes and six documents, each one entry.
must_gain 89
must_gain 0
docker compose run --rm -T server uv run manage.py shell -c "
from pathlib import Path
from django.db import transaction
from agents.lender_eval import company_of
from documents.models import Document
from onboarding.models import AssociationRule, SheetReading, SheetRequest
from tenancy.context import set_company
from tenancy.models import Association, Unit
company = company_of(Path('$WORLD'))
with transaction.atomic():
    set_company(company.id)
    (association,) = Association.objects.filter(name='Quillmere Commons')
    found = {
        'homes': Unit.objects.filter(association_id=association.id).count(),
        'documents by kind': sorted(Document.objects.filter(association_id=association.id).values_list('kind', flat=True)),
        'requests, readings and rules of any association': (SheetRequest.objects.count(), SheetReading.objects.count(), AssociationRule.objects.count()),
    }
wanted = {
    'homes': 82,
    'documents by kind': ['amendment', 'bylaws', 'declaration', 'insurance_summary', 'reserve_study', 'rules'],
    'requests, readings and rules of any association': (0, 0, 0),
}
assert found == wanted, found
print('the company holds Quillmere Commons with 82 homes and six documents, and nothing of them is read')
"
