#!/bin/sh
# The drafted replies check (docs/specs/m4-2-2-owner-reply-agent.md, "What
# `make check` and the demo run"). Runs on the host, like the Makefile,
# after three more kinds' own browser file and before this piece's own
# browser file, on the full world that scripts/check_full_world.sh loaded,
# whose documents scripts/check_documents.sh and scripts/check_more_kinds.sh
# recorded and whose owners' emails scripts/check_owner_emails.sh took in,
# and stops at the first failing command. It calls no model and needs no
# API key: the replies are drafted with a stand-in for the model, which is
# handed what the world's own file says each of its emails asks and reads
# an email only to find it among those.
#
# It stands after every browser file that holds what waits and which runs
# and cards there are: each of them meets a company with no draft, and a
# sixth card on the Agents page whose counts hold nothing. By now the
# owners' emails' own browser file has, as a manager, answered the
# question on what is owed, set the complaint aside and added one email
# through the form, so that eleven emails are not finished: ten of the
# world's, and that one, which is no line of the world's file. This
# piece's own browser file, web/e2e-owner-replies/owner-reply-drafts.spec.ts,
# runs directly after this script, alone. The inbox's own browser file
# stays the last browser file, with scripts/check_return_by.sh after it,
# and opens no owner's email.
#
# The first command writes the Owner reply agent's golden file beside the
# world, 400 made-up emails with what is right for each; it exits 1 unless
# the file has the hash pinned in the code. Nothing here runs the eval.
# The second has the agent draft, with the stand-in, the emails of the
# world's file that the company holds and nobody has finished. The
# company's audit entries are counted before and after it: it makes 16
# calls, one that makes the agent, seven that propose a reply and eight
# that record a draft, each with its entry. The third runs the same
# command again, which must execute nothing: the entries are counted
# again. The last reads in the database that the company holds one Owner
# reply agent; eight drafts, each by the stand-in: seven proposed, the five
# questions on a fact that the world did not reply to, the question on a
# payment and the email of the owner of two homes, and one that needs a
# person, the broken light, with nothing to cite; that the seven proposals
# are of `finalize_owner_reply`, by that agent, and wait; that seven of
# the agent's calls ended `proposed` and none any other way; that the
# emails are, by the one rule of an email's status
# (server/correspondence/status.py), 3 new, 7 drafted, 1 that needs a
# person, 5 replied and 2 set aside; and that no reply and no setting
# aside is of this run: the company holds the five replies and the seven
# handlings it held before it. The same command is the 77th step of the
# demo a hosted copy shows (`DEMO_STEPS` of server/world/demo.py), where
# nobody has answered an email by hand and its counts are ten drafts,
# eight proposed and two that need a person: scripts/check_prod.sh reads
# those.
#
# protects=the agent's drafts of the world's emails go through the action
# layer, with no model call and no key, once, on a copy a person has
# used, and nothing of them is carried out before a person decides;
# fails_when=the golden file's hash differs, the seed is refused or stops,
# its first run makes another number of calls than 16, its second
# executes a command, the company does not hold exactly those drafts and
# those seven proposals, each waiting, an email's status is another, or a
# reply or a setting aside came of the run;
# no_claim=seed 1; the emails are made up, written for this project; the
# stand-in is no model, and what a model makes of an email is `make
# eval-owner-reply-agent`'s; which email holds which answer, and that each
# answer is held to the world's key, is
# server/agents/tests/test_owner_reply_seed.py's, at the small scale; what
# the pages show of the drafts, and that approving a proposal stores the
# reply as the person, is the browser file's, which runs next.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full
COUNT="from pathlib import Path; from world.demo import audit_entry_count; print('audit entries:', audit_entry_count(Path('$WORLD')))"

seed() {
  docker compose run --rm server uv run manage.py seed_owner_reply_drafts --dir "$WORLD"
}
audit_entries() {
  docker compose run --rm -T server uv run manage.py shell -c "$COUNT" | grep '^audit entries:'
}

make owner-reply-golden SEED=1 SCALE=full
make owner-reply-repair-golden SEED=1 SCALE=full
start=$(audit_entries)
seed
before=$(audit_entries)
calls=$((${before#audit entries: } - ${start#audit entries: }))
if [ "$calls" != 16 ]; then
  echo "the first seed_owner_reply_drafts made $calls calls and not 16: $start before it, $before after it" >&2
  exit 1
fi
seed
after=$(audit_entries)
if [ "$before" != "$after" ]; then
  echo "the second seed_owner_reply_drafts executed a command: $before before it, $after after it" >&2
  exit 1
fi
docker compose run --rm -T server uv run manage.py shell -c "
from collections import Counter
from pathlib import Path
from django.db import transaction
from actions.models import Agent, Proposal
from agents.lender_eval import company_of
from audit.models import AuditEntry
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReply, OwnerReplyDraft
from correspondence.status import OWNER_EMAIL_STATUSES, owner_emails_not_finished, owner_emails_with_status
from tenancy.context import set_company
company = company_of(Path('$WORLD'))
with transaction.atomic():
    set_company(company.id)
    agents = [str(agent.id) for agent in Agent.objects.filter(name='Owner reply agent')]
    drafts = sorted(
        Counter(
            OwnerReplyDraft.objects.values_list('outcome', 'disposition', 'model', 'prompt_version')
        ).items()
    )
    drafted_by = sorted({str(agent_id) for agent_id in OwnerReplyDraft.objects.values_list('agent_id', flat=True)})
    proposals = sorted(
        Counter(
            (command, status, str(agent_id))
            for command, status, agent_id in OwnerReplyDraft.objects.filter(
                proposal__isnull=False
            ).values_list('proposal__command_name', 'proposal__status', 'proposal__proposed_by_agent_id')
        ).items()
    )
    of_the_agent = Proposal.objects.filter(proposed_by_agent_id__in=agents).count()
    calls = dict(
        Counter(
            AuditEntry.objects.filter(actor_type='agent', actor_id__in=agents).values_list(
                'command_name', 'outcome'
            )
        )
    )
    statuses = {
        status: OwnerEmail.objects.filter(owner_emails_with_status(status)).count()
        for status in OWNER_EMAIL_STATUSES
    }
    not_finished = OwnerEmail.objects.filter(owner_emails_not_finished()).count()
    emails = OwnerEmail.objects.count()
    replies = OwnerReply.objects.count()
    handlings = OwnerEmailHandling.objects.count()
    by_an_agent = AuditEntry.objects.filter(
        actor_type__in=['agent', 'system'],
        command_name__in=['finalize_owner_reply', 'set_owner_email_aside'],
        outcome='executed',
    ).count()
found = {
    'agents named Owner reply agent': len(agents),
    'drafts by outcome, disposition, model and version': drafts,
    'agents the drafts are of': drafted_by,
    'proposals the drafts name': proposals,
    'proposals of the agent': of_the_agent,
    'the calls of the agent': calls,
    'emails by status': statuses,
    'emails not finished': not_finished,
    'emails': emails,
    'replies': replies,
    'handlings': handlings,
    'replies and settings aside carried out for an agent or the system': by_an_agent,
}
agent = agents[0] if len(agents) == 1 else None
wanted = {
    'agents named Owner reply agent': 1,
    'drafts by outcome, disposition, model and version': [
        (('needs_person', 'nothing_to_cite', 'stand-in', 'stand-in'), 1),
        (('proposed', 'drafted', 'stand-in', 'stand-in'), 7),
    ],
    'agents the drafts are of': [agent],
    'proposals the drafts name': [(('finalize_owner_reply', 'pending', agent), 7)],
    'proposals of the agent': 7,
    'the calls of the agent': {('finalize_owner_reply', 'proposed'): 7},
    'emails by status': {'new': 3, 'drafted': 7, 'needs_person': 1, 'replied': 5, 'set_aside': 2},
    'emails not finished': 11,
    'emails': 18,
    'replies': 5,
    'handlings': 7,
    'replies and settings aside carried out for an agent or the system': 0,
}
assert found == wanted, found
print('the company holds one Owner reply agent and its eight drafts by the stand-in, seven proposed and one that needs a person; the seven proposals of finalize_owner_reply wait; 3 emails are new, 7 drafted, 1 needs a person, 5 are replied and 2 set aside; and no reply and no setting aside came of the run')
"
