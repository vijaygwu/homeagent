"""Test support for the Owner reply agent's runner: a model that answers
what a test tells it to, replies written out for the fixture's first
association, senders made for a test, and what a run left in the database.

The fixture's company (`two_companies` of the shared conftest) gives the
ground: its first association has books, a declaration whose section 1 is
in force and whose section 2 an amendment has replaced, and the amendment,
whose own section 2 is in force; its one home, `101`, is owned since
2024-01-01 by the company's first person, whose record holds
`CompanyData.owner_email`, and is 15,000 cents ahead. So a request for an
email of that owner holds two documents, `D1` with the section `1` and
`D2` with the section `2`, and the six figures of the home `101`.

Not a test module. Every name, address and text here is made up.
"""

import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.models import Agent, CommandResult, Proposal
from actions.tests.world import World
from agents.owner_reply import AGENT_NAME, Drafted, draft_replies
from agents.owner_reply_model import (
    CURRENT_OWNER_REPLY_PROMPT,
    DraftPart,
    OwnerReply,
    OwnerReplyDraft,
    OwnerReplyRequest,
)
from agents.owner_reply_repair import Repair, RepairReply, RepairRequest
from agents.tests.owner_reply_support import figure, part, quoted, section
from conftest import CompanyData, executed
from correspondence.models import OwnerEmail, OwnerEmailHandling
from correspondence.models import OwnerReply as StoredReply
from correspondence.models import OwnerReplyDraft as DraftRow
from correspondence.status import OWNER_EMAIL_STATUSES, owner_emails_with_status
from correspondence.tests.commands_support import (
    SHEET_OF_101,
    TEXT_OF_FIGURE,
    new_address,
    new_home,
    new_person,
)
from correspondence.tests.support import receive

FINALIZE = "finalize_owner_reply"
LOG = "log_owner_reply_draft"

# The bodies of the fixture's sections, each one sentence: the
# declaration's section 1, which is in force; its section 2, which the
# amendment has replaced; and the amendment's section 2, which stands in
# its place.
NAME = "The community is known as Alder Association 1."
PETS_REPLACED = "A home may keep a cat or a dog, on a leash outdoors."
PETS = "A home may keep a cat, a dog or a caged bird."
# How the fixture's home `101` reads on its sheet.
PAID_AHEAD = f"{TEXT_OF_FIGURE['paid_ahead']}: {SHEET_OF_101['paid_ahead']}"

NAME_POINT = "What the community is called"
AHEAD_POINT = "What is paid ahead"
PETS_POINT = "Which pets a home may keep"


def name_part() -> DraftPart:
    """A usable part that quotes section 1 of the declaration, `D1`."""
    return part(quoted(NAME), section("D1", "1"), point=NAME_POINT)


def pets_part() -> DraftPart:
    """A usable part that quotes section 2 of the amendment, `D2`."""
    return part(quoted(PETS), section("D2", "2"), point=PETS_POINT)


def ahead_part() -> DraftPart:
    """A usable part that states what the home `101` is paid ahead, and
    cites that figure."""
    return part(f"{PAID_AHEAD}.", figure("paid_ahead"), point=AHEAD_POINT)


def drafted(*parts: DraftPart, left_open: Any = ()) -> OwnerReplyDraft:
    """A draft as a model returns it, built with no validation, so that a
    reply written out in a test can hold what the schema would not."""
    return OwnerReplyDraft.model_construct(parts=list(parts), left_open=list(left_open))


def no_draft(kind: Any) -> OwnerReply:
    """A reply that holds no draft: refused, truncated, unparsed or too
    large."""
    return OwnerReply(
        draft=None,
        no_draft=kind,
        model="scripted",
        prompt_version=CURRENT_OWNER_REPLY_PROMPT.version,
    )


# --- A scripted model ----------------------------------------------------------------

Scripted = OwnerReplyDraft | OwnerReply | BaseException
Script = Callable[[OwnerReplyRequest], Scripted]
# What a scripted reply states of its tokens.
TOKENS = (11, 7, 5, 3)
# What a scripted repair's reply states of its own.
REPAIR_TOKENS = (13, 2, 1, 4)


class ScriptedOwnerReplyModel:
    """A model that answers what a test tells it to, and keeps the
    requests it was given.

    It can be asked for an answer again
    (docs/specs/m4-2-3-owner-reply-repair.md): `repairs` holds what each
    repair's call returns, in order, each given once. A repair that was
    not scripted fails the test, so a test whose reply leaves a part out
    and scripts no repair cannot pass with the loop on by chance."""

    model_id = "scripted"

    def __init__(
        self, *answers: Scripted | Script, repairs: Iterable[Any] = ()
    ) -> None:
        self._answers = list(answers)
        self._repairs = list(repairs)
        self.requests: list[OwnerReplyRequest] = []
        # The repairs it was asked for, and the thread each call of
        # either kind came in.
        self.asked_again: list[RepairRequest] = []
        self.threads: list[int] = []

    @property
    def places(self) -> list[int]:
        """The places of the parts that were asked for again, in order."""
        return [asked.place for asked in self.asked_again]

    def repair(self, request: RepairRequest) -> RepairReply:
        self.asked_again.append(request)
        self.threads.append(threading.get_ident())
        if not self._repairs:
            raise AssertionError("an answer was asked for again and none was scripted")
        given = self._repairs.pop(0)
        if callable(given):
            given = given(request)
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, RepairReply):
            return given
        # One part, as a repair that did as it was asked returns it.
        return RepairReply(
            parts=(given,),
            no_parts=None,
            model=self.model_id,
            input_tokens=REPAIR_TOKENS[0],
            output_tokens=REPAIR_TOKENS[1],
            cache_read_tokens=REPAIR_TOKENS[2],
            cache_write_tokens=REPAIR_TOKENS[3],
        )

    def answer(self, request: OwnerReplyRequest) -> OwnerReply:
        self.requests.append(request)
        self.threads.append(threading.get_ident())
        if not self._answers:
            raise AssertionError("the model was called more often than scripted")
        # The last answer is given again for every further call.
        given = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if callable(given):
            given = given(request)
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, OwnerReply):
            return given
        return OwnerReply(
            draft=given,
            no_draft=None,
            model=self.model_id,
            prompt_version=request.prompt.version,
            input_tokens=TOKENS[0],
            output_tokens=TOKENS[1],
            cache_read_tokens=TOKENS[2],
            cache_write_tokens=TOKENS[3],
        )


def never_called() -> ScriptedOwnerReplyModel:
    """A model that fails the test where it is called at all."""
    return ScriptedOwnerReplyModel()


def no_pause(seconds: float) -> None:
    """Wait no time between two attempts of one call."""


# --- The desk ------------------------------------------------------------------------


@dataclass
class Post:
    """The fixture's company as the runner works on its owners' emails."""

    world: World
    # The repair every run of this desk is made with: None for the loop
    # off, which is the one-call agent.
    repair: Repair | None = None

    @property
    def company(self) -> CompanyData:
        return self.world.company

    @property
    def company_id(self) -> UUID:
        return self.company.id

    @property
    def association_id(self) -> UUID:
        """The fixture's first association, which has books and two
        documents."""
        return self.company.association_ids[0]

    @property
    def home_id(self) -> UUID:
        """The fixture's home `101`, of that association."""
        return self.company.unit_ids[0]

    @property
    def admin(self) -> Actor:
        return self.world.admin

    @property
    def manager(self) -> Actor:
        return self.world.actors["manager"]

    @property
    def owner_line(self) -> str:
        """A sender's line that holds the address of the fixture's first
        person, who owns the home `101` and no other."""
        return f"Made-up Owner <{self.company.owner_email}>"

    def email(self, from_address: str | None = None, **fields: Any) -> UUID:
        """Take an email in: from the owner of `101`, or from that line."""
        return receive(self.manager, from_address or self.owner_line, **fields)

    def owner(self, *association_ids: UUID) -> str:
        """A new person with an address of their own who owns a new home
        of each of the associations given, in that order: the address."""
        address = new_address(self.world)
        person_id = new_person(self.world, address)
        for association_id in association_ids:
            new_home(self.world, [person_id], association_id=association_id)
        return address

    def run(self, model: Any, *email_ids: UUID, **options: Any) -> list[Drafted]:
        """Run the runner on those emails, in that order, with no wait
        between two attempts unless the test hands one in, and with the
        desk's repair or none."""
        return draft_replies(
            self.company_id,
            list(email_ids),
            model,
            **{"pause": no_pause, "repair": self.repair, **options},
        )

    def set_level(self, level: str, association_id: UUID | None = None) -> None:
        """Set the level agents have for `finalize_owner_reply`, for the
        fixture's first association or for another."""
        executed(
            "set_autonomy_level",
            {
                "association_id": str(association_id or self.association_id),
                "command_name": FINALIZE,
                "level": level,
            },
            self.admin,
        )

    def agent(self) -> Agent:
        """The agent the runner made."""
        return Agent.objects.get(name=AGENT_NAME)

    def record(
        self, title: str, sections: list[tuple[str, str, str]], **more: Any
    ) -> UUID:
        """Record a document of the fixture's first association, or of
        another, as the admin: its id."""
        payload = {
            "association_id": str(self.association_id),
            "kind": "rules",
            "title": title,
            "effective_date": "2024-06-01",
            "sections": [
                {"number": number, "heading": heading, "body": body}
                for number, heading, body in sections
            ],
            **more,
        }
        return UUID(executed("record_document", payload, self.admin)["document_id"])

    def pay(self, cents: int = 2_500, unit_id: UUID | None = None) -> None:
        """Record a payment for the home `101`, or for another, as the
        admin, dated after the fixture's own."""
        executed(
            "record_owner_payment",
            {
                "unit_id": str(unit_id or self.home_id),
                "received_date": "2025-02-20",
                "amount_cents": cents,
                "method": "check",
                "reference": f"Made-up check {self.world.number()}",
            },
            self.admin,
        )


# --- What a run left -----------------------------------------------------------------


def draft_of(email_id: UUID) -> DraftRow | None:
    return DraftRow.objects.filter(email_id=email_id).first()


def the_draft(done: Drafted) -> DraftRow:
    """The row a run logged for an email."""
    assert done.draft_id is not None, done
    return DraftRow.objects.get(pk=done.draft_id)


def the_proposal(done: Drafted) -> Proposal:
    """The proposal a run made for an email."""
    assert done.proposal_id is not None, done
    return Proposal.objects.get(pk=done.proposal_id)


def proposals_of(email_id: UUID) -> list[Proposal]:
    """Every proposal of `finalize_owner_reply` whose stored payload names
    the email, whatever became of it."""
    return [
        proposal
        for proposal in Proposal.objects.filter(command_name=FINALIZE).order_by("id")
        if proposal.payload.get("email_id") == str(email_id)
    ]


def keys_of(email_id: UUID) -> list[str]:
    """The keys the runner's two calls for an email are stored under, of
    those that are stored."""
    return sorted(
        CommandResult.objects.filter(
            idempotency_key__in=[
                f"owner-reply-agent:{email_id}",
                f"owner-reply-agent:log:{email_id}",
            ]
        ).values_list("idempotency_key", flat=True)
    )


def nothing_of(email_id: UUID) -> bool:
    """Whether a run left neither a draft nor a proposal of an email, nor
    a stored key of either call."""
    return (
        draft_of(email_id) is None
        and proposals_of(email_id) == []
        and keys_of(email_id) == []
    )


def finished(email_id: UUID) -> bool:
    return OwnerEmailHandling.objects.filter(email_id=email_id).exists()


def status_of(email_id: UUID) -> str:
    """An email's status, by the one rule's conditions for a statement:
    the one status whose condition selects it."""
    (status,) = [
        status
        for status in OWNER_EMAIL_STATUSES
        if OwnerEmail.objects.filter(
            owner_emails_with_status(status), pk=email_id
        ).exists()
    ]
    return status


def reply_of(email_id: UUID) -> StoredReply | None:
    return StoredReply.objects.filter(email_id=email_id).first()
