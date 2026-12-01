"""`make_violation_notice` (docs/specs/m4-7-1-inspections.md, "Commands",
"The letter" and criterion 13): the stored letter of the spec's fixture,
character by character; the second notice; an amendment's words; the rule
line that stands when the notice is made; the six refusals, each alone
and in the spec's order; the draft a staff member must have read; the
number; and the sightings a notice reports.

The spec's fixture is built by `taylor.py`, with its two letters written
out. A staff member's notice needs the draft's digest, and every test
here works that digest out itself, from a letter written out in the test
and the id of the photograph: the SHA-256 of the letter followed by one
line with that id.
"""

import datetime
import hashlib
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import World
from conftest import executed, run_command
from inspections import rules
from inspections.models import (
    InspectionFinding,
    Violation,
    ViolationNotice,
    ViolationNoticeSighting,
)
from inspections.tests.support import (
    FINDING,
    LAWN,
    NOTICE,
    RULE,
    VEHICLES,
    added,
    close_as_cured,
    close_as_withdrawn,
    inspection_rows,
    make_notice,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from inspections.tests.taylor import (
    FIRST_CURE_BY,
    FIRST_LETTER,
    FIRST_NOTICE_DATE,
    FIRST_OBSERVATION,
    FOUR_DIFFERENCES,
    OTHER_SECTION_NUMBER,
    SECOND_CURE_BY,
    SECOND_LETTER,
    SECOND_NOTICE_DATE,
    SECOND_OBSERVATION,
    Taylor,
    build_taylor,
)

FEBRUARY = "2025-02-12"
MARCH = "2025-03-12"
APRIL = "2025-04-09"

# A digest that is no letter's.
NO_LETTERS = "0" * 64


@pytest.fixture
def taylor(db: None) -> Taylor:
    """The spec's fixture for the letter, in the test's transaction."""
    return build_taylor()


def _digest(letter: str, photograph_id: UUID) -> str:
    """What a draft's reading gives for a letter and its photograph,
    worked out here: the SHA-256 of the letter followed by one line with
    the photograph's id."""
    return hashlib.sha256(f"{letter}\n{photograph_id}\n".encode()).hexdigest()


def _changed(letter: str, *differences: tuple[str, str]) -> str:
    """A letter written out, with the places a test names changed. Each
    place stands in the letter exactly once."""
    for before, after in differences:
        assert letter.count(before) == 1, before
        letter = letter.replace(before, after)
    return letter


def _call(
    actor: Actor,
    violation_id: UUID | str,
    notice_date: str,
    cure_by: str,
    digest: str | None = None,
) -> CommandOutcome:
    """A call of the command, however it ends. With no digest the payload
    holds none, as the system actor's does."""
    payload: dict[str, Any] = {
        "violation_id": str(violation_id),
        "notice_date": notice_date,
        "cure_by": cure_by,
    }
    if digest is not None:
        payload["letter_sha256"] = digest
    return run_command(NOTICE, payload, actor)


def _refused(outcome: CommandOutcome, code: str) -> None:
    """A call that was refused with that code: not carried out, and not a
    failure."""
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), (
        code,
        outcome,
    )


def _made(outcome: CommandOutcome) -> ViolationNotice:
    """The notice a call that was carried out stored."""
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"notice_id", "number"}
    notice = ViolationNotice.objects.get(pk=outcome.result["notice_id"])
    assert notice.number == outcome.result["number"]
    return notice


def _sightings(notice_id: UUID) -> set[UUID]:
    """The findings a notice reports, by its own rows."""
    return set(
        ViolationNoticeSighting.objects.filter(notice_id=notice_id).values_list(
            "finding_id", flat=True
        )
    )


def _find(taylor: Taylor, photograph_id: UUID, observation: str) -> dict[str, Any]:
    """A finding of the lawn on a photograph of the spec's home, recorded
    by the company's admin: the command's result."""
    return executed(
        FINDING,
        {"photograph_id": str(photograph_id), "kind": LAWN, "observation": observation},
        taylor.admin,
    )


def _first_notice(taylor: Taylor) -> tuple[UUID, UUID, ViolationNotice]:
    """The spec's first sighting and the first notice of it, made by a
    staff member who hands back the digest of the letter the spec writes:
    the violation, the finding and the notice."""
    found = _find(taylor, taylor.first_photograph, FIRST_OBSERVATION)
    assert found["opened"] is True
    violation_id = UUID(found["violation_id"])
    notice = _made(
        _call(
            taylor.admin,
            violation_id,
            FIRST_NOTICE_DATE,
            FIRST_CURE_BY,
            _digest(FIRST_LETTER, taylor.first_photograph),
        )
    )
    return violation_id, UUID(found["finding_id"]), notice


def _photograph(world: World, round_id: UUID, unit_id: UUID | None = None) -> UUID:
    """A photograph of the fixture's first home, or of another, in a
    round: a file no earlier call of the test added."""
    content = png(tail=f"photograph {world.number()}".encode())
    return added(system(world), round_id, unit_id or world.company.unit_ids[0], content)


def _text(opening: str, length: int) -> str:
    """Made-up words of exactly `length` characters: an opening, a run of
    one letter and a full stop."""
    run = length - len(opening) - 2
    assert run >= 0, (opening, length)
    return f"{opening} {'x' * run}."


# --- The stored letter ------------------------------------------------------------


@pytest.mark.django_db
def test_the_first_notice_of_the_specs_fixture_is_stored_character_by_character(
    taylor: Taylor,
) -> None:
    """protects=criterion 13, first: a notice is the letter as it was
    made, stored whole: for the spec's company, association, home,
    declaration, round and observation it is the text the spec writes,
    character by character, and a staff member who hands back that
    letter's digest makes it;
    fails_when=the stored letter differs from the spec's text in one
    character; the call is not carried out with the digest of that text
    and the id of the first photograph, as when the command binds
    something else; or the notice's row holds another number, day, rule
    line, photograph, violation or maker than the call gave, or reports
    another finding than the one the violation held;
    no_claim=one home and one sighting; the letter as the function writes
    it with no database is test_letter.py's.
    """
    violation_id, finding_id, notice = _first_notice(taylor)
    assert notice.letter == FIRST_LETTER
    assert (
        notice.violation_id,
        notice.number,
        notice.notice_date,
        notice.cure_by,
        notice.rule_id,
        notice.photograph_id,
        notice.made_by_type,
        notice.made_by_id,
    ) == (
        violation_id,
        1,
        datetime.date(2025, 2, 14),
        datetime.date(2025, 2, 28),
        taylor.rule_id,
        taylor.first_photograph,
        "staff",
        taylor.admin.id,
    )
    assert _sightings(notice.id) == {finding_id}
    assert ViolationNotice.objects.count() == 1
    assert ViolationNoticeSighting.objects.count() == 1


@pytest.mark.django_db
def test_the_second_notice_is_the_first_with_its_four_differences(
    taylor: Taylor,
) -> None:
    """protects=criterion 13, second: a second notice, made after a second
    sighting, is the first with its date, "Notice 2", its day to put it
    right by and one more sentence, and the first notice stays as it was
    made;
    fails_when=the stored second letter differs from the spec's first in
    anything but the four differences; its photograph is not that of the
    latest sighting, or its digest is not bound to that photograph; it
    does not report both findings; or the first notice's letter or its
    one sighting changed;
    no_claim=the spec's two sightings, of 2025-02-12 and 2025-03-12, and
    the second notice dated two days after the second.
    """
    violation_id, first_finding, first = _first_notice(taylor)
    again = _find(taylor, taylor.second_photograph, SECOND_OBSERVATION)
    assert again["opened"] is False
    assert UUID(again["violation_id"]) == violation_id
    second = _made(
        _call(
            taylor.admin,
            violation_id,
            SECOND_NOTICE_DATE,
            SECOND_CURE_BY,
            _digest(SECOND_LETTER, taylor.second_photograph),
        )
    )
    assert second.letter == SECOND_LETTER
    assert second.letter == _changed(first.letter, *FOUR_DIFFERENCES)
    assert (
        second.number,
        second.notice_date,
        second.cure_by,
        second.rule_id,
        second.photograph_id,
    ) == (
        2,
        datetime.date(2025, 3, 14),
        datetime.date(2025, 3, 28),
        taylor.rule_id,
        taylor.second_photograph,
    )
    assert _sightings(second.id) == {first_finding, UUID(again["finding_id"])}
    # The first notice is as it was made.
    kept = ViolationNotice.objects.get(pk=first.id)
    assert (kept.letter, kept.number, kept.photograph_id) == (
        FIRST_LETTER,
        1,
        taylor.first_photograph,
    )
    assert _sightings(first.id) == {first_finding}


@pytest.mark.django_db
def test_sightings_of_one_round_stand_in_the_order_they_were_recorded(
    taylor: Taylor,
) -> None:
    """protects=a violation's sightings are its findings in the order of
    their rounds' days and then of their ids: two findings on two
    photographs of one round are reported in the order they were
    recorded, and the notice's photograph is that of the one recorded
    last;
    fails_when=the letter reports the two sightings of one day in the
    other order, leaves one out, or the notice names the photograph of
    the finding recorded first;
    no_claim=the spec's home with a second photograph of the round of
    2025-02-12; that the id of a row recorded later is the greater rests
    on the database's ids, which are given in time order.
    """
    beside = added(
        taylor.system, taylor.first_round, taylor.unit_id, png(tail=b"The side")
    )
    first = _find(taylor, taylor.first_photograph, FIRST_OBSERVATION)
    second = _find(taylor, beside, "The side lawn is as high as the front.")
    assert second["opened"] is False
    expected = _changed(
        FIRST_LETTER,
        (
            "above the door's sill.\n\nDeclaration",
            (
                "above the door's sill. It was seen again on February 12, 2025: "
                "The side lawn is as high as the front.\n\nDeclaration"
            ),
        ),
    )
    notice = _made(
        _call(
            taylor.admin,
            first["violation_id"],
            FIRST_NOTICE_DATE,
            FIRST_CURE_BY,
            _digest(expected, beside),
        )
    )
    assert notice.letter == expected
    assert notice.photograph_id == beside
    assert _sightings(notice.id) == {
        UUID(first["finding_id"]),
        UUID(second["finding_id"]),
    }


@pytest.mark.django_db
def test_a_replaced_section_is_quoted_in_the_amendments_words(taylor: Taylor) -> None:
    """protects=criterion 13, third: a notice quotes the rule as it
    stands: where an amendment has replaced the cited section, the letter
    names the amendment and holds its heading and its words, and a letter
    made before the amendment is never changed;
    fails_when=a notice made after the amendment quotes the declaration's
    title, heading or words; the letter's other paragraphs differ; a
    staff member's digest of the letter with the old words is carried
    out, though an amendment was recorded since that draft; or the first
    notice's letter changed;
    no_claim=one amendment to the spec's declaration, written here, whose
    one section has the number 5.8 and another heading.
    """
    violation_id, _, first = _first_notice(taylor)
    executed(
        "record_document",
        {
            "association_id": str(taylor.association_id),
            "kind": "amendment",
            "title": "First Amendment to the Declaration of Taylor Homeowners "
            "Association",
            "effective_date": "2025-03-01",
            "amends_document_id": str(taylor.document_id),
            "sections": [
                {
                    "number": "5.8",
                    "heading": "Upkeep of a Lot",
                    "body": "The owner of a home keeps the lawn of the lot mown "
                    "and its planting free of weeds.",
                }
            ],
        },
        taylor.admin,
    )
    days = (
        ("\n\nFebruary 14, 2025\n\n", "\n\nMarch 14, 2025\n\n"),
        ("\n\nNotice 1 about", "\n\nNotice 2 about"),
        ("put this right by February 28, 2025.", "put this right by March 28, 2025."),
    )
    # The draft a person read before the amendment was recorded.
    before = inspection_rows()
    stale = _changed(FIRST_LETTER, *days)
    _refused(
        _call(
            taylor.admin,
            violation_id,
            SECOND_NOTICE_DATE,
            SECOND_CURE_BY,
            _digest(stale, taylor.first_photograph),
        ),
        "draft_changed",
    )
    assert inspection_rows() == before
    expected = _changed(
        stale,
        (
            (
                "Declaration of Covenants, Conditions and Restrictions of Taylor "
                "Homeowners Association, section 5.8, Maintenance: Landscaping of "
                "a Lot, says:"
            ),
            (
                "First Amendment to the Declaration of Taylor Homeowners "
                "Association, section 5.8, Upkeep of a Lot, says:"
            ),
        ),
        (
            (
                "Under this Declaration, the landscaping of a lot is maintained "
                "by the owner of the home. The duty covers lawns, plants and "
                "trees on the lot itself."
            ),
            (
                "The owner of a home keeps the lawn of the lot mown and its "
                "planting free of weeds."
            ),
        ),
    )
    second = _made(
        _call(
            taylor.admin,
            violation_id,
            SECOND_NOTICE_DATE,
            SECOND_CURE_BY,
            _digest(expected, taylor.first_photograph),
        )
    )
    assert second.letter == expected
    assert second.number == 2
    # The rule line is the one that stood: only its words changed.
    assert second.rule_id == taylor.rule_id
    assert ViolationNotice.objects.get(pk=first.id).letter == FIRST_LETTER


@pytest.mark.django_db
def test_a_notice_quotes_the_rule_line_that_stands_when_it_is_made(
    taylor: Taylor,
) -> None:
    """protects=criterion 13, fourth: a letter is made from the rule line
    that stands when the notice is made and not from a sighting's, so a
    line recorded wrongly is put right for the notices that follow;
    fails_when=a notice made after the kind's rule line was recorded
    again quotes the section of the line the finding was recorded under,
    or names that line; a staff member's digest of the letter with the
    earlier section is carried out; or the earlier notice or the finding
    changed;
    no_claim=the spec's declaration with a second section, 5.9, written
    for this test, and one line recorded again.
    """
    violation_id, finding_id, first = _first_notice(taylor)
    new_line = UUID(
        executed(
            RULE,
            {
                "association_id": str(taylor.association_id),
                "kind": LAWN,
                "document_id": str(taylor.document_id),
                "section_number": OTHER_SECTION_NUMBER,
                "pickup_weekday": None,
                "in_force": True,
            },
            taylor.admin,
        )["rule_id"]
    )
    assert new_line != taylor.rule_id
    days = (
        ("\n\nFebruary 14, 2025\n\n", "\n\nMarch 14, 2025\n\n"),
        ("\n\nNotice 1 about", "\n\nNotice 2 about"),
        ("put this right by February 28, 2025.", "put this right by March 28, 2025."),
    )
    before = inspection_rows()
    stale = _changed(FIRST_LETTER, *days)
    _refused(
        _call(
            taylor.admin,
            violation_id,
            SECOND_NOTICE_DATE,
            SECOND_CURE_BY,
            _digest(stale, taylor.first_photograph),
        ),
        "draft_changed",
    )
    assert inspection_rows() == before
    expected = _changed(
        stale,
        (
            "section 5.8, Maintenance: Landscaping of a Lot, says:",
            "section 5.9, Maintenance: Trees and Shrubs, says:",
        ),
        (
            (
                "Under this Declaration, the landscaping of a lot is maintained "
                "by the owner of the home. The duty covers lawns, plants and "
                "trees on the lot itself."
            ),
            (
                "Trees and shrubs on a lot are trimmed by the owner of the home, "
                "so that they stay clear of the walk and of the street's edge."
            ),
        ),
    )
    second = _made(
        _call(
            taylor.admin,
            violation_id,
            SECOND_NOTICE_DATE,
            SECOND_CURE_BY,
            _digest(expected, taylor.first_photograph),
        )
    )
    assert second.letter == expected
    assert (second.number, second.rule_id) == (2, new_line)
    # The finding keeps the line it was recorded under, and the first
    # notice its letter and its line.
    assert InspectionFinding.objects.get(pk=finding_id).rule_id == taylor.rule_id
    kept = ViolationNotice.objects.get(pk=first.id)
    assert (kept.letter, kept.rule_id) == (FIRST_LETTER, taylor.rule_id)


# --- The refusals -----------------------------------------------------------------


@pytest.mark.django_db
def test_a_notice_is_not_dated_before_the_latest_sighting(taylor: Taylor) -> None:
    """protects=criterion 13, fifth, `before_last_seen`: no letter reports
    what came after its own date: a notice dated before the day of the
    violation's latest sighting's round is refused, and that day itself
    is not. The latest sighting is the one whose round was walked last,
    whichever finding was recorded last;
    fails_when=a notice dated the day before the latest round is carried
    out, or is refused with another code, or stores a row; the latest
    round's own day is refused; the latest sighting is taken to be the
    finding recorded last, so that the letter's sightings stand in the
    order they were recorded or its photograph is the earlier round's;
    no_claim=the spec's two rounds, with the finding of March recorded
    before the finding of February.
    """
    later = _find(taylor, taylor.second_photograph, SECOND_OBSERVATION)
    earlier = _find(taylor, taylor.first_photograph, FIRST_OBSERVATION)
    assert (later["opened"], earlier["opened"]) == (True, False)
    violation_id = UUID(later["violation_id"])
    assert UUID(earlier["violation_id"]) == violation_id
    # The letter a notice of 2025-03-12 holds: the second letter of the
    # spec with that date and as the violation's first notice.
    expected = _changed(
        SECOND_LETTER,
        ("\n\nMarch 14, 2025\n\n", "\n\nMarch 12, 2025\n\n"),
        ("\n\nNotice 2 about", "\n\nNotice 1 about"),
    )
    digest = _digest(expected, taylor.second_photograph)

    before = inspection_rows()
    for actor, held in ((taylor.admin, digest), (taylor.system, None)):
        for day in ("2025-03-11", "2025-02-12", "2025-02-14"):
            _refused(
                _call(actor, violation_id, day, SECOND_CURE_BY, held),
                "before_last_seen",
            )
    assert inspection_rows() == before

    notice = _made(
        _call(taylor.admin, violation_id, "2025-03-12", SECOND_CURE_BY, digest)
    )
    assert notice.letter == expected
    assert notice.photograph_id == taylor.second_photograph
    assert notice.notice_date == datetime.date(2025, 3, 12)


@pytest.mark.django_db
def test_a_letter_over_forty_thousand_characters_is_refused_and_not_a_failure(
    world: World,
) -> None:
    """protects=criterion 13, sixth, `letter_too_long`: a letter is 1 to
    40,000 characters, and one that would be longer is refused with its
    code, so a person is told why and the call does not end as a failure
    of the database's check;
    fails_when=a letter of 40,001 characters is carried out, ends
    `failed`, or is refused with another code, `draft_changed` among them
    for a staff member with no digest; a letter of exactly 40,000 is
    refused, or is stored cut or changed; a notice dated before the
    violation's latest and too long is refused as too long and not as
    `before_last_notice`; or a refused call stores a row;
    no_claim=one violation with 58 sightings of one round, a rule whose
    section has a body of nearly 20,000 characters, and two days to put
    it right by whose words differ by one character. The letter is
    written out below from the fixture's names, in the spec's layout.
    """
    title = "Rules of Alder Association 1"
    observations = [
        _text(f"Sighting {number:02d}: weeds stand in the front lawn", 300)
        for number in range(1, 59)
    ]
    assert {len(observation) for observation in observations} == {300}
    seen = (
        "On February 12, 2025, during an inspection of the community, this was "
        "seen at the home: " + observations[0]
    ) + "".join(
        f" It was seen again on February 12, 2025: {observation}"
        for observation in observations[1:]
    )

    def letter(cure_by: str, body: str) -> str:
        return "\n\n".join(
            (
                "Alder Management\nOn behalf of Alder Association 1",
                "May 1, 2025",
                "To the owner of 101, 101 Alder Way, Springfield 00000",
                "Notice 1 about the lawn",
                seen,
                f"{title}, section 1, Lawns, says:",
                body,
                f"Please put this right by {cure_by}.",
                (
                    "If you have put it right already, or if you believe this "
                    "notice is a mistake, contact Alder Management."
                ),
            )
        )

    # The body is as long as makes the letter exactly 40,000 characters
    # with "May 9, 2025", and so 40,001 with "May 10, 2025".
    body = _text(
        "The owner of a home keeps its lawn mown",
        40_000 - len(letter("May 9, 2025", "")),
    )
    assert 1 <= len(body) <= 20_000
    exact = letter("May 9, 2025", body)
    over = letter("May 10, 2025", body)
    assert (len(exact), len(over)) == (40_000, 40_001)

    document_id = executed(
        "record_document",
        {
            "association_id": str(world.association_id),
            "kind": "rules",
            "title": title,
            "effective_date": "2021-06-01",
            "sections": [{"number": "1", "heading": "Lawns", "body": body}],
        },
        world.admin,
    )["document_id"]
    record_rule(world, LAWN, document_id=UUID(document_id))
    february = start_round(world, FEBRUARY)
    photographs = [_photograph(world, february) for _ in observations]
    found = [
        record_finding(world, photograph_id, observation=observation)
        for photograph_id, observation in zip(photographs, observations, strict=True)
    ]
    violation_id = UUID(found[0]["violation_id"])
    assert {UUID(result["violation_id"]) for result in found} == {violation_id}
    last = photographs[-1]

    # One character too long: refused with its code, whoever calls and
    # whatever digest the call holds.
    before = inspection_rows()
    for actor, digest in (
        (world.admin, None),
        (world.admin, _digest(over, last)),
        (world.admin, NO_LETTERS),
        (system(world), None),
    ):
        _refused(
            _call(actor, violation_id, "2025-05-01", "2025-05-10", digest),
            "letter_too_long",
        )
    assert inspection_rows() == before

    # Exactly 40,000 characters: made, and stored whole.
    notice = _made(
        _call(
            world.admin, violation_id, "2025-05-01", "2025-05-09", _digest(exact, last)
        )
    )
    assert notice.letter == exact
    assert len(notice.letter) == 40_000
    assert notice.photograph_id == last
    assert len(_sightings(notice.id)) == 58

    # A notice dated before that one, whose letter would also be too
    # long: the earlier of the two refusals is given.
    before = inspection_rows()
    for actor in (world.admin, system(world)):
        _refused(
            _call(actor, violation_id, "2025-04-30", "2025-05-10"),
            "before_last_notice",
        )
    # The second notice of the same days has the same length, and is
    # made; one more character is still refused.
    _refused(
        _call(system(world), violation_id, "2025-05-01", "2025-05-10"),
        "letter_too_long",
    )
    assert inspection_rows() == before
    second = _made(_call(system(world), violation_id, "2025-05-01", "2025-05-09"))
    assert second.letter == _changed(
        exact, ("\n\nNotice 1 about", "\n\nNotice 2 about")
    )
    assert len(second.letter) == 40_000


@pytest.mark.django_db
def test_a_finding_recorded_since_the_draft_ends_draft_changed(taylor: Taylor) -> None:
    """protects=criterion 13, seventh, `draft_changed`: a person makes the
    notice they read and no other: where a finding was recorded between
    the draft and the command, the call with the draft's digest is
    refused and stores nothing, and the digest binds the photograph as
    well as the words;
    fails_when=the call with the digest of the draft read before the
    second finding is carried out, or is refused with another code, or
    stores a notice or a sighting; the digest of the right letter with
    another photograph's id, or of the letter alone, is carried out; or
    the digest of the letter as it then stands, with the photograph of
    the latest sighting, is refused;
    no_claim=the spec's two sightings; the draft's digest is worked out
    here from the letter written out, and held once to what the rule's
    own function gives before the second finding.
    """
    found = _find(taylor, taylor.first_photograph, FIRST_OBSERVATION)
    violation_id = UUID(found["violation_id"])
    # The draft a person reads for the two days of March, with one
    # sighting: the first letter with those days.
    read = _changed(
        FIRST_LETTER,
        ("\n\nFebruary 14, 2025\n\n", "\n\nMarch 14, 2025\n\n"),
        ("put this right by February 28, 2025.", "put this right by March 28, 2025."),
    )
    read_digest = _digest(read, taylor.first_photograph)
    draft = rules.notice_draft(
        Violation.objects.get(pk=violation_id),
        datetime.date(2025, 3, 14),
        datetime.date(2025, 3, 28),
    )
    assert (draft.letter, draft.letter_sha256, draft.photograph_id) == (
        read,
        read_digest,
        taylor.first_photograph,
    )

    # A finding is recorded before the person presses.
    _find(taylor, taylor.second_photograph, SECOND_OBSERVATION)
    stands = _changed(SECOND_LETTER, ("\n\nNotice 2 about", "\n\nNotice 1 about"))
    before = inspection_rows()
    for digest in (
        read_digest,
        # The letter as it now stands, bound to the earlier photograph,
        # and bound to none.
        _digest(stands, taylor.first_photograph),
        hashlib.sha256(stands.encode()).hexdigest(),
        hashlib.sha256(f"{stands}\n".encode()).hexdigest(),
        NO_LETTERS,
    ):
        _refused(
            _call(
                taylor.admin, violation_id, SECOND_NOTICE_DATE, SECOND_CURE_BY, digest
            ),
            "draft_changed",
        )
    assert inspection_rows() == before
    assert ViolationNotice.objects.count() == 0
    assert ViolationNoticeSighting.objects.count() == 0

    # The person reads the new draft and makes that.
    notice = _made(
        _call(
            taylor.admin,
            violation_id,
            SECOND_NOTICE_DATE,
            SECOND_CURE_BY,
            _digest(stands, taylor.second_photograph),
        )
    )
    assert (notice.letter, notice.number, notice.photograph_id) == (
        stands,
        1,
        taylor.second_photograph,
    )


@pytest.mark.django_db
def test_a_staff_members_call_with_no_digest_ends_draft_changed(
    taylor: Taylor,
) -> None:
    """protects=criterion 13, eighth: a staff member's notice is held to a
    draft, so a call that holds no digest is refused, while the system
    actor's, which has read no draft, is carried out;
    fails_when=a staff member's call with no digest, with the digest left
    out or given as null, is carried out or is refused with another code,
    or stores a row; or the system actor's call with none is refused, or
    stores another letter than the spec's;
    no_claim=the spec's first sighting; the company's admin is the staff
    member. What the system actor's call with a digest does is not held.
    """
    found = _find(taylor, taylor.first_photograph, FIRST_OBSERVATION)
    violation_id = UUID(found["violation_id"])
    before = inspection_rows()
    _refused(
        _call(taylor.admin, violation_id, FIRST_NOTICE_DATE, FIRST_CURE_BY),
        "draft_changed",
    )
    null = run_command(
        NOTICE,
        {
            "violation_id": str(violation_id),
            "notice_date": FIRST_NOTICE_DATE,
            "cure_by": FIRST_CURE_BY,
            "letter_sha256": None,
        },
        taylor.admin,
    )
    _refused(null, "draft_changed")
    assert inspection_rows() == before

    notice = _made(_call(taylor.system, violation_id, FIRST_NOTICE_DATE, FIRST_CURE_BY))
    assert notice.letter == FIRST_LETTER
    assert (notice.number, notice.made_by_type, notice.made_by_id) == (
        1,
        "system",
        None,
    )
    assert _sightings(notice.id) == {UUID(found["finding_id"])}


@pytest.mark.django_db
def test_a_closed_violation_and_a_kind_with_no_rule_take_no_notice(
    world: World,
) -> None:
    """protects=`closed` and `no_rule`: no letter is made for a violation
    that is over, withdrawn or put right, and none while the kind's rule
    line is not in force, since a letter quotes the rule;
    fails_when=a notice of a violation closed as withdrawn or as put
    right is carried out, or is refused with another code than `closed`;
    a notice is carried out while the kind's line was withdrawn, or is
    refused with another code than `no_rule`; a refused call stores a
    row; or a notice is still refused once the line is in force again;
    no_claim=three homes of the fixture's first association, the lawn,
    and the system actor's call beside a staff member's with no digest.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    homes = (world.company.unit_ids[0], world.fresh_unit(), world.fresh_unit())
    violations = [
        UUID(record_finding(world, _photograph(world, february, unit))["violation_id"])
        for unit in homes
    ]
    close_as_withdrawn(world, violations[0])
    close_as_cured(world, violations[1], _photograph(world, march, homes[1]))

    before = inspection_rows()
    for actor in (system(world), world.admin):
        for closed in violations[:2]:
            _refused(_call(actor, closed, "2025-03-14", "2025-03-28"), "closed")
    assert inspection_rows() == before

    record_rule(world, LAWN, in_force=False)
    before = inspection_rows()
    for actor in (system(world), world.admin):
        _refused(_call(actor, violations[2], "2025-03-14", "2025-03-28"), "no_rule")
    assert inspection_rows() == before

    record_rule(world, LAWN)
    assert _made(_call(system(world), violations[2], "2025-03-14", "2025-03-28"))
    assert ViolationNotice.objects.count() == 1


@pytest.mark.django_db
def test_a_notice_is_not_dated_before_the_notice_before_it(world: World) -> None:
    """protects=`before_last_notice`: a violation's notices follow one
    another in time: a notice dated before the violation's latest notice
    is refused, and one of the same day is not;
    fails_when=a notice dated before the latest notice is carried out, or
    is refused with another code, or stores a row; a notice of the latest
    notice's own day is refused; or the first notice's day is asked where
    a later notice has a later day;
    no_claim=one violation with notices of 2025-02-20 and 2025-03-05,
    each made by the system actor.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    violation_id = UUID(
        record_finding(world, _photograph(world, february))["violation_id"]
    )
    assert make_notice(world, violation_id, "2025-02-20", "2025-03-06")["number"] == 1
    before = inspection_rows()
    for day in ("2025-02-19", "2025-02-12"):
        for actor in (system(world), world.admin):
            _refused(
                _call(actor, violation_id, day, "2025-03-06"), "before_last_notice"
            )
    assert inspection_rows() == before
    # The day of the latest notice itself is taken, and a later day.
    assert make_notice(world, violation_id, "2025-02-20", "2025-03-06")["number"] == 2
    assert make_notice(world, violation_id, "2025-03-05", "2025-03-19")["number"] == 3
    # The latest notice's day decides, not the first's.
    before = inspection_rows()
    for day in ("2025-03-04", "2025-02-20", "2025-02-25"):
        _refused(
            _call(system(world), violation_id, day, "2025-03-19"), "before_last_notice"
        )
    assert inspection_rows() == before
    assert ViolationNotice.objects.count() == 3


@pytest.mark.django_db
def test_the_refusals_come_in_the_specs_order(world: World) -> None:
    """protects=criterion 13: where two refusals apply, a person is told
    the one the spec gives first: `closed`, `no_rule`,
    `before_last_seen`, `before_last_notice`, `letter_too_long`,
    `draft_changed`;
    fails_when=two of the first four, or one of them and `draft_changed`,
    are asked in another order, so that a call for which both apply is
    refused with the later one;
    no_claim=the pairs written out here. `letter_too_long` before
    `draft_changed` and after `before_last_notice` is held by the test of
    the long letter above, which has the letter that is too long.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    violation_id = UUID(
        record_finding(world, _photograph(world, february))["violation_id"]
    )
    make_notice(world, violation_id, "2025-02-20", "2025-03-06")
    staff = world.admin
    before = inspection_rows()

    # A staff member's call with no digest would end `draft_changed`, were
    # nothing before it met. Dated before the last sighting and before the
    # last notice: the first of the two.
    _refused(_call(staff, violation_id, "2025-02-11", "2025-03-06"), "before_last_seen")
    # Dated after the last sighting and before the last notice.
    _refused(
        _call(staff, violation_id, "2025-02-19", "2025-03-06"), "before_last_notice"
    )
    # Dated on the last notice's day: nothing but the draft is left.
    _refused(_call(staff, violation_id, "2025-02-20", "2025-03-06"), "draft_changed")
    assert inspection_rows() == before

    # With the rule withdrawn, `no_rule` comes before each of the three.
    record_rule(world, LAWN, in_force=False)
    before = inspection_rows()
    for day in ("2025-02-11", "2025-02-19", "2025-02-20"):
        _refused(_call(staff, violation_id, day, "2025-03-06"), "no_rule")
        _refused(_call(system(world), violation_id, day, "2025-03-06"), "no_rule")
    assert inspection_rows() == before

    # Once it is closed, `closed` comes before each of the four.
    close_as_withdrawn(world, violation_id)
    before = inspection_rows()
    for day in ("2025-02-11", "2025-02-19", "2025-02-20"):
        _refused(_call(staff, violation_id, day, "2025-03-06"), "closed")
        _refused(_call(system(world), violation_id, day, "2025-03-06"), "closed")
    assert inspection_rows() == before
    assert ViolationNotice.objects.count() == 1


# --- The payload, the number and the sightings ------------------------------------


@pytest.mark.django_db
def test_the_day_to_put_it_right_is_not_before_the_notices_day(world: World) -> None:
    """protects=a letter does not ask for something to be put right by a
    day before the letter's own: a payload whose `cure_by` is before its
    `notice_date` is not valid, and one whose two days are the same is;
    fails_when=a notice with a day to put it right by before its own day
    is carried out or is refused by a rule and not as not valid; one with
    both days the same is refused; a day that is no day written as
    YYYY-MM-DD is taken; a day far in the future is refused, as when a
    day is held against a clock; or a call that is not valid stores a
    row;
    no_claim=the payload's own rule; the table's check is another part's.
    What a digest that is not written as a SHA-256 ends with is not held.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    violation_id = UUID(
        record_finding(world, _photograph(world, february))["violation_id"]
    )
    before = inspection_rows()
    for notice_date, cure_by in (
        ("2025-02-14", "2025-02-13"),
        ("2025-02-14", "2025-01-31"),
        ("2025-02-14", "2024-02-28"),
        ("14 February 2025", "2025-02-28"),
        ("2025-02-14", "2025-02-30"),
    ):
        for actor in (system(world), world.admin):
            outcome = _call(actor, violation_id, notice_date, cure_by)
            assert (outcome.outcome, outcome.error_code) == (
                "rejected_invalid",
                "validation_error",
            ), (notice_date, cure_by)
    assert inspection_rows() == before

    same_day = _made(_call(system(world), violation_id, "2025-02-14", "2025-02-14"))
    assert (same_day.notice_date, same_day.cure_by) == (
        datetime.date(2025, 2, 14),
        datetime.date(2025, 2, 14),
    )
    far = _made(_call(system(world), violation_id, "9999-12-30", "9999-12-31"))
    assert far.letter.split("\n\n")[1] == "December 30, 9999"
    assert far.letter.split("\n\n")[7] == "Please put this right by December 31, 9999."


@pytest.mark.django_db
def test_the_number_and_the_sightings_of_each_notice(world: World) -> None:
    """protects=a notice's number is one more than the notices its
    violation has, and which sightings a notice reports is stored, one
    row for each finding the violation held when the notice was made, so
    that it is read from no order of ids;
    fails_when=a violation's notices are not numbered 1, 2, 3; another
    violation's notices, of the same home or of another, are counted
    with them; a notice has a row too few or too many, or a row for a
    finding of another violation; a notice names another photograph than
    that of the latest sighting; or an earlier notice's rows change when
    a finding is recorded later;
    no_claim=two homes, the lawn and vehicles, and notices made by the
    system actor.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    rounds = [start_round(world, day) for day in (FEBRUARY, MARCH, APRIL)]
    photographs = [_photograph(world, round_id) for round_id in rounds]
    neighbour = world.fresh_unit()

    first = record_finding(world, photographs[0])
    violation_id = UUID(first["violation_id"])
    one = make_notice(world, violation_id, "2025-02-14", "2025-02-28")
    assert one["number"] == 1
    assert _sightings(UUID(one["notice_id"])) == {UUID(first["finding_id"])}

    # Another kind on the same home, and the same kind next door: each a
    # violation of its own, whose notices are numbered from 1.
    vehicle = record_finding(world, photographs[0], VEHICLES)
    theirs = record_finding(world, _photograph(world, rounds[0], neighbour))
    for other in (vehicle, theirs):
        made = make_notice(world, other["violation_id"], "2025-02-14", "2025-02-28")
        assert made["number"] == 1
        assert _sightings(UUID(made["notice_id"])) == {UUID(other["finding_id"])}

    later = [record_finding(world, photograph_id) for photograph_id in photographs[1:]]
    assert [result["opened"] for result in later] == [False, False]
    held = {UUID(result["finding_id"]) for result in (first, *later)}
    two = make_notice(world, violation_id, "2025-04-11", "2025-04-25")
    three = make_notice(world, violation_id, "2025-04-11", "2025-04-25")
    assert (two["number"], three["number"]) == (2, 3)
    for made in (two, three):
        assert _sightings(UUID(made["notice_id"])) == held
        notice = ViolationNotice.objects.get(pk=made["notice_id"])
        assert notice.photograph_id == photographs[2]
    # The first notice reports what the violation held when it was made.
    assert _sightings(UUID(one["notice_id"])) == {UUID(first["finding_id"])}
    first_notice = ViolationNotice.objects.get(pk=one["notice_id"])
    assert first_notice.photograph_id == photographs[0]
    assert ViolationNoticeSighting.objects.count() == 1 + 1 + 1 + 3 + 3
    assert [
        notice.number
        for notice in ViolationNotice.objects.filter(
            violation_id=violation_id
        ).order_by("id")
    ] == [1, 2, 3]

    # A new violation of the kind, after the first was withdrawn, starts
    # at 1 again.
    close_as_withdrawn(world, violation_id)
    anew = record_finding(world, photographs[2], observation="Weeds stand high.")
    assert anew["opened"] is True
    fresh = make_notice(world, anew["violation_id"], "2025-04-11", "2025-04-25")
    assert fresh["number"] == 1
    assert _sightings(UUID(fresh["notice_id"])) == {UUID(anew["finding_id"])}
