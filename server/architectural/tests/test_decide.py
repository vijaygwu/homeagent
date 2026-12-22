"""Recording what was decided and the day to decide by (criteria 5, 6, 9,
11, 12 and 15 of docs/specs/m2-3-architectural-requests.md): what the two
staff commands carry out and refuse. Every test is rolled back; two people
at once are test_real_commit.py's.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.actor import Actor
from actions.models import AutonomySetting
from actions.registry import ADMIN_MANAGER, get_command
from actions.tests.world import World, post_command, table_counts
from architectural.models import ArchitecturalDecideBy, ArchitecturalDecision
from architectural.status import records_of, request_status
from architectural.tests.support import (
    DAY,
    DECIDE,
    DECIDED,
    FIRST_OUTCOMES,
    MISSING,
    Asker,
    day,
    decide,
    decided,
    decision,
    ended,
    record_day,
    sent,
    staff_id,
    stored,
)
from conftest import TwoCompanies, run_command
from documents.tests.support import record as record_document
from ledger.tests.actors import system_actor
from portal.tests.support import read_today

pytestmark = pytest.mark.django_db


def _status(request_id: UUID) -> str:
    return request_status(records_of([request_id])[request_id])


def _day_payload(request_id: UUID, on: str | None = None) -> dict[str, Any]:
    return {"request_id": str(request_id), "day": on or day(30)}


def _refused(world: World, code: str, *args: Any, **changed: Any) -> None:
    """A decision that is refused with this code and stores nothing but the
    audit entry."""
    before = table_counts()
    assert ended(decide(world, *args, **changed)) == ("rejected_invalid", code)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}


@pytest.mark.parametrize("outcome", FIRST_OUTCOMES)
@pytest.mark.parametrize("role", ["admin", "manager"])
def test_a_person_records_each_outcome(
    world: World, asker: Asker, outcome: str, role: str
) -> None:
    """protects=criterion 9 and "The commands": an admin and a manager
    record each of the five, with the person, the association and the
    fields of the outcome;
    fails_when=one is refused, the row differs from the payload, or the
    status is not the outcome;
    no_claim=what each side reads is test_readings.py's.
    """
    request_id = sent(world, asker)
    ran = decide(world, request_id, outcome, actor=world.actors[role])
    assert ended(ran) == ("executed", None)
    row = ArchitecturalDecision.objects.get()
    payload = decision(world, request_id, outcome)
    for name in ("outcome", "decided_by", "section_number", "text"):
        assert getattr(row, name) == payload[name]
    assert (str(row.decided_on) if row.decided_on else None) == payload["decided_on"]
    assert (str(row.document_id) if row.document_id else None) == (
        payload["document_id"]
    )
    assert row.replaces_id is None
    assert row.association_id == world.company.association_ids[0]
    assert row.staff_user_id == staff_id(world, role)
    assert _status(request_id) == outcome


@pytest.mark.parametrize("outcome", [*FIRST_OUTCOMES, "not_decided"])
def test_fields_that_do_not_go_with_the_outcome_are_not_valid(
    world: World, asker: Asker, outcome: str
) -> None:
    """protects=criterion 9 and "The commands": a payload with one field
    more or one less than its outcome takes is not valid;
    fails_when=one is carried out, or a decision is stored;
    no_claim=the database holds the same for a row (test_tables.py).
    """
    request_id = sent(world, asker)
    standing = decided(world, request_id, "closed")
    right = decision(world, request_id, outcome, standing)
    given = decision(world, request_id, "denied")
    for name in ("decided_by", "decided_on", "document_id", "section_number", "text"):
        changed = {**right, name: given[name] if right[name] is None else None}
        ran = run_command(DECIDE, changed, world.actors["manager"])
        assert ended(ran) == ("rejected_invalid", "validation_error"), name
        assert ran.detail == "payload: fields_and_outcome"
    assert ArchitecturalDecision.objects.count() == 1
    assert ended(run_command(DECIDE, right, world.actors["manager"])) == (
        "executed",
        None,
    )


@pytest.mark.parametrize(
    "changed",
    [
        {"text": ""},
        {"text": "  \n "},
        {"text": "a" * 2_001},
        {"decided_by": "staff"},
        {"decided_on": "soon"},
        {"section_number": ""},
        {"outcome": "tabled"},
        {"another": "name"},
    ],
)
def test_a_value_outside_its_limits_is_not_valid(
    world: World, asker: Asker, changed: dict[str, Any]
) -> None:
    """protects="The tables": 1 to 2,000 characters once the ends are
    stripped, and each list as it is written;
    fails_when=a value outside is carried out;
    no_claim=a NUL character is the next test's.
    """
    payload = decision(world, sent(world, asker)) | changed
    ran = run_command(DECIDE, payload, world.actors["manager"])
    assert ended(ran) == ("rejected_invalid", "validation_error")
    assert not ArchitecturalDecision.objects.exists()


def test_a_nul_is_not_valid_and_the_ends_are_taken_off(
    world: World, asker: Asker
) -> None:
    """protects="The tables": a text with a NUL character is refused, and
    white space at the ends is not kept;
    fails_when=the payload takes the one or keeps the other;
    no_claim=the payload alone is asked of the NUL: what the action layer
    does with one is server/actions/tests/test_nul.py.
    """
    request_id = sent(world, asker)
    with pytest.raises(ValueError, match="NUL"):
        get_command(DECIDE).Payload.model_validate(
            decision(world, request_id, text="No\x00.")
        )
    decided(world, request_id, text="  <i>No</i>.\n")
    assert ArchitecturalDecision.objects.get().text == "<i>No</i>."


def test_a_first_record_cannot_say_nothing_was_decided(
    world: World, asker: Asker
) -> None:
    """protects=criterion 11: `not_decided` is a correction's alone;
    fails_when=a first record of it is carried out;
    no_claim=the database refuses it too (test_tables.py).
    """
    ran = decide(world, sent(world, asker), "not_decided")
    assert ended(ran) == ("rejected_invalid", "validation_error")


def test_each_refusal_of_a_decision_and_their_order(world: World, asker: Asker) -> None:
    """protects=criteria 6 and 9: `already_decided`, `already_followed`,
    `decided_in_the_future`, `decided_before_sent`, `unknown_source`,
    `replaced_source`, each asked before the ones after it;
    fails_when=a call that breaks several rules ends by a later one, or a
    refused call stores a row;
    no_claim=a day cannot be both too late and too early, nor a section
    both unknown and replaced.
    """
    request_id = sent(world, asker)
    standing = decided(world, request_id)
    follower = sent(world, asker, follows_id=request_id)
    wrong = {"decided_on": day(2), "section_number": "99"}
    _refused(world, "already_decided", request_id, **wrong)
    _refused(world, "already_followed", request_id, "denied", standing, **wrong)
    _refused(world, "decided_in_the_future", follower, **wrong)
    _refused(
        world, "decided_before_sent", follower, decided_on=day(-2), section_number="99"
    )
    _refused(
        world, "decided_before_sent", follower, decided_on=day(-2), section_number="2"
    )
    _refused(world, "unknown_source", follower, section_number="99")
    # The amendment of the fixture stands in the place of its section 2.
    _refused(world, "replaced_source", follower, section_number="2")
    assert _status(follower) == "waiting"


@pytest.mark.parametrize("outcome", DECIDED)
def test_a_decision_rests_on_a_section_in_force_of_its_association(
    world: World, asker: Asker, outcome: str
) -> None:
    """protects=criterion 9 and rule 2: a replaced section, one of another
    association and one that does not exist are refused for each of the
    three decisions, and the amendment that stands is taken;
    fails_when=one of the three is carried out, or the amendment's own
    section is refused;
    no_claim=that the section supports the decision is a person's to say.
    """
    request_id = sent(world, asker)
    elsewhere = record_document(world.admin, world.company.association_ids[1])
    _refused(world, "unknown_source", request_id, outcome, document_id=str(elsewhere))
    _refused(world, "unknown_source", request_id, outcome, section_number="1.1")
    _refused(world, "replaced_source", request_id, outcome, section_number="2")
    decided(
        world,
        request_id,
        outcome,
        document_id=str(world.company.amendment_id),
        section_number="2",
    )


def test_the_days_room_on_each_side(world: World, asker: Asker) -> None:
    """protects="The commands": tomorrow, and the day before the request
    was sent, are taken, for a reader whose date is not UTC's;
    fails_when=either is refused, or the day beyond either is taken;
    no_claim=the dates are the database's.
    """
    for days, code in ((2, "decided_in_the_future"), (-2, "decided_before_sent")):
        _refused(world, code, stored(world, asker).id, decided_on=day(days))
    for days in (1, -1):
        decided(world, stored(world, asker).id, decided_on=day(days))
    early = stored(world, asker).id
    assert ended(record_day(world, early, day(-2))) == (
        "rejected_invalid",
        "decide_by_before_sent",
    )
    assert ended(record_day(world, early, day(-1))) == ("executed", None)


def test_a_correction_takes_the_place_of_what_stood(world: World, asker: Asker) -> None:
    """protects=criterion 11 and rule 3: each correction names the record
    that stands, the status follows the new one, and every earlier row is
    as it was;
    fails_when=a correction that names an earlier record or none is
    carried out, a row is lost or changed, or the status is not the last
    one's;
    no_claim=what each side reads is test_readings.py's.
    """
    request_id = sent(world, asker)
    first = decided(world, request_id, "approved")
    before = ArchitecturalDecision.objects.values().get()
    second = decided(world, request_id, "approved_with_conditions", first)
    for named in (None, first):
        _refused(world, "already_decided", request_id, "denied", named)
    # A record of another request of the company stands there and not here.
    other = decided(world, sent(world, asker))
    _refused(world, "already_decided", request_id, "denied", other)
    third = decided(world, request_id, "denied", second)
    records = records_of([request_id])[request_id]
    assert [row.id for row in records.line] == [third, second, first]
    assert _status(request_id) == "denied"
    assert ArchitecturalDecision.objects.values().get(pk=first) == before


def test_a_request_put_back_waits_with_the_day_it_had(
    world: World, asker: Asker
) -> None:
    """protects=criterion 11: a correction to "Nothing was decided" makes
    the request wait again with its day, and it is decided again by naming
    that record;
    fails_when=the status or the day differs, a first record is taken
    after it, it is put back twice, or it cannot be decided again;
    no_claim=the owner's lines are test_readings.py's.
    """
    request_id = sent(world, asker)
    assert ended(record_day(world, request_id, day(30))) == ("executed", None)
    put_back = decided(
        world, request_id, "not_decided", decided(world, request_id, "approved")
    )
    assert _status(request_id) == "waiting"
    assert str(ArchitecturalDecideBy.objects.get().day) == day(30)
    # It waits, so a day can be recorded again.
    assert ended(record_day(world, request_id, day(20))) == ("executed", None)
    _refused(world, "already_decided", request_id, "approved")
    _refused(world, "already_decided", request_id, "not_decided", put_back)
    decided(world, request_id, "denied", put_back)
    assert _status(request_id) == "denied"


def test_each_refusal_of_a_day_and_their_order(world: World, asker: Asker) -> None:
    """protects=criterion 6: `already_decided` and then
    `decide_by_before_sent`;
    fails_when=a decided request takes a day, a day before the request is
    taken, or the second is said where both hold;
    no_claim=nothing of how far ahead a day may be.
    """
    request_id = sent(world, asker)
    for outcome in FIRST_OUTCOMES:
        ended_so = stored(world, asker).id
        decided(world, ended_so, outcome)
        for on in (day(-9), day(9)):
            assert ended(record_day(world, ended_so, on)) == (
                "rejected_invalid",
                "already_decided",
            )
    assert ended(record_day(world, request_id, day(-9))) == (
        "rejected_invalid",
        "decide_by_before_sent",
    )
    assert not ArchitecturalDecideBy.objects.exists()


@pytest.mark.parametrize("on", [None, "past", "ahead"])
@pytest.mark.parametrize("outcome", FIRST_OUTCOMES)
def test_a_day_blocks_and_decides_nothing(
    world: World, asker: Asker, outcome: str, on: str | None
) -> None:
    """protects=criterion 15: with no day, a day long past and a day ahead
    a request waits, and each of the five outcomes is recorded;
    fails_when=a day changes the status or refuses a record;
    no_claim=the mark of what is overdue is the page's.
    """
    request = stored(world, asker, sent_on=read_today().plus(-400))
    if on is not None:
        when = day(-300 if on == "past" else 300)
        assert ended(record_day(world, request.id, when)) == ("executed", None)
    assert _status(request.id) == "waiting"
    decided(world, request.id, outcome)
    assert _status(request.id) == outcome


def test_only_an_admin_and_a_manager_record(world: World, asker: Asker) -> None:
    """protects=criterion 5: the system's call of either command is
    refused, as are an accountant's and a read-only member's;
    fails_when=one of the three is carried out, or a role is added;
    no_claim=an agent is the next test's.
    """
    request_id = sent(world, asker)
    refused: list[Actor] = [
        world.actors["accountant"],
        world.actors["read_only"],
        system_actor(world.company.id),
    ]
    for name, payload in (
        (DECIDE, decision(world, request_id)),
        (DAY, _day_payload(request_id)),
    ):
        assert get_command(name).permission_roles == ADMIN_MANAGER
        for actor in refused:
            assert ended(run_command(name, payload, actor)) == (
                "denied_permission",
                "forbidden",
            )
        response = post_command(world.client("accountant"), name, payload)
        assert response.status_code == 403
    assert not ArchitecturalDecision.objects.exists()
    assert not ArchitecturalDecideBy.objects.exists()


@pytest.mark.parametrize("name", [DECIDE, DAY])
def test_an_agent_carries_out_neither(world: World, asker: Asker, name: str) -> None:
    """protects=criterion 5 and rule 1: an agent's call is never carried
    out, whatever its level, and no level `auto` can be set;
    fails_when=a row is stored for an agent, or `auto` is taken;
    no_claim=a stored `auto` is written around the command.
    """
    request_id = sent(world, asker)
    payload = (
        decision(world, request_id) if name == DECIDE else _day_payload(request_id)
    )
    assert get_command(name).agent_may_execute is False
    level = run_command(
        "set_autonomy_level",
        {"association_id": None, "command_name": name, "level": "auto"},
        world.admin,
    )
    assert level.outcome == "rejected_invalid"
    setting = AutonomySetting.objects.create(
        company_id=world.company.id, command_name=name, level="off"
    )
    for stored_level, outcome in (
        ("off", "blocked_off"),
        ("suggest", "proposed"),
        ("auto", "proposed"),
    ):
        setting.level = stored_level
        setting.save(update_fields=["level"])
        assert run_command(name, payload, world.agent).outcome == outcome
    assert not ArchitecturalDecision.objects.exists()
    assert not ArchitecturalDecideBy.objects.exists()


def test_an_id_that_is_not_there_is_not_found(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects="The commands": an id that is not the company's is refused
    `not_found`, before any rule is asked;
    fails_when=a request, a record or a document of another company or of
    none ends in anything else;
    no_claim=two companies' whole rows are the shared tests'.
    """
    request_id = sent(world, asker)
    not_found = ("rejected_invalid", "not_found")
    assert ended(decide(world, MISSING)) == not_found
    assert ended(decide(world, request_id, replaces_id=uuid4())) == not_found
    theirs = str(two_companies.b.document_id)
    assert ended(decide(world, request_id, document_id=theirs)) == not_found
    assert ended(record_day(world, MISSING, day(9))) == not_found
