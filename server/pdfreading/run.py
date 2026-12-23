"""Hands a PDF to a process of its own and takes what it says of it
(docs/specs/m5-2-a-pdf-that-holds-text.md, "How the file is read safely").

`child.py` opens the PDF, and nothing else in the product does. It is held
from here by its time, by how much it may say and by the exact shape of what
it says, and nothing it says is believed beyond that. The PDF is never
written to a disk: it stands in memory, and goes when the reading ends. It
stores nothing, and what it logs of a failure is a code, the seconds and the
size.
"""

import logging
import os
import select
import signal
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from fcntl import F_ADD_SEALS, F_SEAL_GROW, F_SEAL_SEAL, F_SEAL_SHRINK, F_SEAL_WRITE
from fcntl import fcntl as control
from pathlib import Path
from typing import Protocol

from pdfreading import report
from pdfreading.report import Reading, Refused

CHILD = Path(__file__).with_name("child.py")

MOST_FILE_BYTES = 20_000_000
MOST_SECONDS = 20.0
MOST_ANSWER_BYTES = 2_000_000
# A PDF says that it is one somewhere in so many of its first bytes.
_SIGN, _SIGN_WITHIN = b"%PDF-", 1024
_PART = 1 << 16
# How long a child that has said all is waited for.
_TO_END = 1.0

# How the child ends without an answer; `child.py` holds the same two.
NOT_LOCKED = 3
FAILED = 4

logger = logging.getLogger("pdfreading")


class Source(Protocol):
    """What gives the bytes of a PDF: a request, read as it arrives."""

    def read(self, size: int, /) -> bytes: ...


def read_pdf(source: Source, length: int) -> Reading | Refused:
    """What the PDF holds, or why it is refused. It reads at most `length`
    bytes of the source, which the caller has held to the limit."""
    started = time.monotonic()
    with _in_memory(source, length) as pdf:
        size = os.fstat(pdf).st_size
        if _SIGN not in os.pread(pdf, _SIGN_WITHIN, 0):
            found: Reading | Refused = Refused("not_a_pdf")
        else:
            found = _read(pdf)
    if isinstance(found, Refused):
        logger.warning(
            "a PDF was refused: %s, %.1f seconds, %d bytes",
            found.code,
            time.monotonic() - started,
            size,
        )
    return found


@contextmanager
def _in_memory(source: Source, length: int) -> Iterator[int]:
    """The PDF as a file that is on no disk, which nobody can change once it
    is whole."""
    pdf = os.memfd_create("pdf", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        left = length
        while left > 0 and (part := source.read(min(left, _PART))):
            left -= len(part)
            while part:
                part = part[os.write(pdf, part) :]
        control(
            pdf,
            F_ADD_SEALS,
            F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL,
        )
        os.lseek(pdf, 0, os.SEEK_SET)
        yield pdf
    finally:
        os.close(pdf)


def _read(pdf: int) -> Reading | Refused:
    ends = time.monotonic() + MOST_SECONDS
    # A session of its own, so that all of it can be ended at once; and no
    # variable, no folder and no open file of the product's.
    child = subprocess.Popen(
        [sys.executable, "-I", str(CHILD)],
        stdin=pdf,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd="/",
        env={},
        close_fds=True,
        start_new_session=True,
    )
    try:
        said = _listen(child, ends)
        if isinstance(said, Refused):
            return said
        try:
            code = child.wait(max(0.0, min(_TO_END, ends - time.monotonic())))
        except subprocess.TimeoutExpired:
            return Refused("pdf_reader_failed")
    finally:
        _end(child)
    if code == NOT_LOCKED:
        return Refused("pdf_reader_unavailable")
    if code == -signal.SIGXCPU:
        return Refused("pdf_too_slow")
    if code != 0:
        return Refused("pdf_reader_failed")
    return report.answer(said)


def _listen(child: subprocess.Popen[bytes], ends: float) -> bytes | Refused:
    """All the child says until it closes its answer, counted as it comes.
    Past a limit what came is dropped: a part is never taken for the whole."""
    assert child.stdout is not None
    answer = child.stdout.fileno()
    poll = select.poll()
    poll.register(answer, select.POLLIN)
    said = bytearray()
    while True:
        left = ends - time.monotonic()
        if left <= 0 or not poll.poll(left * 1000):
            return Refused("pdf_too_slow")
        part = os.read(answer, _PART)
        if not part:
            return bytes(said)
        said += part
        if len(said) > MOST_ANSWER_BYTES:
            return Refused("pdf_reader_failed")


def _end(child: subprocess.Popen[bytes]) -> None:
    """Ends whatever is left of the child's session, and waits for it."""
    if child.poll() is None:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    child.wait()
    if child.stdout is not None:
        child.stdout.close()
