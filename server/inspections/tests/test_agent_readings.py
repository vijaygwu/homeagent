"""The readings as the agent that reads the photographs widened them
(docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages" and "A
reading and the rules that stand"; the server's part of criteria 15 and
21, and job rule 13): what a round says of readings that were not held
against a rule that stands, what a photograph's pane shows of its
reading, its proposals and a person's look, what a violation shows of a
proposed closing and of a finding to decide first, and how many
statements each of the three sends.

Each answer is held to rows this file makes through the commands, with
the values written out. The rounds are walked on Wednesdays, 2025-02-12
and 2025-03-12. Every test is rolled back.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.models import Proposal
from actions.tests.world import ROLES, World, table_rows
from conftest import ApiClient, run_command
from inspections.models import (
    InspectionPhotograph,
    PhotographLook,
    PhotographReading,
)
from inspections.tests.reading import (
    UNAUTHORIZED,
    document,
    home,
    name_staff,
    owner_client,
    read,
    statements,
    utc,
    withdraw,
)
from inspections.tests.readings_support import (
    approved,
    log_closing,
    log_reading,
    look,
    propose_closing,
    propose_finding,
    read_with_findings,
    reject,
    rejected,
    second_agent,
)
from inspections.tests.support import (
    CLOSE,
    LAWN,
    TRASH,
    VEHICLES,
    added,
    close_as_withdrawn,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from inspections.tests.test_statements import _own, _shape
from tenancy.context import set_company

FEBRUARY, MARCH = "2025-02-12", "2025-03-12"
# The labels a reading sends: the fixture's agent by its name, the agent
# this file makes by its own, the manager by the name this file gives.
AGENT = "Alder Agent"
OTHER_AGENT = "Another agent"
MANAGER = "Rowan Halloway"
ADMIN = "admin@alder.example.com"
SEEN = "The front lawn has not been mowed."
TRAILER = "A trailer stands on the driveway."


@dataclass
class Ground:
    """The lawn's rule and the vehicles' in force for the fixture's first
    association, and the round of February."""

    world: World
    february: UUID

    def photograph(
        self, round_id: UUID | None = None, unit: UUID | None = None
    ) -> UUID:
        """A photograph of a home of its own, or of the home given, in
        February or in the round given: a file of its own."""
        world = self.world
        content = png(tail=f"photograph {world.number()}".encode())
        return added(
            system(world),
            round_id or self.february,
            unit or world.fresh_unit(),
            content,
        )


def _ground(world: World) -> Ground:
    record_rule(world, LAWN)
    record_rule(world, VEHICLES, section_number="2")
    return Ground(world=world, february=start_round(world, FEBRUARY))


def _photographs(round_id: UUID) -> str:
    return f"/api/inspection-rounds/{round_id}/photographs"


def _photograph(photograph_id: UUID) -> str:
    return f"/api/inspection-photographs/{photograph_id}"


def _violation(violation_id: UUID | str) -> str:
    return f"/api/violations/{violation_id}"


def _picture(photograph_id: UUID) -> dict[str, Any]:
    """A photograph as a violation's reading sends it."""
    photograph = InspectionPhotograph.objects.select_related("round").get(
        pk=photograph_id
    )
    return {
        "id": str(photograph_id),
        "round_id": str(photograph.round_id),
        "walked_on": photograph.round.walked_on.isoformat(),
        "width": 8,
        "height": 6,
    }


def _made(proposal_id: UUID) -> str:
    return utc(Proposal.objects.get(pk=proposal_id).created_at)


# --- A round ----------------------------------------------------------------------


@pytest.mark.django_db
def test_a_round_says_which_readings_were_not_held_against_a_rule_that_stands(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 21 and inspection rule 22: a round whose
    photographs were read before a rule line was recorded again, before
    a kind gained its first line, or before an amendment replaced a
    cited section, says so, with the count for each kind in force, and
    counts none where every reading stands;
    fails_when=`not_read_against` is not, to the value, one row for each
    kind in force in the order of the kinds, with: none for every kind
    while every reading stands; 1 for the lawn once its line was
    recorded again after one photograph was read; 2 for trash containers
    once the kind gained its first line after two were read, and none
    for a photograph read after it; 3 for vehicles once an amendment
    replaced the section's words; or a photograph that was handed to a
    person, one that was not read, or one that was read and then
    withdrawn is counted; a kind whose line is no longer in force has a
    row; a round with no reading, or another round, counts any; or an
    association with no rule in force is answered any row;
    no_claim=one round of six photographs and a second with one; the
    counts are of readings that read the photograph, nothing found or
    proposed.
    """
    ground = _ground(world)
    client = clients["read_only"]
    url = _photographs(ground.february)

    def not_read_against(of: str = url) -> list[dict[str, Any]]:
        set_company(world.company.id)
        against: list[dict[str, Any]] = read(client, of)["not_read_against"]
        return against

    first, second, declined, unread, gone, third = (
        ground.photograph() for _ in range(6)
    )
    # Not read at all: a row for each kind in force, and none counted.
    assert not_read_against() == [
        {"kind": "lawn", "photographs": 0},
        {"kind": "vehicles", "photographs": 0},
    ]
    log_reading(world, first)
    log_reading(world, declined, "declined")
    log_reading(world, gone)
    withdraw(world, gone)
    assert not_read_against() == [
        {"kind": "lawn", "photographs": 0},
        {"kind": "vehicles", "photographs": 0},
    ]

    # The lawn's line recorded again, with the same section: one
    # photograph was read before it.
    record_rule(world, LAWN)
    assert not_read_against() == [
        {"kind": "lawn", "photographs": 1},
        {"kind": "vehicles", "photographs": 0},
    ]
    # A second photograph is read, and proposes: against the lines that
    # stand now.
    read_with_findings(world, second)
    assert not_read_against()[0] == {"kind": "lawn", "photographs": 1}
    # Trash containers gain their first line: both were read before it.
    record_rule(world, TRASH)
    assert not_read_against() == [
        {"kind": "lawn", "photographs": 1},
        {"kind": "trash_containers", "photographs": 2},
        {"kind": "vehicles", "photographs": 0},
    ]
    # A third is read against all three.
    log_reading(world, third)
    assert not_read_against()[1] == {"kind": "trash_containers", "photographs": 2}
    # An amendment replaces the vehicles' section: the line is the same
    # row, and all three were read against its earlier words.
    document(
        world,
        "amendment",
        "Second Amendment to Declaration of Alder Association 1",
        "2025-03-20",
        [("2", "Vehicles", "A vehicle stands on a driveway and not on a lawn.")],
        amends=world.company.document_id,
    )
    assert not_read_against() == [
        {"kind": "lawn", "photographs": 1},
        {"kind": "trash_containers", "photographs": 2},
        {"kind": "vehicles", "photographs": 3},
    ]
    # A kind whose line is no longer in force has no row.
    record_rule(world, TRASH, in_force=False)
    assert not_read_against() == [
        {"kind": "lawn", "photographs": 1},
        {"kind": "vehicles", "photographs": 3},
    ]

    # Another round counts its own readings: one, read now, which stands.
    march = start_round(world, MARCH)
    log_reading(world, ground.photograph(march))
    assert not_read_against(_photographs(march)) == [
        {"kind": "lawn", "photographs": 0},
        {"kind": "vehicles", "photographs": 0},
    ]
    # An association with no rule in force has no kind to say it of.
    other = world.company.association_ids[1]
    elsewhere = start_round(world, FEBRUARY, association_id=other)
    assert not_read_against(_photographs(elsewhere)) == []

    # What a row of the list shows of a reading and of a look.
    look(world, unread, "Nothing to record.")
    set_company(world.company.id)
    listed = {
        UUID(item["id"]): (item["state"], item["reading"], item["looked_at"])
        for item in read(client, url, {"state": "all"})["items"]
    }
    assert listed == {
        first: (
            "nothing_found",
            {"disposition": "read_nothing", "reason": None, "number_seen": None},
            False,
        ),
        second: (
            "finding_proposed",
            {"disposition": "read_findings", "reason": None, "number_seen": None},
            False,
        ),
        declined: (
            "needs_person",
            {
                "disposition": "declined",
                "reason": "The yard and the driveway cannot be seen.",
                "number_seen": None,
            },
            False,
        ),
        unread: ("nothing_found", None, True),
        third: (
            "nothing_found",
            {"disposition": "read_nothing", "reason": None, "number_seen": None},
            False,
        ),
    }
    # "Not finished" is the three states together.
    unfinished = read(client, url, {"state": "unfinished"})
    assert {UUID(item["id"]) for item in unfinished["items"]} == {second, declined}
    assert unfinished["counts"] == {
        "all": 5,
        "finding_proposed": 1,
        "finding_recorded": 0,
        "needs_person": 1,
        "nothing_found": 3,
        "not_read": 0,
    }


# --- One photograph ---------------------------------------------------------------


@pytest.mark.django_db
def test_a_photographs_pane_shows_its_reading_its_proposals_and_a_look(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criteria 15 and 21 and inspection rule 22: a person who
    opens a photograph sees what the agent made of it as the agent's,
    against which rule lines, which of them have changed since, the
    proposals that wait with who made them, who rejected one, and a
    person's look, each apart from the others;
    fails_when=the reading is not, to the value, its disposition, its
    outcome, its reason and the digits read, the model's name, the time
    its row holds, and a row for each kind it was held against, in the
    order of the kinds, with the cited section's number and whether that
    line and its words still stand; a kind in force that the reading has
    no row for is not named in `recorded_after`, or one it has a row for
    is; the proposals that wait are not the two, the earliest first,
    each with its id, its kind, its observation, the label of the agent
    that made it and the time its row holds; the rejected one is among
    them, or is not shown with its kind, the name of the manager who
    rejected it and the time of that; the look is not the admin's, with
    its note and its time; or a reading that found nothing is shown as a
    look, or a look as a reading;
    no_claim=two photographs, read by a read-only member: one the agent
    proposed two findings on, and one it handed to a person for its
    number.
    """
    ground = _ground(world)
    name_staff(world, "manager", MANAGER)
    client = clients["read_only"]
    photograph_id = ground.photograph()
    reading_id, proposals = read_with_findings(world, photograph_id, (LAWN, VEHICLES))
    other = second_agent(world, OTHER_AGENT)
    by_another = propose_finding(world, photograph_id, VEHICLES, TRAILER, agent=other)
    # The admin rejects the runner's proposal for vehicles, and the
    # manager a second proposal of the lawn, by the other agent.
    rejected(world, proposals[VEHICLES])
    lawn_again = propose_finding(world, photograph_id, LAWN, agent=other)
    assert reject(world, lawn_again, world.actors["manager"]).outcome == "executed"

    def shown() -> dict[str, Any]:
        set_company(world.company.id)
        answer: dict[str, Any] = read(client, _photograph(photograph_id))
        return answer

    reading = PhotographReading.objects.get(pk=reading_id)
    answer = shown()
    assert answer["state"] == "finding_proposed"
    assert answer["reading"] == {
        "disposition": "read_findings",
        "outcome": "proposed",
        "reason": None,
        "number_seen": None,
        "model": "stand-in",
        "read_at": utc(reading.created_at),
        "rules": [
            {"kind": "lawn", "section_number": "1", "stands": True},
            {"kind": "vehicles", "section_number": "2", "stands": True},
        ],
        "recorded_after": [],
    }
    assert answer["proposals"] == [
        {
            "proposal_id": str(proposals[LAWN]),
            "kind": "lawn",
            "observation": SEEN,
            "proposed_by": AGENT,
            "proposed_at": _made(proposals[LAWN]),
        },
        {
            "proposal_id": str(by_another),
            "kind": "vehicles",
            "observation": TRAILER,
            "proposed_by": OTHER_AGENT,
            "proposed_at": _made(by_another),
        },
    ]
    decided_at = {}
    for row in Proposal.objects.filter(pk__in=[proposals[VEHICLES], lawn_again]):
        assert row.status == "rejected" and row.decided_at is not None
        decided_at[row.id] = utc(row.decided_at)
    assert answer["rejected"] == [
        {
            "kind": "vehicles",
            "rejected_by": ADMIN,
            "rejected_at": decided_at[proposals[VEHICLES]],
        },
        {
            "kind": "lawn",
            "rejected_by": MANAGER,
            "rejected_at": decided_at[lawn_again],
        },
    ]
    assert answer["look"] is None

    # A person's look is the person's, and changes nothing of the reading.
    look_id = look(world, photograph_id, "The lawn is as the agent says.")
    answer = shown()
    assert answer["look"] == {
        "by": ADMIN,
        "at": utc(PhotographLook.objects.get(pk=look_id).created_at),
        "note": "The lawn is as the agent says.",
    }
    assert answer["reading"]["disposition"] == "read_findings"
    assert answer["state"] == "finding_proposed"

    # The lawn's line is recorded again, and trash containers gain their
    # first line: the reading says which it was read against.
    record_rule(world, LAWN)
    record_rule(world, TRASH)
    answer = shown()
    assert answer["reading"]["rules"] == [
        {"kind": "lawn", "section_number": "1", "stands": False},
        {"kind": "vehicles", "section_number": "2", "stands": True},
    ]
    assert answer["reading"]["recorded_after"] == ["trash_containers"]
    assert [rule["kind"] for rule in answer["rules"]] == [
        "lawn",
        "trash_containers",
        "vehicles",
    ]

    # One the agent handed to a person: the reason the system wrote, and
    # the digits it read.
    handed = ground.photograph()
    log_reading(
        world,
        handed,
        "wrong_number",
        reason="The number read in the picture is not this home's.",
        number_seen="0617",
    )
    set_company(world.company.id)
    answer = read(client, _photograph(handed))
    assert (
        answer["state"],
        answer["reading"]["disposition"],
        answer["reading"]["outcome"],
        answer["reading"]["reason"],
        answer["reading"]["number_seen"],
        answer["proposals"],
        answer["rejected"],
        answer["look"],
    ) == (
        "needs_person",
        "wrong_number",
        "needs_person",
        "The number read in the picture is not this home's.",
        "0617",
        [],
        [],
        None,
    )


@pytest.mark.django_db
def test_the_panes_state_is_the_lists_for_each_of_the_five_states(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 9: a photograph has one state wherever it is
    shown: its own pane gives the state the round's list gives it;
    fails_when=for a photograph of one of the five states, or of one of
    the ways to `nothing_found` and to `needs_person`, the photograph's
    reading gives another state than the list, or either gives another
    than the one written here;
    no_claim=nine photographs of homes of their own, read by a manager.
    """
    ground = _ground(world)
    client = clients["manager"]
    expected: dict[UUID, str] = {}

    def photograph(state: str) -> UUID:
        photograph_id = ground.photograph()
        expected[photograph_id] = state
        return photograph_id

    photograph("not_read")
    record_finding(world, photograph("finding_recorded"))
    read_with_findings(world, photograph("finding_proposed"))
    # A finding of one kind and a waiting proposal of another.
    both = photograph("finding_proposed")
    record_finding(world, both)
    propose_finding(world, both, VEHICLES, TRAILER)
    log_reading(world, photograph("needs_person"), "declined")
    taken_back = photograph("needs_person")
    close_as_withdrawn(world, record_finding(world, taken_back)["violation_id"])
    log_reading(world, photograph("nothing_found"))
    look(world, photograph("nothing_found"))
    all_rejected = photograph("nothing_found")
    _, proposals = read_with_findings(world, all_rejected)
    rejected(world, proposals[LAWN])

    set_company(world.company.id)
    listed = {
        UUID(item["id"]): item["state"]
        for item in read(client, _photographs(ground.february))["items"]
    }
    assert listed == expected
    assert sorted(set(expected.values())) == [
        "finding_proposed",
        "finding_recorded",
        "needs_person",
        "not_read",
        "nothing_found",
    ]
    for photograph_id, state in expected.items():
        assert read(client, _photograph(photograph_id))["state"] == state, state


# --- One violation ----------------------------------------------------------------


@pytest.mark.django_db
def test_a_violation_shows_its_proposed_closings_and_the_finding_to_decide_first(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15: a person who opens a violation sees every
    proposal to close it that waits, whoever made it, with the photograph
    it names, and which is the runner's; and, while a proposed finding of
    its kind waits on a later photograph, that photograph, to be decided
    first, which is then no photograph a closing can name;
    fails_when=`closing_proposals` is not, to the value, the three that
    wait, the earliest first: the runner's with `from_readings`, another
    agent's cure without it and with its note, and a proposed withdrawal
    with no photograph, each with its id, its reason, the label of the
    agent that made it and the time its row holds; a rejected proposal
    is among them; `finding_waits_on` is anything but null while no
    proposed finding of the kind waits on a later photograph, or is not
    the latest later photograph on which one waits; `later_photographs`
    holds a photograph on which such a proposal waits, or leaves out one
    on which a proposal of another kind waits; or, once the violation is
    closed, any of the three still holds something;
    no_claim=one violation of the lawn with later photographs of March
    and April, read by a read-only member.
    """
    ground = _ground(world)
    client = clients["read_only"]
    unit = world.fresh_unit()
    violation_id = UUID(
        record_finding(world, ground.photograph(unit=unit))["violation_id"]
    )
    march = start_round(world, MARCH)
    april = start_round(world, "2025-04-09")
    of_march = ground.photograph(march, unit)
    of_april = ground.photograph(april, unit)
    log_reading(world, of_march)
    log_reading(world, of_april)
    other = second_agent(world, OTHER_AGENT)

    def shown() -> dict[str, Any]:
        set_company(world.company.id)
        answer: dict[str, Any] = read(client, _violation(violation_id))
        return answer

    def later() -> list[dict[str, Any]]:
        photographs: list[dict[str, Any]] = shown()["later_photographs"]
        return photographs

    in_march = {**_picture(of_march), "pickup_day": False}
    in_april = {**_picture(of_april), "pickup_day": False}
    answer = shown()
    assert answer["closing_proposals"] == []
    assert answer["finding_waits_on"] is None
    assert later() == [in_april, in_march]

    # Three proposals to close it: the runner's, from the latest round;
    # another agent's cure by March's photograph, with a note; and a
    # proposed withdrawal.
    runners = propose_closing(world, violation_id, of_april)
    log_closing(world, violation_id, of_april, runners)
    by_hand = Proposal.objects.get(
        pk=_proposed(
            world,
            other,
            {
                "violation_id": str(violation_id),
                "reason": "cured",
                "photograph_id": str(of_march),
                "note": "The lawn looks mown.",
            },
        )
    )
    withdrawal = Proposal.objects.get(
        pk=_proposed(
            world,
            other,
            {
                "violation_id": str(violation_id),
                "reason": "withdrawn",
                "note": "Recorded on the wrong home.",
            },
        )
    )
    turned_down = propose_closing(world, violation_id, of_march)
    rejected(world, turned_down)
    assert shown()["closing_proposals"] == [
        {
            "proposal_id": str(runners),
            "from_readings": True,
            "reason": "cured",
            "note": "",
            "photograph": _picture(of_april),
            "proposed_by": AGENT,
            "proposed_at": _made(runners),
        },
        {
            "proposal_id": str(by_hand.id),
            "from_readings": False,
            "reason": "cured",
            "note": "The lawn looks mown.",
            "photograph": _picture(of_march),
            "proposed_by": OTHER_AGENT,
            "proposed_at": utc(by_hand.created_at),
        },
        {
            "proposal_id": str(withdrawal.id),
            "from_readings": False,
            "reason": "withdrawn",
            "note": "Recorded on the wrong home.",
            "photograph": None,
            "proposed_by": OTHER_AGENT,
            "proposed_at": utc(withdrawal.created_at),
        },
    ]

    # A proposed finding of another kind on a later photograph changes
    # nothing; one of the lawn on March's makes it the one to decide
    # first, and no photograph a closing can name.
    propose_finding(world, of_april, VEHICLES, TRAILER)
    answer = shown()
    assert answer["finding_waits_on"] is None
    assert answer["later_photographs"] == [in_april, in_march]
    on_march = propose_finding(world, of_march, LAWN)
    answer = shown()
    assert answer["finding_waits_on"] == _picture(of_march)
    assert answer["later_photographs"] == [in_april]
    # With one on April's too, the latest is named, and neither is left.
    on_april = propose_finding(world, of_april, LAWN, agent=other)
    answer = shown()
    assert answer["finding_waits_on"] == _picture(of_april)
    assert answer["later_photographs"] == []
    assert len(answer["closing_proposals"]) == 3
    rejected(world, on_april)
    rejected(world, on_march)
    answer = shown()
    assert answer["finding_waits_on"] is None
    assert answer["later_photographs"] == [in_april, in_march]

    # Closed, by the other agent's proposed cure: nothing more is shown
    # to decide.
    approved(world, by_hand.id)
    answer = shown()
    assert answer["status"] == "cured"
    assert (
        answer["closing_proposals"],
        answer["finding_waits_on"],
        answer["later_photographs"],
    ) == ([], None, [])


def _proposed(world: World, agent: Actor, payload: dict[str, Any]) -> UUID:
    """An agent's proposal to close a violation with the payload given:
    its id."""
    outcome = run_command(CLOSE, payload, agent)
    assert outcome.outcome == "proposed", outcome
    assert outcome.result is not None
    return UUID(outcome.result["proposal_id"])


# --- Who may read, and what a reading costs ---------------------------------------


@pytest.mark.django_db
def test_every_role_reads_the_three_and_an_owners_session_opens_none(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=portal rule 2 and inspection rule 22 for the widened
    readings: every staff role reads what the agent read and proposed,
    and an owner's session, or none, opens none of it;
    fails_when=the round's list, the photograph or the violation, each
    with a reading, a proposal and a look to show, answers a role
    anything but 200 with the body the admin is given, or a request with
    no session, or with the session of an owner of the company, anything
    but 401 `Unauthorized`; or one of the three readings writes a row;
    no_claim=the three readings at one address each; that an unknown id
    and another company's answer 404 is the first piece's tests'.
    """
    ground = _ground(world)
    unit = world.fresh_unit()
    violation_id = record_finding(world, ground.photograph(unit=unit))["violation_id"]
    later = ground.photograph(start_round(world, MARCH), unit)
    read_with_findings(world, later, (VEHICLES,))
    look(world, later)
    log_closing(world, violation_id, later, propose_closing(world, violation_id, later))
    # The owner signs in first: a sign-in writes to the login's own row.
    owner = owner_client(world)
    set_company(world.company.id)
    before = table_rows()
    for url in (
        _photographs(ground.february),
        _photograph(later),
        _violation(violation_id),
    ):
        answer = read(clients["admin"], url)
        for role in ROLES:
            assert read(clients[role], url) == answer, (role, url)
        for who, client in (("nobody", ApiClient()), ("an owner", owner)):
            response = client.get(url)
            assert response.status_code == 401, (who, url)
            assert response.json() == UNAUTHORIZED, (who, url)
    set_company(world.company.id)
    assert table_rows() == before


@pytest.mark.django_db
def test_the_widened_readings_ask_the_same_whatever_the_rows(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=job rule 13 and work rule 6: the round's list costs the
    database the same for a page of two as for a page of fifty, whether
    its photographs were read or not and however many readings were not
    held against a rule that stands; and the photograph's reading and
    the violation's send a number of statements that does not grow with
    what waits;
    fails_when=for a round of fifty-two photographs that were all read,
    with three rule lines in force, one of whose sections an amendment
    has replaced, and fifty-two readings not held against the lawn's line
    as it stands, a page of fifty sends another number of statements than
    a page of two, or a statement of another text once its values are
    taken out; the list sends other than 22 statements, sixteen of them
    for the words of the three lines, which are asked once; a photograph
    with a reading, two waiting proposals, a rejected one and a look
    sends other than 33, or another number or another text with one more
    proposal that waits and one more that was rejected; or a violation
    with two proposed closings and a proposed finding that waits on a
    later photograph sends other than 16, or another number or another
    text with a third proposed closing, by another agent;
    no_claim=the numbers are of this ground and of the readings as they
    are today, written out so that a change is seen; a round with no
    reading sends 6, a photograph nothing was read or proposed on 28 and
    a violation with no proposal 15, which `test_statements.py` holds.
    """
    homes = [world.company.unit_ids[0]]
    for number in range(102, 153):
        homes.append(home(world, str(number), f"{number} Alder Way"))
    record_rule(world, LAWN)
    record_rule(world, TRASH)
    record_rule(world, VEHICLES, section_number="2")
    february = start_round(world, FEBRUARY)
    photographs = [
        added(system(world), february, unit_id, png(tail=f"home {index}".encode()))
        for index, unit_id in enumerate(homes)
    ]
    for photograph_id in photographs:
        log_reading(world, photograph_id)
    # The lawn's line is recorded again: no reading stands against it.
    record_rule(world, LAWN)
    set_company(world.company.id)
    client = clients["manager"]
    url = _photographs(february)

    def asked(limit: int) -> list[str]:
        page = read(client, url, {"limit": limit, "state": "all"})
        assert len(page["items"]) == limit and page["next_cursor"] is not None
        assert page["not_read_against"] == [
            {"kind": "lawn", "photographs": 52},
            {"kind": "trash_containers", "photographs": 0},
            {"kind": "vehicles", "photographs": 0},
        ]
        return _own(statements(client, url, {"limit": limit, "state": "all"}))

    of_two, of_fifty = asked(2), asked(50)
    assert len(of_two) == len(of_fifty) == 22
    assert [_shape(sql) for sql in of_two] == [_shape(sql) for sql in of_fifty]
    assert not any("inspection_photograph_image" in sql for sql in of_two)

    # One photograph with all there is to show.
    photograph_id = photographs[0]
    waits = propose_finding(world, photograph_id, LAWN)
    propose_finding(world, photograph_id, VEHICLES, TRAILER)
    rejected(world, propose_finding(world, photograph_id, TRASH, "Two bins."))
    look(world, photograph_id)
    set_company(world.company.id)
    sent = _own(statements(client, _photograph(photograph_id)))
    assert len(sent) == 33
    assert not any("inspection_photograph_image" in sql for sql in sent)
    # One more proposal that waits, by another agent, and one more that
    # was rejected, by another person, cost nothing more.
    other = second_agent(world, OTHER_AGENT)
    propose_finding(world, photograph_id, TRASH, "Two bins.", agent=other)
    again = propose_finding(world, photograph_id, LAWN, agent=other)
    assert reject(world, again, world.actors["manager"]).outcome == "executed"
    set_company(world.company.id)
    more = _own(statements(client, _photograph(photograph_id)))
    assert [_shape(sql) for sql in more] == [_shape(sql) for sql in sent]

    # One violation with two proposed closings and a finding to decide
    # first on its later photograph.
    rejected(world, waits)
    violation_id = record_finding(world, photograph_id, LAWN)["violation_id"]
    march = start_round(world, MARCH)
    later = added(system(world), march, homes[0], png(tail=b"later"))
    log_reading(world, later)
    propose_closing(world, violation_id, later)
    propose_closing(world, violation_id, later, from_readings=False)
    propose_finding(world, later, LAWN)
    set_company(world.company.id)
    sent = _own(statements(client, _violation(violation_id)))
    assert len(sent) == 16
    # A third proposed closing, by another agent, costs nothing more.
    _proposed(
        world,
        other,
        {
            "violation_id": str(violation_id),
            "reason": "withdrawn",
            "note": "Recorded on the wrong home.",
        },
    )
    set_company(world.company.id)
    more = _own(statements(client, _violation(violation_id)))
    assert [_shape(sql) for sql in more] == [_shape(sql) for sql in sent]
