"""Test support for the tests of what a look gives and what is proposed
(docs/specs/s3-a-violation-followed.md, criteria 1 to 5): an association
with a rule line for the lawn in force, and the homes, rounds,
photographs, findings, notices, closings and proposals a test gives it,
each through the product's own commands.

Not a test module. It imports nothing of `temporalio`: the tests of the
workflow have a support module of their own, follow_support.py. Nothing
here is taken from agents/follow.py: the key of a proposed notice and
which proposals wait are written out below, so that a test does not take
the module's word for them.

The association is the first piece's fixture for the letter, Taylor
Homeowners Association (inspections/tests/taylor.py), for the tests that
are rolled back, or one of a company a test made for itself. Every name
is made up for this project, and every picture is bytes written out by
`png` of inspections/tests/support.py.
"""

import itertools
from collections.abc import Iterator
from dataclasses import dataclass, field
from uuid import UUID

from actions.actor import Actor
from actions.execute import execute
from actions.models import Agent, Proposal
from agents.inspection import AGENT_NAME
from conftest import add_staff, executed, run_command, staff_actor
from inspections.tests.support import (
    CLOSE,
    FINDING,
    LAWN,
    NOTICE,
    ROUND,
    RULE,
    added,
    png,
)
from inspections.tests.taylor import (
    FIRST_CURE_BY,
    FIRST_NOTICE_DATE,
    FIRST_OBSERVATION,
    FIRST_ROUND,
    SECOND_OBSERVATION,
    SECOND_ROUND,
    SECTION_BODY,
    SECTION_HEADING,
    SECTION_NUMBER,
    Taylor,
)
from ledger.tests.actors import system_actor

# A round walked after the fixture's two.
THIRD_ROUND = "2025-04-09"
# The key under which the Inspection agent's runner makes the agent's row.
AGENT_KEY = "inspection-agent:create_agent"
ANOTHER_AGENT = "A made-up agent"


def key_of(violation_id: UUID, finding_id: UUID) -> str:
    """The key of a proposed notice, as "The proposing" writes it: the
    violation and the last of its findings to be recorded."""
    return f"inspection-agent:notice:{violation_id}:{finding_id}"


def notices_proposed(violation_id: UUID) -> list[Proposal]:
    """Every proposal of a notice whose stored payload names a violation,
    whatever became of it, the earliest first. The company must be set."""
    return list(
        Proposal.objects.filter(
            command_name=NOTICE, payload__violation_id=str(violation_id)
        ).order_by("id")
    )


@dataclass(frozen=True)
class Found:
    """A finding a test recorded, and the violation it opened or was
    added to."""

    finding_id: UUID
    violation_id: UUID


@dataclass
class Place:
    """One association of a company, with a rule line for the lawn in
    force, and what a test adds to it. Every method is called inside a
    transaction with the company set."""

    company_id: UUID
    admin: Actor
    system: Actor
    association_id: UUID
    # The document and the section the lawn's rule line cites.
    document_id: UUID
    # The association's rounds by their days.
    rounds: dict[str, UUID] = field(default_factory=dict)
    _numbers: Iterator[int] = field(default_factory=lambda: itertools.count(1))

    def home(self) -> UUID:
        """One more home of the association."""
        number = next(self._numbers)
        result = executed(
            "create_unit",
            {
                "association_id": str(self.association_id),
                "label": f"F{number:03d}",
                "street": f"{number} Made-up Row",
                "city": "Springfield",
                "postal_code": "32003",
            },
            self.admin,
        )
        return UUID(result["unit_id"])

    def round(self, walked_on: str) -> UUID:
        """The association's round of a day, started where there is none."""
        if walked_on not in self.rounds:
            result = executed(
                ROUND,
                {"association_id": str(self.association_id), "walked_on": walked_on},
                self.admin,
            )
            self.rounds[walked_on] = UUID(result["round_id"])
        return self.rounds[walked_on]

    def photograph(self, walked_on: str, unit_id: UUID) -> UUID:
        """One more photograph of a home in the round of a day, added as
        the system actor: a file of its own."""
        tail = f"followed {next(self._numbers)}".encode()
        return added(self.system, self.round(walked_on), unit_id, png(tail=tail))

    def finding(
        self, photograph_id: UUID, observation: str = FIRST_OBSERVATION
    ) -> Found:
        """A person's finding of the lawn's kind on a photograph."""
        result = executed(
            FINDING,
            {
                "photograph_id": str(photograph_id),
                "kind": LAWN,
                "observation": observation,
            },
            self.admin,
        )
        return Found(UUID(result["finding_id"]), UUID(result["violation_id"]))

    def notice(self, violation_id: UUID, notice_date: str, cure_by: str) -> UUID:
        """A notice made as the system actor, which is held to no draft:
        its id."""
        result = executed(
            NOTICE,
            {
                "violation_id": str(violation_id),
                "notice_date": notice_date,
                "cure_by": cure_by,
            },
            self.system,
        )
        return UUID(result["notice_id"])

    def close_withdrawn(self, violation_id: UUID) -> None:
        """Close a violation as recorded by mistake, as the admin."""
        executed(
            CLOSE,
            {
                "violation_id": str(violation_id),
                "reason": "withdrawn",
                "note": "Recorded by mistake.",
            },
            self.admin,
        )

    def lawn_rule(self, *, in_force: bool) -> None:
        """Record the lawn's rule line again, in force or not: it then
        stands."""
        executed(
            RULE,
            {
                "association_id": str(self.association_id),
                "kind": LAWN,
                "document_id": str(self.document_id),
                "section_number": SECTION_NUMBER,
                "pickup_weekday": None,
                "in_force": in_force,
            },
            self.admin,
        )

    def agent(self) -> Agent:
        """The company's Inspection agent, made as that agent's runner
        makes it where there is none: as the system actor, under the
        runner's own key."""
        found = Agent.objects.filter(name=AGENT_NAME).first()
        if found is not None:
            return found
        outcome = execute("create_agent", {"name": AGENT_NAME}, AGENT_KEY, self.system)
        assert outcome.outcome == "executed" and outcome.result is not None, outcome
        return Agent.objects.get(pk=outcome.result["agent_id"])

    def another_agent(self) -> Actor:
        """An agent of the company that is not the Inspection agent."""
        found = Agent.objects.filter(name=ANOTHER_AGENT).first()
        if found is None:
            result = executed("create_agent", {"name": ANOTHER_AGENT}, self.admin)
            found = Agent.objects.get(pk=result["agent_id"])
        return Actor.for_agent(found)

    def proposed(
        self, command: str, payload: dict[str, str], key: str | None = None
    ) -> UUID:
        """A proposal that waits: the other agent's call of a command it
        may only propose, under a key of the test's or a new one. The
        proposal's id."""
        outcome = run_command(command, payload, self.another_agent(), key)
        assert outcome.outcome == "proposed" and outcome.result is not None, outcome
        return UUID(outcome.result["proposal_id"])

    def manager(self) -> Actor:
        """One more staff member of the company, a manager. The company
        is left set."""
        staff_id, _ = add_staff(self.company_id, "manager")
        return staff_actor(staff_id)

    def set_level(self, level: str, association_id: UUID | None = None) -> None:
        """Set the level of `make_violation_notice` for agents, for the
        company or for one association."""
        payload = {"command_name": NOTICE, "level": level}
        if association_id is not None:
            payload["association_id"] = str(association_id)
        executed("set_autonomy_level", payload, self.admin)


def place_of(taylor: Taylor) -> Place:
    """The spec's fixture for the letter as a place: its association, its
    rule line for the lawn and its two rounds."""
    return Place(
        company_id=taylor.company_id,
        admin=taylor.admin,
        system=taylor.system,
        association_id=taylor.association_id,
        document_id=taylor.document_id,
        rounds={FIRST_ROUND: taylor.first_round, SECOND_ROUND: taylor.second_round},
    )


def place_in(company_id: UUID, admin: Actor, association_id: UUID) -> Place:
    """An association of a company a test made as a place: a declaration
    with the fixture's section on the landscaping of a lot is recorded for
    it, and a rule line for the lawn that cites it. It has no round yet."""
    document_id = executed(
        "record_document",
        {
            "association_id": str(association_id),
            "kind": "declaration",
            "title": "Declaration of a Made-up Place",
            "effective_date": "2020-01-01",
            "sections": [
                {
                    "number": SECTION_NUMBER,
                    "heading": SECTION_HEADING,
                    "body": SECTION_BODY,
                }
            ],
        },
        admin,
    )["document_id"]
    place = Place(
        company_id=company_id,
        admin=admin,
        system=system_actor(company_id),
        association_id=association_id,
        document_id=UUID(document_id),
    )
    place.lawn_rule(in_force=True)
    return place


@dataclass(frozen=True)
class SeenAgain:
    """A violation of the lawn's rule that was recorded again after its
    notice's day to put it right: a finding on the home's photograph of
    the round of 2025-02-12, notice 1 of 2025-02-14, to put right by
    2025-02-28, and a finding on its photograph of the round of
    2025-03-12, the last to be recorded. No later round holds the home."""

    unit_id: UUID
    violation_id: UUID
    first_photograph: UUID
    second_photograph: UUID
    first_finding: UUID
    second_finding: UUID


def seen_again(
    place: Place,
    unit_id: UUID | None = None,
    photographs: tuple[UUID, UUID] | None = None,
) -> SeenAgain:
    """Such a violation, of a new home unless one is named, on two
    photographs added here unless the home's own two are given: with the
    fixture's home and its two photographs, the next notice's letter is
    the fixture's second."""
    home = place.home() if unit_id is None else unit_id
    first_photograph, second_photograph = photographs or (
        place.photograph(FIRST_ROUND, home),
        place.photograph(SECOND_ROUND, home),
    )
    first = place.finding(first_photograph, FIRST_OBSERVATION)
    place.notice(first.violation_id, FIRST_NOTICE_DATE, FIRST_CURE_BY)
    second = place.finding(second_photograph, SECOND_OBSERVATION)
    assert second.violation_id == first.violation_id
    return SeenAgain(
        unit_id=home,
        violation_id=first.violation_id,
        first_photograph=first_photograph,
        second_photograph=second_photograph,
        first_finding=first.finding_id,
        second_finding=second.finding_id,
    )
