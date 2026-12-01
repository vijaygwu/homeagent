"""`manage.py read_inspection_photographs`
(docs/specs/m4-7-2-photograph-reading.md, "The runner"): the lines it
prints for each photograph and each closing, its totals, the line a run
with a real model writes in the agent's tracked record before its first
call, and its exit when a run stops.

The runner's own rules are held by the runner's tests. Every request here
goes to a transport in the provider's place; no test calls a model.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.models import Proposal
from actions.tests.world import World
from agents import inspection as runner
from agents import model as model_module
from agents.files import AgentFiles
from agents.inspection_model import CURRENT_INSPECTION_PROMPT
from agents.inspection_record import render_inspection_document
from agents.tests.support import CannedTransport, api_error, jsonl, manage, message
from inspections.models import PhotographReading, ViolationClosingProposal
from inspections.tests.reading import home
from inspections.tests.support import (
    LAWN,
    added,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
USAGE = {
    "input_tokens": 700,
    "output_tokens": 90,
    "cache_read_input_tokens": 0,
    "cache_creation_input_tokens": 1_200,
}


def read(number: str | None, *kinds: str) -> Json:
    """A reply that read a number and found the kinds given."""
    return {
        "outcome": "read",
        "reason": None,
        "number_seen": number,
        "words_seen": None,
        "found": [{"kind": kind, "observation": "Seen in the yard."} for kind in kinds],
    }


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, handed to the real model."""
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(runner, "wait_between_attempts", lambda seconds: None)
    return transport


def run(world: World, *arguments: str) -> Any:
    return manage(
        "read_inspection_photographs", "--company", str(world.company.id), *arguments
    )


@pytest.mark.django_db
def test_the_stand_in_is_handed_no_picture_and_hands_every_photograph_to_a_person(
    world: World, files: AgentFiles
) -> None:
    """protects=the command reads the photographs nobody has read and
    then proposes closings, prints one line for each and the totals, and
    with the stand-in, which it hands no picture, writes no line of the
    tracked record and no ledger;
    fails_when=a photograph is read twice, the stand-in's run writes a
    line, or the totals are not of what was done;
    no_claim=the stand-in knows only the world's pictures, which the seed
    hands it: here it knows none.
    """
    record_rule(world, LAWN)
    walked = start_round(world, "2025-03-12")
    first = added(system(world), walked, home(world, "0001", "616 Ashlee Grove"), png())
    second = added(
        system(world), walked, home(world, "0002", "617 Ashlee Grove"), png(tail=b"2")
    )
    ran = run(world, "--model", "stand-in")
    assert ran.exit_code == 0, ran.output
    assert ran.output == (
        f"{first}: needs a person (declined): The stand-in knows no such picture.\n"
        f"{second}: needs a person (declined): The stand-in knows no such picture.\n"
        "2 photographs: 0 read with nothing found, 0 read with 0 findings proposed "
        "in all, 2 handed to a person (declined 2), 0 passed over, 0 left with no "
        "reading\n"
        "0 violations not closed: 0 closings proposed, 0 passed over\n"
    )
    assert PhotographReading.objects.count() == 2
    assert not files.inspection_runs_record.exists()
    assert not files.spend_ledger.exists()
    # A second run reads no photograph the first read.
    again = run(world, "--model", "stand-in")
    assert again.exit_code == 0, again.output
    assert again.output == (
        "no photograph to read\n"
        "0 violations not closed: 0 closings proposed, 0 passed over\n"
    )
    assert PhotographReading.objects.count() == 2


@pytest.mark.django_db
def test_a_run_with_a_real_model_writes_its_line_first_and_says_what_it_did(
    world: World, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=with a model that is not the stand-in the command takes
    the guard's lock and writes a line of the agent's tracked record
    before its first call, and its lines say what became of each
    photograph and which closing was proposed;
    fails_when=the record's line is written after the first request or
    not at all, a line or a total is not of what the run did, or a
    closing is proposed without its line;
    no_claim=the replies are the transport's.
    """
    record_rule(world, LAWN)
    cut = home(world, "0001", "616 Ashlee Grove")
    wild = home(world, "0002", "617 Ashlee Grove")
    other = home(world, "0003", "618 Ashlee Grove")
    # February: the lawn of the first home is found, by a person.
    february = start_round(world, "2025-02-12")
    seen = added(system(world), february, cut, png(tail=b"february"))
    violation_id = UUID(record_finding(world, seen)["violation_id"])
    # March: the three homes again.
    march = start_round(world, "2025-03-12")
    photographs = [
        added(system(world), march, unit, png(tail=tail))
        for unit, tail in ((cut, b"a"), (wild, b"b"), (other, b"c"))
    ]
    held: list[list[Json]] = []

    def answering(reply: Json) -> Any:
        def answer(request: Any) -> Any:
            # What the record held when the request was made.
            held.append(jsonl(files.inspection_runs_record))
            return message(reply, usage=USAGE)

        return answer

    api.replies = [
        answering(read("616")),
        answering(read("0617", LAWN)),
        answering(read("999")),
    ]
    ran = run(world)
    assert ran.exit_code == 0, ran.output
    (proposal_id,) = Proposal.objects.filter(
        command_name="record_inspection_finding"
    ).values_list("id", flat=True)
    (closing,) = ViolationClosingProposal.objects.all()
    assert ran.output == (
        f"{photographs[0]}: read, nothing found\n"
        f"{photographs[1]}: read, 1 finding proposed: {proposal_id}\n"
        f"{photographs[2]}: needs a person (wrong_number): The number read in the "
        "picture is not this home's.\n"
        "3 photographs: 1 read with nothing found, 1 read with 1 finding proposed "
        "in all, 1 handed to a person (wrong_number 1), 0 passed over, 0 left with "
        "no reading\n"
        f"violation {violation_id}: closing proposed from photograph "
        f"{photographs[0]}, proposal {closing.proposal_id}\n"
        "1 violation not closed: 1 closing proposed, 0 passed over\n"
    )
    assert (closing.violation_id, closing.photograph_id) == (
        violation_id,
        photographs[0],
    )
    # The record's line was there before the first request was sent.
    (line,) = jsonl(files.inspection_runs_record)
    assert line == {
        "kind": "rounds",
        "at": line["at"],
        "model": MODEL,
        "prompt_version": CURRENT_INSPECTION_PROMPT.version,
    }
    assert held == [[line], [line], [line]]
    document = files.inspection_runs_document.read_text()
    assert document == render_inspection_document([line])
    assert "- Runs of `read_inspection_photographs` with a real model: 1\n" in document
    assert [entry["type"] for entry in jsonl(files.spend_ledger)] == [
        "reserved",
        "settled",
    ] * 3

    # Run again: nothing is left to read, no line is added, and the
    # closing that waits is not proposed twice.
    again = run(world)
    assert again.exit_code == 0, again.output
    assert again.output == (
        "no photograph to read\n"
        "1 violation not closed: 0 closings proposed, 1 passed over "
        "(closing_waits 1)\n"
    )
    assert jsonl(files.inspection_runs_record) == [line]
    assert len(api.requests) == 3


@pytest.mark.django_db
def test_a_run_that_stops_exits_1(
    world: World, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the command exits 1, with the reason, when the run stops
    before its end, and refuses what it cannot run;
    fails_when=a refused credential, an unknown round or a limit of
    nothing ends with exit 0;
    no_claim=the photograph the run stopped at has no reading, and a
    later run takes it up again.
    """
    record_rule(world, LAWN)
    walked = start_round(world, "2025-03-12")
    added(system(world), walked, home(world, "0001", "616 Ashlee Grove"), png())
    assert run(world, "--limit", "0").output == "--limit must be at least 1"
    missing = "01960000-0000-7000-8000-00000000dead"
    unknown = run(world, "--round", missing, "--model", "stand-in")
    assert unknown.exit_code == 1
    assert unknown.output == f"{missing} is not a round of this company"
    api.replies = [api_error(401, "authentication_error")]
    stopped = run(world, "--round", str(walked))
    assert stopped.exit_code == 1
    assert stopped.output == "the API answered 401 (authentication_error)"
    assert PhotographReading.objects.count() == 0
    # The line that says money was about to be spent stays.
    assert [line["kind"] for line in jsonl(files.inspection_runs_record)] == ["rounds"]
    # A model with no price cannot be called, and nothing is written for
    # it.
    priced = run(world, "--model", "no-such-model")
    assert priced.exit_code == 1
    assert priced.output == (
        "no-such-model cannot be called: the price table has no row for this model"
    )
    assert len(jsonl(files.inspection_runs_record)) == 1
