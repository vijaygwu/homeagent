"""Hands a PDF to a process of its own and takes what it says of it
(docs/specs/m5-2-a-pdf-that-holds-text.md, "How the file is read safely").

`child.py` opens the PDF, and nothing else in the product does. It is held
from here by its time, by how much it may say and by the exact shape of what
it says, and nothing it says is believed beyond that. The PDF is never
written to a disk: it stands in memory, and goes when the reading ends. It
stores nothing, and what it logs of a failure is a code, the seconds and the
size.

One PDF is received and read at a time, in all the workers of a server, and of
every container that mounts this same source, as those of a laptop do,
together, and in a time that is under what gunicorn gives a worker.
"""

import logging
import os
import select
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from fcntl import (
    F_ADD_SEALS,
    F_SEAL_GROW,
    F_SEAL_SEAL,
    F_SEAL_SHRINK,
    F_SEAL_WRITE,
    LOCK_EX,
    LOCK_NB,
    flock,
)
from fcntl import fcntl as control
from pathlib import Path
from typing import Protocol

from pdfreading import report
from pdfreading.report import Reading, Refused

CHILD = Path(__file__).with_name("child.py")

MOST_FILE_BYTES = 20_000_000
MOST_SECONDS = 20.0
# gunicorn ends a worker that is silent for 30 seconds, and the person then
# gets no answer at all. So long can a PDF take to arrive, and so long it and
# the reading together.
MOST_SECONDS_TO_ARRIVE = 20.0
MOST_SECONDS_IN_ALL = 25.0
# How long the bytes of a PDF that is not read are taken, so that the person
# gets the answer: a connection that is closed on them loses it.
_TO_LET_GO = 2.0
# The file whose lock says that a PDF is being read. Nothing is written to it.
LOCK = Path(__file__)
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


def read_pdf(
    source: Source, length: int, connection: socket.socket | None = None
) -> Reading | Refused:
    """What the PDF holds, or why it is refused. It reads at most `length`
    bytes of the source, which the caller has held to the limit. `connection`
    is what they come over, where it is known: gunicorn waits for the next of
    them without an end, and from here the wait is ended."""
    started = time.monotonic()
    size = 0
    with _alone() as is_alone:
        if not is_alone:
            with _hanging_up(connection, _TO_LET_GO):
                for _ in _parts(source, length, started + _TO_LET_GO):
                    pass
            found: Reading | Refused = Refused("pdf_reader_busy")
        else:
            with _in_memory() as pdf:
                late = started + MOST_SECONDS_TO_ARRIVE
                with _hanging_up(connection, MOST_SECONDS_TO_ARRIVE):
                    for part in _parts(source, length, late):
                        while part:
                            part = part[os.write(pdf, part) :]
                size = os.fstat(pdf).st_size
                if size < length and time.monotonic() >= late:
                    found = Refused("pdf_too_slow_to_arrive")
                elif _SIGN not in os.pread(pdf, _SIGN_WITHIN, 0):
                    found = Refused("not_a_pdf")
                else:
                    found = _read(pdf, started + MOST_SECONDS_IN_ALL)
    if isinstance(found, Refused):
        logger.warning(
            "a PDF was refused: %s, %.1f seconds, %d bytes",
            found.code,
            time.monotonic() - started,
            size,
        )
    return found


@contextmanager
def _alone() -> Iterator[bool]:
    """Whether no other PDF is being read. The kernel lets go of the lock when
    the file is closed, also where a worker is killed."""
    held = os.open(LOCK, os.O_RDONLY | os.O_CLOEXEC)
    try:
        try:
            flock(held, LOCK_EX | LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True
    finally:
        os.close(held)


@contextmanager
def _hanging_up(connection: socket.socket | None, after: float) -> Iterator[None]:
    """Takes nothing more from the other side once the seconds are over, unless
    all was done before. The answer can still be sent."""
    if connection is None:
        yield
        return

    def hang_up() -> None:
        # The other side can be gone already.
        with suppress(OSError):
            connection.shutdown(socket.SHUT_RD)

    timer = threading.Timer(after, hang_up)
    timer.daemon = True
    timer.start()
    try:
        yield
    finally:
        timer.cancel()


def _parts(source: Source, length: int, ends: float) -> Iterator[bytes]:
    left = length
    while left > 0 and time.monotonic() < ends:
        part = source.read(min(left, _PART))
        if not part:
            return
        left -= len(part)
        yield part


@contextmanager
def _in_memory() -> Iterator[int]:
    """A file that is on no disk."""
    pdf = os.memfd_create("pdf", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        yield pdf
    finally:
        os.close(pdf)


def _read(pdf: int, latest: float) -> Reading | Refused:
    # Nobody can change the file from here on.
    control(
        pdf,
        F_ADD_SEALS,
        F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL,
    )
    os.lseek(pdf, 0, os.SEEK_SET)
    ends = min(time.monotonic() + MOST_SECONDS, latest)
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
