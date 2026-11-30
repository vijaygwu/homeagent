#!/bin/sh
# The return-by check (W1-26). Runs on the host, like the Makefile, as the
# last line of `make check`, after the inbox's own browser file, on the
# full world that scripts/check_full_world.sh loaded, and stops at the
# first failing command. It calls no model and needs no API key. It stands
# last so that every browser file meets the questionnaires it meets
# without it: the world the browser files read gets its one questionnaire
# with a return-by day from a person's presses, in
# web/e2e/lender-questionnaire.spec.ts. The first command takes in one
# lender questionnaire as the system actor, for the second home of
# `assoc-002`, from the world's second lender, received 2025-03-12, to be
# returned by 2025-03-26, with a made-up contact, a name, an address at
# example.com and a phone number of the world's kind, and five questions;
# it drafts nothing. The second runs the same command again, which must
# execute nothing: the company's audit entries are counted before and
# after it. The third reads in the database that the company holds exactly
# one questionnaire the system took in with a return-by day, that one,
# with its lender, its two days, its contact and its five questions, and
# with no draft and no answer sheet. The same command is the last step of
# the demo a hosted copy shows (`DEMO_STEPS` of server/world/demo.py), so
# it ends well whatever a person has done with the questionnaire since.
#
# protects=a questionnaire is taken in with a return-by day and a lender's
# contact through the action layer, stored as it came, once;
# fails_when=the questionnaire is refused, the second run executes a
# command, or the company does not hold exactly that one, new, with the
# day and the contact as they were sent;
# no_claim=the contact is made up for this project; what the pages show of
# the day and the contact is the browser files', which read the
# questionnaire a person's presses took in, and for the demo
# scripts/check_prod.sh; the questionnaires a person took in are not read
# here.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
COUNT="from pathlib import Path; from world.demo import audit_entry_count; print('audit entries:', audit_entry_count(Path('$WORLD')))"

seed() {
  docker compose run --rm server uv run manage.py seed_lender_return_by --dir "$WORLD"
}
audit_entries() {
  docker compose run --rm -T server uv run manage.py shell -c "$COUNT" | grep '^audit entries:'
}

seed
before=$(audit_entries)
seed
after=$(audit_entries)
if [ "$before" != "$after" ]; then
  echo "the second seed_lender_return_by executed a command: $before before it, $after after it" >&2
  exit 1
fi
docker compose run --rm -T server uv run manage.py shell -c "
from pathlib import Path
from django.db import transaction
from agents.lender_eval import company_of
from agents.models import LenderQuestionnaire, QuestionnaireAnswerSheet, QuestionnaireDraft
from tenancy.context import set_company
company = company_of(Path('$WORLD'))
homes = sorted(key for key in company.unit_ids if key.startswith('unit-002-'))
with transaction.atomic():
    set_company(company.id)
    found = [
        (
            str(questionnaire.association_id),
            str(questionnaire.unit_id),
            questionnaire.lender_name,
            questionnaire.received_date.isoformat(),
            questionnaire.return_by.isoformat(),
            questionnaire.contact_name,
            questionnaire.contact_email,
            questionnaire.contact_phone,
            len(questionnaire.questions),
            QuestionnaireDraft.objects.filter(questionnaire_id=questionnaire.id).count(),
            QuestionnaireAnswerSheet.objects.filter(questionnaire_id=questionnaire.id).count(),
        )
        for questionnaire in LenderQuestionnaire.objects.filter(
            received_by_type='system', return_by__isnull=False
        )
    ]
expected = [
    (
        company.association_ids['assoc-002'],
        company.unit_ids[homes[1]],
        'Tessway Mortgage',
        '2025-03-12',
        '2025-03-26',
        'Marlow Quince',
        'marlow.quince@example.com',
        '555-0147',
        5,
        0,
        0,
    )
]
assert found == expected, found
print('one questionnaire taken in by the system with a return-by day: the second home of assoc-002, to return by 2025-03-26, with its contact, new')
"
