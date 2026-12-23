"""The child that reads a PDF has locked itself in before it reads it
(docs/specs/m5-2-a-pdf-that-holds-text.md, "How the file is read safely" and
tests 1, 2, 3 and 14).

No test here has a database. The kernel is the container's own: what another
host's allows is `scripts/check_prod.sh`'s to try.
"""

import ast
import errno
import json
import os
import platform
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from pdfreading import child, report, run
from pdfreading.report import Refused
from pdfreading.tests import pdfs
from pdfreading.tests.support import changed_child, read, was_read

SERVER = Path(__file__).resolve().parents[2]

# What somebody who had taken the child over would try. Each line answers
# whether it worked, and with which error it did not.
TRIES = """
import ctypes, json, mmap, socket
libc = ctypes.CDLL(None, use_errno=True)
parent = os.getppid()
def in_c(name, *given):
    def call():
        ctypes.set_errno(0)
        if getattr(libc, name)(*given) == -1:
            raise OSError(ctypes.get_errno(), name)
    return call
tries = {
    "the file of secrets": lambda: open(SECRET),
    "its own source": lambda: open(SOURCE),
    "the parent's variables": lambda: open(f"/proc/{parent}/environ"),
    "the parent's memory": lambda: open(f"/proc/{parent}/mem"),
    "a file to write": lambda: open("/tmp/made-up", "w"),
    "the list of a folder": lambda: os.listdir("/"),
    "whether a file is there": lambda: os.stat("/etc/passwd"),
    "a socket of the network": lambda: socket.socket(),
    "a socket of the machine": lambda: socket.socket(socket.AF_UNIX),
    "a new process": os.fork,
    "a new program": lambda: os.execv("/bin/true", ["/bin/true"]),
    "a new program beside it": lambda: os.posix_spawn("/bin/true", ["true"], {}),
    "a signal to the parent": lambda: os.kill(parent, 0),
    "a look into the parent": in_c("ptrace", 16, parent, None, None),
    "more memory than its limit": in_c("setrlimit", 9, (ctypes.c_ulong * 2)(1 << 40, 1 << 40)),
    "another filter": lambda: child.lock(),
    "memory it can run": lambda: mmap.mmap(-1, 4096, prot=7),
    "memory made so that it can run": lambda: mprotect(),
}
page = mmap.mmap(-1, 4096)
where = ctypes.addressof(ctypes.c_char.from_buffer(page))
mprotect = in_c("mprotect", ctypes.c_void_p(where), ctypes.c_size_t(4096), 5)
def all_of():
    found = {}
    for name, one in tries.items():
        try:
            one()
            found[name] = "it worked"
        except OSError as exc:
            found[name] = exc.errno
    return found
"""


def _of_a_child(folder: Path, code: str) -> Any:
    """What a child writes that takes in `child.py` and then runs this."""
    with pytest.MonkeyPatch.context() as patch:
        changed_child(folder, patch, "", code)
        done = subprocess.run(
            [sys.executable, "-I", str(run.CHILD)],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
            timeout=60,
            env={},
            cwd="/",
        )
    assert done.returncode == 0, done.stderr.decode()
    return json.loads(done.stdout)


def _tried(folder: Path, first: str) -> dict[str, Any]:
    secret = folder / "secrets"
    secret.write_text("made-up")
    told = f"SECRET, SOURCE = {str(secret)!r}, {str(child.__file__)!r}\n"
    told += f"{TRIES}\nchild.import_all()\n{first}\n"
    found = _of_a_child(
        folder, f"{told}os.write(1, json.dumps(all_of()).encode())\nos._exit(0)\n"
    )
    assert isinstance(found, dict)
    return found


def test_a_locked_child_can_do_none_of_what_a_thief_would(tmp_path: Path) -> None:
    """protects=test 1 of the spec: once the lock is set the child opens no
    file, no folder and no socket, starts no process and no program, reaches
    into no other, and undoes none of its limits;
    fails_when=one of those written out works, or fails for another reason
    than the lock;
    no_claim=a fault of the kernel, or in one of the calls that are left, is
    not looked for.
    """
    found = _tried(tmp_path, "child.lock()")
    assert set(found.values()) == {errno.EPERM}, found


def test_without_the_lock_the_same_tries_work(tmp_path: Path) -> None:
    """protects=the test above tells a lock from none;
    fails_when=what a file, a folder, a socket or a process would be tried by
    works no better without the lock;
    no_claim=a container can refuse some by itself: those are not named here.
    """
    # The new program would take the child's place, the look into the parent
    # would stop this test, and the filter would lock the child in.
    found = _tried(
        tmp_path,
        "for one in ('a new program', 'a look into the parent', 'a new process',"
        " 'another filter'): del tries[one]",
    )
    for name in (
        "the file of secrets",
        "its own source",
        "the parent's variables",
        "the list of a folder",
        "whether a file is there",
        "a socket of the network",
        "a socket of the machine",
        "a new program beside it",
        "a signal to the parent",
        "memory it can run",
        "memory made so that it can run",
    ):
        assert found[name] == "it worked", (name, found)


def test_every_call_of_the_kernel_but_those_named_is_refused(tmp_path: Path) -> None:
    """protects="Every other call fails": each number the kernel could know, of
    today's calls and of some hundred more, is refused but for those of the
    list;
    fails_when=another call is let through to the kernel, whatever the kernel
    then says of it;
    no_claim=the calls of the list are not tried, and only this processor's
    numbers are.
    """
    _, calls, memory = child._CALLS[platform.machine()]
    left = sorted({*calls.values(), *memory.values()})
    found = _of_a_child(
        tmp_path,
        f"""
import ctypes, json
libc = ctypes.CDLL(None, use_errno=True)
child.import_all()
child.lock()
let = []
for number in range(1024):
    if number in {left}:
        continue
    ctypes.set_errno(0)
    # Arguments that none of them could use.
    said = libc.syscall(number, -1, -1, -1, -1, -1, -1)
    if said != -1 or ctypes.get_errno() != {errno.EPERM}:
        let.append([number, said, ctypes.get_errno()])
os.write(1, json.dumps(let).encode())
os._exit(0)
""",
    )
    assert found == []


# --- The filter, for both kinds of processor -----------------------------------------


def _judged(machine: str, kind: int, number: int, third: int = 0) -> int:
    """What the filter answers a call, worked out step by step as the kernel
    does. The other kind of processor is not at hand, and its filter is held
    by this."""
    given = {0: number, 4: kind, 32: third & 0xFFFFFFFF}
    program = child.filter_for(machine)
    held = at = 0
    while True:
        code, if_so, if_not, value = program[at]
        at += 1
        if code == 0x20:
            held = given[value]
        elif code == 0x06:
            return value
        else:
            holds = {0x15: held == value, 0x35: held >= value, 0x45: held & value > 0}
            at += if_so if holds[code] else if_not


# The numbers of the calls that are left, as the kernel's own tables have them
# (arch/x86/entry/syscalls/syscall_64.tbl; include/uapi/asm-generic/unistd.h).
LEFT = {
    "x86_64": {0: "read", 1: "write", 9: "mmap", 10: "mprotect", 11: "munmap"}
    | {12: "brk", 15: "rt_sigreturn", 25: "mremap", 28: "madvise", 60: "exit"}
    | {202: "futex", 228: "clock_gettime", 231: "exit_group"},
    "aarch64": {63: "read", 64: "write", 93: "exit", 94: "exit_group", 98: "futex"}
    | {113: "clock_gettime", 139: "rt_sigreturn", 214: "brk", 215: "munmap"}
    | {216: "mremap", 222: "mmap", 226: "mprotect", 233: "madvise"},
}
KINDS = {"x86_64": 0xC000003E, "aarch64": 0xC00000B7}
ALLOW, REFUSE, KILL = 0x7FFF0000, 0x00050001, 0x80000000


@pytest.mark.parametrize("machine", sorted(LEFT))
def test_the_filter_lets_the_named_calls_through_on_each_processor(
    machine: str,
) -> None:
    """protects=the list is an allow-list on x86-64 as on ARM: the calls named
    pass, memory that can be run does not, another kind of processor ends the
    child, and the x32 numbers are refused;
    fails_when=another number passes, one named does not, or a filter built
    for one processor is taken on the other;
    no_claim=the filter is followed here and not by a kernel: on the kind of
    processor the tests do not run on, no kernel has taken it.
    """
    kind = KINDS[machine]
    passed = {n for n in range(2048) if _judged(machine, kind, n) == ALLOW}
    assert passed == set(LEFT[machine])
    memory = [n for n, name in LEFT[machine].items() if name in ("mmap", "mprotect")]
    for number in memory:
        for allowed in (0, 1, 2, 3):
            assert _judged(machine, kind, number, allowed) == ALLOW
        for runs in (4, 5, 6, 7):
            assert _judged(machine, kind, number, runs) == REFUSE
    for number in range(2048):
        assert _judged(machine, kind, number | 0x40000000) == REFUSE
    (other,) = set(KINDS.values()) - {kind}
    for strange in (other, 0x40000003, 0x40000028, 0):
        assert _judged(machine, strange, 0) == KILL


# --- No reading without it -----------------------------------------------------------


@pytest.fixture
def places(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[int]]:
    """How far into the PDF its reader was, when each reading ended. The two
    share the file and its place."""
    found: list[int] = []
    was = run._read

    def reads(pdf: int, latest: float) -> Any:
        try:
            return was(pdf, latest)
        finally:
            found.append(os.lseek(pdf, 0, os.SEEK_CUR))

    monkeypatch.setattr(run, "_read", reads)
    yield found


@pytest.mark.parametrize(
    "change",
    [
        # The kernel refuses the filter.
        "child._SECCOMP_MODE_FILTER = 99",
        # It is taken, and lets all through.
        "child.filter_for = lambda _: [(0x06, 0, 0, 0x7FFF0000)]",
        # No filter is written for this kind of processor.
        "child._CALLS = {}",
        # The process would be allowed to gain rights.
        "child._PR_SET_NO_NEW_PRIVS = 9999",
    ],
)
def test_without_the_lock_not_one_byte_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, places: list[int], change: str
) -> None:
    """protects=test 2 of the spec: "there is no reading without it";
    fails_when=a PDF is read, or its first byte is, by a child whose lock was
    refused, does not hold or is not written for its processor, or the refusal
    has another code;
    no_claim=nothing beyond these four ways to fail.
    """
    data = pdfs.of_texts(pdfs.prose())
    was_read(data)
    changed_child(tmp_path, monkeypatch, change)
    assert read(data) == Refused("pdf_reader_unavailable")
    assert places == [len(data), 0]


def test_the_child_is_handed_nothing_but_the_pdf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=test 3 of the spec: no secret is handed over, in a variable or
    as an open file, and the child stands in a session and a folder of its own;
    fails_when=there is any variable, a file beyond the three, one of the
    three is another thing than it should be, or the PDF can be changed;
    no_claim=what the child could open before the lock is not handed to it:
    its own code opens the modules it imports and nothing else.
    """
    monkeypatch.setenv("MADE_UP_SECRET", "marigold")
    secret = os.open(tmp_path, os.O_RDONLY)
    os.set_inheritable(secret, True)
    heard: list[bytes] = []

    def keeps(said: bytes) -> Refused:
        heard.append(said)
        return Refused("pdf_reader_failed")

    monkeypatch.setattr(report, "answer", keeps)
    changed_child(
        tmp_path,
        monkeypatch,
        "",
        """
import json
def place(one):
    try:
        return os.readlink(f"/proc/self/fd/{one}")
    except FileNotFoundError:
        return None  # The folder that is being listed itself.
opened = {one: place(one) for one in os.listdir("/proc/self/fd")}
try:
    os.write(0, b"x")
    changes = True
except OSError:
    changes = False
os.write(1, json.dumps({
    "variables": open("/proc/self/environ").read(),
    "opened": {one: at for one, at in opened.items() if at},
    "folder": os.getcwd(),
    "own session": os.getsid(0) == os.getpid(),
    "changes": changes,
}).encode())
os._exit(0)
""",
    )
    read(b"%PDF-1.7 made up")
    os.close(secret)
    found = json.loads(heard[0])
    opened = found.pop("opened")
    assert found == {
        "variables": "",
        "folder": "/",
        "own session": True,
        "changes": False,
    }
    assert sorted(opened) == ["0", "1", "2"]
    assert opened["0"].startswith("/memfd:pdf")
    assert opened["1"].startswith("pipe:")
    assert opened["2"] == "/dev/null"


# --- One place -----------------------------------------------------------------------


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import"
            found.add((node.module or "").split(".")[0])
    return found


def test_the_file_is_opened_in_one_place_alone() -> None:
    """protects=test 14 of the spec: `child.py` imports the standard library and
    `pypdf`, and no other file of the product imports `pypdf`, the child or a
    module of its;
    fails_when=an import is added on either side;
    no_claim=imports are read as text and none is followed; the tests may take
    in both.
    """
    own = _imports(Path(child.__file__))
    assert own - {"pypdf"} <= sys.stdlib_module_names
    assert "pypdf" in own
    for path in SERVER.rglob("*.py"):
        if "tests" in path.parts or path == Path(child.__file__):
            continue
        source = path.read_text()
        assert "pypdf" not in _imports(path), path
        assert "pdfreading.child" not in source, path
        assert "from pdfreading import child" not in source, path


def test_the_two_files_hold_the_same_ways_to_end() -> None:
    """protects=a child whose lock failed is known by its code, which the two
    files each write;
    fails_when=one of them changes;
    no_claim=nothing beyond the two numbers.
    """
    assert (child.NOT_LOCKED, child.FAILED) == (run.NOT_LOCKED, run.FAILED)
