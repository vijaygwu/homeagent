"""The Onboarding agent's card on the Agents page
(docs/specs/m5-1-association-onboarding.md): the ninth item of GET
/api/agent-records.

The card counts from stored rows: the groups of rules that wait, those a
person confirmed, those that were dismissed, the requests that needed a
person and those that were read. It holds no rate and no figure of an eval.
Every test is rolled back. Every name and text is made up.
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
from agents.onboarding import AGENT_NAME
from conftest import PASSWORD, ApiClient, TwoCompanies
from onboarding.models import SheetReading
from onboarding.tests.support import (
    Commons,
    approve,
    asked,
    new_commons,
    proposals_of,
    reading_of,
    reject,
    set_level,
)
from tenancy.context import set_company

KIND = "sheet_reading"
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
# What one call of `sheets_in_every_fate` adds: of the five groups of one
# reading two are confirmed, one is dismissed and two wait, and three
# requests of other associations needed a person.
MADE = {
    **NOTHING,
    "waiting": 2,
    "as_proposed": 2,
    "rejected": 1,
    "needs_person": 3,
    "read": 1,
}


def sheets_in_every_fate(world: World, label: str) -> SheetReading:
    """Readings in every way the card tells apart. What it adds is MADE. It
    returns the one that was read."""
    manager = world.actors["manager"]
    for number in range(3):
        stopped = new_commons(world.admin, f"{label} {number}")
        set_level(world.admin, stopped.association_id, "off")
        asked(manager, stopped.association_id)
    commons: Commons = new_commons(world.admin, label)
    reading = reading_of(asked(manager, commons.association_id))
    first, second, third, *_ = proposals_of(reading).values()
    approve(manager, first)
    approve(manager, second)
    reject(manager, third)
    return reading


def counted_row_by_row() -> dict[str, int | None]:
    """The card of the company that is set, counted here one row at a time,
    with none of the reading's statements."""
    statuses = {str(one.id): one.status for one in Proposal.objects.all()}
    names = {"pending": "waiting", "approved": "as_proposed", "rejected": "rejected"}
    found: list[str] = []
    for reading in SheetReading.objects.all():
        found.append(reading.outcome)
        found += [names[statuses[one]] for one in reading.proposals.values()]
    return {**NOTHING, **{name: found.count(name) for name in ITS_OWN}}


def card(client: ApiClient) -> dict[str, Any]:
    """The ninth and last item, named by the runner's own name."""
    response = client.get(RECORDS)
    assert response.status_code == 200, response.content
    items = response.json()["items"]
    assert len(items) == 9
    item: dict[str, Any] = items[8]
    assert (item.pop("kind"), item.pop("name")) == (KIND, AGENT_NAME)
    return item


@pytest.mark.django_db
def test_the_cards_counts_are_the_rows(world: World) -> None:
    """protects=work rules 2 and 5: the card says what became of the groups
    of rules the agent proposed, how many requests were read and how many
    needed a person, exactly as the stored rows hold it;
    fails_when=a count is not the one written out here or not the one this
    test works out from the rows; a count that is not this agent's is a
    number, or one that is is null; another agent's card moves; or the card
    does not follow a decision;
    no_claim=the readings are the stand-in's: nothing is said of what a
    model reads.
    """
    client = world.client("read_only")
    assert card(client) == NOTHING == counted_row_by_row()
    assert set(AgentRecordOut.model_fields) == {"kind", "name", *ITS_OWN, *NOT_ITS}
    before = client.get(RECORDS).json()["items"]
    set_company(world.company.id)

    reading = sheets_in_every_fate(world, "Card Commons")

    assert counted_row_by_row() == MADE
    assert card(client) == MADE
    after = client.get(RECORDS).json()["items"]
    assert after[:8] == before[:8]
    set_company(world.company.id)
    assert agent_records() == after
    waits = [p for p in proposals_of(reading).values() if p.status == "pending"]
    approve(world.actors["manager"], waits[0])
    decided = {**MADE, "waiting": 1, "as_proposed": 3}
    assert card(client) == decided
    set_company(world.company.id)
    assert counted_row_by_row() == decided


@pytest.mark.django_db
def test_the_card_is_the_ninth_fenced_and_asks_twice(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=work rules 1, 3, 6 and 7 of the Agents page: the card stands
    last, named before the agent has run in a company; a company reads its
    own rows; and the reading sends two statements for this card, whatever
    the number of rows, and writes nothing;
    fails_when=the kind is not the ninth of `RECORD_KINDS`, or its name not
    the runner's; a company with no row reads anything but noughts and the
    nulls, or one company's rows are in the other's counts; the number of
    statements grows with the rows; a statement reads a sentence or an audit
    entry; or a row is left behind;
    no_claim=how long the statements take on more rows than these.
    """
    assert RECORD_KINDS[8] == KIND and len(RECORD_KINDS) == 9
    assert RECORD_AGENT_NAMES[KIND] == AGENT_NAME == "Onboarding agent"
    other = build_world(two_companies.b)
    email = f"bare-{uuid4().hex[:12]}@example.com"
    create_company("Bare Company", email, PASSWORD)
    bare = ApiClient()
    assert bare.login(email).status_code == 200
    assert card(bare) == NOTHING

    set_company(world.company.id)
    sheets_in_every_fate(world, "Fence Commons")
    client = world.client("manager")
    assert card(client) == MADE
    assert card(other.client("admin")) == NOTHING

    set_company(world.company.id)
    counts, rows = table_counts(), table_rows()

    def statements() -> tuple[int, list[str]]:
        with CaptureQueriesContext(connection) as captured:
            card(client)
        sent = [entry["sql"] for entry in captured.captured_queries]
        return len(sent), [sql for sql in sent if KIND in sql]

    every, of_agent = statements()
    assert len(of_agent) == 2
    set_company(world.company.id)
    assert (table_counts(), table_rows()) == (counts, rows)
    for sql in of_agent:
        for name in ("stood", "dropped", "association_rule", "audit_entry"):
            assert name not in sql, name
    sheets_in_every_fate(world, "More Commons")
    more, of_agent = statements()
    assert (more, len(of_agent)) == (every, 2)
    assert card(client)["waiting"] == 4
