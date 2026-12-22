"""What the assistant read of a question, and an owner who asks for a person
after an answer (criteria 13, 14 and 16 of
docs/specs/m4-3-homeowner-assistant.md). Every test is rolled back; two
runs at once are test_real_commit.py's.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from assistant.models import AssistantReading, PersonAsked
from assistant.status import standings_of
from assistant.tests.support import (
    CLOSE,
    MISSING,
    NOT_FOUND,
    OWN,
    PERSON,
    POST,
    READ,
    REPLY,
    STAFF,
    Asker,
    answer_payload,
    asked,
    close,
    decide,
    drafted,
    ended,
    log,
    new_asker,
    posted,
    reading_payload,
    reply,
    section_pick,
)
from conftest import ApiClient, agent_actor, executed, run_command
from ledger.tests.actors import system_actor
from tenancy.context import set_company

pytestmark = pytest.mark.django_db


def test_a_question_is_read_once(world: World, asker: Asker) -> None:
    """protects=criterion 13's share: one reading a question, and none of
    a finished one;
    fails_when=a second is stored, or one after a person's reply;
    no_claim=two at once are the committing test's.
    """
    first, second = asked(world, asker), asked(world, asker, "Another?")
    assert ended(log(world, first)) == ("executed", None)
    again = run_command(
        READ, reading_payload(world, first), system_actor(world.company.id)
    )
    assert ended(again) == ("rejected_invalid", "already_read")
    reply(world.actors["manager"], second)
    assert ended(log(world, second)) == ("rejected_invalid", "already_finished")
    assert AssistantReading.objects.count() == 1


def test_only_the_system_logs_a_reading(world: World, asker: Asker) -> None:
    """protects="The commands": no person and no agent logs a reading;
    fails_when=one of them does;
    no_claim=nothing more.
    """
    payload = reading_payload(world, asked(world, asker))
    for actor in (world.admin, world.agent):
        assert run_command(READ, payload, actor).outcome == "denied_permission"
    assert not AssistantReading.objects.exists()


def test_a_readings_proposal_is_the_one_that_waits_for_it(
    world: World, asker: Asker
) -> None:
    """protects="The tables": a reading names the pending proposal of its
    own agent about its own question;
    fails_when=another question's, another command's, another agent's or a
    decided one is taken;
    no_claim=nothing more.
    """
    first, second = asked(world, asker), asked(world, asker, "Another?")
    other = world.propose(POST, answer_payload(second, section_pick(world)))
    of_another_command = world.pending_proposal()
    decided = world.propose(POST, answer_payload(first, section_pick(world)))
    assert decide(world, "reject_proposal", decided).outcome == "executed"
    theirs = agent_actor(
        UUID(
            executed("create_agent", {"name": "A Second Agent"}, world.admin)[
                "agent_id"
            ]
        )
    )
    by_another = run_command(POST, answer_payload(first, section_pick(world)), theirs)
    assert by_another.result is not None
    for proposal_id in (
        other,
        of_another_command,
        decided,
        by_another.result["proposal_id"],
    ):
        outcome = log(
            world,
            first,
            outcome="proposed",
            disposition="usable",
            codes=[],
            proposal_id=str(proposal_id),
        )
        assert ended(outcome) == ("rejected_invalid", "proposal_mismatch")
    # An answer a person posted is no agent's.
    answer_id = posted(world, first)
    outcome = log(
        world,
        first,
        outcome="answered",
        disposition="usable",
        codes=[],
        answer_id=str(answer_id),
    )
    assert ended(outcome) == ("rejected_invalid", "answer_mismatch")


@pytest.mark.parametrize(
    "changed",
    [
        {"disposition": "usable"},
        {"outcome": "proposed", "disposition": "usable"},
        {"outcome": "answered", "disposition": "usable"},
        {"proposal_id": str(MISSING)},
        {"codes": ["A sentence of the model's own."]},
        {"left_out": [{"pick": 1, "rule": "A sentence of the model's own."}]},
        {"left_out": [{"pick": 1, "rule": "malformed", "text": "A sentence."}]},
        {
            "left_out": [
                {"pick": 2, "rule": "malformed"},
                {"pick": 1, "rule": "malformed"},
            ]
        },
        {"left_out": [{"pick": 7, "rule": "malformed"}]},
        {"reason": "A sentence of the model's own."},
    ],
)
def test_a_reading_has_no_place_for_a_text(
    world: World, asker: Asker, changed: dict[str, Any]
) -> None:
    """protects=criterion 7's share: a reading holds codes and places
    alone, and its fields go with its outcome;
    fails_when=one of these is stored;
    no_claim=the runner's own share is its test's.
    """
    outcome = log(world, asked(world, asker), **changed)
    assert ended(outcome) == ("rejected_invalid", "validation_error")
    assert not AssistantReading.objects.exists()


def _ask_for_a_person(asker: Asker, question_id: UUID, csrf: bool = True) -> Any:
    return asker.client.post(f"{OWN}/{question_id}/person", {}, csrf=csrf)


def test_an_owner_asks_for_a_person_once(world: World, asker: Asker) -> None:
    """protects=criterion 16 and proposed rule 7: an answered question goes
    back to the staff, once, and the answer stays on the page;
    fails_when=the question does not wait for a person, the answer is
    gone, a second row is stored, or it is offered again;
    no_claim=the button is the page's.
    """
    question_id = asked(world, asker)
    posted(world, question_id)
    shown = asker.client.get(f"{OWN}/{question_id}").json()
    assert (shown["state"], shown["may_ask_for_a_person"]) == ("answered", True)
    for _ in range(2):
        response = _ask_for_a_person(asker, question_id)
        assert response.status_code == 200, response.content
        assert "no-store" in response["Cache-Control"]
        after = response.json()
        assert after == {
            **shown,
            "state": "with_staff",
            "person_asked": True,
            "may_ask_for_a_person": False,
        }
    assert PersonAsked.objects.count() == 1
    one = world.client("manager").get(f"{STAFF}/{question_id}").json()
    assert (one["status"], one["why"]) == ("needs_person", ["person_asked"])


def test_a_person_is_asked_for_only_after_an_answer(world: World, asker: Asker) -> None:
    """protects=criterion 16: with no answer, and after a person finished,
    there is nothing to send on;
    fails_when=a row is stored, or the code is another;
    no_claim=nothing more.
    """
    fresh, finished = asked(world, asker), asked(world, asker, "Another?")
    answer_id = posted(world, finished)
    executed(
        REPLY,
        {
            "question_id": str(finished),
            "reply": "More.",
            "answer_seen": str(answer_id),
        },
        world.actors["manager"],
    )
    for question_id, code in ((fresh, "not_answered"), (finished, "already_finished")):
        response = _ask_for_a_person(asker, question_id)
        assert (response.status_code, response.json()) == (409, {"error": code})
    assert not PersonAsked.objects.exists()


def test_only_the_asker_sends_their_question_on(world: World, asker: Asker) -> None:
    """protects=criterion 2 for the new endpoint: another owner's question
    and none at all are one 404, no session is let in and none without the
    token, and the command refuses another login;
    fails_when=a row is stored or an answer differs;
    no_claim=nothing more.
    """
    question_id = asked(world, asker)
    posted(world, question_id)
    other = new_asker(world)
    for who, which in ((other, question_id), (asker, MISSING)):
        response = _ask_for_a_person(who, which)
        assert (response.status_code, response.json()) == (404, NOT_FOUND)
    assert _ask_for_a_person(asker, question_id, csrf=False).status_code == 403
    for client in (ApiClient(), world.client("admin")):
        response = client.post(f"{OWN}/{question_id}/person", {})
        assert response.status_code == 401
    set_company(world.company.id)
    payload = {"portal_user_id": str(other.login_id), "question_id": str(question_id)}
    system = system_actor(world.company.id)
    assert run_command(PERSON, payload, system).outcome == "denied_permission"
    mine = {**payload, "portal_user_id": str(asker.login_id)}
    assert run_command(PERSON, mine, world.admin).outcome == "denied_permission"
    assert not PersonAsked.objects.exists()


def test_a_person_who_did_not_see_the_answer_is_told(
    world: World, asker: Asker
) -> None:
    """protects=criterion 13: with `answer_seen` a reply to an answered
    question is carried out and the owner reads both, and without it, or
    with another id, it is refused;
    fails_when=a reply lands on an answer its writer never saw, or the
    owner loses one of the two;
    no_claim=two at once are the committing test's.
    """
    question_id = asked(world, asker)
    answer_id = posted(world, question_id)
    manager = world.actors["manager"]
    for command in (REPLY, CLOSE):
        for seen in ({}, {"answer_seen": str(uuid4())}):
            payload = {"question_id": str(question_id), **seen}
            if command == REPLY:
                payload["reply"] = "Yes."
            outcome = run_command(command, payload, manager)
            assert ended(outcome) == ("rejected_invalid", "answered_meanwhile")
    seen = {"question_id": str(question_id), "answer_seen": str(answer_id)}
    # Nothing is left open: there is nothing to close.
    assert ended(run_command(CLOSE, seen, manager)) == (
        "rejected_invalid",
        "nothing_open",
    )
    executed(REPLY, {**seen, "reply": "And a hamster too."}, manager)
    item = asker.client.get(f"{OWN}/{question_id}").json()
    assert item["state"] == "answered"
    assert item["reply"]["text"] == "And a hamster too."
    assert item["answer"]["parts"][0]["kind"] == "section"


def test_a_later_field_is_left_out_of_what_is_stored() -> None:
    """protects=due day rule 3: a call sent before `answer_seen` was a
    field keeps its hash;
    fails_when=a payload without it dumps it;
    no_claim=the hash itself is the action layer's.
    """
    from assistant.commands.close_owner_question import CloseOwnerQuestionPayload

    question_id, answer_id = uuid4(), uuid4()
    bare = CloseOwnerQuestionPayload(question_id=question_id)
    assert bare.model_dump(mode="json") == {"question_id": str(question_id)}
    full = CloseOwnerQuestionPayload(question_id=question_id, answer_seen=answer_id)
    assert full.model_dump(mode="json") == {
        "question_id": str(question_id),
        "answer_seen": str(answer_id),
    }


@pytest.mark.parametrize(
    "why", ["answered", "replied", "closed", "not_the_askers_home", "replaced_source"]
)
def test_a_draft_that_cannot_be_approved_says_why(
    world: World, asker: Asker, why: str
) -> None:
    """protects=criterion 16: each reason a draft is past approving is
    told, and approving it is refused;
    fails_when=a reason is missing or another, or the approval is carried
    out;
    no_claim=that no **Approve** is offered is the page's.
    """
    from portal.tests.support import read_today, set_owners

    question_id = asked(world, asker)
    proposal_id = drafted(world, question_id)
    if why == "answered":
        posted(world, question_id)
    elif why == "replied":
        reply(world.actors["manager"], question_id)
    elif why == "closed":
        close(world.actors["manager"], question_id)
    elif why == "not_the_askers_home":
        set_owners(
            world.admin,
            asker.unit_id,
            [world.company.person_ids[1]],
            start_date=read_today().iso,
        )
    else:
        executed(
            "record_document",
            {
                "association_id": str(world.association_id),
                "kind": "amendment",
                "title": "A Second Made-up Amendment",
                "effective_date": "2024-01-01",
                "amends_document_id": str(world.company.document_id),
                "sections": [
                    {"number": "2", "heading": "Pets", "body": "No pet is kept."}
                ],
            },
            world.admin,
        )
    draft = world.client("manager").get(f"{STAFF}/{question_id}").json()["draft"]
    assert (draft["proposal_id"], draft["stopped_by"]) == (str(proposal_id), why)
    set_company(world.company.id)
    outcome = decide(world, "approve_proposal", proposal_id)
    assert outcome.outcome == "rejected_invalid"
    assert ended(decide(world, "reject_proposal", proposal_id)) == ("executed", None)


def test_standings_are_read_with_four_statements(world: World, asker: Asker) -> None:
    """protects="Endpoints": what stands beside a page of questions is read
    with a number of statements that does not grow with the page;
    fails_when=it sends another number for one than for five;
    no_claim=nothing of how long one takes.
    """
    ids = [asked(world, asker, f"Number {n}?") for n in range(5)]
    for question_id in ids:
        drafted(world, question_id)
    for some in (ids[:1], ids):
        with CaptureQueriesContext(connection) as captured:
            standings = standings_of(some)
            assert all(one.proposal_status == "pending" for one in standings.values())
        assert len(captured) == 4
