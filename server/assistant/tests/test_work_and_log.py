"""A question on Work, beside the side link and in the Audit log
(criterion 15 and "The two builds of part one" of
docs/specs/m4-3-homeowner-assistant.md). Every test is rolled back.
"""

import json
from typing import Any

import pytest

from actions.tests.world import World
from assistant.tests.support import (
    ASK,
    CLOSE,
    REPLY,
    TEXT,
    Asker,
    asked,
    close,
    decide,
    drafted,
    new_asker,
    reply,
)
from portal.tests.support import read_today
from tenancy.models import Unit

pytestmark = pytest.mark.django_db


def _kind(client: Any, **query: Any) -> dict[str, Any]:
    kinds = client.get("/api/work/queue", query).json()["kinds"]
    assert len(kinds) == 13
    (found,) = [kind for kind in kinds if kind["kind"] == "owner_question"]
    held: dict[str, Any] = found
    return held


def test_a_question_nothing_has_read_waits_on_work(world: World, asker: Asker) -> None:
    """protects=criterion 15 and proposed rule 6: a new question is an item
    of its association until a person finishes it, on the queue, on the
    board and in both counts of the shell;
    fails_when=it is missing, stays after it was finished, stands under
    another association, or an item holds the question's text or a name;
    no_claim=the page's own words are its test's.
    """
    first, second = world.company.association_ids
    client = world.client("admin")
    before = client.get("/api/work/waiting").json()
    assert before["owner_questions"] == 0
    question_id = asked(world, asker)
    label = Unit.objects.values_list("label", flat=True).get(pk=asker.unit_id)

    kind = _kind(client, association_id=str(first))
    assert kind["count"] == 1
    (item,) = kind["items"]
    assert (item["title"], item["date"]) == (label, read_today().iso)
    assert item["association"]["id"] == str(first)
    held = {name: value for name, value in item["target"].items() if value is not None}
    assert held == {"page": "owner_question", "question_id": str(question_id)}
    assert TEXT not in json.dumps(item)
    assert _kind(client, association_id=str(second))["count"] == 0
    board = client.get("/api/work/board", {"scope": "all"}).json()
    assert board["totals"]["owner_question"] == 1
    after = client.get("/api/work/waiting").json()
    assert after == {**before, "owner_questions": 1, "work": before["work"] + 1}

    reply(world.actors["manager"], question_id)
    assert _kind(client, association_id=str(first))["count"] == 0
    assert client.get("/api/work/waiting").json() == before


def test_an_answer_that_waits_stands_once_and_leads_to_its_question(
    world: World, asker: Asker
) -> None:
    """protects="Work" and proposed rule 6: a question whose answer waits
    for a person is on Work as that proposal, once, with a link to the
    question, and counts once beside the side link; once the answer was
    rejected the question itself is what waits;
    fails_when=it stands as a question as well, counts twice on the queue,
    on the board or in the shell's figure, leads anywhere but to its
    question, or is gone after the rejection;
    no_claim=what the item's title says is `work/tests/test_things.py`'s.
    """
    client = world.client("admin")
    board = {"scope": "all"}
    own = {"association_id": str(world.association_id)}
    shell_before = client.get("/api/work/waiting").json()
    totals_before = client.get("/api/work/board", board).json()["totals"]
    question_id = asked(world, asker)
    proposal_id = drafted(world, question_id)

    assert _kind(client, **own)["count"] == 0
    kinds = client.get("/api/work/queue", own).json()["kinds"]
    leading = [
        (kind["kind"], item["target"]["page"])
        for kind in kinds
        for item in kind["items"]
        if item["target"].get("question_id") == str(question_id)
    ]
    assert leading == [("proposal", "owner_question")]
    totals = client.get("/api/work/board", board).json()["totals"]
    assert totals == {**totals_before, "proposal": totals_before["proposal"] + 1}
    # The list of questions holds it as waiting; Work counts it once.
    assert client.get("/api/work/waiting").json() == {
        **shell_before,
        "owner_questions": 1,
        "work": shell_before["work"] + 1,
    }

    decide(world, "reject_proposal", proposal_id)
    (item,) = _kind(client, **own)["items"]
    assert item["target"]["question_id"] == str(question_id)
    totals = client.get("/api/work/board", board).json()["totals"]
    assert totals == {
        **totals_before,
        "owner_question": 1,
    }
    assert client.get("/api/work/waiting").json() == {
        **shell_before,
        "owner_questions": 1,
        "work": shell_before["work"] + 1,
    }


def test_work_gives_the_oldest_first(world: World) -> None:
    """protects=work rule 3's order: the oldest first, and no more than
    twenty of them beside an exact count;
    fails_when=the order or the count differs;
    no_claim=every question here is of one day, so the id decides.
    """
    ids = []
    for _ in range(3):
        asker = new_asker(world)
        ids += [str(asked(world, asker, f"Number {n}?")) for n in range(8)]
    kind = _kind(world.client("manager"), scope="all")
    assert kind["count"] == 24
    assert [item["target"]["question_id"] for item in kind["items"]] == ids[:20]


def test_the_log_names_the_home_and_the_day_and_no_text(
    world: World, asker: Asker
) -> None:
    """protects="The two builds of part one": the log names what each of
    the three commands touched;
    fails_when=an entry's thing is missing or differs, or holds a word of
    the question, of the reply or of who asked;
    no_claim=an entry's payload holds what was stored, and no page shows
    it.
    """
    first, second = asked(world, asker, "First?"), asked(world, asker, "Second?")
    reply(world.actors["manager"], first, "A made-up reply.")
    close(world.actors["manager"], second)
    label = Unit.objects.values_list("label", flat=True).get(pk=asker.unit_id)
    client = world.client("admin")
    for command, ids in (
        (ASK, [second, first]),
        (REPLY, [first]),
        (CLOSE, [second]),
    ):
        items = client.get("/api/audit", {"command_name": command}).json()["items"]
        things = [item["thing"] for item in items]
        for thing, question_id in zip(things, ids, strict=True):
            target = {k: v for k, v in thing["target"].items() if v is not None}
            assert target == {
                "page": "owner_question",
                "question_id": str(question_id),
            }
            held = {k: v for k, v in thing.items() if v is not None and k != "target"}
            assert held == {
                "kind": "owner_question",
                "home": label,
                "day": read_today().iso,
            }
