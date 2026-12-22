"""The Inspection agent's card on the Agents page
(docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages", the
bullet **On the Agents page**; acceptance criterion 16, its server part;
work rules 3, 5, 6 and 7): the fifth item of GET /api/agent-records.

The card counts what the agent did and what people decided, from stored
rows alone: the photographs it read, those on which it found nothing and
those it handed to a person, the findings its readings proposed by what
became of each, and the closings its runner proposed by what became of
each. Here each count is held to rows these tests store and count again by
themselves, row by row.

The rows are made as the runner logs them, through the commands; the last
test's are made by the runner itself, with a scripted model. Every test is
rolled back. Every name is made up, every day is a fixed day, and a
picture is a drawing of this project's code or bytes `png()` of the
inspections' test support writes out.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.bootstrap import create_company
from actions.models import Agent, Proposal
from actions.tests.world import ROLES, World, build_world, table_counts, table_rows
from agents.api import RECORD_AGENT_NAMES, RECORD_KINDS, AgentRecordOut, agent_records
from agents.inspection import AGENT_NAME, propose_closings
from agents.tests.inspection_support import (
    ScriptedInspectionModel,
    answer,
    build_walk,
    declines,
    found,
    scene,
)
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, TwoCompanies, executed
from inspections.models import (
    PhotographReading,
    PhotographReadingProposal,
    ViolationClosingProposal,
)
from inspections.tests.readings_support import (
    approved,
    log_closing,
    log_reading,
    propose_closing,
    propose_finding,
    read_with_findings,
    rejected,
    second_agent,
)
from inspections.tests.support import (
    LAWN,
    VEHICLES,
    WITHDRAW,
    added,
    close_as_withdrawn,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from tenancy.context import set_company

RECORDS = "/api/agent-records"
KIND = "photograph_reading"
FEBRUARY, MARCH = "2025-02-12", "2025-03-12"
# The fourteen counts of an item, written out here, in the order of the
# card's rows, and the five of them that are this agent's alone.
COUNTS = (
    "waiting",
    "as_proposed",
    "changed",
    "rejected",
    "needs_person",
    "then_by_hand",
    "then_set_aside",
    "read",
    "nothing_found",
    "closings_waiting",
    "closings_as_proposed",
    "closings_rejected",
    "posted_alone",
    "person_asked",
)
ITS_OWN = COUNTS[7:12]
ITEM_NAMES = ["kind", "name", *COUNTS]
# The card with no row: noughts, and null for the three counts its record
# cannot tell apart or has no place for and for the two of the Homeowner
# assistant's card.
NOTHING: dict[str, int | None] = {
    "waiting": 0,
    "as_proposed": 0,
    "changed": None,
    "rejected": 0,
    "needs_person": 0,
    "then_by_hand": None,
    "then_set_aside": None,
    "read": 0,
    "nothing_found": 0,
    "closings_waiting": 0,
    "closings_as_proposed": 0,
    "closings_rejected": 0,
    "posted_alone": None,
    "person_asked": None,
}
# What one call of `rows_in_every_state` adds to the card, written out
# beside the rows it makes. Each count is another number than every other
# of its group, so that one read in another's place is seen.
MADE: dict[str, int | None] = {
    # Findings its readings proposed. Four wait: one alone, two of one
    # reading, and the one a blocked reading proposed first. Two were
    # approved, one of them taken back since. Three were rejected.
    "waiting": 4,
    "as_proposed": 2,
    "changed": None,
    "rejected": 3,
    # Photographs handed to a person: two covered, one with a number that
    # is not the home's, and the blocked one.
    "needs_person": 5,
    "then_by_hand": None,
    "then_set_aside": None,
    # Nineteen readings: eight that found nothing, five that were handed
    # over and six that proposed.
    "read": 19,
    "nothing_found": 8,
    # Closings its runner proposed: three wait, two were approved and one
    # was rejected.
    "closings_waiting": 3,
    "closings_as_proposed": 2,
    "closings_rejected": 1,
    "posted_alone": None,
    "person_asked": None,
}


def records(client: ApiClient) -> list[dict[str, Any]]:
    """The reading, which must answer 200 with one item for each of the
    nine kinds, each with its sixteen names in their order."""
    response = client.get(RECORDS)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items"}
    items: list[dict[str, Any]] = body["items"]
    assert [item["kind"] for item in items] == [
        "invoice_coding",
        "questionnaire_draft",
        "board_report_draft",
        "close_preparation",
        "photograph_reading",
        "owner_reply_draft",
        "assistant_reading",
        "architectural_reading",
        "sheet_reading",
    ]
    for item in items:
        assert list(item) == ITEM_NAMES, item
    return items


def card(client: ApiClient) -> dict[str, Any]:
    """The Inspection agent's item, the fifth, which must be named by the
    runner's own name for its agent. The sixth is the Owner reply agent's
    (docs/specs/m4-2-2-owner-reply-agent.md), which
    `test_owner_reply_card.py` holds."""
    item = records(client)[4]
    assert (item["kind"], item["name"]) == (KIND, "Inspection agent")
    return {count: item[count] for count in COUNTS}


def _photograph(world: World, round_id: UUID, unit_id: UUID | None = None) -> UUID:
    """A photograph of a home in a round, of a new home unless one is
    given, added by the system actor. Each is a file of its own."""
    return added(
        system(world),
        round_id,
        unit_id or world.fresh_unit(),
        png(tail=str(world.number()).encode()),
    )


def _withdraw(world: World, photograph_id: UUID) -> None:
    executed(
        WITHDRAW,
        {"photograph_id": str(photograph_id), "why": "Of another home."},
        system(world),
    )


def rows_in_every_state(world: World, february: UUID, march: UUID) -> UUID:
    """Give the world's company readings, findings and closings in every
    state the card tells apart, and what the card must leave out. What it
    adds to the card is MADE. It can be called again, with the same two
    rounds. It returns a photograph that was handed to a person and that
    nothing keeps from being withdrawn."""
    # Two photographs on which the agent found nothing.
    clean = [_photograph(world, march) for _ in range(2)]
    for photograph_id in clean:
        log_reading(world, photograph_id, "read_nothing")
    # Four handed to a person: three covered, and one whose number is not
    # the home's.
    covered = [_photograph(world, march) for _ in range(3)]
    for photograph_id in covered:
        log_reading(world, photograph_id, "declined")
    log_reading(world, _photograph(world, march), "wrong_number", number_seen="77")
    # Six readings that proposed. One finding waits.
    read_with_findings(world, _photograph(world, march))
    # Two findings of one reading: the lawn's approved, the vehicles'
    # rejected.
    _, both = read_with_findings(world, _photograph(world, march), (LAWN, VEHICLES))
    approved(world, both[LAWN])
    rejected(world, both[VEHICLES])
    # One approved, and its violation then closed as withdrawn: the card
    # counts what a person decided on the proposal.
    _, taken_back = read_with_findings(world, _photograph(world, march))
    close_as_withdrawn(world, approved(world, taken_back[LAWN])["violation_id"])
    # Two rejected, each its reading's only one.
    for _ in range(2):
        _, turned_down = read_with_findings(world, _photograph(world, march))
        rejected(world, turned_down[LAWN])
    # Two findings of one reading, and both wait.
    read_with_findings(world, _photograph(world, march), (LAWN, VEHICLES))
    # A reading that was blocked after its first finding was proposed: the
    # photograph is a person's, and the finding waits.
    blocked = _photograph(world, march)
    log_reading(
        world,
        blocked,
        "blocked",
        reason="blocked_off",
        proposals=[{"kind": LAWN, "proposal_id": str(propose_finding(world, blocked))}],
    )

    # In no count: a finding another agent proposed that waits and one
    # that was rejected, and a finding of the readings' own agent that no
    # reading names.
    other = second_agent(world, f"Borrowed Agent {world.number()}")
    propose_finding(world, _photograph(world, march), agent=other)
    rejected(world, propose_finding(world, _photograph(world, march), agent=other))
    propose_finding(world, _photograph(world, march))

    # The closings. Seven violations of February, each of a home of its
    # own with a photograph of March. Six of those the agent read and
    # found nothing on, six more readings that found nothing, and the
    # runner proposed and logged a closing from each: three wait, two were
    # approved, one was rejected. The seventh closing is another agent's,
    # by a plain call, from a photograph nobody read, and no row of the
    # runner's names it: it is in no count.
    for state in ("waits", "waits", "waits", "approved", "approved", "rejected", None):
        home = world.fresh_unit()
        violation_id = record_finding(world, _photograph(world, february, home))[
            "violation_id"
        ]
        later = _photograph(world, march, home)
        if state is None:
            propose_closing(
                world, violation_id, later, from_readings=False, agent=other
            )
            continue
        log_reading(world, later, "read_nothing")
        proposal_id = propose_closing(world, violation_id, later)
        log_closing(world, violation_id, later, proposal_id)
        if state == "approved":
            approved(world, proposal_id)
        elif state == "rejected":
            rejected(world, proposal_id)

    # A withdrawn photograph's reading still counts: one that found
    # nothing and one that was handed over are withdrawn.
    _withdraw(world, clean[0])
    _withdraw(world, covered[0])
    return covered[1]


def counted_row_by_row() -> dict[str, int | None]:
    """The card of the company that is set, counted by this test from the
    stored rows, one row at a time, with none of the reading's
    statements."""
    statuses: dict[UUID, str] = dict(Proposal.objects.values_list("id", "status"))
    place = {"pending": "waiting", "approved": "as_proposed", "rejected": "rejected"}
    counts = dict(NOTHING)

    def add(name: str) -> None:
        held = counts[name]
        assert held is not None, name
        counts[name] = held + 1

    for reading in PhotographReading.objects.all():
        add("read")
        if reading.outcome == "nothing_found":
            add("nothing_found")
        elif reading.outcome == "needs_person":
            add("needs_person")
        else:
            assert reading.outcome == "proposed"
    for finding in PhotographReadingProposal.objects.all():
        add(place[statuses[finding.proposal_id]])
    for closing in ViolationClosingProposal.objects.all():
        add(f"closings_{place[statuses[closing.proposal_id]]}")
    return counts


def _plus(held: dict[str, int | None], times: int = 1) -> dict[str, int | None]:
    """What the card must hold once `rows_in_every_state` has run that
    many times on top of what it held."""
    after: dict[str, int | None] = {}
    for count in COUNTS:
        before, made = held[count], MADE[count]
        assert (before is None) == (made is None), count
        after[count] = None if before is None or made is None else before + times * made
    return after


# --- The counts -----------------------------------------------------------------------


@pytest.mark.django_db
def test_the_cards_counts_are_the_rows(world: World) -> None:
    """protects=acceptance criterion 16 and work rules 3 and 5: the
    Inspection agent's card says how many photographs it read, on how many
    it found nothing and how many it handed to a person, and what became
    of the findings and of the closings it proposed, exactly as the stored
    rows hold it;
    fails_when=a count is not the one written out here, or not the one
    this test works out from the rows, one at a time: `read` is not every
    reading; `nothing_found` or `needs_person` counts readings of another
    outcome, or a blocked reading is not counted as handed over; `waiting`,
    `as_proposed` or `rejected` counts a closing, a finding another agent
    proposed, or a finding no reading names, or misses a finding of a
    reading that proposed two or of a blocked one; an approved finding
    that was taken back since is not counted as approved; a
    `closings_` count counts a finding, a closing another agent proposed,
    or is read in another's place; `changed`, `then_by_hand` or
    `then_set_aside` is a number; a withdrawn photograph's reading leaves
    the card; one of the five counts of this card is a number for another
    agent; or another agent's card moves with these rows;
    no_claim=the readings are logged as the runner logs them, by the
    system actor, for the fixture's agent: nothing is said of what a model
    read. The card holds no rate, no percentage and no figure of an eval,
    and none is looked for beyond its sixteen names.
    """
    company = world.company
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    february, march = start_round(world, FEBRUARY), start_round(world, MARCH)
    client = world.client("read_only")
    before = records(client)
    # The fixture holds no reading: noughts, and the five nulls.
    assert card(client) == NOTHING == counted_row_by_row()
    assert list(AgentRecordOut.model_fields) == ITEM_NAMES
    set_company(company.id)

    handed_over = rows_in_every_state(world, february, march)

    assert counted_row_by_row() == MADE
    assert card(client) == MADE
    after = records(client)
    assert after[4] == {"kind": KIND, "name": "Inspection agent", **MADE}
    # The eight other agents' cards are as they were, and hold none of the
    # five counts of this one, but for `read`, which the Architectural
    # request agent's and the Onboarding agent's cards have too and is a
    # nought here.
    assert after[:4] == before[:4]
    assert after[5:] == before[5:]
    for item in (*after[:4], *after[5:]):
        for count in ITS_OWN:
            shared = count == "read" and item["kind"] in (
                "architectural_reading",
                "sheet_reading",
            )
            assert item[count] == (0 if shared else None), (item["kind"], count)
    # The function is the endpoint's, with nothing between them.
    set_company(company.id)
    assert agent_records() == after

    # What the counts add up to: every reading found nothing, was handed
    # over or proposed, and every finding a reading names is counted once.
    readings = PhotographReading.objects.count()
    proposed = PhotographReading.objects.filter(outcome="proposed").count()
    assert (readings, proposed) == (19, 6)
    assert MADE["read"] == readings == 8 + 5 + proposed
    named = PhotographReadingProposal.objects.count()
    assert named == 4 + 2 + 3
    assert ViolationClosingProposal.objects.count() == 3 + 2 + 1
    # Proposals that are in no count: three findings and a closing.
    counted = set(
        PhotographReadingProposal.objects.values_list("proposal_id", flat=True)
    ) | set(ViolationClosingProposal.objects.values_list("proposal_id", flat=True))
    left_out = Proposal.objects.filter(
        command_name__in=("record_inspection_finding", "close_violation")
    ).exclude(pk__in=counted)
    assert sorted(left_out.values_list("command_name", "status")) == [
        ("close_violation", "pending"),
        ("record_inspection_finding", "pending"),
        ("record_inspection_finding", "pending"),
        ("record_inspection_finding", "rejected"),
    ]

    # One more photograph is withdrawn, after the card was read: the card
    # counts what the agent did, and stays.
    _withdraw(world, handed_over)
    assert card(client) == MADE
    # A second time over: every count doubles.
    set_company(company.id)
    rows_in_every_state(world, february, march)
    assert card(client) == _plus(MADE) == counted_row_by_row()


# --- The name, the fence and the statements -------------------------------------------


def _asked(read: Callable[[], Any]) -> tuple[list[str], list[str]]:
    """Every statement one reading sends, and those of them that name a
    table of the Inspection agent."""
    with CaptureQueriesContext(connection) as captured:
        read()
    statements = [entry["sql"] for entry in captured.captured_queries]
    tables = ("photograph_reading", "violation_closing_proposal")
    return statements, [
        sql for sql in statements if any(table in sql for table in tables)
    ]


@pytest.mark.django_db
def test_the_card_is_named_fenced_and_asks_three_times(
    world: World, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=acceptance criterion 16 and work rules 1, 3, 6 and 7: the
    card is named by the runner's own name before the agent has run in a
    company, a company reads its own rows alone, every staff member reads
    the card and the reading writes nothing, and it asks the database a
    fixed number of times for this card;
    fails_when=the card's kind is not the fifth of `RECORD_KINDS`; its name
    is not the runner's own, in a company with readings, in one whose
    readings were logged for another agent, or in one with no row; a
    company with no row reads anything but noughts and the five nulls; a
    reading, a finding or a closing of one company is in a count of the
    other; the reading sends another number than three statements that
    name a table of this agent, one for each of the readings, the findings
    its readings name and the closings its runner logged, or another
    number for three times the rows; a role is answered anything but 200,
    or no session anything but 401; or the reading changes a row other
    than the session's, takes a lock, or leaves another row or another
    audit entry behind;
    no_claim=how long a statement takes on more rows than these. That the
    whole reading sends at most fourteen statements that name a table of an
    agent or `proposal` is held by `test_records_api.py`, with the four
    agents' rows before this one's.
    """
    company = world.company
    other = build_world(two_companies.b)
    record_rule(other, LAWN)
    set_company(company.id)
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    february, march = start_round(world, FEBRUARY), start_round(world, MARCH)
    client, theirs = world.client("manager"), other.client("admin")

    # The names.
    assert RECORD_KINDS[4] == KIND
    assert len(RECORD_KINDS) == 9
    assert RECORD_AGENT_NAMES[KIND] == AGENT_NAME == "Inspection agent"
    # A company made by `create_company` alone: the card is there, named,
    # with noughts and the five nulls.
    email = f"bare-{uuid4().hex[:12]}@example.com"
    create_company("Bare Company", email, PASSWORD)
    bare = ApiClient()
    assert bare.login(email).status_code == 200
    assert card(bare) == NOTHING
    set_company(company.id)

    rows_in_every_state(world, february, march)
    # The readings were logged for the fixture's agent, and the company
    # has no agent of the runner's name: the card is named all the same.
    assert not Agent.objects.filter(name=AGENT_NAME).exists()
    assert card(client) == MADE

    # The fence: the other company's card holds none of these rows, and a
    # reading, a finding and a closing of its own are in none of this
    # company's counts.
    assert card(theirs) == NOTHING
    set_company(other.company.id)
    their_february, their_march = (
        start_round(other, FEBRUARY),
        start_round(other, MARCH),
    )
    log_reading(other, _photograph(other, their_march), "declined")
    read_with_findings(other, _photograph(other, their_march))
    home = other.fresh_unit()
    violation_id = record_finding(other, _photograph(other, their_february, home))[
        "violation_id"
    ]
    later = _photograph(other, their_march, home)
    log_reading(other, later, "read_nothing")
    log_closing(other, violation_id, later, propose_closing(other, violation_id, later))
    assert card(theirs) == {
        **NOTHING,
        "read": 3,
        "nothing_found": 1,
        "needs_person": 1,
        "waiting": 1,
        "closings_waiting": 1,
    }
    assert card(client) == MADE

    # Every role reads the card, and nobody without a session.
    assert api_client.get(RECORDS).status_code == 401
    clients = {role: world.client(role) for role in ROLES}
    set_company(company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()
    statements: list[str] = []
    for role, as_role in clients.items():
        with CaptureQueriesContext(connection) as captured:
            assert card(as_role) == MADE, role
        statements += [entry["sql"] for entry in captured.captured_queries]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    set_company(company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries

    # The statements, for these rows: three name a table of this agent.
    def read() -> dict[str, Any]:
        return card(client)

    every, of_agent = _asked(read)
    set_company(company.id)
    assert _asked(agent_records)[1] == of_agent
    assert len(of_agent) == 3
    (readings,) = [sql for sql in of_agent if 'FROM "photograph_reading" ' in sql]
    (findings,) = [
        sql for sql in of_agent if 'FROM "photograph_reading_proposal"' in sql
    ]
    (closings,) = [
        sql for sql in of_agent if 'FROM "violation_closing_proposal"' in sql
    ]
    assert len({readings, findings, closings}) == 3
    assert "proposal" not in readings
    for counted in (findings, closings):
        assert 'JOIN "proposal"' in counted
    # None of the three reads a photograph, a withdrawal or an audit entry.
    for sql in of_agent:
        for table in ("inspection_photograph", "audit_entry"):
            assert table not in sql, table

    # Three times as many rows: the same number of statements.
    rows_in_every_state(world, february, march)
    rows_in_every_state(world, february, march)
    more_every, more_of_agent = _asked(read)
    assert len(more_of_agent) == len(of_agent) == 3
    assert len(more_every) == len(every)
    set_company(company.id)
    assert card(client) == _plus(MADE, times=2) == counted_row_by_row()


# --- The runner's own rows ------------------------------------------------------------


@pytest.mark.django_db
def test_the_card_counts_what_the_runner_itself_wrote() -> None:
    """protects=acceptance criterion 16: the card follows the runner: a
    photograph it read, a finding it proposed and a closing it proposed
    are each on the card as soon as they are written, and move as a person
    decides them;
    fails_when=after the runner read four photographs, one clean, one with
    two findings, one it handed over and the later photograph of a home
    with a violation, and proposed that violation's closing, the card is
    not the one written out here, or does not follow when a person
    approves a finding, rejects the other and approves the closing;
    no_claim=the runner's own fixture, with a scripted model; nothing is
    said of what a model read.
    """
    walk = build_walk()
    # The fixture's home: a violation of February, by a person, and its
    # photograph of March, which the agent reads and finds nothing on.
    violation_id = executed(
        "record_inspection_finding",
        {
            "photograph_id": str(walk.taylor.first_photograph),
            "kind": LAWN,
            "observation": "The front lawn has not been mowed.",
        },
        walk.admin,
    )["violation_id"]
    photographs = {
        number: walk.photograph(
            unit_id=walk.home(f"0{number}", f"{number} Ashlee Grove"),
            shown=scene(number=str(number)),
        )
        for number in (971, 972, 973)
    }
    client = ApiClient()
    assert client.login("admin@example.com").status_code == 200
    assert card(client) == NOTHING

    done = [
        *walk.read(ScriptedInspectionModel(answer()), walk.taylor.second_photograph),
        *walk.read(
            ScriptedInspectionModel(answer(number_seen="971")), photographs[971]
        ),
        *walk.read(
            ScriptedInspectionModel(
                answer(number_seen="972", found=[found(LAWN), found(VEHICLES)])
            ),
            photographs[972],
        ),
        *walk.read(ScriptedInspectionModel(declines()), photographs[973]),
    ]
    assert [one.disposition for one in done] == [
        "read_nothing",
        "read_nothing",
        "read_findings",
        "declined",
    ]
    assert card(client) == {
        **NOTHING,
        "read": 4,
        "nothing_found": 2,
        "needs_person": 1,
        "waiting": 2,
    }
    closings = [one for one in propose_closings(walk.company_id) if one.proposal_id]
    set_company(walk.company_id)
    (closing,) = closings
    assert (closing.state, closing.violation_id) == ("proposed", UUID(violation_id))
    assert card(client) == {
        **NOTHING,
        "read": 4,
        "nothing_found": 2,
        "needs_person": 1,
        "waiting": 2,
        "closings_waiting": 1,
    }

    # A person approves the lawn's finding, rejects the vehicles' and
    # approves the closing.
    set_company(walk.company_id)
    lawn, vehicles = done[2].proposal_ids
    kinds = {
        proposal.id: proposal.payload["kind"]
        for proposal in Proposal.objects.filter(pk__in=[lawn, vehicles])
    }
    assert (kinds[lawn], kinds[vehicles]) == (LAWN, VEHICLES)
    executed("approve_proposal", {"proposal_id": str(lawn)}, walk.admin)
    executed("reject_proposal", {"proposal_id": str(vehicles)}, walk.admin)
    executed("approve_proposal", {"proposal_id": str(closing.proposal_id)}, walk.admin)
    assert card(client) == {
        **NOTHING,
        "read": 4,
        "nothing_found": 2,
        "needs_person": 1,
        "as_proposed": 1,
        "rejected": 1,
        "closings_as_proposed": 1,
    }
    # The agent of the runner's name is the company's, made by the runner.
    set_company(walk.company_id)
    assert Agent.objects.filter(name=AGENT_NAME).count() == 1
