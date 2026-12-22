"""A quotation and a sentence, in a module of their own (criterion 19 of
docs/specs/m4-3-homeowner-assistant.md): `agents/quoting.py`, which a
command can ask without importing a model client, and the Owner reply
agent, whose requests and sentences are the same as before the functions
moved there.

The digests were taken from the code before anything moved. No test here
has a database, and none calls a model.
"""

import hashlib
import json
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

import pytest

from agents import owner_reply_model, quoting
from agents.files import AgentFiles
from agents.owner_reply_model import (
    OWNER_REPLY_PROMPTS,
    AnthropicOwnerReplyModel,
    fixed_text,
    output_schema,
)
from agents.owner_reply_repair import RepairRequest
from agents.tests.owner_reply_repair_support import BROKEN, R1
from agents.tests.owner_reply_support import (
    AMENDED,
    AMENDED_TEXT,
    GRACE,
    GRACE_FIRST,
    PETS,
    PETS_FIRST,
    PETS_SECOND,
    TEMPLATES,
    request,
)
from agents.tests.support import CannedTransport, held, message

MODEL = "claude-opus-5-5"
SERVER = Path(quoting.__file__).resolve().parents[1]

# Taken on 2026-12-22 from the code as it stood before the move. The four
# request bodies are a draft's with the figures, a draft's without, and
# the repairs of two answers that broke a rule, each as a transport was
# sent it.
REQUESTS_SHA256 = "09fc5a15971f20544bd497e60292bbccc7d2d85717fdbeb6d94829102d515bb5"
FIXED_TEXTS_SHA256 = "1df58a4e1fba12ee81320f8160374711c91b8ddf5ab1f2da8c0694c1406cb87f"
# Every wording of the world's documents cut into its sentences, with
# where each begins and ends.
SENTENCES_SHA256 = "a916b40c83b122e9a75c5622bda1677abcd5012ab1c891d7001a61cea3cc65aa"


def digest(pieces: Iterable[bytes]) -> str:
    """The SHA-256 of some pieces, each after its own length."""
    whole = hashlib.sha256()
    for piece in pieces:
        whole.update(f"{len(piece)}:".encode())
        whole.update(piece)
    return whole.hexdigest()


@pytest.mark.usefixtures("marker_key")
def test_the_owner_reply_agent_sends_the_bytes_it_sent(files: AgentFiles) -> None:
    """protects=moving the sentence functions changed nothing the Owner
    reply agent sends: its measurement is of these requests;
    fails_when=one byte of a draft's or of a repair's request, of the
    schema or of either version's fixed text is another than before the
    move;
    no_claim=the bodies are of one made-up association, as a transport in
    the provider's place was sent them. An SDK that writes a body another
    way fails this test too, and is then a finding of its own.
    """
    transport = CannedTransport(message({"parts": [], "left_open": []}))
    guard = held(files)
    model = AnthropicOwnerReplyModel(MODEL, guard, transport)
    model.answer(request())
    model.answer(request(None))
    for rule in ("false_quotation", "stray_digit"):
        model.repair(RepairRequest(request(), 1, BROKEN[rule], rule, R1))
    guard.unlock()
    assert len(transport.bodies) == 4
    assert digest(transport.bodies) == REQUESTS_SHA256
    texts = [fixed_text(prompt) for prompt in OWNER_REPLY_PROMPTS.values()]
    assert digest(text.encode() for text in [*texts, output_schema()]) == (
        FIXED_TEXTS_SHA256
    )


def test_every_wording_of_the_world_is_cut_as_it_was() -> None:
    """protects=a sentence begins and ends where it did: what a quotation
    is held to did not move with the functions;
    fails_when=a wording of the world's documents gives another sentence,
    another beginning or another end than before the move;
    no_claim=the wordings are read as they are written, with a fact's
    place in braces and no clause in it.
    """
    pieces = []
    for path in sorted(TEMPLATES.glob("*.txt")):
        for line in path.read_text().splitlines():
            text = quoting.one_spaced(line)
            starts, ends = quoting.sentence_bounds(text)
            sentences = quoting.sentences_of(line)
            assert all(quoting.stands_in(one, line) for one in sentences)
            cut = [sentences, sorted(starts), sorted(ends)]
            pieces.append(json.dumps(cut).encode())
    assert len(pieces) > 100
    assert digest(pieces) == SENTENCES_SHA256


def test_the_old_module_hands_the_same_functions_back() -> None:
    """protects=there is one rule of a quotation: the runner, the eval and
    the grading of the Owner reply agent, which import it from the agent's
    model, ask the functions a command asks;
    fails_when=a name of the old module is a copy, or is gone;
    no_claim=what the functions say is held by the checks' own tests.
    """
    for name in (
        "SENTENCE_MARKS",
        "one_spaced",
        "sentence_bounds",
        "sentences_of",
        "stands_in",
    ):
        assert getattr(owner_reply_model, name) is getattr(quoting, name), name


def test_the_module_is_imported_with_no_model_client() -> None:
    """protects=a command can hold a quotation to its section without
    importing a model client;
    fails_when=importing `agents.quoting` in a fresh process brings in the
    SDK, the HTTP client, Django or another module of this project's
    agents;
    no_claim=what the command itself imports is the command's.
    """
    code = (
        "import sys, agents.quoting\n"
        "print(sorted(name for name in sys.modules if name.split('.')[0] in "
        "('agents', 'anthropic', 'httpx2', 'django', 'pydantic')))"
    )
    ran = subprocess.run(
        [sys.executable, "-c", code],
        cwd=SERVER,
        capture_output=True,
        text=True,
        check=True,
    )
    assert ran.stdout.strip() == "['agents', 'agents.quoting']"


def test_a_quotation_is_whole_sentences_of_a_section() -> None:
    """protects=a quotation is one whole sentence of a section or several
    that follow each other, word for word;
    fails_when=a piece of a sentence, a sentence with one letter changed,
    two sentences with one between them left out, or an empty text
    stands in a section; or a whole sentence, two that follow each other,
    a sentence after an amendment's colon, or one written with other white
    space does not;
    no_claim=the Owner reply agent's own tests try far more texts.
    """
    assert quoting.stands_in(PETS_FIRST, PETS)
    assert quoting.stands_in(f"{PETS_FIRST}\n  {PETS_SECOND}", PETS)
    assert quoting.stands_in(PETS_FIRST.removesuffix("."), PETS)
    assert quoting.stands_in(AMENDED_TEXT, AMENDED)
    for false in (
        "",
        "   ",
        PETS_FIRST.removeprefix("These "),
        PETS_FIRST.removesuffix(" to 2."),
        PETS_FIRST.replace("2", "3"),
        PETS_FIRST.lower(),
        GRACE_FIRST,
    ):
        assert not quoting.stands_in(false, PETS), false
    third = quoting.sentences_of(PETS)[2]
    assert not quoting.stands_in(f"{PETS_FIRST} {third}", PETS)
    assert quoting.sentences_of(GRACE)[0] == GRACE_FIRST
