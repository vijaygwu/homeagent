"""manage.py seed_owner_questions: six questions of one owner of the loaded
world, read by the homeowner assistant's stand-in
(docs/specs/m4-3-homeowner-assistant.md, "The stand-in and the demo"). For
the demo a hosted copy shows and for `make check`; it calls no model.

The owner is the first owner of the first home of `assoc-001`, by the
home's key, who owns that home and no other. Where that person has no
login, the manager the world assigns the association invites them and the
invite is used at once, with a random password that is kept and printed
nowhere: a visitor who wants to be that owner invites them again. A login
that is there is used as it is, with no invite and no password.

Four of the suggested questions are asked. What is owed, the last payment
and the pets wait as proposals, and that manager approves the roof. Of two
more, which the stand-in does not know, one needs a person and one has the
manager's reply.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a database
that people have used. Each part is done where its row is not there, so a
second run executes nothing, whatever a visitor has done since, and a run
that stopped part of the way is finished by the next. Where the login is
shut, or a call is refused, it says so in one line, leaves the rest and
exits 0: a release that fails is a deploy that fails.
"""

import secrets
from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from actions.execute import CommandOutcome, execute
from agents.homeowner_assistant import answer_questions
from agents.homeowner_assistant_model import StandInHomeownerModel
from agents.invoice import RunStopped
from assistant import asking
from assistant.models import (
    AssistantReading,
    OwnerQuestion,
    OwnerQuestionHandling,
)
from assistant.status import owner_questions_with_status
from audit.models import AuditEntry
from packets.management.commands.make_packet import assigned_staff_key, staff_actor
from portal import logins
from portal.models import PortalUser
from tenancy.context import set_company
from world.replay import ReplayError, Target, idempotency_key, read_target

ASSOCIATION = "assoc-001"

OWED = "How much do I owe?"
LAST_PAYMENT = "Did you receive my last payment?"
PETS = "How many pets may I keep?"
ROOF = "Who repairs my roof?"
# Two the stand-in does not know: made up, for the demo.
KEY = "Can I get a second key for the pool gate?"
ROAD = "When will the road be repaved?"
ROAD_REPLY = (
    "No day is set yet. The board has asked for prices for the work.\n"
    "We will write to every owner once a day is chosen."
)
# In the order they are asked.
QUESTIONS = (OWED, LAST_PAYMENT, PETS, ROOF, KEY, ROAD)


class Left(Exception):
    """The rest of the seed is left undone, for a reason said in one line
    that names no person and holds nothing of a login."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def the_owner(target: Target) -> tuple[UUID, UUID]:
    """The person who asks and their home: of the association's homes, by
    key, the first whose first owner owns that home and no other."""
    homes = sorted(
        unit["key"]
        for unit in target.world.get("units", [])
        if unit["association"] == target.association_key
    )
    persons_of = {
        one["unit"]: one["persons"] for one in target.world.get("ownerships", [])
    }
    owned: dict[str, int] = {}
    for persons in persons_of.values():
        for person in persons:
            owned[person] = owned.get(person, 0) + 1
    for home in homes:
        first = next(iter(persons_of.get(home, [])), None)
        if first is not None and owned[first] == 1:
            ids = target.id_map
            return UUID(ids["persons"][first]), UUID(ids["units"][home])
    raise ReplayError(f"{target.association_key} has no owner of one home")


def _must(outcome: CommandOutcome, what: str) -> CommandOutcome:
    """The outcome of a call that was carried out. One that was not leaves
    the rest: its own audit entry stays."""
    if outcome.outcome != "executed":
        raise Left(f"{what} ended {outcome.error_code or outcome.outcome}")
    return outcome


class Seed:
    """The parts of the seed, each in a transaction of its own."""

    def __init__(self, target: Target) -> None:
        self.target = target
        self.staff_key = assigned_staff_key(target)
        self.person_id, self.unit_id = the_owner(target)

    def key(self, command: str, entity: str) -> str:
        return idempotency_key(self.target.world, command, f"owner-questions:{entity}")

    def as_the_manager(
        self, command: str, payload: dict[str, Any], entity: str
    ) -> CommandOutcome:
        return execute(
            command,
            payload,
            self.key(command, entity),
            staff_actor(self.target, self.staff_key),
        )

    def login(self) -> PortalUser:
        """The owner's login: the one that is there, or one made by an
        invite that is used at once."""
        refused: CommandOutcome | None = None
        with transaction.atomic():
            set_company(self.target.company_id)
            login = logins.login_of(self.person_id)
            if login is None:
                outcome = self.as_the_manager(
                    "invite_owner", {"person_id": str(self.person_id)}, "invite"
                )
                if outcome.outcome == "executed" and outcome.result is not None:
                    try:
                        return logins.set_password(
                            self.target.company_id,
                            UUID(outcome.result["invite_id"]),
                            secrets.token_urlsafe(32),
                        )
                    except (logins.LinkNotFound, logins.EmailInUse) as exc:
                        # None of the exception's own words: a login's.
                        raise Left(
                            f"the owner's invite could not be used "
                            f"({type(exc).__name__})"
                        ) from None
                refused = outcome
        if refused is not None:
            _must(refused, "invite_owner")
        assert login is not None
        if not login.is_active:
            raise Left("the owner's login is shut")
        return login

    def ask(self, login: PortalUser, text: str) -> UUID:
        """The question, asked once and read by the stand-in once."""
        # The same press each time, so that a later run finds the question.
        press = uuid5(NAMESPACE_URL, self.key("ask_owner_question", text))
        with transaction.atomic():
            set_company(self.target.company_id)
            outcome = asking.ask(login, self.unit_id, text, press)
        asked = _must(outcome, "ask_owner_question")
        assert asked.result is not None
        question_id = UUID(asked.result["question_id"])
        with transaction.atomic():
            set_company(self.target.company_id)
            unread = OwnerQuestion.objects.filter(
                owner_questions_with_status("new"), pk=question_id
            ).exists()
        if unread:
            try:
                answer_questions(
                    self.target.company_id, [question_id], StandInHomeownerModel()
                )
            except RunStopped as exc:
                raise Left(exc.reason) from None
        return question_id

    def approve(self, question_id: UUID) -> None:
        """Approve the proposed answer, where it still waits."""
        with transaction.atomic():
            set_company(self.target.company_id)
            reading = (
                AssistantReading.objects.select_related("proposal")
                .filter(question_id=question_id)
                .first()
            )
            if (
                reading is None
                or reading.proposal is None
                or reading.proposal.status != "pending"
                or OwnerQuestionHandling.objects.filter(
                    question_id=question_id
                ).exists()
            ):
                return
            outcome = self.as_the_manager(
                "approve_proposal", {"proposal_id": str(reading.proposal.id)}, "approve"
            )
        _must(outcome, "approve_proposal")

    def reply(self, question_id: UUID, text: str) -> None:
        """Reply, where nobody has finished the question."""
        with transaction.atomic():
            set_company(self.target.company_id)
            if OwnerQuestionHandling.objects.filter(question_id=question_id).exists():
                return
            outcome = self.as_the_manager(
                "reply_to_owner_question",
                {"question_id": str(question_id), "reply": text},
                "reply",
            )
        _must(outcome, "reply_to_owner_question")

    def run(self) -> None:
        login = self.login()
        for text in QUESTIONS:
            question_id = self.ask(login, text)
            if text == ROOF:
                self.approve(question_id)
            elif text == ROAD:
                self.reply(question_id, ROAD_REPLY)

    def entries(self) -> int:
        with transaction.atomic():
            set_company(self.target.company_id)
            return AuditEntry.objects.count()


class Command(BaseCommand):
    help = (
        "Ask, as one owner of assoc-001 of the world in a folder, six "
        "questions in the portal, and have the homeowner assistant read each "
        "with a stand-in, which calls no model. Three answers wait as "
        "proposals, one is approved and one question is replied to by the "
        "manager the world assigns, and one needs a person. The owner is "
        "invited and given a login with a random password that is printed "
        "nowhere, unless they have a login. Prints how many audit entries the "
        "company gained. Run again it executes nothing. Where the owner's "
        "login is shut, or a call is refused, it says so in one line, leaves "
        "the rest and exits 0."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            seed = Seed(read_target(options["dir"], ASSOCIATION))
        except ReplayError as exc:
            raise CommandError(exc.reason) from None
        before = seed.entries()
        try:
            seed.run()
        except Left as left:
            self.stdout.write(f"owners' questions: {left.reason}; the rest was left")
        except ReplayError as exc:
            raise CommandError(exc.reason) from None
        self.stdout.write(
            f"owners' questions: the company gained {seed.entries() - before} "
            "audit entries"
        )
