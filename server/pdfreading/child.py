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
import os
import pkgutil
import platform
import resource
import select
import signal
import struct
import sys
from typing import Any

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
# Text that is drawn with neither its inside nor its line.
_INVISIBLE = frozenset({3, 7})
_TYPED_NOTES = frozenset({"/FreeText", "/Text", "/Stamp"})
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
    whether it said that something was lost."""

    def __init__(self) -> None:
        super().__init__()
        self.spoke = False
        self.lost = False

    def emit(self, record: logging.LogRecord) -> None:
        self.spoke = True
        self.lost = self.lost or str(record.msg).startswith(_LOST)

    def start_again(self) -> None:
        self.spoke = self.lost = False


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


class Seen:
    """What a page's drawing shows that its text does not say: text drawn
    invisibly, the pictures drawn, and where on its line each run begins."""

    def __init__(self, resources: Any) -> None:
        self.hidden = False
        self.lost = False
        self.pictures = 0
        self.dots = 0
        self._fonts: dict[str, Any] = {}
        self._dots_of: dict[str, int] = {}
        self._bare: dict[str, Any] = {}
        self._read_resources(resources, 0, set())
        self._widths: dict[str, Any] = {}
        # What `q` keeps and `Q` brings back: how text is drawn, the font
        # with its size, and what is added after each letter and each space.
        self._state: tuple[int, str, float, float, float] = (0, "", 0.0, 0.0, 0.0)
        self._kept: list[tuple[int, str, float, float, float]] = []
        self._runs: list[tuple[float, float, float, float]] = []

    def _read_resources(self, given: Any, depth: int, seen: set[int]) -> None:
        """The fonts and the pictures by the names a page draws them under,
        those of the forms inside it too. Two forms can use one name for two
        things: this is a hint, and no more."""
        resources = _plain(given)
        if not isinstance(resources, dict) or depth > _DEEPEST or id(resources) in seen:
            return
        seen.add(id(resources))
        fonts = _plain(resources.get("/Font"))
        if isinstance(fonts, dict):
            for name in fonts:
                self._fonts.setdefault(name, _plain(fonts[name]))
        drawn = _plain(resources.get("/XObject"))
        if not isinstance(drawn, dict):
            return
        for name in drawn:
            one = _plain(drawn[name])
            if not isinstance(one, dict):
                continue
            if one.get("/Subtype") == "/Image":
                self._dots_of[name] = _dots(one.get("/Width"), one.get("/Height"))
            elif _plain(one.get("/Resources")):
                self._read_resources(one.get("/Resources"), depth + 1, seen)
            else:
                self._bare[name] = one

    def before(self, operator: Any, operands: Any, cm: Any, tm: Any) -> None:
        """Called by `pypdf` before each step of the drawing. What it cannot
        make sense of it leaves: the text is `pypdf`'s to read."""
        try:
            self._before(operator, operands, cm, tm)
        except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError):
            return

    def _before(self, operator: bytes, operands: Any, cm: Any, tm: Any) -> None:
        way, font, size, letter, space = self._state
        if operator in _SHOWS_TEXT:
            self._shows(operands[-1], _times(tm, cm))
        elif operator == b"q":
            self._kept.append(self._state)
        elif operator == b"Q":
            self._state = self._kept.pop()
        elif operator == b"Tr":
            self._state = (int(operands[0]), font, size, letter, space)
        elif operator == b"Tf":
            self._state = (way, str(operands[0]), float(operands[1]), letter, space)
        elif operator == b"Tc":
            self._state = (way, font, size, float(operands[0]), space)
        elif operator == b"Tw":
            self._state = (way, font, size, letter, float(operands[0]))
        elif operator == b"Do" and operands[0] in self._dots_of:
            self.pictures += 1
            self.dots += self._dots_of[operands[0]]
        elif operator == b"Do" and operands[0] in self._bare:
            self.lost = self.lost or _can_draw_text(self._bare[operands[0]])
        elif operator == b"INLINE IMAGE":
            self.pictures += 1
            given = operands["settings"]
            self.dots += _dots(
                given.get("/W", given.get("/Width")),
                given.get("/H", given.get("/Height")),
            )

    def _shows(self, shown: Any, matrix: list[float]) -> None:
        parts = shown if isinstance(shown, list) else [shown]
        texts = [one for one in parts if isinstance(one, (bytes, str))]
        if not any(texts):
            return
        way, name, size, letter, space = self._state
        if way in _INVISIBLE:
            self.hidden = True
        width = sum(self._width(name, one, size, letter, space) for one in texts)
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

    def _width(
        self, name: str, shown: Any, size: float, letter: float, space: float
    ) -> float:
        from pypdf.generic._font import Font

        if name not in self._widths:
            self._widths[name] = Font.from_font_resource(self._fonts[name])
        font = self._widths[name]
        codes = font.decode(shown) if isinstance(shown, bytes) else shown
        advance = font.get_advance(
            codes, font_size=size, character_spacing=letter, word_spacing=space
        )
        return float(advance) / 1000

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


def _plain(given: Any) -> Any:
    """An object of the PDF itself, where its place in the file is given."""
    return given.get_object() if hasattr(given, "get_object") else given


def _can_draw_text(form: Any) -> bool:
    """Whether a form that names no fonts of its own may hold text, which it
    then draws in the page's. `pypdf` passes it by and says nothing."""
    try:
        drawing = form.get_data()
    except Exception as exc:
        if _ran_out(exc):
            raise MemoryError from exc
        return True
    return any(one in drawing for one in (b"Tj", b"TJ", b"Do", b"'", b'"'))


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


def _notes(page: Any) -> tuple[bool, bool]:
    """Whether a page has a note, a stamp or a filled-in field, none of which
    is in its text, and whether a file is attached to it."""
    notes = _plain(page.get("/Annots"))
    parts = attached = False
    if isinstance(notes, list):
        for given in notes[:_MOST_NOTES]:
            note = _plain(given)
            if not isinstance(note, dict):
                continue
            kind = _plain(note.get("/Subtype"))
            parts = parts or kind in _TYPED_NOTES
            parts = parts or (kind == "/Widget" and _is_filled_in(note))
            attached = attached or kind == "/FileAttachment"
    return parts, attached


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


def _read_page(reader: Any, at: int, heard: Heard) -> tuple[dict[str, Any], bool]:
    """One page's text and marks, and whether a file is attached to it. A page
    `pypdf` cannot read is given as failed, with what came of it."""
    heard.start_again()
    text = ""
    failed = parts = attached = False
    seen = None
    try:
        page = reader.pages[at]
        seen = Seen(page.get("/Resources"))
        text = page.extract_text(visitor_operand_before=seen.before)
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
        "parts": parts,
    }, attached


def read(data: bytes) -> dict[str, Any]:
    """The answer: each page in its place, or why there is none. It raises
    where memory runs out, and for nothing else a PDF can hold."""
    from pypdf import PdfReader

    heard = Heard()
    logger = logging.getLogger("pypdf")
    logger.handlers = [heard]
    logger.propagate = False
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            return {"refused": "protected", "number": None}
        count = len(reader.pages)
        repaired = heard.spoke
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
    for at in range(count):
        page, attached = _read_page(reader, at, heard)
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
