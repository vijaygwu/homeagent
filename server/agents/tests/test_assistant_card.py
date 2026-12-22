"""The Homeowner assistant's card on the Agents page
(docs/specs/m4-3-homeowner-assistant.md, "The Agents page"; work rules 3, 5,
6 and 7): the seventh item of GET /api/agent-records.

The card counts from stored rows: the answers that wait for a person, those
the assistant posted alone, those a person approved, those a person
rejected, the questions that needed a person, and the answers after which
the owner asked for one. It holds no rate and no figure of an eval. Every
test is rolled back. Every name and text is made up.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.bootstrap import create_company
from actions.models import Agent, Proposal
from actions.tests.world import World, build_world, table_counts, table_rows
from agents.api import RECORD_AGENT_NAMES, RECORD_KINDS, AgentRecordOut, agent_records
from agents.homeowner_assistant import AGENT_NAME
from agents.tests.assistant_runs_support import (
    AGENT,
    KIND,
    NOT_IN_A_STEP,
    AssistantDesk,
    Read,
    build_assistant_desk,
)
from assistant.models import AssistantReading, PersonAsked
from conftest import PASSWORD, ApiClient, TwoCompanies
from tenancy.context import set_company

RECORDS = "/api/agent-records"
# The six counts the spec names, and those that are null for this agent.
ITS_OWN = (
    "waiting",
    "as_proposed",
    "rejected",
    "needs_person",
    "posted_alone",
    "person_asked",
)
NOT_ITS = (
    "changed",
    "then_by_hand",
    "then_set_aside",
    "read",
    "nothing_found",
    "closings_waiting",
    "closings_as_proposed",
    "closings_rejected",
)
NOTHING: dict[str, int | None] = {
    **dict.fromkeys(ITS_OWN, 0),
    **dict.fromkeys(NOT_ITS),
}
# What one call of `rows_in_every_fate` adds, each another number than every
# other, so that one read in another's place is seen.
MADE: dict[str, int | None] = {
    **NOTHING,
    # One that waits alone, and one beside an answer a person posted.
    "waiting": 2,
    # Four a person approved.
    "as_proposed": 4,
    # Three a person rejected: one left, one replied to, and one whose
    # question a person had answered with a post of their own.
    "rejected": 3,
    # Five questions that needed a person, of which one is closed.
    "needs_person": 5,
    # Six posted with no person between.
    "posted_alone": 6,
    # After two of the approved answers and five of those posted alone.
    "person_asked": 2 + 5,
}


def rows_in_every_fate(desk: AssistantDesk) -> dict[str, Read]:
    """Readings in every way the card tells apart. What it adds is MADE. It
    returns two that a test decides later."""
    waits, beside = desk.drafted(), desk.drafted()
    desk.post_by_hand(beside)
    for place in range(4):
        approved = desk.approve(desk.drafted())
        if place < 2:
            desk.ask_for_a_person(approved)
    desk.reject(desk.drafted())
    replied = desk.drafted()
    desk.reply(replied)
    desk.reject(replied)
    with_new_figures = desk.drafted()
    desk.post_by_hand(with_new_figures)
    desk.reject(with_new_figures)
    for _ in range(4):
        desk.stopped()
    desk.close(desk.stopped(disposition="refused", codes=[]))
    for place in range(6):
        alone = desk.posted_alone()
        if place < 5:
            desk.ask_for_a_person(alone)

    # In no count: a question nothing has read, and a proposal of an answer
    # that no reading names.
    desk.question()
    assert waits.proposal_id is not None
    desk.world.propose(
        "post_assistant_answer",
        Proposal.objects.get(pk=waits.proposal_id).payload,
    )
    return {"waits": waits, "beside": beside}


def counted_row_by_row() -> dict[str, int | None]:
    """The card of the company that is set, counted here one row at a time,
    with none of the reading's statements."""
    statuses: dict[UUID, str] = dict(Proposal.objects.values_list("id", "status"))
    pressed = set(PersonAsked.objects.values_list("question_id", flat=True))
    names = {"pending": "waiting", "approved": "as_proposed", "rejected": "rejected"}
    found: list[str] = []
    for reading in AssistantReading.objects.all():
        if reading.proposal_id is not None:
            found.append(names[statuses[reading.proposal_id]])
        else:
            found.append(
                "posted_alone" if reading.outcome == "answered" else reading.outcome
            )
        if reading.question_id in pressed:
            found.append("person_asked")
    return {**NOTHING, **{name: found.count(name) for name in ITS_OWN}}


def card(client: ApiClient) -> dict[str, Any]:
    """The seventh item, named by the runner's own name."""
    response = client.get(RECORDS)
    assert response.status_code == 200, response.content
    items = response.json()["items"]
    assert len(items) == 9
    item: dict[str, Any] = items[6]
    assert (item.pop("kind"), item.pop("name")) == (KIND, AGENT)
    return item


@pytest.mark.django_db
def test_the_cards_counts_are_the_rows(world: World) -> None:
    """protects=the spec's "The Agents page" and work rules 3 and 5: the
    card says what became of the assistant's answers and how many questions
    needed a person, exactly as the stored rows hold it;
    fails_when=a count is not the one written out here or not the one this
    test works out from the rows; a proposal beside an answer a person
    posted is no longer counted as waiting; one rejected after a person
    posted or replied is counted as approved; an answer after which the
    owner asked for a person leaves its own count, or is not in the one of
    those; a proposal no reading names, or a question nothing read, is
    counted; a count that is not this agent's is a number, or one that is
    is null; the item holds another name, as a rate would be; another
    agent's card moves; or the card does not follow a decision;
    no_claim=the readings are logged as the runner logs them: nothing is
    said of what a model read. An answer posted alone is written as a row,
    since no command posts one for an agent today.
    """
    client = world.client("read_only")
    assert card(client) == NOTHING == counted_row_by_row()
    assert set(AgentRecordOut.model_fields) == {"kind", "name", *ITS_OWN, *NOT_ITS}
    before = client.get(RECORDS).json()["items"]
    desk = build_assistant_desk(world)

    later = rows_in_every_fate(desk)

    assert counted_row_by_row() == MADE
    assert card(client) == MADE
    after = client.get(RECORDS).json()["items"]
    assert after[:6] == before[:6]
    assert after[7:] == before[7:]
    set_company(world.company.id)
    assert agent_records() == after
    for word in NOT_IN_A_STEP:
        assert word not in str(after), word

    desk.approve(later["waits"])
    desk.reject(later["beside"])
    desk.ask_for_a_person(later["waits"])
    decided = {
        **MADE,
        "waiting": 0,
        "as_proposed": 5,
        "rejected": 4,
        "person_asked": 8,
    }
    assert card(client) == decided
    set_company(world.company.id)
    assert counted_row_by_row() == decided


@pytest.mark.django_db
def test_the_card_is_the_seventh_fenced_and_asks_once(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=work rules 1, 3, 6 and 7: the card stands seventh, named before
    the assistant has run in a company; a company reads its own rows; and
    the reading sends one statement for this card, whatever the number of
    rows, and writes nothing;
    fails_when=the kind is not the seventh of `RECORD_KINDS`, or its name not
    the runner's; a company with no row reads anything but noughts and the
    nulls, or one company's rows are in the other's counts; the number of
    statements grows with the rows; the statement reads a question, an
    answer or an audit entry; or a row is left behind;
    no_claim=how long the statement takes on more rows than these.
    """
    assert RECORD_KINDS[6] == KIND and len(RECORD_KINDS) == 9
    assert RECORD_AGENT_NAMES[KIND] == AGENT_NAME == AGENT
    other = build_world(two_companies.b)
    email = f"bare-{uuid4().hex[:12]}@example.com"
    create_company("Bare Company", email, PASSWORD)
    bare = ApiClient()
    assert bare.login(email).status_code == 200
    assert card(bare) == NOTHING

    desk = build_assistant_desk(world)
    rows_in_every_fate(desk)
    assert not Agent.objects.filter(name=AGENT).exists()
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
    for table in ('"assistant_answer"', '"text"', "audit_entry"):
        assert table not in counted, table
    rows_in_every_fate(desk)
    rows_in_every_fate(desk)
    more, of_agent = asked()
    assert (more, len(of_agent)) == (every, 1)
    assert card(client)["waiting"] == 3 * 2
