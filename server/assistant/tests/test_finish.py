"""A person finishes a question: a reply, or a closing without one
(criteria 13 to 15 of docs/specs/m4-3-homeowner-assistant.md, part 1a's
share). Every test is rolled back; two at once are test_real_commit.py's.
"""

from typing import Any

import pytest

from actions.models import AutonomySetting, Proposal
from actions.registry import CONTROL_COMMANDS, get_command
from actions.tests.world import World, post_command
from assistant.models import MAX_REPLY_LENGTH, OwnerQuestion, OwnerQuestionHandling
from assistant.status import (
    OWNER_QUESTION_STATUSES,
    Standing,
    owner_question_status,
    owner_questions_with_status,
    owner_state,
    standings_of,
)
from assistant.tests.support import (
    CLOSE,
    REPLY,
    STAFF,
    Asker,
    asked,
    close,
    decide,
    drafted,
    ended,
    log,
    posted,
    reply,
)
from conftest import ApiClient, TwoCompanies, run_command
from ledger.tests.actors import system_actor
from tenancy.context import set_company

pytestmark = pytest.mark.django_db

FINISHING = (REPLY, CLOSE)


def _payload(command: str, question_id: Any) -> dict[str, Any]:
    payload = {"question_id": str(question_id)}
    return payload if command == CLOSE else {**payload, "reply": "Yes."}


def test_a_reply_is_stored_with_its_person(world: World, asker: Asker) -> None:
    """protects=criterion 15: a person replies to a question nothing has
    read, with no runner running;
    fails_when=the handling differs, or names another person;
    no_claim=what the owner reads is test_readings.py's.
    """
    question_id = asked(world, asker)
    outcome = reply(world.actors["manager"], question_id, "  Yes, any colour.\n")
    assert ended(outcome) == ("executed", None)
    row = OwnerQuestionHandling.objects.get()
    assert (row.question_id, row.kind, row.reply) == (
        question_id,
        "replied",
        "Yes, any colour.",
    )
    assert row.staff_user_id == world.actors["manager"].id


@pytest.mark.parametrize("first", FINISHING)
@pytest.mark.parametrize("second", FINISHING)
def test_a_question_is_finished_once(
    world: World, asker: Asker, first: str, second: str
) -> None:
    """protects=criterion 13's share: a question is replied to or closed
    once, and the second is refused by its own code;
    fails_when=a second handling is stored, or the second ends anything
    but `already_finished`;
    no_claim=the two are sent one after the other here.
    """
    question_id = asked(world, asker)
    actor = world.actors["accountant"]
    assert ended(run_command(first, _payload(first, question_id), actor)) == (
        "executed",
        None,
    )
    assert ended(run_command(second, _payload(second, question_id), actor)) == (
        "rejected_invalid",
        "already_finished",
    )
    assert OwnerQuestionHandling.objects.count() == 1


@pytest.mark.parametrize("command", FINISHING)
def test_only_a_person_finishes_a_question(
    world: World, asker: Asker, command: str
) -> None:
    """protects="The commands": admin, manager and accountant, never an
    agent at any level, never the system, never the read-only role;
    fails_when=another is let through, or an agent's call at a stored
    `auto` is carried out;
    no_claim=set_autonomy_level's refusal is the registry's own test.
    """
    found = get_command(command)
    assert found.permission_roles == {"admin", "manager", "accountant"}
    assert found.agent_may_execute is False and command not in CONTROL_COMMANDS
    question_id = asked(world, asker)
    payload = _payload(command, question_id)
    denied = ("denied_permission", "forbidden")
    assert ended(run_command(command, payload, world.actors["read_only"])) == denied
    system = system_actor(world.company.id)
    assert ended(run_command(command, payload, system)) == denied
    AutonomySetting.objects.create(
        company_id=world.company.id, command_name=command, level="auto"
    )
    outcome = run_command(command, payload, world.agent)
    assert outcome.outcome == "proposed"
    assert Proposal.objects.filter(command_name=command, status="pending").count() == 1
    assert not OwnerQuestionHandling.objects.exists()


@pytest.mark.parametrize("command", FINISHING)
def test_another_companys_question_is_not_found(
    world: World, asker: Asker, two_companies: TwoCompanies, command: str
) -> None:
    """protects=the fence: a person finishes only their company's
    questions;
    fails_when=B's admin finishes A's question or learns that it exists;
    no_claim=nothing more.
    """
    question_id = asked(world, asker)
    b = two_companies.b
    client = ApiClient()
    assert client.login(b.admin_email).status_code == 200
    response = post_command(client, command, _payload(command, question_id))
    assert response.status_code == 404, response.content
    assert response.json()["error_code"] == "not_found"
    set_company(world.company.id)
    assert not OwnerQuestionHandling.objects.exists()


@pytest.mark.parametrize("text", ["", "  ", "x" * (MAX_REPLY_LENGTH + 1)])
def test_a_reply_has_a_text(world: World, asker: Asker, text: str) -> None:
    """protects="The tables": a reply is 1 to 4,000 characters;
    fails_when=an empty or a longer one is stored;
    no_claim=nothing of what it says.
    """
    outcome = reply(world.actors["admin"], asked(world, asker), text)
    assert ended(outcome) == ("rejected_invalid", "validation_error")
    assert not OwnerQuestionHandling.objects.exists()


def test_the_status_is_one_rule(world: World, asker: Asker, settings: Any) -> None:
    """protects=criterion 14: a company with a question in each status
    lists each under its own name, `waiting` holds the three that are not
    finished, and the owner's states follow the table;
    fails_when=the rule for a row and the rule for a statement differ, or
    a state is another;
    no_claim=the ways to one status are the next test's.
    """
    ids = {
        status: asked(world, asker, f"{status}?") for status in OWNER_QUESTION_STATUSES
    }
    manager = world.actors["manager"]
    drafted(world, ids["to_approve"])
    assert log(world, ids["needs_person"]).outcome == "executed"
    posted(world, ids["answered"])
    reply(manager, ids["replied"])
    close(manager, ids["closed"])
    client = world.client("read_only")
    for status, question_id in ids.items():
        set_company(world.company.id)
        found = OwnerQuestion.objects.filter(owner_questions_with_status(status))
        assert [question.id for question in found] == [question_id]
        standing = standings_of([question_id])[question_id]
        assert owner_question_status(standing) == status
        listed = client.get(STAFF, {"status": status}).json()["items"]
        assert [(row["id"], row["status"]) for row in listed] == [
            (str(question_id), status)
        ]
    waiting = client.get(STAFF, {"status": "waiting"}).json()["items"]
    assert [row["id"] for row in waiting] == [
        str(ids[status]) for status in ("needs_person", "to_approve", "new")
    ]
    assert owner_question_status(Standing()) == "new"
    settings.ASSISTANT_STAND_IN = False
    states = {status: owner_state(status) for status in OWNER_QUESTION_STATUSES}
    assert states == {
        "new": "looking",
        "to_approve": "with_staff",
        "needs_person": "with_staff",
        "answered": "answered",
        "replied": "answered",
        "closed": "closed",
    }
    # Where the stand-in answers in the request, nothing comes for a new
    # one later.
    settings.ASSISTANT_STAND_IN = True
    assert owner_state("new") == "with_staff"
    set_company(world.company.id)
    with pytest.raises(ValueError, match="no status"):
        owner_questions_with_status("waiting")


@pytest.mark.parametrize(
    ("reading", "decision", "status"),
    [
        ({}, None, "to_approve"),
        ({}, "approve_proposal", "answered"),
        ({}, "reject_proposal", "needs_person"),
        ({"codes": ["report"]}, None, "to_approve"),
        ({"codes": ["report"]}, "approve_proposal", "needs_person"),
        (
            {"left_out": [{"pick": 2, "rule": "repeated"}]},
            "approve_proposal",
            "needs_person",
        ),
    ],
)
def test_a_draft_leads_to_a_status(
    world: World,
    asker: Asker,
    reading: dict[str, Any],
    decision: str | None,
    status: str,
) -> None:
    """protects=criteria 5 and 14: what was left open keeps the question
    with a person after its answer is posted, and a rejected draft goes to
    one;
    fails_when=the row's rule or the statement's gives another;
    no_claim=nothing more.
    """
    question_id = asked(world, asker)
    proposal_id = drafted(world, question_id, **reading)
    if decision is not None:
        assert ended(decide(world, decision, proposal_id)) == ("executed", None)
    assert owner_question_status(standings_of([question_id])[question_id]) == status
    held = {
        each: OwnerQuestion.objects.filter(owner_questions_with_status(each)).exists()
        for each in OWNER_QUESTION_STATUSES
    }
    assert held == {each: each == status for each in OWNER_QUESTION_STATUSES}
