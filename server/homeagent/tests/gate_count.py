"""The count of a side-by-side run of the server's tests
(docs/specs/g1-server-tests-side-by-side.md). `scripts/test_server.sh` ends
with it. It holds the tests that passed to the tests that were collected, so
that a run in which pytest ran nothing, or fewer tests than it collected,
cannot pass, whatever pytest's own exit was.

It is given four things: the output of `pytest --collect-only -q`; the
record of the tests run side by side and the record of those run one after
another, both written by `--junitxml`; and the exit of that second run, 0,
or 5 where no test is marked. A support module and no test module:
test_gate.py holds it.
"""

import re
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

# A line of the collection that names a test: a path, `::` and the test.
# Lines are counted and never words, since an id may hold a space.
_TEST_LINE = re.compile(r"\S+\.py::.+")
# pytest's own line at the end of a collection.
_OWN_LINE = re.compile(r"(\d+) tests? collected in .+")
# What a test case must not hold.
_NOT_PASSED = ("failure", "error", "skipped")
# The exits of the run one after another that the count takes: it ran its
# tests, or no test is marked and pytest had none to run.
_RAN = 0
_NO_TEST_IS_MARKED = 5

Case = tuple[str, str]


class Refused(Exception):
    """The run does not count. The message says why."""


def _collected(output: Path) -> int:
    """N: the lines that name a test, which must be as many as pytest's own
    line says."""
    try:
        lines = output.read_text().splitlines()
    except OSError as error:
        raise Refused(f"the collection's output cannot be read: {error}") from error
    named = sum(1 for line in lines if _TEST_LINE.fullmatch(line))
    own = [
        int(match.group(1))
        for line in lines
        if (match := _OWN_LINE.fullmatch(line)) is not None
    ]
    if len(own) != 1:
        raise Refused(
            "the collection's output holds pytest's own line, "
            f"`N tests collected`, {len(own)} times and not once"
        )
    if own[0] != named:
        raise Refused(
            f"the collection names {named} tests on its lines, "
            f"and pytest's own line says {own[0]}"
        )
    return named


def _passed(record: Path, how: str) -> list[Case]:
    """The test cases of a record, each by its class name and its name.
    None may hold a failure, an error or a skip."""
    try:
        root = ElementTree.parse(record).getroot()
    except (OSError, ElementTree.ParseError) as error:
        raise Refused(
            f"the record of the tests run {how} is missing or cannot be read: {error}"
        ) from error
    cases = []
    for case in root.iter("testcase"):
        name = (case.get("classname", ""), case.get("name", ""))
        for child in case:
            if child.tag in _NOT_PASSED:
                raise Refused(f"{name[0]}::{name[1]}, run {how}, holds a `{child.tag}`")
        cases.append(name)
    return cases


def count(
    collection: Path, side_by_side: Path, one_after_another: Path, serial_exit: int
) -> str:
    """The count's line, or `Refused`. After an exit of 5 the second record
    is not read, and the first alone must hold every test."""
    if serial_exit not in (_RAN, _NO_TEST_IS_MARKED):
        raise Refused(f"the run one after another exited {serial_exit}")
    collected = _collected(collection)
    first = _passed(side_by_side, "side by side")
    second = (
        _passed(one_after_another, "one after another") if serial_exit == _RAN else []
    )
    twice = sorted(case for case, times in Counter(first + second).items() if times > 1)
    if twice:
        raise Refused(
            f"{len(twice)} test cases are there twice in the two records, "
            f"the first of them {twice[0][0]}::{twice[0][1]}"
        )
    if len(first) + len(second) != collected:
        raise Refused(
            f"{collected} tests were collected, and {len(first)} passed side by "
            f"side and {len(second)} one after another"
        )
    return (
        f"server tests: {collected} collected, {len(first)} passed side by side, "
        f"{len(second)} passed one after another"
    )


def main(arguments: list[str]) -> int:
    """Prints the count's line and returns 0, or says why not and returns 1."""
    if len(arguments) != 4 or not arguments[3].isdecimal():
        print(
            "gate_count: the collection's output, the two records and the exit "
            "of the run one after another",
            file=sys.stderr,
        )
        return 2
    collection, side_by_side, one_after_another = (Path(a) for a in arguments[:3])
    try:
        line = count(collection, side_by_side, one_after_another, int(arguments[3]))
    except Refused as refused:
        print(f"server tests: REFUSED: {refused}", file=sys.stderr)
        return 1
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
