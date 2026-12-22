"""The Architectural request agent's card on the Agents page
(docs/specs/m4-8-architectural-request-agent.md, "The table, the command and
the readings"; work rules 3, 5, 6 and 7): the eighth item of GET
/api/agent-records.

The card counts from stored rows: the proposed days that wait, those a
person approved, those that were rejected, the requests that needed a person
and those that were read. It holds no rate and no figure of an eval. Every
test is rolled back. Every name and text is made up.
"""

from typing import Any
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.bootstrap import create_company
from actions.models import Proposal
from actions.tests.world import World, build_world, table_counts, table_rows
from agents.api import RECORD_AGENT_NAMES, RECORD_KINDS, AgentRecordOut, agent_records
from agents.architectural_request import AGENT_NAME
from agents.tests.architectural_runs_support import (
    AGENT,
    KIND,
    NOT_IN_A_STEP,
    ArchitecturalDesk,
    Read,
    build_architectural_desk,
)
from architectural.models import ArchitecturalReading
from architectural.tests.support import DAY, day
from conftest import PASSWORD, ApiClient, TwoCompanies
from tenancy.context import set_company

RECORDS = "/api/agent-records"
# The five counts of this agent, and those that are null for it.
ITS_OWN = ("waiting", "as_proposed", "rejected", "needs_person", "read")
NOT_ITS = (
    "changed",
    "then_by_hand",
    "then_set_aside",
    "nothing_found",
    "closings_waiting",
    "closings_as_proposed",
    "closings_rejected",
    "posted_alone",
    "person_asked",
)
NOTHING: dict[str, int | None] = {
    **dict.fromkeys(ITS_OWN, 0),
    **dict.fromkeys(NOT_ITS),
}
# What one call of `rows_in_every_fate` adds, each another number than every
# other, so that one read in another's place is seen.
MADE: dict[str, int | None] = {
    **NOTHING,
    "waiting": 1,
    "as_proposed": 3,
    "rejected": 2,
    "needs_person": 4,
    # The six above that were proposed, two with no day, and one whose day a
    # person had recorded.
    "read": 6 + 2 + 1,
}


def rows_in_every_fate(desk: ArchitecturalDesk) -> Read:
    """Readings in every way the card tells apart. What it adds is MADE. It
    returns the one that waits."""
    waits = desk.with_a_day()
    for _ in range(3):
        desk.approve(desk.with_a_day())
    for _ in range(2):
        desk.reject(desk.with_a_day())
    for _ in range(4):
        desk.stopped()
    for _ in range(2):
        desk.without_a_day()
    desk.with_a_day(proposed=False)
    # In no count: a request nothing has read, and a proposal of a day that
    # no reading names.
    payload = {"request_id": str(desk.request()), "day": day(9)}
    desk.world.propose(DAY, payload)
    return waits


def counted_row_by_row() -> dict[str, int | None]:
    """The card of the company that is set, counted here one row at a time,
    with none of the reading's statements."""
    statuses = dict(Proposal.objects.values_list("id", "status"))
    names = {"pending": "waiting", "approved": "as_proposed", "rejected": "rejected"}
    found: list[str] = []
    for reading in ArchitecturalReading.objects.all():
        found.append(reading.outcome)
        if reading.proposal_id is not None:
            found.append(names[statuses[reading.proposal_id]])
    return {**NOTHING, **{name: found.count(name) for name in ITS_OWN}}


def card(client: ApiClient) -> dict[str, Any]:
    """The eighth item, named by the runner's own name."""
    response = client.get(RECORDS)
    assert response.status_code == 200, response.content
    items = response.json()["items"]
    assert len(items) == 9
    item: dict[str, Any] = items[7]
    assert (item.pop("kind"), item.pop("name")) == (KIND, AGENT)
    return item


@pytest.mark.django_db
def test_the_cards_counts_are_the_rows(world: World) -> None:
    """protects="The card" and work rules 3 and 5: the card says what became
    of the proposed days, how many requests were read and how many needed a
    person, exactly as the stored rows hold it;
    fails_when=a count is not the one written out here or not the one this
    test works out from the rows; a proposal no reading names, or a request
    nothing read, is counted; a count that is not this agent's is a number,
    or one that is is null; another agent's card moves; or the card does not
    follow a decision;
    no_claim=the readings are logged as the runner logs them: nothing is
    said of what a model read.
    """
    client = world.client("read_only")
    assert card(client) == NOTHING == counted_row_by_row()
    assert set(AgentRecordOut.model_fields) == {"kind", "name", *ITS_OWN, *NOT_ITS}
    before = client.get(RECORDS).json()["items"]
    desk = build_architectural_desk(world)

    waits = rows_in_every_fate(desk)

    assert counted_row_by_row() == MADE
    assert card(client) == MADE
    after = client.get(RECORDS).json()["items"]
    assert after[:7] == before[:7]
    assert after[8:] == before[8:]
    set_company(world.company.id)
    assert agent_records() == after
    for word in NOT_IN_A_STEP:
        assert word not in str(after), word

    desk.approve(waits)
    decided = {**MADE, "waiting": 0, "as_proposed": 4}
    assert card(client) == decided
    set_company(world.company.id)
    assert counted_row_by_row() == decided


@pytest.mark.django_db
def test_the_card_is_the_eighth_fenced_and_asks_once(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=work rules 1, 3, 6 and 7: the card stands eighth, named
    before the agent has run in a company; a company reads its own rows; and
    the reading sends one statement for this card, whatever the number of
    rows, and writes nothing;
    fails_when=the kind is not the eighth of `RECORD_KINDS`, or its name not
    the runner's; a company with no row reads anything but noughts and the
    nulls, or one company's rows are in the other's counts; the number of
    statements grows with the rows; the statement reads a request, a source
    or an audit entry; or a row is left behind;
    no_claim=how long the statement takes on more rows than these.
    """
    assert RECORD_KINDS[7] == KIND and len(RECORD_KINDS) == 9
    assert RECORD_AGENT_NAMES[KIND] == AGENT_NAME == AGENT
    other = build_world(two_companies.b)
    email = f"bare-{uuid4().hex[:12]}@example.com"
    create_company("Bare Company", email, PASSWORD)
    bare = ApiClient()
    assert bare.login(email).status_code == 200
    assert card(bare) == NOTHING

    desk = build_architectural_desk(world)
    rows_in_every_fate(desk)
    client = world.client("manager")
    assert card(client) == MADE
    assert card(other.client("admin")) == NOTHING

    set_company(world.company.id)
    counts, rows = table_counts(), table_rows()

    def asked() -> tuple[int, list[str]]:
        with CaptureQueriesContext(connection) as captured:
            card(client)
        statements = [entry["sql"] for entry in captured.captured_queries]
        return len(statements), [sql for sql in statements if KIND in sql]

    every, (counted,) = asked()
    set_company(world.company.id)
    assert (table_counts(), table_rows()) == (counts, rows)
    for name in ('"architectural_request"', "_source", "audit_entry"):
        assert name not in counted, name
    rows_in_every_fate(desk)
    rows_in_every_fate(desk)
    more, of_agent = asked()
    assert (more, len(of_agent)) == (every, 1)
    assert card(client)["waiting"] == 3
