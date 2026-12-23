"""What an owner and the staff read of architectural requests (criteria 2,
4, 10, 11, 14, 18, 21 and 22 of
docs/specs/m2-3-architectural-requests.md). Every test is rolled back.
"""

import datetime
import json
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.models import StaffUser
from actions.tests.world import ROLES, World, table_counts
from agents import papers
from architectural.models import ArchitecturalDecision, ArchitecturalRequest
from architectural.tests.support import (
    CONDITIONS,
    FIRST_OUTCOMES,
    MISSING,
    NEEDED,
    NOT_FOUND,
    OWN,
    REASON,
    STAFF,
    UNAUTHORIZED,
    Asker,
    day,
    decided,
    new_asker,
    record_day,
    sent,
    staff_id,
    stored,
)
from audit.api import iso_utc
from conftest import ApiClient, TwoCompanies
from documents.tests.support import record as record_document
from documents.tests.support import section
from portal.tests.support import read_today, set_owners
from tenancy.context import set_company
from vendorportal.tests.submission_support import new_sender

pytestmark = pytest.mark.django_db


def _own(asker: Asker) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = asker.client.get(OWN).json()["items"]
    return items


def _detail(world: World, request_id: UUID) -> dict[str, Any]:
    response = world.client("read_only").get(f"{STAFF}/{request_id}")
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    set_company(world.company.id)
    return body


def _section(world: World) -> dict[str, Any]:
    """The first section of the fixture's declaration, as either side reads
    it."""
    document = papers.read(world.company.document_id)
    assert document is not None
    first = document.section("1")
    assert first is not None
    return {
        "title": document.title,
        "section_number": "1",
        "heading": first.heading,
        "section_text": first.body,
        "replaced": False,
    }


# --- The owner's ----------------------------------------------------------------------


@pytest.mark.parametrize("outcome", FIRST_OUTCOMES)
def test_an_owner_reads_each_outcome(world: World, asker: Asker, outcome: str) -> None:
    """protects=criterion 18: the state is the outcome, an approval and a
    denial say who decided, on which day and by which section with the
    document's own text, and each text is as it was recorded;
    fails_when=a field differs, or a call for more information or a closing
    names who decided;
    no_claim=the sentences are the page's.
    """
    who: dict[str, Any] = {"decided_by": "board"} if outcome == "denied" else {}
    decision_id = decided(world, sent(world, asker), outcome, **who)
    row = ArchitecturalDecision.objects.get(pk=decision_id)
    (item,) = _own(asker)
    has_section = outcome in ("approved", "approved_with_conditions", "denied")
    set_company(world.company.id)
    assert item["state"] == outcome
    assert item["corrects_shown_on"] is None
    assert item["decision"] == {
        "decided_by": row.decided_by,
        "decided_on": day() if has_section else None,
        "recorded_on": row.created_at.astimezone(datetime.UTC).date().isoformat(),
        "text": FIRST_OUTCOMES[outcome],
        "section": _section(world) if has_section else None,
    }


def test_a_section_replaced_after_the_decision_is_marked(
    world: World, asker: Asker
) -> None:
    """protects=criterion 18 and document rule 3: a section an amendment
    replaced since is shown with its own text and marked, on both sides;
    fails_when=it is not marked, or the amendment's text is shown for it;
    no_claim=the command refuses one replaced before.
    """
    request_id = sent(world, asker)
    decided(world, request_id)
    before = _section(world)
    record_document(
        world.admin,
        world.company.association_ids[0],
        kind="amendment",
        amends=world.company.document_id,
        effective_date="2024-06-01",
        sections=[section("1", "Name", "Another body.")],
    )
    (item,) = _own(asker)
    assert item["decision"]["section"] == {**before, "replaced": True}
    (record,) = _detail(world, request_id)["records"]
    assert record["section"] == {**before, "replaced": True}


def test_the_owner_reads_the_correction_and_not_what_it_corrects(
    world: World, asker: Asker
) -> None:
    """protects=criteria 4 and 11: the owner reads the record that stands
    and the day the earlier one was shown, a request put back waits with
    that day, and a decision after that corrects nothing;
    fails_when=the replaced text is in the answer, the day is not said, or
    it is said after a request was put back;
    no_claim=the days are one day here: each is written by one database.
    """
    request_id = sent(world, asker)
    first = decided(world, request_id, "denied")
    shown_on = (
        ArchitecturalDecision.objects.get(pk=first)
        .created_at.astimezone(datetime.UTC)
        .date()
        .isoformat()
    )
    second = decided(world, request_id, "approved_with_conditions", first)
    (item,) = _own(asker)
    assert (item["state"], item["corrects_shown_on"]) == (
        "approved_with_conditions",
        shown_on,
    )
    assert item["decision"]["text"] == CONDITIONS
    assert REASON not in json.dumps(item)
    set_company(world.company.id)
    third = decided(world, request_id, "not_decided", second)
    (item,) = _own(asker)
    assert (item["state"], item["corrects_shown_on"], item["decision"]) == (
        "waiting",
        shown_on,
        None,
    )
    assert CONDITIONS not in json.dumps(item)
    set_company(world.company.id)
    decided(world, request_id, "more_information", third)
    (item,) = _own(asker)
    assert (item["state"], item["corrects_shown_on"]) == ("more_information", None)
    assert item["decision"]["text"] == NEEDED


def test_the_owners_answer_names_nothing_of_the_staffs(
    world: World, asker: Asker
) -> None:
    """protects=criterion 4: no staff member's name or address, no day to
    decide by and nothing of another login;
    fails_when=one of them stands in the owner's answer;
    no_claim=the names are looked for as they are stored.
    """
    request_id = sent(world, asker)
    record_day(world, request_id, day(41))
    decided(world, request_id)
    other = new_asker(world)
    sent(world, other, "A roof of another owner's.")
    text = asker.client.get(OWN).content.decode()
    set_company(world.company.id)
    for member in StaffUser.objects.all():
        assert member.email not in text
        assert not member.name or member.name not in text
        assert str(member.id) not in text
    for hidden in ("@", day(41), "decide_by", "another owner's", str(other.unit_id)):
        assert hidden not in text


def test_an_owner_reads_only_what_their_login_sent(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects=criterion 2: a co-owner's login, an owner who sold the
    home, a staff session and a vendor's each read none of it, and an
    owner's session opens neither staff endpoint;
    fails_when=one of them reads a request;
    no_claim=another company's owner is the fence's.
    """
    request_id = sent(world, asker)
    co_owner = new_asker(world)
    set_owners(
        world.admin,
        asker.unit_id,
        [asker.owner.person_id, co_owner.owner.person_id],
        read_today().plus(-1),
    )
    assert [item["id"] for item in _own(asker)] == [str(request_id)]
    assert _own(co_owner) == []
    vendor = new_sender(world)
    for client in (vendor.client, world.client("admin"), ApiClient()):
        assert client.get(OWN).status_code == 401
    for client in (asker.client, vendor.client, ApiClient()):
        for path in (STAFF, f"{STAFF}/{request_id}"):
            response = client.get(path)
            assert (response.status_code, response.json()) == (401, UNAUTHORIZED)
    # The home is sold to the co-owner alone; the owner keeps another home.
    set_company(world.company.id)
    kept = world.fresh_unit()
    set_owners(world.admin, kept, [asker.owner.person_id])
    assert _detail(world, request_id)["owner_still_owns"] is True
    set_owners(world.admin, asker.unit_id, [co_owner.owner.person_id], read_today().iso)
    assert _own(asker) == []
    assert _own(co_owner) == []
    assert _detail(world, request_id)["owner_still_owns"] is False


def test_an_owners_pages_follow_each_other(world: World, asker: Asker) -> None:
    """protects="Endpoints": newest first, a page at a time, each once;
    fails_when=one is repeated or left out, or a cursor that is none is
    anything but 422;
    no_claim=nothing of one sent while the pages are read.
    """
    ids = [str(stored(world, asker).id) for _ in range(5)]
    seen, cursor = [], None
    for _ in range(3):
        query = {"limit": 2, **({"cursor": cursor} if cursor else {})}
        body = asker.client.get(OWN, query).json()
        seen += [item["id"] for item in body["items"]]
        cursor = body["next_cursor"]
    assert seen == ids[::-1]
    assert cursor is None
    for wrong in ("x", "!!", "W10", "WzFd", "WyJhIl0"):
        assert asker.client.get(OWN, {"cursor": wrong}).status_code == 422, wrong


# --- The staff's ----------------------------------------------------------------------


def test_the_requests_that_wait_stand_first_due_first(
    world: World, asker: Asker
) -> None:
    """protects=criterion 14 and due day rule 6: the first due first, then
    those with no day, oldest first, and a page ends among several of one
    day without repeating or leaving out one;
    fails_when=the order differs for a page of any size, or a request is
    read twice or not at all;
    no_claim=Work's order is Work's test.
    """
    days = [None, 50, 20, 20, None, 20, 50, None, 10, 20]
    rows = []
    for ahead in days:
        request = stored(world, asker)
        if ahead is not None:
            record_day(world, request.id, day(ahead))
        rows.append((ahead is None, ahead or 0, request.id))
    # A decided one, with a day before them all, is not among them.
    ended_so = stored(world, asker).id
    record_day(world, ended_so, day(1))
    decided(world, ended_so)
    expected = [str(request_id) for _, _, request_id in sorted(rows)]
    client = world.client("read_only")
    for limit in (1, 2, 3, 7, 10, 50):
        seen: list[str] = []
        cursor = None
        while True:
            query = {"status": "waiting", "limit": limit}
            if cursor:
                query["cursor"] = cursor
            body = client.get(STAFF, query).json()
            seen += [item["id"] for item in body["items"]]
            cursor = body["next_cursor"]
            if cursor is None:
                break
        assert seen == expected, limit
    # A cursor of one order is none of the other's.
    first = client.get(STAFF, {"status": "waiting", "limit": 1}).json()["next_cursor"]
    other = client.get(STAFF, {"limit": 1}).json()["next_cursor"]
    assert client.get(STAFF, {"cursor": first}).status_code == 422
    query = {"status": "waiting", "cursor": other}
    assert client.get(STAFF, query).status_code == 422


def test_the_other_choices_stand_newest_first(world: World, asker: Asker) -> None:
    """protects="Endpoints": every other status, and all of them, newest
    first, and one association's where one is given;
    fails_when=a day to decide by orders them, or a request of another
    status or association is among them;
    no_claim=an unknown status is 422 and no more is said.
    """
    second = world.company.association_ids[1]
    elsewhere = new_asker(world, second)
    ids = []
    for ahead in (30, 10, 20):
        request_id = stored(world, asker).id
        record_day(world, request_id, day(ahead))
        decided(world, request_id)
        ids.append(str(request_id))
    there = str(
        stored(world, elsewhere, association_id=second, unit_id=elsewhere.unit_id).id
    )
    client = world.client("accountant")

    def read(**query: Any) -> list[str]:
        return [item["id"] for item in client.get(STAFF, query).json()["items"]]

    assert read(status="denied") == ids[::-1]
    assert read() == [there, *ids[::-1]]
    assert read(association_id=str(second)) == [there]
    assert read(status="waiting", association_id=str(second)) == [there]
    assert read(status="closed") == []
    assert client.get(STAFF, {"status": "overdue"}).status_code == 422


def test_staff_read_a_row_and_the_whole_request(world: World, asker: Asker) -> None:
    """protects="What the staff see" and criterion 11: a row holds the
    owner, the home, the start of the text, the status and the day; the
    open request holds the whole text, the day with who recorded it, and
    every record, the one that stands first;
    fails_when=a field differs, or an earlier record is not shown;
    no_claim=the words are the page's.
    """
    long = "A fence. " * 100
    request_id = sent(world, asker, long)
    record_day(world, request_id, day(30), world.actors["admin"])
    first = decided(world, request_id, "approved")
    second = decided(world, request_id, "denied", first)
    row = ArchitecturalRequest.objects.select_related(
        "unit", "association", "portal_user__person"
    ).get()
    listed = {
        "id": str(request_id),
        "person": {
            "id": str(asker.owner.person_id),
            "full_name": row.portal_user.person.full_name,
        },
        "unit": {
            "id": str(row.unit_id),
            "label": row.unit.label,
            "street": row.unit.street,
        },
        "association": {"id": str(row.association_id), "name": row.association.name},
        "kind": "fence",
        "text_start": long[:200],
        "sent_on": day(),
        "sent_at": iso_utc(row.created_at),
        "status": "denied",
        "decide_by": day(30),
        "silence_approves": False,
        "silence_may_approve": False,
    }
    records = {found.id: found for found in ArchitecturalDecision.objects.all()}
    recorded_day = row.architecturaldecideby_set.get()
    labels = {
        role: StaffUser.objects.get(pk=staff_id(world, role))
        for role in ("admin", "manager")
    }
    names = {role: found.name or found.email for role, found in labels.items()}
    client = world.client("read_only")
    assert client.get(STAFF).json() == {"items": [listed], "next_cursor": None}
    body = _detail(world, request_id)
    assert body == {
        **listed,
        "text": long.strip(),
        "owner_still_owns": True,
        "follows": None,
        "followed_by": None,
        "others": [],
        "decide_by_record": {
            "day": day(30),
            "by": names["admin"],
            "at": iso_utc(recorded_day.created_at),
        },
        "standing_id": str(second),
        "records": [
            {
                "id": str(found.id),
                "replaces_id": None if found.replaces_id is None else str(first),
                "outcome": found.outcome,
                "decided_by": "committee",
                "decided_on": day(),
                "text": found.text,
                "section": _section(world),
                "by": names["manager"],
                "at": iso_utc(found.created_at),
            }
            for found in (records[second], records[first])
        ],
        "may_correct": True,
        "company_name": world.company.name,
        "reading": None,
    }


def test_what_stands_and_whether_it_can_be_corrected(
    world: World, asker: Asker
) -> None:
    """protects=criteria 10 and 11: `standing_id` is what a decision names,
    also after a request was put back; one the owner has sent again is not
    corrected; and both requests show the link;
    fails_when=a field differs from what the command asks;
    no_claim=the command's own refusals are test_decide.py's.
    """
    request_id = sent(world, asker)
    body = _detail(world, request_id)
    assert (body["standing_id"], body["may_correct"], body["records"]) == (
        None,
        False,
        [],
    )
    put_back = decided(
        world, request_id, "not_decided", decided(world, request_id, "closed")
    )
    body = _detail(world, request_id)
    assert (body["status"], body["standing_id"]) == ("waiting", str(put_back))
    decided(world, request_id, "more_information", put_back)
    assert _detail(world, request_id)["may_correct"] is True
    later = sent(world, asker, "Four feet high.", follows_id=request_id)
    first, second = _detail(world, request_id), _detail(world, later)
    assert first["may_correct"] is False
    assert (first["follows"], second["followed_by"]) == (None, None)
    assert first["followed_by"] == {
        "id": str(later),
        "sent_on": day(),
        "status": "waiting",
    }
    assert second["follows"] == {
        "id": str(request_id),
        "sent_on": day(),
        "status": "more_information",
    }


def test_the_others_of_a_home_are_twenty_at_most(world: World, asker: Asker) -> None:
    """protects="An open request", item 3: the newest twenty of the same
    home, whichever owner sent them, with kind, day and status, and not
    itself;
    fails_when=another home's is among them, itself is, or the order or
    the number differs;
    no_claim=nothing says that there are more.
    """
    request_id = stored(world, asker).id
    others = [stored(world, asker, kind="roof").id for _ in range(20)]
    before = new_asker(world)
    others.append(stored(world, before, unit_id=asker.unit_id, kind="solar").id)
    stored(world, before, unit_id=before.unit_id)
    decided(world, others[-2], "closed")
    shown = _detail(world, request_id)["others"]
    assert [item["id"] for item in shown] == [str(row) for row in others[:0:-1]]
    assert shown[0] == {
        "id": str(others[-1]),
        "sent_on": day(),
        "kind": "solar",
        "status": "waiting",
    }
    assert shown[1]["status"] == "closed"


def test_every_role_reads_and_nothing_is_written(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects="Endpoints": all but the owner's POST only read, for every
    role, and a request of another company, or none, is one 404;
    fails_when=a role is refused, a row or an audit entry is written, or
    another company reads the request;
    no_claim=what a role may do is test_decide.py's.
    """
    request_id = sent(world, asker)
    clients = [world.client(role) for role in ROLES]
    set_company(world.company.id)
    before = table_counts()
    for client in clients:
        assert client.get(STAFF).status_code == 200
        assert client.get(f"{STAFF}/{request_id}").status_code == 200
        response = client.get(f"{STAFF}/{MISSING}")
        assert (response.status_code, response.json()) == (404, NOT_FOUND)
    asker.client.get(OWN)
    set_company(world.company.id)
    assert table_counts() == before
    theirs = ApiClient()
    assert theirs.login(two_companies.b.admin_email).status_code == 200
    assert theirs.get(STAFF).json()["items"] == []
    assert theirs.get(f"{STAFF}/{request_id}").status_code == 404


# --- How often the database is asked ----------------------------------------------------


def _statements(client: ApiClient, path: str, **query: Any) -> tuple[int, Any]:
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return len(captured), response.json()


def _papers(world: World, count: int) -> list[dict[str, Any]]:
    """So many documents of the first association, each with one amendment,
    as the fields of a decision that cites the document's one section in
    force."""
    named = []
    for _ in range(count):
        document_id = record_document(
            world.admin,
            world.company.association_ids[0],
            sections=[section("1"), section("2")],
        )
        record_document(
            world.admin,
            world.company.association_ids[0],
            kind="amendment",
            amends=document_id,
            sections=[section("2")],
        )
        named.append({"document_id": str(document_id), "section_number": "1"})
    return named


def test_a_list_sends_as_many_statements_for_fifty_as_for_two(
    world: World, asker: Asker
) -> None:
    """protects=criterion 21: neither list's statements grow with its page,
    with and without days and corrections, and the owner's not with the
    documents its decisions cite either;
    fails_when=a page of fifty sends more than a page of two;
    no_claim=nothing of how long one takes.
    """
    named = _papers(world, 5)
    ids = [stored(world, asker).id for _ in range(56)]
    # The two newest are decided, so that a page of two cites a document.
    for place, request_id in enumerate(reversed(ids)):
        if place % 3 == 0:
            record_day(world, request_id, day(place))
        if place % 2 == 0 or place == 1:
            standing = decided(world, request_id, "denied", **named[place % 5])
            if place % 4 == 0:
                decided(world, request_id, "approved", standing, **named[place % 5])
    client = world.client("manager")
    for reader, path, more in (
        (client, STAFF, {}),
        (client, STAFF, {"status": "waiting"}),
        (asker.client, OWN, {}),
    ):
        sent_for = {}
        for limit in (2, 25 if more else 50):
            sent_for[limit], body = _statements(reader, path, limit=limit, **more)
            assert len(body["items"]) == limit
        assert len(set(sent_for.values())) == 1, (path, more, sent_for)


def test_an_open_request_sends_as_many_statements_with_much_as_with_little(
    world: World, asker: Asker
) -> None:
    """protects=criterion 22: one other request, one day and one decision
    cost as many statements as twenty others, ten days and ten corrections
    that each cite a document of its own;
    fails_when=one of the four adds a statement for each;
    no_claim=nothing of how long one takes.
    """
    named = _papers(world, 11)
    little = stored(world, asker).id
    stored(world, asker)
    record_day(world, little, day(30))
    decided(world, little, "denied", **named[0])
    client = world.client("manager")
    few, body = _statements(client, f"{STAFF}/{little}")
    assert (len(body["others"]), len(body["records"])) == (1, 1)
    set_company(world.company.id)
    much = stored(world, asker).id
    for _ in range(20):
        stored(world, asker)
    for ahead in range(10):
        record_day(world, much, day(30 + ahead))
    standing = None
    for fields in named:
        standing = decided(world, much, "denied", standing, **fields)
    many, body = _statements(client, f"{STAFF}/{much}")
    assert (len(body["others"]), len(body["records"])) == (20, 11)
    assert body["decide_by"] == day(39)
    assert many == few
