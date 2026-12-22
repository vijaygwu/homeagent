"""Sending a request to change a home (criteria 2, 3, 6, 7 and 10 of
docs/specs/m2-3-architectural-requests.md): what the endpoint and the
command behind it carry out and refuse. Every test is rolled back; two
presses at once are test_real_commit.py's.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.registry import CONTROL_COMMANDS, get_command
from actions.tests.world import World, audit_entry_of, post_command, table_counts
from architectural.models import REQUESTS_A_DAY, ArchitecturalRequest
from architectural.tests.support import (
    MISSING,
    NOT_FOUND,
    OWN,
    SUBMIT,
    TEXT,
    UNAUTHORIZED,
    Asker,
    decided,
    ended,
    new_asker,
    post_request,
    sent,
    stored,
)
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, run_command
from ledger.tests.actors import system_actor
from portal.tests.support import read_today, set_access, set_owners
from tenancy.context import set_company

pytestmark = pytest.mark.django_db


def _payload(asker: Asker, **more: Any) -> dict[str, Any]:
    return {
        "portal_user_id": str(asker.login_id),
        "unit_id": str(asker.unit_id),
        "kind": "fence",
        "text": TEXT,
        "follows_id": None,
        **more,
    }


def _refusal(response: Any) -> tuple[int, Any]:
    return response.status_code, response.json()


def test_an_owner_sends_a_request_and_reads_it(world: World, asker: Asker) -> None:
    """protects=criterion 2 and rule 4: a request is stored for the
    session's login and the home the owner chose, on the database's day,
    and its owner reads that it waits;
    fails_when=the row, the answer or the one audit entry differs, or a
    surrounding space is kept;
    no_claim=a decision is test_readings.py's.
    """
    response = post_request(asker, f"  {TEXT}\n")
    assert response.status_code == 200, response.content
    assert "no-store" in response["Cache-Control"]
    set_company(world.company.id)
    row = ArchitecturalRequest.objects.select_related("unit", "association").get()
    assert row.portal_user_id == asker.login_id
    assert row.unit_id == asker.unit_id
    assert row.association_id == world.company.association_ids[0]
    assert (row.kind, row.text, row.follows_id) == ("fence", TEXT, None)
    assert row.sent_on == read_today().date
    expected = {
        "id": str(row.id),
        "unit": {
            "id": str(row.unit_id),
            "label": row.unit.label,
            "street": row.unit.street,
        },
        "association": {"id": str(row.association_id), "name": row.association.name},
        "kind": "fence",
        "text": TEXT,
        "sent_on": row.sent_on.isoformat(),
        "state": "waiting",
        "follows_sent_on": None,
        "sent_again_on": None,
        "may_send_again": False,
        "corrects_shown_on": None,
        "decision": None,
    }
    assert response.json() == expected
    assert asker.client.get(OWN).json() == {"items": [expected], "next_cursor": None}
    set_company(world.company.id)
    entry = AuditEntry.objects.get(command_name=SUBMIT)
    assert (entry.actor_type, entry.outcome) == ("system", "executed")
    assert entry.association_id == row.association_id


def test_the_same_press_sent_twice_sends_once(world: World, asker: Asker) -> None:
    """protects=criterion 7: a press sent twice stores one request and
    answers 200 both times, and another text under it is refused;
    fails_when=a second row is stored, the two answers differ, or the
    changed text is stored;
    no_claim=nothing of two at one moment.
    """
    press = uuid4()
    first, second = (post_request(asker, press_id=press) for _ in range(2))
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    other = post_request(asker, "Another fence.", press_id=press)
    assert _refusal(other) == (409, {"error": "key_reuse_mismatch"})
    set_company(world.company.id)
    assert ArchitecturalRequest.objects.count() == 1


def test_the_sixth_request_of_a_day_is_refused(world: World, asker: Asker) -> None:
    """protects=criterion 7 and decision 9: five requests a login a day;
    fails_when=the fifth is refused, the sixth is stored or answers
    anything but 409 `too_many_today`, another owner is counted with this
    one, or a request of the day before is counted;
    no_claim=the day before is a row written around the command.
    """
    assert REQUESTS_A_DAY == 5
    for _ in range(3):
        stored(world, asker, sent_on=read_today().plus(-1))
    for number in range(REQUESTS_A_DAY):
        sent(world, asker, f"Fence {number}.")
    assert _refusal(post_request(asker, "One more.")) == (
        409,
        {"error": "too_many_today"},
    )
    set_company(world.company.id)
    assert not ArchitecturalRequest.objects.filter(text="One more.").exists()
    sent(world, new_asker(world), "Mine is the first.")


def test_a_home_that_is_not_theirs_answers_one_404(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects=criterion 3: another's home, a home that was sold, another
    company's and one that does not exist are one and the same 404;
    fails_when=one of them takes a request, or answers anything else;
    no_claim=a home bought for tomorrow is the ownership rule's own test.
    """
    other = new_asker(world)
    sold = world.fresh_unit()
    set_owners(world.admin, sold, [asker.owner.person_id])
    set_owners(world.admin, sold, [other.owner.person_id], read_today().iso)
    for unit_id in (other.unit_id, sold, two_companies.b.unit_ids[0], MISSING):
        # Also where the request says that it follows one there is not.
        for follows_id in (None, MISSING):
            response = post_request(asker, unit_id=unit_id, follows_id=follows_id)
            assert _refusal(response) == (404, NOT_FOUND), unit_id
    set_company(world.company.id)
    assert not ArchitecturalRequest.objects.exists()


@pytest.mark.parametrize("outcome", ["denied", "more_information"])
def test_a_request_is_sent_again_once(world: World, asker: Asker, outcome: str) -> None:
    """protects=criterion 10: a denied request, and one for which more
    information was asked, can each be sent again, once, and the owner
    reads the link on both;
    fails_when=it is refused, a second one is stored, or either item does
    not say the other's day;
    no_claim=the staff's side of the link is test_readings.py's.
    """
    first = sent(world, asker)
    decided(world, first, outcome)
    (item,) = asker.client.get(OWN).json()["items"]
    assert item["may_send_again"] is True
    second = sent(world, asker, "Four feet high.", follows_id=first)
    today = read_today().iso
    later, earlier = asker.client.get(OWN).json()["items"]
    assert (later["id"], earlier["id"]) == (str(second), str(first))
    assert (later["follows_sent_on"], later["sent_again_on"]) == (today, None)
    assert (earlier["follows_sent_on"], earlier["sent_again_on"]) == (None, today)
    assert (later["may_send_again"], earlier["may_send_again"]) == (False, False)
    again = post_request(asker, "Three feet high.", follows_id=first)
    assert _refusal(again) == (409, {"error": "already_followed"})
    set_company(world.company.id)
    assert ArchitecturalRequest.objects.count() == 2


def test_only_ones_own_finished_request_can_be_followed(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects=criterion 10: a request that waits, was approved, was
    closed or was put back cannot be sent again, nor another login's,
    another home's, another company's or one that does not exist;
    fails_when=one of them is followed, or answers anything but 409
    `cannot_be_followed`;
    no_claim=nothing of the order of the refusals.
    """
    waiting = stored(world, asker).id
    ended_so = []
    for outcome in ("approved", "approved_with_conditions", "closed"):
        ended_so.append(stored(world, asker).id)
        decided(world, ended_so[-1], outcome)
    put_back = stored(world, asker).id
    decided(world, put_back, "not_decided", decided(world, put_back, "denied"))
    other = new_asker(world)
    not_mine = stored(world, other, unit_id=other.unit_id).id
    decided(world, not_mine)
    # The same login, for another home it owns.
    second_home = world.fresh_unit()
    set_owners(world.admin, second_home, [asker.owner.person_id])
    elsewhere = stored(world, asker, unit_id=second_home).id
    decided(world, elsewhere)
    before = ArchitecturalRequest.objects.count()
    for follows_id in (waiting, *ended_so, put_back, not_mine, elsewhere, MISSING):
        response = post_request(asker, follows_id=follows_id)
        assert _refusal(response) == (409, {"error": "cannot_be_followed"}), follows_id
    set_company(world.company.id)
    assert ArchitecturalRequest.objects.count() == before


def test_each_refusal_and_their_order(world: World, asker: Asker) -> None:
    """protects=criterion 6: `login_disabled`, `not_the_askers_home`,
    `cannot_be_followed`, `already_followed`, `too_many_today`, each asked
    before the ones after it;
    fails_when=a call that breaks several rules ends by a later one, or a
    refused call stores a row but its audit entry;
    no_claim=`cannot_be_followed` and `already_followed` are never both
    broken: a request that was sent again was one that may be.
    """
    waiting = stored(world, asker).id
    denied = stored(world, asker).id
    decided(world, denied)
    stored(world, asker, follows_id=denied)
    for _ in range(REQUESTS_A_DAY - 3):
        stored(world, asker)
    not_theirs = str(new_asker(world).unit_id)
    system = system_actor(world.company.id)
    set_access(world.admin, asker.owner.person_id, active=False)
    ladder: list[tuple[str, dict[str, Any]]] = [
        ("login_disabled", {"unit_id": not_theirs, "follows_id": str(waiting)}),
        ("not_the_askers_home", {"unit_id": not_theirs, "follows_id": str(waiting)}),
        ("cannot_be_followed", {"follows_id": str(waiting)}),
        ("already_followed", {"follows_id": str(denied)}),
        ("too_many_today", {}),
    ]
    for code, more in ladder:
        before = table_counts()
        outcome = run_command(SUBMIT, _payload(asker, **more), system)
        assert ended(outcome) == ("rejected_invalid", code)
        assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
        if code == "login_disabled":
            set_access(world.admin, asker.owner.person_id, active=True)


def test_only_the_system_sends_a_request(world: World, asker: Asker) -> None:
    """protects="The commands": no staff member and no agent sends in an
    owner's name;
    fails_when=a staff member of any role or an agent carries it out, or
    the command is no control command;
    no_claim=the action layer's own tests hold every level of an agent.
    """
    assert SUBMIT in CONTROL_COMMANDS
    assert get_command(SUBMIT).permission_roles == frozenset()
    assert get_command(SUBMIT).agent_may_execute is False
    for actor in (*world.actors.values(), world.agent):
        outcome = run_command(SUBMIT, _payload(asker), actor)
        assert ended(outcome) == ("denied_permission", "forbidden")
    for role in world.actors:
        response = post_command(world.client(role), SUBMIT, _payload(asker))
        assert response.status_code == 403
    set_company(world.company.id)
    assert not ArchitecturalRequest.objects.exists()


@pytest.mark.parametrize(
    "changed",
    [
        {"text": ""},
        {"text": " \n\t "},
        {"text": "a" * 2_001},
        {"text": "A fence\x00."},
        {"kind": "pool"},
        {"kind": None},
        {"press_id": "not-a-press"},
        {"portal_user_id": str(MISSING)},
        {"sent_on": "2025-01-01"},
    ],
)
def test_a_body_that_is_not_valid_stores_nothing(
    world: World, asker: Asker, changed: dict[str, Any]
) -> None:
    """protects="Endpoints": a body with a wrong value or another name is
    422, and whose request it is cannot be said in it;
    fails_when=one is taken, or anything is written;
    no_claim=the longest text is taken by the test below.
    """
    before = table_counts()
    body = {
        "press_id": str(uuid4()),
        "unit_id": str(asker.unit_id),
        "kind": "fence",
        "text": TEXT,
        "follows_id": None,
        **changed,
    }
    assert asker.client.post(OWN, body).status_code == 422
    set_company(world.company.id)
    assert table_counts() == before


def test_a_text_is_kept_as_it_was_typed(world: World, asker: Asker) -> None:
    """protects=criterion 20 and rule 7: a text is data, and 2,000
    characters of it are taken;
    fails_when=markup is changed or the longest text is refused;
    no_claim=how a page shows it is the page's test.
    """
    for text in ("<b>Fence</b> & {{ gate }}", "é" * 2_000):
        assert post_request(asker, text).json()["text"] == text


def test_a_request_needs_an_owners_session(world: World, asker: Asker) -> None:
    """protects=criterion 2: only an owner's session opens the owner's two
    endpoints, and sending takes the CSRF token;
    fails_when=a staff session, or none, reads or sends, or a POST without
    the token is taken;
    no_claim=a vendor's session is test_readings.py's.
    """
    for client in (ApiClient(), world.client("admin")):
        assert _refusal(client.get(OWN)) == (401, UNAUTHORIZED)
        assert client.post(OWN, {}).status_code == 401
    body = {
        "press_id": str(uuid4()),
        "unit_id": str(asker.unit_id),
        "kind": "fence",
        "text": TEXT,
        "follows_id": None,
    }
    assert asker.client.post(OWN, body, csrf=False).status_code == 403


def test_an_id_of_another_company_is_not_found(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects="The commands": an id that is not the company's is refused
    `not_found` before any rule is asked;
    fails_when=a login, a home or an earlier request that is not there
    ends in anything else;
    no_claim=the shared test of two companies covers staff's commands.
    """
    names: dict[str, UUID] = {
        "portal_user_id": MISSING,
        "unit_id": two_companies.b.unit_ids[0],
        "follows_id": MISSING,
    }
    for name, value in names.items():
        outcome = run_command(
            SUBMIT,
            _payload(asker, **{name: str(value)}),
            system_actor(world.company.id),
        )
        assert ended(outcome) == ("rejected_invalid", "not_found"), name
        assert audit_entry_of(outcome).association_id is None
