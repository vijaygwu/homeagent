"""An answer on the owner's page and on the staff's (criteria 16 and 17 of
docs/specs/m4-3-homeowner-assistant.md). Every test is rolled back.
"""

import json

import pytest

from accounts.models import StaffUser
from actions.models import Agent
from actions.tests.world import World
from assistant.suggested import SUGGESTED_TEXTS
from assistant.tests.support import (
    OWN,
    QUOTATION,
    STAFF,
    Asker,
    asked,
    balance_pick,
    decide,
    drafted,
    log,
    section_pick,
    staff_id,
)
from conftest import executed
from portal.tests.support import read_today

pytestmark = pytest.mark.django_db


def test_an_owner_reads_the_answer_and_nothing_of_how_it_was_made(
    world: World, asker: Asker
) -> None:
    """protects=criterion 17: the parts with the section's whole text, the
    day, and no model, no agent, no disposition, no rule and no person;
    fails_when=a part differs or one of those names is sent;
    no_claim=the words of the page are the page's own test.
    """
    question_id = asked(world, asker)
    proposal_id = drafted(
        world,
        question_id,
        section_pick(world),
        balance_pick(),
        model="a-made-up-model-name",
        left_out=[{"pick": 3, "rule": "false_quotation"}],
    )
    before = asker.client.get(f"{OWN}/{question_id}").json()
    assert (before["state"], before["answer"]) == ("with_staff", None)
    assert decide(world, "approve_proposal", proposal_id).outcome == "executed"
    body = asker.client.get(OWN).json()
    assert body["suggested"] == list(SUGGESTED_TEXTS) and len(SUGGESTED_TEXTS) == 6
    (item,) = body["items"]
    section, figures = item["answer"]["parts"]
    assert section.pop("title").startswith("First Amendment to ")
    assert section == {
        "kind": "section",
        "section_number": "2",
        "heading": "Pets",
        "quotation": QUOTATION,
        "section_text": QUOTATION,
        "replaced": False,
    }
    assert [one["value"] for one in figures["figures"]] == ["$0.00", "$0.00"]
    assert item["answer"]["as_of"] == read_today().iso
    # One pick was left out, so the staff have the question as well.
    assert item["state"] == "with_staff"
    sent = json.dumps(body)
    manager = StaffUser.objects.get(pk=staff_id(world, "manager"))
    agent = Agent.objects.get(pk=world.company.agent_id)
    for name in (
        "a-made-up-model-name",
        "false_quotation",
        "usable",
        agent.name,
        manager.email,
        str(manager.id),
    ):
        assert name not in sent


def test_a_section_replaced_since_is_marked(world: World, asker: Asker) -> None:
    """protects="What the owner sees": the quotation stays as it was
    posted, and the page says that the section has been replaced since;
    fails_when=the quotation changes or the mark is missing;
    no_claim=nothing more.
    """
    question_id = asked(world, asker)
    decide(world, "approve_proposal", drafted(world, question_id))
    executed(
        "record_document",
        {
            "association_id": str(world.association_id),
            "kind": "amendment",
            "title": "A Second Made-up Amendment",
            "effective_date": "2024-01-01",
            "amends_document_id": str(world.company.document_id),
            "sections": [{"number": "2", "heading": "Pets", "body": "No pet is kept."}],
        },
        world.admin,
    )
    item = asker.client.get(f"{OWN}/{question_id}").json()
    (part,) = item["answer"]["parts"]
    assert (part["quotation"], part["replaced"]) == (QUOTATION, True)


def test_staff_read_the_draft_then_the_answer_and_who_posted_it(
    world: World, asker: Asker
) -> None:
    """protects="What the staff see": the draft with its parts while it
    waits, and after the approval the answer with the approver's label and
    the id a reply names;
    fails_when=either is missing or stands beside the other;
    no_claim=the words of the page are the page's own test.
    """
    question_id = asked(world, asker)
    proposal_id = drafted(world, question_id, section_pick(world), balance_pick())
    client = world.client("manager")
    one = client.get(f"{STAFF}/{question_id}").json()
    assert (one["status"], one["answer"], one["why"]) == ("to_approve", None, [])
    draft = one["draft"]
    assert draft["proposal_id"] == str(proposal_id)
    assert draft["parts"] == draft["parts_now"] and draft["figures_changed"] is False
    assert draft["picks_now"] == [section_pick(world), balance_pick()]
    assert decide(world, "approve_proposal", proposal_id).outcome == "executed"
    after = client.get(f"{STAFF}/{question_id}").json()
    assert (after["status"], after["draft"]) == ("answered", None)
    email = StaffUser.objects.get(pk=staff_id(world, "manager")).email
    assert after["answer"]["by"] == email
    assert after["answer"]["parts"] == draft["parts"]


@pytest.mark.parametrize(
    ("reading", "why"),
    [
        (None, ["not_read"]),
        ({}, ["not_answered"]),
        ({"codes": []}, ["not_answered"]),
        ({"codes": ["complaint", "request"]}, ["complaint", "request"]),
        ({"codes": [], "disposition": "level_off"}, ["level_off"]),
        (
            {
                "codes": [],
                "disposition": "nothing_usable",
                "left_out": [{"pick": 1, "rule": "false_quotation"}],
            },
            ["part_left_out"],
        ),
    ],
)
def test_staff_read_why_a_person_is_needed(
    world: World, asker: Asker, reading: dict[str, object] | None, why: list[str]
) -> None:
    """protects="What the staff see": why the question is theirs;
    fails_when=a reason is missing, repeated or another;
    no_claim=the words for each are the page's.
    """
    question_id = asked(world, asker)
    if reading is not None:
        assert log(world, question_id, **reading).outcome == "executed"
    one = world.client("manager").get(f"{STAFF}/{question_id}").json()
    assert one["why"] == why
