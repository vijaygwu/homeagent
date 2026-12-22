#!/bin/sh
# The architectural requests check
# (docs/specs/m4-8-architectural-request-agent.md, "The demo and the gate").
# Runs on the host, like the Makefile, after the vendors' submissions' own
# browser file and before the architectural requests' own browser file, on
# the full world that scripts/check_full_world.sh loaded, whose documents
# scripts/check_documents.sh recorded, and stops at the first failing
# command. It calls no model and needs no API key: the requests are read
# with a stand-in, which knows the 24 texts the made-up world uses.
#
# It stands after every browser file that holds what waits and which cards
# there are: each of them meets a company with no request, and an eighth
# card on the Agents page whose counts hold nothing. The browser file after
# it decides both requests first, so that none is left for the inbox's.
#
# The first command gives one owner of one home of assoc-003 a login, sends
# a request as that owner and one as the owner of assoc-001 whose login
# scripts/check_owner_questions.sh left, and has the stand-in read each: 9
# audit entries. The second runs the same command again, which must execute
# nothing. The last reads what the company then holds.
#
# protects=the demo's two requests go through the action layer, with no
# model call and no key, once, on a copy a person has used, and no day is
# recorded before a person approves it; fails_when=the seed stops, its
# first run makes another number of audit entries than 9, its second makes
# one, or the company does not hold exactly one agent of that name, two
# requests of two logins that wait, two readings by the stand-in, each with
# a day, two proposals of that agent and of that day that wait, and no day and no decision
# recorded; no_claim=seed 1; the stand-in is no model; a copy whose owner's
# login is shut, or where a call is refused, is
# server/world/tests/test_architectural_requests_demo.py's; what the pages
# show is the browser file's, which runs next.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full

seed() {
  docker compose run --rm -T server uv run manage.py seed_architectural_requests --dir "$WORLD"
}
must_gain() {
  said=$(seed)
  echo "$said"
  if [ "$said" != "architectural requests: the company gained $1 audit entries" ]; then
    echo "seed_architectural_requests must gain $1 audit entries" >&2
    exit 1
  fi
}

must_gain 9
must_gain 0
docker compose run --rm -T server uv run manage.py shell -c "
from collections import Counter
from datetime import timedelta
from pathlib import Path
from django.db import transaction
from actions.models import Agent, Proposal
from agents.lender_eval import company_of
from architectural.models import ArchitecturalDecideBy, ArchitecturalDecision, ArchitecturalReading, ArchitecturalRequest
from architectural.status import requests_with_status
from tenancy.context import set_company
company = company_of(Path('$WORLD'))
with transaction.atomic():
    set_company(company.id)
    found = {
        'agents named Architectural request agent': Agent.objects.filter(name='Architectural request agent').count(),
        'requests, the logins they are of, and those that wait': (ArchitecturalRequest.objects.count(), ArchitecturalRequest.objects.values('portal_user_id').distinct().count(), ArchitecturalRequest.objects.filter(requests_with_status('waiting')).count()),
        'readings by outcome, disposition and model': sorted(Counter(ArchitecturalReading.objects.values_list('outcome', 'disposition', 'model')).items()),
        'days of the readings': sorted(ArchitecturalReading.objects.values_list('limit_days', flat=True)),
        'readings whose proposal is of their agent and of their day, counted from the day before the request was sent': sum(1 for reading in ArchitecturalReading.objects.select_related('request', 'proposal') if reading.proposal.proposed_by_agent_id == reading.agent_id and reading.proposal.payload['day'] == str(reading.day) and reading.day == reading.request.sent_on + timedelta(days=reading.limit_days - 1)),
        'proposals of a day': sorted(Counter(Proposal.objects.filter(command_name='record_architectural_decide_by_day').values_list('status', flat=True)).items()),
        'days and decisions recorded': (ArchitecturalDecideBy.objects.count(), ArchitecturalDecision.objects.count()),
    }
wanted = {
    'agents named Architectural request agent': 1,
    'requests, the logins they are of, and those that wait': (2, 2, 2),
    'readings by outcome, disposition and model': [(('read', 'usable', 'stand-in'), 2)],
    'days of the readings': [45, 60],
    'readings whose proposal is of their agent and of their day, counted from the day before the request was sent': 2,
    'proposals of a day': [('pending', 2)],
    'days and decisions recorded': (0, 0),
}
assert found == wanted, found
print('the company holds two requests to change a home, each read by the stand-in: two proposed days wait, and no day and no decision is recorded')
"
