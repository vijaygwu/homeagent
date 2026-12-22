"""manage.py seed_architectural_requests: two architectural requests of two
owners of the loaded world, each read by the architectural request agent's
stand-in (docs/specs/m4-8-architectural-request-agent.md, "The demo and the
gate"). For the demo a hosted copy shows and for `make check`; it calls no
model.

Each owner is the first owner of the first home of an association, by the
home's key, who owns that home and no other, as `seed_owner_questions` picks
one. The owner of `assoc-003` asks for a metal roof and the owner of
`assoc-001`, whose login `seed_owner_questions` made, for a pergola. Where
that person has no login, the manager the world assigns the association
invites them and the invite is used at once, with a random password that is
kept and printed nowhere. A login that is there is used as it is.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a database
that people have used. Each part is done where its row is not there, so a
second run executes nothing, whatever a visitor has done since, and a run
that stopped part of the way is finished by the next. The two requests are
independent: where one's login is shut, or a call for it is refused, it says
so in one line, goes on with the other and exits 0: a release that fails is a
deploy that fails.
"""

from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from agents.architectural_request import read_requests
from agents.architectural_request_stand_in import StandInRequestReader
from agents.invoice import RunStopped
from agents.management.commands import seed_owner_questions
from agents.management.commands.seed_owner_questions import Left
from architectural.models import Kind
from architectural.submitting import submit
from tenancy.context import set_company
from world.replay import ReplayError, Target, idempotency_key, read_target


@dataclass(frozen=True)
class Asked:
    """One request of the seed: whose, what kind and its text, which is one
    of the world's own."""

    association: str
    kind: Kind
    text: str


ROOF = Asked(
    "assoc-003", "roof", "Replace the roof with standing seam metal in dark bronze."
)
PERGOLA = Asked("assoc-001", "addition", "Add a pergola over the back patio.")
# In the order they are sent.
REQUESTS = (ROOF, PERGOLA)


class Seed(seed_owner_questions.Seed):
    """One request, with the owner's login and the keys' own name. The
    login is made as the owners' questions make theirs."""

    def __init__(self, target: Target, asked: Asked) -> None:
        super().__init__(target)
        self.asked = asked

    def key(self, command: str, entity: str) -> str:
        # The association is in it: the two owners are two invites.
        return idempotency_key(
            self.target.world,
            command,
            f"architectural-requests:{self.target.association_key}:{entity}",
        )

    def run(self) -> None:
        """The request, sent once and read by the stand-in once."""
        login = self.login()
        fields = {
            "unit_id": str(self.unit_id),
            "kind": self.asked.kind,
            "text": self.asked.text,
            "follows_id": None,
        }
        # The same press each time, so that a later run finds the request.
        press = uuid5(NAMESPACE_URL, self.key("submit_architectural_request", "send"))
        with transaction.atomic():
            set_company(self.target.company_id)
            outcome = submit(login, fields, press)
        if outcome.outcome != "executed" or outcome.result is None:
            raise Left(
                "submit_architectural_request ended "
                f"{outcome.error_code or outcome.outcome}"
            )
        # One that was read, or that no longer waits, is passed over there.
        try:
            read_requests(
                self.target.company_id,
                [UUID(outcome.result["request_id"])],
                StandInRequestReader(),
            )
        except RunStopped as exc:
            raise Left(exc.reason) from None


class Command(BaseCommand):
    help = (
        "Send, as one owner of assoc-003 and one of assoc-001 of the world in "
        "a folder, one architectural request each in the portal, and have the "
        "architectural request agent read each with a stand-in, which calls "
        "no model. Both proposed days wait for a person. An owner with no "
        "login is invited and given one with a random password that is "
        "printed nowhere. Prints how many audit entries the company gained. "
        "Run again it executes nothing. Where an owner's login is shut, or a "
        "call is refused, it says so in one line, goes on with the other "
        "request and exits 0."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            seeds = [
                Seed(read_target(options["dir"], asked.association), asked)
                for asked in REQUESTS
            ]
        except ReplayError as exc:
            raise CommandError(exc.reason) from None
        before = seeds[0].entries()
        for seed in seeds:
            try:
                seed.run()
            except Left as left:
                self.stdout.write(
                    f"architectural requests: {seed.asked.association}: "
                    f"{left.reason}; this request was left"
                )
            except ReplayError as exc:
                raise CommandError(exc.reason) from None
        self.stdout.write(
            f"architectural requests: the company gained "
            f"{seeds[0].entries() - before} audit entries"
        )
