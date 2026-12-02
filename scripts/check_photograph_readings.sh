#!/bin/sh
# The photograph readings check (criterion 14 of
# docs/specs/m4-7-2-photograph-reading.md). Runs on the host, like the
# Makefile, after scripts/check_close_desk_closed.sh and before the
# browser file of the agent that reads the photographs, on the full world
# that scripts/check_full_world.sh loaded and whose inspections
# scripts/check_inspections.sh recorded, and stops at the first failing
# command. It calls no model and needs no API key: the photographs are
# read with a stand-in for the model, which is handed the scene of every
# picture the world's file names and reads no picture.
#
# It stands after the browser files under web/e2e/, which hold what waits
# and which runs there are: run before them the seed would break six of
# them. So by now web/e2e/inspections.spec.ts has, as a manager, recorded
# a finding on the home with the new lawn condition, recorded a finding on
# the first home whose condition is still there, closed the violation of
# the first home whose one condition is gone, and started a third round,
# the rows web/e2e/inspections-rows.ts names. The inbox's own browser file
# stays the last browser file, with scripts/check_return_by.sh after it.
#
# The first command has the Inspection agent read the photographs of the
# latest round the world's file gives `assoc-001`, the round of
# 2025-03-10, and not the round the browser file started since, and then
# has code propose closings. The company's audit entries are counted
# before and after it: it makes 112 calls, each with its entry. The second
# runs the same command again, which must execute nothing: the entries are
# counted again. The third reads in the database that the company holds
# one Inspection agent; 96 readings, each of that round and by the
# stand-in: 88 with nothing found, 5 with a finding proposed and 3 that
# need a person; 5 proposals of a finding, 3 on homes that hold a
# violation of that kind that is not closed, whose condition is still
# there, and 2 on homes that hold none, whose condition is new; and 5
# proposals to close; that all ten proposals wait; that ten of the agent's
# calls ended `proposed` and none any other way; and that no finding and
# no closing is recorded as an agent's. The same command is the 69th step
# of the demo a hosted copy shows (`DEMO_STEPS` of server/world/demo.py),
# where nobody has recorded a thing by hand and its counts are 98, 7, 3,
# 88 and 6: scripts/check_prod.sh reads those.
#
# protects=the agent's reading of a round goes through the action layer,
# with no model call and no key, once, on a copy a person has used, and
# nothing of it is carried out before a person decides;
# fails_when=the seed is refused or stops, its first run makes another
# number of calls than 112, its second executes a command, or the company
# does not hold exactly those readings and those ten proposals, each
# waiting, or a finding or a closing came of the agent's calls;
# no_claim=`assoc-001`, seed 1, one round; the stand-in is no model, and
# what a model makes of a picture is `make eval-inspection-agent`'s; which
# homes the readings and the proposals are of is held by
# server/agents/tests/test_photograph_readings_demo.py, at the small
# scale; what the pages show of them, and that approving a proposal
# records a finding or closes a violation as the person, is the browser
# file's, which runs next.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
ASSOC=assoc-001
COUNT="from pathlib import Path; from world.demo import audit_entry_count; print('audit entries:', audit_entry_count(Path('$WORLD')))"

seed() {
  docker compose run --rm server uv run manage.py seed_photograph_readings --dir "$WORLD" --association "$ASSOC"
}
audit_entries() {
  docker compose run --rm -T server uv run manage.py shell -c "$COUNT" | grep '^audit entries:'
}

start=$(audit_entries)
seed
before=$(audit_entries)
calls=$((${before#audit entries: } - ${start#audit entries: }))
if [ "$calls" != 112 ]; then
  echo "the first seed_photograph_readings made $calls calls and not 112: $start before it, $before after it" >&2
  exit 1
fi
seed
after=$(audit_entries)
if [ "$before" != "$after" ]; then
  echo "the second seed_photograph_readings executed a command: $before before it, $after after it" >&2
  exit 1
fi
docker compose run --rm -T server uv run manage.py shell -c "
from collections import Counter
from pathlib import Path
from django.db import transaction
from actions.models import Agent, Proposal
from agents.lender_eval import company_of
from audit.models import AuditEntry
from inspections.models import (
    InspectionFinding,
    PhotographReading,
    PhotographReadingProposal,
    Violation,
    ViolationClosing,
    ViolationClosingProposal,
)
from tenancy.context import set_company
company = company_of(Path('$WORLD'))
association = company.association_ids['$ASSOC']
with transaction.atomic():
    set_company(company.id)
    agents = [str(agent.id) for agent in Agent.objects.filter(name='Inspection agent')]
    read = [
        (str(association_id), walked_on.isoformat(), model)
        for association_id, walked_on, model in PhotographReading.objects.values_list(
            'photograph__round__association_id', 'photograph__round__walked_on', 'model'
        )
    ]
    outcomes = dict(Counter(PhotographReading.objects.values_list('outcome', flat=True)))
    closed = ViolationClosing.objects.values('violation_id')
    findings = [
        (
            'still there'
            if Violation.objects.filter(unit_id=unit_id, kind=kind).exclude(pk__in=closed).exists()
            else 'new',
            command,
            status,
            str(agent_id),
        )
        for unit_id, kind, command, status, agent_id in PhotographReadingProposal.objects.values_list(
            'reading__photograph__unit_id',
            'kind',
            'proposal__command_name',
            'proposal__status',
            'proposal__proposed_by_agent_id',
        )
    ]
    closings = [
        (command, status, str(agent_id))
        for command, status, agent_id in ViolationClosingProposal.objects.values_list(
            'proposal__command_name', 'proposal__status', 'proposal__proposed_by_agent_id'
        )
    ]
    proposals = Proposal.objects.filter(proposed_by_agent_id__in=agents).count()
    calls = dict(
        Counter(
            AuditEntry.objects.filter(actor_type='agent', actor_id__in=agents).values_list(
                'command_name', 'outcome'
            )
        )
    )
    carried_out = {
        'findings': InspectionFinding.objects.filter(recorded_by_type='agent').count(),
        'closings': ViolationClosing.objects.filter(closed_by_type='agent').count(),
    }
assert len(agents) == 1, agents
(agent,) = agents
assert sorted(set(read)) == [(association, '2025-03-10', 'stand-in')], sorted(set(read))
assert len(read) == 96, len(read)
assert outcomes == {'nothing_found': 88, 'proposed': 5, 'needs_person': 3}, outcomes
assert sorted(findings) == sorted(
    [('still there', 'record_inspection_finding', 'pending', agent)] * 3
    + [('new', 'record_inspection_finding', 'pending', agent)] * 2
), findings
assert closings == [('close_violation', 'pending', agent)] * 5, closings
assert proposals == 10, proposals
assert calls == {
    ('record_inspection_finding', 'proposed'): 5,
    ('close_violation', 'proposed'): 5,
}, calls
assert carried_out == {'findings': 0, 'closings': 0}, carried_out
print('the Inspection agent read round 2 of $ASSOC with a stand-in: 96 readings, 88 with nothing found, 5 proposals of a finding, 3 on homes whose condition is still there and 2 new, 3 photographs that need a person, and 5 proposals to close; all ten wait and nothing is carried out')
"
