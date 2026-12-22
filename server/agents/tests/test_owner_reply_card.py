"""The Owner reply agent's card on the Agents page
(docs/specs/m4-2-2-owner-reply-agent.md, "The Agents page"; acceptance
criterion 17, its server part; work rules 3, 5, 6 and 7): the sixth item
of GET /api/agent-records.

The card counts what became of the agent's drafts, from stored rows
alone, by the seven names every card has: the proposals that wait, those
a person approved, those a person rejected where the email holds a reply
and where it holds none, the drafts that needed a person, and of those
the emails a person then replied to and those a person then set aside.
Here each count is held to rows these tests store and count again by
themselves, row by row.

The rows are made as the runner logs them, through the commands, by
`owner_reply_runs_support.py`. Every test is rolled back. Every name,
address and text is made up.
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
from agents.owner_reply import AGENT_NAME
from agents.tests.owner_reply_runs_support import (
    NOT_IN_A_STEP,
    Draft,
    ReplyDesk,
    build_reply_desk,
)
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, TwoCompanies, executed
from correspondence.models import OwnerEmailHandling, OwnerReply, OwnerReplyDraft
from tenancy.context import set_company

RECORDS = "/api/agent-records"
KIND = "owner_reply_draft"
# The fourteen counts of an item, written out here, in the order of the
# card's rows: the seven this card holds, and the five of the Inspection
# agent's card and the two of the Homeowner assistant's, which are null for
# it.
ITS_OWN = (
    "waiting",
    "as_proposed",
    "changed",
    "rejected",
    "needs_person",
    "then_by_hand",
    "then_set_aside",
)
NOT_ITS = (
    "read",
    "nothing_found",
    "closings_waiting",
    "closings_as_proposed",
    "closings_rejected",
    "posted_alone",
    "person_asked",
)
COUNTS = (*ITS_OWN, *NOT_ITS)
ITEM_NAMES = ["kind", "name", *COUNTS]
# The card with no row: seven noughts, and null for the five counts of
# the Inspection agent's card and the two of the Homeowner assistant's.
NOTHING: dict[str, int | None] = {
    **dict.fromkeys(ITS_OWN, 0),
    **dict.fromkeys(NOT_ITS),
}
# What one call of `rows_in_every_fate` adds to the card, written out
# beside the rows it makes. Each of the seven is another number than
# every other, so that one read in another's place is seen.
MADE: dict[str, int | None] = {
    # Proposals that wait: one alone, and one beside an email a person
    # replied to by hand without deciding the draft.
    "waiting": 2,
    # One approved: finalized as drafted.
    "as_proposed": 1,
    # Rejected where the email holds a reply: two finalized with changes,
    # as the page does it, and one rejected first and replied to later.
    "changed": 3,
    # Rejected where it holds none: one rejected and left, two set aside
    # as the page does it, and one rejected first and set aside later.
    "rejected": 4,
    # Twelve drafts that needed a person. A person then replied to five
    # of their emails and set six aside, and one still waits.
    "needs_person": 12,
    "then_by_hand": 5,
    "then_set_aside": 6,
    **dict.fromkeys(NOT_ITS),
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
    """The Owner reply agent's item, the sixth, which must be named by the runner's own name for its agent."""
    item = records(client)[5]
    assert (item["kind"], item["name"]) == (KIND, "Owner reply agent")
    return {count: item[count] for count in COUNTS}


def rows_in_every_fate(desk: ReplyDesk) -> dict[str, Draft]:
    """Give the desk's company drafts in every fate the card tells apart,
    and what the card must leave out. What it adds to the card is MADE.
    It can be called again. It returns three drafts a test decides
    later: the proposal that waits alone, the one that waits beside a
    finished email, and the draft that needed a person and still
    waits."""
    # Proposals that wait.
    waits = desk.drafted()
    beside = desk.drafted()
    desk.reply_by_hand(beside.email_id, "accountant")
    # Approved.
    desk.approve(desk.drafted(), "manager")
    # Rejected where the email holds a reply.
    for _ in range(2):
        desk.with_changes(desk.drafted(), "manager")
    later = desk.drafted()
    desk.reject(later, "accountant")
    desk.reply_by_hand(later.email_id, "manager")
    # Rejected where it holds none.
    desk.reject(desk.drafted(), "accountant")
    for _ in range(2):
        desk.drafted_then_aside(desk.drafted(), "manager")
    left = desk.drafted()
    desk.reject(left, "manager")
    desk.aside(left.email_id, "accountant")
    # Drafts that needed a person, and what a person then did.
    for _ in range(5):
        desk.reply_by_hand(desk.stopped().email_id, "manager")
    for _ in range(6):
        desk.aside(
            desk.stopped(
                disposition="refused", reason="the model declined to answer"
            ).email_id,
            "accountant",
        )
    still = desk.stopped(
        disposition="tag_in_text",
        reason="the email holds a line that is never sent",
        sections_sent=0,
    )

    # In no count: a proposal of a reply that another agent made and no
    # draft names, one that waits and one a person rejected; an email a
    # person replied to and one a person set aside, with no draft; and an
    # email nobody has touched.
    world = desk.world
    other = build_reply_desk(world, f"Borrowed Agent {world.number()}")
    desk.propose(desk.email(), [desk.a_section_part()], agent=other.agent)
    turned_down = desk.propose(desk.email(), [desk.a_section_part()], agent=other.agent)
    executed(
        "reject_proposal", {"proposal_id": str(turned_down)}, world.actors["manager"]
    )
    desk.reply_by_hand(desk.email(), "manager")
    desk.aside(desk.email(), "manager")
    desk.email()
    return {"waits": waits, "beside": beside, "still": still}


def counted_row_by_row() -> dict[str, int | None]:
    """The card of the company that is set, counted by this test from the
    stored rows, one row at a time, with none of the reading's
    statements. Whether an email holds a reply is read from the replies'
    own table."""
    statuses: dict[UUID, str] = dict(Proposal.objects.values_list("id", "status"))
    did: dict[UUID, str] = dict(
        OwnerEmailHandling.objects.values_list("email_id", "kind")
    )
    replied_to = set(OwnerReply.objects.values_list("email_id", flat=True))
    counts = dict(NOTHING)

    def add(name: str) -> None:
        held = counts[name]
        assert held is not None, name
        counts[name] = held + 1

    for draft in OwnerReplyDraft.objects.all():
        if draft.outcome == "needs_person":
            assert draft.proposal_id is None
            add("needs_person")
            if did.get(draft.email_id) == "replied":
                add("then_by_hand")
            elif did.get(draft.email_id) == "set_aside":
                add("then_set_aside")
            continue
        assert draft.outcome == "proposed" and draft.proposal_id is not None
        status = statuses[draft.proposal_id]
        if status == "pending":
            add("waiting")
        elif status == "approved":
            add("as_proposed")
        elif draft.email_id in replied_to:
            add("changed")
        else:
            add("rejected")
    return counts


def _plus(held: dict[str, int | None], times: int = 1) -> dict[str, int | None]:
    """What the card must hold once `rows_in_every_fate` has run that many
    times on top of what it held."""
    after: dict[str, int | None] = {}
    for count in COUNTS:
        before, made = held[count], MADE[count]
        assert (before is None) == (made is None), count
        after[count] = None if before is None or made is None else before + times * made
    return after


# --- The counts -----------------------------------------------------------------------


@pytest.mark.django_db
def test_the_cards_counts_are_the_rows(world: World) -> None:
    """protects=acceptance criterion 17 and work rules 3 and 5: the Owner
    reply agent's card says what became of its drafts, by the seven names
    every card has, exactly as the stored rows hold it;
    fails_when=a count is not the one written out here, or not the one
    this test works out from the rows, one at a time: `waiting` is not the
    drafts whose proposal is pending, a finished email's among them;
    `as_proposed` is not those whose proposal was approved; a rejected
    proposal whose email holds a reply is counted as rejected, or one
    whose email holds none, set aside or left, as changed; `needs_person`
    counts a draft that was proposed, or misses one that was not sent;
    `then_by_hand` counts an email that was set aside, `then_set_aside`
    one that was replied to, or either counts the email of a draft that
    was proposed; a proposal another agent made that no draft names, or
    an email a person finished with no draft, is in a count; one of the
    five counts of the Inspection agent's card or of the two of the
    Homeowner assistant's is a number for this one,
    or one of this card's seven is null; another agent's card moves with
    these rows; or the card does not follow when a person decides a draft
    that waited;
    no_claim=the drafts are logged as the runner logs them, by the system
    actor: nothing is said of what a model read. The record does not
    compare a reply with its draft: a reply a person wrote after the
    draft was rejected is counted as a change. The card holds no rate, no
    percentage and no figure of an eval, and none is looked for beyond
    its sixteen names.
    """
    company = world.company
    desk = build_reply_desk(world)
    client = world.client("read_only")
    before = records(client)
    # The fixture holds no draft: seven noughts, and the seven nulls.
    assert card(client) == NOTHING == counted_row_by_row()
    assert list(AgentRecordOut.model_fields) == ITEM_NAMES
    set_company(company.id)

    later = rows_in_every_fate(desk)

    assert counted_row_by_row() == MADE
    assert card(client) == MADE
    after = records(client)
    assert after[5] == {"kind": KIND, "name": "Owner reply agent", **MADE}
    assert len(after) == 9
    # The eight other agents' cards are as they were.
    assert after[:5] == before[:5]
    assert after[6:] == before[6:]
    # The function is the endpoint's, with nothing between them.
    set_company(company.id)
    assert agent_records() == after
    # No count and no name of the card holds a word of a draft.
    for word in NOT_IN_A_STEP:
        assert word not in str(after), word

    # What the counts add up to: every draft is proposed or needed a
    # person, and every proposal a draft names is counted once.
    drafts = OwnerReplyDraft.objects.count()
    proposed = OwnerReplyDraft.objects.filter(outcome="proposed").count()
    assert (drafts, proposed) == (22, 10)
    assert proposed == 2 + 1 + 3 + 4
    assert drafts - proposed == MADE["needs_person"] == 5 + 6 + 1
    # Proposals of a reply that are in no count: the other agent's two.
    named = set(OwnerReplyDraft.objects.values_list("proposal_id", flat=True))
    left_out = Proposal.objects.filter(command_name="finalize_owner_reply").exclude(
        pk__in={proposal_id for proposal_id in named if proposal_id is not None}
    )
    assert sorted(left_out.values_list("status", flat=True)) == ["pending", "rejected"]

    # A person decides three that waited: the proposal that stood alone
    # is approved, the one beside a finished email is rejected, which the
    # record counts as a change since the email holds a reply, and the
    # email of the draft that still needed a person is set aside.
    desk.approve(later["waits"], "manager")
    desk.reject(later["beside"], "manager", "email already finished")
    desk.aside(later["still"].email_id, "accountant")
    decided = {
        **MADE,
        "waiting": 0,
        "as_proposed": 2,
        "changed": 4,
        "then_set_aside": 7,
    }
    assert card(client) == decided
    set_company(company.id)
    assert counted_row_by_row() == decided
    # A second time over: what one call makes is added to it.
    rows_in_every_fate(desk)
    assert card(client) == _plus(decided)
    set_company(company.id)
    assert counted_row_by_row() == _plus(decided)


# --- The name, the place, the fence and the statements --------------------------------


def _asked(read: Callable[[], Any]) -> tuple[list[str], list[str]]:
    """Every statement one reading sends, and those of them that name the
    table of the Owner reply agent."""
    with CaptureQueriesContext(connection) as captured:
        read()
    statements = [entry["sql"] for entry in captured.captured_queries]
    return statements, [sql for sql in statements if "owner_reply_draft" in sql]


@pytest.mark.django_db
def test_the_card_is_the_sixth_named_fenced_and_asks_once(
    world: World, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=acceptance criterion 17 and work rules 1, 3, 6 and 7: the
    card stands in its place among the nine, the sixth, named by the
    runner's own name before the agent has run in a company; a company
    reads its own rows alone; every staff member reads the card and the
    reading writes nothing; and it asks the database a fixed number of
    times for this card, three at most;
    fails_when=the card's kind is not the sixth of
    `RECORD_KINDS`; its name is not the runner's own, in a company with
    drafts, in one whose drafts were logged for an agent of another name,
    or in one with no row; a company with no row reads anything but seven
    noughts and the seven nulls; a draft of one company is in a count of
    the other; the reading sends another number than one statement that
    names the table of this agent, which the spec holds to three at most,
    or another number for three times the rows; that statement reads an
    email's subject, its text or its sender's line, a reply's letter or
    an audit entry; a role is answered anything but 200, or no session
    anything but 401; or the reading changes a row other than the
    session's, takes a lock, or leaves another row or another audit entry
    behind;
    no_claim=how long a statement takes on more rows than these. That the
    whole reading sends at most fourteen statements that name a table of an
    agent or `proposal` is held by `test_records_api.py`, with the other
    agents' rows.
    """
    company = world.company
    other = build_world(two_companies.b)
    their_desk = build_reply_desk(other)
    set_company(company.id)
    # This company's drafts are logged for an agent of another name.
    desk = build_reply_desk(world, "Borrowed Agent")
    client, theirs = world.client("manager"), other.client("admin")

    # The names and the place.
    assert RECORD_KINDS.index(KIND) == 5
    assert len(RECORD_KINDS) == 9
    assert RECORD_AGENT_NAMES[KIND] == AGENT_NAME == "Owner reply agent"
    # A company made by `create_company` alone: the card is there, named,
    # with seven noughts and the seven nulls.
    email = f"bare-{uuid4().hex[:12]}@example.com"
    create_company("Bare Company", email, PASSWORD)
    bare = ApiClient()
    assert bare.login(email).status_code == 200
    assert card(bare) == NOTHING
    set_company(company.id)

    rows_in_every_fate(desk)
    # The company has no agent of the runner's name: the card is named
    # all the same, and counts the rows of the agent's table.
    assert not Agent.objects.filter(name=AGENT_NAME).exists()
    assert card(client) == MADE

    # The fence: the other company's card holds none of these rows, and
    # two drafts of its own are in none of this company's counts.
    assert card(theirs) == NOTHING
    set_company(other.company.id)
    their_desk.stopped()
    their_desk.drafted()
    assert card(theirs) == {**NOTHING, "needs_person": 1, "waiting": 1}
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

    # The statements, for these rows: one names the table of this agent,
    # where the spec allows three.
    def read() -> dict[str, Any]:
        return card(client)

    every, of_agent = _asked(read)
    set_company(company.id)
    assert _asked(agent_records)[1] == of_agent
    assert 1 == len(of_agent) <= 3
    (counted,) = of_agent
    assert 'FROM "owner_reply_draft"' in counted
    assert 'JOIN "proposal"' in counted
    assert 'JOIN "owner_email_handling"' in counted
    # It reads nothing of an email but its id, no reply and no audit
    # entry.
    for column in ("subject", "body", "from_address", "received_date"):
        assert f'"owner_email"."{column}"' not in counted, column
    for table in ('"owner_reply"', "audit_entry"):
        assert table not in counted, table

    # Three times as many rows: the same number of statements.
    rows_in_every_fate(desk)
    rows_in_every_fate(desk)
    more_every, more_of_agent = _asked(read)
    assert len(more_of_agent) == len(of_agent) == 1
    assert len(more_every) == len(every)
    set_company(company.id)
    assert card(client) == _plus(MADE, times=2) == counted_row_by_row()
