"""What the staff read of a reading, and what an owner, Work and the log do
not (criteria 15, 16 and 18 of
docs/specs/m4-8-architectural-request-agent.md). Every test is rolled back.
"""

import json
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from agents import silence_held
from architectural.tests.reading_support import (
    ASKED,
    DAYS,
    LIMIT,
    LOG,
    SECTIONS,
    SILENCE,
    UPKEEP,
    ScriptedReader,
    approve,
    day_after,
    found,
    log,
    record_rules,
    reject,
    run,
    source,
    the_reading,
)
from architectural.tests.support import (
    DAY,
    OWN,
    STAFF,
    Asker,
    day,
    decided,
    record_day,
    stored,
)
from conftest import ApiClient
from documents.models import Document
from documents.tests.support import record, section
from tenancy.context import set_company
from tenancy.models import Unit
from work.tests.support import thing, thing_target

pytestmark = pytest.mark.django_db

KIND = "architectural_request"
WAITING = "/api/work/waiting"
BOARD = "/api/work/board"
QUEUE = "/api/work/queue"
MARKUP = "<img src=x onerror=alert(1)>"
# A sentence on silence in words the strict rule does not know.
ODD = "An application the panel sits on past the month counts as {means}."


def _statements(client: ApiClient, path: str, **query: Any) -> tuple[list[str], Any]:
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries], response.json()


def _detail(world: World, request_id: UUID) -> dict[str, Any]:
    _, body = _statements(world.client("read_only"), f"{STAFF}/{request_id}")
    set_company(world.company.id)
    one: dict[str, Any] = body
    return one


def _read(world: World, asker: Asker, **columns: Any) -> UUID:
    """A request in which the agent found every part."""
    request_id = stored(world, asker, **columns).id
    run(world, ScriptedReader(found()), request_id)
    return request_id


def test_staff_read_what_was_found_with_its_sources(world: World, asker: Asker) -> None:
    """protects="The reading's path": an open request holds each part with
    the title, the heading and the sentence it is from, what is missing,
    what a person looks for by hand, and the proposed day with the day it is
    counted from;
    fails_when=a value differs, a name is added, or a decided proposal is
    not said to be;
    no_claim=the page's words are its own tests'.
    """
    rules = record_rules(world)
    title = Document.objects.get(pk=rules).title
    nothing = stored(world, asker)
    assert _detail(world, nothing.id)["reading"] is None
    request = stored(world, asker)
    run(world, ScriptedReader(found()), request.id)

    def of(number: str, quotation: str, replaced: bool = False) -> dict[str, Any]:
        return {
            "document_id": str(rules),
            "title": title,
            "section_number": number,
            "heading": SECTIONS[number][0],
            "quotation": quotation,
            "replaced": replaced,
        }

    proposal_id = the_reading(request.id).proposal_id
    expected = {
        "outcome": "read",
        "limit": {"source": of("7.1", LIMIT), "days": DAYS},
        "silence": {
            "source": of("7.2", SILENCE),
            "means": "approved",
            "unconfirmed": False,
        },
        "asked": [
            {"source": of("9", ASKED), "things": ["plans", "colors", "materials"]}
        ],
        "given_read": True,
        "missing": ["materials"],
        "by_hand": ["plans"],
        "upkeep": {"source": of("8.4", UPKEEP), "who": "owner"},
        "proposal": {
            "id": str(proposal_id),
            "status": "pending",
            "day": day_after(request.sent_on),
            "counted_from": day_after(request.sent_on, 0),
        },
    }
    assert _detail(world, request.id)["reading"] == expected

    # An amendment recorded since is marked, and changes nothing else.
    record(
        world.admin,
        world.association_id,
        kind="amendment",
        amends=rules,
        sections=[section("7.1", "Review", "The committee decides within a year.")],
    )
    assert reject(world, proposal_id).outcome == "executed"
    expected["limit"] = {"source": of("7.1", LIMIT, True), "days": DAYS}
    expected["proposal"] = {**expected["proposal"], "status": "rejected"}  # type: ignore[dict-item]
    assert _detail(world, request.id)["reading"] == expected


def test_a_request_that_was_not_read_shows_no_part(world: World, asker: Asker) -> None:
    """protects="The reading's path": one that needs a person holds no part;
    fails_when=a part is there, or the reading is left out;
    no_claim=why is said on the run's page.
    """
    request_id = stored(world, asker).id
    assert log(world, request_id).outcome == "executed"
    assert _detail(world, request_id)["reading"] == {
        "outcome": "needs_person",
        "limit": None,
        "silence": None,
        "asked": [],
        "given_read": False,
        "missing": [],
        "by_hand": [],
        "upkeep": None,
        "proposal": None,
    }


def test_the_list_marks_a_waiting_request_that_silence_approves(
    world: World, asker: Asker
) -> None:
    """protects="The list": the mark stands on a request that waits where
    silence counts as approval, and on no other;
    fails_when=it stands after a decision, on a denial, on a doubt or on a
    request nothing read, or the list and the open request differ;
    no_claim=what a sentence bears is agents/tests/test_silence.py's.
    """
    denied = SILENCE.replace("approved", "denied")
    rules = record_rules(world)
    approves, finished, unread = (stored(world, asker) for _ in range(3))
    run(world, ScriptedReader(found()), approves.id, finished.id)
    # Recorded after the run: the two hold sections of one number and heading.
    others = record_rules(world, s7_2=denied)
    decided(world, finished.id)
    marked = {approves.id: True, finished.id: False, unread.id: False}
    for of, means in (
        (source(others, "7.2", denied), "denied"),
        (source(rules, "7.2"), "other"),
    ):
        request = stored(world, asker)
        logged = log(
            world,
            request.id,
            outcome="read",
            disposition="usable",
            silence={"source": of, "means": means},
        )
        assert logged.outcome == "executed", logged
        marked[request.id] = False
    items = world.client("read_only").get(STAFF).json()["items"]
    assert {UUID(item["id"]): item["silence_approves"] for item in items} == marked
    assert not any(item["silence_may_approve"] for item in items)
    for request_id, mark in marked.items():
        assert _detail(world, request_id)["silence_approves"] is mark


@pytest.mark.parametrize("means", ["approved", "denied"])
def test_an_unconfirmed_meaning_is_marked_and_settles_nothing(
    world: World, asker: Asker, means: str
) -> None:
    """protects=the founder's approval of 2026-12-22: a meaning the strict
    rule cannot tell stands on the open request with its sentence and its
    mark, and in the log's payload with its mark; the list says of an approval
    that silence may approve, until the request is decided; and nothing else
    takes it as settled: no "Silence approves" on the list or on the open
    request, no other day, no word of it on Work or in the run's steps, and
    nothing for the owner;
    fails_when=one of these names the meaning without the mark, the list is
    silent of an approval or speaks of a denial, or the owner's answer
    changes;
    no_claim=that the page draws the mark is its own test.
    """
    sentence = ODD.format(means=means)
    record_rules(world, s7_2=sentence)
    plain, odd = stored(world, asker), stored(world, asker)
    before = asker.client.get(OWN).content
    set_company(world.company.id)
    run(world, ScriptedReader(found(silence=None)), plain.id)
    part = {"quotation": sentence, "means": means}
    run(world, ScriptedReader(found(silence=part)), odd.id)
    reading = the_reading(odd.id)
    assert (reading.silence_means, reading.day) == (means, the_reading(plain.id).day)

    detail = _detail(world, odd.id)
    silence = detail["reading"]["silence"]
    assert (silence["means"], silence["unconfirmed"]) == (means, True)
    assert silence["source"]["quotation"] == sentence
    assert detail["silence_approves"] is False
    client = world.client("admin")
    items = client.get(STAFF).json()["items"]
    assert [item["silence_approves"] for item in items] == [False, False]
    may = means == "approved"
    assert {UUID(item["id"]): item["silence_may_approve"] for item in items} == {
        plain.id: False,
        odd.id: may,
    }
    assert detail["silence_may_approve"] is may

    entries = client.get("/api/audit", {"command_name": LOG}).json()["items"]
    (kept,) = [
        entry["payload"]["silence"]
        for entry in entries
        if entry["payload"]["request_id"] == str(odd.id)
    ]
    assert (kept["means"], kept["unconfirmed"]) == (means, True)
    steps = client.get(f"/api/agent-runs/architectural-reading:{reading.id}")
    shown = [
        client.get(BOARD, {"scope": "all"}).json(),
        client.get(QUEUE, {"scope": "all"}).json(),
        steps.json(),
    ]
    assert steps.status_code == 200, steps.content
    assert sentence not in json.dumps(shown)
    for name in ("silence_means", "silence_may_approve", "may approve"):
        assert name not in json.dumps(shown)
    assert asker.client.get(OWN).content == before
    set_company(world.company.id)
    decided(world, odd.id)
    assert _detail(world, odd.id)["silence_may_approve"] is False


def test_a_stored_meaning_is_held_again_when_it_is_read(
    world: World, asker: Asker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the mark is worked out as a meaning is read, by the rule as it
    then stands: one the rule confirmed is marked once it cannot tell, on the
    list as well, and is `other` once it names the other side, and the list
    then says nothing;
    fails_when=the stored meaning is shown as it was, or the list and the open
    request differ;
    no_claim=nothing stored changes.
    """
    record_rules(world)
    request_id = _read(world, asker)

    def shown() -> tuple[str, bool, bool, bool]:
        """What it means, whether that is unconfirmed, and whether silence
        approves and whether it may, where the list says the same."""
        one = _detail(world, request_id)
        (item,) = world.client("admin").get(STAFF).json()["items"]
        silence = one["reading"]["silence"]
        said = (one["silence_approves"], one["silence_may_approve"])
        assert (item["silence_approves"], item["silence_may_approve"]) == said
        return (silence["means"], silence["unconfirmed"], *said)

    assert shown() == ("approved", False, True, False)
    for name in ("silence_meaning", "silence_meaning_in"):
        monkeypatch.setattr(silence_held, name, lambda *_: "other")
    assert shown() == ("approved", True, False, True)
    for name in ("silence_meaning", "silence_meaning_in"):
        monkeypatch.setattr(silence_held, name, lambda *_: "denied")
    assert shown() == ("other", False, False, False)


def test_an_owner_reads_nothing_of_a_reading(world: World, asker: Asker) -> None:
    """protects=criterion 15: the owner's answers are the same, letter for
    letter, before a reading, after it and once its day was approved;
    fails_when=anything of it reaches the owner;
    no_claim=the owner's other pages name no request.
    """
    record_rules(world)
    request_id = stored(world, asker).id
    before = asker.client.get(OWN).content
    set_company(world.company.id)
    run(world, ScriptedReader(found()), request_id)
    assert asker.client.get(OWN).content == before
    set_company(world.company.id)
    assert approve(world, the_reading(request_id).proposal_id).outcome == "executed"
    assert asker.client.get(OWN).content == before


def test_markup_is_sent_as_text_and_reaches_neither_work_nor_the_log(
    world: World, asker: Asker
) -> None:
    """protects=criterion 16's share: a request's text and a quotation that
    hold markup are sent to the request's page as they are stored, and Work
    and what the log names hold neither, nor any sentence of the rules;
    fails_when=one is changed on its way, or stands in either;
    no_claim=that the page shows them as text is its own test. An entry's
    payload holds what was stored, as for every command, and no page shows
    it.
    """
    limit = f"The committee sends {MARKUP} a written decision within {DAYS} days."
    record_rules(world, s7_1=limit)
    request_id = stored(world, asker, text=f"A fence {MARKUP}.").id
    run(world, ScriptedReader(found(limit={"quotation": limit})), request_id)
    one = _detail(world, request_id)
    assert one["text"] == f"A fence {MARKUP}."
    assert one["reading"]["limit"]["source"]["quotation"] == limit
    client = world.client("admin")
    entries = client.get("/api/audit").json()["items"]
    assert LOG in {entry["command_name"] for entry in entries}
    shown = [
        client.get(BOARD, {"scope": "all"}).json(),
        client.get(QUEUE, {"scope": "all"}).json(),
        [{**entry, "payload": None} for entry in entries],
    ]
    for text in (MARKUP, "A fence", SILENCE, ASKED, UPKEEP):
        assert text not in json.dumps(shown), text


def test_a_proposed_day_stands_on_work_beside_its_request(
    world: World, asker: Asker
) -> None:
    """protects="Work": a day to record and a decision to record are two
    items, both lead to the request's page, and the first goes with its
    approval;
    fails_when=one is missing, leads elsewhere, or is counted twice;
    no_claim=what the title says is the page's.
    """
    client = world.client("admin")
    own = {"association_id": str(world.association_id)}
    totals_before = client.get(BOARD, {"scope": "all"}).json()["totals"]
    shell = client.get(WAITING).json()
    set_company(world.company.id)
    record_rules(world)
    request_id = _read(world, asker)

    def leading() -> list[tuple[str, str]]:
        kinds = client.get(QUEUE, own).json()["kinds"]
        return [
            (kind["kind"], item["target"]["page"])
            for kind in kinds
            for item in kind["items"]
            if item["target"].get("architectural_request_id") == str(request_id)
        ]

    assert leading() == [("proposal", KIND), (KIND, KIND)]
    assert client.get(BOARD, {"scope": "all"}).json()["totals"] == {
        **totals_before,
        "proposal": totals_before.get("proposal", 0) + 1,
        KIND: 1,
    }
    assert client.get(WAITING).json() == {
        **shell,
        "architectural_requests": 1,
        "work": shell["work"] + 2,
    }
    set_company(world.company.id)
    assert approve(world, the_reading(request_id).proposal_id).outcome == "executed"
    assert leading() == [(KIND, KIND)]


def test_the_log_names_the_home_and_the_day(world: World, asker: Asker) -> None:
    """protects="Audit": the reading and the proposed day name the request
    by its home and the day it was sent, and link to it;
    fails_when=either names another thing or none;
    no_claim=an entry's payload holds what was stored, and no page shows it.
    """
    record_rules(world)
    request = stored(world, asker)
    run(world, ScriptedReader(found()), request.id)
    label = Unit.objects.values_list("label", flat=True).get(pk=asker.unit_id)
    named = thing(
        KIND,
        home=label,
        day=request.sent_on.isoformat(),
        target=thing_target(KIND, architectural_request_id=request.id),
    )
    client = world.client("admin")
    for command in (LOG, DAY):
        items = client.get("/api/audit", {"command_name": command}).json()["items"]
        assert [item["thing"] for item in items] == [named], command


# --- How often the database is asked ----------------------------------------------------


def test_the_list_asks_no_more_with_readings(world: World, asker: Asker) -> None:
    """protects=criterion 18: a page of fifty read requests sends as many
    statements as one of two with nothing read, and two of them name the
    requests, as before;
    fails_when=the mark is read row by row, or by a statement of its own;
    no_claim=how long a statement takes.
    """
    client = world.client("read_only")
    set_company(world.company.id)
    for _ in range(2):
        stored(world, asker)
    few, body = _statements(client, STAFF)
    assert len(body["items"]) == 2
    set_company(world.company.id)
    rules = record_rules(world)
    for _ in range(50):
        logged = log(
            world,
            stored(world, asker).id,
            outcome="read",
            disposition="usable",
            silence={"source": source(rules, "7.2"), "means": "approved"},
        )
        assert logged.outcome == "executed", logged
    many, body = _statements(client, STAFF, limit=50)
    assert [item["silence_approves"] for item in body["items"]] == [True] * 50
    assert len(many) == len(few)
    assert len([sql for sql in many if '"architectural_' in sql]) == 2


def test_an_open_request_asks_at_most_five_more(world: World, asker: Asker) -> None:
    """protects=criterion 18: an open request with a reading sends at most
    five statements more than before this piece, and as many with every part
    from another document as with one part;
    fails_when=a part, its section or the proposal is read by itself;
    no_claim=a request nothing was read for sends the one statement that
    looks for a reading, and is counted here as before with that one more.
    """
    client = world.client("read_only")
    set_company(world.company.id)
    bare, body = _statements(client, f"{STAFF}/{stored(world, asker).id}")
    assert body["reading"] is None
    set_company(world.company.id)
    first, second, third = (record_rules(world) for _ in range(3))
    little = stored(world, asker).id
    fields: dict[str, Any] = {"outcome": "read", "disposition": "usable"}
    one_part: dict[str, Any] = {
        "silence": {"source": source(first, "7.2"), "means": "approved"}
    }
    assert log(world, little, **fields, **one_part).outcome == "executed"
    few, _ = _statements(client, f"{STAFF}/{little}")
    set_company(world.company.id)
    much = stored(world, asker)
    due = day_after(much.sent_on)
    payload = {"request_id": str(much.id), "day": due, "none_recorded": True}
    logged = log(
        world,
        much.id,
        **fields,
        **one_part,
        limit={"source": source(second, "7.1"), "days": DAYS, "withheld": None},
        day=due,
        asked=[{"source": source(third, "9"), "things": ["plans", "colors"]}],
        upkeep={"source": source(second, "8.4"), "who": "owner"},
        proposal_id=str(world.propose(DAY, payload)),
    )
    assert logged.outcome == "executed", logged
    many, body = _statements(client, f"{STAFF}/{much.id}")
    assert body["reading"]["proposal"]["status"] == "pending"
    assert len(many) == len(few)
    assert len(few) - (len(bare) - 1) <= 5


def test_a_day_a_person_recorded_first_leaves_no_proposal(
    world: World, asker: Asker
) -> None:
    """protects="The runner", step 4: the open request then shows the limit
    and the person's day, and nothing to approve;
    fails_when=a proposal is made for a request that has a day;
    no_claim=one recorded during the call is the runner's test.
    """
    record_rules(world)
    request_id = stored(world, asker).id
    assert record_day(world, request_id, day(20)).outcome == "executed"
    run(world, ScriptedReader(found()), request_id)
    one = _detail(world, request_id)
    assert (one["decide_by"], one["reading"]["proposal"]) == (day(20), None)
    assert one["reading"]["limit"]["days"] == DAYS
