"""A photograph's bytes, beside the command that names them
(docs/specs/m4-7-1-inspections.md, "Where the bytes travel").

A payload is stored whole in the audit log, also for a call that is
refused, and a proposal holds one. So a photograph's bytes never stand in
a payload: `add_inspection_photograph` names them by their SHA-256 and
their count, and they come beside the call, through this module.

`beside` sets them for the calls made inside it, and `current` gives them
to the handler. Nothing else in the server reads or sets the variable. A
replay runs no handler, so it asks for no bytes: a source that is a
function is then not called, and a picture that would be drawn is not.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

Source = bytes | Callable[[], bytes]

_BESIDE: ContextVar[Source | None] = ContextVar("bytes_beside", default=None)


@contextmanager
def beside(source: Source) -> Iterator[None]:
    """For the calls made inside the block, the bytes that come beside
    them: the bytes themselves, or a function that gives them when a
    handler asks."""
    token = _BESIDE.set(source)
    try:
        yield
    finally:
        _BESIDE.reset(token)


def current() -> bytes | None:
    """The bytes beside the call that is running, or None where there are
    none. A source that is a function is called now, and at no other
    time."""
    source = _BESIDE.get()
    if source is None:
        return None
    return source() if callable(source) else source
