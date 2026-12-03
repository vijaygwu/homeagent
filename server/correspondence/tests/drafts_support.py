"""What the tests of the Owner reply agent's drafts share, beside
`support.py` (docs/specs/m4-2-2-owner-reply-agent.md): the agent, a
proposal of `finalize_owner_reply` made as that agent, the payload of
`log_owner_reply_draft`, a draft that waits and one that needs a person,
each made through the action layer as the runner makes them, and a
proposal decided by a person.

Not a test module. Every name, address and text here is made up.

No model is asked and no runner is run here: what a reply would hold is
written out by the test that needs it. The tests of the runner, of the
Agents page and of the demo stand on these too.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.models import Agent, Proposal
from conftest import executed, run_command
from correspondence import rules
from correspondence.commands.finalize_owner_reply import FinalizeOwnerReplyPayload
from correspondence.models import OwnerEmail, OwnerReplyDraft
from correspondence.tests.support import part, section
from ledger.tests.actors import system_actor

# The name the runner gives its agent, and the key it makes it under,
# written out here and not imported.
AGENT_NAME = "Owner reply agent"
AGENT_KEY = "owner-reply-agent:create_agent"
FINALIZE = "finalize_owner_reply"
LOG = "log_owner_reply_draft"

# The ten things a draft can come to and the ten rules a part can break,
# in the spec's order, written out here and not read from the code.
DISPOSITIONS = (
    "drafted",
    "nothing_to_cite",
    "nothing_usable",
    "invalid_answer",
    "refused",
    "truncated",
    "unparsed",
    "too_large",
    "tag_in_text",
    "blocked",
)
PART_RULES = (
    "unusable_text",
    "no_source",
    "malformed_source",
    "unknown_source",
    "unpaired_quotation",
    "false_quotation",
    "unquoted_section",
    "figure_not_stated",
    "uncited_figure",
    "stray_digit",
)
# The words the runner stores for a draft that needs a person, by the
# disposition, written out from the spec's table.
REASONS = {
    "nothing_to_cite": "the reply held no answer",
    "nothing_usable": "no answer of the reply could be used",
    "invalid_answer": "the reply held more than a draft may",
    "refused": "the model declined to answer",
    "truncated": "the reply was cut short",
    "unparsed": "the reply could not be read",
    "too_large": "the request was too large to send",
    "tag_in_text": "the email holds a line that is never sent",
}

# An answer that quotes the whole body of section 1 of the declaration of
# the fixture's first company, which is in force, as the world's own
# replies quote a section.
QUOTED = 'In the declaration: "The community is known as Alder Association 1."'


def reply_agent(company_id: UUID) -> Actor:
    """The company's agent named `Owner reply agent`, as an actor: found by
    its name, or made as the system actor under the runner's own key, as
    the runner makes it. The company must be set."""
    agent = Agent.objects.filter(name=AGENT_NAME).first()
    if agent is None:
        made = run_command(
            "create_agent", {"name": AGENT_NAME}, system_actor(company_id), AGENT_KEY
        )
        assert made.outcome == "executed" and made.result is not None, made
        agent = Agent.objects.get(pk=made.result["agent_id"])
    return Actor.for_agent(agent)


def letter_digest(email_id: UUID | str, body: dict[str, Any]) -> str:
    """The digest of the letter `finalize_owner_reply` would make of a
    reply's body today, by the one function the command asks, as the
    runner asks it before it proposes."""
    payload = FinalizeOwnerReplyPayload.model_validate(
        {"email_id": str(email_id), **body, "letter_sha256": "0" * 64}
    )
    drafted = rules.reply_draft(
        OwnerEmail.objects.get(pk=payload.email_id),
        payload.association_id,
        payload.unit_id,
        payload.parts,
    )
    assert isinstance(drafted, rules.ReplyDraft), drafted
    return drafted.letter_sha256


def propose_reply(
    agent: Actor,
    email_id: UUID | str,
    body: dict[str, Any],
    letter_sha256: str | None = None,
) -> UUID:
    """Call `finalize_owner_reply` as the agent, with the digest of the
    letter of the day, or with that one: the call is held as a proposal,
    whose id this gives."""
    outcome = run_command(
        FINALIZE,
        {
            "email_id": str(email_id),
            **body,
            "letter_sha256": letter_sha256 or letter_digest(email_id, body),
        },
        agent,
    )
    assert outcome.outcome == "proposed" and outcome.result is not None, outcome
    return UUID(outcome.result["proposal_id"])


def log_payload(
    email_id: UUID | str,
    agent: Actor | UUID | str,
    association_id: UUID | str,
    /,
    **fields: Any,
) -> dict[str, Any]:
    """A payload of `log_owner_reply_draft`: a draft by the stand-in that
    needs a person since the reply held no answer, unless `fields` say
    otherwise, which may name the email, the agent or the association
    again. Every name of the payload is written out."""
    agent_id = agent.id if isinstance(agent, Actor) else agent
    return {
        "email_id": str(email_id),
        "agent_id": str(agent_id),
        "association_id": str(association_id),
        "unit_id": None,
        "sections_sent": 0,
        "outcome": "needs_person",
        "disposition": "nothing_to_cite",
        "proposal_id": None,
        "reason": REASONS["nothing_to_cite"],
        "unusable": [],
        "left_open": [],
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **fields,
    }


def waits_as(proposal_id: UUID | str) -> dict[str, Any]:
    """The fields of a payload whose draft waits as that proposal."""
    return {
        "outcome": "proposed",
        "disposition": "drafted",
        "proposal_id": str(proposal_id),
        "reason": None,
    }


def unusable(place: int, rule: str, point: str | None = None) -> dict[str, Any]:
    """One part of a reply that code left out, as the payload names it."""
    return {"part": place, "rule": rule, "point": point}


def log_draft(company_id: UUID, payload: dict[str, Any]) -> CommandOutcome:
    """Send `log_owner_reply_draft` as the system actor, and give the
    call's outcome."""
    return run_command(LOG, payload, system_actor(company_id))


@dataclass(frozen=True)
class Draft:
    """A draft the tests made: its row's id, its email, the agent, and the
    proposal it waits as, or none for one that needs a person."""

    draft_id: UUID
    email_id: UUID
    agent: Actor
    proposal_id: UUID | None

    @property
    def row(self) -> OwnerReplyDraft:
        return OwnerReplyDraft.objects.get(pk=self.draft_id)

    @property
    def its_proposal(self) -> UUID:
        """The id of the proposal a draft that waits waits as."""
        assert self.proposal_id is not None
        return self.proposal_id

    @property
    def proposal(self) -> Proposal:
        return Proposal.objects.get(pk=self.its_proposal)


def a_draft_that_waits(
    company_id: UUID,
    email_id: UUID,
    body: dict[str, Any],
    **fields: Any,
) -> Draft:
    """A draft of an email that waits for a person, as the runner leaves
    one: the agent's call of `finalize_owner_reply` with that body, which
    is held as a proposal, and the system's record of it, which names the
    body's association, the home `fields` give or none, and one section
    sent unless they say otherwise. The company must be set."""
    agent = reply_agent(company_id)
    proposal_id = propose_reply(agent, email_id, body)
    payload = log_payload(
        email_id,
        agent,
        body["association_id"],
        **{"sections_sent": 1, **waits_as(proposal_id), **fields},
    )
    result = executed(LOG, payload, system_actor(company_id))
    return Draft(UUID(result["draft_id"]), email_id, agent, proposal_id)


def a_draft_that_needs_a_person(
    company_id: UUID,
    email_id: UUID,
    association_id: UUID | str,
    **fields: Any,
) -> Draft:
    """A draft of an email that needs a person, as the runner leaves one:
    the system's record alone, with no proposal. The company must be
    set."""
    agent = reply_agent(company_id)
    result = executed(
        LOG,
        log_payload(email_id, agent, association_id, **fields),
        system_actor(company_id),
    )
    return Draft(UUID(result["draft_id"]), email_id, agent, None)


def quoting_body(
    association_id: UUID | str,
    document_id: UUID | str,
    *,
    unit_id: UUID | str | None = None,
) -> dict[str, Any]:
    """The body of a reply of one part that quotes section 1 of the
    declaration of the fixture's first company, for that association and
    for no home unless one is given."""
    return {
        "association_id": str(association_id),
        "unit_id": None if unit_id is None else str(unit_id),
        "parts": [part(QUOTED, section(document_id, "1"), point="What it is called")],
    }


def reject(actor: Actor, proposal_id: UUID | str, reason: str | None = None) -> None:
    """A person rejects a proposal, which must be carried out."""
    executed(
        "reject_proposal", {"proposal_id": str(proposal_id), "reason": reason}, actor
    )
