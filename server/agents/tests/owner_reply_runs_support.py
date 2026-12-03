"""What the tests of the Owner reply agent's runs and of its card share
(docs/specs/m4-2-2-owner-reply-agent.md, "The Agents page"): a desk at
which owners' emails are taken in, drafted as the agent's runner logs a
draft, and decided or finished as a person does it.

Not a test module. Every name, address and text here is made up.

A draft is made here through the commands and with no model: the
company's agent of the runner's own name calls `finalize_owner_reply`,
which ends `proposed`, under the runner's key for that email, and the
system actor calls `log_owner_reply_draft` under the runner's key for the
log, so that a run's trail finds both as it finds the runner's own. The
runner itself is held by its own tests.

The ground is the shared fixture's company: its first association has
books and a declaration whose section 1 is in force; its home `101` is
owned by the company's first person, whose record holds
`CompanyData.owner_email`, and its six figures are `SHEET_OF_101` of the
owners' emails' own test support.
"""

from dataclasses import dataclass
from functools import cached_property
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.tests.world import World
from agents.owner_reply import AGENT_NAME
from conftest import ApiClient, CompanyData, agent_actor, executed, run_command
from correspondence.tests.commands_support import SHEET_OF_101
from correspondence.tests.support import (
    figure,
    finalize,
    finalize_payload,
    part,
    read_letter,
    receive,
    reply_body,
    section,
    set_aside,
)
from ledger.tests.actors import system_actor

FINALIZE = "finalize_owner_reply"
LOG = "log_owner_reply_draft"
# The fixed text a test's drafts are logged under, and the model's name.
MODEL = "scripted"
PROMPT_VERSION = "v1"
# What the runner stores for a reply that held no answer, as the spec's
# table of what becomes of a reply gives it.
NO_ANSWER = "the reply held no answer"
# Texts of a draft, each with a word no other text of a run holds: what a
# part was to answer, an answer, a point left open, and a reason.
POINT = "Whether a quokka may be kept"
ANSWER = 'The declaration says: "Okapi sentence."'
OPEN_POINT = "A numbat in the hallway"
# What a run's steps and a card must not hold: a word of a point, of an
# answer, of an open point or of an email's text.
NOT_IN_A_STEP = ("quokka", "Okapi", "numbat", "second cat")


@dataclass(frozen=True)
class Draft:
    """One email as the agent's runner left it: the email, the row of
    `owner_reply_draft`, and the proposal the draft waits as, or none for
    a draft that needs a person."""

    email_id: UUID
    draft_id: UUID
    proposal_id: UUID | None

    @property
    def run_id(self) -> str:
        """The id of the run that is this draft."""
        return f"owner-reply-draft:{self.draft_id}"


@dataclass
class ReplyDesk:
    """A company as its Owner reply agent and its staff work on its
    owners' emails."""

    world: World
    # The company's agent of the runner's own name.
    agent: Actor

    @property
    def company(self) -> CompanyData:
        return self.world.company

    @property
    def association_id(self) -> UUID:
        """The fixture's first association, whose declaration the drafts
        here cite."""
        return self.company.association_ids[0]

    @property
    def home_id(self) -> UUID:
        """The fixture's home `101`, which the first person owns."""
        return self.company.unit_ids[0]

    @cached_property
    def client(self) -> ApiClient:
        """The manager, signed in: the letter's reading is asked as that
        person."""
        return self.world.client("manager")

    @property
    def owner_line(self) -> str:
        """A sender's line that holds the address of the fixture's first
        person, who owns the home `101`."""
        return f"Made-up Owner <{self.company.owner_email}>"

    # --- An email --------------------------------------------------------------

    def email(self, subject: str = "A question about the rules", **fields: Any) -> UUID:
        """Take an email in, from the owner of `101` unless another
        sender's line is given, as the system actor."""
        from_address = fields.pop("from_address", self.owner_line)
        return receive(
            system_actor(self.company.id), from_address, subject=subject, **fields
        )

    # --- What the agent's runner leaves ----------------------------------------

    def a_section_part(self) -> dict[str, Any]:
        """A part that cites section 1 of the fixture's declaration."""
        return part(ANSWER, section(self.company.document_id, "1"), point=POINT)

    def a_figure_part(self) -> dict[str, Any]:
        """A part that cites what the home `101` owes, as its sheet gives
        it."""
        value = SHEET_OF_101["owed"]
        return part(
            f"Amount owed: {value}.", figure("owed", value), point="What is owed"
        )

    def propose(
        self,
        email_id: UUID,
        parts: list[dict[str, Any]],
        *,
        unit_id: UUID | None = None,
        agent: Actor | None = None,
    ) -> UUID:
        """The agent's call of `finalize_owner_reply` for an email, with
        the digest of the letter the reading gives for those parts, under
        the runner's key: the proposal it ends as."""
        body = reply_body(self.company, parts, unit_id=unit_id)
        read = read_letter(self.client, email_id, body)
        assert read.status_code == 200, read.content
        outcome = run_command(
            FINALIZE,
            finalize_payload(email_id, body, read.json()["letter_sha256"]),
            agent or self.agent,
            f"owner-reply-agent:{email_id}",
        )
        assert outcome.outcome == "proposed", outcome
        assert outcome.result is not None
        return UUID(outcome.result["proposal_id"])

    def log(
        self,
        email_id: UUID,
        *,
        proposal_id: UUID | None = None,
        disposition: str | None = None,
        reason: str | None = None,
        unit_id: UUID | None = None,
        sections_sent: int = 2,
        unusable: list[dict[str, Any]] | None = None,
        left_open: list[str] | None = None,
        agent_id: UUID | None = None,
    ) -> UUID:
        """The system actor's record of what the agent made of an email,
        under the runner's key for the log: the draft's id. With a
        proposal the draft is `proposed`; with none it needs a person,
        for the reason given or because the reply held no answer."""
        proposed = proposal_id is not None
        payload = {
            "email_id": str(email_id),
            "agent_id": str(agent_id or self.agent.id),
            "association_id": str(self.association_id),
            "unit_id": None if unit_id is None else str(unit_id),
            "sections_sent": sections_sent,
            "outcome": "proposed" if proposed else "needs_person",
            "disposition": disposition
            or ("drafted" if proposed else "nothing_to_cite"),
            "proposal_id": None if proposal_id is None else str(proposal_id),
            "reason": None if proposed else (reason or NO_ANSWER),
            "unusable": unusable or [],
            "left_open": left_open or [],
            "model": MODEL,
            "prompt_version": PROMPT_VERSION,
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        }
        outcome = run_command(
            LOG,
            payload,
            system_actor(self.company.id),
            f"owner-reply-agent:log:{email_id}",
        )
        assert outcome.outcome == "executed", outcome
        assert outcome.result is not None
        return UUID(outcome.result["draft_id"])

    def drafted(
        self,
        email_id: UUID | None = None,
        parts: list[dict[str, Any]] | None = None,
        *,
        unit_id: UUID | None = None,
        **logged: Any,
    ) -> Draft:
        """An email with a draft that waits as a proposal: one part that
        cites a section, unless other parts are given. The proposal names
        the home only where one is given; the draft's row names the home
        whose sheet was sent, the same one unless `sheet_of` says
        another."""
        email_id = email_id or self.email()
        sheet_of = logged.pop("sheet_of", unit_id)
        proposal_id = self.propose(
            email_id, parts or [self.a_section_part()], unit_id=unit_id
        )
        draft_id = self.log(
            email_id, proposal_id=proposal_id, unit_id=sheet_of, **logged
        )
        return Draft(email_id=email_id, draft_id=draft_id, proposal_id=proposal_id)

    def stopped(self, email_id: UUID | None = None, **logged: Any) -> Draft:
        """An email whose draft needs a person: no proposal, and the
        disposition and the reason given, or a reply that held no
        answer."""
        email_id = email_id or self.email()
        draft_id = self.log(email_id, **logged)
        return Draft(email_id=email_id, draft_id=draft_id, proposal_id=None)

    # --- What a person then does -----------------------------------------------

    def approve(self, draft: Draft, role: str = "manager") -> None:
        """Finalize as drafted: one approval, which carries the reply out
        as that person."""
        executed(
            "approve_proposal",
            {"proposal_id": str(draft.proposal_id)},
            self.world.actors[role],
        )

    def reject(
        self, draft: Draft, role: str = "manager", reason: str | None = None
    ) -> None:
        payload = {"proposal_id": str(draft.proposal_id)}
        if reason is not None:
            payload["reason"] = reason
        executed("reject_proposal", payload, self.world.actors[role])

    def reply_by_hand(self, email_id: UUID, role: str = "manager") -> None:
        """A person's own reply to an email, through the letter's reading:
        one part, which cites the amendment's section in force."""
        body = reply_body(
            self.company,
            [
                part(
                    "A person wrote this answer.",
                    section(self.company.amendment_id, "2"),
                )
            ],
        )
        finalize(self.client, self.world.actors[role], email_id, body)

    def with_changes(self, draft: Draft, role: str = "manager") -> None:
        """Finalize with changes, as the page does it: the person's own
        reply, and then the draft's proposal rejected."""
        self.reply_by_hand(draft.email_id, role)
        self.reject(draft, role, "finalized with changes")

    def aside(self, email_id: UUID, role: str = "manager") -> None:
        """A person sets an email aside."""
        outcome = set_aside(self.world.actors[role], email_id)
        assert outcome.outcome == "executed", outcome

    def drafted_then_aside(self, draft: Draft, role: str = "manager") -> None:
        """Set a drafted email aside, as the page does it: the email set
        aside, and then the draft's proposal rejected."""
        self.aside(draft.email_id, role)
        self.reject(draft, role, "email set aside")


def build_reply_desk(world: World, agent_name: str = AGENT_NAME) -> ReplyDesk:
    """A desk on a world's company, with an agent of the runner's own
    name, or of another, made by the admin. The company is left set."""
    made = executed("create_agent", {"name": agent_name}, world.admin)
    return ReplyDesk(world=world, agent=agent_actor(UUID(made["agent_id"])))
