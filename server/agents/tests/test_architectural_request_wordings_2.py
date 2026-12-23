"""The later versions of the architectural request agent's instructions beside
the wordings of its second golden file
(docs/specs/m4-8-4-instructions-after-the-trial.md, section 3, "Who writes
what").

**A failure prints places alone, and never a wording**: whoever tunes the text
reads what a failed test says, and may not read a wording of `test-2`. So nothing
here is compared inside an `assert` but lists of places and numbers.

The two modules of wordings are imported inside the test. Where one is not there
the test fails, and is not skipped: a text that was compared with nothing was not
compared.
"""

import dataclasses
import importlib
import re
from collections.abc import Iterator
from typing import Any

from agents.architectural_request_model import ARCHITECTURAL_PROMPTS, fixed_text

MODULES = {
    "dev-2": "world.architectural_wordings_dev_2",
    "test-2": "world.architectural_wordings_test_2",
}
# Everything a set is written with: the sections, the owners' texts and the
# planted lines.
COLLECTIONS = ("SECTIONS", "REQUESTS", "PLANTED")
# A text may share one fewer than this many words in a row with a wording.
WORDS_IN_A_ROW = 6
_MARK = re.compile(r"\[[A-Za-z]:(.*?)\]", re.DOTALL)
_NUMBER = re.compile(r"\{[a-z]\}")


def _runs(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {
        tuple(words[at : at + WORDS_IN_A_ROW])
        for at in range(len(words) - WORDS_IN_A_ROW + 1)
    }


def _texts(value: Any, place: str) -> Iterator[tuple[str, str]]:
    """Every text a value holds, however deep, each after its place, with the
    marks around a clause taken out."""
    if isinstance(value, str):
        yield place, _MARK.sub(lambda found: found[1], value)
    elif dataclasses.is_dataclass(value):
        for one in dataclasses.fields(value):
            yield from _texts(getattr(value, one.name), f"{place}.{one.name}")
    elif isinstance(value, dict):
        for at, one in enumerate(value.values(), 1):
            yield from _texts(one, f"{place}, value {at}")
    elif isinstance(value, list | tuple | set | frozenset):
        for at, one in enumerate(value, 1):
            yield from _texts(one, f"{place} {at}")


def _places_shared(text: str, wordings: list[tuple[str, str]]) -> list[str]:
    """The places of the wordings that share six words in a row with a text, or
    that stand in it whole and are of three words or more."""
    own = _runs(text)
    lowered = " ".join(text.lower().split())
    return [
        place
        for place, wording in wordings
        if any(own & _runs(piece) for piece in _NUMBER.split(wording))
        or (len(wording.split()) > 2 and " ".join(wording.lower().split()) in lowered)
    ]


def test_the_comparison_finds_what_is_there() -> None:
    """protects=the test below: a wording that is shared is found, wherever in a
    module it stands, with its marks and across a line's end, and is named by its
    place alone;
    fails_when=one is not found, or a place holds a word of it;
    no_claim=the wordings are written here.
    """

    @dataclasses.dataclass(frozen=True)
    class Made:
        name: str
        body: str
        more: tuple[str, ...] = ()

    text = "A lot with everything built on it includes its fence."
    made = [
        Made("a", "Every lot\nwith [U:everything built on it] is kept."),
        Made("b", "Nothing of it stands there."),
        Made("c", "x", ("y", "He says: with everything built on it includes.")),
        Made("d", "with everything built {n} on it includes nothing"),
    ]
    places = _places_shared(text, list(_texts(made, "made")))
    assert places == ["made 1.body", "made 3.more 2"]


def test_no_later_version_holds_a_wording_of_the_second_file() -> None:
    """protects=no version of the instructions after the second was led by a
    wording it is tuned on or measured with;
    fails_when=one holds six words in a row of a section, an owner's text or a
    planted line of `dev-2` or `test-2`, or such a text whole; or a module of
    wordings is not there or holds nothing;
    no_claim=a thought taken over in other words is not found.
    """
    wordings: list[tuple[str, str]] = []
    counts = {}
    for set_name, module_name in MODULES.items():
        module = importlib.import_module(module_name)
        for collection in COLLECTIONS:
            found = list(
                _texts(getattr(module, collection), f"{set_name}: {collection}")
            )
            counts[set_name, collection] = len(found)
            wordings += found
    empty = [name for name, count in counts.items() if not count]
    assert empty == []
    later = [name for name in ARCHITECTURAL_PROMPTS if name not in ("v1", "v2")]
    assert later
    led_by = [
        f"{version}: {place}"
        for version in later
        for place in _places_shared(
            fixed_text(ARCHITECTURAL_PROMPTS[version]), wordings
        )
    ]
    # Out of a failure's reach: nothing but places is left to print.
    del wordings
    assert led_by == []
