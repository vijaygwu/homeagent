"""A proposed notice on Work (docs/specs/s3-a-violation-followed.md, "What
a person sees", criterion 17, and work rules 3, 4 and 9): a proposal of
`make_violation_notice` that waits is an item of the kind `proposal`
whose page is `inspections` with the violation's id, so that its row
leads to the violation's pane, where the letter is read and the proposal
decided.

The queue is read over HTTP, as the page reads it. One proposal is made
as a worker's course makes it, by `propose_notice` of `agents/follow.py`
as the Inspection agent, and one by a plain call of another agent. Every
test is rolled back, every name is made up, every day is a fixed day,
and a picture is bytes `png()` of the inspections' test support writes
out.
"""

import datetime
from uuid import UUID

import pytest

from actions.models import Agent, Proposal
from actions.tests.world import World
from agents.follow import propose_notice
from agents.inspection import AGENT_NAME
from conftest import executed, run_command
from inspections.tests.readings_support import rejected, second_agent
from inspections.tests.support import (
    LAWN,
    NOTICE,
    added,
    make_notice,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from tenancy.context import set_company
from work.tests.support import (
    counts_of,
    item,
    items_of,
    proposed_on,
    queue,
    target,
    thing,
    thing_target,
)

FEBRUARY, MARCH = "2025-02-12", "2025-03-12"
ASSOCIATION = "Alder Association 1"
# The day the worker looks on, which the proposed notice carries, and the
# day fourteen days after it, as many as the first notice gave.
LOOKED_ON = datetime.date(2025, 4, 2)
NOTICE_DAY, CURE_BY = "2025-04-02", "2025-04-16"


def _home(world: World, label: str) -> UUID:
    """A new home of that label, in the world's first association."""
    result = executed(
        "create_unit",
        {
            "association_id": str(world.association_id),
            "label": label,
            "street": f"{world.number()} Notice Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        world.admin,
    )
    return UUID(result["unit_id"])


def _seen_again(world: World, february: UUID, march: UUID, unit_id: UUID) -> UUID:
    """A violation of a home's lawn, seen in February, with a first notice
    whose day to put right is the end of February, and seen again in
    March: its id."""
    first = added(
        system(world), february, unit_id, png(tail=f"{world.number()}".encode())
    )
    second = added(
        system(world), march, unit_id, png(tail=f"{world.number()}".encode())
    )
    violation_id = UUID(record_finding(world, first)["violation_id"])
    assert make_notice(world, violation_id, "2025-02-14", "2025-02-28")["number"] == 1
    again = record_finding(world, second, LAWN, "Grass still stands above the sill.")
    assert again["opened"] is False
    return violation_id


@pytest.mark.django_db
def test_a_proposed_notice_is_a_proposal_that_leads_to_its_violation(
    world: World,
) -> None:
    """protects=criterion 17 and work rules 3, 4 and 9: a notice that was
    proposed for a violation waits on Work as a proposal, says which
    violation it is about and which day it would carry, and leads to that
    violation's pane, where a person reads the letter and decides,
    whoever proposed it;
    fails_when=a proposal of `make_violation_notice` that waits is no
    item of the kind `proposal`; its item leads to the audit log, for
    which Work draws no link, or to another page than `inspections`; its
    target lacks the association or the violation, holds a round, a
    photograph or a status, or is another violation's; the target is not
    its thing's; the item holds another title, agent or day than its
    proposal's, or no thing; the proposal a worker's course makes as the
    Inspection agent and one another agent makes by a plain call lead to
    different kinds of place; or a proposal that was decided is still an
    item;
    no_claim=one association with a lawn rule line, two rounds and two
    violations that were seen again after their notice's day. The first
    proposal is made by `propose_notice`, with a day handed in and no
    worker; that a worker calls it is the tests' of
    `server/agents/tests/`. That the row is a link to the pane is held by
    the screens' tests.
    """
    company = world.company
    court = world.association_id
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    followed = _seen_again(world, february, march, _home(world, "N-7"))
    by_hand = _seen_again(world, february, march, _home(world, "N-8"))

    # As a worker's course proposes it: the Inspection agent, whose row
    # the agent's runner makes, and which this test makes by its name.
    inspection_agent = second_agent(world, AGENT_NAME)
    proposing = propose_notice(company.id, str(followed), LOOKED_ON)
    set_company(company.id)
    assert proposing.code == "proposed", proposing
    (courses,) = Proposal.objects.filter(
        command_name=NOTICE, payload__violation_id=str(followed)
    )
    assert courses.status == "pending"
    assert courses.proposed_by_agent_id == inspection_agent.id
    assert (courses.payload["notice_date"], courses.payload["cure_by"]) == (
        NOTICE_DAY,
        CURE_BY,
    )
    # And by a plain call of another agent, for the other violation, for
    # other days and with no digest.
    other = second_agent(world, "Borrowed Agent")
    outcome = run_command(
        NOTICE,
        {
            "violation_id": str(by_hand),
            "notice_date": "2025-04-05",
            "cure_by": "2025-04-19",
        },
        other,
    )
    assert outcome.outcome == "proposed", outcome
    assert outcome.result is not None
    plain = UUID(outcome.result["proposal_id"])

    def notice_item(
        proposal_id: UUID, agent: str, violation_id: UUID, home: str, day: str
    ) -> dict[str, object]:
        of_violation = {"association_id": court, "violation_id": violation_id}
        return item(
            (court, ASSOCIATION),
            proposed_on(proposal_id),
            title="make_violation_notice",
            agent=agent,
            # The item's own target is its thing's: the violation, and no
            # status.
            target=target("inspections", **of_violation),
            thing=thing(
                "violation",
                rule_kind="lawn",
                home=home,
                day=day,
                target=thing_target("inspections", **of_violation),
            ),
        )

    client = world.client("manager")
    body = queue(client, association_id=str(court))
    set_company(company.id)
    assert Agent.objects.get(name=AGENT_NAME).id != company.agent_id
    shown = items_of(body, "proposal")
    assert shown == [
        notice_item(courses.id, "Inspection agent", followed, "N-7", NOTICE_DAY),
        notice_item(plain, "Borrowed Agent", by_hand, "N-8", "2025-04-05"),
    ]
    # Written out once, so that the helpers are not taken at their word.
    assert shown[0] == {
        "association": {"id": str(court), "name": "Alder Association 1"},
        "date": proposed_on(courses.id),
        "title": "make_violation_notice",
        "agent": "Inspection agent",
        "reason": None,
        "period": None,
        "reconciliation": None,
        "count": 1,
        "total_cents": None,
        "due": None,
        "target": {
            "page": "inspections",
            "association_id": str(court),
            "period": None,
            "bank_account_id": None,
            "status": None,
            "questionnaire_id": None,
            "email_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": str(followed),
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
        },
        "thing": {
            "kind": "violation",
            "command_name": None,
            "name": None,
            "name_set": None,
            "home": "N-7",
            "invoice_number": None,
            "amount_cents": None,
            "day": "2025-04-02",
            "period": None,
            "version": None,
            "rule_kind": "lawn",
            "target": {
                "page": "inspections",
                "association_id": str(court),
                "period": None,
                "bank_account_id": None,
                "packet_id": None,
                "questionnaire_id": None,
                "email_id": None,
                "vendor_id": None,
                "document_id": None,
                "round_id": None,
                "photograph_id": None,
                "violation_id": str(followed),
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
                "reserve_plan_id": None,
            },
        },
    }
    # Each is its thing's own target, name by name.
    for entry in shown:
        for name in ("association_id", "round_id", "photograph_id", "violation_id"):
            assert entry["target"][name] == entry["thing"]["target"][name], name
    # Both violations have a notice, so neither waits for one: the two
    # proposals are all that waits here.
    assert counts_of(body) == {"proposal": 2}

    # A proposal that was decided is no item: the course's, rejected,
    # leaves the queue, and the other stays as it was.
    rejected(world, courses.id)
    after = queue(client, association_id=str(court))
    assert items_of(after, "proposal") == shown[1:]
    assert counts_of(after) == {"proposal": 1}
