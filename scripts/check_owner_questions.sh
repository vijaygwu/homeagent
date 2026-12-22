#!/bin/sh
# The owners' questions check (docs/specs/m4-3-homeowner-assistant.md, "The
# stand-in and the demo"). Runs on the host, like the Makefile, after the
# violations' own browser file and before this piece's own browser file, on
# the full world that scripts/check_full_world.sh loaded, whose documents
# scripts/check_documents.sh recorded and whose first association
# scripts/check_month_close.sh gave books, and stops at the first failing
# command. It calls no model and needs no API key: the questions are read
# with a stand-in, which knows the six suggested questions and nothing else.
#
# It stands after every browser file that holds what waits and which cards
# there are: each of them meets a company with no question, and a seventh
# card on the Agents page whose counts hold nothing.
#
# The first command writes the homeowner assistant's golden file beside the
# world, 440 made-up questions with what is right for each; it exits 1
# unless the file has the hash pinned in the code. Nothing here runs the
# eval. The second gives one owner of one home of assoc-001 a login, asks
# six questions as that owner and has the stand-in read each: 22 audit
# entries. The third runs the same command again, which must execute
# nothing. The last reads what the company then holds.
#
# protects=the demo's questions go through the action layer, with no model
# call and no key, once, on a copy a person has used, and no answer is
# shown to an owner before a person approves it; fails_when=the golden
# file's hash differs, the seed stops, its first run makes another number
# of audit entries than 22, its second makes one, or the company does not
# hold exactly six questions of one login, six readings by the stand-in,
# three proposals of an answer that wait, one answer, posted by a person,
# and one reply; no_claim=seed 1; the stand-in is no model, and what a
# model makes of a question is `make eval-homeowner-assistant`'s; a copy
# whose owner's login is shut, or where a call is refused, is
# server/world/tests/test_owner_questions_demo.py's; what the pages show
# is the browser file's, which runs next.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full

seed() {
  docker compose run --rm -T server uv run manage.py seed_owner_questions --dir "$WORLD"
}
must_gain() {
  said=$(seed)
  echo "$said"
  if [ "$said" != "owners' questions: the company gained $1 audit entries" ]; then
    echo "seed_owner_questions must gain $1 audit entries" >&2
    exit 1
  fi
}

make homeowner-assistant-golden SEED=1 SCALE=full
must_gain 22
must_gain 0
docker compose run --rm -T server uv run manage.py shell -c "
from collections import Counter
from pathlib import Path
from django.db import transaction
from actions.models import Agent, Proposal
from agents.lender_eval import company_of
from assistant.models import AssistantAnswer, AssistantReading, OwnerQuestion, OwnerQuestionHandling, PersonAsked
from assistant.status import OWNER_QUESTION_STATUSES, owner_questions_with_status
from tenancy.context import set_company
company = company_of(Path('$WORLD'))
with transaction.atomic():
    set_company(company.id)
    found = {
        'agents named Homeowner assistant': Agent.objects.filter(name='Homeowner assistant').count(),
        'questions, and the logins they are of': (OwnerQuestion.objects.count(), OwnerQuestion.objects.values('portal_user_id').distinct().count()),
        'readings by outcome, disposition and model': sorted(Counter(AssistantReading.objects.values_list('outcome', 'disposition', 'model')).items()),
        'proposals of an answer': sorted(Counter(Proposal.objects.filter(command_name='post_assistant_answer').values_list('status', flat=True)).items()),
        'answers a person posted, and an agent': (AssistantAnswer.objects.filter(staff_user__isnull=False).count(), AssistantAnswer.objects.filter(agent__isnull=False).count()),
        'what a person did': sorted(Counter(OwnerQuestionHandling.objects.values_list('kind', flat=True)).items()),
        'owners who asked for a person': PersonAsked.objects.count(),
        'questions by status': {status: OwnerQuestion.objects.filter(owner_questions_with_status(status)).count() for status in OWNER_QUESTION_STATUSES},
    }
wanted = {
    'agents named Homeowner assistant': 1,
    'questions, and the logins they are of': (6, 1),
    'readings by outcome, disposition and model': [(('needs_person', 'nothing_picked', 'stand-in'), 2), (('proposed', 'usable', 'stand-in'), 4)],
    'proposals of an answer': [('approved', 1), ('pending', 3)],
    'answers a person posted, and an agent': (1, 0),
    'what a person did': [('replied', 1)],
    'owners who asked for a person': 0,
    'questions by status': {'new': 0, 'to_approve': 3, 'needs_person': 1, 'answered': 1, 'replied': 1, 'closed': 0},
}
assert found == wanted, found
print('the company holds six questions of one owner, each read by the stand-in: three answers wait, one was approved, one question has a reply and one needs a person')
"
