#!/bin/sh
# The check of three more kinds (docs/specs/m4-7-3-three-more-kinds.md,
# "What `make check` and the demo run"). Runs on the host, like the
# Makefile, after the owners' emails' own browser file and before this
# piece's own, on the full world that scripts/check_full_world.sh loaded,
# whose documents scripts/check_documents.sh recorded and whose
# inspections scripts/check_inspections.sh recorded, and stops at the
# first failing command. It calls no model and needs no API key: the
# photographs are read with a stand-in for the model, which is handed the
# scene of every picture the world's second file names and reads no
# picture.
#
# It is given no number. It stands after the browser files under web/e2e/
# and the three that run alone before it: until it has run they meet, as
# they did, the three rule lines and the two rounds the world gives
# `assoc-001`, with no standards of upkeep, no rule line of a new kind and
# no round of May. The inbox's own browser file stays the last browser
# file, with scripts/check_return_by.sh after it.
#
# The first command writes the world's two second files beside the world,
# documents-2.jsonl and inspections-2.jsonl, which fails unless each is the
# pinned one. The second loads both, through the action layer as the
# system actor: 35 documents, and 95 rule lines, one round and its 50
# photographs, 181 commands, each with its audit entry; the company's
# entries are counted before and after. The third loads both again, which
# must execute nothing: the entries are counted again. The fourth reads in
# the database that the company holds the rows of the two files, by their
# counts: the 35 standards, each under its title, of the kind `rules` and
# in effect from 2025-05-01; 95 rule lines of the new kinds, 35 for weeds,
# 25 for mildew and 35 for the mailbox, each in force, with no pickup day
# and citing the standards of its association; and of `assoc-001` the one
# round of 2025-05-12, started by the system actor, with its 50
# photographs, each with its bytes and none withdrawn. The fifth writes
# the second golden file of the agent that reads the photographs, which
# fails unless it is the pinned one. After it, and given no number, the
# tuning sets of that file are written beside it, inspection-tune-2.jsonl
# (docs/specs/t2-a-tuning-harness.md): 120 cases in the sets tune-2 and
# check-2, drawn as dev-2 is drawn, which fails unless the file is the
# pinned one; a run of the tuning harness reads it, and nothing here
# starts one. The sixth has that agent read the
# round with the stand-in and then has code propose closings: it makes 62
# calls, 50 readings and 12 proposals of a finding. The seventh runs the
# same command again, which must add no entry. The last reads in the
# database that the round holds 50 readings by the stand-in, 38 with
# nothing found, 11 with a finding proposed and 1 that needs a person;
# that 12 findings are proposed on its photographs, 3 of weeds, 4 of
# mildew, 4 of the mailbox and 1 of the lawn, each by the Inspection
# agent and each waiting; and that nothing of the round is carried out: no
# finding, no violation and no proposal to close on a home of the round.
#
# It runs no verifier: the browser files before it have recorded rows of
# the inspections that no file holds, and `verify_inspections` would name
# them, with `--also` or without. The two verifiers with `--also` are run
# by scripts/check_prod.sh, on a copy no browser has touched, and by
# tests on the small world.
#
# The same four commands are the last four steps of the demo a hosted copy
# shows (`DEMO_STEPS` of server/world/demo.py).
#
# protects=the world's second files are the pinned ones and are in the
# database exactly once, each picture held to its SHA-256, on a copy a
# person has used; the second golden file and the file of its tuning sets
# are the pinned ones; and the agent's reading of the new round goes
# through the action layer, with no model call and no key, once, with
# nothing of it carried out before a person decides;
# fails_when=a file's hash differs, a line is refused, the first load
# makes another number of calls than 181 or the second executes a command,
# the company does not hold exactly those documents, rule lines, round and
# photographs, the seed's first run makes another number of calls than 62
# or its second adds an entry, or the round does not hold exactly those
# readings and those twelve proposals, each waiting;
# no_claim=`assoc-001`, seed 1, one round; the stand-in is no model, and
# what a model makes of a picture is `make eval-inspection-agent`'s; which
# home shows what is held by the tests of the world's second files, and
# what a load does where a visitor's row stands in its way by the tests
# of the loaders, on the small world; what the pages show of the round,
# and that approving a proposal records a finding of a new kind as the
# person, is the browser file's, which runs next.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
ASSOC=assoc-001
COUNT="from pathlib import Path; from world.demo import audit_entry_count; print('audit entries:', audit_entry_count(Path('$WORLD')))"

audit_entries() {
  docker compose run --rm -T server uv run manage.py shell -c "$COUNT" | grep '^audit entries:'
}
seed() {
  docker compose run --rm server uv run manage.py seed_photograph_readings --dir "$WORLD" --association "$ASSOC" --file inspections-2.jsonl
}

make upkeep SEED=1 SCALE=full
start=$(audit_entries)
make load-upkeep SEED=1 SCALE=full
loaded=$(audit_entries)
calls=$((${loaded#audit entries: } - ${start#audit entries: }))
if [ "$calls" != 181 ]; then
  echo "the first load of the world's second files made $calls calls and not 181: $start before it, $loaded after it" >&2
  exit 1
fi
make load-upkeep SEED=1 SCALE=full
again=$(audit_entries)
if [ "$loaded" != "$again" ]; then
  echo "the second load of the world's second files executed a command: $loaded before it, $again after it" >&2
  exit 1
fi
docker compose run --rm -T server uv run manage.py shell -c "
from collections import Counter
from pathlib import Path
from django.db import transaction
from agents.lender_eval import company_of
from documents.models import Document
from inspections.models import (
    InspectionPhotograph,
    InspectionPhotographImage,
    InspectionPhotographWithdrawal,
    InspectionRound,
    InspectionRule,
)
from tenancy.context import set_company
from tenancy.models import Association
company = company_of(Path('$WORLD'))
association = company.association_ids['$ASSOC']
title = 'Standards for the Upkeep of Homes of '
with transaction.atomic():
    set_company(company.id)
    names = dict(Association.objects.values_list('id', 'name'))
    standards = list(
        Document.objects.filter(title__startswith=title).values_list(
            'id', 'association_id', 'title', 'kind', 'effective_date', 'amends_id'
        )
    )
    lines = list(
        InspectionRule.objects.filter(kind__in=['weeds', 'mildew', 'mailbox']).values_list(
            'kind', 'association_id', 'document_id', 'in_force', 'pickup_weekday'
        )
    )
    rounds = list(
        InspectionRound.objects.filter(
            association_id=association, walked_on='2025-05-12'
        ).values_list('id', 'started_by_type')
    )
    photographs = InspectionPhotograph.objects.filter(round_id__in=[one for one, _ in rounds])
    taken = photographs.count()
    homes = photographs.values('unit_id').distinct().count()
    stored = [
        len(bytes(content))
        for content in InspectionPhotographImage.objects.filter(
            photograph__in=photographs
        ).values_list('content', flat=True)
    ]
    withdrawn = InspectionPhotographWithdrawal.objects.filter(photograph__in=photographs).count()
assert len(standards) == 35, len(standards)
assert len({of for _, of, _, _, _, _ in standards}) == 35, standards
for _, of, held, kind, effective, amends in standards:
    assert held == title + names[of], held
    assert (kind, effective.isoformat(), amends) == ('rules', '2025-05-01', None), held
document_of = {of: one for one, of, _, _, _, _ in standards}
assert dict(Counter(kind for kind, _, _, _, _ in lines)) == {
    'weeds': 35,
    'mildew': 25,
    'mailbox': 35,
}, Counter(kind for kind, _, _, _, _ in lines)
for kind, of, document, in_force, pickup in lines:
    assert document == document_of[of], (kind, names[of])
    assert in_force is True and pickup is None, (kind, names[of])
assert [by for _, by in rounds] == ['system'], rounds
assert (taken, homes) == (50, 50), (taken, homes)
assert len(stored) == 50 and min(stored) > 0, stored
assert withdrawn == 0, withdrawn
print('the company holds the world\'s second files: 35 standards of upkeep, 95 rule lines, 35 for weeds, 25 for mildew and 35 for the mailbox, and of $ASSOC the round of 2025-05-12 with 50 photographs, each with its bytes')
"
make inspection-golden-2 SEED=1 SCALE=full
make inspection-tune-2 SEED=1 SCALE=full
seed
before=$(audit_entries)
calls=$((${before#audit entries: } - ${again#audit entries: }))
if [ "$calls" != 62 ]; then
  echo "the first seed_photograph_readings of the round of May made $calls calls and not 62: $again before it, $before after it" >&2
  exit 1
fi
seed
after=$(audit_entries)
if [ "$before" != "$after" ]; then
  echo "the second seed_photograph_readings of the round of May executed a command: $before before it, $after after it" >&2
  exit 1
fi
docker compose run --rm -T server uv run manage.py shell -c "
from collections import Counter
from pathlib import Path
from django.db import transaction
from actions.models import Agent
from agents.lender_eval import company_of
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    PhotographReading,
    PhotographReadingProposal,
    Violation,
    ViolationClosingProposal,
)
from tenancy.context import set_company
company = company_of(Path('$WORLD'))
association = company.association_ids['$ASSOC']
with transaction.atomic():
    set_company(company.id)
    agents = [str(agent.id) for agent in Agent.objects.filter(name='Inspection agent')]
    photographs = InspectionPhotograph.objects.filter(
        round__association_id=association, round__walked_on='2025-05-12'
    )
    homes = list(photographs.values_list('unit_id', flat=True))
    readings = PhotographReading.objects.filter(photograph__in=photographs)
    read = sorted(Counter(readings.values_list('model', flat=True)).items())
    once = readings.values('photograph_id').distinct().count()
    outcomes = dict(Counter(readings.values_list('outcome', flat=True)))
    sent = sorted(set(readings.values_list('rules_sent', flat=True)))
    proposed = list(
        PhotographReadingProposal.objects.filter(reading__in=readings).values_list(
            'kind',
            'proposal__command_name',
            'proposal__status',
            'proposal__proposed_by_agent_id',
        )
    )
    with_a_finding = (
        PhotographReadingProposal.objects.filter(reading__in=readings)
        .values('reading__photograph_id')
        .distinct()
        .count()
    )
    carried_out = {
        'findings': InspectionFinding.objects.filter(photograph__in=photographs).count(),
        'violations': Violation.objects.filter(unit_id__in=homes).count(),
        'closings proposed': ViolationClosingProposal.objects.filter(
            violation__unit_id__in=homes
        ).count(),
    }
assert len(agents) == 1, agents
(agent,) = agents
assert read == [('stand-in', 50)], read
assert once == 50, once
assert outcomes == {'nothing_found': 38, 'proposed': 11, 'needs_person': 1}, outcomes
assert sent == [6], sent
assert dict(Counter(kind for kind, _, _, _ in proposed)) == {
    'weeds': 3,
    'mildew': 4,
    'mailbox': 4,
    'lawn': 1,
}, Counter(kind for kind, _, _, _ in proposed)
assert [(command, status, str(by)) for _, command, status, by in proposed] == [
    ('record_inspection_finding', 'pending', agent)
] * 12, proposed
assert with_a_finding == 11, with_a_finding
assert carried_out == {'findings': 0, 'violations': 0, 'closings proposed': 0}, carried_out
print('the Inspection agent read the round of 2025-05-12 of $ASSOC with a stand-in: 50 readings, 38 with nothing found, 11 with a finding proposed and 1 that needs a person; 12 findings proposed, 3 of weeds, 4 of mildew, 4 of the mailbox and 1 of the lawn, all waiting, and nothing carried out')
"
