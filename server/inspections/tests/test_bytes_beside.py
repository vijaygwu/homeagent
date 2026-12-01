"""The bytes beside a call (docs/specs/m4-7-1-inspections.md, "Where the
bytes travel"): a photograph's bytes never stand in a payload. They come
beside the call of `add_inspection_photograph`, through
`inspections/bytes_beside.py`: `beside` sets them for the calls made
inside it, and `current` gives them to the handler.

What the command says of the bytes it is given is in
test_add_photograph.py.
"""

import ast
import re
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from pytest_django.fixtures import Settings

import inspections
from actions.tests.world import World, table_counts
from conftest import run_command
from inspections import bytes_beside
from inspections.bytes_beside import beside, current
from inspections.models import InspectionPhotographImage
from inspections.tests import files
from inspections.tests.support import (
    ADD,
    add_payload,
    inspection_rows,
    start_round,
    system,
)

SERVER_ROOT = Path(inspections.__file__).resolve().parents[1]
MODULE = "inspections/bytes_beside.py"
HANDLER = "inspections/commands/add_inspection_photograph.py"
# The id of no row.
MISSING = "01960000-0000-7000-8000-00000000dead"


class Source:
    """Bytes given as a function, which counts how often it is asked."""

    def __init__(self, content: bytes) -> None:
        self.content = content
        self.asked = 0

    def __call__(self) -> bytes:
        self.asked += 1
        return self.content


def _never() -> bytes:
    raise AssertionError("the bytes were asked for")


def _stored(photograph_id: str) -> bytes:
    """The bytes the database holds for a photograph."""
    image = InspectionPhotographImage.objects.get(photograph_id=UUID(photograph_id))
    return bytes(image.content)


def test_current_gives_the_bytes_of_the_block_it_is_asked_in() -> None:
    """protects=the bytes of one photograph reach the call they came
    beside and no other: outside a block there are none, inside one they
    are the block's, and a block that ends, by its end or by an error,
    leaves what stood before it;
    fails_when=`current` gives anything but None outside a block, gives
    other bytes than the block's inside one, gives an inner block's bytes
    after that block has ended, or still gives a block's bytes after the
    block was left by an exception; or a source that is a function is
    called when the block is entered, or not each time `current` is asked;
    no_claim=one thread; no command is called here.
    """
    assert current() is None
    with beside(b"outer"):
        assert current() == b"outer"
        with beside(b"inner"):
            assert current() == b"inner"
        assert current() == b"outer"
        source = Source(b"drawn when asked")
        with beside(source):
            assert source.asked == 0
            assert current() == b"drawn when asked"
            assert source.asked == 1
            assert current() == b"drawn when asked"
            assert source.asked == 2
        assert current() == b"outer"
    assert current() is None
    with pytest.raises(RuntimeError), beside(b"left early"):
        raise RuntimeError("left early")
    assert current() is None


@pytest.mark.django_db
def test_a_call_inside_the_block_stores_the_bytes_beside_it(world: World) -> None:
    """protects=a photograph is taken in though its payload holds no byte
    of it: the bytes that came beside the call are the ones stored;
    fails_when=a call of `add_inspection_photograph` made inside `beside`
    is not carried out, or the stored bytes are not the ones the block was
    given;
    no_claim=the system actor, one home and one file of 57 bytes.
    """
    content = files.PNG_8_BY_6
    round_id = start_round(world, "2025-02-12")
    payload = add_payload(round_id, world.company.unit_ids[0], content)
    assert set(payload) == {"round_id", "unit_id", "sha256", "byte_count"}
    with beside(content):
        outcome = run_command(ADD, payload, system(world))
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert _stored(outcome.result["photograph_id"]) == content
    assert current() is None


@pytest.mark.django_db
def test_a_call_outside_a_block_ends_bytes_missing(world: World) -> None:
    """protects=no photograph is stored without its bytes, and the bytes
    of one call never reach a later one: a call that has none beside it is
    refused with `bytes_missing`;
    fails_when=a call made with no block around it, one made after a block
    has ended, or one made after a block was left by an exception ends as
    anything but `rejected_invalid` with `bytes_missing`, or stores a row
    of the ten tables;
    no_claim=the system actor; each call is under a key of its own.
    """
    content = files.PNG_8_BY_6
    round_id = start_round(world, "2025-02-12")
    payload = add_payload(round_id, world.company.unit_ids[0], content)
    rows, counts = inspection_rows(), table_counts()

    def refused() -> None:
        outcome = run_command(ADD, payload, system(world))
        assert (outcome.outcome, outcome.error_code, outcome.detail) == (
            "rejected_invalid",
            "bytes_missing",
            "bytes_missing",
        ), outcome
        assert outcome.result is None

    refused()
    with beside(content):
        pass
    refused()
    with pytest.raises(RuntimeError), beside(content):
        raise RuntimeError("left early")
    refused()
    # Nothing was stored but the three audit entries.
    assert (inspection_rows(), table_counts()) == (
        rows,
        {**counts, "audit_entry": counts["audit_entry"] + 3},
    )


@pytest.mark.django_db
def test_a_second_call_inside_the_same_block_is_given_the_bytes_too(
    world: World,
) -> None:
    """protects=the bytes stand beside every call made inside the block,
    so that a call that follows one that was carried out, or one that was
    refused, is not met with `bytes_missing`;
    fails_when=of three calls inside one block, the first for one home,
    the second for that home again and the third for a second home, the
    first or the third is not carried out, the second ends as anything but
    `duplicate`, as when the bytes are gone after the first asking, or the
    bytes stored for either home are not the block's;
    no_claim=the system actor; the three calls name the same file.
    """
    content = files.PNG_8_BY_6
    round_id = start_round(world, "2025-02-12")
    first_home = world.company.unit_ids[0]
    second_home = world.fresh_unit()
    actor = system(world)
    with beside(content):
        first = run_command(ADD, add_payload(round_id, first_home, content), actor)
        again = run_command(ADD, add_payload(round_id, first_home, content), actor)
        second = run_command(ADD, add_payload(round_id, second_home, content), actor)
    assert (first.outcome, second.outcome) == ("executed", "executed"), (first, second)
    assert (again.outcome, again.error_code) == ("rejected_invalid", "duplicate")
    assert first.result is not None and second.result is not None
    assert first.result["photograph_id"] != second.result["photograph_id"]
    assert _stored(first.result["photograph_id"]) == content
    assert _stored(second.result["photograph_id"]) == content


@pytest.mark.django_db
def test_bytes_given_as_a_function_are_asked_for_by_the_handler_alone(
    world: World, settings: Settings
) -> None:
    """protects=a picture that is drawn when it is asked for is drawn for
    a call whose handler takes it, and for no other: the function is
    called when the handler asks, and not before;
    fails_when=a source that is a function is called when the block is
    entered; is not called once for a call that is carried out, or the
    bytes it gave are not the ones stored; or is called for a call that is
    refused before the handler asks: a payload that is not valid, a home
    that is not the company's, and a staff member's call on a copy that
    takes in no photograph from a person;
    no_claim=an agent's call, which no handler runs for, is
    test_only_a_person.py's; a replay is the next test's.
    """
    content = files.PNG_8_BY_6
    round_id = start_round(world, "2025-02-12")
    payload = add_payload(round_id, world.company.unit_ids[0], content)
    source = Source(content)
    with beside(source):
        assert source.asked == 0
        outcome = run_command(ADD, payload, system(world))
        assert source.asked == 1
    assert outcome.outcome == "executed", outcome
    assert outcome.result is not None
    assert _stored(outcome.result["photograph_id"]) == content

    # Three calls that end before the handler asks for anything.
    settings.PHOTOGRAPH_UPLOADS = False
    other_home = world.fresh_unit()
    with beside(_never):
        not_valid = run_command(ADD, {**payload, "byte_count": 0}, system(world))
        not_found = run_command(ADD, {**payload, "unit_id": MISSING}, system(world))
        off = run_command(ADD, add_payload(round_id, other_home, content), world.admin)
    assert (not_valid.outcome, not_valid.error_code) == (
        "rejected_invalid",
        "validation_error",
    )
    assert (not_found.outcome, not_found.error_code) == (
        "rejected_invalid",
        "not_found",
    )
    assert (off.outcome, off.error_code) == ("rejected_invalid", "uploads_off")


@pytest.mark.django_db
def test_a_replay_asks_for_no_bytes(world: World) -> None:
    """protects=a second load of the world draws nothing: a call under a
    key and a payload that were carried out before is answered from what
    was stored, no handler runs, and so the function that gives the bytes
    is not called;
    fails_when=the same key and payload a second time is not a replay
    with the first call's result and audit entry; the function is called
    for it, inside a block or with a function that fails when it is asked;
    a replay made outside any block ends `bytes_missing`; or a replay
    stores a row or an audit entry;
    no_claim=the system actor; the replay is of a call that was carried
    out.
    """
    content = files.PNG_8_BY_6
    round_id = start_round(world, "2025-02-12")
    payload = add_payload(round_id, world.company.unit_ids[0], content)
    actor = system(world)
    key = uuid4().hex
    source = Source(content)
    with beside(source):
        first = run_command(ADD, payload, actor, key)
    assert (first.outcome, first.replayed, source.asked) == ("executed", False, 1)
    rows, counts = inspection_rows(), table_counts()

    with beside(source):
        again = run_command(ADD, payload, actor, key)
    assert source.asked == 1
    with beside(_never):
        never = run_command(ADD, payload, actor, key)
    outside = run_command(ADD, payload, actor, key)
    for replay in (again, never, outside):
        assert (replay.replayed, replay.outcome, replay.result, replay.audit_id) == (
            True,
            "executed",
            first.result,
            first.audit_id,
        ), replay
    assert (inspection_rows(), table_counts()) == (rows, counts)


def _reached(tree: ast.Module) -> set[str]:
    """The names of `inspections.bytes_beside` a module reaches: those it
    imports from it, and the attributes it reads of the module itself."""
    names: set[str] = set()
    aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.module == "inspections.bytes_beside":
                names |= {alias.name for alias in node.names}
            elif node.module == "inspections":
                aliases |= {
                    alias.asname or alias.name
                    for alias in node.names
                    if alias.name == "bytes_beside"
                }
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "inspections.bytes_beside":
                    # Reached by its whole path, or by the name it is given.
                    aliases.add(alias.asname or "bytes_beside")
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            value = node.value
            by_name = isinstance(value, ast.Name) and value.id in aliases
            by_path = isinstance(value, ast.Attribute) and value.attr in aliases
            if by_name or by_path:
                names.add(node.attr)
    return names


def test_nothing_else_reads_or_sets_the_variable() -> None:
    """protects=the bytes of a photograph have one way into the server and
    one way out of it: the module holds one variable and two functions,
    and only the command's handler asks for the bytes;
    fails_when=bytes_beside.py holds a second variable or a function
    besides `beside` and `current`; a file of the server outside its
    tests names the variable, or reaches a name of the module other than
    the two functions; or a file other than the handler of
    `add_inspection_photograph` asks `current`;
    no_claim=the files are read on their syntax trees and as text; the
    endpoint that takes a file calls `beside` today, and the world's
    loader will: which files set the bytes is not held here.
    """
    module = ast.parse((SERVER_ROOT / MODULE).read_text(encoding="utf-8"))
    functions = [node.name for node in module.body if isinstance(node, ast.FunctionDef)]
    assert sorted(functions) == ["beside", "current"]
    variables = [
        node
        for node in ast.walk(module)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "ContextVar"
    ]
    assert len(variables) == 1
    assert bytes_beside.current is current and bytes_beside.beside is beside

    variable = re.compile(r"\b_BESIDE\b")
    asks: dict[str, set[str]] = {}
    scanned = 0
    for path in sorted(SERVER_ROOT.rglob("*.py")):
        relative = path.relative_to(SERVER_ROOT)
        if "tests" in relative.parts or relative.as_posix() == MODULE:
            continue
        scanned += 1
        source = path.read_text(encoding="utf-8")
        assert variable.search(source) is None, relative
        # Only a file that names the module can reach a name of it.
        if "bytes_beside" not in source:
            continue
        reached = _reached(ast.parse(source))
        if reached:
            asks[relative.as_posix()] = reached
    assert scanned > 40
    assert variable.search((SERVER_ROOT / MODULE).read_text(encoding="utf-8"))
    for name, reached in asks.items():
        assert reached <= {"beside", "current"}, name
    assert [name for name, reached in asks.items() if "current" in reached] == [HANDLER]
