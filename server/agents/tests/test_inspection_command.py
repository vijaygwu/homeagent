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
from agents.inspection_model import CURRENT_INSPECTION_PROMPT, largest_call_micro
from agents.inspection_record import render_inspection_document
from agents.prices import micro_to_dollars
from agents.spend import append_line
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
    ran = run(world, "--max-usd", "3")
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
    again = run(world, "--max-usd", "3")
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
    stopped = run(world, "--round", str(walked), "--max-usd", "3")
    assert stopped.exit_code == 1
    assert stopped.output == "the API answered 401 (authentication_error)"
    assert PhotographReading.objects.count() == 0
    # The line that says money was about to be spent stays.
    assert [line["kind"] for line in jsonl(files.inspection_runs_record)] == ["rounds"]
    # A model with no price cannot be called, and nothing is written for
    # it.
    priced = run(world, "--model", "no-such-model", "--max-usd", "3")
    assert priced.exit_code == 1
    assert priced.output == (
        "no-such-model cannot be called: the price table has no row for this model"
    )
    assert len(jsonl(files.inspection_runs_record)) == 1


LARGEST = 1_103_920
# What is left of nine tenths of the limit of 60 dollars with nothing
# spent, in millionths of a dollar.
RESERVABLE = 54_000_000
NO_LIMIT = (
    f"--max-usd is needed with the model {MODEL}: it is the most this one run "
    "may reserve, and no call is made without it"
)
OVER_THE_RUNS_LIMIT = (
    "one call of the largest size can cost 1.103920 dollars, which is over "
    "--max-usd, 1.103919"
)
OVER_WHAT_IS_LEFT = (
    "one call of the largest size can cost 1.103920 dollars, and 1.103919 "
    "are left of nine tenths of the limit of 60.000000"
)


def spent_already(files: AgentFiles, micro: int) -> None:
    """A ledger that opens with so much spent already, and nothing else."""
    if files.spend_ledger.exists():
        files.spend_ledger.unlink()
    append_line(
        files.spend_ledger,
        {
            "type": "opening",
            "already_spent_microusd": micro,
            "at": "2026-12-01T08:00:00+00:00",
        },
    )


@pytest.mark.django_db
def test_a_live_model_does_not_start_without_a_limit_for_its_run(
    world: World, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run that calls a model has a limit of its own: the
    command asks for `--max-usd` whenever the model is not the stand-in,
    and starts only where one call of the largest size fits under it and
    under what is left of nine tenths of the limit for everything, by the
    eval's own check;
    fails_when=a live model starts with no `--max-usd`, with an amount
    that is none, or with a millionth of a dollar too little under either;
    a run with exactly enough is refused; a refused run sends a request,
    writes a line of the record or of the ledger, stores a reading, or
    keeps the guard's lock; or the stand-in is asked for a limit;
    no_claim=the prices and the ceiling are the tables'; the three other
    agents' commands have no such limit and are not this piece's.
    """
    record_rule(world, LAWN)
    walked = start_round(world, "2025-03-12")
    added(system(world), walked, home(world, "0001", "616 Ashlee Grove"), png())
    api.replies = [message(read("616"), usage=USAGE)]

    def nothing_started(ledger_lines: int) -> bool:
        return (
            api.requests == []
            and not files.inspection_runs_record.exists()
            and len(jsonl(files.spend_ledger)) == ledger_lines
            and PhotographReading.objects.count() == 0
        )

    # No limit: nothing is looked for and nothing is locked.
    for arguments in ((), ("--round", str(walked)), ("--limit", "1")):
        refused = run(world, *arguments)
        assert (refused.exit_code, refused.output) == (1, NO_LIMIT), arguments
    assert not files.spend_ledger.exists()
    assert nothing_started(0)
    # An amount that is none is refused whichever model was asked for.
    for model in (MODEL, "stand-in"):
        refused = run(world, "--model", model, "--max-usd", "a lot")
        assert refused.exit_code == 1, model
        assert refused.output.startswith("--max-usd: "), refused.output
    assert nothing_started(0)

    # One call of the largest size must fit under the run's own limit.
    assert largest_call_micro(MODEL) == LARGEST
    refused = run(world, "--max-usd", "1.103919")
    assert (refused.exit_code, refused.output) == (1, OVER_THE_RUNS_LIMIT)
    assert nothing_started(0)
    # And under what is left of nine tenths of the limit for everything.
    spent_already(files, RESERVABLE - LARGEST + 1)
    refused = run(world, "--max-usd", "3")
    assert (refused.exit_code, refused.output) == (1, OVER_WHAT_IS_LEFT)
    assert nothing_started(1)

    # With exactly enough under both the run starts: the lock a refused
    # run took was given back.
    spent_already(files, RESERVABLE - LARGEST)
    ran = run(world, "--max-usd", "1.103920")
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1
    assert PhotographReading.objects.count() == 1
    assert [line["kind"] for line in jsonl(files.inspection_runs_record)] == ["rounds"]
    assert [line["type"] for line in jsonl(files.spend_ledger)] == [
        "opening",
        "reserved",
        "settled",
    ]


@pytest.mark.django_db
def test_a_run_whose_every_call_fails_stops_at_its_own_limit(
    world: World, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a provider's outage cannot use up what is left under the
    guard from one command: a call that failed keeps its reservation as
    spent, a photograph whose calls all failed is left while the run goes
    on, and the guard refuses the attempt that would take the run past
    `--max-usd`, at which the command stops and exits 1;
    fails_when=the run goes on reserving past its limit, by one attempt
    or to the last photograph; it stops before its limit is reached; a
    request is sent that was not reserved for; the command exits 0; or a
    reading is stored for a photograph whose calls failed;
    no_claim=every call is answered 500 by the transport; what an attempt
    reserves is read from the ledger and not worked out here.
    """
    record_rule(world, LAWN)
    walked = start_round(world, "2025-03-12")
    photographs = [
        added(
            system(world),
            walked,
            home(world, f"000{place}", f"61{place} Ashlee Grove"),
            png(tail=str(place).encode()),
        )
        for place in range(1, 9)
    ]
    api.replies = [lambda request: api_error(500, "api_error")]
    limit = 1_300_000
    stopped = run(world, "--max-usd", "1.3")
    assert stopped.exit_code == 1, stopped.output
    lines = jsonl(files.spend_ledger)
    reserved = [line for line in lines if line["type"] == "reserved"]
    # Every attempt reserves the same, since every request is the same but
    # for its picture, whose bytes are not what is reserved for.
    (amount,) = {line["amount_microusd"] for line in reserved}
    assert 0 < amount < LARGEST
    # As many attempts as fit under the run's limit, and not one more.
    fit = limit // amount
    assert len(reserved) == fit == len(api.requests)
    assert fit * amount <= limit < (fit + 1) * amount
    # Each kept its reservation as spent, and nothing was settled.
    assert [line["type"] for line in lines] == ["reserved", "failed"] * fit
    # Three attempts for a photograph, so the run went on past the first
    # photographs and stopped well before the last.
    left, begun = divmod(fit, 3)
    assert 2 <= left < len(photographs) - 1
    said = stopped.output.splitlines()
    assert said[:left] == [
        f"{photograph_id}: left with no reading (the API answered 500 (server error))"
        for photograph_id in photographs[:left]
    ]
    at_the_limit = (
        f"an attempt that can cost {micro_to_dollars(amount)} dollars would take "
        f"this run, at {micro_to_dollars(fit * amount)}, past its limit of "
        "1.300000"
    )
    assert said[left:] == [at_the_limit], (begun, stopped.output)
    assert PhotographReading.objects.count() == 0
    # The line that says money was about to be spent was written once.
    assert [line["kind"] for line in jsonl(files.inspection_runs_record)] == ["rounds"]

    # The stand-in is asked for no limit, and reserves nothing.
    with_stand_in = run(world, "--model", "stand-in")
    assert with_stand_in.exit_code == 0, with_stand_in.output
    assert len(jsonl(files.spend_ledger)) == 2 * fit
    assert PhotographReading.objects.count() == len(photographs)
