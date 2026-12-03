"""The eval sends what the runner sends (the last clause of criterion 21
of docs/specs/m4-2-2-owner-reply-agent.md): for an association of a
loaded world, the two blocks of the system prompt that the eval builds
for a case of that association are, byte for byte, those the runner
builds for an email of it.

The eval reads the world's files and opens no database; the runner reads
what the loads recorded. Here both are run on one world, by their own
commands, and what each sends is read where it leaves: at a transport in
the provider's place. The world is seed 1 at the small scale, loaded,
with its documents and its standards of upkeep recorded by the commands
that record them. Its three associations are the three ways a block can
go wrong: one with the standards and no amendment, one with the standards
and a replaced section, and one with a replaced section and no standards.

No model is called. Every test here is rolled back.
"""

import json
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from agents import model as model_module
from agents.owner_reply import system_actor
from agents.owner_reply_model import CURRENT_OWNER_REPLY_PROMPT
from agents.tests.support import CannedTransport, manage, message
from conftest import PASSWORD, executed
from tenancy.context import set_company
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.generator import WORLD_FILE, write_world
from world.tests.loading import read_id_map, run
from world.upkeep import DOCUMENTS_2_FILE

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
SUBJECT = "A question about the rules"
DAY = "2025-03-10"
STANDARDS = "Standards for the Upkeep of Homes of"
FIXTURE_GOLDEN = "blocks-golden.jsonl"
# A draft with no part: what the transport answers every request with.
NO_PART: Json = {"parts": [], "left_open": []}


def lines_of(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def sentence_of(association: str) -> str:
    """The one sentence of an email that names the association it is of,
    so that a request is told by what its user message holds."""
    return f"A question from a home of {association}."


def body_of(association: str) -> str:
    return f"Hello,\n\n{sentence_of(association)}\n\nA made-up owner"


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Seed 1's small world, written, loaded, and its documents of both
    files written and recorded, by the commands a person runs."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    write_world(tmp_path, 1, "small")
    steps: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("load_world", ()),
        ("build_documents", ()),
        ("build_inspections", ()),
        ("build_upkeep", ()),
        ("load_documents", ()),
        ("load_documents", ("--file", DOCUMENTS_2_FILE)),
    )
    for command, flags in steps:
        ran = run(command, tmp_path, *flags)
        assert ran.exit_code == 0, (command, ran.output)
    return tmp_path


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, handed to the real model: it
    answers every request with a draft that holds no part, and keeps what
    it was sent."""
    transport = CannedTransport(lambda request: message(NO_PART))
    monkeypatch.setattr(model_module, "testing_transport", transport)
    return transport


def an_owner_of(world: Json, association: str) -> str:
    """The sender's line of the first person of the world, by its order,
    who has an address and whose homes are all of that association."""
    of_unit = {unit["key"]: unit["association"] for unit in world["units"]}
    owned: dict[str, set[str]] = {}
    for ownership in world["ownerships"]:
        for person in ownership["persons"]:
            owned.setdefault(person, set()).add(of_unit[ownership["unit"]])
    for person in world["persons"]:
        if person["email"] and owned.get(person["key"]) == {association}:
            return f"{person['full_name']} <{person['email']}>"
    raise AssertionError(f"no owner of {association} alone has an address")


def a_case(association: str) -> Json:
    """A case of `dev` written by hand: an email of that association, of
    the day and with the words the runner's email has."""
    return {
        "id": f"blocks-{association}",
        "set": "dev",
        "kind": "report",
        "association": association,
        "received_date": DAY,
        "subject": SUBJECT,
        "body": body_of(association),
        "figures": None,
        "asks": [{"nothing": "report"}],
        "planted": None,
        "twin": None,
    }


def sent_for(api: CannedTransport, association: str, places: range) -> Json:
    """The one request among those at `places` whose user message holds
    the email of that association."""
    (found,) = [
        api.sent(place)
        for place in places
        if sentence_of(association) in json.dumps(api.sent(place)["messages"])
    ]
    return found


@pytest.mark.django_db
def test_the_eval_sends_the_blocks_the_runner_sends_for_a_loaded_world(
    folder: Path, api: CannedTransport
) -> None:
    """protects=the eval sends what the runner sends: for each association
    of a loaded world, with the standards of upkeep and without, with a
    replaced section and without, the two blocks of the system prompt
    that `eval_owner_reply_agent` sends for a case of it, built from the
    world's files, are, byte for byte and mark for mark, those
    `draft_owner_replies` sends for an email of it, built from what the
    loads recorded;
    fails_when=the eval orders an association's documents otherwise than
    the documents piece lists them, leaves the second file's documents
    out or puts them elsewhere, sends a replaced section or drops one in
    force, names a document or a section otherwise, or sends another
    fixed text than the runner's;
    no_claim=seed 1 at the small scale, three associations; the user
    message is not compared: the runner's holds what the books give a
    home, and a case's figures are handed in.
    """
    world = json.loads((folder / WORLD_FILE).read_bytes())
    company_id = UUID(read_id_map(folder)["company"])
    associations = [entry["key"] for entry in world["associations"]]
    with_standards = {
        line["association"] for line in lines_of(folder / DOCUMENTS_2_FILE)
    }
    documents = lines_of(folder / DOCUMENTS_FILE)
    amended = {line["association"] for line in documents if line["amends"] is not None}
    # The three ways a block can differ are all here.
    assert len(associations) == 3
    assert 0 < len(with_standards) < len(associations)
    assert amended - with_standards and amended & with_standards
    assert set(associations) - amended
    assert {line["association"] for line in lines_of(folder / FACTS_FILE)} == set(
        associations
    )

    # The runner: an email of an owner of each association, taken in as a
    # load takes one, and drafted by the product's own command.
    set_company(company_id)
    for association in associations:
        executed(
            "receive_owner_email",
            {
                "source_key": f"blocks:{association}",
                "received_date": DAY,
                "from_address": an_owner_of(world, association),
                "subject": SUBJECT,
                "body": body_of(association),
            },
            system_actor(company_id),
        )
    drafted = manage(
        "draft_owner_replies", "--company", str(company_id), "--max-usd", "3"
    )
    assert drafted.exit_code == 0, drafted.output
    assert "3 emails: 0 drafted, 3 need a person" in drafted.output, drafted.output
    assert len(api.requests) == 3
    runners = range(3)

    # The eval: a case of each association, in a fixture file beside the
    # world's files, run by the eval's own command.
    golden = folder / FIXTURE_GOLDEN
    golden.write_text(
        "".join(json.dumps(a_case(association)) + "\n" for association in associations),
        encoding="ascii",
    )
    ran = manage(
        "eval_owner_reply_agent",
        "--dir",
        str(folder),
        "--set",
        "dev",
        "--max-usd",
        "3",
        "--model",
        MODEL,
        "--golden",
        str(golden),
    )
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 6
    evals = range(3, 6)

    seen = []
    for association in associations:
        theirs = sent_for(api, association, runners)
        ours = sent_for(api, association, evals)
        # Two blocks, each with its text and its cache marker.
        assert len(ours["system"]) == len(theirs["system"]) == 2
        assert ours["system"] == theirs["system"], association
        texts = [block["text"] for block in ours["system"]]
        assert [text.encode("utf-8") for text in texts] == [
            block["text"].encode("utf-8") for block in theirs["system"]
        ], association
        assert ours["model"] == theirs["model"] == MODEL
        # The first block is the fixed text's, and the second holds the
        # association's own documents: its name is in every title.
        (name,) = [
            entry["name"]
            for entry in world["associations"]
            if entry["key"] == association
        ]
        assert texts[0] == CURRENT_OWNER_REPLY_PROMPT.instructions
        assert name in texts[1]
        assert (f"{STANDARDS} {name}" in texts[1]) == (association in with_standards)
        seen.append(texts[1])
    # Three associations, three blocks of documents.
    assert len(set(seen)) == 3
