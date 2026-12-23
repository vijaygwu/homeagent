"""What the tests of the reader share: a PDF read as the endpoint reads it, and
a child that does something else than its own file says, or that is watched."""

import io
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pdfreading import run
from pdfreading.report import Reading, Refused

CHILD = run.CHILD

# The child's own file, taken in under the name it has, with what a test
# changes of it written after these lines.
_TAKEN_IN = f"""
import importlib.util, os, sys, time
spec = importlib.util.spec_from_file_location("child", {str(CHILD)!r})
child = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(child)
"""
RUN_IT = """
code = child.FAILED
try:
    child.main()
    code = 0
finally:
    os._exit(code)
"""


def read(data: bytes) -> Reading | Refused:
    return run.read_pdf(io.BytesIO(data), len(data))


def was_read(data: bytes) -> Reading:
    found = read(data)
    assert isinstance(found, Reading), found
    return found


def words_of(reading: Reading) -> list[str]:
    return [
        word
        for page in reading.pages
        for line in page.lines
        for word in line.text.split()
    ]


def changed_child(
    folder: Path, monkeypatch: pytest.MonkeyPatch, change: str, then: str = RUN_IT
) -> None:
    """Has the reader start a child with a change in it."""
    path = folder / "changed_child.py"
    path.write_text(_TAKEN_IN + change + then)
    monkeypatch.setattr(run, "CHILD", path)


class Watched(subprocess.Popen[bytes]):
    """Every child that was started, so that a test can look for it after."""

    started: list["Watched"]

    def __init__(self, *given: Any, **named: Any) -> None:
        super().__init__(*given, **named)
        self.started.append(self)


def watch(monkeypatch: pytest.MonkeyPatch) -> list[Watched]:
    """The children that are started from here on."""
    Watched.started = []
    monkeypatch.setattr(subprocess, "Popen", Watched)
    return Watched.started


def is_running(pid: int) -> bool:
    """Whether a process is there and has not ended. One that ended and that
    nobody has asked after stands in the list as `Z`."""
    try:
        said = Path(f"/proc/{pid}/stat").read_text()
    except (FileNotFoundError, ProcessLookupError):
        return False
    return said.rsplit(")", 1)[1].split()[0] not in ("Z", "X")
