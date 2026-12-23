"""Files that are meant to do harm, and a child that does: each ends in time,
with its code, and leaves nothing behind
(docs/specs/m5-2-a-pdf-that-holds-text.md, "How the file is read safely" and
test 4).

No test here has a database.
"""

import io
import os
import select
import signal
import socket
import subprocess
import sys
import textwrap
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from pdfreading import child, report, run
from pdfreading.report import Reading, Refused, RefusedCode
from pdfreading.tests import pdfs
from pdfreading.tests.support import changed_child, is_running, read, watch

SERVER = Path(__file__).resolve().parents[2]
GOOD = pdfs.of_texts(pdfs.prose())
# What a reading may take in all, by the spec's own test.
MOST_SECONDS = 22

# --- A child that has been taken over, or that broke ---------------------------------


# What a child that has been taken over, or that broke, would do; and the code
# of each.
HARMS: dict[str, tuple[str, RefusedCode]] = {
    "it thinks without end": (
        """
def f(_):
    while True: pass
child.read = f
""",
        "pdf_too_slow",
    ),
    # It cannot have locked itself in for this.
    "it waits without end": ("child.lock = lambda: time.sleep(600)", "pdf_too_slow"),
    "it fills its memory": (
        """
def f(_):
    # More than it may have, and no more than that: without the limit it ends
    # well, with an answer of its own.
    a = [bytearray(1 << 20) for _ in range(600)]
    return {"refused": "broken", "number": None}
child.read = f
""",
        "pdf_reader_failed",
    ),
    "it says more than it may": (
        """
def f(_):
    while True: os.write(1, b"marigold" * 8000)
child.read = f
""",
        "pdf_reader_failed",
    ),
    "it is killed": (
        "child.lock = lambda: os.kill(os.getpid(), 9)",
        "pdf_reader_failed",
    ),
    "it breaks as native code does": (
        "import ctypes\nchild.read = lambda _: ctypes.string_at(0)",
        "pdf_reader_failed",
    ),
    "it says a part of an answer": (
        """
def f(_):
    os.write(1, b'{"pages": [{"text": "marigold')
    os._exit(0)
child.read = f
""",
        "pdf_reader_failed",
    ),
    "it says all of one and ends badly": (
        """
was = child.read
def f(data):
    os.write(1, child.json.dumps(was(data)).encode())
    os._exit(7)
child.read = f
""",
        "pdf_reader_failed",
    ),
    "it says a whole answer, closes it and stays": (
        """
def f():
    os.write(1, b'{"refused": "broken", "number": null}')
    os.close(1)
    time.sleep(600)
child.lock = f
""",
        "pdf_reader_failed",
    ),
}


@pytest.mark.parametrize("harm", HARMS)
def test_a_child_that_does_harm_is_ended_and_nothing_of_it_is_taken(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, harm: str
) -> None:
    """protects=test 4 of the spec: what the parent and the kernel hold of a
    child, whatever the child does;
    fails_when=the answer takes over 22 seconds, is another than the named
    code, holds a part of what was said, or a child is left running;
    no_claim=the child is changed by hand here: that a PDF could make it do so
    is not said.
    """
    change, code = HARMS[harm]
    started = watch(monkeypatch)
    changed_child(tmp_path, monkeypatch, f"{change}\n")
    begun = time.monotonic()
    assert read(GOOD) == Refused(code)
    assert time.monotonic() - begun < MOST_SECONDS
    (one,) = started
    # The kernel ends one that thinks, before the parent's own 20 seconds.
    ended = one.returncode == -signal.SIGXCPU
    assert ended is (harm == "it thinks without end")
    assert one.returncode is not None
    assert not is_running(one.pid)


def test_a_child_dies_with_its_parent(tmp_path: Path) -> None:
    """protects=a worker that its server ends, at 30 seconds, leaves no child
    that goes on reading;
    fails_when=the child outlives the parent that was killed;
    no_claim=a parent that dies before the child has asked for this is seen by
    the closed pipe, which is not tried here.
    """
    path = tmp_path / "child.py"
    path.write_text(
        "import importlib.util, os, time\n"
        f"spec = importlib.util.spec_from_file_location('child', {str(run.CHILD)!r})\n"
        "child = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(child)\n"
        "child.limit()\ntime.sleep(600)\n"
    )
    code = f"""
        import io, subprocess, sys
        from pathlib import Path
        from pdfreading import run
        run.CHILD = Path({str(path)!r})
        class Told(subprocess.Popen):
            def __init__(self, *given, **named):
                super().__init__(*given, **named)
                print(self.pid, flush=True)
        run.subprocess.Popen = Told
        run.read_pdf(io.BytesIO(b"%PDF-1.7"), 8)
    """
    with subprocess.Popen(
        [sys.executable, "-c", textwrap.dedent(code)],
        cwd=SERVER,
        stdout=subprocess.PIPE,
    ) as parent:
        assert parent.stdout is not None
        pid = int(parent.stdout.readline())
        # It has set its limits once it sleeps with one of them in place.
        ends = time.monotonic() + 10
        while "134217728" not in _limits(pid) and time.monotonic() < ends:
            time.sleep(0.05)
            if _limits(pid).count("536870912") == 2:
                break
        time.sleep(0.5)
        assert is_running(pid)
        parent.send_signal(signal.SIGKILL)
        parent.wait()
        ends = time.monotonic() + 5
        while is_running(pid) and time.monotonic() < ends:
            time.sleep(0.05)
        left = is_running(pid)
        if left:
            os.kill(pid, signal.SIGKILL)
        assert not left


def _limits(pid: int) -> str:
    return Path(f"/proc/{pid}/limits").read_text()


# --- PDFs that are meant to do harm --------------------------------------------------

DEEP = b"[" * 100_000


@pytest.mark.parametrize(
    ("data", "code", "number"),
    [
        # 400 MB in a file of about a thousand bytes.
        (pdfs.pdf([pdfs.packed(bytes(400_000_000), 2)]), "pdf_reader_failed", None),
        # 300 pages, each with 66 MB of drawing.
        (
            pdfs.pdf([pdfs.packed(b"0 0 m " * 11_000_000, 2)] * 300),
            "pdf_too_slow",
            None,
        ),
        # Lists inside lists, on a page.
        (pdfs.pdf([pdfs.packed(DEEP)]), "pdf_reader_failed", None),
        # The list of the pages holds itself.
        (pdfs.pdf([pdfs.text(["a"])], kids=b"2 0 R"), "pdf_broken", None),
        # One page, 100,000 times; and one page too many.
        (
            pdfs.pdf([pdfs.text(["a"])], kids=b"5 0 R " * 100_000),
            "pdf_too_many_pages",
            100_000,
        ),
        (pdfs.of_texts(*[["a"]] * 301), "pdf_too_many_pages", 301),
    ],
    ids=["bomb", "slow", "deep", "loop", "a page over and over", "301 pages"],
)
def test_a_harmful_file_is_refused_in_time(
    monkeypatch: pytest.MonkeyPatch, data: bytes, code: RefusedCode, number: int | None
) -> None:
    """protects=test 4 of the spec, by files that loop, fill memory, take
    time, nest or hold pages without end;
    fails_when=one takes over 22 seconds, has another code or number, or
    leaves a child running;
    no_claim=these are the harms that were thought of. The one before this
    holds the limits themselves.
    """
    started = watch(monkeypatch)
    begun = time.monotonic()
    assert read(data) == Refused(code, number)
    assert time.monotonic() - begun < MOST_SECONDS
    assert not any(is_running(one.pid) for one in started)


def test_a_harmful_page_is_named_and_the_others_are_read() -> None:
    """protects=a page that asks for too much, or draws itself, is held by the
    reader's own limits and is named, with nothing said of it that is not so;
    fails_when=it is given as read, or it takes the other page with it;
    no_claim=how much of a page `pypdf` reads before it stops.
    """
    own = pdfs.stream(
        b"/Me Do", b"/Type/XObject/Subtype/Form/BBox[0 0 9 9]/Resources 4 0 R"
    )
    itself = pdfs.pdf(
        [
            pdfs.text(pdfs.prose()),
            pdfs.packed(bytes(400_000_000), 2),
            pdfs.Page(b"/Me Do", drawn={"Me": own}),
        ],
        # What the form draws with is the form.
        more=[b"<</XObject<</Me 10 0 R>>>>"],
    )
    assert b"\n10 0 obj\n<</Type/XObject/Subtype/Form" in itself
    found = read(itself)
    assert isinstance(found, Reading)
    assert [page.state for page in found.pages] == ["read", "failed", "none"]


def test_as_many_pages_as_may_be_are_read_whole() -> None:
    """protects=300 pages, the most there may be, are read inside the limits;
    fails_when=they are refused, or one is missing;
    no_claim=the pages are plain ones: a page can take longer.
    """
    found = read(pdfs.of_texts(*[[*pdfs.prose(18), f"{n} is it"] for n in range(300)]))
    assert isinstance(found, Reading), found
    assert [page.page for page in found.pages] == list(range(1, 301))
    assert all(page.state == "read" for page in found.pages)


def test_too_much_text_is_refused_with_how_much_there_is() -> None:
    """protects=a document of more than 500,000 bytes of text is refused with
    the number, repeated lines not counted, also where it is so long that the
    child stops keeping it;
    fails_when=it is cut, or taken, or the number is another;
    no_claim=where the child stopped keeping it, its number counts the
    repeated lines too.
    """
    header = "Rules of the made-up pond, for all who live beside it"
    line = "a boat of the pond " * 5

    def word(page: int) -> str:
        return chr(97 + page // 26) + chr(97 + page % 26)

    def pages(lines: int, width: int) -> bytes:
        return pdfs.of_texts(
            *(
                [f"{header}, page {n}"]
                + [f"{word(n)} {one} {line[:width]}" for one in range(lines)]
                for n in range(200)
            )
        )

    assert isinstance(read(pages(45, 40)), Reading)
    found = read(pages(45, 60))
    assert isinstance(found, Refused) and found.code == "pdf_too_much_text"
    written = sum(
        len(f"{word(n)} {one} {line[:60]}".rstrip()) + 1
        for n in range(200)
        for one in range(45)
    )
    # The empty line a page can end in is one byte more on each.
    assert found.number is not None
    assert written <= found.number <= written + 200
    found = read(
        pdfs.of_texts(
            *[[f"{n} {one} {line * 5}" for one in range(48)] for n in range(300)]
        )
    )
    assert isinstance(found, Refused) and found.code == "pdf_too_much_text"
    assert found.number is not None and found.number > child.MOST_KEPT_BYTES


# --- One at a time, and in time for an answer -----------------------------------------


def test_the_limits_leave_time_for_an_answer() -> None:
    """protects=the time a PDF has to arrive and to be read, together, is under
    the 30 seconds after which gunicorn ends its worker, which no file of the
    repository changes;
    fails_when=the time is raised past it, or the reading's own time is no part
    of it;
    no_claim=that gunicorn's own 30 seconds stay its default.
    """
    assert run.MOST_SECONDS_IN_ALL + 4 < 30
    assert max(run.MOST_SECONDS, run.MOST_SECONDS_TO_ARRIVE) < run.MOST_SECONDS_IN_ALL


def test_the_time_to_arrive_is_taken_from_the_time_to_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=one end for the two together: a PDF that took most of the time
    to arrive has what is left to be read in;
    fails_when=the reading has its own 20 seconds after a slow arrival;
    no_claim=nothing beyond this.
    """
    monkeypatch.setattr(run, "MOST_SECONDS_IN_ALL", 2.0)
    changed_child(tmp_path, monkeypatch, "child.lock = lambda: time.sleep(600)\n")

    class Slow(io.BytesIO):
        def read(self, size: int | None = -1, /) -> bytes:
            time.sleep(1.5)
            return super().read(size)

    begun = time.monotonic()
    assert run.read_pdf(Slow(GOOD), len(GOOD)) == Refused("pdf_too_slow")
    assert time.monotonic() - begun < 3


def test_the_lock_is_one_for_all_the_workers_of_a_container(tmp_path: Path) -> None:
    """protects=the lock that a server has, and not the one the tests have:
    while one process holds it no other can, and it is free once that process
    was killed;
    fails_when=two processes read at once, or a worker that died keeps the lock;
    no_claim=containers that mount one source share the lock, and others do not.

    It is tried on a copy of the source: the lock of the source itself may be
    held by a server or by another run of these tests.
    """
    copy = tmp_path / "pdfreading"
    copy.mkdir()
    for source in run.CHILD.parent.glob("*.py"):
        (copy / source.name).write_bytes(source.read_bytes())
    code = """
        import time
        from pathlib import Path
        from pdfreading import run
        assert run.LOCK == Path.cwd() / "pdfreading" / "run.py"
        with run._alone() as is_alone:
            print(is_alone, flush=True)
            time.sleep(600)
    """

    def start() -> subprocess.Popen[bytes]:
        return subprocess.Popen(
            [sys.executable, "-c", textwrap.dedent(code)],
            cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": f"{tmp_path}:{SERVER}"},
            stdout=subprocess.PIPE,
        )

    said = []
    for _ in range(2):
        with start() as one, start() as other:
            assert one.stdout is not None and other.stdout is not None
            said.append({one.stdout.readline(), other.stdout.readline()})
            one.kill()
            other.kill()
    assert said == [{b"True\n", b"False\n"}] * 2


APP = """
import sys
from pathlib import Path
sys.path.insert(0, {server!r})
from pdfreading import run
from pdfreading.report import Refused
run.LOCK = Path({lock!r})
run.MOST_SECONDS_TO_ARRIVE = 3.0
run._TO_LET_GO = 1.0

def app(environ, start):
    found = run.read_pdf(
        environ["wsgi.input"],
        int(environ["CONTENT_LENGTH"]),
        environ["gunicorn.socket"],
    )
    said = (found.code if isinstance(found, Refused) else "read").encode()
    start("200 OK", [("Content-Length", str(len(said)))])
    return [said]
"""


def _post(port: int, data: bytes, wait: float = 0.0, parts: int = 1) -> str:
    """Sends a PDF, part by part, and gives what came back."""
    with socket.create_connection(("127.0.0.1", port), timeout=20) as to:
        head = "POST / HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n"
        to.sendall((head % len(data)).encode())
        size = len(data) // parts + 1
        for at in range(0, len(data), size):
            if select.select([to], [], [], 0)[0]:
                break
            to.sendall(data[at : at + size])
            time.sleep(wait)
        said = b""
        while part := to.recv(65536):
            said += part
    return said.split(b"\r\n\r\n", 1)[1].decode()


def test_a_slow_upload_is_answered_and_holds_up_no_other(tmp_path: Path) -> None:
    """protects=under gunicorn, as both images run it: a PDF that comes a few
    bytes at a time, or that stops coming, is answered in words once its time
    is over; one that is sent meanwhile is told that another is being read, at
    once; and the next is read;
    fails_when=a worker waits for the next byte until gunicorn ends it, the
    connection is closed with no answer, or two are read at once;
    no_claim=what a proxy in front of the server does with a slow upload.
    """
    lock = tmp_path / "lock"
    lock.touch()
    (tmp_path / "slowly.py").write_text(APP.format(server=str(SERVER), lock=str(lock)))
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    command = [sys.executable, "-m", "gunicorn", "slowly:app", "--workers", "3"]
    command += ["--chdir", str(tmp_path), "--bind", f"127.0.0.1:{port}"]
    with (
        subprocess.Popen(command, stderr=subprocess.DEVNULL) as server,
        ThreadPoolExecutor() as pool,
    ):
        try:
            ends = time.monotonic() + 20
            while True:
                try:
                    assert _post(port, GOOD) == "read"
                    break
                except ConnectionRefusedError:
                    assert time.monotonic() < ends
                    time.sleep(0.1)
            for wait, parts in ((0.2, 100), (8.0, 2)):
                begun = time.monotonic()
                slow = pool.submit(_post, port, GOOD, wait, parts)
                time.sleep(0.5)
                assert _post(port, GOOD) == "pdf_reader_busy"
                assert time.monotonic() - begun < 2
                # One that never sends the rest is let go too.
                stuck = pool.submit(_post, port, GOOD, 8.0, 2)
                assert slow.result() == "pdf_too_slow_to_arrive"
                assert stuck.result() == "pdf_reader_busy"
                assert _post(port, GOOD) == "read"
        finally:
            server.terminate()


# --- What the child says is held to its shape ----------------------------------------

PAGE = (
    b'{"text": "a", "failed": false, "hidden": false, "pictures": 0, "dots": 0,'
    b' "columns": false, "late": false, "parts": false, "faults": false}'
)


def _said(pages: bytes, more: bytes = b"") -> bytes:
    return b'{"pages": [%s], "repaired": false, "attachments": false%s}' % (pages, more)


@pytest.mark.parametrize(
    "said",
    [
        b"",
        b"null",
        b"[]",
        b"{}",
        b"not JSON",
        _said(PAGE)[:-1],
        _said(PAGE) + _said(PAGE),
        _said(b""),
        _said(b",".join([PAGE] * 301)),
        _said(PAGE, b', "more": 1'),
        _said(PAGE.replace(b'"text": "a"', b'"text": 1')),
        _said(PAGE.replace(b'"text": "a"', b'"text": "\\ud800"')),
        _said(PAGE.replace(b'"text": "a"', b'"text": "\xff"')),
        _said(PAGE.replace(b'"dots": 0', b'"dots": -1')),
        _said(PAGE.replace(b'"dots": 0', b'"dots": "0"')),
        _said(PAGE.replace(b'"failed": false', b'"failed": 0')),
        _said(PAGE.replace(b', "parts": false', b"")),
        _said(PAGE.replace(b', "faults": false', b"")),
        b'{"refused": "marigold", "number": null}',
        b'{"refused": "broken"}',
        b'{"refused": "too_many_pages", "number": 1.5}',
        b'{"refused": "too_many_pages", "number": 99999999999999999999999}',
        b"[" * 100_000,
    ],
)
def test_an_answer_of_another_shape_is_none(said: bytes) -> None:
    """protects="the answer's exact shape": what a child that was taken over
    writes is no answer unless it is one to the letter;
    fails_when=one with a field more, less or of another kind is taken, or
    raises;
    no_claim=the text inside an answer of the right shape is whatever the
    PDF's maker wanted.
    """
    assert isinstance(report.answer(_said(PAGE)), Reading)
    assert report.answer(said) == Refused("pdf_reader_failed")


@pytest.mark.parametrize(
    "text",
    [
        "a" * 490_000,
        "-" * 490_000,
        "a-" * 245_000,
        "\u00ad" * 245_000,
        "a\n" * 245_000,
        "a-\n" * 160_000,
        " " * 490_000 + "1",
        "1 " * 245_000,
    ],
    ids=["a", "-", "a-", "soft", "lines", "broken", "spaces", "numbers"],
)
def test_the_parents_own_work_grows_with_the_text_alone(text: str) -> None:
    """protects=the parent has no limit of the kernel's: what it looks for in
    the text takes no more than a moment, whatever the text is;
    fails_when=a pattern goes over the same letters again and again, which
    takes minutes at this length;
    no_claim=the shapes here are those the patterns could be slow on.
    """
    page = report.PageSaid(
        **dict.fromkeys(
            ("failed", "hidden", "columns", "late", "parts", "faults"), False
        ),
        text=text,
        pictures=0,
        dots=0,
    )
    begun = time.process_time()
    report.reading_of(report.ReadSaid(pages=[page], repaired=False, attachments=False))
    assert time.process_time() - begun < 10


def test_the_bomb_is_one() -> None:
    """protects=the test of a bomb tries one: the file is small, and what it
    holds is not;
    fails_when=the file is over 10,000 bytes or its stream unpacks to less than
    all the memory the child may have and a file may hold;
    no_claim=nothing beyond this file.
    """
    page = pdfs.packed(bytes(400_000_000), 2)
    assert len(page.content) < 10_000
    assert len(zlib.decompress(zlib.decompress(page.content))) == 400_000_000
