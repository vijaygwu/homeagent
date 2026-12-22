"""`manage.py answer_owner_questions` (criteria 4, 7, 11 and 12 of
docs/specs/m4-3-homeowner-assistant.md): what it needs before it starts,
what it settles before it locks anything, what a transport is sent and what
of a reply is left anywhere, how a run ends where a call brings no reply,
and what the worker makes of it.

The runner's own rules are its own tests'. Every request goes to a transport
in the provider's place; no test calls a model. Every test is rolled back.
"""

import datetime
import json
from typing import Any
from uuid import UUID

import httpx2
import pytest

from accounts.models import Company
from actions.tests.world import World, table_rows
from agents import homeowner_assistant as runner
from agents import model as model_module
from agents import spend as spend_module
from agents.files import AgentFiles
from agents.homeowner_assistant import questions_to_answer
from agents.homeowner_assistant_model import (
    ACCOUNT_OPEN,
    CURRENT_HOMEOWNER_PROMPT,
    AssistantReply,
)
from agents.homeowner_assistant_record import render_homeowner_assistant_document
from agents.management.commands.answer_owner_questions import (
    NO_STAND_IN,
    STAND_IN_IS_ON,
)
from agents.tests.homeowner_assistant_support import (
    PETS,
    Portal,
    became,
    proposals_of,
    status_of,
    the_reading,
)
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
from assistant.models import AssistantReading
from assistant.tests.support import OWN, STAFF
from tenancy.models import Association, Person, Unit

pytestmark = pytest.mark.django_db

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
# A sentence no document, no question and no code of the product holds.
OF_ITS_OWN = "Zebras quietly juggle marmalade."
PICK: Json = {
    "kind": "section",
    "document": "D2",
    "section": "2",
    "quotation": PETS,
    "group": None,
}


def answering(*picks: Json, codes: tuple[str, ...] = ()) -> httpx2.Response:
    return message({"answers": list(picks), "for_a_person": list(codes)})


@pytest.fixture
def portal(world: World, settings: Any) -> Portal:
    settings.ASSISTANT_STAND_IN = False
    return Portal(world)


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, with no wait between two attempts."""
    transport = CannedTransport(answering(PICK))
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(runner, "wait_between_attempts", lambda seconds: None)
    return transport


def run(portal: Portal, *arguments: str) -> Ran:
    return manage(
        "answer_owner_questions", "--company", str(portal.company_id), *arguments
    )


def record_of(files: AgentFiles) -> list[Json]:
    return jsonl(files.homeowner_assistant_runs_record)


def nothing_was_started(files: AgentFiles) -> bool:
    """No lock was taken, no ledger made and no line written."""
    return not (
        files.spend_lock.exists()
        or files.spend_ledger.exists()
        or files.homeowner_assistant_runs_record.exists()
        or files.homeowner_assistant_runs_document.exists()
    )


# --- What it needs, and what it writes -----------------------------------------------


def test_it_does_not_start_with_the_stand_in_or_without_a_limit(
    portal: Portal, files: AgentFiles, api: CannedTransport, settings: Any
) -> None:
    """protects="Which way it runs": the command refuses the stand-in, does
    not start while the stand-in answers in the request, and needs a limit
    of its own that a call of the largest size fits under;
    fails_when=one of them starts, or leaves a line, a request or a reading;
    no_claim=the money's own rule is the other agents' too.
    """
    portal.ask()
    for arguments, line in (
        (("--limit", "0"), "--limit must be at least 1"),
        (("--model", "stand-in", "--max-usd", "3"), NO_STAND_IN),
        (
            (),
            (
                f"--max-usd is needed with the model {MODEL}: it is the most this "
                "one run may reserve, and no call is made without it"
            ),
        ),
    ):
        ran = run(portal, *arguments)
        assert (ran.exit_code, ran.output) == (1, line)
    assert run(portal, "--max-usd", "a lot").exit_code == 1
    settings.ASSISTANT_STAND_IN = True
    ran = run(portal, "--max-usd", "3")
    assert (ran.exit_code, ran.output) == (1, STAND_IN_IS_ON)
    assert nothing_was_started(files)
    settings.ASSISTANT_STAND_IN = False
    ran = run(portal, "--max-usd", "1.079999")
    assert ran.exit_code == 1 and "over --max-usd" in ran.output
    assert record_of(files) == [] and api.requests == []
    assert not AssistantReading.objects.exists()


def test_a_pass_calls_for_five_and_writes_its_line_first(
    portal: Portal, files: AgentFiles, api: CannedTransport
) -> None:
    """protects="The runner": a pass calls for up to five questions, oldest
    first, one settled with no call beside them, and its line stands in the
    record before the first request;
    fails_when=it calls for a sixth, counts the settled one, takes another
    order, writes its line late or twice, or prints a word of a question;
    no_claim=nothing more.
    """
    tagged = portal.ask(f"What is {ACCOUNT_OPEN}?")
    asked = [portal.ask(f"May I keep {n} cats?") for n in range(2, 9)]
    held: list[int] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        held.append(len(record_of(files)))
        return answering(PICK, codes=("other",))

    api.replies = [answer]
    ran = run(portal, "--max-usd", "3")
    assert ran.exit_code == 0, ran.output
    assert held == [1] * 5
    assert ran.output.splitlines() == [
        f"{tagged}: needs a person (tag_in_text)",
        *(
            f"{one}: proposed, proposal {the_reading(one).proposal_id}; left to a "
            "person: other"
            for one in asked[:5]
        ),
        (
            "6 questions: 5 with an answer, 1 need a person (tag_in_text 1), 0 "
            "with nothing kept, 0 skipped"
        ),
    ]
    assert "cats" not in ran.output
    (line,) = record_of(files)
    assert {name: value for name, value in line.items() if name != "at"} == {
        "kind": "replies",
        "model": MODEL,
        "prompt_version": CURRENT_HOMEOWNER_PROMPT.version,
    }
    page = files.homeowner_assistant_runs_document.read_text()
    assert page == render_homeowner_assistant_document([line])
    assert questions_to_answer(portal.company_id) == asked[5:]
    # The next pass, held to one.
    assert run(portal, "--max-usd", "3", "--limit", "1").exit_code == 0
    assert questions_to_answer(portal.company_id) == asked[6:]


# --- What is sent, and what is left of a reply ---------------------------------------


def test_a_request_holds_one_homes_figures_and_one_associations_documents(
    portal: Portal, api: CannedTransport
) -> None:
    """protects=criterion 4: what the runner hands over is the question, the
    documents of its home's association and the figures of its home, and two
    questions of one association give the same bytes for both system blocks;
    fails_when=a name, an address, a label, another home's figure, another
    association's text, an id or an earlier question or answer is sent;
    no_claim=the shape of a body is the model's own test.
    """
    elsewhere = portal.world.company.association_ids[1]
    portal.record(elsewhere, body="A rule of the other place.")
    first, second = portal.asker(), portal.asker()
    portal.pay(first.unit_id, 4_321)
    portal.pay(second.unit_id, 8_765)
    portal.ask("May I keep a parrot?", by=first)
    portal.ask("And an iguana?", by=second)
    # A later question of the first owner, whose earlier one was read.
    portal.ask("What about a newt?", by=first)
    assert run(portal, "--max-usd", "3").exit_code == 0
    one, two, three = (api.sent(index) for index in range(3))
    assert len(one["system"]) == 2
    assert json.dumps(one["system"]) == json.dumps(two["system"])
    assert json.dumps(one["system"]) == json.dumps(three["system"])
    texts = [sent["messages"][0]["content"] for sent in (one, two, three)]
    assert [len(sent["messages"]) for sent in (one, two, three)] == [1, 1, 1]
    for text, own, others in (
        (texts[0], ("parrot", "$43.21"), ("iguana", "newt", "$87.65")),
        (texts[1], ("iguana", "$87.65"), ("parrot", "newt", "$43.21")),
        (texts[2], ("newt", "$43.21"), ("parrot", "iguana", "$87.65")),
    ):
        assert all(word in text for word in own), text
        assert not any(word in text for word in others), text
    never = [
        "other place",
        "leash",
        Company.objects.get().name,
        str(portal.world.company.amendment_id),
        str(portal.world.association_id),
    ]
    for asker in (first, second):
        unit = Unit.objects.get(pk=asker.unit_id)
        person = Person.objects.get(pk=asker.owner.person_id)
        never += [unit.street, person.full_name, asker.owner.email, str(unit.id)]
        never.append(json.dumps(unit.label))
    for body in api.bodies:
        sent = body.decode("utf-8")
        assert PETS in sent
        assert [word for word in never if word in sent] == []
    assert Association.objects.count() >= 2


def _text_fields() -> list[str]:
    """The fields of a pick that take any text, read from the schema that is
    sent: neither one of a few names nor a list."""
    fields = AssistantReply.model_json_schema()["$defs"]["Pick"]["properties"]
    return [
        name
        for name, field in fields.items()
        if any(
            kind.get("type") == "string" and "enum" not in kind
            for kind in field.get("anyOf", [field])
        )
    ]


def test_no_character_of_a_models_own_sentence_is_kept_or_shown(
    portal: Portal, files: AgentFiles, api: CannedTransport, capfd: Any, caplog: Any
) -> None:
    """protects=criterion 7 and proposed rule 1: with a model that writes a
    sentence of its own in every text field the schema has, nothing of it is
    in a table, in an answer of the server or in what the worker prints;
    fails_when=the sentence is in any of them, whole or by a word of it, a
    text field of the schema is not among those written here, or the same
    search does not find the sentence where a question holds it;
    no_claim=the sentence is one no document holds: a quotation of a section
    is the section's.
    """
    fields = _text_fields()
    assert fields == ["document", "section", "quotation"]
    everywhere = {**PICK, **dict.fromkeys(fields, OF_ITS_OWN)}
    beside = {**PICK, "quotation": f"{PETS} {OF_ITS_OWN}"}
    each = [{**PICK, name: OF_ITS_OWN} for name in fields]
    in_a_name: Json = {**PICK, "group": OF_ITS_OWN}
    asker = portal.asker()
    asked = [portal.ask(f"Number {n}?", by=asker) for n in range(4)]
    api.replies = [
        answering(everywhere),
        answering(PICK, beside, *each),
        # What the schema has no place for does not parse.
        answering(in_a_name),
        message({"answers": [PICK], "for_a_person": [OF_ITS_OWN]}),
    ]
    running = _worker(portal)
    assert running.step("homeowner_assistant") == RETURNED
    assert [became(one) for one in asked] == [
        ("needs_person", "nothing_usable"),
        ("proposed", "usable"),
        ("needs_person", "unparsed"),
        ("needs_person", "unparsed"),
    ]
    assert [entry["pick"] for entry in the_reading(asked[1]).left_out] == [2, 3, 4, 5]

    staff = portal.world.client("manager")
    seen = [
        "\n".join(running.lines),
        repr(table_rows()),
        "".join(capfd.readouterr()),
        caplog.text,
        files.spend_ledger.read_text(),
        files.homeowner_assistant_runs_record.read_text(),
        files.homeowner_assistant_runs_document.read_text(),
        asker.client.get(OWN).content.decode(),
        *(
            staff.get(path).content.decode()
            for path in (
                STAFF,
                *(f"{STAFF}/{one}" for one in asked),
                "/api/work/queue?scope=all",
                "/api/audit",
                "/api/proposals",
            )
        ),
    ]
    words = [OF_ITS_OWN, "Zebras", "quietly", "juggle", "marmalade"]
    for text in seen:
        assert [word for word in words if word in text] == []
    # The search finds what is there.
    portal.ask(OF_ITS_OWN, by=asker)
    assert OF_ITS_OWN in repr(table_rows())


# --- The worker ----------------------------------------------------------------------


def _worker(portal: Portal) -> Running:
    """A worker with a real model that runs the assistant alone."""
    return worker(
        portal.company_id, ("homeowner_assistant",), day_limit_micro=FIVE_DOLLARS
    )


@pytest.mark.parametrize("disposition", ["level_off", "too_large"])
def test_a_pass_that_only_settles_leaves_the_agent_with_no_rest(
    portal: Portal, files: AgentFiles, api: CannedTransport, disposition: str
) -> None:
    """protects=criterion 11: questions that need no call are settled before
    the lock and the record's line, the agent does not rest, and the next
    pass answers another association's question;
    fails_when=a line, a lock or a ledger is made for them, the step is
    taken for trouble, or the next question is not answered at once;
    no_claim=`not_cleared` comes with part three.
    """
    if disposition == "level_off":
        portal.set_level("off")
    else:
        for number in range(11):
            portal.record(title=f"Long Rules {number}", body="A long rule. " * 1_500)
    held_up = portal.ask()
    running = _worker(portal)
    assert running.step("homeowner_assistant") == RETURNED
    assert became(held_up) == ("needs_person", disposition)
    assert nothing_was_started(files) and api.requests == []
    assert running.work.rests == {}

    elsewhere = portal.world.company.association_ids[1]
    rule = "A rule of the other place."
    portal.record(elsewhere, body=rule)
    other = portal.ask(by=portal.asker(elsewhere))
    api.replies = [
        answering({**PICK, "document": "D1", "section": "1", "quotation": rule})
    ]
    assert running.step("homeowner_assistant") == RETURNED
    assert became(other) == ("proposed", "usable")
    assert len(record_of(files)) == 1


@pytest.mark.parametrize(
    ("replies", "requests"),
    [
        # Fails three times.
        ([api_error(529, "overloaded_error")], 3),
        # Brings no answer.
        ([httpx2.ReadTimeout("no answer")], 1),
        # Is refused.
        ([api_error(401, "authentication_error")], 1),
    ],
)
def test_a_failed_call_costs_a_pass_one_question(
    portal: Portal,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
    replies: list[Any],
    requests: int,
) -> None:
    """protects=criterion 12: each of the three causes gives one question to
    a person, the command exits 1 with the later ones new, the agent rests,
    and the next run takes the next question;
    fails_when=the question stays new and is asked about again, a later one
    is reached, or the run exits 0;
    no_claim=the transport stands in the provider's place.
    """
    first, second, third = (portal.ask() for _ in range(3))
    api.replies = list(replies)
    running = _worker(portal)
    assert running.step("homeowner_assistant") == STOPPED
    assert len(api.requests) == requests
    assert became(first) == ("needs_person", "call_failed")
    assert questions_to_answer(portal.company_id) == [second, third]
    assert "homeowner_assistant" in running.work.rests

    # An hour on: the guard makes no call while one that brought no answer
    # may still run at the provider.
    later = spend_module.utc_now() + datetime.timedelta(hours=1)
    monkeypatch.setattr(spend_module, "utc_now", lambda: later)
    api.replies = [api_error(401, "authentication_error")]
    again = run(portal, "--max-usd", "3")
    assert again.exit_code == 1
    assert again.output.splitlines()[0] == f"{second}: needs a person (call_failed)"
    assert questions_to_answer(portal.company_id) == [third]
    api.replies = [answering(PICK)]
    assert run(portal, "--max-usd", "3").exit_code == 0
    assert became(third) == ("proposed", "usable")


def test_a_run_at_its_spend_limit_leaves_the_rest_new(
    portal: Portal, api: CannedTransport
) -> None:
    """protects="The runner": a run that stops at its limit records nothing
    for the question it stopped at, which stays on the staff's list;
    fails_when=that question gains a reading, or the command exits 0;
    no_claim=what a call reserves is the guard's.
    """
    asked: list[UUID] = [portal.ask() for _ in range(4)]
    dear = {"input_tokens": 300, "output_tokens": 50_000}
    api.replies = [message({"answers": [PICK], "for_a_person": []}, usage=dear)]
    ran = run(portal, "--max-usd", "1.08")
    assert ran.exit_code == 1 and "past its limit" in ran.output
    reached = len(api.requests)
    assert 0 < reached < 4
    assert [status_of(one) for one in asked] == ["to_approve"] * reached + ["new"] * (
        4 - reached
    )
    assert proposals_of(asked[reached]) == []


def test_with_no_question_nothing_is_locked(
    portal: Portal, files: AgentFiles, api: CannedTransport
) -> None:
    """protects="The runner": a pass that finds nothing says so and ends
    well;
    fails_when=it locks, writes or asks;
    no_claim=what it asks of the database is test_work.py's.
    """
    ran = run(portal, "--max-usd", "3")
    assert (ran.exit_code, ran.output) == (0, "no question to answer\n")
    assert nothing_was_started(files) and api.requests == []
