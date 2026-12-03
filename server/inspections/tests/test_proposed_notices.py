"""What a violation's reading shows of a proposed notice
(docs/specs/s3-a-violation-followed.md, "What a person sees", criterion
15): `notice_proposals`, one for each proposal of `make_violation_notice`
that waits and names the violation, the earliest first, with the notice
the command would make for the proposal's two days as things stand, or
the code the command would refuse with.

The ground is the fixture's home 101 of Alder Association 1: its lawn
seen in the round of 2025-02-12, a first notice of 2025-02-14 to put
right by 2025-02-28, and the lawn seen again in the round of 2025-03-12.
A proposal is an agent's call of the command through the action layer,
which holds it as a proposal and runs no handler. The letters are written
out here. Every test is rolled back, and every name is made up.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.models import Proposal
from actions.tests.world import ROLES, World, table_rows
from conftest import ApiClient, executed, run_command
from inspections.models import ViolationNotice
from inspections.tests.reading import (
    CHANGING,
    CLOCKS,
    LOCKING,
    letter_digest,
    read,
    statements,
    utc,
)
from inspections.tests.readings_support import (
    approve,
    propose_closing,
    reject,
    second_agent,
)
from inspections.tests.support import (
    LAWN,
    NOTICE,
    added,
    close_as_cured,
    close_as_withdrawn,
    make_notice,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from inspections.tests.test_statements import WRITES_WITHIN, _own, _shape
from tenancy.context import set_company

FEBRUARY, MARCH = "2025-02-12", "2025-03-12"
FIRST_SEEN = "The front lawn has not been mowed and weeds stand above the door's sill."
SEEN_AGAIN = "Grass and weeds still stand above the door's sill."
THIRD_TIME = "The lawn stands uncut, and the weeds have gone to seed."

# The two days of the proposed notice: a day after the first notice's day
# to put right, and fourteen days from it, as the first notice gave.
NOTICE_DAY, CURE_BY = "2025-04-02", "2025-04-16"
# The labels a reading sends: the fixture's agent by its name, and the
# agent this file makes by its own.
AGENT = "Alder Agent"
OTHER_AGENT = "Another agent"

# The second notice of the fixture's home as it would be made for those
# two days, with its two sightings, written out.
LETTER = """Alder Management
On behalf of Alder Association 1

April 2, 2025

To the owner of 101, 101 Alder Way, Springfield 00000

Notice 2 about the lawn

On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill. It was seen again on March 12, 2025: Grass and weeds still stand above the door's sill.

Declaration of Alder Association 1, section 1, Name, says:

The community is known as Alder Association 1.

Please put this right by April 16, 2025.

If you have put it right already, or if you believe this notice is a mistake, contact Alder Management."""

FILE = png(tail=b"A made-up file.")
OTHER_FILE = png(tail=b"Another made-up file.")
THIRD_FILE = png(tail=b"A third made-up file.")
# A digest of no letter.
NO_LETTERS = "0" * 64


def _text(opening: str, length: int) -> str:
    """Made-up words of exactly `length` characters: an opening, a run of
    one letter and a full stop."""
    run = length - len(opening) - 2
    assert run >= 0, (opening, length)
    return f"{opening} {'x' * run}."


def _changed(letter: str, *pairs: tuple[str, str]) -> str:
    """A letter with each text of a pair in the place of the other, each
    of which stands in it exactly once."""
    for before, after in pairs:
        assert letter.count(before) == 1, before
        letter = letter.replace(before, after)
    return letter


@dataclass(frozen=True)
class Followed:
    """The ground of this file: the violation, its home, and the home's
    photograph of each of the two rounds."""

    violation_id: UUID
    unit_id: UUID
    february: UUID
    march: UUID
    first_photograph: UUID
    second_photograph: UUID


def _ground(world: World) -> Followed:
    """The lawn of the fixture's home 101, seen in February, with a first
    notice, and seen again in March. The company is left set."""
    record_rule(world, LAWN)
    unit_id = world.company.unit_ids[0]
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    first = added(system(world), february, unit_id, FILE)
    second = added(system(world), march, unit_id, OTHER_FILE)
    violation_id = UUID(record_finding(world, first, LAWN, FIRST_SEEN)["violation_id"])
    assert make_notice(world, violation_id, "2025-02-14", "2025-02-28")["number"] == 1
    assert record_finding(world, second, LAWN, SEEN_AGAIN)["opened"] is False
    set_company(world.company.id)
    return Followed(
        violation_id=violation_id,
        unit_id=unit_id,
        february=february,
        march=march,
        first_photograph=first,
        second_photograph=second,
    )


def _payload(
    violation_id: UUID,
    digest: str | None,
    notice_date: str = NOTICE_DAY,
    cure_by: str = CURE_BY,
) -> dict[str, Any]:
    """What a call of `make_violation_notice` is sent: the violation, the
    two days and, where one is given, the digest."""
    payload: dict[str, Any] = {
        "violation_id": str(violation_id),
        "notice_date": notice_date,
        "cure_by": cure_by,
    }
    if digest is not None:
        payload["letter_sha256"] = digest
    return payload


def _propose(
    agent: Actor,
    violation_id: UUID,
    digest: str | None,
    notice_date: str = NOTICE_DAY,
    cure_by: str = CURE_BY,
) -> UUID:
    """An agent's proposal of a notice, through the action layer: its id.
    It waits."""
    outcome = run_command(
        NOTICE, _payload(violation_id, digest, notice_date, cure_by), agent
    )
    assert outcome.outcome == "proposed", outcome
    assert outcome.result is not None
    return UUID(outcome.result["proposal_id"])


def _picture(photograph_id: UUID, round_id: UUID, walked_on: str) -> dict[str, Any]:
    """A photograph as a violation's reading sends it."""
    return {
        "id": str(photograph_id),
        "round_id": str(round_id),
        "walked_on": walked_on,
        "width": 8,
        "height": 6,
    }


def _shown(
    proposal_id: UUID,
    proposed_by: str = AGENT,
    notice_date: str = NOTICE_DAY,
    cure_by: str = CURE_BY,
    **drafted: Any,
) -> dict[str, Any]:
    """A proposed notice as the reading sends it, every name written out:
    with no number, no letter, no picture and no refusal, but for what a
    test gives it."""
    return {
        "proposal_id": str(proposal_id),
        "notice_date": notice_date,
        "cure_by": cure_by,
        "proposed_by": proposed_by,
        "proposed_at": utc(Proposal.objects.get(pk=proposal_id).created_at),
        "number": None,
        "letter": None,
        "photograph": None,
        "refusal": None,
        **drafted,
    }


def _violation(violation_id: UUID) -> str:
    return f"/api/violations/{violation_id}"


def _proposed(client: ApiClient, world: World, violation_id: UUID) -> Any:
    """The `notice_proposals` of a violation's reading."""
    set_company(world.company.id)
    return read(client, _violation(violation_id))["notice_proposals"]


def _refused(world: World, proposal_id: UUID, code: str) -> None:
    """A manager's approval of a proposal, which must be refused with a
    code and leave the proposal waiting."""
    outcome = approve(world, proposal_id, world.actors["manager"])
    assert (outcome.outcome, outcome.error_code, outcome.result) == (
        "rejected_invalid",
        code,
        None,
    ), (code, outcome)
    assert Proposal.objects.get(pk=proposal_id).status == "pending"


@pytest.mark.django_db
def test_a_proposed_notice_waits_with_its_draft_until_it_is_decided(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15, "a proposal that waits with its draft and a
    null `refusal`", and "none that was approved or rejected": a person
    who opens a violation reads the notice that was proposed for it, with
    the letter they would make by approving, and no longer reads it once
    somebody decided it;
    fails_when=a violation with no proposal of a notice is answered
    anything but an empty list; a proposal that waits is not answered, to
    the value, with its id, its two days, the label of the agent that
    made it, the time its row holds, the number 2, the letter written out
    in this file, the picture of March's photograph with its round, its
    day and its size, and a null refusal; a role is answered otherwise
    than the admin; a rejected proposal is still listed; a manager's
    approval of a proposal the reading gave a null refusal is refused, or
    stores another letter than the one that was read; or an approved
    proposal is still listed;
    no_claim=one violation and two proposals of the fixture's agent, one
    after the other, each for the same two days with the digest of the
    letter written out here. That a worker proposes such a notice is the
    tests' of `server/agents/tests/`.
    """
    ground = _ground(world)
    digest = letter_digest(LETTER, ground.second_photograph)
    client = clients["read_only"]
    assert _proposed(client, world, ground.violation_id) == []

    first = _propose(world.agent, ground.violation_id, digest)
    drafted: dict[str, Any] = {
        "number": 2,
        "letter": LETTER,
        "photograph": _picture(ground.second_photograph, ground.march, MARCH),
    }
    expected = _shown(first, **drafted)
    assert expected == {
        "proposal_id": str(first),
        "notice_date": "2025-04-02",
        "cure_by": "2025-04-16",
        "proposed_by": "Alder Agent",
        "proposed_at": utc(Proposal.objects.get(pk=first).created_at),
        "number": 2,
        "letter": LETTER,
        "photograph": {
            "id": str(ground.second_photograph),
            "round_id": str(ground.march),
            "walked_on": "2025-03-12",
            "width": 8,
            "height": 6,
        },
        "refusal": None,
    }
    assert _proposed(client, world, ground.violation_id) == [expected]
    for role in ROLES:
        assert _proposed(clients[role], world, ground.violation_id) == [expected], role

    # Rejected: it no longer waits, and is not listed.
    assert reject(world, first, world.actors["manager"]).outcome == "executed"
    assert _proposed(client, world, ground.violation_id) == []

    # Proposed again and approved by a manager: the letter that was read
    # is the letter that is stored, and nothing waits.
    second = _propose(world.agent, ground.violation_id, digest)
    assert _proposed(client, world, ground.violation_id) == [_shown(second, **drafted)]
    outcome = approve(world, second, world.actors["manager"])
    assert outcome.outcome == "executed", outcome
    made = ViolationNotice.objects.get(violation_id=ground.violation_id, number=2)
    assert made.letter == LETTER
    assert made.photograph_id == ground.second_photograph
    set_company(world.company.id)
    answer = read(client, _violation(ground.violation_id))
    assert answer["notice_proposals"] == []
    assert [notice["number"] for notice in answer["notices"]] == [1, 2]
    assert answer["notices"][1]["letter"] == LETTER


@pytest.mark.django_db
def test_a_letter_that_would_be_another_is_shown_as_it_stands_and_can_only_be_rejected(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15, "`draft_changed` after a finding is
    recorded" and "one whose payload holds no digest", and decision 9: a
    person approves the letter they read, so a proposed notice whose
    letter would be another by then is shown with the letter as it would
    be made and marked as one the command would refuse;
    fails_when=after a finding of the violation is recorded on a round
    walked before the proposal's day, the proposal that was made before
    it is answered a null refusal, anything but `draft_changed`, the
    letter of before, or another number, letter or picture than the
    draft's as it stands, with the third sighting and the picture of that
    round's photograph; a proposal whose stored payload holds no digest,
    or the digest of another letter, is answered a null refusal though
    its letter is the draft's; or the command does not refuse the
    approval of each with the code the reading gave;
    no_claim=three proposals for the same two days, by the fixture's
    agent: one with the digest of the letter of two sightings, one with
    none and one with a digest of no letter. A rule line or an amendment
    that changes the letter is not drawn here: the digest is of the whole
    letter, whatever changed it.
    """
    ground = _ground(world)
    client = clients["manager"]
    at_first = letter_digest(LETTER, ground.second_photograph)
    proposal = _propose(world.agent, ground.violation_id, at_first)
    drafted: dict[str, Any] = {
        "number": 2,
        "letter": LETTER,
        "photograph": _picture(ground.second_photograph, ground.march, MARCH),
    }
    assert _proposed(client, world, ground.violation_id) == [
        _shown(proposal, **drafted)
    ]

    # No digest, and the digest of another letter: the letter is the
    # draft's, and neither can be approved.
    with_none = _propose(world.agent, ground.violation_id, None)
    with_another = _propose(world.agent, ground.violation_id, NO_LETTERS)
    assert "letter_sha256" in Proposal.objects.get(pk=with_none).payload
    assert Proposal.objects.get(pk=with_none).payload["letter_sha256"] is None
    assert _proposed(client, world, ground.violation_id) == [
        _shown(proposal, **drafted),
        _shown(with_none, **drafted, refusal="draft_changed"),
        _shown(with_another, **drafted, refusal="draft_changed"),
    ]
    _refused(world, with_none, "draft_changed")
    _refused(world, with_another, "draft_changed")

    # The lawn is recorded a third time, on a round walked before the
    # proposal's day: the letter would now be another.
    late_march = start_round(world, "2025-03-26")
    third = added(system(world), late_march, ground.unit_id, THIRD_FILE)
    assert record_finding(world, third, LAWN, THIRD_TIME)["opened"] is False
    of_three = _changed(
        LETTER,
        (
            "door's sill.\n\nDeclaration",
            (
                "door's sill. It was seen again on March 26, 2025: The lawn "
                "stands uncut, and the weeds have gone to seed.\n\nDeclaration"
            ),
        ),
    )
    as_it_stands: dict[str, Any] = {
        "number": 2,
        "letter": of_three,
        "photograph": _picture(third, late_march, "2025-03-26"),
        "refusal": "draft_changed",
    }
    assert _proposed(client, world, ground.violation_id) == [
        _shown(proposal, **as_it_stands),
        _shown(with_none, **as_it_stands),
        _shown(with_another, **as_it_stands),
    ]
    _refused(world, proposal, "draft_changed")
    # A proposal made for the letter as it now stands is answered a null
    # refusal, and a manager's approval of it stores that letter.
    again = _propose(world.agent, ground.violation_id, letter_digest(of_three, third))
    assert _proposed(client, world, ground.violation_id)[3] == _shown(
        again, **{**as_it_stands, "refusal": None}
    )
    assert approve(world, again, world.actors["manager"]).outcome == "executed"
    made = ViolationNotice.objects.get(violation_id=ground.violation_id, number=2)
    assert (made.letter, made.photograph_id) == (of_three, third)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code", ["closed", "no_rule", "before_last_seen", "before_last_notice"]
)
def test_a_notice_the_command_would_not_make_is_shown_with_its_code_and_no_letter(
    world: World, clients: dict[str, ApiClient], code: str
) -> None:
    """protects=criterion 15, "the code of `why_no_notice` with the three
    others null" and "one on a closed violation": a proposal of a notice
    that waits is shown wherever the violation has come to, so that it
    can be decided, and says what the command would say of an approval;
    fails_when=a proposal that waits is left out once the violation is
    closed, once its rule is no longer in force, once the condition was
    recorded on a round walked after the proposal's day, or once a later
    notice was made; it is answered a number, a letter or a picture; its
    refusal is null, `draft_changed` or another code than the command
    refuses the approval with; or the two days, the proposer or the time
    are not the proposal's own;
    no_claim=one proposal for each of four codes, made with the digest of
    the letter as it stood, and then one thing recorded that stops the
    notice. `letter_too_long` is the next test's.
    """
    ground = _ground(world)
    client = clients["accountant"]
    proposal = _propose(
        world.agent,
        ground.violation_id,
        letter_digest(LETTER, ground.second_photograph),
    )
    assert _proposed(client, world, ground.violation_id)[0]["refusal"] is None

    if code == "closed":
        close_as_withdrawn(world, ground.violation_id)
    elif code == "no_rule":
        record_rule(world, LAWN, in_force=False)
    elif code == "before_last_seen":
        # Seen again a week after the day the proposed notice carries.
        april = start_round(world, "2025-04-09")
        later = added(system(world), april, ground.unit_id, THIRD_FILE)
        assert record_finding(world, later, LAWN, THIRD_TIME)["opened"] is False
    else:
        # A second notice made by hand, dated after the proposed one's day.
        made = make_notice(world, ground.violation_id, "2025-04-05", "2025-04-19")
        assert made["number"] == 2

    set_company(world.company.id)
    answer = read(client, _violation(ground.violation_id))
    assert answer["notice_proposals"] == [_shown(proposal, refusal=code)]
    assert _shown(proposal, refusal=code) == {
        "proposal_id": str(proposal),
        "notice_date": "2025-04-02",
        "cure_by": "2025-04-16",
        "proposed_by": "Alder Agent",
        "proposed_at": utc(Proposal.objects.get(pk=proposal).created_at),
        "number": None,
        "letter": None,
        "photograph": None,
        "refusal": code,
    }
    assert answer["status"] == ("withdrawn" if code == "closed" else "noticed")
    _refused(world, proposal, code)


@pytest.mark.django_db
def test_a_proposed_notice_is_shown_on_a_violation_that_was_put_right(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15, "one on a closed violation", and "What a
    person sees": a proposal that waits must be decided somewhere, so a
    violation that was closed while a notice was proposed still shows the
    proposal, as one that can only be rejected, though it shows no
    proposed closing and no later photograph any more;
    fails_when=the reading of a violation closed as put right leaves a
    proposed notice that waits out, answers it a letter, or anything but
    `closed`; still lists a proposed closing that waits or a later
    photograph; or no longer lists the proposed notice once another
    proposal of the violation was decided;
    no_claim=one violation with a proposed notice and a proposed closing
    that both wait, closed by hand as put right by a photograph of April.
    """
    ground = _ground(world)
    client = clients["read_only"]
    april = start_round(world, "2025-04-09")
    later = added(system(world), april, ground.unit_id, THIRD_FILE)
    notice = _propose(
        world.agent,
        ground.violation_id,
        letter_digest(LETTER, ground.second_photograph),
    )
    closing = propose_closing(world, ground.violation_id, later, from_readings=False)
    set_company(world.company.id)
    answer = read(client, _violation(ground.violation_id))
    assert [one["proposal_id"] for one in answer["closing_proposals"]] == [str(closing)]
    assert [one["proposal_id"] for one in answer["notice_proposals"]] == [str(notice)]
    assert answer["notice_proposals"][0]["refusal"] is None

    close_as_cured(world, ground.violation_id, later)
    set_company(world.company.id)
    answer = read(client, _violation(ground.violation_id))
    assert answer["status"] == "cured"
    assert (answer["closing_proposals"], answer["later_photographs"]) == ([], [])
    assert answer["notice_proposals"] == [_shown(notice, refusal="closed")]
    _refused(world, notice, "closed")


@pytest.mark.django_db
def test_a_letter_that_would_be_too_long_is_shown_with_its_code(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15, the fifth code of `why_no_notice`: a
    proposed notice whose letter could not be stored is shown as one the
    command would refuse, with no letter;
    fails_when=a proposal for two days whose letter would be over 40,000
    characters is answered a letter, a null refusal, `draft_changed` or
    anything but `letter_too_long`, the reading fails, or the command
    does not refuse the approval with that code;
    no_claim=one violation with sixty-one sightings of one round, each
    of 300 characters, and a rule whose section has a body of 20,000
    characters: the exact length at which a letter is too long is
    `test_notice.py`'s.
    """
    body = _text("The owner of a home keeps its lawn mown", 20_000)
    document_id = executed(
        "record_document",
        {
            "association_id": str(world.association_id),
            "kind": "rules",
            "title": "Rules of Alder Association 1",
            "effective_date": "2021-06-01",
            "sections": [{"number": "1", "heading": "Lawns", "body": body}],
        },
        world.admin,
    )["document_id"]
    record_rule(world, LAWN, document_id=UUID(document_id))
    february = start_round(world, FEBRUARY)
    unit_id = world.company.unit_ids[0]
    violations = set()
    for number in range(61):
        photograph = added(
            system(world), february, unit_id, png(tail=f"sighting {number}".encode())
        )
        seen = _text(f"Sighting {number:02d}: weeds stand in the front lawn", 300)
        violations.add(record_finding(world, photograph, LAWN, seen)["violation_id"])
    (violation_id,) = (UUID(one) for one in violations)
    proposal = _propose(world.agent, violation_id, NO_LETTERS)

    assert _proposed(clients["manager"], world, violation_id) == [
        _shown(proposal, refusal="letter_too_long")
    ]
    _refused(world, proposal, "letter_too_long")


@pytest.mark.django_db
def test_proposed_notices_come_the_earliest_first(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects="What a person sees", "the earliest first": where more
    than one notice was proposed for a violation, a person reads them in
    the order they were proposed in, each with its own days and its own
    proposer;
    fails_when=three proposals that wait are answered in another order
    than the one they were made in: by their days, by their proposers'
    labels, the latest first, or by anything else; one takes another's
    days or proposer; or, once the first was rejected, the two that are
    left change their order;
    no_claim=three proposals of two agents for three pairs of days, made
    one after the other in one transaction; no runner of this piece
    leaves two that wait. The order is that of the proposals' ids, which
    the database gives in the order of the rows' making.
    """
    ground = _ground(world)
    client = clients["read_only"]
    other = second_agent(world, OTHER_AGENT)
    # Made in this order: the latest days first, and the other agent's in
    # the middle, so that no other order gives the same list.
    made = [
        (world.agent, AGENT, "2025-04-10", "2025-04-24"),
        (other, OTHER_AGENT, "2025-04-02", "2025-04-16"),
        (world.agent, AGENT, "2025-04-05", "2025-04-19"),
    ]
    proposals = [
        _propose(agent, ground.violation_id, None, notice_date, cure_by)
        for agent, _, notice_date, cure_by in made
    ]
    assert proposals == sorted(proposals)

    def listed() -> list[tuple[str, str, str, str]]:
        return [
            (
                one["proposal_id"],
                one["proposed_by"],
                one["notice_date"],
                one["cure_by"],
            )
            for one in _proposed(client, world, ground.violation_id)
        ]

    expected = [
        (str(proposal), label, notice_date, cure_by)
        for proposal, (_, label, notice_date, cure_by) in zip(
            proposals, made, strict=True
        )
    ]
    assert listed() == expected
    assert [days for *_, days in expected] == ["2025-04-24", "2025-04-16", "2025-04-19"]

    assert reject(world, proposals[0]).outcome == "executed"
    assert listed() == expected[1:]


@pytest.mark.django_db
def test_a_proposal_that_holds_no_two_days_is_left_out_and_the_reading_answers(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects="What a person sees", read as the closings are read: a
    stored payload is what an agent sent, so a row that holds no day
    where a day belongs does not take the violation's pane away from the
    people who read it;
    fails_when=a pending proposal of the command that names the violation
    and holds a text that is no day, or nothing, under one of its two
    days makes the reading fail, or is answered as a proposed notice; or
    a proposal beside it that holds both days is no longer answered;
    no_claim=two rows this test writes into `proposal` itself, around the
    action layer, which stores a payload only once the command's own
    schema has taken it: no call can leave such a row today. Such a row
    is shown nowhere on this page.
    """
    ground = _ground(world)
    kept = _propose(world.agent, ground.violation_id, None)
    for days in (
        {"notice_date": "soon", "cure_by": CURE_BY},
        {"notice_date": NOTICE_DAY},
        {"notice_date": NOTICE_DAY, "cure_by": 20250416},
    ):
        Proposal.objects.create(
            company_id=world.company.id,
            association_id=world.association_id,
            command_name=NOTICE,
            payload={"violation_id": str(ground.violation_id), **days},
            proposed_by_agent_id=world.company.agent_id,
            reason="suggest",
        )
    assert Proposal.objects.filter(command_name=NOTICE, status="pending").count() == 4

    shown = _proposed(clients["read_only"], world, ground.violation_id)
    assert [one["proposal_id"] for one in shown] == [str(kept)]
    assert shown[0]["refusal"] == "draft_changed"
    assert shown[0]["letter"] == LETTER


@pytest.mark.django_db
def test_the_reading_writes_nothing_and_what_a_proposed_notice_costs(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=inspection rule 10 and criterion 17 of M4-7-1
    (docs/specs/m4-7-1-inspections.md) for the widened reading: opening a
    violation changes nothing and reads no clock, whatever was proposed
    for it, and what it asks the database grows by a number that is
    known;
    fails_when=after the reading of a violation with no proposed notice,
    with one, with two or with one the command would refuse, a row of a
    fenced table of the company is not as it was; a statement the reading
    sends changes a row, takes a lock or names the database's clock; the
    reading of a violation sends more than one statement that names the
    command, or none, whether none, one, two or three were proposed; the
    reading of this violation with nothing proposed sends another number
    of statements than 15; one proposed notice whose letter is drafted
    adds another number than 24, a second another number than 23, or one
    the command would refuse for the day it carries another number than
    3; or a second proposed notice adds a statement of another text than
    the first's, once its values are taken out;
    no_claim=the numbers are of this ground and of the readings as they
    are today, written out so that a change is seen. The 15 are one more
    than this violation's reading sent before a notice could be proposed:
    the one statement that names the command. `test_statements.py` holds
    the same step on its own ground, 15 to 16. The 24 of the first
    proposed notice are one for the agents' names, which no row of this
    violation asked before, eleven for each of the command's two
    functions and one for the picture; the 23 of each one after it are
    those without the names; and the 3 are what `why_no_notice` reads
    before it finds the day too early. No runner of this piece leaves two
    that wait.
    """
    ground = _ground(world)
    client = clients["read_only"]
    url = _violation(ground.violation_id)

    def asked() -> list[str]:
        set_company(world.company.id)
        before = table_rows()
        sent = statements(client, url)
        set_company(world.company.id)
        assert table_rows() == before
        for sql in sent:
            words = sql.lstrip().upper()
            assert not words.startswith(CHANGING), sql
            assert WRITES_WITHIN.search(_shape(sql)) is None, sql
            assert not any(lock in words for lock in LOCKING), sql
            assert not any(clock in sql.lower() for clock in CLOCKS), sql
        return _own(sent)

    def of_the_command(sent: list[str]) -> list[str]:
        return [sql for sql in sent if "make_violation_notice" in sql]

    with_none = asked()
    assert len(of_the_command(with_none)) == 1
    assert "proposal" in of_the_command(with_none)[0]

    digest = letter_digest(LETTER, ground.second_photograph)
    _propose(world.agent, ground.violation_id, digest)
    with_one = asked()
    _propose(second_agent(world, OTHER_AGENT), ground.violation_id, digest)
    with_two = asked()
    # One the command would refuse for the day it carries: no letter is
    # drafted for it, and no picture read.
    _propose(world.agent, ground.violation_id, None, "2025-02-20", "2025-03-06")
    with_three = asked()
    refusals = [one["refusal"] for one in _proposed(client, world, ground.violation_id)]
    assert refusals == [None, None, "before_last_seen"]

    assert {
        "nothing proposed": len(with_none),
        "the first proposed notice adds": len(with_one) - len(with_none),
        "the second adds": len(with_two) - len(with_one),
        "one refused for its day adds": len(with_three) - len(with_two),
    } == {
        "nothing proposed": 15,
        "the first proposed notice adds": 24,
        "the second adds": 23,
        "one refused for its day adds": 3,
    }
    # However many wait, the command is named by one statement, which
    # reads them all.
    for sent in (with_one, with_two, with_three):
        assert len(of_the_command(sent)) == 1
    # A proposed notice's own statements stand last, in the order of the
    # proposals: the second's are the first's, text for text, once their
    # values are taken out, and what stands before them is what the
    # reading of one proposed notice sent before its own.
    own = len(with_two) - len(with_one)
    shapes = [_shape(sql) for sql in with_two]
    assert shapes[-own:] == shapes[-2 * own : -own]
    assert shapes[-own:] == [_shape(sql) for sql in with_one[-own:]]
    assert shapes[: -2 * own] == [_shape(sql) for sql in with_one[:-own]]
    # Of those 23: the command's two functions ask the same eleven, one
    # after the other, and the last reads the draft's photograph.
    assert own == 23
    assert shapes[-23:-12] == shapes[-12:-1]
    assert '"inspection_photograph"' in with_two[-1]
    assert not any("inspection_photograph_image" in sql for sql in with_three)
