"""The reading inside the request (criterion 17 of
docs/specs/m4-8-architectural-request-agent.md, and "Which way it runs"):
with the setting on, the stand-in reads a request in the request that stores
it, and it is stored whatever the stand-in did. Every test is rolled back.
"""

from typing import Any
from uuid import uuid4

import pytest

from actions.models import Agent, Proposal
from actions.tests.world import World, table_counts
from agents.architectural_request import AGENT_NAME, requests_to_read
from agents.architectural_request_stand_in import StandInRequestReader
from architectural.models import (
    ArchitecturalDecideBy,
    ArchitecturalReading,
    ArchitecturalRequest,
)
from architectural.tests.reading_support import (
    PERGOLA,
    SECTIONS_SENT,
    approve,
    day_after,
    record_rules,
    the_reading,
)
from architectural.tests.support import (
    DAY,
    STAFF,
    Asker,
    decided,
    post_request,
    sent,
)
from tenancy.context import set_company

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("the_stand_in_reads")]


def _by_staff(world: World, request_id: Any) -> dict[str, Any]:
    body: dict[str, Any] = world.client("manager").get(f"{STAFF}/{request_id}").json()
    set_company(world.company.id)
    return body


def test_a_known_request_is_read_and_its_day_waits(world: World, asker: Asker) -> None:
    """protects="Which way it runs": the request that stores one of the 24
    has the stand-in read it, and the day it worked out waits for a person;
    fails_when=no proposal waits, a day is recorded with no person, the day
    or what is missing is another, the owner is told another state, or its
    approval records another day;
    no_claim=the stand-in's readings of the 24 are its own tests'.
    """
    record_rules(world)
    response = post_request(asker, PERGOLA)
    assert response.status_code == 200, response.content
    assert response.json()["state"] == "waiting"
    set_company(world.company.id)
    request = ArchitecturalRequest.objects.get()
    reading = the_reading(request.id)
    assert (reading.outcome, reading.disposition) == ("read", "usable")
    assert (reading.model, reading.prompt_version) == ("stand-in", "stand-in")
    assert (reading.input_tokens, reading.sections_sent) == (0, SECTIONS_SENT)
    assert Agent.objects.get(name=AGENT_NAME).id == reading.agent_id
    assert (reading.missing, reading.upkeep_who) == (["colors", "materials"], "owner")
    due = day_after(request.sent_on)
    assert reading.proposal is not None
    assert (reading.proposal.status, reading.proposal.payload["day"]) == (
        "pending",
        due,
    )
    assert not ArchitecturalDecideBy.objects.exists()
    assert _by_staff(world, request.id)["decide_by"] is None
    assert approve(world, reading.proposal_id).outcome == "executed"
    assert _by_staff(world, request.id)["decide_by"] == due


def test_any_other_text_gives_what_the_rules_say_and_no_more(
    world: World, asker: Asker
) -> None:
    """protects=criterion 17: for a text it does not know the stand-in finds
    the limit and what silence means, and does not say what the request
    names;
    fails_when=something is called missing, or one of the first two parts is
    not there;
    no_claim=the words are the page's.
    """
    record_rules(world)
    reading = _by_staff(world, sent(world, asker))["reading"]
    assert reading["limit"]["days"] is not None
    assert reading["silence"]["means"] == "approved"
    assert (reading["given_read"], reading["missing"]) == (False, [])
    assert reading["upkeep"] is None


def test_a_press_sent_twice_is_read_once(world: World, asker: Asker) -> None:
    """protects=criterion 1 with the stand-in on: the same press sends one
    request, and it is read once;
    fails_when=a second reading or proposal is stored, or the two answers
    differ;
    no_claim=two owners who send at one moment are
    test_reading_commit.py's.
    """
    record_rules(world)
    press = uuid4()
    first, second = (post_request(asker, press_id=press) for _ in range(2))
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    set_company(world.company.id)
    assert ArchitecturalReading.objects.count() == 1
    assert Proposal.objects.filter(command_name=DAY).count() == 1


class _Broken(Exception):
    """An error of the test's."""


@pytest.mark.parametrize("where", ["in the stand-in", "in the database"])
def test_a_failure_leaves_the_request_stored_and_waiting(
    world: World,
    asker: Asker,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    where: str,
) -> None:
    """protects=criterion 17: an error raised as the stand-in reads leaves
    the request stored, waiting and with nothing read, a person can decide
    it, and no word of it is logged;
    fails_when=the endpoint fails, the request is lost, a row of the reading
    is left, or the log holds the request's text, which the error raised
    here does;
    no_claim=the error is the test's.
    """
    record_rules(world)
    text = "Marmalade on my doorstep."

    def breaks(self: Any, request: Any) -> Any:
        if where == "in the database":
            # Leaves the transaction aborted up to the savepoint.
            ArchitecturalRequest.objects.extra(where=["no_such_column = 1"]).exists()
        raise _Broken(request.request.text)

    monkeypatch.setattr(StandInRequestReader, "read", breaks)
    before = table_counts()
    response = post_request(asker, text)
    assert response.status_code == 200, response.content
    assert (response.json()["state"], response.json()["text"]) == ("waiting", text)
    set_company(world.company.id)
    request = ArchitecturalRequest.objects.get()
    changed = {
        table for table, count in table_counts().items() if count != before[table]
    }
    # The request's own row, its call's result and its entry in the log.
    assert changed == {"architectural_request", "command_result", "audit_entry"}
    (line,) = [
        one for one in caplog.records if one.name == "architectural.reading_at_once"
    ]
    assert str(request.id) in line.getMessage() and line.exc_info is None
    assert "Marmalade" not in caplog.text
    assert _by_staff(world, request.id)["reading"] is None
    decided(world, request.id)


def test_with_the_stand_in_off_a_request_waits_for_the_runner(
    world: World, asker: Asker, settings: Any
) -> None:
    """protects="Which way it runs": with the setting off the request that
    stores it reads nothing, and it is the runner's to take until a person
    decides it;
    fails_when=it is read, or the runner does not find it;
    no_claim=the runner's command is build 2's.
    """
    settings.ARCHITECTURAL_STAND_IN = False
    record_rules(world)
    request_id = sent(world, asker, PERGOLA)
    assert not ArchitecturalReading.objects.exists()
    assert requests_to_read(world.company.id) == [request_id]
    decided(world, request_id)
    assert requests_to_read(world.company.id) == []
