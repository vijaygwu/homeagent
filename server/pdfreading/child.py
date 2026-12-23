"""Reads one PDF, in a process of its own that has locked itself in
(docs/specs/m5-2-a-pdf-that-holds-text.md, "How the file is read safely").

`run.py` starts it as `python -I child.py`, with no environment, `/` as its
folder and three open files: the PDF at 0, in memory; its answer at 1, a
pipe; its errors at 2, which go nowhere. It limits itself, imports all it
will need, gives up every system call but a few, and only then reads the
first byte of the PDF. It writes one JSON answer and ends.

A PDF is a stranger's file, and a fault in what reads it is expected. So
nothing here is trusted by `run.py`, and this file imports the standard
library and `pypdf` alone: it reaches no setting, no database and no other
file of the product.
"""

import ctypes
import encodings
import importlib
import io
import json
import logging
import math
import os
import pkgutil
import platform
import re
import resource
import select
import signal
import struct
import sys
import zlib
from bisect import bisect_left, insort
from collections import deque
from collections.abc import Callable
from typing import Any, NamedTuple

# What was imported before the lock is all there is: nothing is written to a
# disk, compiled modules among it.
sys.dont_write_bytecode = True

MOST_PAGES = 300
# The child stops keeping text here and goes on counting. The limit a person
# is told is the parent's, which leaves the repeated lines out.
MOST_KEPT_BYTES = 1_500_000

MEMORY_BYTES = 512 * 1024 * 1024
PROCESSOR_SECONDS = 15

# How the child ends where it gives no answer. `run.py` holds the same two.
NOT_LOCKED = 3
FAILED = 4

PDF, ANSWER = 0, 1


# --- The limits ----------------------------------------------------------------------

_PR_SET_PDEATHSIG = 1
_PR_SET_SECCOMP = 22
_PR_SET_NO_NEW_PRIVS = 38
_SECCOMP_MODE_FILTER = 2


def _prctl(option: int, *given: Any) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    padded = [*given, *[ctypes.c_ulong(0)] * (4 - len(given))]
    if libc.prctl(ctypes.c_int(option), *padded) != 0:
        raise OSError(ctypes.get_errno(), "prctl")


def limit() -> None:
    """Sets the child's own limits, which it cannot raise once it is locked
    in, and has it killed when its parent dies."""
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    # At the first the kernel sends SIGXCPU, by which the parent knows it.
    resource.setrlimit(resource.RLIMIT_CPU, (PROCESSOR_SECONDS, PROCESSOR_SECONDS + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    _prctl(_PR_SET_PDEATHSIG, ctypes.c_ulong(signal.SIGKILL))
    # A parent that died before that line sends nothing. Its end of the pipe
    # is closed then.
    poll = select.poll()
    poll.register(ANSWER, 0)
    if poll.poll(0):
        os._exit(FAILED)


# --- The lock ------------------------------------------------------------------------

# For each kind of processor: the kernel's own number for it, and the numbers
# of the calls that are left. Memory is asked for and given back, the PDF is
# read, the answer is written, and the process ends. None of them opens or
# names a file, a process or an address.
_CALLS = {
    "x86_64": (
        0xC000003E,
        {
            "read": 0,
            "write": 1,
            "munmap": 11,
            "brk": 12,
            "rt_sigreturn": 15,
            "mremap": 25,
            "madvise": 28,
            "exit": 60,
            "futex": 202,
            "clock_gettime": 228,
            "exit_group": 231,
        },
        {"mmap": 9, "mprotect": 10},
    ),
    "aarch64": (
        0xC00000B7,
        {
            "read": 63,
            "write": 64,
            "munmap": 215,
            "brk": 214,
            "rt_sigreturn": 139,
            "mremap": 216,
            "madvise": 233,
            "exit": 93,
            "futex": 98,
            "clock_gettime": 113,
            "exit_group": 94,
        },
        {"mmap": 222, "mprotect": 226},
    ),
}
# A call of the x32 kind has this bit in its number, and the same kind of
# processor as x86-64.
_X32 = 0x40000000

_LOAD, _EQUAL, _AT_LEAST, _ANY_BIT, _RETURN = 0x20, 0x15, 0x35, 0x45, 0x06
_KILL, _ALLOW = 0x80000000, 0x7FFF0000
_REFUSE = 0x00050000 | 1  # The call fails with EPERM.
_PROT_EXEC = 4
# Where the kernel puts, for the filter, the number of the call, the kind of
# processor and the low half of the call's third argument.
_NUMBER, _KIND, _THIRD = 0, 4, 32

Instruction = tuple[int, int, int, int]


def filter_for(machine: str) -> list[Instruction]:
    """The filter as the kernel's own instructions: a code, how many to skip
    where it holds and where it does not, and a value. A call that is not
    named fails, and so does memory that could be run as a program."""
    kind, calls, memory = _CALLS[machine]
    program: list[Instruction] = [
        (_LOAD, 0, 0, _KIND),
        (_EQUAL, 1, 0, kind),
        (_RETURN, 0, 0, _KILL),
        (_LOAD, 0, 0, _NUMBER),
        (_AT_LEAST, 0, 1, _X32),
        (_RETURN, 0, 0, _REFUSE),
    ]
    for number in calls.values():
        program += [(_EQUAL, 0, 1, number), (_RETURN, 0, 0, _ALLOW)]
    for number in memory.values():
        program += [
            (_EQUAL, 0, 4, number),
            (_LOAD, 0, 0, _THIRD),
            (_ANY_BIT, 1, 0, _PROT_EXEC),
            (_RETURN, 0, 0, _ALLOW),
            (_RETURN, 0, 0, _REFUSE),
        ]
    return [*program, (_RETURN, 0, 0, _REFUSE)]


class _Program(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ushort), ("first", ctypes.c_void_p)]


def lock() -> None:
    """Gives up every system call but those above, for good. Raises where the
    kernel does not take the filter, or takes it and it does not hold."""
    code = b"".join(struct.pack("HBBI", *one) for one in filter_for(platform.machine()))
    held = ctypes.create_string_buffer(code, len(code))
    program = _Program(len(code) // 8, ctypes.addressof(held))
    _prctl(_PR_SET_NO_NEW_PRIVS, ctypes.c_ulong(1))
    _prctl(_PR_SET_SECCOMP, ctypes.c_ulong(_SECCOMP_MODE_FILTER), ctypes.byref(program))
    try:
        os.open("/", os.O_RDONLY)
    except PermissionError:
        return
    raise OSError("the filter was taken and does not hold")


# --- What is imported before the lock ------------------------------------------------


def import_all() -> None:
    """Everything the reading can ask for. A module that is asked for later
    cannot be opened: the encodings of `pypdf`'s tables among them."""
    import pypdf

    for package in (encodings, pypdf):
        for module in pkgutil.walk_packages(
            package.__path__, f"{package.__name__}.", onerror=lambda _: None
        ):
            try:
                importlib.import_module(module.name)
            except ImportError:
                # The encodings of another system, and the parts of `pypdf`
                # that need a package the product does not have: pictures.
                continue


# --- What a page holds beside its text -----------------------------------------------

_SHOWS_TEXT = frozenset({b"Tj", b"TJ", b"'", b'"'})
_MOVES = frozenset({b"BT", b"Td", b"TD", b"Tm", b"T*", b"cm"})
# Stands in a page's text before a small raised number that follows another.
# `report.py` holds the same one. No letter has this number.
RAISED = "\ufdd0"
_ENDS_IN_A_NUMBER = re.compile(r"\d[.,]?$")
# Text that is drawn with neither its inside nor its line.
_INVISIBLE = frozenset({3, 7})
# Two lines of text are further apart than the first, by the size of their
# letters, and a small raised number is nearer. What is put into a line can
# stand a little beside it.
_SAME_LINE = 0.8
_NEAR_A_LINE = 0.5
# So many runs of a line are looked at for one that is drawn back on it.
_MOST_LOOKED_AT = 200
_MOST_NOTES = 10_000
_DEEPEST = 10

# Columns: on so many lines, a run of text begins so far from the line's
# first, and so many times the letters' own size after the run before it ends.
_LINES_OF_COLUMNS = 5
_FAR_APART = 90.0
_GAP = 2.0

# What `pypdf` says, and goes on, where it left out a part of a page or read
# it by a guess. Such a page is given as one that failed.
_LOST = (
    "Advanced encoding",
    "Error ",
    "Exceeded ",
    "Expected StreamObject",
    "Font resources are not",
    "Impossible to decode",
    "Page contents are not",
    "Page resources are not",
)


class Heard(logging.Handler):
    """What `pypdf` logs, which is kept nowhere: whether it spoke at all, and
    whether it said that something was lost. And whether a packed stream ended
    before its end, of which `pypdf` says nothing."""

    def __init__(self) -> None:
        super().__init__()
        self.spoke = False
        self.lost = False
        # The streams that were found to be cut, or that were spoken of: each
        # is unpacked once, and can be drawn on many pages.
        self._cut: dict[int, Any] = {}
        self._faulty: dict[int, Any] = {}

    def emit(self, record: logging.LogRecord) -> None:
        self.spoke = True
        self.lost = self.lost or str(record.msg).startswith(_LOST)

    def start_again(self) -> None:
        self.spoke = self.lost = False

    def listen_to_streams(self) -> None:
        """Has `pypdf` tell of a stream that was cut."""
        from pypdf import filters
        from pypdf.generic import EncodedStreamObject

        filters._decompress_with_limit = self._unpack
        whole = EncodedStreamObject.get_data

        def get_data(stream: Any) -> bytes:
            spoke, lost = self.spoke, self.lost
            self.start_again()
            try:
                data = whole(stream)
            finally:
                if self.lost:
                    self._cut[id(stream)] = stream
                # An end that is missing is not seen where a stream is packed
                # by LZW, so each of these is told of.
                if self.spoke or "/LZW" in str(stream.get("/Filter")):
                    self._faulty[id(stream)] = stream
                self.spoke = spoke or id(stream) in self._faulty
                self.lost = lost or id(stream) in self._cut
            return data

        setattr(EncodedStreamObject, "get_data", get_data)  # noqa: B010

    def _unpack(self, data: bytes) -> bytes:
        """What `pypdf` has under this name, but that it says where the stream
        did not reach its end."""
        from pypdf import get_configuration
        from pypdf.errors import LimitReachedError

        unpacker = zlib.decompressobj()
        most = get_configuration().zlib_maximum_output_length
        try:
            unpacked = unpacker.decompress(data, max_length=most)
        except zlib.error:
            self.lost = True
            raise
        if unpacker.unconsumed_tail:
            raise LimitReachedError("Limit reached while decompressing.")
        self.lost = self.lost or not unpacker.eof
        return unpacked


def _times(one: list[float], other: list[float]) -> list[float]:
    a, b, c, d, e, f = one
    g, h, i, j, k, m = other
    return [
        a * g + b * i,
        a * h + b * j,
        c * g + d * i,
        c * h + d * j,
        e * g + f * i + k,
        e * h + f * j + m,
    ]


class Known:
    """What was made of a font, a pattern or a drawing, which many pages
    share. Each is held with what it was made of, so that its place in memory
    names nothing else."""

    def __init__(self) -> None:
        self._made: dict[tuple[str, int], tuple[Any, Any]] = {}

    def of(self, make: Callable[[Any], Any], one: Any) -> Any:
        key = (make.__name__, id(one))
        if key not in self._made:
            self._made[key] = one, make(one)
        return self._made[key][1]


class Drawn(NamedTuple):
    """How text is drawn, which `q` keeps and `Q` brings back: its way, the
    font with its size, what is added after each letter and each space, and how
    far it is raised."""

    way: int = 0
    font: str = ""
    size: float = 0.0
    letter: float = 0.0
    space: float = 0.0
    rise: float = 0.0


class Seen:
    """What a page's drawing shows that its text does not say: text drawn
    invisibly, the pictures drawn, where on its line each run begins, text that
    `pypdf` passes by, and a small raised number beside another."""

    def __init__(self, resources: Any, known: Known) -> None:
        self.hidden = False
        self.lost = False
        # Whether something on the page may not be in its text.
        self.faults = False
        self.pictures = 0
        self.dots = 0
        self._known = known
        # The names of the page, and of each form that is being drawn.
        self._names: list[Any] = [_plain(resources)]
        self._outer: list[tuple[Drawn, list[Drawn]]] = []
        self._state = Drawn()
        self._kept: list[Drawn] = []
        self._runs: list[tuple[float, float, float, float]] = []
        # The letters of each font that were looked at, and those that its
        # table calls white space.
        self._looked: set[tuple[int, str]] = set()
        self._blank: dict[tuple[int, str], str] = {}
        # The last run: its last signs, where it ends, how high it stands and
        # its size; and whether the pen was moved since.
        self._last: tuple[str, float, float, float] | None = None
        self._moved = True
        # Whether text was drawn on a line after others were, or before what
        # stands on its line: it is not where a person reads it.
        self.late = False
        # The way text runs, the line it is on and the size of its first run;
        # the last stretches of that line that were drawn from left to right, each
        # by where it begins and ends and whether it is a line of underscores and
        # nothing else; its last runs, by where each begins and
        # its words; how far the line reaches; and the lines of that way that
        # were left. Some programs draw each letter by itself.
        self._on: tuple[tuple[float, float], float, float] | None = None
        self._stretches: deque[tuple[float, float, bool]] = deque(
            maxlen=_MOST_LOOKED_AT
        )
        self._drawn: deque[tuple[float, str]] = deque(maxlen=_MOST_LOOKED_AT)
        self._reach = 0.0
        self._left: dict[tuple[float, float], list[float]] = {}

    def _named(self, kind: str, name: Any) -> Any:
        """What a name stands for in what is being drawn now."""
        names = self._names[-1]
        if not isinstance(names, dict):
            return None
        found = _plain(names.get(kind))
        return _plain(found.get(name)) if isinstance(found, dict) else None

    def before(self, operator: Any, operands: Any, cm: Any, tm: Any) -> None:
        """Called by `pypdf` before each step of the drawing. A step that
        makes no sense is told of: the text is `pypdf`'s to read."""
        try:
            self._before(operator, operands, cm, tm)
        except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError):
            self.faults = True
        if operator == b"Do":
            self._begin_form(operands)

    def after(self, operator: Any, _operands: Any, _cm: Any, _tm: Any) -> None:
        """Called by `pypdf` after each step: a form is drawn whole by then."""
        if operator == b"Do":
            self._names.pop()
            self._state, self._kept = self._outer.pop()
            self._last, self._moved = None, True

    def _begin_form(self, operands: Any) -> None:
        form = self._named("/XObject", operands[0]) if operands else None
        self._names.append(
            _plain(form.get("/Resources")) if isinstance(form, dict) else None
        )
        self._outer.append((self._state, self._kept))
        self._kept = []
        self._last, self._moved = None, True

    def _before(self, operator: bytes, operands: Any, cm: Any, tm: Any) -> None:
        state = self._state
        if operator in _SHOWS_TEXT:
            self._shows(operator, operands, _times(tm, cm))
        elif operator in _MOVES:
            self._moved = True
        elif operator == b"q":
            self._kept.append(state)
        elif operator == b"Q":
            # One too many changes nothing.
            self._state = self._kept.pop() if self._kept else state
            self._moved = True
        elif operator == b"Tr":
            self._state = state._replace(way=int(operands[0]))
        elif operator == b"Tf":
            self._state = state._replace(font=operands[0], size=float(operands[1]))
        elif operator == b"Tc":
            self._state = state._replace(letter=float(operands[0]))
        elif operator == b"Tw":
            self._state = state._replace(space=float(operands[0]))
        elif operator == b"Ts":
            self._state = state._replace(rise=float(operands[0]))
        elif operator == b"Do":
            self._draws(self._named("/XObject", operands[0]))
        elif operator == b"INLINE IMAGE":
            self.pictures += 1
            given = operands["settings"]
            self.dots += _dots(
                given.get("/W", given.get("/Width")),
                given.get("/H", given.get("/Height")),
            )
        elif operator in (b"scn", b"SCN") and operands:
            if isinstance(operands[-1], str):
                self._passes_by(self._named("/Pattern", operands[-1]))
        elif operator == b"gs":
            given = self._named("/ExtGState", operands[0])
            mask = _plain(given.get("/SMask")) if isinstance(given, dict) else None
            if isinstance(mask, dict):
                self._passes_by(_plain(mask.get("/G")))
            if isinstance(given, dict) and "/Font" in given:
                # `pypdf` goes on with the font it had.
                self.faults = True

    def _draws(self, one: Any) -> None:
        if not isinstance(one, dict):
            return
        if one.get("/Subtype") == "/Image":
            self.pictures += 1
            self.dots += _dots(one.get("/Width"), one.get("/Height"))
        elif not _plain(one.get("/Resources")):
            # It draws with the names of the page. `pypdf` passes it by.
            self.lost = self.lost or self._known.of(_can_draw_text, one)

    def _passes_by(self, one: Any) -> None:
        """A pattern or a mask, whose text `pypdf` does not read."""
        if hasattr(one, "get_data") and self._known.of(_holds_text, one):
            self.faults = True

    def _shows(self, operator: bytes, operands: Any, matrix: list[float]) -> None:
        shown = operands[-1]
        if len(operands) != (3 if operator == b'"' else 1):
            self.faults = True
        parts = shown if isinstance(shown, list) else [shown]
        if any(isinstance(one, (list, dict)) for one in parts):
            self.faults = True
        texts = [one for one in parts if isinstance(one, (bytes, str)) and one]
        if not texts:
            return
        way, name, size, letter, space, rise = self._state
        if way in _INVISIBLE:
            self.hidden = True
        resource = self._named("/Font", name)
        if resource is None:
            # Each of its letters is written as one that was not read.
            self._last = None
            return
        font = self._known.of(_font_of, resource)
        if self._known.of(_draws_with_text, resource):
            self.faults = True
        codes = [
            font.decode(one) if isinstance(one, bytes) else str(one) for one in texts
        ]
        for code in set("".join(codes)):
            self._look_at(resource, font, code)
        width = sum(
            float(
                font.get_advance(
                    one, font_size=size, character_spacing=letter, word_spacing=space
                )
            )
            / 1000
            for one in codes
        )
        width -= sum(
            float(one) * size / 1000
            for one in parts
            if not isinstance(one, (bytes, str))
        )
        a, b, _, _, e, f = matrix
        # Text can run up or down the page. Its own direction is what counts.
        along, across, scale = (e, f, a) if abs(a) >= abs(b) else (f, e, b)
        start = along if scale >= 0 else -along
        self._runs.append(
            (across, start, start + width * abs(scale), size * abs(scale))
        )
        text = "".join(
            one for part in codes for one in font.get_unicode_characters(part)
        )
        if text.strip():
            self._stands_in_turn(text, matrix, size, width)
        self._stands_beside(
            text,
            (start, width * abs(scale)),
            across + rise * abs(scale),
            size * abs(scale),
            operator,
            operands,
        )

    def _stands_in_turn(
        self, text: str, matrix: list[float], size: float, width: float
    ) -> None:
        """Looks whether a run comes after the one before it as a person reads:
        `pypdf` gives text as it is drawn. A number that is put into a line once
        the page is drawn stands below everything else in the text."""
        a, b, _, _, e, f = matrix
        scale = math.hypot(a, b)
        if scale == 0:
            return
        way = round(a / scale, 2), round(b / scale, 2)
        along, line = (a * e + b * f) / scale, (a * f - b * e) / scale
        size = max(abs(size) * scale, 1.0)
        wide = width * scale
        if self._on is not None and self._on[0] == way:
            _, other, other_size = self._on
            if abs(line - other) <= max(size, other_size) * _SAME_LINE:
                self._stands_on_the_line(text, along, wide, size)
                return
        if self._on is not None:
            insort(self._left.setdefault(self._on[0], []), self._on[1])
        left = self._left.get(way, [])
        near = bisect_left(left, line - size * _NEAR_A_LINE)
        if near < len(left) and left[near] <= line + size * _NEAR_A_LINE:
            self.late = True
        self._on = way, line, size
        self._stretches.clear()
        self._stretches.append((along, along + wide, _is_a_rule(text)))
        self._drawn.clear()
        self._drawn.append((along, text))
        self._reach = along + wide

    def _stands_on_the_line(
        self, text: str, begins: float, wide: float, size: float
    ) -> None:
        """Looks where a run stands among those that its line has already. One
        that goes on from them is in its turn, and so are the halves of a header
        that are drawn from the right, far apart: each is whole. One that is
        drawn in or over what stands there, or in a blank of it, is not, and nor
        is one that ends where another begins."""
        began, reached, is_rule = self._stretches[-1]
        if not self._moved:
            # `pypdf` gives where the pen was moved to last.
            begins = reached
        ends = begins + wide
        goes_on = abs(begins - reached) < size
        is_back = begins < self._reach - size
        if is_back and any(
            words == text and abs(at - begins) < size / 2 for at, words in self._drawn
        ):
            # Text is made bold by drawing it again in its place.
            return
        if is_back:
            others = list(self._stretches)[:-1]
            here = began if goes_on else begins
            if not goes_on and any(
                abs(begins - end) < 2 * size for _, end, _ in others
            ):
                # Right behind what was drawn before the last, and before more.
                self.late = self.late or any(
                    start > begins + size for start, _, _ in self._stretches
                )
            last = max(start for start, _, _ in self._stretches)
            for start, end, is_line in others if goes_on else self._stretches:
                # Over a line of underscores with nothing behind it words are in
                # their turn: they are underlined, or fill the end of a form's.
                is_over = not (is_line and last < end - size) and (
                    start + size < begins < end - size
                    # A blank that a line begins with.
                    or (abs(begins - start) <= size and ends < end - size)
                )
                self.late = (
                    self.late
                    or is_over
                    or (start - 2 * size < ends and here < start - size)
                )
        if goes_on:
            self._stretches[-1] = (
                began,
                max(reached, ends),
                is_rule and _is_a_rule(text),
            )
        else:
            self._stretches.append((begins, ends, _is_a_rule(text)))
        self._drawn.append((begins, text))
        self._reach = max(self._reach, ends)

    def _stands_beside(
        self,
        text: str,
        place: tuple[float, float],
        height: float,
        size: float,
        operator: bytes,
        operands: Any,
    ) -> None:
        """Puts a sign before a number that would be read as one with the
        number before it, and is drawn higher, lower or in another size: the
        note's number of "within 10\\u00b9 days", the half of "7 1/2". The sign
        is a space to a person, and the place is named."""
        start, width = place
        if self._last is not None and not self._moved:
            # `pypdf` gives where the pen was moved to last, and not where it
            # stands after the text since.
            start = self._last[1]
        if (
            self._last is not None
            and _ENDS_IN_A_NUMBER.search(self._last[0])
            and text[:1].isdecimal()
            and operator in (b"Tj", b"TJ")
        ):
            _, end, other_height, other_size = self._last
            most = max(size, other_size)
            is_other = (
                abs(height - other_height) > most * 0.1
                or min(size, other_size) < most * 0.9
            )
            is_near = (
                -2 * most < start - end < most * 0.6
                and abs(height - other_height) < most
            )
            if is_other and is_near:
                if operator == b"TJ":
                    operands[0].insert(0, RAISED)
                else:
                    operands[0] = RAISED + text
        before = "" if self._last is None or self._moved else self._last[0]
        self._last = (before + text)[-2:], start + width, height, size
        self._moved = False

    def _look_at(self, resource: Any, font: Any, code: str) -> None:
        """Whether a letter's drawing may be another than what the font's
        tables say of it: nothing, a space, or no letter at all."""
        key = (id(resource), code)
        if key in self._looked:
            return
        self._looked.add(key)
        written = font.character_map.get(code)
        encoding = font.encoding
        own = encoding.get(ord(code)) if isinstance(encoding, dict) else None
        if written is None:
            if isinstance(encoding, dict):
                # A letter by a name that says nothing, as "/g50".
                is_known = own is not None and not (len(own) > 1 and own[0] == "/")
                told = self._known.of(_letters_told, resource)
                self.faults = (
                    self.faults
                    or not (is_known or code.isspace())
                    or (told is not None and ord(code) not in told)
                    or self._known.of(_names_of, resource).get(ord(code)) == "/.notdef"
                )
            elif str(_plain(resource.get("/Encoding"))).startswith("/Identity"):
                self.faults = True
        elif not written.strip():
            if written == "":
                self.faults = True
            elif own is not None and resource.get("/Encoding") is not None:
                self.faults = self.faults or bool(own.strip())
            # A font has one space, and one that does not break.
            elif self._blank.setdefault((id(resource), written), code) != code:
                self.faults = True

    def has_columns(self) -> bool:
        """Whether text begins at two places far apart on enough lines. A
        table looks the same, and code cannot tell the two apart."""
        found = 0
        runs = sorted(self._runs)
        at = 0
        while at < len(runs):
            line = [runs[at]]
            while (
                at + 1 < len(runs)
                and runs[at + 1][0] - line[0][0] <= max(line[0][3], 1.0) * 0.3
            ):
                at += 1
                line.append(runs[at])
            at += 1
            line.sort(key=lambda run: run[1])
            ends = line[0][2]
            for _, start, end, size in line[1:]:
                if start - line[0][1] >= _FAR_APART and start - ends >= _GAP * max(
                    size, 1.0
                ):
                    found += 1
                    break
                ends = max(ends, end)
        return found >= _LINES_OF_COLUMNS


def _is_a_rule(text: str) -> bool:
    return not text.strip("_ ")


def _plain(given: Any) -> Any:
    """An object of the PDF itself, where its place in the file is given."""
    return given.get_object() if hasattr(given, "get_object") else given


def _font_of(resource: Any) -> Any:
    from pypdf.generic._font import Font

    return Font.from_font_resource(resource)


_OF_ITS_OWN = re.compile(r"/?[A-Z]{6}\+")


def _letters_told(resource: Any) -> frozenset[int] | None:
    """The codes whose letters a font names outside its table to Unicode, where
    any other is only guessed at: `pypdf` takes the standard letters, and a font
    that the file brings with it can have its own. None where no code is
    guessed at."""
    encoding = _plain(resource.get("/Encoding"))
    described = _plain(resource.get("/FontDescriptor"))
    is_brought = (
        "/CharProcs" in resource
        or _OF_ITS_OWN.match(str(_plain(resource.get("/BaseFont"))))
        or (
            isinstance(described, dict)
            and any(
                one in described for one in ("/FontFile", "/FontFile2", "/FontFile3")
            )
        )
    )
    if isinstance(encoding, str) or (
        isinstance(encoding, dict) and "/BaseEncoding" in encoding
    ):
        return None
    if not isinstance(encoding, dict):
        return frozenset() if is_brought or "/ToUnicode" in resource else None
    if not is_brought:
        return None
    return frozenset(_names_of(resource))


def _names_of(resource: Any) -> dict[int, str]:
    """The names that a font gives to its codes one by one."""
    encoding = _plain(resource.get("/Encoding"))
    given = _plain(encoding.get("/Differences")) if isinstance(encoding, dict) else None
    names: dict[int, str] = {}
    code = 0
    for one in map(_plain, given if isinstance(given, list) else []):
        if isinstance(one, int):
            code = one
        else:
            names[code] = str(one)
            code += 1
    return names


def _draws_with_text(resource: Any) -> bool:
    """Whether the letters of a font are drawings that draw text."""
    drawings = _plain(resource.get("/CharProcs"))
    return isinstance(drawings, dict) and any(
        _shows_text(_plain(one)) or (_draws_a_form(resource) and _can_draw_text(one))
        for one in drawings.values()
    )


def _holds_text(one: Any) -> bool:
    """Whether a pattern or a mask holds text. Most are a picture."""
    return _shows_text(one) or (
        _can_draw_text(one) and (not one.get("/Resources") or _draws_a_form(one))
    )


def _draws_a_form(one: Any) -> bool:
    resources = _plain(one.get("/Resources"))
    drawn = _plain(resources.get("/XObject")) if isinstance(resources, dict) else None
    return isinstance(drawn, dict) and any(
        _plain(each.get("/Subtype")) != "/Image"
        for each in map(_plain, drawn.values())
        if isinstance(each, dict)
    )


_TEXT = re.compile(rb"T[jJ]|Do|['\"]")
# In a drawing with the dots of a picture in it, a sign alone says nothing.
_TEXT_IS_SHOWN = re.compile(rb"[)>\]]\s*(?:T[jJ]|['\"])(?:\s|$)")


def _shows_text(drawing: Any) -> bool:
    return _can_draw_text(drawing, _TEXT_IS_SHOWN)


def _can_draw_text(form: Any, text: re.Pattern[bytes] = _TEXT) -> bool:
    """Whether a drawing that `pypdf` passes by, and says nothing of, may hold
    text."""
    try:
        drawing = _plain(form).get_data()
    except Exception as exc:
        if _ran_out(exc):
            raise MemoryError from exc
        return True
    return text.search(drawing) is not None


def _dots(width: Any, height: Any) -> int:
    sides = _plain(width), _plain(height)
    if not all(isinstance(one, int) and 0 < one < 1_000_000 for one in sides):
        return 0
    return int(sides[0]) * int(sides[1])


def _is_filled_in(note: Any) -> bool:
    """Whether a field of a form holds a value, its own or one it takes from
    the field it is a part of."""
    one = note
    for _ in range(_DEEPEST):
        if not isinstance(one, dict):
            return False
        value = _plain(one.get("/V"))
        if value is not None:
            return str(value).strip() not in ("", "/Off", "NullObject")
        one = _plain(one.get("/Parent"))
    return False


def _is_drawn_with_text(note: Any) -> bool:
    """Whether what a note or a field is drawn as may hold text: one drawing,
    or one for each of its states."""
    drawn = _plain(note.get("/AP"))
    normal = _plain(drawn.get("/N")) if isinstance(drawn, dict) else None
    if not isinstance(normal, dict):
        return False
    each = [normal] if hasattr(normal, "get_data") else map(_plain, normal.values())
    return any(hasattr(one, "get_data") and _can_draw_text(one) for one in each)


def _says_something(note: Any, kind: Any) -> bool:
    """Whether a note holds words, or may. A link has neither, and an empty
    field is drawn with none."""
    if any(str(_plain(note.get(one)) or "").strip() for one in ("/Contents", "/RC")):
        return True
    if kind in ("/Link", "/Widget"):
        return _is_drawn_with_text(note) or (kind == "/Widget" and _is_filled_in(note))
    return (
        kind in ("/FreeText", "/Text", "/Stamp") or _plain(note.get("/AP")) is not None
    )


def _notes(page: Any) -> tuple[bool, bool]:
    """Whether a page has a note of any kind, a stamp or a filled-in field,
    none of which is in its text, and whether a file is attached to it."""
    notes = _plain(page.get("/Annots"))
    parts = attached = False
    if isinstance(notes, list):
        parts = len(notes) > _MOST_NOTES
        for given in notes[:_MOST_NOTES]:
            note = _plain(given)
            if not isinstance(note, dict):
                continue
            kind = _plain(note.get("/Subtype"))
            is_file = kind == "/FileAttachment"
            parts = parts or (not is_file and _says_something(note, kind))
            attached = attached or is_file
    return parts, attached


def _says_how_many(reader: Any) -> Any:
    pages = _plain(_plain(reader.root_object).get("/Pages"))
    return _plain(pages.get("/Count")) if isinstance(pages, dict) else None


def _has_attachments(reader: Any) -> bool:
    root = _plain(reader.root_object)
    names = _plain(root.get("/Names"))
    inside = _plain(names.get("/EmbeddedFiles")) if isinstance(names, dict) else None
    return bool(inside) or bool(_plain(root.get("/AF")))


# --- The reading ---------------------------------------------------------------------


def _ran_out(exc: BaseException | None) -> bool:
    """Whether memory ran out under an error, which `pypdf` can hide in one of
    its own."""
    while exc is not None:
        if isinstance(exc, MemoryError):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


def _read_page(
    reader: Any, at: int, heard: Heard, known: Known
) -> tuple[dict[str, Any], bool]:
    """One page's text and marks, and whether a file is attached to it. A page
    `pypdf` cannot read is given as failed, with what came of it."""
    heard.start_again()
    text = ""
    failed = parts = attached = False
    seen = None
    try:
        page = reader.pages[at]
        seen = Seen(page.get("/Resources"), known)
        text = page.extract_text(
            visitor_operand_before=seen.before, visitor_operand_after=seen.after
        )
    except Exception as exc:
        if _ran_out(exc):
            raise MemoryError from exc
        failed = True
    try:
        parts, attached = _notes(reader.pages[at])
    except Exception as exc:
        if _ran_out(exc):
            raise MemoryError from exc
        failed = True
    # Half of a sign that is written in two halves is none, and cannot be
    # written as UTF-8.
    text = text.encode("utf-8", "replace").decode("utf-8")
    return {
        "text": text,
        "failed": failed or heard.lost or (seen is not None and seen.lost),
        "hidden": seen is not None and seen.hidden,
        "pictures": 0 if seen is None else seen.pictures,
        "dots": 0 if seen is None else seen.dots,
        "columns": seen is not None and seen.has_columns(),
        "late": seen is not None and seen.late,
        "parts": parts,
        # What `pypdf` speaks of and mends may be mended wrongly.
        "faults": heard.spoke or (seen is not None and seen.faults),
    }, attached


def read(data: bytes) -> dict[str, Any]:
    """The answer: each page in its place, or why there is none. It raises
    where memory runs out, and for nothing else a PDF can hold."""
    from pypdf import PdfReader

    heard = Heard()
    logger = logging.getLogger("pypdf")
    logger.handlers = [heard]
    logger.propagate = False
    heard.listen_to_streams()
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            return {"refused": "protected", "number": None}
        count = len(reader.pages)
        # The file can say how many pages it has, and hold a part of them.
        repaired = heard.spoke or heard.lost or _says_how_many(reader) != count
        attachments = _has_attachments(reader)
    except Exception as exc:
        if _ran_out(exc):
            raise MemoryError from exc
        # Of a protected file the reading can fail before it says so.
        kind = "protected" if b"/Encrypt" in data else "broken"
        return {"refused": kind, "number": None}
    if count == 0:
        return {"refused": "broken", "number": None}
    if count > MOST_PAGES:
        return {"refused": "too_many_pages", "number": count}
    pages = []
    size = 0
    known = Known()
    for at in range(count):
        page, attached = _read_page(reader, at, heard, known)
        attachments = attachments or attached
        size += len(page["text"].encode())
        if size <= MOST_KEPT_BYTES:
            pages.append(page)
    if size > MOST_KEPT_BYTES:
        return {"refused": "too_much_text", "number": size}
    return {"pages": pages, "repaired": repaired, "attachments": attachments}


def _all_of(place: int) -> bytes:
    parts = []
    while part := os.read(place, 1 << 20):
        parts.append(part)
    return b"".join(parts)


def main() -> None:
    limit()
    import_all()
    try:
        lock()
    except (OSError, KeyError):
        os._exit(NOT_LOCKED)
    answer = json.dumps(read(_all_of(PDF)), ensure_ascii=False).encode()
    while answer:
        answer = answer[os.write(ANSWER, answer) :]


if __name__ == "__main__":
    code = FAILED
    try:
        main()
        code = 0
    finally:
        # Nothing is closed or tidied up: the calls for that are given up.
        os._exit(code)
