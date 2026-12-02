"""Weeds, mildew and the mailbox through the commands as they are
(criterion 2 of docs/specs/m4-7-3-three-more-kinds.md): a rule line, a
finding, the violation it opens, a notice and a closing of each new kind
are recorded by a person, and the readings answer for those rows with the
kind's name; a rule line of a new kind takes no pickup day; a reading is
held against six rule lines, one of each kind, and no more; and a closing
from the readings asks of a new kind what it asks of the lawn.

The letter's fixture is the first piece's, `taylor.py`, with the
standards of upkeep beside its declaration. The rounds of the other
tests are walked on Wednesdays, 2025-02-12 and 2025-03-12. Every test is
rolled back, and every row but those of the one raw insert that is said
to be one is made through a command.
"""

import datetime
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from django.db import IntegrityError, transaction

from actions.execute import CommandOutcome
from actions.models import Proposal
from actions.tests.world import World, table_counts
from conftest import ApiClient, executed, run_command
from inspections import rules, standing
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionRule,
    PhotographReading,
    PhotographReadingProposal,
    PhotographReadingRule,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from inspections.tests.raw_rows import Ground, insert_violation
from inspections.tests.reading import letter_digest, read
from inspections.tests.readings_support import (
    approve,
    log_closing,
    log_reading,
    propose_closing,
    propose_finding,
    read_with_findings,
    reading_payload,
    rules_held,
)
from inspections.tests.support import (
    CLOSE,
    FINDING,
    KINDS,
    LAWN,
    LOG_READING,
    NEW_KINDS,
    NOTICE,
    RULE,
    TRASH,
    added,
    inspection_rows,
    png,
    record_finding,
    record_rule,
    run_sql,
    start_round,
    system,
)
from inspections.tests.taylor import (
    FIRST_CURE_BY,
    FIRST_NOTICE_DATE,
    FIRST_ROUND,
    SECOND_PICTURE,
    SECOND_ROUND,
    UPKEEP_ABOUT,
    UPKEEP_OBSERVATIONS,
    UPKEEP_SECTIONS,
    UPKEEP_TITLE,
    Taylor,
    build_taylor,
    record_upkeep,
    upkeep_letter,
)

# Wednesdays.
FEBRUARY = "2025-02-12"
MARCH = "2025-03-12"
# Thursday, with Monday as 0: the pickup day of the trash containers' line
# here, so that a round walked on a Wednesday is the day before it.
THURSDAY = 3
# The key that gives a home one open violation of a kind, and the check
# that holds a pickup day to trash containers.
ONE_OPEN = "violation_unit_kind_previous_closing_uniq"
PICKUP_DAY_OF_TRASH = "inspection_rule_pickup_weekday_kind_check"

AUDIT = "/api/audit"


@pytest.fixture
def taylor(db: None) -> Taylor:
    """The spec's fixture for the letter, in the test's transaction."""
    return build_taylor()


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _not_valid(outcome: CommandOutcome, detail: str) -> None:
    """The call was refused as not valid, with exactly that detail."""
    assert (outcome.outcome, outcome.error_code, outcome.detail, outcome.result) == (
        "rejected_invalid",
        "validation_error",
        detail,
        None,
    ), (detail, outcome)


def _state() -> tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]]:
    """Every row of the fifteen tables, and the row count of every
    table."""
    return inspection_rows(), table_counts()


def _stored_only_its_entry(
    before: tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]],
) -> None:
    rows, counts = before
    assert _state() == (rows, {**counts, "audit_entry": counts["audit_entry"] + 1})


# --- From a rule line to a closing, by hand ---------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("kind", NEW_KINDS)
def test_a_new_kind_goes_from_a_rule_line_to_a_closing_by_hand(
    taylor: Taylor, kind: str
) -> None:
    """protects=criterion 2: a person records a rule line of weeds, of
    mildew and of the mailbox that cites a section of the association's
    own documents, adds a photograph, records a finding, which opens the
    home's violation of that kind, makes the notice the draft showed,
    and closes the violation as put right by a later photograph, each
    through the command as it is; and every reading answers for those
    rows with the kind's name;
    fails_when=one of the five commands, called by a staff member with a
    payload of the new kind, is not carried out; a row does not hold the
    kind, the rule line the finding and the notice rest on, or the staff
    member as the one who recorded it; the letter differs in one
    character from the spec's first letter with its three places of the
    lawn changed: the line "Notice 1 about" with the kind's words, weeds,
    mildew or the mailbox, what was seen, and the cited section's own
    title, number, heading and text; the draft's digest is not the
    letter's and the photograph's; a second open violation of the home
    and the kind is taken by the database, or a second finding opens
    one; or one of the readings, what the page opens on, a round's
    photographs, one photograph, the violations, one violation, the
    draft and the Audit log, does not answer 200 with the kind's name,
    as when the type a response is held to lacks the kind;
    no_claim=one home and one violation for each kind, on the first
    piece's fixture; the photograph a person adds is a picture the
    company holds, as the command asks. No picture is drawn and none is
    read: what a picture shows of a new kind is the world's.
    """
    admin = taylor.admin
    assert admin.type == "staff"
    document_id = record_upkeep(taylor)
    number, heading, body = UPKEEP_SECTIONS[kind]
    observation = UPKEEP_OBSERVATIONS[kind]

    # 1. A rule line that cites the kind's section of the standards.
    rule_id = UUID(
        executed(
            RULE,
            {
                "association_id": str(taylor.association_id),
                "kind": kind,
                "document_id": str(document_id),
                "section_number": number,
                "pickup_weekday": None,
                "in_force": True,
            },
            admin,
        )["rule_id"]
    )
    line = InspectionRule.objects.get(pk=rule_id)
    assert (
        line.association_id,
        line.kind,
        line.document_id,
        line.section_number,
        line.pickup_weekday,
        line.in_force,
        line.recorded_by_type,
        line.recorded_by_id,
    ) == (
        taylor.association_id,
        kind,
        document_id,
        number,
        None,
        True,
        "staff",
        admin.id,
    )
    in_force = standing.rules_in_force(taylor.association_id)
    assert {of: rule.id for of, rule in in_force.items()} == {
        "lawn": taylor.rule_id,
        kind: rule_id,
    }

    # 2. A photograph of the home in the first round, added by the person:
    # a picture the company holds.
    seen = added(admin, taylor.first_round, taylor.unit_id, SECOND_PICTURE)
    photograph = InspectionPhotograph.objects.get(pk=seen)
    assert (photograph.added_by_type, photograph.added_by_id) == ("staff", admin.id)

    # 3. A finding of the kind on it opens the home's violation of the
    # kind.
    found = executed(
        FINDING,
        {"photograph_id": str(seen), "kind": kind, "observation": observation},
        admin,
    )
    assert found["opened"] is True
    violation_id = UUID(found["violation_id"])
    violation = Violation.objects.get(pk=violation_id)
    assert (
        violation.association_id,
        violation.unit_id,
        violation.kind,
        violation.previous_closing_id,
    ) == (taylor.association_id, taylor.unit_id, kind, None)
    finding = InspectionFinding.objects.get(pk=found["finding_id"])
    assert (
        finding.photograph_id,
        finding.kind,
        finding.rule_id,
        finding.observation,
        finding.violation_id,
        finding.recorded_by_type,
        finding.recorded_by_id,
    ) == (seen, kind, rule_id, observation, violation_id, "staff", admin.id)

    # 4. The notice. The draft is the spec's first letter with its three
    # places of the lawn changed, and the person makes the letter they
    # read.
    client = ApiClient()
    assert client.login("admin@example.com").status_code == 200
    days = {"notice_date": FIRST_NOTICE_DATE, "cure_by": FIRST_CURE_BY}
    letter = upkeep_letter(kind)
    paragraphs = letter.split("\n\n")
    assert len(paragraphs) == 9
    assert paragraphs[3] == f"Notice 1 about {UPKEEP_ABOUT[kind]}"
    assert paragraphs[4].endswith(f"this was seen at the home: {observation}")
    assert paragraphs[5] == f"{UPKEEP_TITLE}, section {number}, {heading}, says:"
    assert paragraphs[6] == body
    assert read(client, f"/api/violations/{violation_id}/notice-draft", days) == {
        "number": 1,
        "letter": letter,
        "letter_sha256": letter_digest(letter, seen),
        "photograph_id": str(seen),
    }
    made = executed(
        NOTICE,
        {
            "violation_id": str(violation_id),
            **days,
            "letter_sha256": letter_digest(letter, seen),
        },
        admin,
    )
    assert made["number"] == 1
    notice = ViolationNotice.objects.get(pk=made["notice_id"])
    assert (
        notice.violation_id,
        notice.number,
        notice.letter,
        notice.rule_id,
        notice.photograph_id,
        notice.made_by_type,
        notice.made_by_id,
    ) == (violation_id, 1, letter, rule_id, seen, "staff", admin.id)

    # A home has at most one open violation of the kind: the database
    # refuses a second, written around the commands, and the command adds
    # a second finding to the one that is open.
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_violation(
            taylor.company_id, taylor.association_id, taylor.unit_id, kind=kind
        )
    assert _constraint(error.value) == ONE_OPEN
    again = executed(
        FINDING,
        {
            "photograph_id": str(taylor.first_photograph),
            "kind": kind,
            "observation": "Seen on the home's other photograph of the day.",
        },
        admin,
    )
    assert (again["opened"], UUID(again["violation_id"])) == (False, violation_id)
    assert Violation.objects.filter(unit_id=taylor.unit_id, kind=kind).count() == 1

    # The readings, while the violation is open: each answers with the
    # kind's name.
    association = f"/api/associations/{taylor.association_id}"
    opened = read(client, f"{association}/inspections")
    assert [rule["kind"] for rule in opened["rules"]] == ["lawn", kind]
    shown = opened["rules"][1]
    assert (
        shown["rule_id"],
        shown["in_force"],
        shown["pickup_weekday"],
        shown["document"],
        shown["section"],
    ) == (
        str(rule_id),
        True,
        None,
        {"id": str(document_id), "title": UPKEEP_TITLE},
        {"number": number, "heading": heading, "body": body, "replaced_by": None},
    )
    assert opened["violations"] == {"to_notice": 0, "noticed": 1, "closed": 0}
    of_round = read(client, f"/api/inspection-rounds/{taylor.first_round}/photographs")
    assert {
        item["id"]: [(one["kind"], one["violation_id"]) for one in item["findings"]]
        for item in of_round["items"]
    } == {
        str(seen): [(kind, str(violation_id))],
        str(taylor.first_photograph): [(kind, str(violation_id))],
    }
    one = read(client, f"/api/inspection-photographs/{seen}")
    assert [(held["kind"], held["observation"]) for held in one["findings"]] == [
        (kind, observation)
    ]
    assert [rule["kind"] for rule in one["rules"]] == ["lawn", kind]
    assert one["open_violations"] == [
        {
            "id": str(violation_id),
            "kind": kind,
            "status": "noticed",
            "first_seen": FIRST_ROUND,
        }
    ]
    listed = read(client, f"{association}/violations")
    assert [(item["id"], item["kind"], item["status"]) for item in listed["items"]] == [
        (str(violation_id), kind, "noticed")
    ]
    whole = read(client, f"/api/violations/{violation_id}")
    assert (whole["kind"], whole["status"]) == (kind, "noticed")
    assert (whole["rule"]["kind"], whole["rule"]["section"]["body"]) == (kind, body)
    assert [held["letter"] for held in whole["notices"]] == [letter]
    assert [later["id"] for later in whole["later_photographs"]] == [
        str(taylor.second_photograph)
    ]
    assert [later["pickup_day"] for later in whole["later_photographs"]] == [False]

    # 5. The closing, as put right by the home's photograph of the later
    # round.
    closing_id = UUID(
        executed(
            CLOSE,
            {
                "violation_id": str(violation_id),
                "reason": "cured",
                "photograph_id": str(taylor.second_photograph),
                "note": "",
            },
            admin,
        )["closing_id"]
    )
    closing = ViolationClosing.objects.get(pk=closing_id)
    assert (
        closing.violation_id,
        closing.unit_id,
        closing.kind,
        closing.reason,
        closing.photograph_id,
        closing.closed_by_type,
        closing.closed_by_id,
    ) == (
        violation_id,
        taylor.unit_id,
        kind,
        "cured",
        taylor.second_photograph,
        "staff",
        admin.id,
    )
    assert rules.open_violation(taylor.unit_id, kind) is None

    # The readings, once it is closed.
    whole = read(client, f"/api/violations/{violation_id}")
    assert (whole["kind"], whole["status"]) == (kind, "cured")
    assert (
        whole["closing"]["reason"],
        whole["closing"]["photograph"]["id"],
        whole["closing"]["photograph"]["walked_on"],
    ) == ("cured", str(taylor.second_photograph), SECOND_ROUND)
    closed = read(client, f"{association}/violations", {"status": "closed"})
    assert [
        (item["id"], item["kind"], item["status"], item["closed"]["reason"])
        for item in closed["items"]
    ] == [(str(violation_id), kind, "cured", "cured")]
    assert read(client, f"{association}/inspections")["violations"] == {
        "to_notice": 0,
        "noticed": 0,
        "closed": 1,
    }
    assert read(client, f"/api/inspection-photographs/{seen}")["open_violations"] == []

    # The Audit log names the kind for each of the four commands that
    # hold one: the rule line, the two findings, the notice and the
    # closing of this test, and the lawn's rule line of the fixture.
    log = read(client, AUDIT, {"limit": 200})
    assert log["next_cursor"] is None
    named = sorted(
        (entry["command_name"], entry["thing"]["rule_kind"])
        for entry in log["items"]
        if entry["command_name"] in (RULE, FINDING, NOTICE, CLOSE)
    )
    assert named == sorted(
        [
            (RULE, "lawn"),
            (RULE, kind),
            (FINDING, kind),
            (FINDING, kind),
            (NOTICE, kind),
            (CLOSE, kind),
        ]
    )


# --- No pickup day for a new kind -------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("kind", NEW_KINDS)
def test_a_rule_line_of_a_new_kind_takes_no_pickup_day(world: World, kind: str) -> None:
    """protects=criterion 2: none of the new kinds has a pickup day or
    any other fact of its own: a pickup day goes with trash containers
    and with no other kind, in the payload and in the database itself;
    fails_when=a rule line of weeds, of mildew or of the mailbox with a
    pickup day, Monday's 0 among them, is carried out, is refused as
    anything but not valid with `pickup_weekday_not_allowed`, or stores
    anything but its audit entry; the same line with no pickup day is
    not carried out; the database takes a row of the kind with a pickup
    day, written around the command, or refuses it by anything but the
    check that holds a pickup day to trash containers; that check's
    condition is another than the first migration wrote; or the database
    refuses the row with no pickup day;
    no_claim=the first section of the fixture's declaration stands for
    the line; the check's condition is read as PostgreSQL 18 writes it
    out.
    """
    payload = {
        "association_id": str(world.association_id),
        "kind": kind,
        "document_id": str(world.company.document_id),
        "section_number": "1",
        "in_force": True,
    }
    for weekday in (0, 3, 6):
        before = _state()
        _not_valid(
            run_command(RULE, {**payload, "pickup_weekday": weekday}, world.admin),
            "payload: pickup_weekday_not_allowed",
        )
        _stored_only_its_entry(before)
    # With none, the line is recorded.
    taken = executed(RULE, {**payload, "pickup_weekday": None}, world.admin)
    line = InspectionRule.objects.get(pk=taken["rule_id"])
    assert (line.kind, line.pickup_weekday, line.in_force) == (kind, None, True)

    # The database's own check, whoever writes the row.
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    company = world.company
    ground = Ground(
        company.id, world.association_id, company.unit_ids[0], company.document_id
    )
    for weekday in (0, 3, 6):
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            ground.row("inspection_rule", kind=kind, pickup_weekday=weekday)
        assert _constraint(error.value) == PICKUP_DAY_OF_TRASH, weekday
    ground.row("inspection_rule", kind=kind, pickup_weekday=None)
    assert run_sql(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conname = %s AND conrelid = 'inspection_rule'::regclass",
        [PICKUP_DAY_OF_TRASH],
    ) == [
        ("CHECK (((kind = 'trash_containers'::text) = (pickup_weekday IS NOT NULL)))",)
    ]


# --- A reading held against six rule lines ----------------------------------------


@pytest.mark.django_db
def test_a_reading_held_against_six_rule_lines_is_logged_and_no_more(
    world: World,
) -> None:
    """protects=criterion 2 and the section "The six kinds": a reading
    holds one rule line for each kind in force, six at most, and one
    finding it led to for each;
    fails_when=a reading that was held against the six rule lines in
    force, one of each kind, and led to a finding of each, is not
    carried out; its row does not hold `rules_sent` 6; its rows of
    `photograph_reading_rule` are not one for each of the six kinds,
    with the kind's own line and digest, or those of
    `photograph_reading_proposal` not one for each kind; or a payload
    that names seven rule lines, six with one kind twice, a seventh name
    as a kind, `rules_sent` 7, or seven proposals is carried out, is
    refused as anything but not valid with the detail written out here,
    or stores anything but its audit entry;
    no_claim=the first section of the fixture's declaration stands for
    all six lines; the proposals are the fixture's agent's own calls,
    and the reading is logged as the system actor, as the runner logs
    one. What the database holds of `rules_sent` is
    test_six_kinds_tables.py's.
    """
    lines_by_kind = {kind: record_rule(world, kind) for kind in KINDS}
    assert len(lines_by_kind) == 6
    held = rules_held(world.association_id)
    assert [(line["kind"], line["rule_id"]) for line in held] == [
        (kind, str(rule_id)) for kind, rule_id in lines_by_kind.items()
    ]

    def photograph() -> UUID:
        """A photograph nothing uses, of a home and a round of its own."""
        number = world.number()
        day = datetime.date(2026, 1, 1) + datetime.timedelta(days=number)
        round_id = start_round(world, day.isoformat())
        content = png(tail=f"photograph {number}".encode())
        return added(system(world), round_id, world.fresh_unit(), content)

    def proposals(photograph_id: UUID) -> list[dict[str, str]]:
        """A proposed finding of each of the six kinds on a photograph."""
        return [
            {
                "kind": kind,
                "proposal_id": str(propose_finding(world, photograph_id, kind)),
            }
            for kind in KINDS
        ]

    photograph_id = photograph()
    led_to = proposals(photograph_id)
    payload = reading_payload(world, photograph_id, "read_findings", proposals=led_to)
    assert payload["rules_sent"] == 6 and payload["rules"] == held
    outcome = run_command(LOG_READING, payload, system(world))
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    reading = PhotographReading.objects.get(pk=outcome.result["reading_id"])
    assert (reading.photograph_id, reading.outcome, reading.rules_sent) == (
        photograph_id,
        "proposed",
        6,
    )
    assert sorted(
        PhotographReadingRule.objects.filter(reading_id=reading.id).values_list(
            "kind", "rule_id", "text_sha256"
        )
    ) == sorted(
        (line["kind"], UUID(line["rule_id"]), line["text_sha256"]) for line in held
    )
    assert sorted(
        PhotographReadingProposal.objects.filter(reading_id=reading.id).values_list(
            "kind", "proposal_id"
        )
    ) == sorted((one["kind"], UUID(one["proposal_id"])) for one in led_to)
    assert PhotographReadingRule.objects.filter(reading_id=reading.id).count() == 6
    # The photograph's reading names the six, in the order of the kinds.
    shown = read(world.client(), f"/api/inspection-photographs/{photograph_id}")
    assert [rule["kind"] for rule in shown["reading"]["rules"]] == list(KINDS)
    assert [rule["stands"] for rule in shown["reading"]["rules"]] == [True] * 6
    assert [one["kind"] for one in shown["proposals"]] == list(KINDS)
    assert [rule["kind"] for rule in shown["rules"]] == list(KINDS)

    def refused(detail: str, **changed: Any) -> None:
        payload = reading_payload(world, photograph(), **changed)
        before = _state()
        _not_valid(run_command(LOG_READING, payload, system(world)), detail)
        _stored_only_its_entry(before)

    lawn = held[0]
    # Seven rule lines, with the count of them or with six.
    refused(
        "payload.rules_sent: less_than_equal; payload.rules: too_long",
        rules=[*held, lawn],
    )
    refused("payload.rules: too_long", rules=[*held, lawn], rules_sent=6)
    # Six with one kind twice, and a seventh name as a kind.
    refused("payload: rules_not_as_sent", rules=[*held[:5], lawn])
    refused(
        "payload.rules.5.kind: literal_error",
        rules=[*held[:5], {**held[5], "kind": "fences"}],
    )
    # Seven said to be sent, with the six.
    refused("payload.rules_sent: less_than_equal", rules_sent=7)
    # Seven proposals.
    other = photograph()
    seven = proposals(other)
    before = _state()
    _not_valid(
        run_command(
            LOG_READING,
            reading_payload(
                world, other, "read_findings", proposals=[*seven, seven[0]]
            ),
            system(world),
        ),
        "payload.proposals: too_long",
    )
    _stored_only_its_entry(before)


# --- A closing from the readings --------------------------------------------------


@dataclass(frozen=True)
class Case:
    """A violation first seen in February and the photograph of its home
    in March."""

    kind: str
    violation_id: UUID
    later: UUID


@pytest.mark.django_db
@pytest.mark.parametrize("kind", NEW_KINDS)
def test_a_closing_from_the_readings_asks_of_a_new_kind_what_it_asks_of_the_lawn(
    world: World, kind: str
) -> None:
    """protects=criterion 2, the section "The six kinds" and inspection
    rule 23: a closing of a violation of weeds, of mildew or of the
    mailbox is proposed, and approved, from a later round's photograph of
    the home that was read with nothing found against the kind's rule
    line that stands, and from no other reading, as for the lawn; and
    none of the three is held to a pickup day;
    fails_when=`why_no_closing_from_readings` gives anything but none
    for a violation of the kind whose home's photograph of the later
    round was read with nothing found, or with a finding of another kind
    alone, against the lines in force; an admin's approval of the
    runner's proposal to close it from that photograph is not carried
    out as a cure by it; it gives anything but `proposed_before` where
    the reading found the kind itself, or an approval is then carried
    out; anything but `not_read` where the photograph has no reading;
    anything but `rule_changed` where the reading was not held against
    the kind's line, or the line was recorded again since; or the answer
    for the kind differs from the lawn's in the same place; or the kind
    is refused for the day before the pickup day, as trash containers
    are on that very round;
    no_claim=one home with one later photograph for each case; the
    readings are logged as the system actor and the proposals are the
    fixture's agent's own calls, as the runner leaves them. No picture is
    read: what a reading finds is what the test logs.
    """
    record_rule(world, LAWN)
    record_rule(world, TRASH, pickup_weekday=THURSDAY)
    record_rule(world, kind)
    february, march = start_round(world, FEBRUARY), start_round(world, MARCH)

    def photograph(round_id: UUID, unit_id: UUID) -> UUID:
        content = png(tail=f"photograph {world.number()}".encode())
        return added(system(world), round_id, unit_id, content)

    def case(of: str, *, read_nothing: bool = True) -> Case:
        """A violation of a kind on a home of its own, first seen in
        February, and the home's photograph of March: read with nothing
        found against the lines in force, or not read."""
        unit_id = world.fresh_unit()
        found = record_finding(
            world, photograph(february, unit_id), of, "What was seen in February."
        )
        assert found["opened"] is True
        later = photograph(march, unit_id)
        if read_nothing:
            log_reading(world, later)
        return Case(of, UUID(found["violation_id"]), later)

    def why(one: Case) -> str | None:
        return rules.why_no_closing_from_readings(
            Violation.objects.get(pk=one.violation_id),
            InspectionPhotograph.objects.select_related("round").get(pk=one.later),
        )

    # Read with nothing found against the line that stands: a closing can
    # be proposed, of the new kind as of the lawn. Trash containers of the
    # same round cannot: it was walked on the day before the pickup day.
    assert [line["kind"] for line in rules_held(world.association_id)] == [
        LAWN,
        TRASH,
        kind,
    ]
    assert why(case(kind)) is None
    assert why(case(LAWN)) is None
    assert why(case(TRASH)) == "pickup_day"

    # The runner's proposal to close it, approved by a person: a cure by
    # that photograph.
    cured = case(kind)
    proposal_id = propose_closing(world, cured.violation_id, cured.later)
    log_closing(world, cured.violation_id, cured.later, proposal_id)
    outcome = approve(world, proposal_id)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    closing = ViolationClosing.objects.get(violation_id=cured.violation_id)
    assert (closing.kind, closing.reason, closing.photograph_id) == (
        kind,
        "cured",
        cured.later,
    )
    assert Proposal.objects.get(pk=proposal_id).status == "approved"

    # A reading that found the kind itself: not, for the new kind as for
    # the lawn, and an approval of a closing proposed from it is refused.
    for of in (kind, LAWN):
        found_it = case(of, read_nothing=False)
        read_with_findings(world, found_it.later, (of,))
        assert why(found_it) == "proposed_before", of
        proposal_id = propose_closing(world, found_it.violation_id, found_it.later)
        refusal = approve(world, proposal_id)
        assert (refusal.outcome, refusal.error_code) == (
            "rejected_invalid",
            "finding_waits",
        ), of
        assert not ViolationClosing.objects.filter(
            violation_id=found_it.violation_id
        ).exists()
    # A reading that found another kind alone read the photograph, and
    # was held against this kind's line: a closing can be proposed.
    other = case(kind, read_nothing=False)
    read_with_findings(world, other.later, (LAWN,))
    assert why(other) is None

    # Not read, and read but not against the kind's line.
    for of in (kind, LAWN):
        unread = case(of, read_nothing=False)
        assert why(unread) == "not_read", of
        log_reading(
            world,
            unread.later,
            rules=[
                line for line in rules_held(world.association_id) if line["kind"] != of
            ],
        )
        assert why(unread) == "rule_changed", of
    # The kind's line recorded again since the reading: the reading was
    # held against another row.
    stale = case(kind)
    assert why(stale) is None
    record_rule(world, kind)
    assert why(stale) == "rule_changed"
