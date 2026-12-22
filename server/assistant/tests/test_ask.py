"""Asking a question (criteria 2 and 3 of
docs/specs/m4-3-homeowner-assistant.md): what the endpoint and the command
behind it carry out and refuse. Every test is rolled back; two presses at
once are test_real_commit.py's.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.registry import CONTROL_COMMANDS, get_command
from actions.tests.world import World, audit_entry_of, post_command, table_counts
from assistant.models import MAX_QUESTION_LENGTH, QUESTIONS_A_DAY, OwnerQuestion
from assistant.tests.support import (
    ASK,
    NOT_FOUND,
    OWN,
    TEXT,
    UNAUTHORIZED,
    Asker,
    asked,
    ended,
    new_asker,
    post_question,
)
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, run_command
from ledger.tests.actors import system_actor
from portal.models import PortalUser
from portal.tests.support import read_today, set_access, set_owners
from tenancy.context import set_company

pytestmark = pytest.mark.django_db


def _payload(asker: Asker, **more: Any) -> dict[str, Any]:
    return {
        "portal_user_id": str(asker.login_id),
        "unit_id": str(asker.unit_id),
        "text": TEXT,
        **more,
    }


def test_an_owner_asks_and_reads_the_question(world: World, asker: Asker) -> None:
    """protects=criterion 2 and proposed rule 2: a question is stored for
    the session's login and the home the owner chose, on the database's
    day, and its owner reads that the staff have it;
    fails_when=the row, the answer or the one audit entry differs, or a
    surrounding space is kept;
    no_claim=the reply is test_finish.py's.
    """
    response = post_question(asker, f"  {TEXT}\n")
    assert response.status_code == 200, response.content
    assert "no-store" in response["Cache-Control"]
    set_company(world.company.id)
    question = OwnerQuestion.objects.get()
    assert question.portal_user_id == asker.login_id
    assert question.unit_id == asker.unit_id
    assert question.association_id == world.company.association_ids[0]
    assert question.asked_on == read_today().date
    assert question.text == TEXT
    assert response.json() == {
        "id": str(question.id),
        "unit": {"id": str(asker.unit_id), "label": question.unit.label},
        "asked_on": question.asked_on.isoformat(),
        "text": TEXT,
        "state": "with_staff",
        "answer": None,
        "person_asked": False,
        "may_ask_for_a_person": False,
        "reply": None,
    }
    entry = AuditEntry.objects.get(command_name=ASK)
    assert (entry.actor_type, entry.outcome) == ("system", "executed")
    assert entry.association_id == question.association_id


def test_the_same_press_sent_twice_asks_once(world: World, asker: Asker) -> None:
    """protects=criterion 3: a press sent twice asks once, and another
    text under a press that was used is refused;
    fails_when=a second row is stored, the two answers differ, or the
    changed text is stored;
    no_claim=nothing of two at one moment.
    """
    press = uuid4()
    first, second = (post_question(asker, press_id=press) for _ in range(2))
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    other = post_question(asker, "Another question?", press_id=press)
    assert (other.status_code, other.json()) == (409, {"error": "key_reuse_mismatch"})
    set_company(world.company.id)
    assert OwnerQuestion.objects.count() == 1


def test_the_eleventh_question_of_a_day_is_refused(world: World, asker: Asker) -> None:
    """protects=criterion 3 and decision 8: ten questions a login a day;
    fails_when=the tenth is refused, the eleventh is stored or answers
    anything but 409 `too_many_today`, another owner is counted with this
    one, or a question of the day before is counted;
    no_claim=the day before is a row written around the command.
    """
    assert QUESTIONS_A_DAY == 10
    login = PortalUser.objects.get(pk=asker.login_id)
    for _ in range(3):
        OwnerQuestion.objects.create(
            company_id=world.company.id,
            portal_user_id=login.id,
            unit_id=asker.unit_id,
            association_id=world.company.association_ids[0],
            asked_on=read_today().plus(-1),
            text="Yesterday's.",
        )
    for number in range(QUESTIONS_A_DAY):
        asked(world, asker, f"Question {number}?")
    response = post_question(asker, "One more?")
    assert (response.status_code, response.json()) == (
        409,
        {"error": "too_many_today"},
    )
    set_company(world.company.id)
    assert not OwnerQuestion.objects.filter(text="One more?").exists()
    asked(world, new_asker(world), "Mine is the first.")


def test_an_owner_asks_only_about_a_home_they_own_today(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects=criterion 2: another's home, a home that was sold, another
    company's and one that does not exist are one and the same 404;
    fails_when=one of them is asked about, or answers anything else;
    no_claim=a home bought for tomorrow is the ownership rule's own test.
    """
    sold = world.fresh_unit()
    set_owners(world.admin, sold, [asker.owner.person_id])
    set_owners(
        world.admin,
        sold,
        [new_asker(world).owner.person_id],
        start_date=read_today().iso,
    )
    for unit_id in (
        world.company.unit_ids[0],
        sold,
        two_companies.b.unit_ids[0],
        uuid4(),
    ):
        response = post_question(asker, unit_id=unit_id)
        assert (response.status_code, response.json()) == (404, NOT_FOUND), unit_id
    set_company(world.company.id)
    assert not OwnerQuestion.objects.exists()


@pytest.mark.parametrize(
    "text", ["", " \n ", "x" * (MAX_QUESTION_LENGTH + 1), "May I\x00 paint?"]
)
def test_a_text_that_cannot_be_asked_is_refused(
    world: World, asker: Asker, text: str
) -> None:
    """protects=decision 8: a question is 1 to 1,000 characters;
    fails_when=an empty, an overlong or a NUL text is stored, or answers
    anything but 422;
    no_claim=nothing of what a text says.
    """
    assert post_question(asker, text).status_code == 422
    set_company(world.company.id)
    assert not OwnerQuestion.objects.exists()


def test_the_longest_text_is_kept_whole(world: World, asker: Asker) -> None:
    """protects=decision 8: 1,000 characters of any script fit;
    fails_when=the text is refused or cut;
    no_claim=nothing of how a page shows it.
    """
    text = "é" * MAX_QUESTION_LENGTH
    question_id = asked(world, asker, text)
    assert OwnerQuestion.objects.get(pk=question_id).text == text


def test_the_login_is_the_sessions_and_never_the_bodys(
    world: World, asker: Asker
) -> None:
    """protects=proposed rule 2: the session says whose question it is;
    fails_when=a body that names a login is taken;
    no_claim=nothing more.
    """
    other = new_asker(world)
    response = asker.client.post(
        OWN,
        {
            "press_id": str(uuid4()),
            "unit_id": str(asker.unit_id),
            "text": TEXT,
            "portal_user_id": str(other.login_id),
        },
    )
    assert response.status_code == 422
    set_company(world.company.id)
    assert not OwnerQuestion.objects.exists()


def test_a_missing_csrf_token_is_refused(world: World, asker: Asker) -> None:
    """protects=the CSRF check of "Endpoints";
    fails_when=a post with no token is carried out;
    no_claim=nothing more.
    """
    assert post_question(asker, csrf=False).status_code == 403
    set_company(world.company.id)
    assert not OwnerQuestion.objects.exists()


def test_a_login_that_was_shut_asks_nothing(world: World, asker: Asker) -> None:
    """protects=`login_disabled` of "The commands": a login that is off
    asks nothing, by its session or by the command;
    fails_when=either stores a question;
    no_claim=nothing more.
    """
    set_access(world.admin, asker.owner.person_id, False)
    response = post_question(asker)
    assert (response.status_code, response.json()) == (401, UNAUTHORIZED)
    set_company(world.company.id)
    outcome = run_command(ASK, _payload(asker), system_actor(world.company.id))
    assert ended(outcome) == ("rejected_invalid", "login_disabled")
    assert not OwnerQuestion.objects.exists()


def test_neither_staff_nor_an_agent_asks_for_an_owner(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects="The commands": only the system asks, so nobody can put
    words in an owner's mouth;
    fails_when=a staff role or an agent is let through, an agent's call is
    proposed, or the command names the other company's login;
    no_claim=the one module that builds the system actor is held by
    actions/tests/test_permissions.py.
    """
    assert ASK in CONTROL_COMMANDS
    assert get_command(ASK).permission_roles == frozenset()
    before = table_counts()["owner_question"]
    for role in world.actors:
        response = post_command(world.client(role), ASK, _payload(asker))
        assert response.status_code == 403, role
    set_company(world.company.id)
    outcome = run_command(ASK, _payload(asker), world.agent)
    assert ended(outcome) == ("denied_permission", "forbidden")
    assert audit_entry_of(outcome).proposal_id is None
    set_company(two_companies.b.id)
    theirs = PortalUser.objects.values_list("id", flat=True).first()
    set_company(world.company.id)
    for missing in (theirs, UUID(int=1)):
        outcome = run_command(
            ASK,
            _payload(asker, portal_user_id=str(missing)),
            system_actor(world.company.id),
        )
        assert ended(outcome) == ("rejected_invalid", "not_found")
    assert table_counts()["owner_question"] == before


def test_no_other_session_opens_the_owners_endpoints(world: World) -> None:
    """protects=criterion 2 and portal rule 2: a staff session, a vendor's
    and none open none of the owner's three endpoints;
    fails_when=one answers anything but 401;
    no_claim=the vendor's session is test_who_reads.py's.
    """
    for client in (world.client("admin"), ApiClient()):
        for response in (
            client.get(OWN),
            client.get(f"{OWN}/{uuid4()}"),
            client.post(
                OWN,
                {"press_id": str(uuid4()), "unit_id": str(uuid4()), "text": TEXT},
            ),
        ):
            assert (response.status_code, response.json()) == (401, UNAUTHORIZED)
