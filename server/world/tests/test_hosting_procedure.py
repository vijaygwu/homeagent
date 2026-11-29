"""The hosting procedure against the demo it tells of (C1-19 of
docs/specs/c1-agents-in-view-and-small-repairs.md): where
docs/hosting/railway.md quotes the last line of a load, it quotes the
number of steps the demo has.
"""

import re
from pathlib import Path

from world import demo

PROCEDURE = Path(__file__).resolve().parents[3] / "docs" / "hosting" / "railway.md"
# The line a load ends with, as `load_demo` prints it and the file quotes it.
QUOTED = re.compile(r"all (\d+) steps ran")
# What marks a line as a finding of one day, which is left as it was found.
FINDING = "Found on"


def test_the_hosting_procedure_quotes_the_demos_number_of_steps() -> None:
    """protects=a person who follows the hosting procedure is told the
    line a release's log really ends with: the file quotes the number of
    steps the demo has, wherever it says what a log shows;
    fails_when=a line of docs/hosting/railway.md that is no finding of a
    day quotes `all N steps ran` with another number than `DEMO_STEPS`
    holds, as it does when a piece adds a step and leaves the file behind,
    or fewer than two lines quote it;
    no_claim=the file is read as text; what it says of the host is not
    checked here, and a finding of a day keeps the number that was seen.
    """
    steps = len(demo.DEMO_STEPS)
    lines = PROCEDURE.read_text(encoding="utf-8").splitlines()
    assert len(lines) > 100
    quoting = []
    for number, line in enumerate(lines, start=1):
        if FINDING in line:
            continue
        for quoted in QUOTED.findall(line):
            assert int(quoted) == steps, f"line {number} quotes {quoted} steps"
            quoting.append(number)
    assert len(set(quoting)) >= 2, quoting
    # The first deploy's finding still says what was seen that day.
    findings = [line for line in lines if FINDING in line and QUOTED.search(line)]
    assert any("all 12 steps ran" in line for line in findings)
