"""What a look gives, what is proposed and when a look is made: the plain
functions of agents/follow.py (docs/specs/s3-a-violation-followed.md,
criteria 1, 3, 4 and 6, and the refusals of criterion 5), on violations
these tests build.

Every test here is rolled back. The association is the first piece's
fixture for the letter, Taylor Homeowners Association, with what
agents/tests/follow_rows.py adds to it through the product's own
commands. A day is one a test hands in: no test sets a clock, and every
day of the fixture is in 2025.

Which rows of the look's table hold of a violation is asked here of the
tables themselves, row by row, by `holding`, and not of the module under
test: a violation is built to the rows a test names, `holding` says that
exactly those hold of it, and the look must give the first of them.
Beside every such violation the association holds one of another home of
which seven rows hold at once, so that a look that read another
violation's rows would be seen.

This file imports nothing of `temporalio` and starts no server: the
workflow and its activities are held by test_follow_temporal.py. The two
calls at one moment of criterion 5 commit, and stand in
test_follow_commit.py; criterion 2, on the loaded world, stands in
test_follow_world.py.
"""

import ast
import datetime
import hashlib
import itertools
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.bootstrap import create_company
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Agent, CommandResult, Proposal
from actions.tests.world import table_counts
from agents import follow
from agents.follow import (
    ENDS,
    LONGEST_WAIT,
    LOOK_CODES,
    PROPOSING_CODES,
    Look,
    NoticeCarriedOut,
    Proposing,
    look,
    may_propose,
    notice_key,
    propose_notice,
    seconds_to_wait,
    to_follow,
)
from agents.inspection import AGENT_NAME
from agents.tests import follow_rows
from agents.tests.follow_rows import (
    THIRD_ROUND,
    Place,
    key_of,
    notices_proposed,
    place_in,
    place_of,
    seen_again,
)
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, executed, run_command, staff_actor
from inspections import rules
from inspections.commands.make_violation_notice import MakeViolationNotice
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographWithdrawal,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from inspections.status import NOTICED, VIOLATION_STATUSES
from inspections.tests.reading import read
from inspections.tests.support import CLOSE, NOTICE, RULE, WITHDRAW
from inspections.tests.taylor import (
    FIRST_CURE_BY,
    FIRST_NOTICE_DATE,
    FIRST_ROUND,
    SECOND_LETTER,
    SECOND_OBSERVATION,
    SECOND_ROUND,
    Taylor,
    build_taylor,
)
from tenancy.context import set_company

# --- The look's table, written out ----------------------------------------------------

NOT_FOUND = "not_found"
CLOSED = "closed"
NO_NOTICE = "no_notice"
BEFORE_DAY = "before_day"
CLOSING_WAITS = "closing_waits"
NOTICE_WAITS = "notice_waits"
LATER_ROUND = "later_round"
NOT_SEEN_SINCE = "not_seen_since"
PROPOSED_BEFORE = "proposed_before"
SEEN_AGAIN = "seen_again"
# The ten rows of "The look", in the table's own order: the first that
# holds is given.
TABLE = (
    NOT_FOUND,
    CLOSED,
    NO_NOTICE,
    BEFORE_DAY,
    CLOSING_WAITS,
    NOTICE_WAITS,
    LATER_ROUND,
    NOT_SEEN_SINCE,
    PROPOSED_BEFORE,
    SEEN_AGAIN,
)
# The eight rows that say something of a violation the company holds.
OF_A_VIOLATION = TABLE[1:-1]

# Every two rows that can both hold of one violation, the earlier first:
# twenty-six of the forty-five pairs of ten rows.
BOTH = [
    (CLOSED, NO_NOTICE),
    (CLOSED, BEFORE_DAY),
    (CLOSED, CLOSING_WAITS),
    (CLOSED, NOTICE_WAITS),
    (CLOSED, LATER_ROUND),
    (CLOSED, NOT_SEEN_SINCE),
    (CLOSED, PROPOSED_BEFORE),
    (NO_NOTICE, CLOSING_WAITS),
    (NO_NOTICE, NOTICE_WAITS),
    (NO_NOTICE, LATER_ROUND),
    (NO_NOTICE, PROPOSED_BEFORE),
    (BEFORE_DAY, CLOSING_WAITS),
    (BEFORE_DAY, NOTICE_WAITS),
    (BEFORE_DAY, LATER_ROUND),
    (BEFORE_DAY, NOT_SEEN_SINCE),
    (BEFORE_DAY, PROPOSED_BEFORE),
    (CLOSING_WAITS, NOTICE_WAITS),
    (CLOSING_WAITS, LATER_ROUND),
    (CLOSING_WAITS, NOT_SEEN_SINCE),
    (CLOSING_WAITS, PROPOSED_BEFORE),
    (NOTICE_WAITS, LATER_ROUND),
    (NOTICE_WAITS, NOT_SEEN_SINCE),
    (NOTICE_WAITS, PROPOSED_BEFORE),
    (LATER_ROUND, NOT_SEEN_SINCE),
    (LATER_ROUND, PROPOSED_BEFORE),
    (NOT_SEEN_SINCE, PROPOSED_BEFORE),
]
# The nineteen that cannot, and why.
NEVER_BOTH = [
    # `not_found` says that the company holds no violation of what was
    # handed: there is then no violation for another row to say anything
    # of. Nine pairs.
    *[(NOT_FOUND, other) for other in TABLE[1:]],
    # `before_day` and `not_seen_since` each hold a day against the day to
    # put right by of the latest notice, which a violation with no notice
    # does not have. Two pairs.
    (NO_NOTICE, BEFORE_DAY),
    (NO_NOTICE, NOT_SEEN_SINCE),
    # `seen_again` is that none of the rows above it holds. Eight pairs
    # more, the one with `not_found` being counted above.
    *[(other, SEEN_AGAIN) for other in OF_A_VIOLATION],
]

# The first notice's day to put it right by, the last day on which a look
# says `before_day`, and a day after it, two days after the round of March.
ON_THE_DAY = datetime.date(2025, 2, 28)
DAY = datetime.date(2025, 3, 14)
A_DAY = datetime.timedelta(days=1)
# A round walked after the third.
FOURTH_ROUND = "2025-05-14"
# What a new proposal of a notice writes: its row, the stored result of
# its call and that call's audit entry.
ONE_PROPOSAL = {"proposal": 1, "command_result": 1, "audit_entry": 1}


def more(before: dict[str, int], **tables: int) -> dict[str, int]:
    """The counts `before`, with so many rows more in the tables named."""
    return {
        **before,
        **{table: before[table] + rows for table, rows in tables.items()},
    }


# --- Which rows hold, asked of the tables ---------------------------------------------


def holding(violation_id: UUID, today: datetime.date) -> set[str]:
    """The rows of the look's table that hold of a violation the company
    holds, on a day: each row's own sentence asked of the tables by
    itself, whatever the rows before it say. The company must be set."""
    violation = Violation.objects.get(pk=violation_id)
    notices = list(
        ViolationNotice.objects.filter(violation_id=violation_id).order_by("number")
    )
    findings = list(
        InspectionFinding.objects.filter(violation_id=violation_id).select_related(
            "photograph__round"
        )
    )
    # The day of the round of the last sighting, and the finding that was
    # recorded last.
    last_seen = max(finding.photograph.round.walked_on for finding in findings)
    recorded_last = max(finding.id for finding in findings)
    held: set[str] = set()
    if ViolationClosing.objects.filter(violation_id=violation_id).exists():
        held.add(CLOSED)
    if not notices:
        held.add(NO_NOTICE)
    elif today <= notices[-1].cure_by:
        held.add(BEFORE_DAY)
    for code, command in ((CLOSING_WAITS, CLOSE), (NOTICE_WAITS, NOTICE)):
        if Proposal.objects.filter(
            command_name=command,
            status="pending",
            payload__violation_id=str(violation_id),
        ).exists():
            held.add(code)
    withdrawn = InspectionPhotographWithdrawal.objects.values("photograph_id")
    if (
        InspectionPhotograph.objects.filter(
            unit_id=violation.unit_id, round__walked_on__gt=last_seen
        )
        .exclude(pk__in=withdrawn)
        .exists()
    ):
        held.add(LATER_ROUND)
    if notices and last_seen <= notices[-1].cure_by:
        held.add(NOT_SEEN_SINCE)
    if CommandResult.objects.filter(
        idempotency_key=key_of(violation_id, recorded_last)
    ).exists():
        held.add(PROPOSED_BEFORE)
    return held


@dataclass(frozen=True)
class Built:
    """A violation built to some rows of the table, and the day on which
    exactly those rows hold of it."""

    violation_id: UUID
    today: datetime.date


def built_to(place: Place, *rows: str) -> Built:
    """A violation of a new home of which exactly the rows named hold on
    the day given back, and none where no row is named. Each of the eight
    rows has one thing here that makes it hold:

    `closed`, a closing as recorded by mistake; `no_notice`, no notice
    where every other violation has notice 1 of 2025-02-14, to put right
    by 2025-02-28; `before_day`, the day 2025-02-28 where every other is
    looked at on 2025-03-14; `closing_waits` and `notice_waits`, a
    proposal of another agent that names the violation; `later_round`, a
    photograph of the home in the round of 2025-04-09; `not_seen_since`,
    no second sighting, where every other violation that has a notice
    was recorded again in the round of 2025-03-12; and `proposed_before`,
    a call of a person's, of another command, stored under the key of a
    proposed notice."""
    held = set(rows)
    assert held <= set(OF_A_VIOLATION), rows
    assert not (NO_NOTICE in held and held & {BEFORE_DAY, NOT_SEEN_SINCE}), rows
    home = place.home()
    last = place.finding(place.photograph(FIRST_ROUND, home))
    violation_id = last.violation_id
    if NO_NOTICE not in held:
        place.notice(violation_id, FIRST_NOTICE_DATE, FIRST_CURE_BY)
        if NOT_SEEN_SINCE not in held:
            last = place.finding(
                place.photograph(SECOND_ROUND, home), SECOND_OBSERVATION
            )
    if LATER_ROUND in held:
        place.photograph(THIRD_ROUND, home)
    if CLOSING_WAITS in held:
        place.proposed(
            CLOSE,
            {
                "violation_id": str(violation_id),
                "reason": "withdrawn",
                "note": "Recorded by mistake.",
            },
        )
    if NOTICE_WAITS in held:
        place.proposed(
            NOTICE,
            {
                "violation_id": str(violation_id),
                "notice_date": "2025-04-10",
                "cure_by": "2025-04-24",
            },
        )
    if PROPOSED_BEFORE in held:
        stored = run_command(
            "create_person",
            {"full_name": "A Made-up Person"},
            place.admin,
            key_of(violation_id, last.finding_id),
        )
        assert stored.outcome == "executed", stored
    if CLOSED in held:
        place.close_withdrawn(violation_id)
    return Built(violation_id, ON_THE_DAY if BEFORE_DAY in held else DAY)


def given(*rows: str) -> Look:
    """What a look gives a violation that `built_to` built to some rows:
    the first of them in the table's order, with the day to put right by
    for `before_day` alone, and `seen_again` where none is named."""
    first = min(rows, key=TABLE.index, default=SEEN_AGAIN)
    return Look(first, ON_THE_DAY) if first == BEFORE_DAY else Look(first)


@pytest.fixture
def taylor() -> Taylor:
    """The spec's fixture for the letter, with the company left set."""
    return build_taylor()


@pytest.fixture
def place(taylor: Taylor) -> Place:
    """The fixture's association, which holds beside what a test builds a
    violation of another home of which every row holds that can hold with
    a notice: it is closed, its day has not passed on 2025-02-28, a
    closing and a notice wait for it, a later round holds its home, it
    was not seen since, and a call is stored under its key."""
    found = place_of(taylor)
    built_to(
        found,
        CLOSED,
        BEFORE_DAY,
        CLOSING_WAITS,
        NOTICE_WAITS,
        LATER_ROUND,
        NOT_SEEN_SINCE,
        PROPOSED_BEFORE,
    )
    return found


def another_company() -> Place:
    """A second company with an association of its own, as a place. That
    company is left set."""
    company_id, admin_id = create_company(
        "Made-up Second Management", "admin@second.example.com", PASSWORD
    )
    admin = staff_actor(admin_id)
    association_id = executed(
        "create_association",
        {"name": "Made-up Second Association", "kind": "hoa", "state": "FL"},
        admin,
    )["association_id"]
    return place_in(company_id, admin, UUID(association_id))


def not_ids(violation_id: UUID) -> list[object]:
    """What a course could be handed that is no text of an id, though
    most of it names the violation in another way: only the text the
    database writes an id as is one."""
    text = str(violation_id)
    # An id of this database holds a letter among its digits.
    assert text.upper() != text
    return [
        violation_id,
        text.upper(),
        violation_id.hex,
        f"{{{text}}}",
        f"urn:uuid:{text}",
        f" {text}",
        f"{text}\n",
        text.encode(),
        [text],
        (text,),
        violation_id.int,
        None,
        0,
        7,
        True,
        "",
        "not an id",
    ]


# --- Criterion 1: the look ------------------------------------------------------------


def test_the_codes_are_the_tables_and_the_pairs_are_all_of_them() -> None:
    """protects=the ten codes of a look stand in the order in which the
    first that holds is given, the first three end a course, and a
    proposing can end with every code of a look but `seen_again` and with
    its own four; and the tests below hold every two rows that can both
    hold;
    fails_when=`LOOK_CODES` is not the spec's table in its order, `ENDS`
    is not its first three, `PROPOSING_CODES` holds another code or
    leaves one out, the longest wait is not seven days, or the pairs
    written out here and the pairs said never to hold together are not
    the forty-five pairs of ten rows, each once;
    no_claim=the tuples alone: the tests below hold what the functions
    give. That a pair said never to hold cannot is argued in the comments
    above, and is not shown by a test.
    """
    assert LOOK_CODES == TABLE
    assert ENDS == (NOT_FOUND, CLOSED, NO_NOTICE)
    assert PROPOSING_CODES == (
        *TABLE[:-1],
        "level_off",
        "no_agent",
        "stopped",
        "proposed",
    )
    assert LONGEST_WAIT == 604_800 == 7 * 24 * 60 * 60
    every = list(itertools.combinations(TABLE, 2))
    assert len(every) == 45
    assert (len(BOTH), len(NEVER_BOTH)) == (26, 19)
    assert sorted(BOTH + NEVER_BOTH) == sorted(every)


@pytest.mark.django_db
@pytest.mark.parametrize("code", TABLE[1:])
def test_a_look_gives_each_code_for_a_violation_built_to_it(
    place: Place, code: str
) -> None:
    """protects=criterion 1, a row at a time: a look at a violation of
    which one row of the table holds, and no other, gives that row's code,
    with the day to put right by for `before_day` alone; one of which no
    row holds is `seen_again`; and a look writes nothing;
    fails_when=the look gives another code than the one row that holds,
    gives `before_day` with another day than the latest notice's or
    another code with a day, reads a row of another violation of the
    association, of which seven rows hold, or leaves a row more or fewer
    in any table of the company;
    no_claim=one violation for each of the nine rows after `not_found`,
    which has the test below; each row is made to hold in the one way
    `built_to` names; the tables are counted, and a row that was changed
    in its place would not be seen.
    """
    rows = () if code == SEEN_AGAIN else (code,)
    built = built_to(place, *rows)
    assert holding(built.violation_id, built.today) == set(rows)
    before = table_counts()
    looked = look(place.company_id, str(built.violation_id), built.today)
    assert looked == given(*rows)
    assert looked.code == code
    assert (looked.cure_by is None) == (code != BEFORE_DAY)
    assert table_counts() == before


@pytest.mark.django_db
def test_what_is_no_text_of_an_id_and_an_id_of_another_company_is_not_found(
    place: Place,
) -> None:
    """protects=criterion 1, the first row: a look says `not_found` of
    whatever a course was handed that is no text of an id, and of an id
    the company holds no violation of, whatever stands in the tables, so
    that such a course ends; and it reads nothing of another company;
    fails_when=a look gives another code for an id object, a text in
    capitals, without hyphens, in braces or with white space, bytes, a
    list, a number, nothing, an empty text or a text that is no id, each
    of a violation that is closed and of one that was seen again; for an
    id nobody holds; or for the id of another company's violation that
    was seen again; or a look raises, or writes a row;
    no_claim=the values written out in `not_ids`, and one other company.
    """
    company_id = place.company_id
    closed = built_to(place, CLOSED).violation_id
    seen = built_to(place).violation_id
    # The two are what they are said to be, by the text of their ids.
    assert look(company_id, str(closed), DAY) == Look(CLOSED)
    assert look(company_id, str(seen), DAY) == Look(SEEN_AGAIN)
    before = table_counts()
    for violation_id in (closed, seen):
        for handed in not_ids(violation_id):
            assert look(company_id, handed, DAY) == Look(NOT_FOUND), repr(handed)
    assert look(company_id, str(uuid4()), DAY) == Look(NOT_FOUND)
    assert table_counts() == before

    # Another company's violation, which was seen again there.
    other = another_company()
    theirs = seen_again(other).violation_id
    theirs_before = table_counts()
    assert look(other.company_id, str(theirs), DAY) == Look(SEEN_AGAIN)
    assert look(company_id, str(theirs), DAY) == Look(NOT_FOUND)
    assert look(other.company_id, str(seen), DAY) == Look(NOT_FOUND)
    # Each look set its own company: the counts are each company's own.
    assert table_counts() == theirs_before
    set_company(company_id)
    assert table_counts() == before


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("earlier", "later"), BOTH, ids=[f"{earlier}+{later}" for earlier, later in BOTH]
)
def test_a_look_gives_the_earlier_where_two_rows_hold(
    place: Place, earlier: str, later: str
) -> None:
    """protects=criterion 1, the order: where two rows of the table hold
    of one violation, a look gives the one that stands earlier, so that a
    closed violation ends its course whatever waits for it, a closing
    that waits is decided before a notice is thought of, and a later
    round's photograph comes before a second notice;
    fails_when=for a violation of which exactly these two rows hold, the
    look gives the later of the two, or any other code, or writes a row;
    no_claim=the twenty-six pairs written out in `BOTH`, each for one
    violation built in the one way `built_to` names; three rows and more
    at once are held only by the violation the fixture adds, which no
    test looks at.
    """
    assert TABLE.index(earlier) < TABLE.index(later)
    built = built_to(place, earlier, later)
    assert holding(built.violation_id, built.today) == {earlier, later}
    before = table_counts()
    looked = look(place.company_id, str(built.violation_id), built.today)
    assert looked == given(earlier, later)
    assert looked.code == earlier
    assert table_counts() == before


@pytest.mark.django_db
def test_the_two_rows_of_a_day_hold_on_the_day_itself(place: Place) -> None:
    """protects=criterion 1, the two rows that hold a day against the
    latest notice's day to put it right: the owner has that whole day, so
    a look on it still says `before_day`, and a sighting on a round
    walked on it is not one after it; and the latest notice is the one
    with the greatest number;
    fails_when=a look on the day to put right by gives anything but
    `before_day` with that day, or `before_day` on the day after it; a
    violation whose last sighting's round was walked on that day is
    `seen_again`, or one whose round was walked the day after is not; or
    the day is taken from the first notice, or from the notice with the
    latest day, where the second notice names an earlier day than the
    first;
    no_claim=days of 2025 handed in; no clock is read by a look, which
    the last test of this file holds on the module's syntax.
    """
    company_id = place.company_id
    seen = str(built_to(place).violation_id)
    for today, expected in (
        (datetime.date(2025, 2, 27), Look(BEFORE_DAY, ON_THE_DAY)),
        (ON_THE_DAY, Look(BEFORE_DAY, ON_THE_DAY)),
        (ON_THE_DAY + A_DAY, Look(SEEN_AGAIN)),
    ):
        assert look(company_id, seen, today) == expected, today

    # The second notice names an earlier day than the first: 2025-03-20
    # after 2025-03-31. It is the latest, by its number.
    home = place.home()
    two = place.finding(place.photograph(FIRST_ROUND, home)).violation_id
    place.notice(two, FIRST_NOTICE_DATE, "2025-03-31")
    place.notice(two, "2025-03-14", "2025-03-20")
    second_day = datetime.date(2025, 3, 20)
    assert look(company_id, str(two), second_day) == Look(BEFORE_DAY, second_day)
    assert look(company_id, str(two), second_day + A_DAY) == Look(NOT_SEEN_SINCE)
    assert look(company_id, str(two), datetime.date(2025, 3, 31)) == Look(
        NOT_SEEN_SINCE
    )

    # A second sighting on a round walked on the day to put right by,
    # 2025-03-12, and one on a round walked the day after that day.
    for cure_by, expected in (
        (SECOND_ROUND, Look(NOT_SEEN_SINCE)),
        ("2025-03-11", Look(SEEN_AGAIN)),
    ):
        home = place.home()
        first = place.finding(place.photograph(FIRST_ROUND, home))
        place.notice(first.violation_id, FIRST_NOTICE_DATE, cure_by)
        place.finding(place.photograph(SECOND_ROUND, home), SECOND_OBSERVATION)
        assert look(company_id, str(first.violation_id), DAY) == expected, cure_by


@pytest.mark.django_db
def test_a_later_round_is_one_that_holds_the_home_after_its_last_sighting(
    place: Place,
) -> None:
    """protects=criterion 1, the row `later_round`: what a later round
    shows comes first, a closing or a finding, and only a round walked
    after the violation's last sighting that holds a photograph of the
    home is one;
    fails_when=a violation that was seen again is `later_round` for one
    more photograph of its home in the round of its last sighting or in
    an earlier one, for a photograph of another home in a later round, or
    for a later photograph of its home that was withdrawn; or is not
    `later_round` while a later round holds a photograph of its home;
    no_claim=one violation, and rounds of 2025; which photographs a later
    round gives is `latest_later_round` of the inspections' rules, whose
    own tests hold it.
    """
    company_id = place.company_id
    seen = seen_again(place)
    handed = str(seen.violation_id)
    assert look(company_id, handed, DAY) == Look(SEEN_AGAIN)
    place.photograph(FIRST_ROUND, seen.unit_id)
    place.photograph(SECOND_ROUND, seen.unit_id)
    place.photograph(THIRD_ROUND, place.home())
    assert look(company_id, handed, DAY) == Look(SEEN_AGAIN)
    later = place.photograph(THIRD_ROUND, seen.unit_id)
    assert look(company_id, handed, DAY) == Look(LATER_ROUND)
    executed(
        WITHDRAW, {"photograph_id": str(later), "why": "By mistake."}, place.system
    )
    assert look(company_id, handed, DAY) == Look(SEEN_AGAIN)


# --- Criterion 3: the proposing -------------------------------------------------------


@pytest.mark.django_db
def test_the_next_notice_is_proposed_once_and_a_manager_makes_its_letter(
    taylor: Taylor, place: Place
) -> None:
    """protects=criterion 3: where a condition was recorded again after
    the notice's day to put it right, the next notice is proposed once, as
    the Inspection agent, for a person to read and decide, and the
    manager who approves it makes exactly the letter that was proposed;
    fails_when=`propose_notice` for a violation that was seen again gives
    another code than `proposed` or another line; leaves another number
    of pending proposals of `make_violation_notice` than one, by another
    agent, or with a payload that is not the violation, the day handed
    in, the day fourteen days after it, as many as the first notice gave,
    and the digest of the letter with its photograph; writes another
    number of audit entries than one, or a notice; stores the call under
    another key than the one that names the violation and its last
    finding; a second call on that day, or one on the next, proposes
    something, writes a row or gives another code than `notice_waits`; or
    a manager's approval is refused, or makes another notice than number
    2 with the two days and the fixture's second letter, character by
    character;
    no_claim=the fixture's one home, with fourteen days to put it right;
    the letter is the fixture's, written out in inspections/tests/
    taylor.py, and its digest is worked out here from that text.
    """
    company_id = place.company_id
    seen = seen_again(
        place, taylor.unit_id, (taylor.first_photograph, taylor.second_photograph)
    )
    handed = str(seen.violation_id)
    agent = place.agent()
    manager = place.manager()
    # As many days after the day handed in as the first notice gave.
    cure_by = datetime.date(2025, 3, 28)
    assert cure_by - DAY == ON_THE_DAY - datetime.date(2025, 2, 14)
    assert cure_by - DAY == datetime.timedelta(days=14)
    # The digest of the fixture's second letter and its photograph, as a
    # draft binds the two.
    digest = hashlib.sha256(
        f"{SECOND_LETTER}\n{taylor.second_photograph}\n".encode()
    ).hexdigest()
    key = key_of(seen.violation_id, seen.second_finding)

    assert look(company_id, handed, DAY) == Look(SEEN_AGAIN)
    before = table_counts()
    proposing = propose_notice(company_id, handed, DAY)

    (proposal,) = notices_proposed(seen.violation_id)
    assert proposing == Proposing(
        "proposed",
        "notice 2 proposed for 2025-03-14, to put right by 2025-03-28, "
        f"proposal {proposal.id}",
    )
    assert (
        proposal.command_name,
        proposal.status,
        proposal.reason,
        proposal.proposed_by_agent_id,
        proposal.association_id,
    ) == (NOTICE, "pending", "suggest", agent.id, place.association_id)
    assert proposal.payload == {
        "violation_id": handed,
        "notice_date": "2025-03-14",
        "cure_by": "2025-03-28",
        "letter_sha256": digest,
    }
    # It is the digest of the draft for those two days.
    draft = rules.notice_draft(
        Violation.objects.get(pk=seen.violation_id), DAY, cure_by
    )
    assert (draft.letter, draft.letter_sha256) == (SECOND_LETTER, digest)
    # One proposal, the stored result of its call and one audit entry.
    assert table_counts() == more(before, **ONE_PROPOSAL)
    (entry,) = AuditEntry.objects.filter(proposal_id=proposal.id)
    assert (
        entry.actor_type,
        entry.actor_id,
        entry.command_name,
        entry.outcome,
        entry.idempotency_key,
        entry.payload,
    ) == ("agent", agent.id, NOTICE, "proposed", key, proposal.payload)
    stored = CommandResult.objects.get(idempotency_key=key)
    assert (stored.command_name, stored.outcome, stored.result) == (
        NOTICE,
        "proposed",
        {"proposal_id": str(proposal.id)},
    )
    # Nothing was carried out.
    assert ViolationNotice.objects.filter(violation_id=seen.violation_id).count() == 1

    # A second call on that day, and one on the next: the notice waits.
    before = table_counts()
    for today in (DAY, DAY + A_DAY):
        assert look(company_id, handed, today) == Look(NOTICE_WAITS)
        assert propose_notice(company_id, handed, today) == Proposing(NOTICE_WAITS)
    assert table_counts() == before
    assert [one.id for one in notices_proposed(seen.violation_id)] == [proposal.id]

    # A manager approves it: notice 2, with the letter of that draft.
    approved = executed("approve_proposal", {"proposal_id": str(proposal.id)}, manager)
    assert approved["result"]["number"] == 2
    notice = ViolationNotice.objects.get(pk=approved["result"]["notice_id"])
    assert (notice.number, notice.notice_date, notice.cure_by) == (2, DAY, cure_by)
    assert notice.letter == SECOND_LETTER
    assert notice.photograph_id == taylor.second_photograph
    assert (notice.made_by_type, notice.made_by_id) == ("staff", manager.id)
    # The violation is then followed to that notice's day, and after it
    # was not seen since.
    assert look(company_id, handed, DAY + A_DAY) == Look(BEFORE_DAY, cure_by)
    assert look(company_id, handed, cure_by + A_DAY) == Look(NOT_SEEN_SINCE)
    before = table_counts()
    assert propose_notice(company_id, handed, cure_by + A_DAY) == Proposing(
        NOT_SEEN_SINCE
    )
    assert table_counts() == before


@pytest.mark.django_db
def test_the_next_notice_gives_as_many_days_as_the_latest_notice_gave(
    place: Place,
) -> None:
    """protects="The proposing": the day to put the next notice right by
    is its own day plus the days between the latest notice's two days, so
    an owner is given the time the letter before gave;
    fails_when=a third notice is proposed with the fourteen days of the
    first where the second gave twenty-one, with another number than 3 in
    its line, or with a day to put right by that is not twenty-one days
    after the day handed in; or a notice that gave no day at all, to put
    right on its own day, is followed by one that gives any;
    no_claim=two violations; a notice here is made as the system actor,
    which is held to no draft.
    """
    company_id = place.company_id
    place.agent()
    seen = seen_again(place)
    # Notice 2, of 2025-03-14, gives twenty-one days, to 2025-04-04; the
    # condition is recorded again in the round of 2025-04-09.
    place.notice(seen.violation_id, "2025-03-14", "2025-04-04")
    place.finding(place.photograph(THIRD_ROUND, seen.unit_id))
    today = datetime.date(2025, 4, 10)
    assert look(company_id, str(seen.violation_id), today) == Look(SEEN_AGAIN)
    proposing = propose_notice(company_id, str(seen.violation_id), today)
    (proposal,) = notices_proposed(seen.violation_id)
    assert proposing == Proposing(
        "proposed",
        "notice 3 proposed for 2025-04-10, to put right by 2025-05-01, "
        f"proposal {proposal.id}",
    )
    assert (proposal.payload["notice_date"], proposal.payload["cure_by"]) == (
        "2025-04-10",
        "2025-05-01",
    )

    # A notice to put it right on its own day.
    home = place.home()
    first = place.finding(place.photograph(FIRST_ROUND, home))
    place.notice(first.violation_id, FIRST_NOTICE_DATE, FIRST_NOTICE_DATE)
    place.finding(place.photograph(SECOND_ROUND, home), SECOND_OBSERVATION)
    assert propose_notice(company_id, str(first.violation_id), DAY).code == "proposed"
    (same_day,) = notices_proposed(first.violation_id)
    assert (same_day.payload["notice_date"], same_day.payload["cure_by"]) == (
        "2025-03-14",
        "2025-03-14",
    )


@pytest.mark.django_db
def test_the_key_names_the_violation_and_the_finding_recorded_last(
    place: Place,
) -> None:
    """protects="The proposing": the key of a proposed notice names the
    violation and the finding with the greatest id among its findings,
    the last to be recorded, and the look and the proposing ask one
    function for it, so that what was proposed is found again;
    fails_when=`notice_key` gives another text than
    `inspection-agent:notice:<violation id>:<finding id>`; names the
    finding of the last sighting, or the first finding, where a finding
    of an earlier round was recorded after them; the proposal's call is
    stored under another key; or a look after a rejection does not find
    it;
    no_claim=one violation with three findings, the one of the earliest
    round recorded last; the ids are the database's, which gives a later
    row a greater one.
    """
    company_id = place.company_id
    agent = place.agent()
    home = place.home()
    february = place.photograph(FIRST_ROUND, home)
    # Recorded in this order: the round of March, a notice, the round of
    # April, and last the round of February.
    march = place.finding(place.photograph(SECOND_ROUND, home))
    violation_id = march.violation_id
    place.notice(violation_id, "2025-03-14", "2025-03-28")
    april = place.finding(place.photograph(THIRD_ROUND, home))
    last = place.finding(february)
    assert last.violation_id == april.violation_id == violation_id
    assert march.finding_id < april.finding_id < last.finding_id
    # The last sighting is April's, and the finding recorded last is not.
    sightings = rules.sightings_of(violation_id)
    assert [one.id for one in sightings] == [
        last.finding_id,
        march.finding_id,
        april.finding_id,
    ]

    key = f"inspection-agent:notice:{violation_id}:{last.finding_id}"
    assert notice_key(violation_id) == key == key_of(violation_id, last.finding_id)
    today = datetime.date(2025, 4, 10)
    assert look(company_id, str(violation_id), today) == Look(SEEN_AGAIN)
    assert propose_notice(company_id, str(violation_id), today).code == "proposed"
    (proposal,) = notices_proposed(violation_id)
    assert list(
        CommandResult.objects.filter(actor_id=agent.id).values_list(
            "idempotency_key", flat=True
        )
    ) == [key]
    (entry,) = AuditEntry.objects.filter(proposal_id=proposal.id)
    assert entry.idempotency_key == key
    executed("reject_proposal", {"proposal_id": str(proposal.id)}, place.admin)
    assert look(company_id, str(violation_id), today) == Look(PROPOSED_BEFORE)


# --- Criterion 4: nothing twice for the same findings ---------------------------------


@pytest.mark.django_db
def test_nothing_is_proposed_twice_for_the_same_findings(place: Place) -> None:
    """protects=criterion 4: a person who rejects a proposed notice is
    not asked again, on that day or on any later one, until the condition
    is recorded once more; then the next notice is proposed again, once,
    for the findings as they then stand;
    fails_when=after a rejection a look on that day, on the next or on a
    day years later gives another code than `proposed_before`, or
    `propose_notice` then gives another code, proposes, or writes a row,
    an audit entry among them; a photograph of the home in a later round
    with no finding on it does not come first, as `later_round`; after a
    finding on that round, with no later round that holds the home, a
    look gives anything but `seen_again`, on the day of the rejection
    too, or gives `seen_again` while a round after it holds the home; or
    the second proposal is not made, is made twice, or is stored under
    another key than the one that names the new finding;
    no_claim=one violation; the rejection is a manager's, through
    `reject_proposal`; the round of the new finding was walked the day
    before the day of the rejection, so that a notice of that day is not
    dated before it.
    """
    company_id = place.company_id
    agent = place.agent()
    manager = place.manager()
    seen = seen_again(place)
    handed = str(seen.violation_id)
    # The day of the proposing and of the rejection, and later days.
    day = datetime.date(2025, 4, 10)
    days = (
        day,
        day + A_DAY,
        datetime.date(2025, 5, 10),
        datetime.date(2026, 4, 10),
        datetime.date(2031, 1, 1),
    )

    assert propose_notice(company_id, handed, day).code == "proposed"
    (first,) = notices_proposed(seen.violation_id)
    first_key = key_of(seen.violation_id, seen.second_finding)
    assert CommandResult.objects.filter(idempotency_key=first_key).count() == 1
    executed("reject_proposal", {"proposal_id": str(first.id)}, manager)

    # Rejected: nothing is asked again, and nothing is written.
    before = table_counts()
    for today in days:
        assert look(company_id, handed, today) == Look(PROPOSED_BEFORE), today
        assert propose_notice(company_id, handed, today) == Proposing(
            PROPOSED_BEFORE
        ), today
    assert table_counts() == before
    assert [one.status for one in notices_proposed(seen.violation_id)] == ["rejected"]

    # A later round holds the home: what it shows comes first.
    photograph = place.photograph(THIRD_ROUND, seen.unit_id)
    before = table_counts()
    assert look(company_id, handed, day) == Look(LATER_ROUND)
    assert propose_notice(company_id, handed, day) == Proposing(LATER_ROUND)
    assert table_counts() == before

    # The condition is recorded on it: the findings are others than those
    # the rejected notice was proposed for.
    third = place.finding(photograph, "Grass stands knee-high along the walk.")
    assert third.violation_id == seen.violation_id
    assert third.finding_id > seen.second_finding
    for today in days:
        assert look(company_id, handed, today) == Look(SEEN_AGAIN), today
    # Not while a round after that one holds the home.
    extra = place.photograph(FOURTH_ROUND, seen.unit_id)
    assert look(company_id, handed, day) == Look(LATER_ROUND)
    executed(
        WITHDRAW, {"photograph_id": str(extra), "why": "By mistake."}, place.system
    )
    assert look(company_id, handed, day) == Look(SEEN_AGAIN)

    before = table_counts()
    second = propose_notice(company_id, handed, day)
    rejected, waits = notices_proposed(seen.violation_id)
    assert (rejected.id, rejected.status, waits.status) == (
        first.id,
        "rejected",
        "pending",
    )
    assert second == Proposing(
        "proposed",
        "notice 2 proposed for 2025-04-10, to put right by 2025-04-24, "
        f"proposal {waits.id}",
    )
    assert table_counts() == more(before, **ONE_PROPOSAL)
    # Under the key of the new finding, beside the first one's.
    second_key = key_of(seen.violation_id, third.finding_id)
    assert sorted(
        CommandResult.objects.filter(actor_id=agent.id).values_list(
            "idempotency_key", flat=True
        )
    ) == sorted([first_key, second_key])
    (entry,) = AuditEntry.objects.filter(proposal_id=waits.id)
    assert (entry.outcome, entry.idempotency_key) == ("proposed", second_key)
    # And once: it waits.
    before = table_counts()
    for today in days:
        assert propose_notice(company_id, handed, today) == Proposing(NOTICE_WAITS)
    assert table_counts() == before


# --- Criterion 5: the refusals of the proposing ---------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("code", OF_A_VIOLATION)
def test_a_look_that_is_not_seen_again_proposes_nothing(
    place: Place, code: str
) -> None:
    """protects=criterion 5: the look is asked again when a notice is to
    be proposed, under the home's lock, and whatever it then says but
    `seen_again` is given back and nothing is proposed, so that a closing
    or a notice that came to wait since the course looked is not passed
    over;
    fails_when=`propose_notice` for a violation of which this one row
    holds gives another code than the row's, gives a line, or writes a
    row, a proposal or an audit entry among them, though the company has
    its Inspection agent and the command is at `suggest`;
    no_claim=one violation for each of the eight rows; that the look is
    asked under the lock, and not before it, is held by the two calls at
    one moment of test_follow_commit.py.
    """
    place.agent()
    built = built_to(place, code)
    assert holding(built.violation_id, built.today) == {code}
    before = table_counts()
    proposing = propose_notice(place.company_id, str(built.violation_id), built.today)
    assert proposing == Proposing(code)
    assert proposing.line is None
    assert table_counts() == before


@pytest.mark.django_db
def test_nothing_is_proposed_for_what_is_no_id_of_the_company(place: Place) -> None:
    """protects=criterion 5, `not_found`: the proposing says `not_found`
    of whatever it is handed that is no text of an id and of an id the
    company holds no violation of, proposes nothing, and reads and writes
    nothing of another company;
    fails_when=`propose_notice` gives another code or a line, raises, or
    writes a row, for a value of `not_ids` made of the id of a violation
    that was seen again, for an id nobody holds, or for the id of another
    company's violation that was seen again and has its own Inspection
    agent; or a row is written in that other company;
    no_claim=the values written out in `not_ids`, and one other company.
    """
    company_id = place.company_id
    place.agent()
    seen = built_to(place).violation_id
    before = table_counts()
    for handed in (*not_ids(seen), str(uuid4())):
        assert propose_notice(company_id, handed, DAY) == Proposing(NOT_FOUND), repr(
            handed
        )
    assert table_counts() == before

    other = another_company()
    other.agent()
    theirs = seen_again(other).violation_id
    theirs_before = table_counts()
    assert propose_notice(company_id, str(theirs), DAY) == Proposing(NOT_FOUND)
    assert table_counts() == before
    set_company(other.company_id)
    assert table_counts() == theirs_before
    # It is one that would be proposed for, in its own company.
    assert propose_notice(other.company_id, str(theirs), DAY).code == "proposed"


@pytest.mark.django_db
def test_a_level_of_off_stops_the_proposing_and_nothing_is_written(
    place: Place,
) -> None:
    """protects=criterion 5, `level_off`: a company or an association
    that has set `make_violation_notice` to `off` for agents is proposed
    no notice, and the audit log gains no entry at every look;
    fails_when=with the level `off` for the company, or for the
    violation's association, `propose_notice` gives another code than
    `level_off`, a line, or writes a row, an audit entry among them;
    `level_off` is not said before `no_agent`, where the company has no
    Inspection agent either; or a level of `off` for another association
    stops the proposing, where the violation's own is at `suggest`;
    no_claim=one violation; the levels are set by the admin through
    `set_autonomy_level`.
    """
    company_id = place.company_id
    seen = seen_again(place)
    handed = str(seen.violation_id)
    assert look(company_id, handed, DAY) == Look(SEEN_AGAIN)
    elsewhere = executed(
        "create_association",
        {"name": "A Made-up Other Association", "kind": "hoa", "state": "FL"},
        place.admin,
    )["association_id"]

    # For the company, with no row for the association. The company has
    # no Inspection agent yet: the level is asked first.
    place.set_level("off")
    assert not Agent.objects.filter(name=AGENT_NAME).exists()
    before = table_counts()
    assert propose_notice(company_id, handed, DAY) == Proposing("level_off")
    assert table_counts() == before
    place.agent()
    before = table_counts()
    assert propose_notice(company_id, handed, DAY) == Proposing("level_off")
    assert table_counts() == before

    # For the association, where the company is at `suggest`.
    place.set_level("suggest")
    place.set_level("off", place.association_id)
    before = table_counts()
    assert propose_notice(company_id, handed, DAY) == Proposing("level_off")
    assert table_counts() == before
    assert notices_proposed(seen.violation_id) == []

    # For another association alone: the notice is proposed.
    place.set_level("off", UUID(elsewhere))
    place.set_level("suggest", place.association_id)
    before = table_counts()
    assert propose_notice(company_id, handed, DAY).code == "proposed"
    assert table_counts() == more(before, **ONE_PROPOSAL)


@pytest.mark.django_db
def test_no_notice_is_proposed_without_an_active_inspection_agent(
    place: Place,
) -> None:
    """protects=criterion 5, `no_agent`: a notice is proposed as the
    company's Inspection agent, whose row that agent's runner made: a
    company with no such agent, or one whose agent is not active, is
    proposed nothing, no agent is made for it, and nothing is written;
    fails_when=with no agent of that name, though another agent is
    there, or with that agent not active, `propose_notice` gives another
    code than `no_agent`, a line, makes an agent, or writes a row, an
    audit entry of a refused call among them; or with the agent active
    again the notice is not proposed as that agent;
    no_claim=one violation; no command sets an agent not active, so the
    test changes the agent's row itself, as the tests of the closings do.
    """
    company_id = place.company_id
    seen = seen_again(place)
    handed = str(seen.violation_id)
    # The fixture's other agent is there, and is not the one.
    assert Agent.objects.exclude(name=AGENT_NAME).filter(is_active=True).exists()
    assert not Agent.objects.filter(name=AGENT_NAME).exists()
    before = table_counts()
    assert propose_notice(company_id, handed, DAY) == Proposing("no_agent")
    assert table_counts() == before
    assert not Agent.objects.filter(name=AGENT_NAME).exists()

    agent = place.agent()
    Agent.objects.filter(pk=agent.id).update(is_active=False)
    before = table_counts()
    assert propose_notice(company_id, handed, DAY) == Proposing("no_agent")
    assert table_counts() == before
    assert notices_proposed(seen.violation_id) == []

    Agent.objects.filter(pk=agent.id).update(is_active=True)
    assert propose_notice(company_id, handed, DAY).code == "proposed"
    (proposal,) = notices_proposed(seen.violation_id)
    assert proposal.proposed_by_agent_id == agent.id


@pytest.mark.django_db
def test_what_stops_a_notice_stops_the_proposing_with_its_code(
    place: Place,
) -> None:
    """protects=criterion 5, `stopped`: a notice the command would refuse
    is not proposed, and the worker's line names why, by the one rule of
    what stops a notice;
    fails_when=`propose_notice` proposes, gives another code than
    `stopped` or another line than `notice not proposed: no_rule`, or
    writes a row, where the lawn's rule line was recorded again as not in
    force; the same for `before_last_seen`, where the last sighting's
    round was walked after the day handed in; or the notice is not
    proposed once the line is in force again, or on the round's own day;
    no_claim=two of the five codes of `notice_or_refusal`. `letter_too_long`
    has the test below. The two others cannot hold once a look under the
    same lock said `seen_again`: `closed`, since the look found no
    closing, and `before_last_notice`, since the look found the day
    handed in after the latest notice's day to put it right, which the
    database holds to be no earlier than that notice's own day.
    """
    company_id = place.company_id
    place.agent()

    # The rule line that stands is not in force.
    seen = seen_again(place)
    handed = str(seen.violation_id)
    place.lawn_rule(in_force=False)
    assert look(company_id, handed, DAY) == Look(SEEN_AGAIN)
    before = table_counts()
    assert propose_notice(company_id, handed, DAY) == Proposing(
        "stopped", "notice not proposed: no_rule"
    )
    assert table_counts() == before
    place.lawn_rule(in_force=True)
    assert propose_notice(company_id, handed, DAY).code == "proposed"

    # The condition was recorded on a round walked after the day handed
    # in: a notice of that day would be dated before its last sighting.
    later = seen_again(place)
    handed = str(later.violation_id)
    place.finding(place.photograph(THIRD_ROUND, later.unit_id))
    walked_on = datetime.date.fromisoformat(THIRD_ROUND)
    assert look(company_id, handed, DAY) == Look(SEEN_AGAIN)
    before = table_counts()
    for today in (DAY, walked_on - A_DAY):
        assert propose_notice(company_id, handed, today) == Proposing(
            "stopped", "notice not proposed: before_last_seen"
        ), today
    assert table_counts() == before
    assert propose_notice(company_id, handed, walked_on).code == "proposed"


@pytest.mark.django_db
def test_a_letter_that_would_be_too_long_is_not_proposed(place: Place) -> None:
    """protects=criterion 5, `stopped` with `letter_too_long`: a notice
    whose letter would be longer than a letter may be is not proposed,
    and the worker's line says so;
    fails_when=`propose_notice` proposes, gives another code than
    `stopped` or another line than `notice not proposed:
    letter_too_long`, or writes a row, for a violation that was seen
    again and whose next letter a person's own call is refused as too
    long;
    no_claim=one violation with sixty sightings of three hundred
    characters each and a rule whose section has twenty thousand, which
    together are more than the forty thousand a letter may have; the
    first notice was made while the rule's words were short.
    """
    company_id = place.company_id
    place.agent()

    def seen(number: int) -> str:
        """What sighting `number` saw, in three hundred characters."""
        text = f"Sighting {number:02d}: weeds stand above the sill of the door"
        return (text + ", along the walk and beside the drive" * 8)[:299] + "."

    home = place.home()
    first = place.finding(place.photograph(FIRST_ROUND, home), seen(1))
    violation_id = first.violation_id
    place.notice(violation_id, FIRST_NOTICE_DATE, FIRST_CURE_BY)
    # The rule line is recorded again, and cites a section of twenty
    # thousand characters.
    body = ("The owner of a home keeps its lawn mown. " * 500)[:19_999] + "."
    assert len(body) == 20_000 and len(seen(60)) == 300
    document_id = executed(
        "record_document",
        {
            "association_id": str(place.association_id),
            "kind": "rules",
            "title": "Rules of a Made-up Place",
            "effective_date": "2021-06-01",
            "sections": [{"number": "1", "heading": "Lawns", "body": body}],
        },
        place.admin,
    )["document_id"]
    executed(
        RULE,
        {
            "association_id": str(place.association_id),
            "kind": "lawn",
            "document_id": document_id,
            "section_number": "1",
            "pickup_weekday": None,
            "in_force": True,
        },
        place.admin,
    )
    for number in range(2, 61):
        place.finding(place.photograph(SECOND_ROUND, home), seen(number))
    assert InspectionFinding.objects.filter(violation_id=violation_id).count() == 60

    assert look(company_id, str(violation_id), DAY) == Look(SEEN_AGAIN)
    # A person's own call for the two days is refused as too long.
    by_hand = run_command(
        NOTICE,
        {
            "violation_id": str(violation_id),
            "notice_date": "2025-03-14",
            "cure_by": "2025-03-28",
            "letter_sha256": "0" * 64,
        },
        place.admin,
    )
    assert (by_hand.outcome, by_hand.error_code) == (
        "rejected_invalid",
        "letter_too_long",
    )
    before = table_counts()
    assert propose_notice(company_id, str(violation_id), DAY) == Proposing(
        "stopped", "notice not proposed: letter_too_long"
    )
    assert table_counts() == before


@pytest.mark.django_db
def test_a_notice_carried_out_for_the_agent_raises_and_leaves_nothing(
    place: Place, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=what must hold whatever else: a notice is never made for
    an agent. Where a call of `make_violation_notice` ends `executed` for
    the Inspection agent all the same, the proposing raises, and its
    transaction is rolled back, the notice with it;
    fails_when=the proposing returns where its call was carried out, or
    raises something else than `NoticeCarriedOut`, or a notice, a stored
    result or an audit entry of that call is left;
    no_claim=the action layer never carries the command out for an
    agent, and no level lets it: the call is made to end so by this test
    alone, which has the command's class say that an agent may carry it
    out, for as long as the test runs, and sets the level `auto`. No file
    of the action layer is changed.
    """
    company_id = place.company_id
    place.agent()
    seen = seen_again(place)
    handed = str(seen.violation_id)
    notices = ViolationNotice.objects.filter(violation_id=seen.violation_id)

    # No level lets the command through for an agent.
    refused = run_command(
        "set_autonomy_level", {"command_name": NOTICE, "level": "auto"}, place.admin
    )
    assert refused.detail == "payload: level_not_allowed"

    monkeypatch.setattr(MakeViolationNotice, "agent_may_execute", True)
    place.set_level("auto")
    # What the call came to, and how many notices stood just after it.
    ended: list[tuple[str, int]] = []

    def watched(name: str, payload: Any, key: str, actor: Actor) -> CommandOutcome:
        outcome = execute(name, payload, key, actor)
        ended.append((outcome.outcome, notices.count()))
        return outcome

    monkeypatch.setattr(follow, "execute", watched)
    before = table_counts()
    with pytest.raises(NoticeCarriedOut, match="was carried out") as raised:
        propose_notice(company_id, handed, DAY)
    assert "may only propose" in str(raised.value)
    assert "the notice was not made" in str(raised.value)
    # The notice was made inside the call, and went with its transaction.
    assert ended == [("executed", 2)]
    set_company(company_id)
    assert notices.count() == 1
    assert table_counts() == before
    assert notices_proposed(seen.violation_id) == []


@pytest.mark.django_db
def test_a_call_stored_under_the_key_never_reaches_the_action_layer(
    place: Place, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 5 and "The look", `proposed_before`: a key is a
    text a caller chooses, and a call a person or another agent sent
    under the key of a proposed notice is met by the look and not by
    `execute`, so that it does not write a refused entry to the audit log
    at every look;
    fails_when=with a person's call of another command, or another
    agent's rejected proposal of another notice, stored under the key,
    `propose_notice` calls `execute`, gives another code than
    `proposed_before`, a line, or writes a row;
    no_claim=two violations, one for each of the two calls; what
    `execute` would say of such a call, `key_reuse_mismatch`, is the
    action layer's own tests'.
    """
    company_id = place.company_id
    place.agent()

    by_a_person = seen_again(place)
    stored = run_command(
        "create_person",
        {"full_name": "A Made-up Person"},
        place.admin,
        key_of(by_a_person.violation_id, by_a_person.second_finding),
    )
    assert stored.outcome == "executed"

    by_an_agent = seen_again(place)
    proposal_id = place.proposed(
        NOTICE,
        {
            "violation_id": str(by_an_agent.violation_id),
            "notice_date": "2025-06-02",
            "cure_by": "2025-06-30",
        },
        key_of(by_an_agent.violation_id, by_an_agent.second_finding),
    )
    assert look(company_id, str(by_an_agent.violation_id), DAY) == Look(NOTICE_WAITS)
    executed("reject_proposal", {"proposal_id": str(proposal_id)}, place.admin)

    def never(*arguments: Any) -> CommandOutcome:
        raise AssertionError(f"execute was called: {arguments[:3]}")

    monkeypatch.setattr(follow, "execute", never)
    before = table_counts()
    for violation_id in (by_a_person.violation_id, by_an_agent.violation_id):
        assert look(company_id, str(violation_id), DAY) == Look(PROPOSED_BEFORE)
        assert propose_notice(company_id, str(violation_id), DAY) == Proposing(
            PROPOSED_BEFORE
        )
    assert table_counts() == before


@pytest.mark.django_db
def test_a_call_that_ends_another_way_is_stopped_with_its_own_code(
    place: Place,
) -> None:
    """protects="The proposing", its last sentence: a call that ends
    neither `proposed` nor `executed` is said as `stopped`, with how it
    ended in the worker's line, the outcome and its error's code where
    that says more; and one that is a stored call again is
    `proposed_before`, with no line;
    fails_when=`propose_notice` gives another code than `stopped`, or
    another line than `notice not proposed: rejected_invalid
    (key_reuse_mismatch)` and `notice not proposed: blocked_off`, for a
    call the action layer ended so; says `proposed` of a call that was a
    replay, or gives it a line; or raises;
    no_claim=under the home's lock no call of the proposing ends in
    these ways, since the look and the three refusals come first: each
    is made to here by a stand-in for one name of the module, which
    hands the action layer's own `execute` a key that holds another
    call, says `suggest` where the level is `off`, or makes the call
    twice. What the action layer wrote is its own: one audit entry of
    the refused call, and one proposal of the call made twice.
    """
    company_id = place.company_id
    place.agent()

    # A key that holds another call.
    seen = seen_again(place)
    taken = "a key of this test's own"
    assert (
        run_command(
            "create_person", {"full_name": "A Made-up Person"}, place.admin, taken
        ).outcome
        == "executed"
    )

    def under_a_taken_key(
        name: str, payload: Any, key: str, actor: Actor
    ) -> CommandOutcome:
        return execute(name, payload, taken, actor)

    before = table_counts()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(follow, "execute", under_a_taken_key)
        assert propose_notice(company_id, str(seen.violation_id), DAY) == Proposing(
            "stopped", "notice not proposed: rejected_invalid (key_reuse_mismatch)"
        )
    assert table_counts() == more(before, audit_entry=1)

    # A call the action layer blocks, since the level is `off`.
    place.set_level("off")
    before = table_counts()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(follow, "autonomy_level", lambda association_id, name: "suggest")
        assert propose_notice(company_id, str(seen.violation_id), DAY) == Proposing(
            "stopped", "notice not proposed: blocked_off"
        )
    assert table_counts() == more(before, audit_entry=1)
    place.set_level("suggest")

    # A call that is made twice: the second is the first one's again.
    def twice(name: str, payload: Any, key: str, actor: Actor) -> CommandOutcome:
        first = execute(name, payload, key, actor)
        assert (first.outcome, first.replayed) == ("proposed", False)
        return execute(name, payload, key, actor)

    before = table_counts()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(follow, "execute", twice)
        assert propose_notice(company_id, str(seen.violation_id), DAY) == Proposing(
            PROPOSED_BEFORE
        )
    assert table_counts() == more(before, **ONE_PROPOSAL)


@pytest.mark.django_db
def test_the_violations_to_follow_have_a_notice_and_no_closing(place: Place) -> None:
    """protects=criterion 5, `to_follow`: a worker starts a course for
    each violation of its company that has a notice and is not closed,
    and for no other, and reads nothing of another company;
    fails_when=`to_follow` leaves out a violation with a notice and no
    closing, whatever else holds of it; gives one twice that has two
    notices; gives one with no notice, or one that is closed, with a
    notice or without; gives another company's; gives them in another
    order than that of their ids, or reads them with a statement that
    does not order them by their ids; needs the company to be set by
    its caller; or writes a row;
    no_claim=nine violations of one company and one of another. The ids
    are the database's, in the order the violations were opened, and
    the database hands the rows back as they were stored: so the order
    is held on the statement's own words, as the ORM writes them, and
    not on rows that came back in another order.
    """
    company_id = place.company_id
    followed = [
        built_to(place).violation_id,
        built_to(place, NOT_SEEN_SINCE).violation_id,
        built_to(place, BEFORE_DAY).violation_id,
        built_to(
            place, CLOSING_WAITS, NOTICE_WAITS, LATER_ROUND, PROPOSED_BEFORE
        ).violation_id,
    ]
    # One with two notices.
    twice = seen_again(place)
    place.notice(twice.violation_id, "2025-03-14", "2025-03-28")
    followed.append(twice.violation_id)
    # Three that are not followed, beside the fixture's closed one.
    left = [
        built_to(place, NO_NOTICE).violation_id,
        built_to(place, CLOSED).violation_id,
        built_to(place, CLOSED, NO_NOTICE).violation_id,
    ]
    assert Violation.objects.count() == len(followed) + len(left) + 1
    before = table_counts()

    other = another_company()
    theirs = seen_again(other).violation_id
    theirs_before = table_counts()

    # The other company is set, and then none: the reading sets its own.
    with CaptureQueriesContext(connection) as sent:
        assert to_follow(company_id) == sorted(followed)
    assert table_counts() == before
    # The order is the statement's own: the database hands these rows
    # back as they were stored, which is the order of their ids, with or
    # without the words. It reads the id alone, and orders by it.
    (statement,) = [
        query["sql"]
        for query in sent.captured_queries
        if 'FROM "violation"' in query["sql"]
    ]
    read, _, order = statement.partition(" ORDER BY ")
    assert read.startswith('SELECT "violation"."id" AS "id" FROM "violation" '), read
    assert order == "1 ASC", statement
    assert to_follow(other.company_id) == [theirs]
    assert table_counts() == theirs_before
    set_company(None)
    assert to_follow(company_id) == sorted(followed)
    assert len(set(followed)) == 5


@pytest.mark.django_db
def test_what_is_followed_and_the_day_of_a_look_are_the_readings_own(
    place: Place, api_client: ApiClient
) -> None:
    """protects=one rule and not two (the round of repairs of S3, C3):
    the violations a worker follows are exactly those the one rule of a
    violation's status, `violation_status` of inspections/status.py,
    calls noticed, and the day a look gives with `before_day` is the day
    to put right of the notice the violation's own reading shows as its
    latest. `to_follow` and the look ask the tables in their own words,
    as the spec has them, and call neither: this test holds them to the
    reading;
    fails_when=for a company with a violation of each of the four
    statuses, `to_follow` gives a violation that the list of its
    association's violations calls anything but `noticed`, leaves one
    out that the list calls so, or gives them in another order than
    that of their ids; or a look at one of them on the day before its
    latest notice's day to put right, or on that day, gives anything but
    `before_day` with the `cure_by` of the `notice` that list shows for
    it, or still gives `before_day` on the day after: for a violation
    with one notice, for one whose second notice has the later day, and
    for one whose second notice has an earlier day than its first;
    no_claim=one association of one company, read as its admin through
    the product's own endpoint, on one page. The notice of the same day
    as the one before it, with an earlier day to put right, is made as
    the system actor, as the fixture's notices are.
    """
    company_id = place.company_id
    to_notice = built_to(place, NO_NOTICE).violation_id
    one_notice = built_to(place).violation_id
    not_seen = built_to(place, NOT_SEEN_SINCE).violation_id
    # Two notices, the second with the later day to put right.
    later = seen_again(place).violation_id
    place.notice(later, "2025-03-14", "2025-03-28")
    # Two notices of one day, the second with the earlier day to put
    # right: the latest is the second, by its number and not by its day.
    earlier = built_to(place, NOT_SEEN_SINCE).violation_id
    place.notice(earlier, FIRST_NOTICE_DATE, "2025-02-20")
    withdrawn = built_to(place, CLOSED).violation_id
    # Put right: closed beside a later photograph of its home.
    home = place.home()
    cured = place.finding(place.photograph(FIRST_ROUND, home)).violation_id
    place.notice(cured, FIRST_NOTICE_DATE, FIRST_CURE_BY)
    executed(
        CLOSE,
        {
            "violation_id": str(cured),
            "reason": "cured",
            "photograph_id": str(place.photograph(SECOND_ROUND, home)),
            "note": "",
        },
        place.admin,
    )

    # What the violations' own reading says of each.
    assert api_client.login("admin@example.com").status_code == 200
    answer = read(
        api_client,
        f"/api/associations/{place.association_id}/violations",
        {"status": "all", "limit": 200},
    )
    assert answer["next_cursor"] is None
    shown = {UUID(item["id"]): item for item in answer["items"]}
    set_company(company_id)
    assert len(shown) == Violation.objects.count() == 8
    built = {
        to_notice: "to_notice",
        one_notice: NOTICED,
        not_seen: NOTICED,
        later: NOTICED,
        earlier: NOTICED,
        withdrawn: "withdrawn",
        cured: "cured",
    }
    assert {violation: shown[violation]["status"] for violation in built} == built
    # The eighth is the fixture's own, which is closed.
    (of_the_fixture,) = set(shown) - set(built)
    assert shown[of_the_fixture]["status"] == "withdrawn"
    assert {item["status"] for item in shown.values()} == set(VIOLATION_STATUSES)

    # Followed: exactly those the reading calls noticed.
    called_noticed = sorted(
        violation for violation, item in shown.items() if item["status"] == NOTICED
    )
    assert to_follow(company_id) == called_noticed
    assert len(called_noticed) == 4

    # The day of `before_day`: the reading's latest notice's.
    latest = {
        violation: datetime.date.fromisoformat(shown[violation]["notice"]["cure_by"])
        for violation in called_noticed
    }
    assert latest == {
        one_notice: datetime.date(2025, 2, 28),
        not_seen: datetime.date(2025, 2, 28),
        later: datetime.date(2025, 3, 28),
        earlier: datetime.date(2025, 2, 20),
    }
    assert shown[earlier]["notice"]["number"] == shown[later]["notice"]["number"] == 2
    for violation, cure_by in latest.items():
        for today in (cure_by - A_DAY, cure_by):
            assert look(company_id, str(violation), today) == Look(
                BEFORE_DAY, cure_by
            ), (violation, today)
        after = look(company_id, str(violation), cure_by + A_DAY)
        assert after.code != BEFORE_DAY, (violation, after)


# --- Criterion 6: when a look is made -------------------------------------------------


def at(moment: str) -> datetime.datetime:
    """A moment a test set, from its text with its offset."""
    found = datetime.datetime.fromisoformat(moment)
    assert found.tzinfo is not None, moment
    return found


# The codes after which a course waits to the next look moment.
WAITS = (
    CLOSING_WAITS,
    NOTICE_WAITS,
    LATER_ROUND,
    NOT_SEEN_SINCE,
    PROPOSED_BEFORE,
    SEEN_AGAIN,
)
# A moment, and the seconds from it to the first look moment after it,
# 15:00 UTC of a day, each worked out by hand: an hour is 3,600 seconds
# and a day 86,400.
TO_THE_NEXT_LOOK = [
    ("2025-03-14T14:59:59+00:00", 1),
    # 0.999999 of a second, and a millionth of one: each rounded up.
    ("2025-03-14T14:59:59.000001+00:00", 1),
    ("2025-03-14T14:59:59.999999+00:00", 1),
    # At the look moment itself the next one is a day off.
    ("2025-03-14T15:00:00+00:00", 86_400),
    # 86,399.999999 seconds, rounded up.
    ("2025-03-14T15:00:00.000001+00:00", 86_400),
    ("2025-03-14T15:00:01+00:00", 86_399),
    # Fifteen hours.
    ("2025-03-14T00:00:00+00:00", 54_000),
    # Five hours and a minute, and five hours.
    ("2025-03-14T09:59:00+00:00", 18_060),
    ("2025-03-14T10:00:00+00:00", 18_000),
    # A minute to midnight and fifteen hours after it.
    ("2025-03-14T23:59:00+00:00", 54_060),
    # 54,000.000001 seconds, rounded up.
    ("2025-03-14T23:59:59.999999+00:00", 54_001),
    # Over the end of a year.
    ("2025-12-31T15:00:01+00:00", 86_399),
    # 14:59:59 UTC and 15:00:00 UTC, written in other zones.
    ("2025-03-14T07:59:59-07:00", 1),
    ("2025-03-14T20:30:00+05:30", 86_400),
]
# The latest notice's day to put it right, a moment, and the seconds from
# it to the first look moment that is after it and on a day after that
# day, cut to seven days, 604,800 seconds.
TO_THE_DAY_AFTER = [
    # On the day itself. Thirty-nine hours, twenty-seven hours, a day and
    # a second, a day, a second less, and a second and fifteen hours: the
    # look is never at 15:00 of the day itself.
    ("2025-03-14", "2025-03-14T00:00:00+00:00", 140_400),
    ("2025-03-14", "2025-03-14T12:00:00+00:00", 97_200),
    ("2025-03-14", "2025-03-14T14:59:59+00:00", 86_401),
    ("2025-03-14", "2025-03-14T15:00:00+00:00", 86_400),
    ("2025-03-14", "2025-03-14T15:00:01+00:00", 86_399),
    ("2025-03-14", "2025-03-14T23:59:59+00:00", 54_001),
    # On the day after it, before 15:00, at it and after it: six hours, a
    # second, a day, and twenty-three hours.
    ("2025-03-14", "2025-03-15T09:00:00+00:00", 21_600),
    ("2025-03-14", "2025-03-15T14:59:59+00:00", 1),
    ("2025-03-14", "2025-03-15T15:00:00+00:00", 86_400),
    ("2025-03-14", "2025-03-15T16:00:00+00:00", 82_800),
    # Days after it: three hours.
    ("2025-03-10", "2025-03-14T12:00:00+00:00", 10_800),
    # 03:00 UTC of the day after it, written in another zone: twelve
    # hours.
    ("2025-03-14", "2025-03-14T20:00:00-07:00", 43_200),
    # Five days before it: six days and three hours, 518,400 and 10,800.
    ("2025-03-19", "2025-03-14T12:00:00+00:00", 529_200),
    # Six days before it: a second short of seven days, seven days to the
    # second, and a second and three hours more, each cut.
    ("2025-03-20", "2025-03-14T15:00:01+00:00", 604_799),
    ("2025-03-20", "2025-03-14T15:00:00+00:00", 604_800),
    ("2025-03-20", "2025-03-14T14:59:59+00:00", 604_800),
    ("2025-03-20", "2025-03-14T12:00:00+00:00", 604_800),
    # A week before it, a year before it, and the last day there is.
    ("2025-03-21", "2025-03-14T23:59:59+00:00", 604_800),
    ("2026-03-14", "2025-03-14T12:00:00+00:00", 604_800),
    ("9999-12-31", "2025-03-14T12:00:00+00:00", 604_800),
]


def test_a_course_waits_to_the_next_look_moment_and_to_the_day_after() -> None:
    """protects=criterion 6, `seconds_to_wait`: a violation is looked at
    once a day, at 15:00 UTC, first on the day after its notice's day to
    put it right, and at least once a week before that, and a wait is a
    whole number of seconds from 1 to seven days;
    fails_when=for a moment and a code written out here the wait is
    another number of seconds than the one worked out by hand beside it:
    a moment before, at and after 15:00 UTC, 09:59, 10:00 and 23:59 UTC,
    a moment written in another zone, the day of `cure_by` and the day
    after it before and after 15:00, a `cure_by` five days, six days, a
    week and a year off; a wait is longer than 604,800 seconds or is not
    a whole number; with `look_every` a wait is another number than that
    one; or a code that ends a course gives another number than 1;
    no_claim=the function alone, which is handed its moment: which moment
    the worker hands it, and what the workflow does with the number, are
    held by the tests with a Temporal server. `look_every` is held for 1,
    5 and 86,400, the numbers the command takes.
    """
    a_year_off = datetime.date(2026, 3, 14)
    for moment, seconds in TO_THE_NEXT_LOOK:
        for code in WAITS:
            waited = seconds_to_wait(code, None, at(moment), None)
            assert (type(waited), waited) == (int, seconds), (code, moment)
        # A day to put right by is of `before_day` alone.
        assert seconds_to_wait(LATER_ROUND, a_year_off, at(moment), None) == seconds
    for cure_by, moment, seconds in TO_THE_DAY_AFTER:
        waited = seconds_to_wait(
            BEFORE_DAY, datetime.date.fromisoformat(cure_by), at(moment), None
        )
        assert (type(waited), waited) == (int, seconds), (cure_by, moment)
    assert max(seconds for _, _, seconds in TO_THE_DAY_AFTER) == 604_800

    # Where `look_every` is given, every wait is that number.
    noon = at("2025-03-14T12:00:00+00:00")
    for look_every in (1, 5, 86_400):
        for code in WAITS:
            assert seconds_to_wait(code, None, noon, look_every) == look_every
        for the_day in (datetime.date(2025, 3, 14), a_year_off):
            assert seconds_to_wait(BEFORE_DAY, the_day, noon, look_every) == look_every

    # A code that ends a course: 1, which nothing waits.
    for code in (NOT_FOUND, CLOSED, NO_NOTICE):
        for every in (None, 5):
            assert seconds_to_wait(code, None, noon, every) == 1
            assert seconds_to_wait(code, a_year_off, noon, every) == 1


def test_a_notice_is_proposed_from_ten_to_midnight_of_utc() -> None:
    """protects=criterion 6, `may_propose`: a notice carries the day it
    was proposed, the worker's day of UTC, so none is proposed in the
    hours when that day is tomorrow somewhere in the fifty states;
    fails_when=`may_propose` is true at 09:59 UTC, a millionth of a
    second before 10:00, or at midnight; false at 10:00, at 15:00, at
    23:59 or a millionth of a second before midnight; reads the hour of
    a moment as its own zone writes it and not as UTC does; or is false
    at any of those moments where `look_every` is given;
    no_claim=the function alone: that the activity asks it before the
    proposing is held by the tests with a Temporal server.
    """
    hours = [
        ("2025-03-14T00:00:00+00:00", False),
        ("2025-03-14T09:59:00+00:00", False),
        ("2025-03-14T09:59:59.999999+00:00", False),
        ("2025-03-14T10:00:00+00:00", True),
        ("2025-03-14T10:00:00.000001+00:00", True),
        ("2025-03-14T15:00:00+00:00", True),
        ("2025-03-14T23:59:00+00:00", True),
        ("2025-03-14T23:59:59.999999+00:00", True),
        ("2025-03-15T00:00:00+00:00", False),
        # 10:00 UTC and 09:59 UTC, written as a morning of the west coast.
        ("2025-03-14T03:00:00-07:00", True),
        ("2025-03-14T02:59:00-07:00", False),
        # 06:30 UTC, written as noon elsewhere, and 14:00 UTC as 04:00.
        ("2025-03-14T12:00:00+05:30", False),
        ("2025-03-14T04:00:00-10:00", True),
    ]
    for moment, expected in hours:
        assert may_propose(at(moment), None) is expected, moment
        for look_every in (1, 5, 86_400):
            assert may_propose(at(moment), look_every) is True, moment


# --- The module itself ----------------------------------------------------------------

# What a file would reach on a module or a class to read a clock, or to
# ask the database the time.
CLOCK_ATTRIBUTES = frozenset(
    {
        "today",
        "now",
        "utcnow",
        "time_ns",
        "localtime",
        "localdate",
        "gmtime",
        "monotonic",
        "perf_counter",
        "fromtimestamp",
        "utcfromtimestamp",
        "Now",
        "TruncDate",
        "CurrentDate",
    }
)
# The database's own words for a clock, in a statement written by hand.
CLOCK_SQL = ("current_date", "current_time", "now()", "localtime", "clock_timestamp")
# Temporal's SDK, and the three files of the agents that import it.
OF_TEMPORAL = (
    "temporalio",
    "agents.violation_course",
    "agents.follow_temporal",
    "agents.work_temporal",
)


def _imported(tree: ast.AST) -> set[str]:
    """Every module a file imports, and every name it imports from one,
    as `module.name`."""
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = "." * node.level + (node.module or "")
            found.add(module)
            found.update(f"{module}.{alias.name}" for alias in node.names)
    return found


def _of_temporal(tree: ast.AST) -> list[str]:
    """The imports of a file that are of Temporal: its SDK, or a file of
    the agents that imports it."""
    return sorted(
        name
        for name in _imported(tree)
        if any(name == one or name.startswith(f"{one}.") for one in OF_TEMPORAL)
    )


def _clocks(tree: ast.AST) -> list[str]:
    """What of a file would read a clock: an import of the module `time`
    or of Django's `timezone`, or of a name a clock is read by; such a
    name reached on anything, as `datetime.date.today`; `time` reached on
    anything but `datetime`, where it is a time of day and no clock; such
    a name called by itself; and a statement written by hand that asks
    the database the time."""
    found: list[str] = []
    for name in sorted(_imported(tree)):
        parts = name.split(".")
        if (
            parts[0] == "time"
            or name.startswith("django.utils.timezone")
            or parts[-1] in CLOCK_ATTRIBUTES
        ):
            found.append(f"import {name}")
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(
            node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef
        )
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            on_datetime = isinstance(node.value, ast.Name) and (
                node.value.id == "datetime"
            )
            if node.attr in CLOCK_ATTRIBUTES or (
                node.attr == "time" and not on_datetime
            ):
                found.append(f".{node.attr}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in CLOCK_ATTRIBUTES or node.func.id == "time":
                found.append(f"{node.func.id}()")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ):
            lowered = node.value.lower()
            found.extend(f"SQL {words}" for words in CLOCK_SQL if words in lowered)
    return found


def test_the_module_reads_no_clock_and_imports_nothing_of_temporal() -> None:
    """protects=what a look gives and what is proposed are plain
    functions of the tables and of a day handed in, the worker's day of
    UTC: the module reads no clock of its own, and it imports nothing of
    Temporal, so that the app, which may import it, never loads the SDK;
    fails_when=agents/follow.py imports `temporalio` or one of the three
    files of the agents that import it; imports `time` or Django's
    `timezone`; reaches `today`, `now` or another of the names written
    out here on a module or a class, as `datetime.date.today()` in the
    place of the day handed in would; or writes a statement by hand that
    asks the database the time; or this file or its support module
    imports anything of Temporal;
    no_claim=the files are read on their syntax tree and no code is run:
    a clock reached through a name built at run time, or inside a
    function of another module that this one calls, is not seen, and
    neither is what a module this one imports goes on to import.
    """
    module = ast.parse(Path(follow.__file__).read_text(encoding="utf-8"))
    assert _of_temporal(module) == []
    assert _clocks(module) == []
    # The imports were read: the module's own are among them.
    assert "inspections.rules" in _imported(module)
    for path in (__file__, follow_rows.__file__):
        own = ast.parse(Path(path).read_text(encoding="utf-8"))
        assert _of_temporal(own) == [], path

    # And the names written out here are ones a clock is read by, and
    # Temporal imported by: each probe is found, and a time of day is not.
    def probe(source: str) -> tuple[list[str], list[str]]:
        tree = ast.parse(source)
        return _clocks(tree), _of_temporal(tree)

    assert probe("import datetime\nday = datetime.date.today()\n") == ([".today"], [])
    assert probe("import datetime\nnow = datetime.datetime.now(datetime.UTC)\n") == (
        [".now"],
        [],
    )
    assert probe("import time\nseconds = time.time()\n") == (
        ["import time", ".time"],
        [],
    )
    assert probe("from django.utils import timezone\nnow = timezone.now()\n") == (
        ["import django.utils.timezone", ".now"],
        [],
    )
    assert probe("from datetime import date\nday = date.today()\n")[0] == [".today"]
    assert probe('SQL = "SELECT CURRENT_DATE"\n')[0] == ["SQL current_date"]
    assert probe("import datetime\nlook_at = datetime.time(15)\n") == ([], [])
    assert probe("def wait(now, today):\n    return now.date() - today\n") == ([], [])
    assert probe("from temporalio import workflow\n")[1] == [
        "temporalio",
        "temporalio.workflow",
    ]
    assert probe("from agents.follow_temporal import Follower\n")[1] == [
        "agents.follow_temporal",
        "agents.follow_temporal.Follower",
    ]
