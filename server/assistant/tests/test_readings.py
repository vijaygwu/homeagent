"""The readings of owners' questions, for the owner and for staff
(criteria 2, 14, 15 and 17 of docs/specs/m4-3-homeowner-assistant.md).
Every test is rolled back.
"""

import json
from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.models import StaffUser
from actions.tests.world import ROLES, World, table_counts
from assistant.models import OwnerQuestion
from assistant.tests.support import (
    MISSING,
    NOT_FOUND,
    OWN,
    STAFF,
    TEXT,
    UNAUTHORIZED,
    Asker,
    asked,
    close,
    new_asker,
    reply,
    staff_id,
)
from conftest import PASSWORD, ApiClient, TwoCompanies, executed
from portal.models import PortalUser
from portal.tests.support import read_today, set_owners, signed_in
from tenancy.context import set_company
from tenancy.models import Person, Unit
from vendorportal.tests.support import new_vendor
from vendorportal.tests.support import signed_up as vendor_signed_up

pytestmark = pytest.mark.django_db


def _own(client: ApiClient, **query: Any) -> list[dict[str, Any]]:
    response = client.get(OWN, query)
    assert response.status_code == 200, response.content
    assert "no-store" in response["Cache-Control"]
    items: list[dict[str, Any]] = response.json()["items"]
    return items


def test_an_owner_reads_the_reply_and_who_replied_is_not_said(
    world: World, asker: Asker
) -> None:
    """protects=criterion 17 and the owner's states: a reply is shown with
    its day, a closed question as closed, and no staff member is named;
    fails_when=a state, a text or a day differs, an answer has another
    name in it, or it holds the person's label, address or id;
    no_claim=the words of the page are the page's own test.
    """
    manager = StaffUser.objects.get(pk=staff_id(world, "manager"))
    executed(
        "set_staff_name",
        {"staff_user_id": str(manager.id), "name": "Marguerite Quillfeather"},
        world.admin,
    )
    first, second, third = (asked(world, asker, f"Number {n}?") for n in (1, 2, 3))
    reply(world.actors["manager"], first, "Yes, any colour.")
    close(world.actors["manager"], second)
    items = _own(asker.client)
    assert [
        (item["id"], item["state"], item["reply"] and item["reply"]["text"])
        for item in items
    ] == [
        (str(third), "with_staff", None),
        (str(second), "closed", None),
        (str(first), "answered", "Yes, any colour."),
    ]
    assert items[2]["reply"]["day"] == read_today().iso
    for item in items:
        assert set(item) == {
            "id",
            "unit",
            "asked_on",
            "text",
            "state",
            "answer",
            "person_asked",
            "may_ask_for_a_person",
            "reply",
        }
        one = asker.client.get(f"{OWN}/{item['id']}")
        assert one.json() == item and "no-store" in one["Cache-Control"]
    sent = json.dumps(items)
    for name in ("Marguerite", manager.email, str(manager.id)):
        assert name not in sent


def test_an_owner_reads_only_their_own_questions(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects=criterion 2: a question of a co-owner's login, of another
    owner's, of a home since sold, of another company's and none at all
    are one and the same 404, and none is in the list;
    fails_when=one is read or answers anything else;
    no_claim=nothing more.
    """
    question_id = asked(world, asker)
    # A co-owner of the same home.
    co_owner = new_asker(world)
    set_owners(
        world.admin,
        asker.unit_id,
        [asker.owner.person_id, co_owner.owner.person_id],
        start_date="2024-06-01",
    )
    set_company(two_companies.b.id)
    b_login = signed_in_b(two_companies)
    set_company(world.company.id)
    for client in (co_owner.client, new_asker(world).client, b_login):
        response = client.get(f"{OWN}/{question_id}")
        assert (response.status_code, response.json()) == (404, NOT_FOUND)
        assert _own(client) == []
    missing = asker.client.get(f"{OWN}/{MISSING}")
    assert (missing.status_code, missing.json()) == (404, NOT_FOUND)
    assert [item["id"] for item in _own(asker.client)] == [str(question_id)]
    # The home is sold today: the asker reads the question no more.
    set_company(world.company.id)
    set_owners(
        world.admin,
        asker.unit_id,
        [co_owner.owner.person_id],
        start_date=read_today().iso,
    )
    gone = asker.client.get(f"{OWN}/{question_id}")
    assert (gone.status_code, gone.json()) == (404, NOT_FOUND)
    assert _own(asker.client) == []


def signed_in_b(two_companies: TwoCompanies) -> ApiClient:
    """The owner of B's fixture, signed in."""
    return signed_in(two_companies.b.id, two_companies.b.owner_email, PASSWORD)


def test_an_owners_pages_follow_each_other(world: World, asker: Asker) -> None:
    """protects="What the owner sees": newest first, a page at a time;
    fails_when=a question is skipped, repeated or out of order;
    no_claim=nothing more.
    """
    ids = [str(asked(world, asker, f"Number {n}?")) for n in range(5)]
    seen: list[str] = []
    cursor = None
    for _ in range(3):
        query = {"limit": 2} if cursor is None else {"limit": 2, "cursor": cursor}
        body = asker.client.get(OWN, query).json()
        seen += [item["id"] for item in body["items"]]
        cursor = body["next_cursor"]
    assert cursor is None and seen == ids[::-1]
    assert asker.client.get(OWN, {"cursor": "nonsense"}).status_code == 422


def test_staff_read_a_question_and_who_handled_it(world: World, asker: Asker) -> None:
    """protects=criterion 15 and "What the staff see": every role reads
    who asked, of which home, the text, and the handling with the person's
    label;
    fails_when=a value differs, a role is refused, or a reading writes a
    row;
    no_claim=the words of the page are the page's own test.
    """
    question_id = asked(world, asker)
    unit = Unit.objects.select_related("association").get(pk=asker.unit_id)
    person = Person.objects.get(pk=asker.owner.person_id)
    row = {
        "id": str(question_id),
        "asked_on": read_today().iso,
        "status": "new",
        "association_id": str(unit.association_id),
        "association_name": unit.association.name,
        "unit_id": str(unit.id),
        "unit_label": unit.label,
        "asked_by": person.full_name,
        "text": TEXT,
    }
    clients = {role: world.client(role) for role in ROLES}
    set_company(world.company.id)
    before = table_counts()
    for client in clients.values():
        assert client.get(STAFF).json() == {"items": [row], "next_cursor": None}
        one = client.get(f"{STAFF}/{question_id}").json()
        assert {name: one[name] for name in row} == row
        assert one["asker_owns_home"] is True and one["handling"] is None
        assert one["asked_at"].startswith(read_today().iso)
    set_company(world.company.id)
    assert table_counts() == before
    reply(world.actors["manager"], question_id)
    set_owners(
        world.admin,
        asker.unit_id,
        [world.company.person_ids[1]],
        start_date=read_today().iso,
    )
    email = StaffUser.objects.get(pk=staff_id(world, "manager")).email
    after = clients["read_only"].get(f"{STAFF}/{question_id}").json()
    assert after["asker_owns_home"] is False and after["status"] == "replied"
    assert {k: v for k, v in after["handling"].items() if k != "at"} == {
        "kind": "replied",
        "reply": "Yes, any colour.",
        "by": email,
    }


def test_the_staffs_readings_are_the_companys_staffs_alone(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects=portal rule 2 and the fence: an owner's session and none
    open neither staff reading, and another company's staff read nothing;
    fails_when=one is let in, or B's admin reads A's question;
    no_claim=nothing more.
    """
    question_id = asked(world, asker)
    for client in (asker.client, ApiClient()):
        for path in (STAFF, f"{STAFF}/{question_id}"):
            response = client.get(path)
            assert (response.status_code, response.json()) == (401, UNAUTHORIZED)
    theirs = ApiClient()
    assert theirs.login(two_companies.b.admin_email).status_code == 200
    assert theirs.get(STAFF).json()["items"] == []
    response = theirs.get(f"{STAFF}/{question_id}")
    assert (response.status_code, response.json()) == (404, NOT_FOUND)


def test_the_list_is_kept_to_an_association(world: World) -> None:
    """protects="What the staff see": the list by association;
    fails_when=the filter lets another association's question in or
    leaves one out;
    no_claim=an id that is no association of the company gives an empty
    list.
    """
    askers = [new_asker(world, each) for each in world.company.association_ids]
    ids = [str(asked(world, each)) for each in askers]
    client = world.client("manager")
    for association_id, question_id in zip(
        world.company.association_ids, ids, strict=True
    ):
        items = client.get(STAFF, {"association_id": str(association_id)}).json()
        assert [row["id"] for row in items["items"]] == [question_id]
    assert client.get(STAFF, {"association_id": str(MISSING)}).json()["items"] == []


def test_the_list_sends_as_many_statements_for_fifty_as_for_two(
    world: World, asker: Asker
) -> None:
    """protects="Endpoints": the number of statements does not grow with
    the page;
    fails_when=a page of fifty sends more than a page of two;
    no_claim=nothing of how long one takes.
    """
    first = asked(world, asker)
    reply(world.actors["manager"], first)
    login = PortalUser.objects.get(pk=asker.login_id)
    for number in range(60):
        OwnerQuestion.objects.create(
            company_id=world.company.id,
            portal_user_id=login.id,
            unit_id=asker.unit_id,
            association_id=world.company.association_ids[0],
            asked_on=read_today().date,
            text=f"Number {number}?",
        )
    client = world.client("manager")
    sent = {}
    for reader, path in ((client, STAFF), (asker.client, OWN)):
        for limit in (2, 50):
            with CaptureQueriesContext(connection) as captured:
                body = reader.get(path, {"limit": limit}).json()
            assert len(body["items"]) == limit
            sent[path, limit] = len(captured)
    assert sent[STAFF, 2] == sent[STAFF, 50]
    assert sent[OWN, 2] == sent[OWN, 50]


def test_a_vendors_session_opens_no_reading_of_questions(world: World) -> None:
    """protects=criterion 2: a vendor's session opens none of the owner's
    endpoints and none of the staff's;
    fails_when=one answers anything but 401;
    no_claim=nothing more.
    """
    client = vendor_signed_up(world, new_vendor(world))
    for path in (OWN, f"{OWN}/{MISSING}", STAFF, f"{STAFF}/{MISSING}"):
        response = client.get(path)
        assert (response.status_code, response.json()) == (401, UNAUTHORIZED)
