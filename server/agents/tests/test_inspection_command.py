"""`manage.py read_inspection_photographs`
(docs/specs/m4-7-2-photograph-reading.md, "The runner"): the lines it
prints for each photograph and each closing, its totals, the line a run
with a real model writes in the agent's tracked record before its first
call, and its exit when a run stops.

The runner's own rules are held by the runner's tests. Every request here
goes to a transport in the provider's place; no test calls a model.
"""

from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import transaction

from actions.models import Proposal
from actions.tests.world import World
from agents import inspection as runner
from agents import model as model_module
from agents.files import AgentFiles
from agents.inspection_model import (
    CURRENT_INSPECTION_PROMPT,
    InspectionModel,
    StandInInspectionModel,
    largest_call_micro,
)
from agents.inspection_record import render_inspection_document
from agents.management.commands import read_inspection_photographs as command_module
from agents.management.commands import seed_photograph_readings as seed_module
from agents.prices import micro_to_dollars
from agents.spend import append_line
from agents.tests.inspection_support import NUMBER, Walk, build_walk, reading_of, scene
from agents.tests.support import CannedTransport, Ran, api_error, jsonl, manage, message
from inspections.models import PhotographReading, ViolationClosingProposal
from inspections.tests.reading import home
from inspections.tests.support import (
    LAWN,
    MAILBOX,
    MILDEW,
    WEEDS,
    added,
    png,
    record_finding,
    record_rule,
    sha256,
    start_round,
    system,
)
from inspections.tests.taylor import UPKEEP_SECTIONS, record_upkeep
from world import pictures
from world.generator import dump_line
from world.inspections import (
    INSPECTIONS_FILE,
    PHOTOGRAPH,
    ROUND,
    lines_text,
    scene_json,
)
from world.upkeep import INSPECTIONS_2_FILE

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


# --- S2: --dir of read_inspection_photographs (docs/specs/s2-work-on-temporal.md) ----
#
# Criterion 10 of that spec. The association is the letter's fixture with
# its rules in the world's own wordings (`build_walk`), so that the stand-in
# can hold a scene against them; a photograph is a drawing the world's code
# makes of a scene; and a world's folder is written here, with the lines of
# its photographs in the form the world's files have. No test calls a model.

# The key the world's files give their one association with inspections.
ASSOCIATION = "assoc-001"
# Two Wednesdays after the fixture's two rounds: neither is the pickup day
# of the trash containers nor the day before it.
APRIL = "2025-04-09"
MAY = "2025-05-07"
UNKNOWN = "The stand-in knows no such picture."
NO_VIOLATION = "0 violations not closed: 0 closings proposed, 0 passed over\n"
DIR_REFUSED = (
    "--dir is taken with --model stand-in alone, and not with the model {model}: "
    "it names the folder of a world whose pictures the stand-in is handed"
)


def six_rules_walk() -> Walk:
    """The fixture's association with a rule line of each of the six kinds
    in force: its three earlier ones, and one for weeds, for mildew and
    for the mailbox, each citing its section of the standards of upkeep."""
    walk = build_walk()
    document_id = record_upkeep(walk.taylor)
    for kind in (WEEDS, MILDEW, MAILBOX):
        walk.rule(kind, UPKEEP_SECTIONS[kind][0], document_id=document_id)
    return walk


def round_line(walked_on: str) -> Json:
    """A round's line as the world's first file holds one."""
    return {
        "type": ROUND,
        "key": f"{ASSOCIATION}:round:1",
        "association": ASSOCIATION,
        "walked_on": walked_on,
    }


def photograph_line(place: int, shown: pictures.Scene) -> Json:
    """A photograph's line as a file of the world's inspections holds one:
    its scene, and the SHA-256 and the byte count of the picture the
    world's code draws of it. Its keys are made up: the stand-in is handed
    a picture by its SHA-256 and its scene alone."""
    picture = pictures.draw(shown)
    walked = f"{ASSOCIATION}:round:1"
    return {
        "type": PHOTOGRAPH,
        "key": f"{walked}:unit-{place:04d}",
        "round": walked,
        "unit": f"unit-{place:04d}",
        "scene": scene_json(shown),
        "sha256": sha256(picture),
        "byte_count": len(picture),
    }


def world_folder(
    folder: Path, first: list[Json] | None = None, second: list[Json] | None = None
) -> Path:
    """A folder as a loaded world leaves it, as far as `--dir` reads it:
    inspections.jsonl with the lines of `first` and inspections-2.jsonl
    beside it with those of `second`, each only where its lines are
    given."""
    folder.mkdir(parents=True)
    for name, lines in ((INSPECTIONS_FILE, first), (INSPECTIONS_2_FILE, second)):
        if lines is not None:
            (folder / name).write_text(lines_text(lines), encoding="ascii")
    return folder


def read_them(walk: Walk, *arguments: str) -> Ran:
    """`read_inspection_photographs` for the walk's company, as manage.py
    runs it."""
    return manage(
        "read_inspection_photographs", "--company", str(walk.company_id), *arguments
    )


def findings_of(photograph_id: UUID) -> list[Proposal]:
    """The findings proposed on a photograph, by kind."""
    return sorted(
        Proposal.objects.filter(
            command_name="record_inspection_finding",
            payload__photograph_id=str(photograph_id),
        ),
        key=lambda proposal: str(proposal.payload["kind"]),
    )


def held_of(photograph_id: UUID) -> Json:
    """What a photograph's reading and the findings proposed on it hold,
    but for their ids and their times."""
    reading = reading_of(photograph_id)
    return {
        "outcome": reading.outcome,
        "disposition": reading.disposition,
        "rules_sent": reading.rules_sent,
        "number_seen": reading.number_seen,
        "reason": reading.reason,
        "model": reading.model,
        "prompt_version": reading.prompt_version,
        "found": [
            (proposal.payload["kind"], proposal.payload["observation"])
            for proposal in findings_of(photograph_id)
        ],
    }


def nothing_was_spent(files: AgentFiles) -> bool:
    """No lock was taken, no ledger kept and no line added to this agent's
    record of runs."""
    return not (
        files.spend_lock.exists()
        or files.spend_ledger.exists()
        or files.inspection_runs_record.exists()
    )


class Undone(Exception):
    """Raised inside a savepoint to roll it back."""


def as_the_seed_reads(
    walk: Walk, photographs: list[UUID], *lines: list[Json]
) -> list[Json]:
    """What the runner makes of these photographs with the stand-in that
    the seed's function builds from the lines of a world's files, which is
    how the seed reads a round: what each reading holds, in the order of
    the photographs. Nothing of it is kept: the photographs are read
    inside a savepoint that is rolled back, so that the command can read
    the same ones after it."""
    held: list[Json] = []
    try:
        with transaction.atomic():
            walk.read(seed_module.stand_in_knowing(*lines), *photographs)
            held = [held_of(photograph_id) for photograph_id in photographs]
            raise Undone
    except Undone:
        pass
    assert not PhotographReading.objects.filter(photograph_id__in=photographs).exists()
    return held


@pytest.mark.django_db
def test_dir_reads_a_picture_of_either_file_of_the_world_as_the_seed_reads_it(
    files: AgentFiles, tmp_path: Path
) -> None:
    """protects=`read_inspection_photographs --model stand-in --dir D`
    hands the stand-in the pictures that inspections.jsonl in D names and
    those that inspections-2.jsonl beside it names, so that a photograph
    of the world is read by its scene, as `seed_photograph_readings` reads
    it (criterion 10 of docs/specs/s2-work-on-temporal.md);
    fails_when=a photograph whose picture the first file names, or one
    that only the second file names, goes to a person as a picture the
    stand-in does not know; its reading, or the findings proposed on it,
    are not what the runner makes of it with the stand-in the seed's
    function builds from the same lines; a picture that neither file
    names is read; a line or a total the command prints is not of what
    the run did; or the stand-in's run takes the lock or writes a ledger
    or a line of the record;
    no_claim=the smallest folder that shows it: one line of each file,
    written here in the form the world's files have, for pictures the
    world's code draws. The world's own files are held by the tests of
    the seed. The stand-in works its answer out from the scene and from
    the rules it is sent, and reads no picture.
    """
    walk = six_rules_walk()
    april = walk.round(APRIL)
    shown = [
        # Of the first drawing, named by a line of inspections.jsonl.
        scene(lawn="overgrown"),
        # Of the second drawing, named by a line of inspections-2.jsonl
        # and by none of the first file.
        scene("962", drawing=2, mailbox="upright", siding="mildew"),
        # Drawn by the world's code as well, and named by neither file.
        scene("963", garden=3),
    ]
    homes = [
        walk.unit_id,
        walk.home("0043", "962 Ashlee Grove"),
        walk.home("0044", "963 Ashlee Grove"),
    ]
    photographs = [
        walk.photograph(april, unit_id, one)
        for unit_id, one in zip(homes, shown, strict=True)
    ]
    first = [round_line(APRIL), photograph_line(1, shown[0])]
    second = [photograph_line(2, shown[1])]
    folder = world_folder(tmp_path / "world", first, second)
    expected = as_the_seed_reads(walk, photographs, first, second)

    ran = read_them(walk, "--model", "stand-in", "--dir", str(folder))

    assert ran.exit_code == 0, ran.output
    # Each reading is what the seed's way makes of the same photograph: the
    # two the files name are read by their scenes, and the third is not.
    assert [held_of(photograph_id) for photograph_id in photographs] == expected
    assert [(one["outcome"], one["reason"]) for one in expected] == [
        ("proposed", None),
        ("proposed", None),
        ("needs_person", UNKNOWN),
    ]
    (lawn,) = findings_of(photographs[0])
    (mildew,) = findings_of(photographs[1])
    assert (lawn.payload["kind"], mildew.payload["kind"]) == (LAWN, MILDEW)
    assert ran.output == (
        f"{photographs[0]}: read, 1 finding proposed: {lawn.id}\n"
        f"{photographs[1]}: read, 1 finding proposed: {mildew.id}\n"
        f"{photographs[2]}: needs a person (declined): {UNKNOWN}\n"
        "3 photographs: 0 read with nothing found, 2 read with 2 findings "
        "proposed in all, 1 handed to a person (declined 1), 0 passed over, 0 "
        "left with no reading\n" + NO_VIOLATION
    )
    assert nothing_was_spent(files)


@pytest.mark.django_db
def test_a_picture_of_the_world_goes_to_a_person_without_dir_and_is_read_with_it(
    files: AgentFiles, tmp_path: Path
) -> None:
    """protects=without `--dir` the command is as it was: the stand-in is
    handed no picture, and a photograph of the world goes to a person as
    one it does not know; with `--dir` the same picture of the same home
    is read by its scene, from inspections.jsonl alone where the folder
    holds no second file;
    fails_when=the stand-in knows a picture of the world though no `--dir`
    was given; the picture is not read with `--dir`; a folder with no
    inspections-2.jsonl is refused; or a line or a total the command
    prints is not of what the run did;
    no_claim=the picture is added to two rounds, since a photograph is
    read once. The lines the command prints with the stand-in and no
    `--dir`, for pictures that are no drawing of the world's, are held by
    the first test of this file.
    """
    walk = build_walk()
    shown = scene(lawn="overgrown")
    folder = world_folder(
        tmp_path / "world", [round_line(APRIL), photograph_line(1, shown)]
    )
    before = walk.photograph(walk.round(APRIL), shown=shown)

    without = read_them(walk, "--model", "stand-in")

    assert without.exit_code == 0, without.output
    assert without.output == (
        f"{before}: needs a person (declined): {UNKNOWN}\n"
        "1 photograph: 0 read with nothing found, 0 read with 0 findings "
        "proposed in all, 1 handed to a person (declined 1), 0 passed over, 0 "
        "left with no reading\n" + NO_VIOLATION
    )
    assert findings_of(before) == []

    # The same picture of the same home, in a later round.
    after = walk.photograph(walk.round(MAY), shown=shown)
    with_it = read_them(walk, "--model", "stand-in", "--dir", str(folder))

    assert with_it.exit_code == 0, with_it.output
    assert reading_of(after).outcome == "proposed", with_it.output
    (finding,) = findings_of(after)
    assert finding.payload["kind"] == LAWN
    assert with_it.output == (
        f"{after}: read, 1 finding proposed: {finding.id}\n"
        "1 photograph: 0 read with nothing found, 1 read with 1 finding "
        "proposed in all, 0 handed to a person, 0 passed over, 0 left with no "
        "reading\n" + NO_VIOLATION
    )
    assert nothing_was_spent(files)


@pytest.mark.django_db
def test_dir_is_refused_with_any_model_but_the_stand_in(
    files: AgentFiles, api: CannedTransport, tmp_path: Path
) -> None:
    """protects=`--dir` is taken with the stand-in alone: with any other
    model the command is refused with its one line before anything is
    looked for, read or locked, since a model that is called reads a
    picture itself;
    fails_when=a run with `--dir` and a model that is called starts: it
    sends a request, takes the lock, writes a line of the ledger or of
    the record, or stores a reading; the refusal is another line, or
    waits for the folder to be looked at; or the stand-in is refused the
    same arguments;
    no_claim=the refusal looks at the model's id and nothing else: a
    model with no price is refused the same way. `--max-usd` is given, so
    that nothing else stands in the run's way.
    """
    walk = build_walk()
    shown = scene(lawn="overgrown")
    folder = world_folder(
        tmp_path / "world", [round_line(APRIL), photograph_line(1, shown)]
    )
    photograph = walk.photograph(walk.round(APRIL), shown=shown)
    api.replies = [message(read(NUMBER, LAWN), usage=USAGE)]

    for model in (MODEL, "no-such-model"):
        for directory in (folder, tmp_path / "no-such-folder"):
            refused = read_them(
                walk, "--model", model, "--max-usd", "3", "--dir", str(directory)
            )
            assert (refused.exit_code, refused.output) == (
                1,
                DIR_REFUSED.format(model=model),
            ), (model, directory)
    assert api.requests == []
    assert nothing_was_spent(files)
    assert not PhotographReading.objects.filter(photograph_id=photograph).exists()

    # The stand-in takes the same arguments, and reads the photograph.
    ran = read_them(walk, "--model", "stand-in", "--max-usd", "3", "--dir", str(folder))
    assert ran.exit_code == 0, ran.output
    assert reading_of(photograph).outcome == "proposed"
    assert api.requests == [] and nothing_was_spent(files)


@pytest.mark.django_db
def test_the_seed_and_the_command_build_the_stand_in_by_one_function(
    files: AgentFiles, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the stand-in that knows a world's pictures is built in one
    place: `read_inspection_photographs --dir` and
    `seed_photograph_readings` call one function, `stand_in_knowing` of
    the seed's module, the seed with the lines of the file it is named and
    the command with the lines of each file of inspections its folder
    holds, and each hands the runner the model that function gave it;
    fails_when=the command's `stand_in_knowing` is another function than
    the seed's; either reads a photograph with a model that function did
    not build; the seed hands it anything but the lines of
    inspections.jsonl; or the command anything but those lines and then
    the lines of inspections-2.jsonl;
    no_claim=the function and the runner are each wrapped by this test,
    to note what they are handed, and are otherwise the real ones. The
    seed's `--file` is held by the seed's own tests.
    """
    # The command imports the function and does not export it again, so
    # it is read from among the module's own names.
    the_commands: object = vars(command_module)["stand_in_knowing"]
    assert the_commands is seed_module.stand_in_knowing
    assert seed_module.stand_in_knowing.__module__ == seed_module.__name__

    built: list[tuple[tuple[list[Json], ...], InspectionModel]] = []
    handed: list[InspectionModel] = []
    build = seed_module.stand_in_knowing
    read_photographs = runner.read_photographs

    def building(*lines: list[Json]) -> InspectionModel:
        model = build(*lines)
        built.append((lines, model))
        return model

    def reading(
        company_id: UUID, photograph_ids: Any, model: InspectionModel, **options: Any
    ) -> Any:
        handed.append(model)
        return read_photographs(company_id, photograph_ids, model, **options)

    for module in (seed_module, command_module):
        monkeypatch.setattr(module, "stand_in_knowing", building)
        monkeypatch.setattr(module, "read_photographs", reading)

    walk = build_walk()
    grass, boat = scene(lawn="overgrown"), scene(vehicles=("boat",))
    first = [round_line(APRIL), photograph_line(1, grass)]
    second = [photograph_line(2, boat)]
    folder = world_folder(tmp_path / "world", first, second)
    (folder / "id-map.json").write_text(
        dump_line(
            {
                "company": str(walk.company_id),
                "associations": {ASSOCIATION: str(walk.association_id)},
            }
        ),
        encoding="ascii",
    )

    # The seed reads the round its file names, of a picture that file names.
    seeded = walk.photograph(walk.round(APRIL), shown=grass)
    ran = manage(
        "seed_photograph_readings", "--dir", str(folder), "--association", ASSOCIATION
    )
    assert ran.exit_code == 0, ran.output
    assert len(built) == 1 and len(handed) == 1
    lines, model = built[0]
    assert lines == (first,)
    assert type(model) is StandInInspectionModel
    assert handed[0] is model
    assert reading_of(seeded).outcome == "proposed"

    # The command reads a later round, of a picture only the second file
    # names.
    later = walk.photograph(walk.round(MAY), shown=boat)
    ran = read_them(walk, "--model", "stand-in", "--dir", str(folder))
    assert ran.exit_code == 0, ran.output
    assert len(built) == 2 and len(handed) == 2
    lines, model = built[1]
    assert lines == (first, second)
    assert type(model) is StandInInspectionModel
    assert handed[1] is model
    assert reading_of(later).outcome == "proposed"
    assert nothing_was_spent(files)


@pytest.mark.django_db
def test_a_folder_with_no_inspections_file_is_one_line_where_a_photograph_waits(
    files: AgentFiles, tmp_path: Path
) -> None:
    """protects=the files of `--dir` are read only where a photograph is
    to be read: a folder with no inspections.jsonl, or with a file of the
    two that does not parse, then ends the command with one line and exit
    1, and the photograph keeps its place; and where no photograph waits
    the folder is not looked at;
    fails_when=a folder with no inspections.jsonl is anything but a
    `CommandError` of one line where a photograph waits, or the
    photograph is read all the same; such a folder, or a file that does
    not parse, stops a run that has no photograph to read; or that run
    prints anything but what it prints with no `--dir`;
    no_claim=the words of the line are `read_lines`'s. A file that parses
    and names no picture hands the stand-in nothing, and is not held
    here.
    """
    walk = build_walk()
    shown = scene(lawn="overgrown")
    good = [round_line(APRIL), photograph_line(1, shown)]
    empty = world_folder(tmp_path / "empty")
    missing = tmp_path / "no-such-folder"
    damaged = world_folder(tmp_path / "damaged")
    (damaged / INSPECTIONS_FILE).write_bytes(b"not json\n")
    second_damaged = world_folder(tmp_path / "second-damaged", good)
    (second_damaged / INSPECTIONS_2_FILE).write_bytes(b"not json\n")

    def with_dir(folder: Path) -> Ran:
        return read_them(walk, "--model", "stand-in", "--dir", str(folder))

    # The association's latest round holds no photograph: nothing waits,
    # and no folder is looked at.
    april = walk.round(APRIL)
    for folder in (empty, missing, damaged, second_damaged):
        ran = with_dir(folder)
        assert (ran.exit_code, ran.output) == (
            0,
            "no photograph to read\n" + NO_VIOLATION,
        ), folder

    # A photograph waits: each folder ends the command with one line.
    photograph = walk.photograph(april, shown=shown)
    for folder in (empty, missing):
        ran = with_dir(folder)
        assert (ran.exit_code, ran.output) == (
            1,
            f"{folder / INSPECTIONS_FILE} does not exist; run build_inspections first",
        ), folder
    for folder, name in (
        (damaged, INSPECTIONS_FILE),
        (second_damaged, INSPECTIONS_2_FILE),
    ):
        ran = with_dir(folder)
        assert ran.exit_code == 1, folder
        assert ran.output.startswith(f"{folder / name} does not parse at line 1")
        assert "\n" not in ran.output, ran.output
    assert not PhotographReading.objects.filter(photograph_id=photograph).exists()

    # It kept its place: with a folder that holds the file, it is read.
    ran = with_dir(world_folder(tmp_path / "world", good))
    assert ran.exit_code == 0, ran.output
    assert reading_of(photograph).outcome == "proposed"
    assert nothing_was_spent(files)
