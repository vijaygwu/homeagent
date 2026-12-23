"""`manage.py read_architectural_requests`
(docs/specs/m4-8-architectural-request-agent.md, "The runner"; criteria 20
to 22): what it needs before it starts, when it takes the guard's lock and
writes its line, what a transport is sent, and how a run ends where a call
brings no reply.

The runner's own rules are its own tests'. Every request goes to a transport
in the provider's place; no test calls a model. The first tests stand in for
the runner and ask no database; the others are rolled back.
"""

import datetime
import json
import re
from typing import Any
from uuid import UUID, uuid4

import httpx2
import pytest

from accounts.models import Company
from actions.tests.world import World, table_rows
from agents import architectural_request as runner
from agents import model as model_module
from agents.architectural_request import (
    PASSED_OVER,
    READ,
    RECORDED,
    REQUEST_OPEN,
    SKIPPED,
    THROWN_AWAY,
    RequestDone,
    RequestReader,
    RequestSent,
    build_request,
    requests_to_read,
)
from agents.architectural_request_model import (
    CURRENT_ARCHITECTURAL_PROMPT,
    INSTRUCTIONS_V2,
)
from agents.architectural_request_record import render_document
from agents.files import AgentFiles
from agents.management.commands import read_architectural_requests as command
from agents.owner_reply import DocumentGiven, SectionGiven
from agents.tests.support import (
    CannedTransport,
    Ran,
    api_error,
    jsonl,
    manage,
    message,
)
from agents.tests.test_work import FIVE_DOLLARS, Running, worker
from agents.work import RETURNED, STOPPED
from architectural.models import ArchitecturalReading
from architectural.tests.reading_support import (
    DAYS,
    LIMIT,
    SILENCE,
    day_after,
    record_rules,
    set_level,
    the_reading,
)
from architectural.tests.support import Asker, new_asker, stored
from tenancy.models import Person, Unit

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
VERSION = CURRENT_ARCHITECTURAL_PROMPT.version
COMPANY = "00000000-0000-4000-8000-0000000000c7"
TEXT = "Paint the gate ochre."
NOTHING: Json = {
    "limit": None,
    "silence": None,
    "asked": [],
    "given": [],
    "upkeep": None,
}
DOCUMENTS = (
    DocumentGiven("a", "rules", "Rules", (SectionGiven("1", "Answers", LIMIT),)),
)


@pytest.fixture(autouse=True)
def the_runner_reads(settings: Any) -> None:
    settings.ARCHITECTURAL_STAND_IN = False


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, with no wait between two attempts."""
    transport = CannedTransport(message(NOTHING))
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(runner, "wait_between_attempts", lambda seconds: None)
    return transport


def read(*arguments: str, company: object = COMPANY) -> Ran:
    return manage("read_architectural_requests", "--company", str(company), *arguments)


def record_of(files: AgentFiles) -> list[Json]:
    return jsonl(files.architectural_request_runs_record)


def nothing_was_started(files: AgentFiles) -> bool:
    """No lock was taken, no ledger made and no line written."""
    return not (
        files.spend_lock.exists()
        or files.spend_ledger.exists()
        or files.architectural_request_runs_record.exists()
        or files.architectural_request_runs_document.exists()
    )


# --- With the runner stood in for, and no database -----------------------------------


class ARunner:
    """Stands in for the runner's two functions: the requests that wait are
    ids, and each is asked about unless the test says how it ended."""

    def __init__(self, *ended: RequestDone | None) -> None:
        self.ended = ended
        self.ids = [uuid4() for _ in ended]
        self.handed: Json = {}

    def requests_to_read(self, company_id: UUID) -> list[UUID]:
        assert str(company_id) == COMPANY
        return self.ids

    def read_requests(
        self,
        company_id: UUID,
        request_ids: list[UUID],
        reader: RequestReader,
        *,
        limit: int,
        on_read: Any,
        prompt: str,
    ) -> list[RequestDone]:
        self.handed = {"limit": limit, "prompt": prompt, "model": reader.model_id}
        done = []
        for request_id, ended in zip(request_ids, self.ended, strict=True):
            one = ended
            if one is None:
                sent = build_request(
                    RequestSent("paint", TEXT),
                    DOCUMENTS,
                    purpose={"request": str(request_id)},
                    prompt=prompt,
                )
                reader.read(sent)
                one = RequestDone(request_id, RECORDED, outcome=READ, called=True)
            done.append(one)
            on_read(one)
        return done


def stand_in_for(monkeypatch: pytest.MonkeyPatch, runs: ARunner) -> ARunner:
    monkeypatch.setattr(command, "requests_to_read", runs.requests_to_read)
    monkeypatch.setattr(command, "read_requests", runs.read_requests)
    return runs


def test_it_does_not_start_with_the_stand_in_or_without_a_limit(
    files: AgentFiles, api: CannedTransport, settings: Any
) -> None:
    """protects=criterion 22's other half: the command refuses the stand-in,
    does not start while the stand-in reads inside the request, and needs a
    limit of its own;
    fails_when=one of them starts, asks a database or leaves a line;
    no_claim=the money's own rule is the other agents' too.
    """
    for arguments, line in (
        (("--limit", "0"), "--limit must be at least 1"),
        (("--model", "stand-in", "--max-usd", "3"), command.NO_STAND_IN),
        (
            (),
            (
                f"--max-usd is needed with the model {MODEL}: it is the most this "
                "one run may reserve, and no call is made without it"
            ),
        ),
    ):
        ran = read(*arguments)
        assert (ran.exit_code, ran.output) == (1, line)
    assert read("--max-usd", "a lot").exit_code == 1
    settings.ARCHITECTURAL_STAND_IN = True
    ran = read("--max-usd", "3")
    assert (ran.exit_code, ran.output) == (1, command.STAND_IN_IS_ON)
    assert nothing_was_started(files) and api.requests == []


def test_the_line_is_written_before_the_first_call_and_once(
    files: AgentFiles, api: CannedTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the first request that needs a call opens the reader, whose
    line stands in the record before the first request, once for a run, and
    the lock is let go at the end; what is printed and written holds no
    owner's text;
    fails_when=the line is late or written twice, a request settled with no
    call writes one, five is not the most a pass calls for, or a word of a
    request is printed;
    no_claim=the runner is stood in for.
    """
    held: list[int] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        held.append(len(record_of(files)))
        return message(NOTHING)

    api.replies = [answer]
    settled = RequestDone(uuid4(), PASSED_OVER, why="gone")
    runs = stand_in_for(monkeypatch, ARunner(settled, None, None))
    ran = read("--max-usd", "3")
    assert ran.exit_code == 0, ran.output
    assert held == [1, 1]
    assert runs.handed == {"limit": 5, "prompt": VERSION, "model": MODEL}
    (line,) = record_of(files)
    assert {name: value for name, value in line.items() if name != "at"} == {
        "kind": "readings",
        "model": MODEL,
        "prompt_version": VERSION,
    }
    page = files.architectural_request_runs_document.read_text()
    assert page == render_document([line])
    ledger = files.spend_ledger.read_text()
    assert "ochre" not in ran.output + ledger + page + json.dumps(line)
    # The lock was let go of: the next run takes it.
    assert read("--max-usd", "3").exit_code == 0
    assert len(record_of(files)) == 2


def test_a_run_that_calls_for_nothing_locks_and_writes_nothing(
    files: AgentFiles, api: CannedTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a pass with no request, or whose requests all need no call,
    leaves no lock, no ledger and no line: the worker takes a run that wrote
    its line and called nothing for trouble;
    fails_when=one of them is there, or a run ends with 1;
    no_claim=the runner is stood in for.
    """
    stand_in_for(monkeypatch, ARunner())
    ran = read("--max-usd", "3")
    assert (ran.exit_code, ran.output) == (0, "no request to read\n")
    off = RequestDone(
        uuid4(), RECORDED, outcome="needs_person", disposition="level_off"
    )
    stand_in_for(monkeypatch, ARunner(off))
    ran = read("--max-usd", "3")
    assert ran.exit_code == 0
    assert ran.output.splitlines() == [
        f"{off.request_id}: needs a person (level_off)",
        (
            "1 request: 0 read, 0 with a day proposed, 1 need a person (level_off "
            "1), 0 with nothing kept, 0 skipped"
        ),
    ]
    assert nothing_was_started(files) and api.requests == []


def test_money_that_does_not_fit_stops_the_run_before_its_line(
    files: AgentFiles, api: CannedTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=no line and no call where one call of the largest size does
    not fit under `--max-usd`, for a model with no price, or with no key; and
    a run at its limit ends with 1;
    fails_when=a line is written, a request is sent, or the exit is 0;
    no_claim=what a call reserves is the guard's.
    """
    stand_in_for(monkeypatch, ARunner(None))
    ran = read("--max-usd", "1.079999")
    assert ran.exit_code == 1 and "over --max-usd" in ran.output
    ran = read("--max-usd", "3", "--model", "no-such-model")
    assert ran.exit_code == 1 and "no-such-model cannot be called" in ran.output
    with monkeypatch.context() as patch:
        patch.delenv("ANTHROPIC_API_KEY")
        ran = read("--max-usd", "3")
        assert ran.exit_code == 1 and "ANTHROPIC_API_KEY is not set" in ran.output
    assert record_of(files) == [] and api.requests == []
    dear = {"input_tokens": 300, "output_tokens": 50_000}
    api.replies = [message(NOTHING, usage=dear)]
    stand_in_for(monkeypatch, ARunner(None, None, None))
    ran = read("--max-usd", "1.08")
    assert ran.exit_code == 1 and "past its limit" in ran.output
    assert 0 < len(api.requests) < 3


def test_what_is_printed_of_a_request() -> None:
    """protects=a run's lines are ids, codes and a day;
    fails_when=one of the ways a request can end has another line;
    no_claim=the runner's own tests say when each comes.
    """
    one, proposal = uuid4(), uuid4()
    day = datetime.date(2025, 4, 18)
    for done, said in (
        (RequestDone(one, PASSED_OVER, why="gone"), "passed over: it no longer waits"),
        (RequestDone(one, THROWN_AWAY, why="changed"), "nothing kept, since what"),
        (RequestDone(one, SKIPPED, why="already_read"), "skipped: it was read or"),
        (
            RequestDone(one, RECORDED, outcome=READ, day=day, proposal_id=proposal),
            f"read, 2025-04-18 proposed, proposal {proposal}",
        ),
        (
            RequestDone(one, RECORDED, outcome=READ, day=day),
            "read, 2025-04-18 worked out and a day recorded already",
        ),
        (RequestDone(one, RECORDED, outcome=READ), "read, no day worked out"),
    ):
        assert command.read_line(done).startswith(f"{one}: {said}")


# --- With the runner and a database --------------------------------------------------


@pytest.fixture
def asker(world: World) -> Asker:
    record_rules(world)
    return new_asker(world)


def _limit_as_sent(request: httpx2.Request) -> httpx2.Response:
    """A reply that quotes the limit and what silence means, by the
    reference their document was sent under."""
    documents = json.loads(request.read())["system"][1]["text"]
    before = documents[: documents.index(LIMIT)]
    reference = re.findall(r'"(D\d+)"', before)[-1]
    return message(
        {
            **NOTHING,
            "limit": {
                "document": reference,
                "section": "7.1",
                "quotation": LIMIT,
                "days": DAYS,
            },
            "silence": {
                "document": reference,
                "section": "7.2",
                "quotation": SILENCE,
                "means": "approved",
            },
        }
    )


@pytest.mark.django_db
def test_a_run_sends_one_associations_sections_and_one_request_and_proposes_a_day(
    world: World, asker: Asker, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=criterion 20 for the runner: what is sent is the fixed text,
    the sections in force of the request's own association, and its kind and
    its text; and the day of the sentence quoted is proposed;
    fails_when=a name, an address, a label, an id, a day, another request or
    the company's name is sent, or no day is proposed;
    no_claim=the shape of a body is the model's own test.
    """
    requests = [
        stored(world, asker, kind="paint", text="Paint the gate ochre."),
        stored(world, asker, kind="other", text="Hang a hammock."),
    ]
    api.replies = [_limit_as_sent]
    ran = read("--max-usd", "3", company=world.company.id)
    assert ran.exit_code == 0, ran.output
    assert "ochre" not in ran.output and "2 with a day proposed" in ran.output
    for request in requests:
        reading = the_reading(request.id)
        assert (reading.outcome, reading.disposition) == ("read", "usable")
        assert (reading.model, reading.prompt_version) == (MODEL, VERSION)
        assert reading.proposal is not None
        assert reading.proposal.payload["day"] == day_after(request.sent_on)
    texts = [api.sent(place)["messages"][0]["content"] for place in (0, 1)]
    assert "ochre" in texts[0] and "hammock" not in texts[0]
    assert "hammock" in texts[1] and "ochre" not in texts[1]
    unit = Unit.objects.get(pk=asker.unit_id)
    never = [
        Company.objects.get().name,
        unit.street,
        str(unit.id),
        str(world.association_id),
        *(person.full_name for person in Person.objects.all()),
        *(str(request.id) for request in requests),
        *(request.sent_on.isoformat() for request in requests),
    ]
    for place, body in enumerate(api.bodies):
        assert api.sent(place)["system"][0]["text"] == INSTRUCTIONS_V2
        assert [word for word in never if word in body.decode()] == []
    assert len(record_of(files)) == 1


@pytest.mark.django_db
def test_no_word_of_a_models_own_is_kept(
    world: World, asker: Asker, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=with a model that writes a sentence of its own in every field
    that takes a text, nothing of it is in a table, a file or a printed line;
    fails_when=the sentence is in any of them;
    no_claim=the sentence is one no document holds.
    """
    own = "Zebras quietly juggle marmalade."
    place = {"document": own, "section": own, "quotation": own}
    api.replies = [
        message(
            {
                "limit": {**place, "days": 3},
                "silence": {**place, "means": "approved"},
                "asked": [{**place, "things": ["colors"]}],
                "given": [{"thing": "colors", "state": "named", "words": own}],
                "upkeep": {**place, "who": "owner"},
            }
        )
    ]
    request = stored(world, asker)
    ran = read("--max-usd", "3", company=world.company.id)
    assert ran.exit_code == 0, ran.output
    assert the_reading(request.id).outcome == "read"
    kept = (
        ran.output
        + repr(table_rows())
        + files.spend_ledger.read_text()
        + files.architectural_request_runs_document.read_text()
    )
    assert [word for word in ("Zebras", "marmalade") if word in kept] == []


@pytest.mark.django_db
def test_the_worker_does_not_rest_the_agent_for_a_pass_that_called_nothing(
    world: World, asker: Asker, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a request that needs no call is recorded with no lock and no
    line, so that the worker takes the step for no trouble and the next
    request is read at once;
    fails_when=a line is made for it, the agent rests, or the next request
    waits;
    no_claim=nothing more.
    """
    tagged = stored(world, asker, text=f"What is {REQUEST_OPEN}?")
    running: Running = worker(
        world.company.id, ("architectural_request",), day_limit_micro=FIVE_DOLLARS
    )
    assert running.step("architectural_request") == RETURNED
    assert the_reading(tagged.id).disposition == "tag_in_text"
    assert nothing_was_started(files) and running.work.rests == {}
    request = stored(world, asker)
    assert running.step("architectural_request") == RETURNED
    assert the_reading(request.id).outcome == "read"
    assert len(record_of(files)) == 1 and running.work.rests == {}


@pytest.mark.django_db
def test_a_failed_call_costs_a_pass_one_request(
    world: World, asker: Asker, api: CannedTransport
) -> None:
    """protects=a request whose call brings no reply goes to a person, the
    command exits 1 with the later ones unread, and the agent rests;
    fails_when=the request stays unread and is asked about again, a later one
    is reached, or the run exits 0;
    no_claim=the transport stands in the provider's place.
    """
    first, second = stored(world, asker), stored(world, asker)
    api.replies = [api_error(529, "overloaded_error")]
    running: Running = worker(
        world.company.id, ("architectural_request",), day_limit_micro=FIVE_DOLLARS
    )
    assert running.step("architectural_request") == STOPPED
    assert len(api.requests) == 3
    assert the_reading(first.id).disposition == "call_failed"
    assert requests_to_read(world.company.id) == [second.id]
    assert "architectural_request" in running.work.rests


@pytest.mark.django_db
def test_an_association_at_off_is_read_by_no_model(
    world: World, asker: Asker, api: CannedTransport
) -> None:
    """protects=a level of `off` reads nothing of an association's requests;
    fails_when=its request is sent;
    no_claim=the other levels are the runner's own tests.
    """
    set_level(world, "off")
    request = stored(world, asker)
    ran = read("--max-usd", "3", company=world.company.id)
    assert ran.exit_code == 0 and "(level_off)" in ran.output
    assert the_reading(request.id).disposition == "level_off"
    assert api.requests == [] and ArchitecturalReading.objects.count() == 1
