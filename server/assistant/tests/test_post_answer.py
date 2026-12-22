"""`post_assistant_answer`: an answer of picks, held to the documents and to
the account (criteria 8 to 10 of docs/specs/m4-3-homeowner-assistant.md).
Every test is rolled back.
"""

import datetime
from typing import Any
from uuid import UUID

import pytest

from actions.models import AutonomySetting, Proposal
from actions.registry import get_command
from actions.tests.world import World, table_counts
from assistant.commands.post_assistant_answer import REFUSALS
from assistant.models import AssistantAnswer, OwnerQuestion, OwnerQuestionHandling
from assistant.tests.support import (
    MISSING,
    POST,
    QUOTATION,
    REPLACED_QUOTATION,
    STAFF,
    Asker,
    answer_payload,
    asked,
    balance_pick,
    close,
    decide,
    drafted,
    ended,
    new_asker,
    posted,
    section_pick,
)
from conftest import executed, run_command
from ledger.tests.actors import system_actor
from ledger.tests.books import new_association
from portal import ownership
from portal.tests.support import read_today, set_owners

pytestmark = pytest.mark.django_db


def _paid(world: World, asker: Asker, cents: int = 12_345) -> None:
    """A payment for the asker's home."""
    executed(
        "record_owner_payment",
        {
            "unit_id": str(asker.unit_id),
            "received_date": "2025-01-15",
            "amount_cents": cents,
            "method": "check",
            "reference": f"Made-up check {world.number()}",
        },
        world.admin,
    )


def test_an_answer_is_stored_as_the_command_read_it(world: World, asker: Asker) -> None:
    """protects="The commands": a section with its own title, number and
    heading and the quotation, and a group with each figure's text and
    value, in the order given, of today, by the person;
    fails_when=a part, the day or the poster differs;
    no_claim=what the owner reads is test_answers_shown.py's.
    """
    question_id = asked(world, asker)
    answer_id = posted(world, question_id, balance_pick(), section_pick(world))
    row = AssistantAnswer.objects.get()
    assert (row.id, row.question_id) == (answer_id, question_id)
    assert row.as_of == read_today().date
    assert (row.staff_user_id, row.agent_id) == (world.actors["manager"].id, None)
    figures, section = row.parts
    assert figures == {
        "kind": "figures",
        "group": "balance",
        "figures": [
            {"name": "owed", "text": "Amount owed", "value": "$0.00"},
            {"name": "paid_ahead", "text": "Amount paid ahead", "value": "$0.00"},
        ],
    }
    assert section.pop("title").startswith("First Amendment to ")
    assert section == {
        "kind": "section",
        "document_id": str(world.company.amendment_id),
        "section_number": "2",
        "heading": "Pets",
        "quotation": QUOTATION,
    }


def _refusal(code: str, world: World, asker: Asker) -> tuple[UUID, dict[str, Any]]:
    """A question and a payload that one rule refuses and no other."""
    if code == "no_books":
        bare = new_association(world.admin)
        asker = new_asker(world, bare)
        question_id = asked(world, asker)
        return question_id, answer_payload(question_id, balance_pick())
    question_id = asked(world, asker)
    good = answer_payload(question_id, section_pick(world))
    if code == "already_finished":
        close(world.actors["manager"], question_id)
    elif code == "already_answered":
        posted(world, question_id)
    elif code == "wrong_home":
        good["unit_id"] = str(world.company.unit_ids[0])
    elif code == "not_the_askers_home":
        set_owners(
            world.admin,
            asker.unit_id,
            [world.company.person_ids[1]],
            start_date=read_today().iso,
        )
    else:
        changed = {
            "unknown_source": {"section_number": "99"},
            "replaced_source": {
                "document_id": str(world.company.document_id),
                "quotation": REPLACED_QUOTATION,
            },
            "false_quotation": {"quotation": QUOTATION.replace("bird", "bard")},
        }
        good["picks"] = [
            balance_pick("$1.00")
            if code == "figure_changed"
            else section_pick(world, **changed[code])
        ]
    return question_id, good


@pytest.mark.parametrize("code", REFUSALS)
def test_each_refusal_has_its_own_code(world: World, asker: Asker, code: str) -> None:
    """protects=criterion 8: each of the nine refusals;
    fails_when=one is carried out, ends in another code, or changes a row
    beside its own audit entry;
    no_claim=the order where two hold is the handler's.
    """
    assert len(REFUSALS) == len(set(REFUSALS)) == 9
    _, payload = _refusal(code, world, asker)
    before = table_counts()
    outcome = run_command(POST, payload, world.actors["manager"])
    assert ended(outcome) == ("rejected_invalid", code)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}


def test_a_source_that_is_not_the_associations_is_unknown(world: World) -> None:
    """protects=criterion 8 and ledger rule 8: a document of another
    association of the company, and an id of none, are unknown sources;
    fails_when=one is quoted to an owner of the other;
    no_claim=another company's is behind the fence.
    """
    asker = new_asker(world, world.company.association_ids[1])
    question_id = asked(world, asker)
    for pick in (section_pick(world), section_pick(world, document_id=str(MISSING))):
        outcome = run_command(
            POST, answer_payload(question_id, pick), world.actors["manager"]
        )
        assert ended(outcome) == ("rejected_invalid", "unknown_source")


def test_a_proposal_whose_quotation_was_altered_is_refused(
    world: World, asker: Asker
) -> None:
    """protects=criterion 8: the approval holds the quotation to the
    section again;
    fails_when=a stored proposal with one letter changed is posted;
    no_claim=the letter is changed around the commands, by raw SQL's
    equal: the ORM as the app role.
    """
    question_id = asked(world, asker)
    proposal_id = drafted(world, question_id)
    proposal = Proposal.objects.get(pk=proposal_id)
    proposal.payload["picks"][0]["quotation"] = QUOTATION.replace("cat", "cot")
    proposal.save(update_fields=["payload"])
    outcome = decide(world, "approve_proposal", proposal_id)
    assert ended(outcome) == ("rejected_invalid", "false_quotation")
    assert not AssistantAnswer.objects.exists()
    assert Proposal.objects.get(pk=proposal_id).status == "pending"


def test_a_draft_approved_after_a_payment_is_refused_and_posted_anew(
    world: World, asker: Asker
) -> None:
    """protects=criterion 9: nobody approves one balance and posts
    another; the page's second way posts the new one and rejects the
    draft;
    fails_when=the old balance is posted, the proposal does not stay
    pending, the picks the page is given are refused, or the question is
    not `answered` after;
    no_claim=the page's two presses are its own test's.
    """
    question_id = asked(world, asker)
    proposal_id = drafted(world, question_id, balance_pick())
    _paid(world, asker)
    outcome = decide(world, "approve_proposal", proposal_id)
    assert ended(outcome) == ("rejected_invalid", "figure_changed")
    assert Proposal.objects.get(pk=proposal_id).status == "pending"
    client = world.client("manager")
    draft = client.get(f"{STAFF}/{question_id}").json()["draft"]
    assert draft["figures_changed"] is True and draft["stopped_by"] is None
    assert [part["figures"][1]["value"] for part in draft["parts"]] == ["$0.00"]
    assert [part["figures"][1]["value"] for part in draft["parts_now"]] == ["$123.45"]
    posted(world, question_id, *draft["picks_now"])
    assert ended(decide(world, "reject_proposal", proposal_id)) == ("executed", None)
    row = AssistantAnswer.objects.get()
    assert row.parts[0]["figures"][1]["value"] == "$123.45"
    assert row.as_of == read_today().date
    after = client.get(f"{STAFF}/{question_id}").json()
    assert (after["status"], after["draft"]) == ("answered", None)


def test_the_day_alone_moving_on_is_no_change(
    world: World, asker: Asker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 9: a draft approved on a later day with the same
    figures is carried out and states the later day;
    fails_when=it is refused, or states the day it was drafted;
    no_claim=the day is moved in the one function that reads it.
    """
    question_id = asked(world, asker)
    proposal_id = drafted(world, question_id, balance_pick())
    later = read_today().date + datetime.timedelta(days=3)
    monkeypatch.setattr(ownership, "database_date", lambda: later)
    assert ended(decide(world, "approve_proposal", proposal_id)) == ("executed", None)
    row = AssistantAnswer.objects.get()
    assert (row.as_of, row.staff_user_id) == (later, world.actors["manager"].id)


@pytest.mark.parametrize("level", ["suggest", "auto", "off"])
def test_an_agent_proposes_and_no_more(world: World, asker: Asker, level: str) -> None:
    """protects=criterion 10: an agent's answer waits for a person at
    `suggest` and at a stored `auto`, and at `off` it is stopped; and no
    one sets `auto`;
    fails_when=an agent posts an answer, or the level is accepted;
    no_claim=`auto` is part three's, behind a measured pass.
    """
    assert get_command(POST).agent_may_execute is False
    question_id = asked(world, asker)
    AutonomySetting.objects.create(
        company_id=world.company.id, command_name=POST, level=level
    )
    outcome = run_command(
        POST, answer_payload(question_id, section_pick(world)), world.agent
    )
    assert outcome.outcome == ("blocked_off" if level == "off" else "proposed")
    assert not AssistantAnswer.objects.exists()
    for association in (None, str(world.association_id)):
        refused = run_command(
            "set_autonomy_level",
            {"association_id": association, "command_name": POST, "level": "auto"},
            world.admin,
        )
        assert ended(refused) == ("rejected_invalid", "validation_error")


def test_the_system_and_a_reader_post_no_answer(world: World, asker: Asker) -> None:
    """protects="The commands": a person of three roles posts, or an agent
    proposes, and nobody else;
    fails_when=the system actor's or a read-only member's call is let in;
    no_claim=nothing more.
    """
    payload = answer_payload(asked(world, asker), section_pick(world))
    for actor in (system_actor(world.company.id), world.actors["read_only"]):
        assert run_command(POST, payload, actor).outcome == "denied_permission"
    assert not AssistantAnswer.objects.exists()


@pytest.mark.parametrize(
    "picks",
    [
        [],
        [balance_pick()] * 2,
        [{**balance_pick(), "values": ["$0.00"]}],
        [{**balance_pick(), "group": "reserve"}],
        [{**balance_pick(), "text": "A sentence of the model's own."}],
        [{"kind": "text", "text": "A sentence of the model's own."}],
    ],
)
def test_a_payload_of_another_shape_is_refused(
    world: World, asker: Asker, picks: list[dict[str, Any]]
) -> None:
    """protects=proposed rule 1: an answer is 1 to 6 picks, each once, and
    has no place for a text;
    fails_when=one of these is posted;
    no_claim=the seventh pick is the next line's.
    """
    question_id = asked(world, asker)
    long = [
        section_pick(world, quotation=QUOTATION[: 10 + number]) for number in range(7)
    ]
    for held in (picks, long):
        outcome = run_command(
            POST, answer_payload(question_id, *held), world.actors["manager"]
        )
        assert ended(outcome) == ("rejected_invalid", "validation_error")
    assert not AssistantAnswer.objects.exists()
    assert not OwnerQuestionHandling.objects.exists()
    assert OwnerQuestion.objects.count() == 1
