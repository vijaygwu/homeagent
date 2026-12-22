"""The answer inside the request (criteria 15 and 18 of
docs/specs/m4-3-homeowner-assistant.md, and "Which way it runs"): with the
setting on, the stand-in reads a question in the request that stores it, and
the question is stored whatever the stand-in did. Every test is rolled back.
"""

import json
from typing import Any
from uuid import uuid4

import pytest

from actions.models import Agent, Proposal
from actions.tests.world import World, table_counts
from agents.homeowner_assistant import AGENT_NAME, questions_to_answer
from agents.homeowner_assistant_model import StandInHomeownerModel
from assistant.models import AssistantReading, OwnerQuestion
from assistant.tests.support import (
    OWN,
    POST,
    REPLY,
    STAFF,
    Asker,
    asked,
    decide,
    post_question,
    reply,
)
from tenancy.context import set_company

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("the_stand_in_reads")]


def _waiting(world: World) -> dict[str, int]:
    """The shell's counts of questions and of everything on Work."""
    body = world.client("admin").get("/api/work/waiting").json()
    return {name: body[name] for name in ("owner_questions", "work")}


def _read_by_staff(world: World, question_id: Any) -> dict[str, Any]:
    body: dict[str, Any] = world.client("manager").get(f"{STAFF}/{question_id}").json()
    return body


def test_a_suggested_question_waits_as_a_proposal_at_once(
    world: World, asker: Asker
) -> None:
    """protects="Which way it runs": the request that stores a suggested
    question has the stand-in read it, and the answer waits for a person;
    fails_when=the owner is shown the draft or told another state, no
    proposal waits, or its approval shows the owner anything but the
    balance with its two figures;
    no_claim=the stand-in's picks for the six are held to the answer key by
    agents/tests/test_homeowner_assistant_model.py.
    """
    response = post_question(asker, "How  much do I owe?")
    assert response.status_code == 200, response.content
    shown = response.json()
    assert (shown["state"], shown["answer"]) == ("with_staff", None)
    set_company(world.company.id)
    question = OwnerQuestion.objects.get()
    reading = AssistantReading.objects.get(question_id=question.id)
    assert (reading.outcome, reading.disposition) == ("proposed", "usable")
    assert (reading.model, reading.input_tokens) == ("stand-in", 0)
    assert Agent.objects.get(name=AGENT_NAME).id == reading.agent_id
    one = _read_by_staff(world, question.id)
    assert (one["status"], one["why"]) == ("to_approve", [])
    set_company(world.company.id)
    assert reading.proposal_id is not None
    assert decide(world, "approve_proposal", reading.proposal_id).outcome == "executed"
    after = asker.client.get(f"{OWN}/{question.id}").json()
    assert after["state"] == "answered"
    (part,) = after["answer"]["parts"]
    assert [(figure["name"], figure["value"]) for figure in part["figures"]] == [
        ("owed", "$0.00"),
        ("paid_ahead", "$0.00"),
    ]


def test_any_other_question_goes_to_the_staff_at_once(
    world: World, asker: Asker
) -> None:
    """protects="The stand-in and the demo": a question the stand-in does
    not know needs a person as soon as it is asked, and waits in the counts;
    fails_when=its status, the reason or a count is another, or an answer
    waits;
    no_claim=the words are the page's.
    """
    before = _waiting(world)
    question_id = asked(world, asker)
    one = _read_by_staff(world, question_id)
    assert (one["status"], one["why"]) == ("needs_person", ["not_answered"])
    assert _waiting(world) == {name: count + 1 for name, count in before.items()}
    set_company(world.company.id)
    assert not Proposal.objects.filter(command_name=POST).exists()
    item = asker.client.get(f"{OWN}/{question_id}").json()
    assert item["state"] == "with_staff"


def test_a_press_sent_twice_is_read_once(world: World, asker: Asker) -> None:
    """protects=criterion 3 with the stand-in on: the same press asks once
    and is read once;
    fails_when=a second reading or proposal is stored, or the two answers
    differ;
    no_claim=two at one moment are the committing tests'.
    """
    press = uuid4()
    first, second = (
        post_question(asker, "How much do I owe?", press_id=press) for _ in range(2)
    )
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    set_company(world.company.id)
    assert AssistantReading.objects.count() == 1
    assert Proposal.objects.filter(command_name=POST).count() == 1


class _Broken(Exception):
    """An error of the test's."""


@pytest.mark.parametrize("where", ["in the stand-in", "in the database"])
def test_a_failure_leaves_the_question_stored_and_new(
    world: World,
    asker: Asker,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    where: str,
) -> None:
    """protects=criterion 18 and proposed rule 6: an error raised as the
    stand-in reads leaves the question stored and `new`, its owner reads
    that the staff have it, the staff can reply, and no word of it is
    logged;
    fails_when=the request fails, the question is lost, a row of the reading
    is left, the owner's state is another, or the log holds the question's
    text, which the error raised here does;
    no_claim=the error is the test's.
    """
    text = "Marmalade on my doorstep?"

    def breaks(self: Any, request: Any) -> Any:
        if where == "in the database":
            # Leaves the transaction aborted up to the savepoint.
            OwnerQuestion.objects.extra(where=["no_such_column = 1"]).exists()
        raise _Broken(request.question.text)

    monkeypatch.setattr(StandInHomeownerModel, "answer", breaks)
    before = table_counts()
    response = post_question(asker, text)
    assert response.status_code == 200, response.content
    assert (response.json()["state"], response.json()["text"]) == ("with_staff", text)
    set_company(world.company.id)
    question = OwnerQuestion.objects.get()
    assert question.text == text
    changed = {
        table for table, count in table_counts().items() if count != before[table]
    }
    # The question's own row, its call's result and its entry in the log.
    assert changed == {"owner_question", "command_result", "audit_entry"}
    (line,) = [one for one in caplog.records if one.name == "assistant.answering"]
    said = line.getMessage()
    assert str(question.id) in said and "Marmalade" not in caplog.text
    assert line.exc_info is None
    one = _read_by_staff(world, question.id)
    assert (one["status"], one["why"]) == ("new", ["not_read"])
    set_company(world.company.id)
    assert reply(world.actors["manager"], question.id).outcome == "executed"


def test_with_the_stand_in_off_a_question_waits_for_the_runner_and_for_staff(
    world: World, asker: Asker, settings: Any
) -> None:
    """protects=criterion 15: with the setting off and no runner running, a
    question nothing has read is the runner's to take, and stands on the
    staff's list and on Work, where a person can reply to it;
    fails_when=the request reads it, its owner is told another state, it is
    in neither list, or the reply is refused;
    no_claim=the item on Work is test_work_and_log.py's.
    """
    settings.ASSISTANT_STAND_IN = False
    before = _waiting(world)
    question_id = asked(world, asker, "How much do I owe?")
    assert asker.client.get(f"{OWN}/{question_id}").json()["state"] == "looking"
    items = world.client("read_only").get(STAFF, {"status": "waiting"}).json()["items"]
    assert [(item["id"], item["status"]) for item in items] == [
        (str(question_id), "new")
    ]
    assert _waiting(world) == {name: count + 1 for name, count in before.items()}
    set_company(world.company.id)
    assert not AssistantReading.objects.exists()
    assert questions_to_answer(world.company.id) == [question_id]
    response = world.client("manager").post(
        f"/api/commands/{REPLY}",
        {
            "idempotency_key": uuid4().hex,
            "payload": {"question_id": str(question_id), "reply": "Nothing."},
        },
    )
    assert response.status_code == 200, response.content
    set_company(world.company.id)
    assert questions_to_answer(world.company.id) == []
    assert "Nothing." in json.dumps(asker.client.get(OWN).json())
